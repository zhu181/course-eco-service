"""Polymarket collector for the ladder families used in this study.

PROTOTYPE (ticket 04): rough but runnable. Standard library only, no new
dependencies. Two families are supported:

* ``temperature`` — monthly global temperature anomaly ladders (main case);
* ``storm_count`` — Atlantic hurricane season named-storm count ladders
  (extension case).

Fetch with::

    python -m course_eco_service.pipeline.collect --family temperature
    python -m course_eco_service.pipeline.collect --family storm_count

Writes a frozen snapshot under ``data/raw/<utc_timestamp>/``:

    events.json      raw Gamma event payloads (metadata)
    histories.json   per-leg CLOB price history, keyed by market id
    manifest.json    what was fetched, when, with which parameters

The snapshot is the only input the analysis layer is allowed to read, and it
is committed to the repository so published numbers stay reproducible.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"

# Gamma rejects limit > 50 with HTTP 406.
EVENT_PAGE_SIZE = 50

# Partial ladders do not cover the full outcome space and cannot be
# renormalised into a probability distribution. Matched case-insensitively:
# observed variants include "(Lower Ranges)", "(HIGHER STRIKES)", "(Lower strikes)".
PARTIAL_LADDER_MARKERS = ("lower range", "higher strike", "lower strike")

# Tag ids verified on 2026-11-13 (see research/market-strength-ranking.md).
# The monthly temperature ladders are NOT all filed under one tag: the settled
# months (the calibration sample) live under climate / global-warming /
# climate-science, while the live months sit under temperature. The collector
# therefore unions several tags.
TAG_CLIMATE = 87
TAG_GLOBAL_WARMING = 92
TAG_CLIMATE_SCIENCE = 103037
TAG_TEMPERATURE = 104615

# The Atlantic season count ladders were located by tag crawl on 2026-11-13:
# tag "hurricanes" (85) holds every seasonal count ladder (see
# research/market-strength-ranking.md and the collector's own manifest).
TAG_HURRICANE = 85

USER_AGENT = "course-eco-service-research/0.1 (+course project; contact: repository owner)"
PACE_SECONDS = 0.35  # rate limits on Polymarket are delayed, not rejected


def is_partial_ladder(title: str) -> bool:
    """True for ladder variants that only cover part of the outcome space."""
    lowered = title.lower()
    return any(marker in lowered for marker in PARTIAL_LADDER_MARKERS)


class Family:
    """Description of one ladder family."""

    def __init__(
        self,
        name: str,
        title_pattern: str,
        tag_ids: list[int],
        search_queries: list[str],
        label: str,
        bucket_kind: str = "continuous",
    ) -> None:
        self.name = name
        self.title_pattern = re.compile(title_pattern, re.IGNORECASE)
        self.tag_ids = tag_ids
        self.search_queries = search_queries
        self.label = label
        self.bucket_kind = bucket_kind

    def matches(self, title: str) -> bool:
        return bool(self.title_pattern.search(title)) and not is_partial_ladder(title)


FAMILIES: dict[str, Family] = {
    "temperature": Family(
        name="temperature",
        title_pattern=r"Temperature Increase",
        tag_ids=[TAG_CLIMATE, TAG_GLOBAL_WARMING, TAG_CLIMATE_SCIENCE, TAG_TEMPERATURE],
        search_queries=["temperature increase"],
        label="monthly global temperature anomaly ladder",
    ),
    "storm_count": Family(
        name="storm_count",
        # Seasonal count ladders only: "# of named storms during Atlantic
        # Hurricane Season?" and "How many (named storms|hurricanes) will form
        # during the Atlantic Hurricane Season in <year>?".
        # Deliberately excluded: "When will the first hurricane form" (a date
        # quantity), "Where will a hurricane make landfall" (a location
        # quantity) and "Atlantic Named Storms forecast for 2026?" (a CSU
        # forecast, not the observed season count).
        title_pattern=r"(#\s*of named storms during Atlantic Hurricane Season|how many (named storms|hurricanes)\b.*Atlantic Hurricane Season)",
        tag_ids=[TAG_HURRICANE],
        search_queries=[],
        label="Atlantic hurricane season count ladder",
        bucket_kind="count",
    ),
    "china_landfall": Family(
        name="china_landfall",
        title_pattern=r"(how many tropical cyclones.*landfall in China|landfall in China)",
        tag_ids=[TAG_HURRICANE],
        search_queries=[],
        label="China tropical cyclone landfall count ladder",
        bucket_kind="count",
    ),
    # Monthly precipitation ladders for five settlement cities
    # (research/ecosystem-service-contract-paths.md §2).  They are found by
    # free-text search only; no tag carries them.  The title is deliberately
    # strict so that other precipitation quantities in the same cities
    # (snowfall, daily maximum temperature, "will it rain tomorrow") stay out.
    "precip_city_monthly": Family(
        name="precip_city_monthly",
        title_pattern=r"^Precipitation in [A-Za-z ]+ in [A-Za-z]+\?$",
        # The public-search route alone misses the older ladders (the December
        # 2025 New York and Seattle ladders were absent from a search-only
        # snapshot), so the precipitation tag is collected as well.
        tag_ids=[103041],
        search_queries=["precipitation in", "monthly precipitation", "inches of rain"],
        label="monthly city precipitation ladder",
    ),
    # Weekly global earthquake count ladders (research/ecosystem-service-contract-paths.md §4).
    "earthquake_weekly": Family(
        name="earthquake_weekly",
        title_pattern=r"^How many \d+(\.\d+)? or above earthquakes worldwide",
        tag_ids=[100184],
        search_queries=["earthquakes worldwide", "earthquake magnitude"],
        label="weekly global earthquake count ladder",
        bucket_kind="count",
    ),
}


def _get_json(url: str, retries: int = 4) -> Any:
    """GET a URL and parse JSON, with polite backoff on 429/5xx."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt < retries - 1:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise RuntimeError(f"failed to fetch {url}: {error}") from error
    raise RuntimeError(f"failed to fetch {url}")


def fetch_tag_events(family: Family, tag_id: int, closed: bool) -> list[dict[str, Any]]:
    """Collect every event of one tag, keeping only the family's ladders."""
    matched: dict[int, dict[str, Any]] = {}
    offset = 0
    while True:
        query = urllib.parse.urlencode(
            {"tag_id": tag_id, "limit": EVENT_PAGE_SIZE, "offset": offset, "closed": str(closed).lower()}
        )
        page = _get_json(f"{GAMMA}/events?{query}")
        if not page:
            break
        for event in page:
            if family.matches(event.get("title", "")):
                matched[int(event["id"])] = event
        offset += EVENT_PAGE_SIZE
        if len(page) < EVENT_PAGE_SIZE:
            break
        time.sleep(PACE_SECONDS)
    return list(matched.values())


def fetch_public_search_events(family: Family) -> list[dict[str, Any]]:
    """Discover events by free-text search.

    Tags alone miss part of a family: a tag census found 19 of the 34 monthly
    temperature ladders, while the search endpoint returns the full set. Event
    payloads from the search endpoint already contain their markets, so no
    per-event follow-up call is needed.
    """
    found: dict[int, dict[str, Any]] = {}
    for query in family.search_queries:
        url = f"{GAMMA}/public-search?{urllib.parse.urlencode({'q': query, 'limit_per_type': 100})}"
        payload = _get_json(url)
        for event in payload.get("events") or []:
            if family.matches(event.get("title", "")):
                found[int(event["id"])] = event
        time.sleep(PACE_SECONDS)
    return list(found.values())


def yes_token_id(market: dict[str, Any]) -> str | None:
    """Return the CLOB token id of the YES outcome of a market."""
    raw = market.get("clobTokenIds")
    if isinstance(raw, str):
        try:
            tokens = json.loads(raw)
        except json.JSONDecodeError:
            return None
    elif isinstance(raw, list):
        tokens = raw
    else:
        return None
    return str(tokens[0]) if tokens else None


def fetch_price_history(token_id: str, fidelity: int = 1440) -> list[dict[str, float]]:
    """Fetch the daily price series of one leg.

    ``interval=max`` is required: resolved markets return an empty series
    below 12h granularity, and ``interval=all`` equals ``interval=max``.
    """
    query = urllib.parse.urlencode(
        {"market": token_id, "interval": "max", "fidelity": fidelity}
    )
    payload = _get_json(f"{CLOB}/prices-history?{query}")
    history = payload.get("history") or []
    return [{"t": int(point["t"]), "p": float(point["p"])} for point in history]


def collect(
    output_root: Path,
    family: Family,
    limit_events: int | None,
    fidelity: int,
    include_settled: bool = True,
    include_clob_history: bool = True,
) -> Path:
    """Fetch events and price histories, then write a frozen snapshot.

    Settled ladders are included by default: the resolved months are the
    calibration sample, while the open ladders supply the live price series.

    The per-leg price history comes from the Polymarket **CLOB** market-data
    endpoints (``/prices-history``), which are public and need no
    authentication, so the download runs by default and can be switched off
    with ``--no-clob-history``. A snapshot collected without it carries the
    event metadata only, which is enough for the structural checks but not for
    the implied ladder prices.
    """
    events: dict[int, dict[str, Any]] = {}
    for event in fetch_public_search_events(family):
        events[int(event["id"])] = event
    for tag_id in family.tag_ids:
        for closed in (False, True):
            if closed and not include_settled:
                continue
            for event in fetch_tag_events(family, tag_id, closed):
                events.setdefault(int(event["id"]), event)

    ordered = sorted(events.values(), key=lambda e: e.get("title", ""))
    if limit_events:
        ordered = ordered[-limit_events:]
    events = ordered

    histories: dict[str, list[dict[str, float]]] = {}
    if include_clob_history:
        for event in events:
            for market in event.get("markets", []):
                token_id = yes_token_id(market)
                if not token_id:
                    continue
                time.sleep(PACE_SECONDS)
                try:
                    histories[str(market["id"])] = fetch_price_history(token_id, fidelity)
                except RuntimeError as error:
                    print(f"  ! history fetch failed for market {market.get('id')}: {error}")
    else:
        print(
            "  - CLOB price history skipped (--no-clob-history); the snapshot then "
            "carries event metadata only, not the implied ladder prices"
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_dir = output_root / stamp
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    (snapshot_dir / "events.json").write_text(
        json.dumps(events, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    (snapshot_dir / "histories.json").write_text(
        json.dumps(histories, ensure_ascii=False), encoding="utf-8", newline="\n"
    )
    manifest = {
        "fetched_at_utc": stamp,
        "family": family.name,
        "family_label": family.label,
        "bucket_kind": family.bucket_kind,
        "gamma_base": GAMMA,
        "clob_base": CLOB if include_clob_history else None,
        "clob_history": include_clob_history,
        "tag_ids": family.tag_ids,
        "search_queries": family.search_queries,
        "fidelity_minutes": fidelity,
        "interval": "max",
        "events": len(events),
        "legs": sum(len(e.get("markets", [])) for e in events),
        "legs_with_history": len(histories),
        "event_titles": [e.get("title") for e in events],
        "note": "Raw snapshot, committed to the repository. Analysis must read this directory.",
    }
    (snapshot_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    return snapshot_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=sorted(FAMILIES), default="temperature")
    parser.add_argument("--output-root", default="data/raw", type=Path)
    parser.add_argument("--limit-events", type=int, default=0, help="0 means all")
    parser.add_argument("--fidelity", type=int, default=1440)
    parser.add_argument(
        "--no-clob-history",
        action="store_true",
        help="skip the per-leg CLOB price-history download (the CLOB market-data "
        "endpoints are public and need no authentication, so history is collected "
        "by default)",
    )
    args = parser.parse_args()

    family = FAMILIES[args.family]
    snapshot_dir = collect(
        args.output_root,
        family,
        limit_events=args.limit_events or None,
        fidelity=args.fidelity,
        include_clob_history=not args.no_clob_history,
    )
    print(f"snapshot written to {snapshot_dir}")


if __name__ == "__main__":
    main()
