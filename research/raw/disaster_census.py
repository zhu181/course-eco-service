"""Live census of natural-disaster contract families on Polymarket.

Runs through an HTTP proxy (flclash on 127.0.0.1:7890) because the sandbox
cannot reach gamma-api/clob directly.

Writes research/raw/disaster_census_20261125.json and prints a summary table.

Usage:
    python research/raw/disaster_census.py [--out PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
import urllib.parse
import urllib.request
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
UA = "Mozilla/5.0 (research census; contact via repo owner)"
PAUSE = 0.35

# tag slugs worth measuring for the "natural disaster contract" route
TAG_SLUGS = [
    "hurricane",
    "hurricanes",
    "hurricane-season",
    "typhoon",
    "precipitation",
    "flood",
    "drought",
    "wildfire",
    "earthquake",
    "volcano",
    "disaster",
    "weather",
    "heat",
]

SEARCH_QUERIES = [
    "typhoon landfall",
    "hurricane landfall",
    "named storms",
    "tropical cyclone",
    "drought monitor",
    "wildfire acres",
    "earthquake magnitude",
    "volcano eruption",
    "river level",
    "rainfall",
]

FAMILY_RULES = [
    (
        "season_count",
        r"(how many|#\s*of)\s*(named storms|hurricanes|tropical cyclones|storms|depressions)\b.*"
        r"(hurricane season|hurricane seasons|typhoon season|tropical cyclone season|season)",
    ),
    ("landfall_count", r"(how many).*(landfall|make landfall|strike|hit)"),
    ("landfall_event", r"(where will|will).*(make landfall|landfall|hit).*(coast|state|country|city)"),
    ("hurricane_other", r"(hurricane|storm|named storm|tropical cyclone|typhoon)"),
    ("extreme_precip", r"(precipitation|rainfall|rain|inches of rain|flood)"),
    ("drought", r"(drought|drought monitor|d4|d0)"),
    ("wildfire", r"(wildfire|fire)"),
    ("hydrology", r"(river|stream flow|reservoir|water level|lake|rhine|danube|flood)"),
]


def get(url: str, tries: int = 4) -> dict:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with OPENER.open(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(url)


def tag_map() -> dict[str, int]:
    out: dict[str, int] = {}
    for slug in TAG_SLUGS:
        try:
            data = get(f"https://gamma-api.polymarket.com/tags/slug/{slug}", tries=2)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, dict) and data.get("id"):
            out[slug] = data["id"]
        time.sleep(PAUSE)
    return out


def search_events(query: str, cap: int = 100) -> list[dict]:
    q = urllib.parse.urlencode({"q": query, "limit_per_type": 50})
    data = get(f"https://gamma-api.polymarket.com/public-search?{q}", tries=2)
    return (data.get("events") or [])[:cap]


def events_for_tag(tag_id: int, closed: bool, cap: int) -> list[dict]:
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


def classify(title: str) -> str | None:
    low = title.lower()
    for name, pattern in FAMILY_RULES:
        if re.search(pattern, low):
            return name
    return None


def hist_span(token: str) -> tuple[int | None, str | None, str | None]:
    url = (
        "https://clob.polymarket.com/prices-history?market="
        f"{token}&interval=max&fidelity=1440"
    )
    try:
        data = get(url, tries=2)
    except Exception:  # noqa: BLE001
        return None, None, None
    hist = data.get("history") or []
    if not hist:
        return None, None, None
    times = [h["t"] for h in hist]
    return len(hist), times[0], times[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="research/raw/disaster_census_20261125.json")
    args = ap.parse_args()

    tags = tag_map()
    time.sleep(PAUSE)
    wanted = {slug: tags.get(slug) for slug in TAG_SLUGS}
    print("tag ids:", json.dumps(wanted, indent=0))

    events: list[dict] = []
    seen: set[str] = set()
    for slug, tag_id in wanted.items():
        if tag_id is None:
            continue
        for closed in (False, True):
            got = events_for_tag(tag_id, closed, cap=600)
            for ev in got:
                key = ev.get("id")
                if key in seen:
                    continue
                seen.add(key)
                ev["_tag_slug"] = slug
                events.append(ev)
            print(f"  {slug} closed={closed}: {len(got)}")

    for query in SEARCH_QUERIES:
        for ev in search_events(query):
            key = ev.get("id")
            if key in seen:
                continue
            seen.add(key)
            ev["_tag_slug"] = f"search:{query}"
            events.append(ev)
        time.sleep(PAUSE)

    # keep only disaster-relevant events, assign family
    families: dict[str, list[dict]] = {}
    for ev in events:
        fam = classify(ev.get("title", ""))
        if fam is None:
            continue
        fam = "drought" if fam == "drought" else fam
        families.setdefault(fam, []).append(ev)

    report: dict = {"tag_ids": wanted, "families": {}}
    for fam, evs in sorted(families.items()):
        legs: list[dict] = []
        volume = 0.0
        open_legs = 0
        sources: dict[str, int] = {}
        years: set[str] = set()
        for ev in evs:
            for m in ev.get("markets", []) or []:
                try:
                    vol = float(m.get("volume") or 0)
                except (TypeError, ValueError):
                    vol = 0.0
                volume += vol
                if not m.get("closed"):
                    open_legs += 1
                src = (m.get("resolutionSource") or "").split("?")[0]
                sources[src] = sources.get(src, 0) + 1
                tokens = m.get("clobTokenIds")
                if isinstance(tokens, str):
                    try:
                        tokens = json.loads(tokens)
                    except json.JSONDecodeError:
                        tokens = []
                legs.append(
                    {
                        "event_title": ev.get("title"),
                        "event_slug": ev.get("slug"),
                        "tag": ev.get("_tag_slug"),
                        "question": m.get("question"),
                        "slug": m.get("slug"),
                        "group": m.get("groupItemTitle") or m.get("question"),
                        "volume": vol,
                        "liquidity": float(m.get("liquidity") or 0),
                        "bestBid": m.get("bestBid"),
                        "bestAsk": m.get("bestAsk"),
                        "closed": m.get("closed"),
                        "active": m.get("active"),
                        "negRisk": ev.get("negRisk"),
                        "endDate": m.get("endDate") or ev.get("endDate"),
                        "startDate": m.get("startDate") or ev.get("startDate"),
                        "resolutionSource": m.get("resolutionSource"),
                        "tokens": tokens or [],
                    }
                )
                end = (m.get("endDate") or ev.get("endDate") or "")[:4]
                if end.isdigit():
                    years.add(end)
        spreads = []
        for leg in legs:
            try:
                spreads.append(float(leg["bestAsk"]) - float(leg["bestBid"]))
            except (TypeError, ValueError):
                pass
        top = sorted(legs, key=lambda x: -x["volume"])[:20]
        for leg in top:
            tok = leg["tokens"][0] if leg["tokens"] else None
            if tok:
                n, first, last = hist_span(tok)
                leg["hist_points"] = n
                leg["hist_first"] = first
                leg["hist_last"] = last
                time.sleep(PAUSE)
        spans = [l["hist_points"] for l in top if l.get("hist_points")]
        report["families"][fam] = {
            "events": len(evs),
            "legs": len(legs),
            "volume_usd": round(volume, 2),
            "open_legs": open_legs,
            "median_spread": round(statistics.median(spreads), 4) if spreads else None,
            "years": sorted(years),
            "resolution_sources": dict(sorted(sources.items(), key=lambda kv: -kv[1])[:12]),
            "top_legs": top,
        }
        f = report["families"][fam]
        print(
            f"{fam:16s} events={f['events']:4d} legs={f['legs']:5d} "
            f"vol={f['volume_usd']:>14,.0f} open={f['open_legs']:4d} "
            f"spread={f['median_spread']} hist_med={statistics.median(spans) if spans else None}"
        )

    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
