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

A daily-panel snapshot (``collect_panel``) is far larger, so its events
payload is stored as ``events.json.gz`` instead; ``snapshot.read_events``
reads either spelling, and the manifest records which one was written.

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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket
from course_eco_service.pipeline.snapshot import (
    EVENTS_GZ,
    EVENTS_JSON,
    events_text,
    read_events,
    write_events,
)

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


MONTH_SLUGS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)


class SlugPanelFamily:
    """A ladder family that publishes one ladder per city per day.

    Path J (the city daily high-temperature ladders) is a *panel*: a new
    ladder appears every day for every city, so the family has no single
    tag, no stable search result set and no end at which a crawl is
    "complete".  A tag crawl or a free-text search can therefore only ever
    return an arbitrary slice of the panel: it cannot be resumed after an
    interruption, it cannot be rolled forward one day at a time, and it
    re-downloads the same ladders over and over.

    The slug is the stable discovery key instead.  Gamma serves an event by
    ``?slug=`` and the slug of this family is deterministic
    (``highest-temperature-in-<city>-on-<month>-<day>-<year>``), so a date
    window maps onto an exact set of URLs.  The sweep is then incremental
    (slugs already collected are skipped), de-duplicated (by event id and by
    slug) and rollable day by day, which is what a daily panel needs.  The
    title pattern stays as a guard so a slug that another market reuses
    cannot leak into the family.
    """

    def __init__(
        self,
        name: str,
        title_pattern: str,
        cities: list[str],
        slug_template: str,
        label: str,
    ) -> None:
        self.name = name
        self.title_pattern = re.compile(title_pattern, re.IGNORECASE)
        self.cities = list(cities)
        self.slug_template = slug_template
        self.label = label
        self.tag_ids: list[int] = []
        self.search_queries: list[str] = []
        self.bucket_kind = "continuous"

    def matches(self, title: str) -> bool:
        return bool(self.title_pattern.search(title)) and not is_partial_ladder(title)

    def slug_for(self, city: str, day: date) -> str:
        return self.slug_template.format(
            city=city, month=MONTH_SLUGS[day.month - 1], day=day.day, year=day.year
        )


# The city daily high-temperature ladders (research/ecosystem-service-contract-paths.md
# §20/§21).  The ten settlement cities are the ones the study uses; the slug
# template was verified against all 1762 events of the 2026-06-01..2026-11-24 season.
PANEL_FAMILIES: dict[str, SlugPanelFamily] = {
    "temp_daily_high": SlugPanelFamily(
        name="temp_daily_high",
        title_pattern=r"^Highest temperature in .+ on [A-Za-z]+ \d{1,2}\?$",
        cities=[
            "atlanta",
            "chicago",
            "dallas",
            "denver",
            "houston",
            "los-angeles",
            "miami",
            "nyc",
            "paris",
            "seoul",
        ],
        slug_template="highest-temperature-in-{city}-on-{month}-{day}-{year}",
        label="city daily high-temperature ladder panel",
    ),
}


def _get_json(url: str, retries: int = 5) -> Any:
    """GET a URL and parse JSON, with polite backoff on 429/5xx/TLS errors.

    The retries are bounded (5 attempts) and exponential (2 s, 4 s, 8 s, ...
    capped at 30 s).  A 429 honours the ``Retry-After`` header when the
    server sends one.  The observed transient failures on this network are
    proxy-side TLS errors (``SSLEOFError``), which arrive here wrapped in
    ``URLError``; they are retried like any other transport error.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < retries - 1:
                retry_after = error.headers.get("Retry-After") if error.headers else None
                try:
                    delay = min(float(retry_after), 60.0) if retry_after else 2.0 * (2**attempt)
                except ValueError:
                    delay = 2.0 * (2**attempt)
                time.sleep(delay)
                last_error = error
                continue
            if error.code in (500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(min(2.0 * (2**attempt), 30.0))
                last_error = error
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            # OSError catches the TLS layer failures (SSLEOFError and friends)
            # that the local proxy raises under load.
            if attempt < retries - 1:
                time.sleep(min(2.0 * (2**attempt), 30.0))
                last_error = error
                continue
            raise RuntimeError(f"failed to fetch {url}: {error}") from error
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


def _concurrent_map(
    fn,
    tasks: list,
    concurrency: int,
    label: str,
) -> tuple[list, list[tuple[str, str]]]:
    """Run ``fn`` over ``tasks`` with a bounded thread pool.

    ``concurrency == 1`` keeps the historical serial behaviour (one task at
    a time, no threads).  Returns the results in task order plus a failure
    list of ``(task_key, error_text)`` pairs; a failed task yields ``None``
    in the result list so the caller can record it.
    """
    if concurrency <= 1 or len(tasks) <= 1:
        results = []
        failures = []
        for task in tasks:
            try:
                results.append(fn(task))
            except Exception as error:  # noqa: BLE001 - recorded, not raised
                results.append(None)
                failures.append((str(task), repr(error)))
                print(f"  ! {label} failed for {task}: {error!r}")
        return results, failures
    from concurrent.futures import ThreadPoolExecutor

    results: list = [None] * len(tasks)
    failures: list[tuple[str, str]] = []
    done = 0
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = {pool.submit(fn, task): i for i, task in enumerate(tasks)}
        from concurrent.futures import as_completed

        for future in as_completed(futures):
            index = futures[future]
            done += 1
            try:
                results[index] = future.result()
            except Exception as error:  # noqa: BLE001 - recorded, not raised
                failures.append((str(tasks[index]), repr(error)))
                print(f"  ! {label} failed for {tasks[index]}: {error!r}")
            if done % 250 == 0:
                print(f"  ... {label}: {done}/{len(tasks)}")
    return results, failures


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


def enumerate_slug_tasks(
    family: SlugPanelFamily,
    windows: list[tuple[date, date]],
    cities: list[str] | None = None,
    known_slugs: set[str] | None = None,
) -> list[str]:
    """List the slugs a sweep would query, without any network traffic."""
    known = known_slugs or set()
    selected = cities or family.cities
    tasks: list[str] = []
    for start, end in windows:
        day = start
        while day <= end:
            for city in selected:
                slug = family.slug_for(city, day)
                if slug not in known:
                    tasks.append(slug)
            day += timedelta(days=1)
    return tasks


def fetch_slug_events(
    family: SlugPanelFamily,
    windows: list[tuple[date, date]],
    cities: list[str] | None = None,
    known_slugs: set[str] | None = None,
    concurrency: int = 1,
) -> tuple[list[dict[str, Any]], dict[str, int], list[tuple[str, str]]]:
    """Sweep the slug space of a daily panel family over the date windows.

    The panel publishes one ladder per city per day, so the discovery unit is
    the (city, day) pair rather than the tag.  Each pair maps to exactly one
    slug, which makes the sweep incremental (``known_slugs`` holds the slugs
    a previous run already collected), de-duplicated (by event id and by
    slug) and rollable forward one day at a time.  More than one window can
    be given, because the settlement windows of the three contract families
    do not overlap.

    The returned counters make the increment visible in the manifest: how
    many slug lookups were skipped because a previous run had already
    collected them, and how many lookups were actually made.
    """
    matched: dict[int, dict[str, Any]] = {}
    known = known_slugs or set()
    selected = cities or family.cities

    def _lookup(slug: str) -> list[dict[str, Any]]:
        query = urllib.parse.urlencode({"slug": slug})
        payload = _get_json(f"{GAMMA}/events?{query}")
        return [e for e in (payload if isinstance(payload, list) else []) if e.get("slug") == slug]

    tasks = enumerate_slug_tasks(family, windows, cities=cities, known_slugs=known)
    hits, sweep_failures = _concurrent_map(_lookup, tasks, concurrency, "slug lookup")
    for slug, events_for_slug in zip(tasks, hits):
        for event in events_for_slug or []:
            if not family.matches(event.get("title", "")):
                continue
            matched[int(event["id"])] = event
    return list(matched.values()), {
        "slug_lookups": len(tasks),
        "slug_lookups_skipped": sum(
            1
            for start, end in windows
            for day in _days(start, end)
            for _city in selected
            if family.slug_for(_city, day) in known
        ),
        "events_found": len(matched),
    }, sweep_failures


def _days(start: date, end: date):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def project_event(event: dict[str, Any]) -> dict[str, Any]:
    """Drop the per-leg copies of the event description and the artwork.

    Gamma repeats the event description and the artwork URLs in every leg of
    a ladder: for the city daily ladders this is 83 % of the payload (a
    91.9 kB event carries four 4.6 kB copies of the same text).  The
    event-level copy is kept, so nothing the analysis layer reads is lost.
    """
    projected = dict(event)
    markets = []
    for market in event.get("markets", []):
        trimmed = {k: v for k, v in market.items() if k not in ("description", "image", "icon")}
        markets.append(trimmed)
    projected["markets"] = markets
    return projected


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


def _fetch_histories(
    events: list[dict[str, Any]],
    event_ids: set[int] | None,
    fidelity: int,
    concurrency: int,
) -> tuple[dict[str, list[dict[str, float]]], list[tuple[str, str]]]:
    """Fetch the YES-leg price history of each market of the given events.

    ``event_ids`` restricts the download to the events named (the new ones
    of a resumed run); ``None`` means all.  Runs serially when
    ``concurrency == 1``, otherwise with a bounded thread pool.  Returns the
    histories keyed by market id and a failure list of (market id, error).
    """
    markets: list[dict[str, Any]] = []
    for event in events:
        if event_ids is not None and int(event["id"]) not in event_ids:
            continue
        for market in event.get("markets", []):
            if yes_token_id(market):
                markets.append(market)

    def _one(market: dict[str, Any]) -> tuple[str, list[dict[str, float]]] | None:
        time.sleep(PACE_SECONDS)
        return str(market["id"]), fetch_price_history(yes_token_id(market), fidelity)

    results, failures = _concurrent_map(_one, markets, concurrency, "history fetch")
    histories: dict[str, list[dict[str, float]]] = {}
    for result in results:
        if result is not None:
            histories[result[0]] = result[1]
    return histories, failures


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
        fetched, failures = _fetch_histories(events, None, fidelity, concurrency=1)
        histories.update(fetched)
        for market_id, error in failures:
            print(f"  ! history fetch failed for market {market_id}: {error}")
    else:
        print(
            "  - CLOB price history skipped (--no-clob-history); the snapshot then "
            "carries event metadata only, not the implied ladder prices"
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_dir = output_root / stamp
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    write_events(snapshot_dir, events)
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
        "events_file": EVENTS_JSON,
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


def collect_panel(
    output_root: Path,
    family: SlugPanelFamily,
    windows: list[tuple[date, date]],
    cities: list[str] | None = None,
    fidelity: int = 1440,
    include_clob_history: bool = True,
    known_slugs: set[str] | None = None,
    resumed_from: str | None = None,
    concurrency: int = 1,
    dry_run: bool = False,
) -> Path:
    """Collect a daily panel family and write a frozen snapshot.

    The panel is discovered by slug sweep, so the same command can be run
    again for the next day and only the new ladders are downloaded.  The
    per-leg price history comes from the public Polymarket CLOB endpoints.

    A resumed run writes the *union* of the earlier snapshot and the new
    ladders.  The earlier run is read only to skip the slugs it already
    collected, but its events and its price history are carried over, so a
    rolling snapshot stays self-contained: the analysis layer reads one
    snapshot directory and never has to merge several.
    """
    if dry_run:
        # Enumerate only: report what the sweep would query, touch nothing.
        tasks = enumerate_slug_tasks(family, windows, cities=cities, known_slugs=known_slugs)
        total = sum(1 for start, end in windows for day in _days(start, end) for _c in (cities or family.cities))
        print(
            f"dry-run: {len(tasks)} slug lookups queued "
            f"({total - len(tasks)} already known), 0 requests sent"
        )
        return None
    events: dict[int, dict[str, Any]] = {}
    found, sweep_stats, sweep_failures = fetch_slug_events(
        family, windows, cities=cities, known_slugs=known_slugs, concurrency=concurrency
    )
    for event in found:
        events[int(event["id"])] = event
    new_event_ids = set(events)

    carried_events = 0
    carried_histories = 0
    previous_histories: dict[str, list[dict[str, float]]] = {}
    if resumed_from:
        previous_dir = Path(resumed_from)
        previous_events = read_events(previous_dir)
        for event in previous_events:
            events.setdefault(int(event["id"]), event)
            carried_events += 1
        previous_histories_path = previous_dir / "histories.json"
        if previous_histories_path.exists():
            previous_histories = json.loads(
                previous_histories_path.read_text(encoding="utf-8")
            )
            carried_histories = len(previous_histories)

    ordered = sorted(events.values(), key=lambda e: (e.get("title", ""), int(e["id"])))
    events = ordered

    histories: dict[str, list[dict[str, float]]] = dict(previous_histories)
    history_failures: list[tuple[str, str]] = []
    if include_clob_history:
        fetched, history_failures = _fetch_histories(
            events, new_event_ids, fidelity, concurrency
        )
        histories.update(fetched)
        for market_id, error in history_failures:
            print(f"  ! history fetch failed for market {market_id}: {error}")
    else:
        print(
            "  - CLOB price history skipped (--no-clob-history); the snapshot then "
            "carries event metadata only, not the implied ladder prices"
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_dir = output_root / stamp
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    projected = [project_event(event) for event in events]
    raw_events_bytes = sum(
        len(json.dumps(event, ensure_ascii=False, indent=1).encode("utf-8")) for event in events
    )
    projected_events_bytes = len(events_text(projected).encode("utf-8"))
    # The season-length panel is large (66 MiB of projected events), so its
    # events payload is stored gzip-compressed.  The writing is deterministic
    # (fixed gzip header over LF text), which keeps the checksum manifest
    # stable; ``read_events`` reads either spelling.
    write_events(snapshot_dir, projected, compress=True)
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
        "discovery": "slug-sweep",
        "slug_template": family.slug_template,
        "date_windows": [
            {"start": start.isoformat(), "end": end.isoformat()} for start, end in windows
        ],
        "cities": cities or family.cities,
        "resumed_from": resumed_from,
        "sweep": sweep_stats,
        "sweep_failures": sweep_failures,
        "history_failures": history_failures,
        "concurrency": concurrency,
        "events_file": EVENTS_GZ,
        "carried_events": carried_events,
        "carried_histories": carried_histories,
        "raw_events_bytes": raw_events_bytes,
        "projected_events_bytes": projected_events_bytes,
        "projection": {
            "dropped_market_keys": ["description", "image", "icon"],
            "reason": (
                "Gamma repeats the event description and the artwork URLs in every leg "
                "(83 % of the payload); the event-level copy is kept."
            ),
        },
        "tag_ids": [],
        "search_queries": [],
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
    parser.add_argument("--family", choices=sorted(set(FAMILIES) | set(PANEL_FAMILIES)), default="temperature")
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
    parser.add_argument(
        "--start-date",
        help="first observation day of a daily panel family (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end-date",
        help="last observation day of a daily panel family (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--window",
        action="append",
        default=[],
        metavar="START:END",
        help="an observation-day window of a daily panel family (YYYY-MM-DD:YYYY-MM-DD); "
        "repeat for several windows, e.g. one per contract family",
    )
    parser.add_argument(
        "--cities",
        help="comma separated city slugs for a daily panel family (default: all)",
    )
    parser.add_argument(
        "--resume-from",
        type=Path,
        help="snapshot directory of an earlier panel run; its slugs are skipped, so "
        "the sweep only collects what is new",
    )
    parser.add_argument(
        "--all-season",
        action="store_true",
        help="sweep the full 2026-06-01..2026-11-24 season of the temp_daily_high "
        "panel (the 1762-event snapshot); equivalent to the full date window",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=1,
        help="number of parallel requests for a daily panel family (1 keeps the "
        "serial behaviour; 8 was measured at about 9 req/s without 429s)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="enumerate the slug sweep of a daily panel family without any "
        "network traffic and exit",
    )
    args = parser.parse_args()

    if args.family in PANEL_FAMILIES:
        family = PANEL_FAMILIES[args.family]
        windows: list[tuple[date, date]] = []
        for text in args.window:
            try:
                start_text, end_text = text.split(":")
                windows.append((date.fromisoformat(start_text), date.fromisoformat(end_text)))
            except ValueError:
                parser.error(f"--window needs START:END as YYYY-MM-DD:YYYY-MM-DD, got {text!r}")
        if args.start_date and args.end_date:
            windows.append((date.fromisoformat(args.start_date), date.fromisoformat(args.end_date)))
        if args.all_season:
            windows = [(date(2026, 6, 1), date(2026, 11, 24))]
        if not windows:
            parser.error(
                "a daily panel family needs --start-date/--end-date or --window: the "
                "panel has no tag to crawl, its ladders are found by date and city"
            )
        cities = [c.strip() for c in args.cities.split(",") if c.strip()] if args.cities else None
        known_slugs: set[str] = set()
        resumed_from = None
        if args.resume_from:
            previous = read_events(args.resume_from)
            # Resume skips only the slugs whose every leg already carries a
            # price history entry (an empty series counts: it is stored and
            # stable).  Events collected but whose history fetch failed are
            # therefore re-swept and re-fetched on the resumed run.
            previous_histories: dict[str, list] = {}
            previous_histories_path = args.resume_from / "histories.json"
            if previous_histories_path.exists():
                previous_histories = json.loads(
                    previous_histories_path.read_text(encoding="utf-8")
                )
            for event in previous:
                slug = event.get("slug")
                if not slug:
                    continue
                markets = event.get("markets", [])
                needed = [yes_token_id(m) for m in markets if yes_token_id(m)]
                # Match legs to history entries via clob token ids; the
                # histories are keyed by market id.
                market_ids = [str(m.get("id")) for m in markets if yes_token_id(m)]
                if all(mid in previous_histories for mid in market_ids):
                    known_slugs.add(slug)
            resumed_from = str(args.resume_from)
        snapshot_dir = collect_panel(
            args.output_root,
            family,
            windows,
            cities=cities,
            fidelity=args.fidelity,
            include_clob_history=not args.no_clob_history,
            known_slugs=known_slugs,
            resumed_from=resumed_from,
            concurrency=args.concurrency,
            dry_run=args.dry_run,
        )
        if snapshot_dir is None:
            return
    else:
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
