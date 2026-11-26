"""Scan the platform for contract families that could price an ecosystem service.

The first pass (``service_contract_scan.py``) looked for contracts that price a
service *directly* (a tradable environmental service) and found none.  This
pass looks one level down: contracts on the physical state that a service
depends on (heat, air quality, snowpack, water quality), which is the same
shape as the families already in the pipeline.

The output is a catalogue, not a verdict: it records what exists on the
platform and what each family's settlement rule would have to be, so the
research paths can be ranked on evidence instead of on plausibility.

Usage::

    python research/raw/eco_service_family_scan.py --out research/raw/eco_service_family_scan.json
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

PROXY = "http://127.0.0.1:7890"
GAMMA = "https://gamma-api.polymarket.com"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

# Each query probes one physical state that an ecosystem service depends on.
# The label is the service the state would have to be read through.
QUERIES: list[tuple[str, str]] = [
    ("heat", "heat regulation / health"),
    ("hottest", "heat regulation / health"),
    ("heat wave", "heat regulation / health"),
    ("temperature record", "heat regulation / health"),
    ("days above 95", "heat regulation / health"),
    ("air quality", "air quality regulation"),
    ("AQI", "air quality regulation"),
    ("PM2.5", "air quality regulation"),
    ("smog", "air quality regulation"),
    ("ozone", "air quality regulation"),
    ("snowpack", "water supply"),
    ("snow water equivalent", "water supply"),
    ("snowfall", "water supply"),
    ("river pollution", "water quality / fisheries"),
    ("water quality", "water quality / fisheries"),
    ("beach closure", "recreation / amenity"),
    ("red tide", "fisheries"),
    ("fish kill", "fisheries"),
    ("power outage", "energy supply reliability"),
    ("wildfire smoke", "air quality regulation"),
]


def fetch_json(url: str) -> Any:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    with opener.open(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def public_search(query: str, limit: int = 60) -> list[dict[str, Any]]:
    url = f"{GAMMA}/public-search?q={urllib.parse.quote(query)}&limit={limit}"
    payload = fetch_json(url)
    if isinstance(payload, dict):
        for key in ("events", "data", "results"):
            if isinstance(payload.get(key), list):
                return payload[key]
        return []
    return payload if isinstance(payload, list) else []


def summarise_event(event: dict[str, Any]) -> dict[str, Any]:
    markets = event.get("markets") or []
    volume = 0.0
    legs = 0
    titles: list[str] = []
    for market in markets:
        legs += 1
        try:
            volume += float(market.get("volume") or 0.0)
        except (TypeError, ValueError):
            pass
        label = market.get("groupItemTitle") or market.get("question") or ""
        if label:
            titles.append(str(label))
    return {
        "title": event.get("title"),
        "slug": event.get("slug"),
        "end_date": event.get("endDate"),
        "volume": volume,
        "legs": legs,
        "closed": event.get("closed"),
        "active": event.get("active"),
        "tags": [
            tag.get("label") if isinstance(tag, dict) else tag
            for tag in (event.get("tags") or [])
        ],
        "description": (event.get("description") or "")[:600],
        "resolution_source": event.get("resolutionSource"),
        "bracket_labels": titles[:12],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("research/raw/eco_service_family_scan.json"),
    )
    parser.add_argument("--pause", type=float, default=0.4)
    args = parser.parse_args()

    seen: dict[str, dict[str, Any]] = {}
    by_query: dict[str, list[str]] = {}
    for query, service in QUERIES:
        try:
            events = public_search(query)
        except Exception as error:  # noqa: BLE001 - catalogue gaps are recorded
            by_query[query] = [f"ERROR: {error}"]
            continue
        slugs: list[str] = []
        for event in events:
            slug = event.get("slug") or event.get("title") or ""
            if not slug:
                continue
            slugs.append(str(slug))
            record = seen.get(str(slug))
            if record is None:
                record = summarise_event(event)
                record["queries"] = []
                record["service_link"] = service
                seen[str(slug)] = record
            if query not in record["queries"]:
                record["queries"].append(query)
        by_query[query] = slugs
        time.sleep(args.pause)

    catalogue = sorted(
        seen.values(),
        key=lambda record: (-float(record.get("volume") or 0.0), str(record.get("title"))),
    )
    payload = {
        "queries": QUERIES,
        "by_query": by_query,
        "events": catalogue,
        "counts": {
            "unique_events": len(catalogue),
            "total_volume_usd": sum(float(r.get("volume") or 0.0) for r in catalogue),
            "open_events": sum(1 for r in catalogue if r.get("active")),
            "closed_events": sum(1 for r in catalogue if r.get("closed")),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(payload["counts"], ensure_ascii=False))


if __name__ == "__main__":
    main()
