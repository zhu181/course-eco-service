"""Diagnose whether the U.S. drought contract families carry usable prices.

``drought_truth_replay.py`` shows that every settled drought contract can be
reproduced from machine-readable truth sources (36/36).  This script asks the
next question: do the pre-settlement leg prices of those contracts form a
coherent probability distribution over the brackets?

For every event it records, per leg, the traded volume, the resting book and
the age of the last print, then computes the price sum (the overround).  A
leg set is called *coherent* when the price sum stays within 0.15 of 1.  Only
coherent events are scored (multi-class Brier and log score against the truth,
with a 2000-2026 week-of-year climatology as baseline); incoherent events are
reported as unscorable, because the snapshot is not a distribution.

Run:  python research/raw/drought_market_scoring.py
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import drought_truth_replay as dtr  # noqa: E402

COHERENCE_TOLERANCE = 0.15
RE_TRUTH_WEEK = re.compile(r"week of ([A-Z][a-z]+ \d{1,2}, \d{4})")
RE_TRUTH_WEEK_SHORT = re.compile(r"week of ([A-Z][a-z]+ \d{1,2})\b")
RE_CROP_TITLE = re.compile(r"Percent of ([A-Za-z ]+?) in drought")
RE_CROP_US = re.compile(
    r"What percent of U\.S\. ([a-z ]+?) (?:production area|inventory area)"
)
RE_REACH_STATE = re.compile(r"Will ([A-Za-z ]+?) reach D4")
RE_REACH_DATE = re.compile(r"by ([A-Z][a-z]+ \d{1,2}, \d{4})")


def bracket_truth_index(value: float, brackets: list[tuple[float, float, bool]]) -> int | None:
    hits = [i for i, b in enumerate(brackets) if dtr.in_bracket(value, b)]
    return hits[0] if len(hits) == 1 else None


def brier(probabilities: list[float], truth_index: int) -> float:
    return sum(
        (probability - (1.0 if index == truth_index else 0.0)) ** 2
        for index, probability in enumerate(probabilities)
    ) / len(probabilities)


def log_score(probabilities: list[float], truth_index: int) -> float:
    probability = probabilities[truth_index]
    return math.log(probability) if probability > 0 else -20.0


def week_of_year(date: str) -> int:
    return datetime.strptime(date, "%Y-%m-%d").date().timetuple().tm_yday


def mean(values: list[float | None]) -> float | None:
    clean = [v for v in values if v is not None]
    return sum(clean) / len(clean) if clean else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="research/raw")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    cache = json.loads((out_dir / "drought_truth_cache.json").read_text(encoding="utf-8"))
    state_series = {fips: cache[f"state:{fips}"] for fips in dtr.COTERM}
    crop_series = {crop: cache[f"crop:{crop}"] for crop in sorted(set(dtr.CROP_TYPES.values()))}

    price_cache_path = out_dir / "drought_price_cache.json"
    price_cache: dict[str, list[dict[str, float]]] = {}
    if price_cache_path.exists():
        price_cache = json.loads(price_cache_path.read_text(encoding="utf-8"))

    def last_price(token: str, cutoff: int) -> tuple[float | None, float | None]:
        """Return (last price before cutoff, age of that print in days)."""
        if token not in price_cache:
            price_cache[token] = dtr.price_history(token)
            time.sleep(dtr.PAUSE)
            price_cache_path.write_text(json.dumps(price_cache), encoding="utf-8")
        history = price_cache[token]
        best: tuple[float, int] | None = None
        for point in history:
            if point["t"] < cutoff:
                best = (point["p"], point["t"])
        if best is None:
            return None, None
        return float(best[0]), (cutoff - best[1]) / 86400.0

    def state_d4(fips: str, date: str) -> float | None:
        for row in state_series.get(fips, []):
            if row.get("Date") == date:
                try:
                    return float(row.get("D4"))
                except (TypeError, ValueError):
                    return None
        return None

    def states_in_d4(date: str) -> int:
        return sum(
            1
            for fips in dtr.COTERM
            if (value := state_d4(fips, date)) is not None and value >= 0.05
        )

    def crop_d1(crop: str, date: str) -> float | None:
        for row in crop_series.get(crop, []):
            if row.get("Date") == date:
                value = row.get("D1")
                return float(value) if value is not None else None
        return None

    events = dtr.collect_events()
    print(f"diagnosing {len(events)} drought events")
    rows: list[dict[str, Any]] = []

    for event in events:
        title = event["event_title"]
        gamma = dtr.gamma_event(event["event_slug"])
        time.sleep(dtr.PAUSE)
        if not gamma:
            print(f"  !! no gamma event: {title}")
            continue
        markets = gamma.get("markets", [])
        census_legs = {leg.get("group"): leg for leg in event["legs"]}
        brackets: list[tuple[float, float, bool]] = []
        for market in markets:
            label = market.get("groupItemTitle") or ""
            try:
                brackets.append(dtr.parse_bracket(label))
            except ValueError:
                brackets.append((0.0, 0.0, True))

        cutoff = int(
            datetime.fromisoformat(markets[0]["endDate"].replace("Z", "+00:00")).timestamp()
        )
        prices: list[float] = []
        leg_volume: list[float] = []
        leg_age_days: list[float | None] = []
        leg_book: list[bool] = []
        for market in markets:
            tokens = market.get("clobTokenIds")
            if isinstance(tokens, str):
                tokens = json.loads(tokens)
            price, age = last_price(tokens[0], cutoff) if tokens else (None, None)
            prices.append(float(price) if price is not None else 0.0)
            leg_age_days.append(age)
            leg = census_legs.get(market.get("groupItemTitle") or "")
            leg_volume.append(float((leg or {}).get("volume") or 0.0))
            has_book = bool(market.get("bestBid")) and bool(market.get("bestAsk"))
            leg_book.append(has_book)
        price_sum = sum(prices)
        coherent = abs(price_sum - 1.0) <= COHERENCE_TOLERANCE
        implied = [p / price_sum for p in prices] if price_sum > 0 else []

        # --- truth ---------------------------------------------------------
        week = ""
        match = RE_TRUTH_WEEK.search(title)
        if match:
            week = datetime.strptime(match.group(1), "%B %d, %Y").date().isoformat()
        else:
            match = RE_TRUTH_WEEK_SHORT.search(title)
            if match:
                week = datetime.strptime(f"{match.group(1)} 2026", "%B %d %Y").date().isoformat()

        truth_value: float | None = None
        truth_date = week
        crop = ""
        if event["family"] == "states_d4_count" and week:
            truth_value = float(states_in_d4(week))
        elif event["family"] == "crop_share" and week:
            crop_match = RE_CROP_TITLE.search(title) or RE_CROP_US.search(title)
            if crop_match:
                crop = crop_match.group(1).strip().lower()
            if crop in dtr.CROP_TYPES:
                raw = crop_d1(dtr.CROP_TYPES[crop], week)
                truth_value = None if raw is None else float(round(raw))
        elif event["family"] == "state_d4_reach":
            state_match = RE_REACH_STATE.search(title)
            reach_match = RE_REACH_DATE.search(title)
            if state_match and reach_match:
                truth_date = datetime.strptime(reach_match.group(1), "%B %d, %Y").date().isoformat()
                name = state_match.group(1).strip()
                fips = next((f for f, n in dtr.STATE_FIPS.items() if n == name), None)
                if fips:
                    reached = False
                    for row in state_series.get(fips, []):
                        if row.get("Date", "") <= truth_date:
                            try:
                                if float(row.get("D4")) >= 0.05:
                                    reached = True
                                    break
                            except (TypeError, ValueError):
                                continue
                    truth_value = 1.0 if reached else 0.0

        truth_index = None
        if truth_value is not None and event["family"] != "state_d4_reach":
            truth_index = bracket_truth_index(truth_value, brackets)

        # --- climatology ---------------------------------------------------
        climatology: list[float] = []
        history_n = 0
        if truth_value is not None and event["family"] != "state_d4_reach" and week:
            target = week_of_year(week)
            samples: list[float] = []
            if event["family"] == "crop_share" and crop in dtr.CROP_TYPES:
                for row in crop_series[dtr.CROP_TYPES[crop]]:
                    date = row.get("Date", "")
                    if not date or date >= week:
                        continue
                    if abs(week_of_year(date) - target) > 10:
                        continue
                    raw = row.get("D1")
                    if raw is not None:
                        samples.append(float(round(float(raw))))
            else:
                dates = sorted({row.get("Date", "") for row in state_series[dtr.COTERM[0]]})
                for date in dates:
                    if not date or date >= week:
                        continue
                    if abs(week_of_year(date) - target) > 10:
                        continue
                    samples.append(float(states_in_d4(date)))
            history_n = len(samples)
            counts = [0.0] * len(brackets)
            for sample in samples:
                index = bracket_truth_index(sample, brackets)
                if index is not None:
                    counts[index] += 1
            total = sum(counts)
            climatology = [c / total for c in counts] if total > 0 else []
        elif truth_value is not None and event["family"] == "state_d4_reach":
            state_match = RE_REACH_STATE.search(title)
            name = state_match.group(1).strip() if state_match else ""
            fips = next((f for f, n in dtr.STATE_FIPS.items() if n == name), None)
            if fips:
                reached_years: set[str] = set()
                years: set[str] = set()
                for row in state_series[fips]:
                    date = row.get("Date", "")
                    if not date:
                        continue
                    year = date[:4]
                    if date > truth_date:
                        continue
                    years.add(year)
                    try:
                        if float(row.get("D4")) >= 0.05:
                            reached_years.add(year)
                    except (TypeError, ValueError):
                        continue
                usable = [y for y in years if y >= "2000"]
                history_n = len(usable)
                if usable:
                    climatology = [
                        1 - len(reached_years & set(usable)) / len(usable),
                        len(reached_years & set(usable)) / len(usable),
                    ]

        winner_index = max(range(len(prices)), key=lambda i: prices[i]) if prices else None
        scoreable = coherent and truth_index is not None and bool(implied)
        rows.append(
            {
                "family": event["family"],
                "event_title": title,
                "week": week,
                "crop": crop,
                "legs": len(markets),
                "event_volume": round(sum(leg_volume), 2),
                "legs_with_volume": sum(1 for v in leg_volume if v > 0),
                "legs_with_book": sum(1 for flag in leg_book if flag),
                "median_print_age_days": (
                    None
                    if not leg_age_days
                    else sorted(a for a in leg_age_days if a is not None)[len(leg_age_days) // 2]
                    if any(a is not None for a in leg_age_days)
                    else None
                ),
                "price_sum": round(price_sum, 4),
                "overround": round(price_sum - 1.0, 4),
                "price_coherent": coherent,
                "truth_value": truth_value,
                "truth_index": truth_index,
                "winner_index": winner_index,
                "winner_matches_truth": (
                    None
                    if truth_index is None or winner_index is None
                    else winner_index == truth_index
                ),
                "winner_leg_price": prices[winner_index] if winner_index is not None else None,
                "scoreable": scoreable,
                "market_brier": brier(implied, truth_index) if scoreable else None,
                "climatology_brier": brier(climatology, truth_index) if scoreable else None,
                "market_log": log_score(implied, truth_index) if scoreable else None,
                "climatology_log": log_score(climatology, truth_index) if scoreable else None,
                "history_n": history_n,
                "implied": [round(p, 4) for p in implied],
                "climatology": [round(p, 4) for p in climatology],
                "brackets": [dtr.format_bracket(b) for b in brackets],
            }
        )
        print(
            f"  {event['family']:16s} {title[:44]:44s} sum={price_sum:5.2f} "
            f"coherent={str(coherent):5s} vol$={sum(leg_volume):9.0f} truth={truth_value}"
        )

    with (out_dir / "drought_market_diagnostics.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    coherent_rows = [r for r in rows if r["price_coherent"]]
    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "events": len(rows),
        "coherent_events": len(coherent_rows),
        "coherence_tolerance": COHERENCE_TOLERANCE,
        "mean_price_sum": mean([r["price_sum"] for r in rows]),
        "median_event_volume": sorted(r["event_volume"] for r in rows)[len(rows) // 2],
        "median_legs_with_book": sorted(r["legs_with_book"] for r in rows)[len(rows) // 2],
        "mean_legs_with_volume": mean([float(r["legs_with_volume"]) for r in rows]),
        "mean_legs": mean([float(r["legs"]) for r in rows]),
        "scorable_events": sum(1 for r in rows if r["scoreable"]),
        "market_brier_mean": mean([r["market_brier"] for r in rows]),
        "climatology_brier_mean": mean([r["climatology_brier"] for r in rows]),
        "winner_accuracy": (
            sum(1 for r in rows if r["winner_matches_truth"]) / len(rows) if rows else None
        ),
        "notes": [
            "Prices are the last CLOB print strictly before the contract end date.",
            "A leg set is coherent when the price sum is within "
            f"{COHERENCE_TOLERANCE} of 1; incoherent sets are not distributions "
            "and are not scored.",
            "winner_leg_price is selection-biased (the leg is the one that won) and "
            "must not be read as a probability.",
        ],
        "rows": rows,
    }
    (out_dir / "drought_market_diagnostics_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in summary.items() if k not in {"rows", "notes"}}, indent=1))


if __name__ == "__main__":
    main()
