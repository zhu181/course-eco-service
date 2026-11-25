"""Leg-level dump of the disaster contract families used by the ecosystem-service paths.

Extends research/raw/disaster_census.py (2026-11-25) with:
  * a family rule set that includes the earthquake and volcano tags;
  * full per-leg tables (the census kept only the top 20 legs per family);
  * structural parsing of each family into the objects the estimation needs
    (city-month precipitation ladders, state-D4 drought ladders, weekly
    earthquake count ladders, annual magnitude ladders).

Writes research/raw/disaster_family_legs_20261126.json.

Usage:
    python research/raw/disaster_family_legs.py [--out PATH] [--tags precipitation,drought,earthquake,volcano]
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
UA = "Mozilla/5.0 (research census; contact via repo owner)"
PAUSE = 0.3

TAG_IDS = {
    "precipitation": 103041,
    "drought": 105721,
    "earthquake": 100184,
    "volcano": 495,
    "hydrology": 105721,
    "typhoon": 105882,
    "hurricane-season": 102186,
    "hurricanes": 85,
    "hurricane": 102023,
    "weather": 84,
    "disaster": 100676,
    "heat": 117,
    "flood": 102239,
    "wildfire": 101655,
}

RE_PRECIP_CITY = re.compile(r"precipitation in (.+?) in (.+?)\??$", re.I)
RE_PRECIP_LADDER = re.compile(r"^will (.+?) have (?:between|more than|less than)", re.I)
RE_DROUGHT_STATE = re.compile(r"will (.+?) reach d4", re.I)
RE_EQ_WEEK = re.compile(r"^how many ([\d.]+) or above earthquakes worldwide (.+?)\??$", re.I)
RE_EQ_YEAR = re.compile(r"^highest earthquake magnitude in (\d{4})\??$", re.I)


def get(url: str, tries: int = 4) -> dict:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with OPENER.open(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(url)


def search_events(query: str, cap: int = 100) -> list[dict]:
    q = urllib.parse.urlencode({"q": query, "limit_per_type": 50})
    data = get(f"https://gamma-api.polymarket.com/public-search?{q}", tries=2)
    return (data.get("events") or [])[:cap]


def events_for_tag(tag_id: int, closed: bool, cap: int = 1200) -> list[dict]:
    out: list[dict] = []
    offset = 0
    while len(out) < cap:
        q = urllib.parse.urlencode(
            {
                "tag_id": tag_id,
                "closed": str(closed).lower(),
                "limit": 50,
                "offset": offset,
            }
        )
        data = get(f"https://gamma-api.polymarket.com/events?{q}")
        if not data:
            break
        out.extend(data)
        offset += 50
        time.sleep(PAUSE)
    return out[:cap]


def leg_of(event: dict, market: dict) -> dict:
    tokens = market.get("clobTokenIds")
    if isinstance(tokens, str):
        try:
            tokens = json.loads(tokens)
        except json.JSONDecodeError:
            tokens = []
    return {
        "event_title": event.get("title"),
        "event_slug": event.get("slug"),
        "tag": event.get("_tag_slug"),
        "question": market.get("question"),
        "slug": market.get("slug"),
        "group": market.get("groupItemTitle") or market.get("question"),
        "volume": float(market.get("volume") or 0),
        "liquidity": float(market.get("liquidity") or 0),
        "bestBid": market.get("bestBid"),
        "bestAsk": market.get("bestAsk"),
        "closed": market.get("closed"),
        "active": market.get("active"),
        "negRisk": event.get("negRisk"),
        "endDate": market.get("endDate") or event.get("endDate"),
        "startDate": market.get("startDate") or event.get("startDate"),
        "resolutionSource": market.get("resolutionSource"),
        "tokens": tokens or [],
    }


def collect(tag_slugs: list[str], queries: list[str] | None = None) -> list[dict]:
    events: list[dict] = []
    seen: set[str] = set()
    for slug in tag_slugs:
        tag_id = TAG_IDS[slug]
        for closed in (False, True):
            for ev in events_for_tag(tag_id, closed):
                key = ev.get("id")
                if key in seen:
                    continue
                seen.add(key)
                ev["_tag_slug"] = slug
                events.append(ev)
            print(f"  {slug} closed={closed}: cumulative {len(events)}")
    for query in queries or []:
        for ev in search_events(query):
            key = ev.get("id")
            if key in seen:
                continue
            seen.add(key)
            ev["_tag_slug"] = f"search:{query}"
            events.append(ev)
        time.sleep(PAUSE)
        print(f"  search:{query}: cumulative {len(events)}")
    return events


def structure(events: list[dict]) -> dict:
    """Turn raw events into the family objects the estimation plans need."""
    precip_events: dict[str, dict] = {}
    drought_events: dict[str, dict] = {}
    eq_week: dict[str, dict] = {}
    eq_year: dict[str, dict] = {}
    other: list[dict] = []

    for ev in events:
        title = (ev.get("title") or "").strip()
        legs = [
            leg_of(ev, m)
            for m in (ev.get("markets") or [])
        ]
        if not legs:
            continue
        m = RE_PRECIP_CITY.search(title)
        if m:
            city, month = m.group(1).strip(), m.group(2).strip()
            precip_events.setdefault(
                city,
                {
                    "city": city,
                    "months": {},
                    "resolution_sources": defaultdict(int),
                },
            )[ "months"].setdefault(
                month,
                {
                    "month": month,
                    "event_title": title,
                    "negRisk": ev.get("negRisk"),
                    "legs": [],
                    "volume": 0.0,
                    "resolution_sources": defaultdict(int),
                },
            )
            rec = precip_events[city]["months"][month]
            rec["legs"].extend(legs)
            rec["volume"] += sum(l["volume"] for l in legs)
            for l in legs:
                src = (l["resolutionSource"] or "").split("?")[0]
                if src:
                    rec["resolution_sources"][src] += 1
                precip_events[city]["resolution_sources"][src] += 1
            continue
        m = RE_DROUGHT_STATE.search(title)
        if m:
            state = m.group(1).strip()
            drought_events.setdefault(
                state, {"state": state, "ladders": [], "resolution_sources": defaultdict(int)}
            )
            drought_events[state]["ladders"].append(
                {
                    "event_title": title,
                    "negRisk": ev.get("negRisk"),
                    "volume": sum(l["volume"] for l in legs),
                    "legs": legs,
                }
            )
            for l in legs:
                src = (l["resolutionSource"] or "").split("?")[0]
                if src:
                    drought_events[state]["resolution_sources"][src] += 1
            continue
        m = RE_EQ_WEEK.search(title)
        if m:
            threshold, window = m.group(1), m.group(2).strip()
            key = f"M{threshold}|{window}"
            eq_week.setdefault(
                key,
                {
                    "threshold": float(threshold),
                    "window": window,
                    "negRisk": ev.get("negRisk"),
                    "volume": 0.0,
                    "legs": [],
                },
            )
            eq_week[key]["legs"].extend(legs)
            eq_week[key]["volume"] += sum(l["volume"] for l in legs)
            continue
        m = RE_EQ_YEAR.search(title)
        if m:
            year = m.group(1)
            eq_year.setdefault(
                year,
                {
                    "year": year,
                    "negRisk": ev.get("negRisk"),
                    "volume": 0.0,
                    "legs": [],
                },
            )
            eq_year[year]["legs"].extend(legs)
            eq_year[year]["volume"] += sum(l["volume"] for l in legs)
            continue
        other.append({"event_title": title, "tag": ev.get("_tag_slug"), "legs": legs})

    return {
        "precipitation_cities": precip_events,
        "drought_states": drought_events,
        "earthquake_weekly": eq_week,
        "earthquake_annual_magnitude": eq_year,
        "unclassified": other,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="research/raw/disaster_family_legs_20261126.json")
    ap.add_argument("--tags", default="precipitation,drought,earthquake,volcano")
    ap.add_argument(
        "--search",
        default="",
        help="comma separated public-search queries, e.g. 'drought monitor,river level'",
    )
    args = ap.parse_args()
    tag_slugs = [t.strip() for t in args.tags.split(",") if t.strip()]
    queries = [q.strip() for q in args.search.split(",") if q.strip()]

    events = collect(tag_slugs, queries)
    print(f"events: {len(events)}")
    st = structure(events)

    cities = st["precipitation_cities"]
    print(f"\nprecipitation cities: {len(cities)}")
    for city, rec in sorted(cities.items()):
        months = rec["months"]
        print(
            f"  {city:22s} months={len(months):3d} volume={sum(m['volume'] for m in months.values()):>12,.0f}"
            f" sources={dict(list(rec['resolution_sources'].items())[:2])}"
        )

    states = st["drought_states"]
    print(f"\ndrought states: {len(states)}")
    for state, rec in sorted(states.items()):
        print(
            f"  {state:22s} ladders={len(rec['ladders']):3d} "
            f"volume={sum(l['volume'] for l in rec['ladders']):>12,.0f} "
            f"sources={dict(list(rec['resolution_sources'].items())[:2])}"
        )

    weeks = st["earthquake_weekly"]
    print(f"\nearthquake weekly count ladders: {len(weeks)}")
    for key, rec in sorted(weeks.items(), key=lambda kv: kv[1]["window"]):
        print(
            f"  M{rec['threshold']:<4} {rec['window']:34s} legs={len(rec['legs']):2d} "
            f"vol={rec['volume']:>10,.0f} negRisk={rec['negRisk']}"
        )

    years = st["earthquake_annual_magnitude"]
    print(f"\nearthquake annual magnitude ladders: {len(years)}")
    for year, rec in years.items():
        print(
            f"  {year} legs={len(rec['legs'])} vol={rec['volume']:,.0f} negRisk={rec['negRisk']}"
        )

    out = {
        "generated_at": "2026-11-26",
        "proxy": PROXY,
        "tags": tag_slugs,
        "search_queries": queries,
        "n_events": len(events),
        "structure": st,
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
