"""Enumerate the city daily temperature ladder family on Polymarket.

Path J candidate: ``Highest temperature in <city> on <date>?`` -- an 11-leg
partition ladder in 2 degree steps, resolved from the AviationWeather METAR
archive (the exact resolution source, machine readable).  Slug forms are
``highest-temperature-in-<city>-on-<month>-<day>-<year>`` and the older
year-less ``highest-temperature-in-<city>-on-<month>-<day>``.

The family is daily, so it offers a panel that the monthly precipitation
family cannot: many independent observations per city, and many cities per
day.  Output: ``research/raw/heat_daily_family/events.json``.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
GAMMA_EVENT = "https://gamma-api.polymarket.com/events?slug="
OUT_DIR = Path("research/raw/heat_daily_family")

# city slug fragment -> (display name, station id, unit, utc offset hours)
CITIES: dict[str, tuple[str, str, str, int]] = {
    "nyc": ("NYC", "KLGA", "F", -5),
    "chicago": ("Chicago", "KORD", "F", -6),
    "miami": ("Miami", "KMIA", "F", -5),
    "dallas": ("Dallas", "KDAL", "F", -6),
    "houston": ("Houston", "KHOU", "F", -6),
    "atlanta": ("Atlanta", "KATL", "F", -5),
    "los-angeles": ("Los Angeles", "KLAX", "F", -8),
    "denver": ("Denver", "KDEN", "F", -7),
    "paris": ("Paris", "LFPB", "C", 1),
    "seoul": ("Seoul (Incheon)", "RKSI", "C", 9),
}

START = date(2026, 6, 1)
END = date(2026, 11, 24)


def opener() -> urllib.request.OpenerDirector:
    op = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    op.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
        ("Accept", "application/json"),
    ]
    return op


def fetch_slug(op: urllib.request.OpenerDirector, slug: str) -> dict | None:
    url = GAMMA_EVENT + urllib.parse.quote(slug)
    try:
        with op.open(url, timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, list) or not data:
        return None
    event = data[0]
    markets = event.get("markets") or []
    if not markets:
        return None
    legs = []
    for market in markets:
        labels = market.get("outcomes") or []
        prices = market.get("outcomePrices") or []
        for field in (labels, prices):
            if isinstance(field, str):
                try:
                    parsed = json.loads(field)
                except json.JSONDecodeError:
                    parsed = []
                if field is labels:
                    labels = parsed
                else:
                    prices = parsed
        token_ids = market.get("clobTokenIds")
        if isinstance(token_ids, str):
            try:
                token_ids = json.loads(token_ids)
            except json.JSONDecodeError:
                token_ids = []
        legs.append(
            {
                "group_item_title": market.get("groupItemTitle"),
                "question": market.get("question"),
                "outcome_prices": prices,
                "outcome_labels": labels,
                "clob_token_ids": token_ids,
                "volume": market.get("volume"),
                "closed": bool(market.get("closed")),
                "uma_end_date": market.get("umaEndDate"),
            }
        )
    return {
        "slug": slug,
        "title": event.get("title"),
        "closed": bool(event.get("closed")),
        "end_date": event.get("endDate"),
        "start_date": event.get("startDate"),
        "volume": event.get("volume"),
        "liquidity": event.get("liquidity"),
        "description": event.get("description"),
        "resolution_source": event.get("resolutionSource"),
        "tags": [t.get("label") for t in (event.get("tags") or [])],
        "legs": legs,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    op = opener()
    slugs = []
    for city in CITIES:
        day = START
        while day <= END:
            slug = (
                f"highest-temperature-in-{city}-on-{day.strftime('%B').lower()}"
                f"-{day.day}-{day.year}"
            )
            slugs.append((city, slug))
            day += timedelta(days=1)

    def job(item):
        city, slug = item
        op_local = opener()
        event = fetch_slug(op_local, slug)
        if event:
            event["city_slug"] = city
        return event

    found = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for event in pool.map(job, slugs):
            if event:
                found.append(event)

    found.sort(key=lambda e: (e["city_slug"], e["slug"]))
    (OUT_DIR / "events.json").write_text(
        json.dumps({"events": found}, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    by_city: dict[str, dict] = {}
    for event in found:
        bucket = by_city.setdefault(
            event["city_slug"], {"events": 0, "volume": 0.0, "legs": 0, "closed": 0}
        )
        bucket["events"] += 1
        bucket["volume"] += float(event.get("volume") or 0)
        bucket["legs"] += len(event["legs"])
        bucket["closed"] += 1 if event["closed"] else 0
    total = sum(float(e.get("volume") or 0) for e in found)
    print(f"slugs probed: {len(slugs)}  hits: {len(found)}  volume: ${total:,.0f}")
    for city, stats in by_city.items():
        name = CITIES[city][0]
        print(
            f"- {name:16s} events={stats['events']:4d} closed={stats['closed']:4d} "
            f"legs={stats['legs']:5d} volume=${stats['volume']:,.0f}"
        )


if __name__ == "__main__":
    main()
