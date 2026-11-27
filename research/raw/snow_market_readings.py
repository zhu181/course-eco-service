"""Path I: reading analysis for the "Where will it snow first?" contract.

The settlement truth is rebuilt from RCC-ACIS daily snowfall (inches, trace
flagged as "T"). The contract asks for the first listed city that records a
daily snowfall of at least 0.1 inches *after the market was created*, with
tie-breaks: same day -> highest snowfall that day -> alphabetical.

Outputs
-------
research/raw/snow_market_readings/legs.csv     one row per reading
research/raw/snow_market_readings/summary.json
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, "src")
from course_eco_service.pipeline.collect import fetch_price_history, yes_token_id  # noqa: E402

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
CACHE = Path("research/_cache/acis_snow")
OUT = Path("research/raw/snow_market_readings")

STATIONS = {
    "Chicago": "USW00094846",  # Chicago O'Hare Intl AP
    "New York City": "USW00094728",  # NYC Central Park
    "Detroit": "USW00014820",  # Detroit City
    "St. Louis": "USW00013994",  # St. Louis Lambert Intl AP
}
THRESHOLD_IN = 0.1
CLIMATOLOGY_YEARS = range(2016, 2026)
TOLERANCE = 0.15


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


def acis_snow(sid: str, start: str, end: str) -> list[dict]:
    """Daily snowfall (inches). 'T' marks a trace; missing values are dropped."""
    url = (
        "https://data.rcc-acis.org/StnData"
        f"?sid={sid}&sdate={start}&edate={end}&elems=snow&output=json"
    )
    cache = CACHE / f"{sid}_{start}_{end}.json"
    data = json.loads(get(url, cache).decode("utf-8"))
    rows = []
    for row in data.get("data", []):
        d, raw = row[0], row[1]
        if isinstance(raw, dict):
            raw = raw.get("snow")
        elif isinstance(raw, list) and raw:
            raw = raw[0]
        if raw is None:
            continue
        if isinstance(raw, str):
            raw = raw.strip()
            if raw == "":
                continue
            if raw == "T":
                rows.append({"date": d, "snow": "T"})
                continue
            try:
                raw = float(raw)
            except ValueError:
                continue
        rows.append({"date": d, "snow": raw})
    return rows


def first_qualifying(rows: list[dict], after: str) -> tuple[str | None, float | None]:
    """First day on/after `after` with snowfall >= threshold, and that day's value."""
    for row in rows:
        if row["date"] < after:
            continue
        val = row["snow"]
        if isinstance(val, str):
            continue
        if val >= THRESHOLD_IN:
            return row["date"], val
    return None, None


def resolve_winner(per_city: dict[str, tuple[str | None, float | None]]) -> str | None:
    """Apply the contract tie-breaks: earliest day, then highest snowfall."""
    hits = {c: (d, v) for c, (d, v) in per_city.items() if d}
    if not hits:
        return None
    first_day = min(d for d, _ in hits.values())
    tied = {c: v for c, (d, v) in hits.items() if d == first_day}
    if len(tied) == 1:
        return next(iter(tied))
    best = max(tied.values())
    if sum(1 for v in tied.values() if v == best) == 1:
        return next(c for c, v in tied.items() if v == best)
    return sorted(tied)[0]  # alphabetical


def last_price_before(history: list[dict], cutoff_ts: int) -> float | None:
    points = [p for p in history if p.get("t", 0) <= cutoff_ts]
    if not points:
        return None
    return points[-1].get("p")


def multiclass_brier(probs: list[float], realised: int) -> float:
    """Sum-form multiclass Brier (same convention as pipeline.implied)."""
    total = 0.0
    for p, cls in zip(probs, range(len(probs))):
        total += (p - (1.0 if cls == realised else 0.0)) ** 2
    return total


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    raw = get("https://gamma-api.polymarket.com/events?slug=where-will-it-snow-first")
    events = json.loads(raw.decode("utf-8"))
    event = events[0]
    markets = event.get("markets", [])

    labels = [m.get("groupItemTitle") for m in markets]
    order = sorted(range(len(labels)), key=lambda i: labels[i])
    labels_sorted = [labels[i] for i in order]

    # --- truth for the 2025-26 season (market created 2025-11-21) --------
    created = event.get("startDate", "")[:10]
    per_city = {}
    for city, sid in STATIONS.items():
        rows = acis_snow(sid, "2025-11-01", "2026-05-02")
        per_city[city] = first_qualifying(rows, created)
    truth_winner = resolve_winner(per_city)

    # --- climatology: same race in earlier seasons ------------------------
    clim_counts: dict[str, int] = {c: 0 for c in STATIONS}
    clim_years = 0
    for year in CLIMATOLOGY_YEARS:
        season_start = f"{year}-11-01"
        season_end = f"{year + 1}-05-02"
        per_city_y = {}
        ok = True
        for city, sid in STATIONS.items():
            rows = acis_snow(sid, season_start, season_end)
            per_city_y[city] = first_qualifying(rows, f"{year}-11-21")
            if per_city_y[city][0] is None:
                ok = False
        if not ok:
            continue
        clim_years += 1
        win = resolve_winner(per_city_y)
        if win:
            clim_counts[win] += 1
    clim_total = sum(clim_counts.values()) or 1
    clim_probs = [clim_counts.get(c, 0) / clim_total for c in labels_sorted]

    # --- prices -----------------------------------------------------------
    leg_prices: dict[str, list[dict]] = {}
    for m in markets:
        label = m.get("groupItemTitle")
        token = yes_token_id(m)
        leg_prices[label] = fetch_price_history(token) if token else []

    def price_vector(cutoff_ts: int) -> list[float | None]:
        vec = []
        for m in markets:
            label = m.get("groupItemTitle")
            hist = leg_prices.get(label, [])
            vec.append(last_price_before(hist, cutoff_ts))
        return [vec[i] for i in order]

    def ts(text: str) -> int:
        return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())

    first_prices = [
        min((h["t"] for h in leg_prices.get(m.get("groupItemTitle"), []) if h.get("t")), default=None)
        for m in markets
    ]
    earliest = min([t_ for t_ in first_prices if t_ is not None], default=None)

    readings = {
        "earliest_price": earliest,
        "before_first_snow": ts(f"{per_city[truth_winner][0]}T00:00:00Z") - 3600
        if truth_winner and per_city[truth_winner][0]
        else ts(event["startDate"]),
        "resolution": ts(event["endDate"]) - 1,
    }

    rows = []
    for name, cutoff in readings.items():
        vec = price_vector(cutoff)
        priced = [v for v in vec if v is not None]
        price_sum = sum(priced)
        coherent = bool(priced) and abs(price_sum - 1.0) <= TOLERANCE
        realised = labels_sorted.index(truth_winner) if truth_winner in labels_sorted else None
        # Legs that never traded carry price 0; the score uses the full class set.
        scored_vec = [0.0 if v is None else v for v in vec]
        brier = multiclass_brier(scored_vec, realised) if realised is not None else None
        rows.append(
            {
                "reading": name,
                "cutoff_utc": datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat(),
                "n_priced_legs": len(priced),
                "price_sum": round(price_sum, 6),
                "coherent": coherent,
                "market_brier": brier,
                "scored_vector": {c: (0.0 if v is None else v) for c, v in zip(labels_sorted, vec)},
                "unpriced_legs": [c for c, v in zip(labels_sorted, vec) if v is None],
                "climatology_brier": (
                    multiclass_brier(clim_probs, realised) if realised is not None else None
                ),
                "prices": {c: v for c, v in zip(labels_sorted, vec)},
            }
        )

    result = {
        "event": {
            "title": event.get("title"),
            "created": event.get("startDate"),
            "end": event.get("endDate"),
            "volume": event.get("volume"),
        },
        "truth": {
            "market_created": created,
            "per_city_first_qualifying_day": {
                c: {"date": d, "inches": v} for c, (d, v) in per_city.items()
            },
            "winner": truth_winner,
            "climatology_years_used": clim_years,
            "climatology_counts": clim_counts,
        },
        "readings": rows,
    }
    (OUT / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    header = "reading,cutoff,n_priced_legs,price_sum,coherent,market_brier,climatology_brier\n"
    lines = [
        f"{r['reading']},{r['cutoff_utc']},{r['n_priced_legs']},{r['price_sum']},"
        f"{r['coherent']},{'' if r['market_brier'] is None else round(r['market_brier'], 6)},"
        f"{'' if r['climatology_brier'] is None else round(r['climatology_brier'], 6)}"
        for r in rows
    ]
    (OUT / "legs.csv").write_text(header + "\n".join(lines) + "\n", encoding="utf-8")

    print("truth winner:", truth_winner, per_city)
    print("climatology:", clim_counts, "years", clim_years)
    for r in rows:
        print(
            f"  {r['reading']}: legs={r['n_priced_legs']} sum={r['price_sum']} "
            f"coherent={r['coherent']} brier={r['market_brier']} clim={r['climatology_brier']}"
        )
        print("     ", r["prices"])


if __name__ == "__main__":
    sys.exit(main())
