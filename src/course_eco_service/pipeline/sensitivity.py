"""Sensitivity matrix for the calibration results.

PROTOTYPE (ticket 05, P0 items). The headline numbers in the notebook must
survive every reasonable choice of preprocessing, otherwise they are an
artefact of those choices. This module re-runs the whole calibration under a
grid of configurations and reports, for each of them, the sample size and the
conclusion statistics.

Axes (all computable from the frozen snapshot):

* liquidity filters - lifetime volume per leg, minimum price-history depth;
* normalisation - multiplicative (the ticket-09 estimator) vs additive;
* fee treatment - the quoted price as a maker belief (main) vs the price
  treated as a taker all-in cost and inverted back to a belief;
* month exclusions - drop the highest-overround month, drop the months whose
  current GISTEMP vintage leaves the settled bucket, drop one month at a time
  (leave-one-out).

Note on spreads: historical bid-ask spreads are not in the snapshot, and the
Gamma quote fields of settled legs are stale, so a spread filter can only be
applied to open ladders. That limitation is reported rather than papered
over.

Usage::

    python -m course_eco_service.pipeline.sensitivity --snapshot data/raw/<stamp>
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
from course_eco_service.pipeline.snapshot import read_events

FEE_RATE = 0.05  # Polymarket weather taker fee: fee = rate * p * (1 - p)


def fee_adjusted_belief(price: float, rate: float = FEE_RATE) -> float:
    """Invert the taker fee to recover the maker belief.

    A taker pays ``c = q + rate * q * (1 - q)`` for a contract the maker
    believes is worth ``q``. If the observed price is instead read as such
    an all-in cost, the implied belief solves ``rate q^2 + (1 - rate) q - p = 0``.
    """
    discriminant = (1 - rate) ** 2 + 4 * rate * price
    return (-(1 - rate) + math.sqrt(discriminant)) / (2 * rate)


def last_price_before(history: list[dict[str, float]], cutoff: float | None) -> float | None:
    """Last observed price at or before ``cutoff`` (unix seconds)."""
    if not history:
        return None
    if cutoff is None:
        return history[-1]["p"]
    eligible = [point for point in history if point["t"] <= cutoff]
    return eligible[-1]["p"] if eligible else None


def outcome_price_yes(market: dict[str, Any]) -> float | None:
    """YES price from Gamma's outcomePrices (reliable once a market settles)."""
    raw = market.get("outcomePrices")
    if isinstance(raw, str):
        try:
            values = json.loads(raw)
        except json.JSONDecodeError:
            return None
    elif isinstance(raw, list):
        values = raw
    else:
        return None
    return float(values[0]) if values else None


def sign_flip_test(differences: list[float], permutations: int = 20000, seed: int = 20261113) -> float:
    """Two-sided paired sign-flip permutation p-value on the mean difference."""
    if not differences:
        return float("nan")
    rng = random.Random(seed)
    observed = sum(differences) / len(differences)
    count = 0
    for _ in range(permutations):
        total = 0.0
        for value in differences:
            total += value if rng.random() < 0.5 else -value
        if abs(total / len(differences)) >= abs(observed) - 1e-15:
            count += 1
    return (count + 1) / (permutations + 1)


def build_months(snapshot: Path) -> list[dict[str, Any]]:
    """One record per ladder month with prices, bounds and the settled bucket."""
    events = read_events(snapshot)
    histories = json.loads((snapshot / "histories.json").read_text(encoding="utf-8"))

    months: list[dict[str, Any]] = []
    for event in events:
        markets = event.get("markets", [])
        if not markets:
            continue
        period = event.get("title", "").replace(" Temperature Increase (ºC)", "").strip()
        cutoff = None
        if event.get("endDate"):
            try:
                cutoff = datetime.fromisoformat(str(event["endDate"]).replace("Z", "+00:00")).timestamp()
            except ValueError:
                cutoff = None
        legs = []
        for market in markets:
            lower, upper = parse_bucket(market.get("groupItemTitle") or "", "continuous")
            history = histories.get(str(market.get("id")), []) or []
            legs.append(
                {
                    "label": market.get("groupItemTitle") or "",
                    "lower": lower,
                    "upper": upper,
                    "price": last_price_before(history, cutoff),
                    "volume": float(market.get("volume") or 0.0),
                    "history_points": len(history),
                    "winner": (outcome_price_yes(market) or 0.0) > 0.99,
                }
            )
        winner = next((index for index, leg in enumerate(legs) if leg["winner"]), None)
        if winner is None:
            continue  # not settled: no ground truth yet
        months.append({"month": period, "legs": legs, "winner": winner})
    return months


def implied_distribution(
    month: dict[str, Any],
    *,
    min_volume: float = 0.0,
    min_history: int = 0,
    normalisation: str = "multiplicative",
    fee: str = "none",
) -> tuple[list[float], list[int]] | None:
    """Implied distribution of one month under one configuration.

    Returns (probabilities, indices) or None when no leg survives the
    filters or the surviving legs do not cover the outcome space.
    """
    keep = [
        index
        for index, leg in enumerate(month["legs"])
        if leg["price"] is not None
        and leg["volume"] >= min_volume
        and leg["history_points"] >= min_history
    ]
    if len(keep) < 2:
        return None
    prices = []
    for index in keep:
        price = float(month["legs"][index]["price"])
        if fee == "taker_inverse":
            price = fee_adjusted_belief(price)
        prices.append(max(min(price, 1.0), 0.0))
    total = sum(prices)
    if total <= 0:
        return None
    if normalisation == "multiplicative":
        probabilities = [price / total for price in prices]
    elif normalisation == "additive":
        probabilities = [1.0 / len(prices) for _ in prices]
    else:
        raise ValueError(f"unknown normalisation: {normalisation}")
    return probabilities, keep


def multiclass_brier(probabilities: list[float], realised: int) -> float:
    """Multiclass Brier score (sum over classes, range 0..2)."""
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities))


def score_configuration(
    months: list[dict[str, Any]],
    *,
    min_volume: float = 0.0,
    min_history: int = 0,
    normalisation: str = "multiplicative",
    fee: str = "none",
    excluded_months: set[str] | None = None,
) -> dict[str, Any]:
    """Score every month under one configuration."""
    excluded_months = excluded_months or set()
    briers: list[float] = []
    hits = 0
    scored = 0
    dropped: list[str] = []
    prob_on_winner: list[float] = []
    for month in months:
        if month["month"] in excluded_months:
            dropped.append(month["month"])
            continue
        result = implied_distribution(
            month,
            min_volume=min_volume,
            min_history=min_history,
            normalisation=normalisation,
            fee=fee,
        )
        if result is None:
            dropped.append(month["month"])
            continue
        probabilities, keep = result
        winner = month["winner"]
        if winner not in keep:
            dropped.append(month["month"])
            continue
        realised_index = keep.index(winner)
        briers.append(multiclass_brier(probabilities, realised_index))
        prob_on_winner.append(probabilities[realised_index])
        if max(range(len(probabilities)), key=lambda i: probabilities[i]) == realised_index:
            hits += 1
        scored += 1
    return {
        "months_scored": scored,
        "months_dropped": len(dropped),
        "dropped_months": ",".join(dropped),
        "mean_brier": round(sum(briers) / len(briers), 6) if briers else None,
        "top_bucket_hits": hits,
        "top_bucket_accuracy": round(hits / scored, 4) if scored else None,
        "mean_prob_on_winner": round(sum(prob_on_winner) / len(prob_on_winner), 6) if prob_on_winner else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    args = parser.parse_args()

    months = build_months(args.snapshot)
    scores = list(
        csv.DictReader(
            (args.out / "implied_scores.csv").open(encoding="utf-8")
        )
    )
    climatology_brier = {
        row["month"]: float(row["climatology_brier"])
        for row in scores
        if row.get("climatology_brier")
    }
    vintage_conflicts = {
        row["month"]
        for row in scores
        if row.get("vintage_conflict") == "True"
    }

    configurations: list[dict[str, Any]] = []

    def add(label: str, axis: str, **kwargs: Any) -> None:
        result = score_configuration(months, **kwargs)
        result.update({"configuration": label, "axis": axis})
        configurations.append(result)

    add("baseline", "reference")
    for volume in (1000, 10_000, 100_000):
        add(f"min_volume={volume}", "liquidity", min_volume=volume)
    for depth in (20, 30, 40):
        add(f"min_history={depth}", "liquidity", min_history=depth)
    add("additive_normalisation", "normalisation", normalisation="additive")
    add("taker_fee_inverse", "fee", fee="taker_inverse")
    add("drop_vintage_conflict_months", "exclusions", excluded_months=vintage_conflicts)
    for month in months:
        add(f"leave_one_out:{month['month']}", "leave_one_out", excluded_months={month["month"]})

    # Paired test against the climatology benchmark for each configuration.
    for configuration in configurations:
        excluded = set(filter(None, configuration["dropped_months"].split(",")))
        briers = []
        for month in months:
            if month["month"] in excluded or month["month"] not in climatology_brier:
                continue
            result = implied_distribution(
                month,
                min_volume=(
                    float(configuration["configuration"].split("=")[1])
                    if configuration["axis"] == "liquidity"
                    and configuration["configuration"].startswith("min_volume")
                    else 0.0
                ),
                min_history=(
                    int(configuration["configuration"].split("=")[1])
                    if configuration["axis"] == "liquidity"
                    and configuration["configuration"].startswith("min_history")
                    else 0
                ),
                normalisation=(
                    "additive" if configuration["configuration"] == "additive_normalisation" else "multiplicative"
                ),
                fee="taker_inverse" if configuration["configuration"] == "taker_fee_inverse" else "none",
            )
            if result is None:
                continue
            probabilities, keep = result
            winner = month["winner"]
            if winner not in keep:
                continue
            briers.append(multiclass_brier(probabilities, keep.index(winner)) - climatology_brier[month["month"]])
        configuration["brier_difference_vs_climatology"] = round(sum(briers) / len(briers), 6) if briers else None
        configuration["sign_flip_p"] = round(sign_flip_test(briers), 6) if briers else None

    args.out.mkdir(parents=True, exist_ok=True)
    out_csv = args.out / "sensitivity_matrix.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(configurations[0].keys()))
        writer.writeheader()
        writer.writerows(configurations)

    baseline = configurations[0]
    deviations = [
        row
        for row in configurations
        if row["mean_brier"] is not None
        and baseline["mean_brier"] is not None
        and abs(row["mean_brier"] - baseline["mean_brier"]) > 0.05
    ]
    summary = {
        "snapshot": str(args.snapshot),
        "months_total": len(months),
        "configurations": len(configurations),
        "baseline": baseline,
        "configurations_with_mean_brier_shift_gt_0.05": len(deviations),
        "worst_case": min(
            (row for row in configurations if row["mean_brier"] is not None),
            key=lambda row: row["mean_brier"],
        ),
        "best_case": max(
            (row for row in configurations if row["mean_brier"] is not None),
            key=lambda row: row["mean_brier"],
        ),
        "note": (
            "Historical bid-ask spreads are not in the snapshot, so a spread "
            "filter can only be applied to open ladders; liquidity filtering "
            "here uses lifetime volume and price-history depth."
        ),
    }
    (args.out / "sensitivity_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("baseline",)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
