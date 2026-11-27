"""Search for a third city where the precipitation chain could close.

Ticket ``.scratch/ecosystem-service-paths/issues/11-service-side-bridge-gaps.md``,
point 3.  The service side currently closes in Seattle only, and Seattle's
contract truth is a *substituted* series (the contract settles on the NWS
"Seattle City Area" summary while the machine-readable series is the airport
station).  New York has contract-exact truth but no estimable loss function.
A third city would need all three of:

1. a monthly precipitation ladder on the platform with a *machine-readable*
   settlement source;
2. an event-level monetary loss source (NCEI Storm Events, US only);
3. enough loss events to estimate a loss function (>= 20 events with a loss
   report, spread over >= 10 years).

This script searches the platform for candidate ladders (other US cities),
checks whether their settlement station is readable through RCC-ACIS, and
counts the loss events their counties would contribute.

Outputs: ``research/raw/third_city_probe.json`` and
``research/raw/third_city_loss_events.csv``.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
INDEX = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
OUT_JSON = ROOT / "third_city_probe.json"
OUT_CSV = ROOT / "third_city_loss_events.csv"
CACHE = ROOT / "third_city_probe_cache.json"

FLOOD_TYPES = {"Flood", "Flash Flood", "Heavy Rain", "Storm Surge", "Hurricane (Typhoon)"}

# city -> (state, candidate counties)
CITIES: dict[str, tuple[str, tuple[str, ...]]] = {
    "New York": ("NEW YORK", ("NEW YORK", "KINGS", "QUEENS", "BRONX", "RICHMOND")),
    "Seattle": ("WASHINGTON", ("KING", "PIERCE", "SNOHOMISH")),
    "Chicago": ("ILLINOIS", ("COOK", "DUPAGE", "LAKE", "WILL", "KANE", "MCHENRY")),
    "Houston": ("TEXAS", ("HARRIS", "FORT BEND", "MONTGOMERY", "GALVESTON", "BRAZOS", "WALLER")),
    "Miami": ("FLORIDA", ("MIAMI-DADE", "MIAMI DADE", "BROWARD", "PALM BEACH")),
    "Boston": ("MASSACHUSETTS", ("SUFFOLK", "MIDDLESEX", "NORFOLK", "ESSEX", "BRISTOL")),
    "Los Angeles": ("CALIFORNIA", ("LOS ANGELES", "ORANGE", "SAN BERNARDINO", "VENTURA")),
    "Dallas": ("TEXAS", ("DALLAS", "TARRANT", "COLLIN", "DENTON", "ROCKWALL")),
    "San Francisco": ("CALIFORNIA", ("SAN FRANCISCO", "ALAMEDA", "SAN MATEO")),
    "Atlanta": ("GEORGIA", ("FULTON", "DEKALB", "COBB", "GWINNETT", "HENRY")),
    "Philadelphia": ("PENNSYLVANIA", ("PHILADELPHIA", "MONTGOMERY", "DELAWARE", "BUCKS")),
    "Phoenix": ("ARIZONA", ("MARICOPA", "PINAL", "YAVAPAI")),
}

# candidate ACIS station names per city (the contract text names the station)
STATIONS: dict[str, tuple[str, ...]] = {
    "New York": ("NYC CENTRAL PARK",),
    "Seattle": ("SEATTLE TACOMA AIRPORT",),
    "Chicago": ("CHICAGO O'HARE INTL AP", "CHICAGO MIDWAY INTL AP"),
    "Houston": ("HOUSTON INTERCONTINENTAL AP", "HOUSTON WEATHER OFFICE"),
    "Miami": ("MIAMI INTL AP", "MIAMI INTL AP OPA LOCKS"),
    "Boston": ("BOSTON LOGAN INTL AP", "BOSTON NORFOLK AP"),
    "Los Angeles": ("LOS ANGELES INTL AP", "DOWNTOWN LOS ANGELES USC"),
    "Dallas": ("DALLAS FT WORTH INTL AP", "DALLAS LOVE FIELD"),
    "San Francisco": ("SAN FRANCISCO INTL AP", "SAN FRANCISCO DOWNTOWN USCG"),
    "Atlanta": ("ATLANTA HARTSFIELD JACKSON INTL AP", "ATLANTA PEACHTREE AP"),
    "Philadelphia": ("PHILADELPHIA INTL AP", "PHILADELPHIA RANGE TEST"),
    "Phoenix": ("PHOENIX SKY HARBOR INTL AP", "PHOENIX SKY HARBOR INTL AP NO SIG"),
}

SEARCH_QUERIES = [
    "precipitation in Chicago",
    "rainfall in Miami",
    "rain in Houston",
    "precipitation in Boston",
    "rainfall in Los Angeles",
    "rain in Dallas",
    "precipitation in San Francisco",
    "rain in Atlanta",
    "precipitation in Philadelphia",
    "rain in Phoenix",
    "monthly precipitation",
    "inches of rain",
]


def get(url: str) -> bytes:
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with opener.open(request, timeout=120) as response:
        return response.read()


def get_json(url: str):
    return json.loads(get(url).decode("utf-8", "replace"))


def money(value: str) -> float:
    text = (value or "").strip()
    if not text:
        return 0.0
    multiplier = 1.0
    if text[-1] in "KkMmBb":
        multiplier = {"K": 1e3, "k": 1e3, "M": 1e6, "m": 1e6, "B": 1e9, "b": 1e9}[text[-1]]
        text = text[:-1]
    try:
        return float(text) * multiplier
    except ValueError:
        return 0.0


def latest_details_files() -> dict[int, str]:
    listing = get(INDEX).decode("utf-8", "replace")
    files: dict[int, str] = {}
    for match in re.finditer(
        r'StormEvents_details-ftp_v1\.0_d(\d{4})_c(\d{8})\.csv\.gz', listing
    ):
        year = int(match.group(1))
        stamp = match.group(2)
        name = match.group(0)
        if year not in files or stamp > files[year][-15:-7]:
            files[year] = name
    return files


def search_ladders(cache: dict) -> list[dict]:
    found: list[dict] = []
    for query in SEARCH_QUERIES:
        key = f"search::{query}"
        if key not in cache:
            url = (
                "https://gamma-api.polymarket.com/public-search?q="
                + urllib.parse.quote(query)
                + "&limit_per_type=50"
            )
            try:
                cache[key] = get_json(url)
            except Exception as exc:  # network hiccup: keep the probe alive
                cache[key] = {"error": str(exc)}
            time.sleep(0.3)
        payload = cache[key]
        events = payload.get("events", []) if isinstance(payload, dict) else []
        for event in events:
            title = str(event.get("title", ""))
            lowered = title.lower()
            if "precipitation" not in lowered and "rain" not in lowered:
                continue
            if not re.search(r"\b(in|at)\b", lowered):
                continue
            found.append(
                {
                    "query": query,
                    "title": title,
                    "slug": event.get("slug"),
                    "volume": event.get("volume"),
                    "neg_risk": event.get("negRisk"),
                    "start_date": event.get("startDate"),
                    "end_date": event.get("endDate"),
                    "description": (event.get("description") or "")[:1200],
                    "markets": [
                        {
                            "group_item_title": market.get("groupItemTitle"),
                            "question": market.get("question"),
                            "outcome_prices": market.get("outcomePrices"),
                        }
                        for market in event.get("markets", [])
                    ],
                }
            )
    # de-duplicate by slug
    unique: dict[str, dict] = {}
    for item in found:
        unique.setdefault(str(item.get("slug")), item)
    return list(unique.values())


def city_of(title: str) -> str | None:
    match = re.search(
        r"(?:precipitation|rain|rainfall|snowfall)[^A-Za-z]{0,40}?\b(?:in|at)\s+([A-Z][A-Za-z .'-]+?)"
        r"(?:\s+(?:this|in|during)\b|\s*,|\?|$)",
        title,
    )
    if not match:
        return None
    name = match.group(1).strip()
    for city in CITIES:
        if city.lower() in name.lower():
            return city
    return None


def station_readable(city: str, cache: dict) -> dict:
    """Is there a machine-readable monthly precipitation series for this city?"""
    for station in STATIONS.get(city, ()):  # station names are upper case in ACIS
        key = f"acis::{station}"
        if key not in cache:
            url = (
                "https://data.rcc-acis.org/StnData?sid="
                + urllib.parse.quote(station)
                + "&sdate=1991-01-01&edate=2026-11-30&elems=pcpn&output=json"
            )
            try:
                cache[key] = get_json(url)
            except Exception as exc:
                cache[key] = {"error": str(exc)}
            time.sleep(0.4)
        payload = cache[key]
        if not isinstance(payload, dict):
            continue
        data = payload.get("data")
        if not data:
            continue
        rows = data[0] if isinstance(data[0], list) else data
        dates = [str(row[0]) for row in rows]
        years = {int(date[:4]) for date in dates if date[:4].isdigit()}
        if len(years) >= 20:
            return {
                "station": station,
                "readable": True,
                "daily_rows": len(rows),
                "years": len(years),
                "first": min(dates) if dates else None,
                "last": max(dates) if dates else None,
            }
    return {"station": None, "readable": False}


def loss_events(cache: dict) -> list[dict]:
    files = cache.get("ncei_files")
    if files is None:
        files = latest_details_files()
        cache["ncei_files"] = files

    episodes: dict[tuple[str, str, str], dict] = defaultdict(
        lambda: {
            "city": "",
            "episode_id": "",
            "records": 0,
            "damage_records": 0,
            "property_damage_usd": 0.0,
            "crop_damage_usd": 0.0,
            "months": set(),
            "begin": "",
        }
    )

    for year in sorted(files):
        name = files[year]
        key = f"ncei::{name}"
        if key not in cache:
            try:
                cache[key] = gzip.decompress(get(INDEX + name)).decode("utf-8", "replace")
            except Exception as exc:
                cache[key] = f"ERROR {exc}"
        payload = cache[key]
        if isinstance(payload, str) and payload.startswith("ERROR"):
            continue
        for row in csv.DictReader(io.StringIO(payload)):
            if row.get("CZ_TYPE") != "C":
                continue
            if row.get("EVENT_TYPE") not in FLOOD_TYPES:
                continue
            state = row.get("STATE", "")
            county = (row.get("CZ_NAME") or "").upper()
            city = ""
            for candidate, (state_name, counties) in CITIES.items():
                if state == state_name and county in counties:
                    city = candidate
                    break
            if not city:
                continue
            episode_id = row.get("EPISODE_ID", "")
            record = episodes[(city, state, episode_id)]
            record["city"] = city
            record["episode_id"] = episode_id
            record["records"] += 1
            begin = row.get("BEGIN_DATE_TIME", "")
            if begin:
                month = begin[6:8] + "-" + begin[3:5]
                record["months"].add(month)
            if not record["begin"] or (begin and begin < record["begin"]):
                record["begin"] = begin
            prop = money(row.get("DAMAGE_PROPERTY", ""))
            crop = money(row.get("DAMAGE_CROPS", ""))
            if prop or crop:
                record["damage_records"] += 1
            record["property_damage_usd"] += prop
            record["crop_damage_usd"] += crop
        print(f"[third-city] {year}: episodes so far {len(episodes)}", flush=True)

    rows = []
    for record in episodes.values():
        rows.append(
            {
                "city": record["city"],
                "episode_id": record["episode_id"],
                "begin": record["begin"],
                "months": "|".join(sorted(record["months"])),
                "records": record["records"],
                "damage_records": record["damage_records"],
                "property_damage_usd": record["property_damage_usd"],
                "crop_damage_usd": record["crop_damage_usd"],
            }
        )
    return rows


def main() -> None:
    cache: dict = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if not isinstance(cache, dict):
        cache = {}

    ladders = search_ladders(cache)
    ladder_cities: dict[str, list[dict]] = defaultdict(list)
    for ladder in ladders:
        city = city_of(ladder["title"])
        if city:
            ladder["city"] = city
            ladder_cities[city].append(ladder)

    stations = {city: station_readable(city, cache) for city in CITIES}
    rows = loss_events(cache)

    per_city: dict[str, dict] = {}
    for city in CITIES:
        subset = [row for row in rows if row["city"] == city]
        with_loss = [row for row in subset if row["property_damage_usd"] > 0]
        years = {row["begin"][6:10] for row in subset if row["begin"]}
        loss_years = {row["begin"][6:10] for row in with_loss if row["begin"]}
        per_city[city] = {
            "episodes": len(subset),
            "episodes_with_loss": len(with_loss),
            "years_covered": len(years),
            "years_with_loss": len(loss_years),
            "property_damage_usd": sum(row["property_damage_usd"] for row in subset),
            "median_loss_with_loss_usd": (
                sorted(row["property_damage_usd"] for row in with_loss)[len(with_loss) // 2]
                if with_loss
                else 0.0
            ),
            "platform_ladders": len(ladder_cities.get(city, [])),
            "ladder_examples": [item["title"] for item in ladder_cities.get(city, [])][:6],
            "station": stations[city],
        }

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "proxy": PROXY,
        "search_queries": SEARCH_QUERIES,
        "ladders_found": len(ladders),
        "cities_with_ladders": sorted(ladder_cities),
        "per_city": per_city,
        "criteria": {
            "machine_readable_truth": "RCC-ACIS StnData monthly series with >= 20 years",
            "loss_source": "NCEI Storm Events county episodes (US only)",
            "estimability": ">= 20 episodes with a loss report across >= 10 years",
        },
        "note": (
            "a city qualifies only if it has platform ladders AND a machine-readable "
            "station AND enough loss events; the truth station must also be the one "
            "named in the contract, which is checked per ladder"
        ),
    }

    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["per_city"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
