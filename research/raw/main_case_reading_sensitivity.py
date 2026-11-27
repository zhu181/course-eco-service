"""Reading-window sensitivity for the main temperature ladder.

The main case reads the price vector at the contract end date.  For 27 of the
28 months with a known GISTEMP release date that end date lies *after* the
release, so the reading can contain the settlement echo: the winning bracket
is pushed towards 1 once the published value is known.

This script re-reads the same frozen snapshot at the earliest GISTEMP release
of the target month (the first snapshot that carried the value, from
``data/first_release/gistemp_first_release.csv``) and compares the two
readings on the same estimator, the same truth and the same climatology
baseline.  Nothing in ``data/processed/`` is touched; the main case stays
frozen.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from course_eco_service.pipeline.gistemp_check import fetch_gistemp, month_key  # noqa: E402
from course_eco_service.pipeline.implied import (  # noqa: E402
    bucket_index,
    climatology_buckets,
    last_price_before,
    log_score,
    multiclass_brier,
    outcome_price_yes,
    parse_brackets,
)

TOLERANCE = 0.15
FIRST_RELEASE = REPO / "data" / "first_release" / "gistemp_first_release.csv"


def release_timestamps() -> dict[tuple[int, int], datetime]:
    """month key -> timestamp of the first snapshot that carried the value."""
    stamps: dict[tuple[int, int], datetime] = {}
    if not FIRST_RELEASE.exists():
        return stamps
    with FIRST_RELEASE.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            snapshot = (row.get("first_release_snapshot") or "").strip()
            if not snapshot:
                continue
            key = row.get("month_key") or ""
            try:
                year, month = key.split("-")
                stamp = datetime.strptime(snapshot, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            stamps[(int(year), int(month))] = stamp
    return stamps


def prices_before(histories: dict[str, Any], market_ids: list[str], cutoff: float) -> list[float | None]:
    return [
        last_price_before(histories.get(market_id, []) or [], cutoff)
        for market_id in market_ids
    ]


def score(prices: list[float | None], realised: int | None, climatology: list[float]) -> dict[str, Any]:
    if not prices or realised is None or any(price is None for price in prices):
        return {"brier": None, "log_score": None, "sum": None, "coherent": False}
    total = sum(prices)  # type: ignore[arg-type]
    implied = [price / total for price in prices]  # type: ignore[operator]
    return {
        "brier": round(multiclass_brier(implied, realised), 6),
        "log_score": round(log_score(implied, realised), 6),
        "sum": round(total, 6),
        "coherent": abs(total - 1.0) <= TOLERANCE,
        "implied_on_realised": round(implied[realised], 6),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default="data/raw/20261113T100627Z", type=Path)
    parser.add_argument("--out", default="research/raw/main_case_reading_sensitivity", type=Path)
    args = parser.parse_args()

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshot = args.snapshot if args.snapshot.is_absolute() else REPO / args.snapshot

    events = json.loads((snapshot / "events.json").read_text(encoding="utf-8"))
    histories = json.loads((snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp_monthly, _, _ = fetch_gistemp()
    releases = release_timestamps()

    rows: list[dict[str, Any]] = []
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
            buckets.append({
                "label": market.get("groupItemTitle") or "",
                "lower": lower,
                "upper": upper,
                "market_id": str(market["id"]),
                "winner": (outcome_price_yes(market) or 0.0) > 0.99,
            })
        market_ids = [bucket["market_id"] for bucket in buckets]
        winning = next((index for index, bucket in enumerate(buckets) if bucket["winner"]), None)
        value = gistemp_monthly.get(key)
        realised_current = bucket_index(value, buckets) if value is not None else None
        climatology = climatology_buckets(gistemp_monthly, buckets, key[1])

        end_date = event.get("endDate")
        settle_cutoff = None
        if end_date:
            try:
                settle_cutoff = datetime.fromisoformat(str(end_date).replace("Z", "+00:00")).timestamp()
            except ValueError:
                settle_cutoff = None
        release = releases.get(key)
        release_cutoff = release.timestamp() if release else None

        settle_prices = prices_before(histories, market_ids, settle_cutoff) if settle_cutoff else []
        release_prices = prices_before(histories, market_ids, release_cutoff) if release_cutoff else []

        settle = score(settle_prices, winning, climatology)
        settle_truth = score(settle_prices, realised_current, climatology)
        release_score = score(release_prices, winning, climatology)
        release_truth = score(release_prices, realised_current, climatology)
        clim_brier = round(multiclass_brier(climatology, winning) if winning is not None else 0.0, 6)

        rows.append({
            "month": month,
            "legs": len(buckets),
            "end_date": end_date,
            "gistemp_release": release.isoformat() if release else "",
            "days_end_minus_release": (
                round((datetime.fromisoformat(str(end_date).replace("Z", "+00:00")) - release).total_seconds() / 86400, 2)
                if release and end_date else ""
            ),
            "winner_index": winning if winning is not None else "",
            "current_index": realised_current if realised_current is not None else "",
            "climatology_brier": clim_brier,
            "settle_sum": settle["sum"] if settle["sum"] is not None else "",
            "settle_coherent": settle["coherent"],
            "settle_brier": settle["brier"] if settle["brier"] is not None else "",
            "settle_brier_truth": settle_truth["brier"] if settle_truth["brier"] is not None else "",
            "settle_prob_winner": settle["implied_on_realised"] if settle.get("implied_on_realised") is not None else "",
            "release_sum": release_score["sum"] if release_score["sum"] is not None else "",
            "release_coherent": release_score["coherent"],
            "release_brier": release_score["brier"] if release_score["brier"] is not None else "",
            "release_brier_truth": release_truth["brier"] if release_truth["brier"] is not None else "",
            "release_prob_winner": release_score["implied_on_realised"] if release_score.get("implied_on_realised") is not None else "",
            "settle_beats_climatology": (
                bool(settle["brier"] < clim_brier) if settle["brier"] is not None else ""
            ),
            "release_beats_climatology": (
                bool(release_score["brier"] < clim_brier) if release_score["brier"] is not None else ""
            ),
        })

    fieldnames = list(rows[0].keys()) if rows else []
    with (out_dir / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 6) if values else None

    settle_scored = [row for row in rows if row["settle_brier"] != ""]
    release_scored = [row for row in rows if row["release_brier"] != ""]
    truth_settle = [row for row in rows if row["settle_brier_truth"] != ""]
    truth_release = [row for row in rows if row["release_brier_truth"] != ""]

    summary = {
        "snapshot": str(snapshot.relative_to(REPO)),
        "rows": len(rows),
        "months_with_release": len(release_scored),
        "end_after_release": sum(1 for row in rows if row["days_end_minus_release"] != "" and float(row["days_end_minus_release"]) > 0),
        "end_before_release": sum(1 for row in rows if row["days_end_minus_release"] != "" and float(row["days_end_minus_release"]) < 0),
        "median_days_end_minus_release": (
            sorted(float(row["days_end_minus_release"]) for row in rows if row["days_end_minus_release"] != "")[
                len(release_scored) // 2
            ] if release_scored else None
        ),
        "settle_reading": {
            "scored": len(settle_scored),
            "coherent": sum(1 for row in settle_scored if row["settle_coherent"]),
            "mean_brier_winner": mean([float(row["settle_brier"]) for row in settle_scored]),
            "mean_brier_truth": mean([float(row["settle_brier_truth"]) for row in truth_settle]),
            "mean_prob_winner": mean([float(row["settle_prob_winner"]) for row in settle_scored]),
            "beats_climatology": sum(1 for row in settle_scored if row["settle_beats_climatology"] is True),
        },
        "post_release_reading": {
            "scored": len(release_scored),
            "coherent": sum(1 for row in release_scored if row["release_coherent"]),
            "mean_brier_winner": mean([float(row["release_brier"]) for row in release_scored]),
            "mean_brier_truth": mean([float(row["release_brier_truth"]) for row in truth_release]),
            "mean_prob_winner": mean([float(row["release_prob_winner"]) for row in release_scored]),
            "beats_climatology": sum(1 for row in release_scored if row["release_beats_climatology"] is True),
        },
        "climatology_mean_brier": mean([float(row["climatology_brier"]) for row in settle_scored]),
        "months_release_worse_than_settle": sum(
            1 for row in rows
            if row["settle_brier"] != "" and row["release_brier"] != ""
            and float(row["release_brier"]) > float(row["settle_brier"])
        ),
        "months_prob_winner_higher_at_settle": sum(
            1 for row in rows
            if row["settle_prob_winner"] != "" and row["release_prob_winner"] != ""
            and float(row["settle_prob_winner"]) > float(row["release_prob_winner"])
        ),
        "note": (
            "winner reading scores against the bracket the market settled on "
            "(the main case convention); truth reading scores against the "
            "current GISTEMP vintage bucket.  'settle' reads the price vector "
            "at the contract end date; 'post_release' reads it after the "
            "GISTEMP publication that carried the value, so it is a "
            "settlement echo and must not be reported as a forecast."
        ),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for row in rows:
        print(
            f"  {row['month']:>14} end-release={str(row['days_end_minus_release']):>6}d "
            f"settle: sum={str(row['settle_sum']):>7} p_win={str(row['settle_prob_winner']):>8} brier={str(row['settle_brier']):>8} | "
            f"release: sum={str(row['release_sum']):>7} p_win={str(row['release_prob_winner']):>8} brier={str(row['release_brier']):>8}"
        )


if __name__ == "__main__":
    main()
