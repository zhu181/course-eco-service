"""Probe for the air-quality family (path G).

Contracts of the form "NYC Air Quality Index below 100 by ...?" settle on the
first date in a window on which the region's PM2.5 daily AQI drops below 100.
This probe checks three things:

1. the contract structure (legs = dates, nested Yes staircase);
2. whether the AirNow historical archive is machine readable, and whether the
   per-region daily PM2.5 AQI can be reconstructed from it;
3. whether the reconstructed series reproduces the market's own settlement.

The AirNow state pages publish one row per region, using the maximum daily AQI
across the monitors of that region, so the county membership has to be guessed
and then checked against the market's own settlement.

No state is written outside ``research/raw/`` (the download cache lives in the
git-ignored ``research/_cache/`` tree).
"""

from __future__ import annotations

import argparse
import gzip
import json
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

# Keyed by the city label used in the market titles. The AirNow state pages
# publish one row per region, using the maximum daily AQI across the monitors
# of that region, so the county membership is a guess that has to be checked
# against the market's own settlement.
REGIONS = {
    "NYC": {
        "label": "New York City region",
        "core": ["36005", "36047", "36061", "36081", "36085"],
        "extended": ["36005", "36047", "36061", "36081", "36085", "36029"],
    },
    "Chicago": {
        "label": "Chicago",
        "core": ["17031"],
        "extended": ["17031", "17037", "17089", "17097", "17113", "17197"],
    },
    "Columbus": {
        "label": "Columbus",
        "core": ["39049"],
        "extended": ["39049", "39041", "39047", "39089", "39097", "39137", "39117", "39199"],
    },
    "Philadelphia": {
        "label": "Philadelphia",
        "core": ["42101"],
        "extended": ["42101", "42009", "42023", "42029", "42045"],
    },
}


def opener() -> urllib.request.OpenerDirector:
    handler = urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    op = urllib.request.build_opener(handler)
    op.addheaders = [("User-Agent", UA)]
    return op


def get(url: str) -> bytes | None:
    try:
        with opener().open(url, timeout=60) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return raw
    except Exception as error:  # noqa: BLE001 - probe script, report and continue
        print(f"FAIL {url}: {error!r}")
    return None


def gamma_events(query: str) -> list[dict]:
    url = "https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode(
        {"q": query, "limit_per_type": 20}
    )
    raw = get(url)
    if raw is None:
        return []
    return json.loads(raw).get("events") or []


def daily_pm25(start: date, end: date, cache: Path) -> dict[str, dict[str, int]]:
    """Return {day: {county_prefix: max daily PM2.5 AQI}} for every US county."""
    cache.mkdir(parents=True, exist_ok=True)
    out: dict[str, dict[str, int]] = {}
    day = start
    while day <= end:
        stamp = day.strftime("%Y%m%d")
        target = cache / f"daily_data_{stamp}.dat"
        if target.exists():
            raw = target.read_bytes()
        else:
            raw = get(f"https://files.airnowtech.org/airnow/{day.year}/{stamp}/daily_data_v2.dat")
            if raw is None:
                day += timedelta(days=1)
                continue
            target.write_bytes(raw)
        counties: dict[str, int] = {}
        for line in raw.decode("utf-8", "replace").splitlines():
            parts = line.split("|")
            if len(parts) < 12:
                continue
            if not parts[3].startswith("PM2.5"):
                continue
            try:
                aqi = int(float(parts[8]))
            except ValueError:
                continue
            if aqi < 0:
                continue
            county = parts[1][:5]
            counties[county] = max(counties.get(county, -1), aqi)
        out[day.isoformat()] = counties
        day += timedelta(days=1)
    return out


def region_max(counties: dict[str, int], membership: list[str]) -> int | None:
    values = [counties[county] for county in membership if county in counties]
    if not values:
        return None
    return max(values)


def clearing_date(series: dict[str, int | None], window_start: str, legs: list[str]) -> str | None:
    """First date on which the region AQI is below 100, searched over the legs."""
    days = sorted(day for day in series if day >= window_start)
    for leg in legs:
        for day in days:
            if day > leg:
                break
            value = series.get(day)
            if value is not None and value < 100:
                return day
    return None


def city_of(title: str) -> str:
    return title.split(" Air Quality")[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="research/raw/aqi_city_probe", type=Path)
    parser.add_argument("--cache", default="research/_cache/aqi_daily", type=Path)
    parser.add_argument("--start", default="2026-07-14")
    parser.add_argument("--end", default="2026-07-28")
    args = parser.parse_args()

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    picked = []
    for event in gamma_events("Air Quality Index below 100"):
        title = event.get("title") or ""
        if "Air Quality Index below 100" not in title:
            continue
        markets = []
        for market in event.get("markets") or []:
            try:
                prices = market.get("outcomePrices")
                if isinstance(prices, str):
                    prices = json.loads(prices)
            except json.JSONDecodeError:
                prices = None
            markets.append({
                "groupItemTitle": market.get("groupItemTitle"),
                "outcomePrices": prices,
                "closed": market.get("closed"),
                "volume": market.get("volume"),
                "endDate": market.get("endDate"),
            })
        picked.append({
            "title": title,
            "slug": event.get("slug"),
            "closed": event.get("closed"),
            "endDate": event.get("endDate"),
            "volume": event.get("volume"),
            "description": (event.get("description") or "")[:1200],
            "markets": markets,
        })

    series = daily_pm25(date.fromisoformat(args.start), date.fromisoformat(args.end), args.cache)

    daily: dict[str, dict[str, dict[str, int | None]]] = {}
    for city, membership in REGIONS.items():
        for variant in ("core", "extended"):
            daily.setdefault(city, {})[variant] = {
                day: region_max(counties, membership[variant]) for day, counties in series.items()
            }

    # Market-implied clearing date: the first leg that resolved Yes.
    implied: dict[str, str | None] = {}
    for event in picked:
        city = city_of(event["title"])
        yes_legs = [
            market["groupItemTitle"]
            for market in event["markets"]
            if (market["outcomePrices"] or [None, None])[0] == "1"
        ]
        implied[city] = min(yes_legs) if yes_legs else None

    legs = ["2026-07-18", "2026-07-19", "2026-07-20", "2026-07-21"]
    replication = {}
    for city, yes_leg in implied.items():
        if city not in REGIONS:
            continue
        replication[city] = {
            "market_clearing_date": yes_leg,
            "reconstructed": {
                variant: clearing_date(daily[city][variant], "2026-07-17", legs)
                for variant in ("core", "extended")
            },
        }

    summary = {
        "events": len(picked),
        "event_detail": picked,
        "daily_pm25_max_by_region": daily,
        "market_implied_clearing_date": implied,
        "replication": replication,
        "county_aqi": series,
        "note": (
            "AQI values are the daily PM2.5 AQI reported by the AirNow "
            "historical archive (daily_data_v2.dat, parameter PM2.5-24hr, "
            "column 8); the region value is the maximum across the counties "
            "that make up each region."
        ),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    for city, variants in daily.items():
        print(city)
        for variant, values in variants.items():
            print(f"  {variant:9s}", values)
    print(json.dumps(replication, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
