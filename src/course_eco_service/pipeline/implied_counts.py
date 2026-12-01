"""Implied distribution and calibration score for count ladders.

PROTOTYPE (ticket 04, extension case). The Atlantic hurricane season count
ladders are annual contracts on one physical quantity: the number of named
storms in the season. They use the same estimator as the monthly
temperature ladders (ticket 09): take the last price observed before the
contract's settlement date, normalise multiplicatively, and score the
resulting distribution against the bucket the market settled on.

Two independent checks are added for the count family:

* the official NOAA/NHC season count must fall in the bucket that won
  (settlement consistency), and
* a climatology benchmark built from the HURDAT2 counts of the 1991-2020
  normal period.

Usage::

    python -m course_eco_service.pipeline.implied_counts --snapshot data/raw/<stamp>
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import covers_continuously, parse_bucket
from course_eco_service.pipeline.snapshot import read_events

# Official NHC/NOAA season counts (named storms). Source:
# https://www.nhc.noaa.gov/data/tcr/index.php?season=<year>&basin=atl
# and the NOAA season news release for 2025 (13 named storms).
NOAA_SEASON_COUNTS = {
    2020: 30,
    2021: 21,
    2022: 14,
    2023: 20,
    2024: 18,
    2025: 13,
}

NORMAL_PERIOD = (1991, 2020)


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


def bucket_index(value: float, buckets: list[dict[str, Any]]) -> int | None:
    """Index of the bucket containing ``value``; None if outside the ladder."""
    for index, bucket in enumerate(buckets):
        lower, upper = bucket["lower"], bucket["upper"]
        if lower is not None and value < lower:
            return None
        if upper is not None and value > upper:
            continue
        return index
    return None


def climatology(
    buckets: list[dict[str, Any]],
    season_counts: dict[int, int],
    period: tuple[int, int] = NORMAL_PERIOD,
) -> list[float]:
    """Empirical distribution of the season count over the normal period."""
    masses = [0.0] * len(buckets)
    values = [
        season_counts[year]
        for year in range(period[0], period[1] + 1)
        if year in season_counts
    ]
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


def load_season_counts(path: Path) -> dict[int, int]:
    """Load HURDAT2 season counts (named storms per year)."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    seasons = payload.get("seasons", payload)
    return {int(year): entry["named"] for year, entry in seasons.items()}


def event_period(event: dict[str, Any]) -> str:
    """Season year of a ladder event (from title, else from the end date)."""
    import re

    title = event.get("title", "")
    match = re.search(r"(19|20)\d{2}", title)
    if match:
        return match.group(0)
    match = re.search(r"(19|20)\d{2}", str(event.get("endDate") or ""))
    return match.group(0) if match else title


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    parser.add_argument(
        "--season-counts",
        default="data/reference/atlantic_season_counts.json",
        type=Path,
    )
    args = parser.parse_args()

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    season_counts = load_season_counts(args.season_counts)

    rows: list[dict[str, Any]] = []
    for event in events:
        markets = event.get("markets", [])
        if not markets:
            continue
        period = event_period(event)
        buckets = []
        for market in markets:
            lower, upper = parse_bucket(market.get("groupItemTitle") or "", "count")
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

        event_open = not all(bucket["closed"] for bucket in buckets)
        ok, problems = covers_continuously(
            [(bucket["lower"], bucket["upper"]) for bucket in buckets],
            allowed_gap=1.0,
            lower_end=0.0,
        )
        winner = next((i for i, bucket in enumerate(buckets) if bucket["winner"]), None)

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
        complete = all(price is not None for price in prices)
        implied: list[float] = []
        if complete:
            raw_sum = sum(prices)  # type: ignore[arg-type]
            implied = [price / raw_sum for price in prices]  # type: ignore[operator]
        else:
            raw_sum = None

        official = NOAA_SEASON_COUNTS.get(int(period)) if period.isdigit() else None
        official_bucket = bucket_index(official, buckets) if official is not None else None

        row: dict[str, Any] = {
            "season": period,
            "event_title": event.get("title"),
            "legs": len(buckets),
            "is_partition": ok,
            "partition_problems": "; ".join(problems),
            "event_open": event_open,
            "winning_bucket": winner,
            "winning_label": buckets[winner]["label"] if winner is not None else None,
            "raw_price_sum": raw_sum,
            "overround": (raw_sum - 1.0) if raw_sum is not None else None,
            "implied_top_bucket": max(range(len(implied)), key=lambda i: implied[i]) if implied else None,
            "implied_top_label": (
                buckets[max(range(len(implied)), key=lambda i: implied[i])]["label"] if implied else None
            ),
            "implied_top_bucket_prob": max(implied) if implied else None,
            "implied_prob_on_winner": implied[winner] if implied and winner is not None else None,
            "official_noaa_count": official,
            "official_count_in_winner_bucket": (
                official_bucket == winner if official_bucket is not None and winner is not None else None
            ),
        }
        if implied and winner is not None and ok:
            # Only ladders whose legs cover the outcome space can be turned
            # into a probability distribution; a two-threshold market such as
            # the 2023 "19+ / 21+" contract is reported but not scored.
            row["market_brier"] = multiclass_brier(implied, winner)
            row["market_log_score"] = log_score(implied, winner)
            benchmark = climatology(buckets, season_counts)
            row["climatology_brier"] = multiclass_brier(benchmark, winner)
            row["climatology_log_score"] = log_score(benchmark, winner)
        rows.append(row)

    args.out.mkdir(parents=True, exist_ok=True)
    out_csv = args.out / "storm_count_implied_scores.csv"
    if rows:
        with out_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    scored = [row for row in rows if "market_brier" in row]
    summary = {
        "snapshot": str(args.snapshot),
        "events": len(rows),
        "settled_ladders_scored": len(scored),
        "partitions_ok": sum(1 for row in rows if row["is_partition"]),
        "winner_matches_noaa_count": sum(
            1 for row in rows if row["official_count_in_winner_bucket"] is True
        ),
        "winner_conflicts_with_noaa_count": sum(
            1 for row in rows if row["official_count_in_winner_bucket"] is False
        ),
        "mean_prob_on_winning_bucket": (
            round(sum(row["implied_prob_on_winner"] for row in scored) / len(scored), 6) if scored else None
        ),
        "mean_overround": (
            round(sum(row["overround"] for row in rows if row["overround"] is not None) / len(rows), 6)
            if rows
            else None
        ),
        "rows": rows,
    }
    (args.out / "storm_count_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
