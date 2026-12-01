"""A self-contained strong baseline: persistence of the previous month.

PROTOTYPE (ticket 05, arm B2). The climatology benchmark is weak: it knows
only how warm a calendar month usually is, so almost any market beats it.
A stronger benchmark that needs no external archive is persistence: the
forecast for month M is the observed GISTEMP anomaly of month M-1. Monthly
global temperature anomalies are strongly autocorrelated, so this is a
genuinely hard baseline (MAE 0.098 degrees C over 1991-2025 against 0.678
for seasonal climatology; see research/gistemp_naive_baseline.json).

The forecast is turned into a probability distribution over the ladder
buckets by residual bootstrap: residuals of the persistence forecast over a
calibration window are resampled and added to the forecast point, then each
draw is mapped into its bucket. The market distribution is scored against
the same realised bucket, so the comparison is apples to apples.

Usage::

    python -m course_eco_service.pipeline.persistence --snapshot data/raw/<stamp>
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from datetime import datetime
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket
from course_eco_service.pipeline.gistemp_check import fetch_gistemp
from course_eco_service.pipeline.implied import last_price_before, outcome_price_yes
from course_eco_service.pipeline.sensitivity import sign_flip_test
from course_eco_service.pipeline.snapshot import read_events

CALIBRATION_START = 1991
CALIBRATION_END = 2025
MONTHS_PER_YEAR = 12
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def month_index(year: int, month: int) -> int:
    """Linear month index, so that a month has a single predecessor."""
    return year * MONTHS_PER_YEAR + (month - 1)


def persistence_residuals(
    monthly: dict[tuple[int, int], float],
    start_year: int = CALIBRATION_START,
    end_year: int = CALIBRATION_END,
) -> list[float]:
    """Residuals of the persistence forecast over the calibration window."""
    residuals: list[float] = []
    for year in range(start_year, end_year + 1):
        for month in range(1, 13):
            previous = monthly.get((year, month - 1)) if month > 1 else monthly.get((year - 1, 12))
            actual = monthly.get((year, month))
            if previous is None or actual is None:
                continue
            residuals.append(actual - previous)
    return residuals


def bucket_distribution(
    point: float,
    buckets: list[dict[str, Any]],
    residuals: list[float],
    draws: int = 4000,
    seed: int = 20261114,
) -> list[float]:
    """Residual-bootstrap distribution of the forecast over the buckets."""
    rng = random.Random(seed)
    masses = [0.0] * len(buckets)
    for _ in range(draws):
        value = point + rng.choice(residuals)
        index = None
        for position, bucket in enumerate(buckets):
            lower, upper = bucket["lower"], bucket["upper"]
            if lower is not None and value < lower:
                index = None
                break
            if upper is not None and value > upper:
                continue
            index = position
            break
        if index is None:
            index = 0 if value < (buckets[0]["lower"] if buckets[0]["lower"] is not None else float("-inf")) else len(buckets) - 1
        masses[index] += 1.0
    total = sum(masses)
    return [mass / total for mass in masses] if total else [1.0 / len(buckets)] * len(buckets)


def multiclass_brier(probabilities: list[float], realised: int) -> float:
    """Multiclass Brier score (sum over classes, range 0..2)."""
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities))


def log_score(probabilities: list[float], realised: int) -> float:
    """Negative log score of the realised class."""
    p = max(min(probabilities[realised], 1 - 1e-12), 1e-12)
    return -math.log(p)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    args = parser.parse_args()

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp, _, _ = fetch_gistemp()
    residuals = persistence_residuals(gistemp)

    rows: list[dict[str, Any]] = []
    for event in events:
        markets = event.get("markets", [])
        if not markets:
            continue
        period = event.get("title", "").replace(" Temperature Increase (ºC)", "").strip()
        parts = period.split()
        if len(parts) != 2 or not parts[1].isdigit():
            continue
        year, month_name = int(parts[1]), parts[0]
        month = MONTHS.index(month_name) + 1

        buckets = []
        for market in markets:
            lower, upper = parse_bucket(market.get("groupItemTitle") or "", "continuous")
            buckets.append(
                {
                    "label": market.get("groupItemTitle") or "",
                    "lower": lower,
                    "upper": upper,
                    "market_id": str(market["id"]),
                    "winner": (outcome_price_yes(market) or 0.0) > 0.99,
                }
            )
        winner = next((index for index, bucket in enumerate(buckets) if bucket["winner"]), None)
        if winner is None:
            continue

        cutoff = None
        if event.get("endDate"):
            try:
                cutoff = datetime.fromisoformat(str(event["endDate"]).replace("Z", "+00:00")).timestamp()
            except ValueError:
                cutoff = None
        prices = [
            last_price_before(histories.get(bucket["market_id"], []) or [], cutoff)
            for bucket in buckets
        ]
        if any(price is None for price in prices):
            continue
        raw_sum = sum(prices)  # type: ignore[arg-type]
        market = [price / raw_sum for price in prices]  # type: ignore[operator]

        previous = gistemp.get((year, month - 1)) if month > 1 else gistemp.get((year - 1, 12))
        if previous is None:
            continue
        persistence = bucket_distribution(previous, buckets, residuals)

        rows.append(
            {
                "month": period,
                "legs": len(buckets),
                "winner_bucket": winner,
                "winning_label": buckets[winner]["label"],
                "persistence_forecast": previous,
                "market_brier": multiclass_brier(market, winner),
                "persistence_brier": multiclass_brier(persistence, winner),
                "market_log_score": log_score(market, winner),
                "persistence_log_score": log_score(persistence, winner),
                "market_prob_on_winner": market[winner],
                "persistence_prob_on_winner": persistence[winner],
                "market_top_bucket": max(range(len(market)), key=lambda i: market[i]),
                "persistence_top_bucket": max(range(len(persistence)), key=lambda i: persistence[i]),
            }
        )

    args.out.mkdir(parents=True, exist_ok=True)
    out_csv = args.out / "persistence_scores.csv"
    if rows:
        with out_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    scored = len(rows)
    market_wins = sum(1 for row in rows if row["market_brier"] < row["persistence_brier"])
    persistence_wins = sum(1 for row in rows if row["persistence_brier"] < row["market_brier"])
    differences = [row["market_brier"] - row["persistence_brier"] for row in rows]
    summary = {
        "months_scored": scored,
        "mean_market_brier": round(sum(r["market_brier"] for r in rows) / scored, 6) if scored else None,
        "mean_persistence_brier": round(sum(r["persistence_brier"] for r in rows) / scored, 6) if scored else None,
        "mean_market_prob_on_winner": round(sum(r["market_prob_on_winner"] for r in rows) / scored, 6) if scored else None,
        "mean_persistence_prob_on_winner": round(sum(r["persistence_prob_on_winner"] for r in rows) / scored, 6) if scored else None,
        "market_better_months": market_wins,
        "persistence_better_months": persistence_wins,
        "market_top_bucket_hits": sum(1 for row in rows if row["market_top_bucket"] == row["winner_bucket"]),
        "persistence_top_bucket_hits": sum(1 for row in rows if row["persistence_top_bucket"] == row["winner_bucket"]),
        "paired_brier_difference": round(sum(differences) / scored, 6) if scored else None,
        "sign_flip_p": round(sign_flip_test(differences), 6) if scored else None,
        "note": (
            "Persistence uses the observed GISTEMP anomaly of the previous "
            "month as the forecast for the scored month, with a residual "
            "bootstrap over 1991-2025 to build the bucket distribution. It is "
            "accurate in level (MAE 0.098 degrees C over 1991-2025) but weak "
            "at bin level, because the ladder bins are only 0.05 degrees C "
            "wide: bin-level skill needs probability mass on the right bin, "
            "not a small point error."
        ),
    }
    (args.out / "persistence_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
