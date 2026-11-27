"""Event-level view of county flood damage: one observation per storm episode.

The monthly aggregation in ``urban_flood_damage_panel.py`` collapses damage to
county-months.  That view hides the structure that matters for a regression:
several county records belong to the same storm episode, and an episode spans
one or more months.  This script rebuilds the damage table at episode level so
the sample size for an event-level damage model can be counted directly.

Grouping key: ``EPISODE_ID`` together with the state, because NWS assigns one
episode number per storm per state.  County property and crop damage inside an
episode are summed (they are distinct county-level estimates of the same
storm), and the episode's start date is the minimum ``BEGIN_DATE_TIME``.

Usage::

    python research/raw/flood_event_dedup.py --cities "New York" "Seattle"
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "flood_events_episode.csv"
INDEX = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
DETAILS_RE = re.compile(r"StormEvents_details-ftp_v1\.0_d(\d{4})_c(\d{8})\.csv\.gz")

FLOOD_TYPES = {
    "Flood",
    "Flash Flood",
    "Heavy Rain",
    "Storm Surge",
    "Hurricane (Typhoon)",
}

CITIES = {
    "New York": ("NEW YORK", ("NEW YORK", "KINGS", "QUEENS", "BRONX", "RICHMOND")),
    "Seattle": ("WASHINGTON", ("KING", "PIERCE", "SNOHOMISH")),
}

_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
_opener.addheaders = [("User-Agent", UA)]


def get(url: str) -> bytes:
    return _opener.open(urllib.request.Request(url), timeout=300).read()


def latest_details_files() -> dict[int, str]:
    index = get(INDEX).decode("utf-8", "replace")
    best: dict[int, tuple[str, str]] = {}
    for match in DETAILS_RE.finditer(index):
        year = int(match.group(1))
        stamp = match.group(2)
        name = match.group(0)
        if year not in best or stamp > best[year][0]:
            best[year] = (stamp, name)
    return {year: name for year, (_, name) in best.items()}


def money(value: str) -> float:
    text = (value or "").strip().upper()
    if not text or text in {"0.00K", "0K", "0.00M"}:
        return 0.0
    if text.endswith("K"):
        return float(text[:-1]) * 1e3
    if text.endswith("M"):
        return float(text[:-1]) * 1e6
    if text.endswith("B"):
        return float(text[:-1]) * 1e9
    try:
        return float(text)
    except ValueError:
        return 0.0


def month_key(value: str) -> str:
    for fmt in ("%m-%d-%y %H:%M", "%m-%d-%Y %H:%M", "%m-%d-%y"):
        try:
            return datetime.strptime(value.strip(), fmt).strftime("%Y-%m")
        except ValueError:
            continue
    return ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cities", nargs="*", default=list(CITIES))
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args()

    files = latest_details_files()
    episodes: dict[tuple[str, str, str], dict] = defaultdict(
        lambda: {
            "city": "",
            "state": "",
            "episode_id": "",
            "event_types": set(),
            "counties": set(),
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
        payload = gzip.decompress(get(INDEX + name)).decode("utf-8", "replace")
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
            episode = row.get("EPISODE_ID", "")
            key = (city, state, episode)
            record = episodes[key]
            record["city"] = city
            record["state"] = state
            record["episode_id"] = episode
            record["event_types"].add(row.get("EVENT_TYPE", ""))
            record["counties"].add(county)
            record["records"] += 1
            begin = row.get("BEGIN_DATE_TIME", "")
            month = month_key(begin)
            if month:
                record["months"].add(month)
            if not record["begin"] or (begin and begin < record["begin"]):
                record["begin"] = begin
            prop = money(row.get("DAMAGE_PROPERTY", ""))
            crop = money(row.get("DAMAGE_CROPS", ""))
            if prop or crop:
                record["damage_records"] += 1
            record["property_damage_usd"] += prop
            record["crop_damage_usd"] += crop
        print(f"[flood-events] {year}: episodes so far {len(episodes)}", flush=True)

    rows = []
    for record in episodes.values():
        rows.append(
            {
                "city": record["city"],
                "state": record["state"],
                "episode_id": record["episode_id"],
                "begin": record["begin"],
                "months": "|".join(sorted(record["months"])),
                "event_types": "|".join(sorted(record["event_types"])),
                "counties": "|".join(sorted(record["counties"])),
                "records": record["records"],
                "damage_records": record["damage_records"],
                "property_damage_usd": record["property_damage_usd"],
                "crop_damage_usd": record["crop_damage_usd"],
            }
        )
    rows.sort(key=lambda r: (r["city"], r["begin"]))

    out = Path(args.out)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"[flood-events] wrote {out} rows={len(rows)}")

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "grouping": "state + EPISODE_ID",
        "cities": args.cities,
        "episodes": len(rows),
        "by_city": {},
    }
    for city in args.cities:
        subset = [r for r in rows if r["city"] == city]
        with_damage = [r for r in subset if r["property_damage_usd"] > 0 or r["crop_damage_usd"] > 0]
        summary["by_city"][city] = {
            "episodes": len(subset),
            "episodes_with_damage": len(with_damage),
            "property_damage_usd": sum(r["property_damage_usd"] for r in subset),
            "crop_damage_usd": sum(r["crop_damage_usd"] for r in subset),
            "multi_county_episodes": sum(1 for r in subset if "|" in r["counties"]),
            "multi_month_episodes": sum(1 for r in subset if "|" in r["months"]),
            "identical_county_damage_duplicates": sum(
                1
                for r in subset
                if r["damage_records"] > 1
            ),
        }
    summary_path = out.with_name(out.stem + "_summary.json")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
