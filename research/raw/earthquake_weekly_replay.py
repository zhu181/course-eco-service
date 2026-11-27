"""Replay the weekly worldwide-earthquake count ladders against USGS truth.

The family is the strongest structural analogue of the Atlantic hurricane
season count ladders already in the main pipeline: a neg-risk ladder over a
single physical quantity (the number of earthquakes above a magnitude
threshold in a one-week window), settled by a machine-readable public
source (USGS FDSN).  This script

* rebuilds the truth count for every settled window with the FDSN ``count``
  endpoint, using the contract's own window definition (12:00 AM ET to
  11:59 PM ET on the printed dates);
* checks the market's settled bucket against that count;
* estimates the implied distribution from the last CLOB print strictly
  before settlement, normalises it multiplicatively, and applies the same
  price-coherence gate used for the drought family;
* compares the implied distribution with a ten-year weekly climatology
  (2016-2025) built from the same endpoint.

Usage::

    python research/raw/earthquake_weekly_replay.py
"""

from __future__ import annotations

import csv
import json
import math
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
LEGS_FILE = ROOT / "disaster_family_legs_20261126.json"
OUT_CSV = ROOT / "earthquake_weekly_replay.csv"
OUT_SUMMARY = ROOT / "earthquake_weekly_replay_summary.json"
CACHE = ROOT / "earthquake_truth_cache.json"

# US Eastern time.  DST ends on the first Sunday of November (2026-11-01).
DST_END = datetime(2026, 11, 1).date()
COHERENCE_TOLERANCE = 0.15
CLIMATOLOGY_YEARS = range(2016, 2026)

_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
_opener.addheaders = [("User-Agent", UA)]


def get(url: str) -> bytes:
    return _opener.open(urllib.request.Request(url), timeout=90).read()


def get_json(url: str):
    return json.loads(get(url).decode("utf-8", "replace"))


# --------------------------------------------------------------------------
# window helpers


def eastern_offset(date) -> int:
    """Offset in hours from UTC for US Eastern time on ``date``."""
    return -4 if date < DST_END else -5


def window_bounds(start: datetime, end: datetime) -> tuple[str, str]:
    """ISO instants for 12:00 AM ET .. 11:59:59 PM ET on the two dates.

    ``start`` is the 00:00 ET instant of the first day and ``end`` is the
    23:59:59 ET instant of the last day, both expressed in UTC.
    """
    start_utc = start + timedelta(hours=-eastern_offset(start.date()))
    end_utc = (
        end
        + timedelta(days=1)
        + timedelta(hours=-eastern_offset(end.date()))
        - timedelta(seconds=1)
    )
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return start_utc.strftime(fmt), end_utc.strftime(fmt)


_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}

_WINDOW = re.compile(
    r"(?P<m1>[A-Z][a-z]+)\s+(?P<d1>\d{1,2})\s*-\s*(?P<m2>[A-Z][a-z]+)\s+(?P<d2>\d{1,2})"
)


def parse_window(text: str, year: int) -> tuple[datetime, datetime]:
    match = _WINDOW.search(text)
    if not match:
        raise ValueError(f"cannot parse window: {text}")
    m1 = _MONTHS[match.group("m1").lower()]
    m2 = _MONTHS[match.group("m2").lower()]
    start = datetime(year, m1, int(match.group("d1")))
    end = datetime(year, m2, int(match.group("d2")))
    return start, end


# --------------------------------------------------------------------------
# ladder labels


def bucket_bounds(label: str) -> tuple[float | None, float | None]:
    """Inclusive integer bounds for an earthquake count label."""
    text = label.strip().lower()
    if text.startswith("≤") or text.startswith("<="):
        return 0.0, float(text[1:].strip())
    if text.startswith("more than"):
        return float(text.split()[-1]) + 1.0, None
    if text.isdigit():
        value = float(text)
        return value, value
    return None, None


def bucket_index(value: float, bounds: list[tuple[float | None, float | None]]):
    for index, (lower, upper) in enumerate(bounds):
        if lower is not None and value < lower:
            return None
        if upper is not None and value > upper:
            continue
        return index
    return None


def is_partition(bounds: list[tuple[float | None, float | None]]) -> tuple[bool, list[str]]:
    problems: list[str] = []
    ordered = sorted(bounds, key=lambda b: (b[0] is not None, b[0]))
    if ordered[0][0] is None:
        problems.append("bottom bucket is not open-ended")
    if ordered[-1][1] is not None:
        problems.append("top bucket is not open-ended above")
    for previous, current in zip(ordered, ordered[1:]):
        if previous[1] is None or current[0] is None:
            problems.append("open-ended bucket in the middle")
            continue
        if current[0] - previous[1] > 1.0000001:
            problems.append(f"gap between {previous} and {current}")
        elif current[0] < previous[1] - 1.0000001:
            problems.append(f"overlap between {previous} and {current}")
    return not problems, problems


# --------------------------------------------------------------------------
# remote data


def usgs_count(start: str, end: str, magnitude: float, cache: dict) -> int | None:
    key = f"{start}|{end}|{magnitude}"
    if key in cache:
        return cache[key]
    url = (
        "https://earthquake.usgs.gov/fdsnws/event/1/count"
        f"?starttime={start}&endtime={end}&minmagnitude={magnitude}"
    )
    try:
        value = int(get(url).decode().strip())
    except Exception:
        value = None
    cache[key] = value
    return value


def gamma_event(slug: str, cache: dict) -> dict | None:
    if slug in cache:
        return cache[slug]
    payload = get_json(f"https://gamma-api.polymarket.com/events?slug={slug}")
    event = payload[0] if payload else None
    cache[slug] = event
    return event


def price_history(token: str, cache: dict) -> list[dict]:
    if token in cache:
        return cache[token]
    url = (
        "https://clob.polymarket.com/prices-history"
        f"?market={token}&interval=max&fidelity=1440"
    )
    try:
        payload = get_json(url)
        history = payload.get("history", payload if isinstance(payload, list) else [])
    except Exception:
        history = []
    cache[token] = history
    return history


def last_price_before(history: list[dict], cutoff: float) -> float | None:
    eligible = [point for point in history if float(point["t"]) < cutoff]
    return float(eligible[-1]["p"]) if eligible else None


# --------------------------------------------------------------------------
# scoring


def multiclass_brier(probabilities: list[float], realised: int) -> float:
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities))


def log_score(probabilities: list[float], realised: int) -> float:
    p = max(min(probabilities[realised], 1 - 1e-12), 1e-12)
    return -math.log(p)


def main() -> None:
    legs_payload = json.loads(LEGS_FILE.read_text(encoding="utf-8"))
    weekly = legs_payload["structure"]["earthquake_weekly"]

    cache: dict = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if not isinstance(cache, dict):
        cache = {}

    rows: list[dict] = []
    for key in sorted(weekly):
        entry = weekly[key]
        legs = entry["legs"]
        if not all(leg.get("closed") for leg in legs):
            continue  # only settled windows
        threshold = float(entry["threshold"])
        window = entry["window"]
        start, end = parse_window(window, 2026)
        start_iso, end_iso = window_bounds(start, end)

        event = gamma_event(legs[0]["event_slug"], cache)
        if not event:
            continue
        markets = event.get("markets", [])
        groups = [str(m.get("groupItemTitle") or "") for m in markets]
        bounds = [bucket_bounds(label) for label in groups]
        winner = None
        for market in markets:
            prices = market.get("outcomePrices")
            if isinstance(prices, str):
                try:
                    prices = json.loads(prices)
                except json.JSONDecodeError:
                    prices = []
            if prices and float(prices[0]) > 0.99:
                winner = groups.index(str(market.get("groupItemTitle") or ""))
                break

        truth = usgs_count(start_iso, end_iso, threshold, cache)
        truth_bucket = bucket_index(truth, bounds) if truth is not None else None

        cutoff = None
        if event.get("endDate"):
            cutoff = datetime.fromisoformat(
                str(event["endDate"]).replace("Z", "+00:00")
            ).timestamp()

        prices: list[float | None] = []
        for market in markets:
            tokens = market.get("clobTokenIds")
            if isinstance(tokens, str):
                try:
                    tokens = json.loads(tokens)
                except json.JSONDecodeError:
                    tokens = []
            token = tokens[0] if tokens else None
            history = price_history(token, cache) if token else []
            prices.append(last_price_before(history, cutoff) if cutoff else None)

        complete = all(price is not None for price in prices)
        implied: list[float] = []
        raw_sum = None
        if complete:
            raw_sum = sum(prices)  # type: ignore[arg-type]
            implied = [price / raw_sum for price in prices]  # type: ignore[operator]
        coherent = bool(
            raw_sum is not None and abs(raw_sum - 1.0) <= COHERENCE_TOLERANCE
        )

        # ten-year weekly climatology for the same calendar window
        climatology = None
        if truth is not None:
            masses = [0.0] * len(bounds)
            for year in CLIMATOLOGY_YEARS:
                c_start, c_end = window_bounds(start.replace(year=year), end.replace(year=year))
                value = usgs_count(c_start, c_end, threshold, cache)
                if value is None:
                    continue
                index = bucket_index(value, bounds)
                if index is None:
                    index = 0 if value < (bounds[0][0] or -math.inf) else len(bounds) - 1
                masses[index] += 1.0
            total = sum(masses)
            if total:
                climatology = [m / total for m in masses]

        ok, problems = is_partition(bounds)

        row = {
            "threshold": threshold,
            "window": window,
            "window_start_date": start.date().isoformat(),
            "window_end_date": end.date().isoformat(),
            "start_et": start_iso,
            "end_et": end_iso,
            "event_slug": legs[0]["event_slug"],
            "event_volume": event.get("volume"),
            "legs": len(bounds),
            "is_partition": ok,
            "partition_problems": "; ".join(problems),
            "groups": "|".join(groups),
            "winner_label": groups[winner] if winner is not None else None,
            "usgs_count": truth,
            "truth_bucket": truth_bucket,
            "truth_in_winner_bucket": (
                truth_bucket == winner if truth_bucket is not None and winner is not None else None
            ),
            "raw_price_sum": raw_sum,
            "overround": (raw_sum - 1.0) if raw_sum is not None else None,
            "price_coherent": coherent,
            "implied_prob_on_winner": implied[winner] if implied and winner is not None else None,
            "implied_top_label": (
                groups[max(range(len(implied)), key=lambda i: implied[i])] if implied else None
            ),
            "implied_top_prob": max(implied) if implied else None,
            "market_brier": multiclass_brier(implied, truth_bucket) if implied and truth_bucket is not None and coherent else None,
            "market_log_score": log_score(implied, truth_bucket) if implied and truth_bucket is not None and coherent else None,
            "climatology_brier": multiclass_brier(climatology, truth_bucket) if climatology and truth_bucket is not None else None,
            "climatology_log_score": log_score(climatology, truth_bucket) if climatology and truth_bucket is not None else None,
        }
        rows.append(row)
        print(
            f"{threshold:>4} {window:<28} truth={truth} winner={row['winner_label']} "
            f"sum={raw_sum if raw_sum is None else round(raw_sum, 4)} coherent={coherent}"
        )

    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    if rows:
        with OUT_CSV.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    scored = [row for row in rows if row["market_brier"] is not None]
    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "family": "worldwide earthquake count ladders (weekly windows)",
        "truth_source": "USGS FDSN event count endpoint, contract window 12:00 AM - 11:59 PM ET",
        "coherence_tolerance": COHERENCE_TOLERANCE,
        "climatology_years": list(CLIMATOLOGY_YEARS),
        "settled_ladders": len(rows),
        "truth_matches_winner": sum(1 for row in rows if row["truth_in_winner_bucket"] is True),
        "truth_conflicts_with_winner": sum(1 for row in rows if row["truth_in_winner_bucket"] is False),
        "truth_unknown": sum(1 for row in rows if row["usgs_count"] is None),
        "coherent_ladders": sum(1 for row in rows if row["price_coherent"]),
        "scored_ladders": len(scored),
        "mean_overround": (
            round(sum(row["overround"] for row in rows if row["overround"] is not None) / len(rows), 6)
            if rows else None
        ),
        "mean_prob_on_winner": (
            round(sum(row["implied_prob_on_winner"] for row in rows if row["implied_prob_on_winner"] is not None) / len(scored), 6)
            if scored else None
        ),
        "mean_market_brier": (
            round(sum(row["market_brier"] for row in scored) / len(scored), 6) if scored else None
        ),
        "mean_climatology_brier": (
            round(sum(row["climatology_brier"] for row in rows if row["climatology_brier"] is not None) / len(scored), 6)
            if scored else None
        ),
        "market_beats_climatology": sum(
            1 for row in scored if row["market_brier"] < row["climatology_brier"]
        ),
        "rows": rows,
    }
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
