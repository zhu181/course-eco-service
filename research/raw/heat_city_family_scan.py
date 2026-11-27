"""Scan Polymarket for city-level daily temperature / heat contract families.

Candidate path J: heat and cooling services (avoided heat mortality, urban
green space). The truth source for daily maximum temperature is machine
readable (RCC-ACIS ``elems=maxt``), so the question is whether the market
has a family of such contracts at all, and whether the ladder structure is
mutually exclusive (partition) or nested (intensity).

Writes ``research/raw/heat_city_family_scan.json`` and prints a compact
table so the family can be described without re-running the scan.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
GAMMA = "https://gamma-api.polymarket.com/public-search?q="
OUT = Path("research/raw/heat_city_family_scan.json")

QUERIES = [
    "highest temperature in",
    "temperature in New York",
    "temperature in Chicago",
    "temperature in Los Angeles",
    "temperature in Miami",
    "temperature in Houston",
    "temperature in Phoenix",
    "temperature in Atlanta",
    "temperature in Dallas",
    "temperature in Denver",
    "daily high temperature",
    "heat wave",
    "days above 95",
    "hot days",
    "heat index",
    "temperature record city",
    "freezing temperatures",
    "coldest temperature",
    "frost",
    "snowfall city",
]

TITLE_RE = re.compile(
    r"(temperature|heat|degrees|hot|cold|freeze|frost)", re.IGNORECASE
)


def _opener() -> urllib.request.OpenerDirector:
    handler = urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    opener = urllib.request.build_opener(handler)
    opener.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
        ("Accept", "application/json"),
    ]
    return opener


def search(opener: urllib.request.OpenerDirector, query: str) -> list[dict]:
    url = GAMMA + urllib.parse.quote(query)
    with opener.open(url, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("events") or []


def leg_rows(event: dict) -> list[dict]:
    rows = []
    for market in event.get("markets") or []:
        if market.get("closed"):
            continue
        labels = market.get("outcomes") or []
        prices = market.get("outcomePrices") or []
        if isinstance(labels, str):
            try:
                labels = json.loads(labels)
            except json.JSONDecodeError:
                labels = []
        if isinstance(prices, str):
            try:
                prices = json.loads(prices)
            except json.JSONDecodeError:
                prices = []
        group = market.get("groupItemTitle")
        rows.append(
            {
                "question": market.get("question"),
                "group_item_title": group,
                "labels": labels,
                "prices": prices,
                "volume": market.get("volume"),
            }
        )
    return rows


def main() -> None:
    opener = _opener()
    seen: set[str] = set()
    events: list[dict] = []
    for query in QUERIES:
        try:
            found = search(opener, query)
        except Exception as exc:  # pragma: no cover - network probe
            print(f"!! {query}: {exc}")
            continue
        for event in found:
            slug = event.get("slug") or event.get("title")
            if not slug or slug in seen:
                continue
            seen.add(slug)
            title = event.get("title") or ""
            if not TITLE_RE.search(title):
                continue
            rows = leg_rows(event)
            if not rows:
                continue
            events.append(
                {
                    "title": title,
                    "slug": slug,
                    "closed": bool(event.get("closed")),
                    "end_date": event.get("endDate"),
                    "volume": event.get("volume"),
                    "liquidity": event.get("liquidity"),
                    "tags": [t.get("label") for t in (event.get("tags") or [])],
                    "description": (event.get("description") or "")[:600],
                    "resolution_source": event.get("resolutionSource"),
                    "legs": rows,
                }
            )
        time.sleep(0.3)

    events.sort(key=lambda e: -(e.get("volume") or 0))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "queries": QUERIES,
                "event_count": len(events),
                "events": events,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    total = 0.0
    print(f"events: {len(events)}")
    for event in events:
        volume = event.get("volume") or 0
        total += float(volume or 0)
        labels = [
            row.get("group_item_title") or (row.get("labels") or [""])[0] for row in event["legs"]
        ]
        print(
            f"- [{'C' if event['closed'] else 'O'}] ${volume:,.0f} | {event['title'][:96]}\n"
            f"    legs={len(event['legs'])} labels={labels[:10]}\n"
            f"    end={event['end_date']} src={(event['resolution_source'] or '')[:90]}"
        )
    print(f"total volume: ${total:,.0f}")


if __name__ == "__main__":
    os.environ.setdefault("HTTPS_PROXY", PROXY)
    os.environ.setdefault("HTTP_PROXY", PROXY)
    main()
