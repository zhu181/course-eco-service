"""Path I probe: the "first snow" contract family.

Question: can the settlement truth of the snow families be rebuilt from a
machine-readable source, and does the contract structure survive the
ecosystem-service reading (snowpack -> water supply / runoff timing)?

Sources
-------
* gamma-api.polymarket.com  -- event + leg prices / resolution
* RCC-ACIS StnData           -- daily snowfall for the NWS stations of the
                                four named cities (elems=snow)

Everything is stdlib-only; the network goes through the local proxy.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""
if PROXY:
    os.environ.setdefault("HTTPS_PROXY", PROXY)
    os.environ.setdefault("HTTP_PROXY", PROXY)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
CACHE = Path("research/_cache/acis_snow")
OUT = Path("research/raw/snow_first_probe")

# NWS climate-report stations used by the contract rules.
STATIONS = {
    "Chicago": "USW00094846",  # Chicago O'Hare Intl AP
    "New York City": "USW00094728",  # NYC Central Park
    "Detroit": "USW00014820",  # Detroit City
    "St. Louis": "USW00013994",  # St. Louis Lambert Intl AP
}
INCH = 25.4  # mm per inch (ACIS reports US snowfall in inches)


def get(url: str, cache: Path | None = None) -> bytes:
    if cache is not None and cache.exists():
        return cache.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(raw)
    return raw


def acis_daily(sid: str, start: str, end: str) -> list[dict]:
    """Daily snowfall (mm) for one station; ACIS returns a list of pairs."""
    url = (
        "https://data.rcc-acis.org/StnData"
        f"?sid={sid}&sdate={start}&edate={end}&elems=snow&output=json"
    )
    cache = CACHE / f"{sid}_{start}_{end}.json"
    data = json.loads(get(url, cache).decode("utf-8"))
    rows = []
    for row in data.get("data", []):
        d, meta = row[0], row[1]
        value = None
        if isinstance(meta, dict) and "snow" in meta:
            value = meta["snow"]
        elif isinstance(meta, list) and meta:
            value = meta[0]
        elif isinstance(meta, (int, float, str)):
            value = meta
        if value is None:
            continue
        if isinstance(value, str):
            value = value.strip()
            if value in ("", "M", "NA"):
                value = None
            elif value == "T":
                value = "T"
            else:
                try:
                    value = float(value)
                except ValueError:
                    value = None
        rows.append({"date": d, "snow": value})
    return rows


def first_snow(rows: list[dict], threshold_mm: float) -> dict:
    """First day with snowfall >= threshold; 'T' (trace) is counted separately."""
    trace_days = []
    for row in rows:
        val = row["snow"]
        if isinstance(val, str):
            if val == "T":
                trace_days.append(row["date"])
            continue
        if val is not None and val >= threshold_mm:
            return {"date": row["date"], "value_mm": val, "trace_days": trace_days}
    return {"date": None, "value_mm": None, "trace_days": trace_days}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # --- gamma: the closed partition event -------------------------------
    slug = "where-will-it-snow-first"
    raw = get(f"https://gamma-api.polymarket.com/events?slug={slug}")
    events = json.loads(raw.decode("utf-8"))
    event = events[0] if isinstance(events, list) and events else {}
    markets = event.get("markets", [])

    legs = []
    for m in markets:
        prices = m.get("outcomePrices")
        if isinstance(prices, str):
            try:
                prices = json.loads(prices)
            except json.JSONDecodeError:
                prices = []
        labels = m.get("outcomes")
        if isinstance(labels, str):
            try:
                labels = json.loads(labels)
            except json.JSONDecodeError:
                labels = []
        legs.append(
            {
                "question": m.get("question"),
                "groupItemTitle": m.get("groupItemTitle"),
                "labels": labels,
                "outcomePrices": prices,
                "volume": m.get("volume"),
                "endDate": m.get("endDate"),
                "startDate": m.get("startDate"),
                "description": (m.get("description") or "")[:400],
            }
        )

    # --- truth: first day with >= 0.1 in snowfall, per city --------------
    truth = {}
    for city, sid in STATIONS.items():
        rows = acis_daily(sid, "2025-07-01", "2026-05-01")
        hit = first_snow(rows, 0.1)
        trace_only = first_snow(rows, 1e9)  # never reached -> trace days only
        truth[city] = {
            "station": sid,
            "n_days": len(rows),
            "first_ge_0.1in_mm": hit["date"],
            "first_ge_0.1in_value": hit["value_mm"],
            "first_ge_0.1in_value_in": hit["value_mm"],
            "trace_days": hit["trace_days"],
            "trace_days_count": len(trace_only["trace_days"]),
            "trace_days_sample": trace_only["trace_days"][:10],
            "non_null_sample": [
                {"date": r["date"], "snow": r["snow"],
                 "in": r["snow"]}
                for r in rows
                if isinstance(r["snow"], (int, float)) and r["snow"] > 0
            ][:12],
        }

    result = {
        "event": {
            "title": event.get("title"),
            "startDate": event.get("startDate"),
            "endDate": event.get("endDate"),
            "volume": event.get("volume"),
            "description": (event.get("description") or "")[:2000],
        },
        "legs": legs,
        "truth": truth,
    }
    (OUT / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("event:", result["event"]["title"], "| end", result["event"]["endDate"])
    for leg in legs:
        print("  leg:", leg["groupItemTitle"], "| prices", leg["outcomePrices"], "| vol", leg["volume"])
    for city, t in truth.items():
        print(
            f"  truth {city}: first>=0.1in = {t['first_ge_0.1in_mm']}"
            f" ({t['first_ge_0.1in_value_in']} in), trace days {t['trace_days_count']} {t['trace_days_sample']}"
        )


if __name__ == "__main__":
    sys.exit(main())
