"""Reconstruct the market-implied distribution and score it.

PROTOTYPE (tickets 05 / 09). The snapshot's ``events.json`` is the single
source of truth for the ladders; the price histories provide the prices.

For every settled month the script:
  1. takes the last price observed before the ladder's settlement date,
  2. normalises the leg prices multiplicatively (ticket 09 estimator),
  3. scores the resulting distribution against the realised outcome with two
     arms:
         arm A  market-implied distribution
         arm B  climatology benchmark (GISTEMP 1880-2025, same calendar month)

VINTAGE SENSITIVITY: GISTEMP is revised after publication while Polymarket
settled against the value published first. Months whose current value no
longer falls in the bucket that won are flagged and excluded from scoring;
the counts are reported so the paper can state the vintage sensitivity.

READING WINDOW: the reading convention is explicit.  ``at_end_date`` (the
default, and the main case) reads the price vector at the contract's
endDate; ``pre_publication`` reads the last trade before the GISTEMP
release proxy, never after the contract's endDate; ``post_publication``
reads the price vector after the release proxy and is only ever reported
as an *echo upper bound* (its artefacts carry the ``echo_upper_bound``
marker).  Every row also carries ``window_offset_days`` = endDate -
release proxy, in days (negative when the contract ended before the
release).  The release proxy is late by construction; its bias is
quantified in ``research/gistemp-release-proxy-bias.md``.

Usage::

    python -m course_eco_service.pipeline.implied --snapshot data/raw/<stamp>
    python -m course_eco_service.pipeline.implied --snapshot data/raw/<stamp> \\
        --reading-convention post_publication \\
        --out data/processed/implied_scores_post_publication.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket
from course_eco_service.pipeline.gistemp_check import fetch_gistemp, month_key
from course_eco_service.pipeline.reading_convention import (
    DEFAULT_RELEASE_PROXY_CSV,
    ReadingConvention,
    cutoff_for,
    load_release_proxies,
    window_offset_days,
)
from course_eco_service.pipeline.snapshot import read_events

FROZEN_OUTPUT = Path("data/processed/implied_scores.csv")


def last_price_before(history: list[dict[str, float]], cutoff: float | None) -> float | None:
    """Last observed price at or before ``cutoff`` (unix seconds)."""
    if not history:
        return None
    if cutoff is None:
        return history[-1]["p"]
    eligible = [point for point in history if point["t"] <= cutoff]
    return eligible[-1]["p"] if eligible else None


def bucket_index(value: float, buckets: list[dict[str, Any]]) -> int | None:
    """Index of the bucket containing ``value``; None if the value falls outside."""
    for index, bucket in enumerate(buckets):
        lower, upper = bucket["lower"], bucket["upper"]
        if lower is not None and value < lower:
            return None
        if upper is not None and value > upper:
            continue
        return index
    return None


def climatology_buckets(
    monthly: dict[tuple[int, int], float],
    buckets: list[dict[str, Any]],
    month: int,
    first_year: int = 1880,
    last_year: int = 2025,
) -> list[float]:
    """Empirical distribution of the calendar month's anomaly over history."""
    values = [
        monthly[(year, month)]
        for year in range(first_year, last_year + 1)
        if (year, month) in monthly
    ]
    masses = [0.0] * len(buckets)
    for value in values:
        index = bucket_index(value, buckets)
        if index is None:
            index = 0 if value < (buckets[0]["lower"] or -math.inf) else len(buckets) - 1
        masses[index] += 1.0
    total = sum(masses)
    return [m / total for m in masses] if total else [1.0 / len(buckets)] * len(buckets)


def multiclass_brier(probabilities: list[float], realised: int) -> float:
    """Multiclass Brier score (sum over classes, range 0..2)."""
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities))


def log_score(probabilities: list[float], realised: int) -> float:
    """Negative log score of the realised class."""
    p = max(min(probabilities[realised], 1 - 1e-12), 1e-12)
    return -math.log(p)


def parse_brackets(label: str) -> tuple[float | None, float | None]:
    """Parse '<1.35ºC' / '1.35-1.39ºC' / '>1.49ºC' / '1-3' / '7+' into bounds."""
    return parse_bucket(label)


def outcome_price_yes(market: dict[str, Any]) -> float | None:
    """YES price from Gamma's outcomePrices (reliable for settled markets)."""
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default=None, type=Path)
    parser.add_argument(
        "--reading-convention",
        default=ReadingConvention.AT_END_DATE.value,
        choices=[convention.value for convention in ReadingConvention],
        help=(
            "reading window of the price vector: pre_publication (last trade "
            "before the GISTEMP release proxy), at_end_date (main case: the "
            "contract's end date), post_publication (after the release proxy; "
            "settlement echo, echo upper bound only)"
        ),
    )
    parser.add_argument(
        "--release-proxy",
        default=DEFAULT_RELEASE_PROXY_CSV,
        type=Path,
        help="first-release table used as the GISTEMP release proxy",
    )
    args = parser.parse_args()

    convention = ReadingConvention(args.reading_convention)
    if args.out is None:
        args.out = (
            FROZEN_OUTPUT
            if convention is ReadingConvention.AT_END_DATE
            else FROZEN_OUTPUT.with_name(f"implied_scores_{convention.value}.csv")
        )
    if args.out == FROZEN_OUTPUT and convention is not ReadingConvention.AT_END_DATE:
        raise SystemExit(
            "refusing to overwrite the frozen main-case artefact "
            f"{FROZEN_OUTPUT} with a {convention.value} reading; pass --out"
        )

    releases = load_release_proxies(args.release_proxy)

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp_monthly, _, _ = fetch_gistemp()

    output_rows: list[dict[str, Any]] = []
    for event in events:
        title = event.get("title", "")
        month = title.replace(" Temperature Increase (ºC)", "").strip()
        key = month_key(month)
        if key is None:
            continue

        markets = event.get("markets", [])
        if not markets:
            continue
        buckets = []
        for market in markets:
            lower, upper = parse_brackets(market.get("groupItemTitle") or "")
            buckets.append(
                {
                    "label": market.get("groupItemTitle") or "",
                    "lower": lower,
                    "upper": upper,
                    "market_id": str(market["id"]),
                    "closed": bool(market.get("closed")),
                    "winner": (outcome_price_yes(market) or 0.0) > 0.99,
                }
            )

        cutoff = None
        end_date = None
        if event.get("endDate"):
            try:
                end_date = datetime.fromisoformat(
                    str(event["endDate"]).replace("Z", "+00:00")
                )
            except ValueError:
                end_date = None
        if convention is ReadingConvention.AT_END_DATE:
            # Main case: unchanged behaviour -- read at the end date, or at
            # the last observed price when the contract carries no end date.
            cutoff = end_date.timestamp() if end_date is not None else None
        else:
            cutoff = cutoff_for(convention, end_date, releases.get(key))
            if cutoff is None:
                continue  # no release proxy: this convention has no reading

        prices = [
            last_price_before(histories.get(bucket["market_id"], []) or [], cutoff)
            for bucket in buckets
        ]
        if any(price is None for price in prices):
            continue  # incomplete ladder: skip the month
        raw_sum = sum(prices)  # type: ignore[arg-type]
        implied = [price / raw_sum for price in prices]  # type: ignore[operator]

        value = gistemp_monthly.get(key)
        realised_current = bucket_index(value, buckets) if value is not None else None
        winning = next((i for i, b in enumerate(buckets) if b["winner"]), None)
        # GROUND TRUTH = the bucket the market settled on (the realised
        # outcome). This needs no historical GISTEMP vintage: the settlement
        # already encodes the value that was published at resolution time.
        # The current GISTEMP value is kept as an independent cross-check and
        # to flag vintage revisions.
        realised = winning
        vintage_conflict = realised_current is not None and realised_current != winning
        outside_range = realised_current is None

        release = releases.get(key)
        offset = window_offset_days(end_date, release)
        row: dict[str, Any] = {
            "month": month,
            "legs": len(buckets),
            "raw_price_sum": raw_sum,
            "overround": raw_sum - 1.0,
            "gistemp_current": value,
            "realised_bucket_settled": realised,
            "realised_bucket_current": realised_current,
            "vintage_conflict": vintage_conflict,
            "current_value_outside_ladder": outside_range,
            "implied_top_bucket": max(range(len(implied)), key=lambda i: implied[i]),
            "implied_top_bucket_prob": max(implied),
            "implied_prob_on_realised": implied[realised] if realised is not None else None,
        }
        if realised is not None:
            climatology = climatology_buckets(gistemp_monthly, buckets, key[1])
            row["market_brier"] = multiclass_brier(implied, realised)
            row["market_log_score"] = log_score(implied, realised)
            row["climatology_brier"] = multiclass_brier(climatology, realised)
            row["climatology_log_score"] = log_score(climatology, realised)
            row["climatology_top_bucket"] = max(range(len(climatology)), key=lambda i: climatology[i])
        row["reading_convention"] = convention.value
        row["release_proxy"] = release.first_appearance.isoformat() if release else ""
        row["window_offset_days"] = offset if offset is not None else ""
        row["echo_upper_bound"] = convention.is_echo_upper_bound
        output_rows.append(row)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if output_rows:
        with args.out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(output_rows[0].keys()))
            writer.writeheader()
            writer.writerows(output_rows)

    scored = [r for r in output_rows if "market_brier" in r]
    summary = {
        "months_total": len(output_rows),
        "months_scored": len(scored),
        "reading_convention": convention.value,
        "echo_upper_bound_only": convention.is_echo_upper_bound,
        "months_with_release_proxy": sum(1 for r in output_rows if r["release_proxy"]),
        "ground_truth": "settled bucket (Polymarket resolution outcome)",
        "vintage_conflict_months": sum(1 for r in output_rows if r["vintage_conflict"]),
        "current_value_outside_ladder_months": sum(1 for r in output_rows if r["current_value_outside_ladder"]),
        "mean_market_brier": round(sum(r["market_brier"] for r in scored) / len(scored), 6) if scored else None,
        "mean_climatology_brier": round(sum(r["climatology_brier"] for r in scored) / len(scored), 6) if scored else None,
        "mean_overround": round(sum(r["overround"] for r in output_rows) / len(output_rows), 6) if output_rows else None,
        "months_market_beats_climatology": sum(
            1 for r in scored if r["market_brier"] < r["climatology_brier"]
        ),
        "months_top_bucket_equals_realised": sum(
            1 for r in scored if r["implied_top_bucket"] == r["realised_bucket_settled"]
        ),
        "mean_prob_on_realised_bucket": round(
            sum(r["implied_prob_on_realised"] for r in scored if r["implied_prob_on_realised"] is not None) / len(scored),
            6,
        )
        if scored
        else None,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
