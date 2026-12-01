"""Weekly earthquake count ladders: window arithmetic and the read-time profile.

The truth conventions behind this family (contract family, product id,
granularity, window) are registered in ``data/reference/resolution_sources.json``;
the five questions to answer before calling a truth conflict a market error
are written down in ``docs/data-sources.md``.

The weekly count ladders ask how many earthquakes above a magnitude threshold
occurred worldwide inside a one-week window, and settle against the USGS
catalogue.  Two properties of this family make it the most instructive one in
the study:

* the window is stated in **US Eastern time** (12:00 AM to 11:59 PM ET), so
  the UTC boundaries shift by an hour when daylight saving ends — an
  off-by-one-hour boundary turns 5 settled contracts into 9 mismatches;
* the window is *filled* over time, so the price set is coherent at several
  read times, and the profile across read times separates two different
  properties: **coherence** (do the prices add up) and **informativeness**
  (do they beat the climatological prior).  In this family the readings that
  are coherent before the window starts are barely better than climatology.

Every reading passes through the price-coherence gate before it is scored.

Usage::

    python -m course_eco_service.pipeline.earthquake_family --snapshot data/raw/<stamp>
    python -m course_eco_service.pipeline.earthquake_family --snapshot data/raw/<stamp> \
        --truth research/raw/earthquake_truth_table.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.contract_time import city_offset_hours
from course_eco_service.pipeline.coherence import coherence
from course_eco_service.pipeline.implied import (
    bucket_index,
    last_price_before,
    log_score,
    multiclass_brier,
    outcome_price_yes,
)
from course_eco_service.pipeline.snapshot import read_events

TITLE = re.compile(
    # Four of the 6.5 ladders carry a double space in the title
    # ("worldwide  September 7"), so the separator is a whitespace run.
    r"How many (?P<threshold>\d+(?:\.\d+)?) or above earthquakes worldwide\s+"
    r"(?P<start>[A-Za-z]+\s+\d{1,2})\s*-\s*(?P<end>[A-Za-z]+\s+\d{1,2})\?",
    re.IGNORECASE,
)
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def parse_date(text: str, year: int) -> datetime:
    """Parse ``'November 23'`` into a naive date in the given year."""
    name, _, day = text.partition(" ")
    month = MONTHS[name.strip().lower()]
    return datetime(year, month, int(day))


def window_bounds(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    """UTC bounds of a window stated in US Eastern time.

    The window starts at 12:00 AM ET on the first day and ends at 11:59 PM ET
    on the last day.  The offset is read at each boundary, because the
    window can contain the end of daylight saving.
    """
    start_et = start.replace(hour=0, minute=0, second=0, microsecond=0)
    end_et = end.replace(hour=23, minute=59, second=59, microsecond=0)
    start_offset = city_offset_hours("NYC", start_et.replace(tzinfo=timezone.utc))
    end_offset = city_offset_hours("NYC", end_et.replace(tzinfo=timezone.utc))
    return (
        (start_et - timedelta(hours=start_offset)).replace(tzinfo=timezone.utc),
        (end_et - timedelta(hours=end_offset)).replace(tzinfo=timezone.utc),
    )


def _iso(stamp: Any) -> datetime | None:
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None


def read_truth(path: Path | None) -> dict[str, dict[str, str]]:
    """Read the optional truth table, keyed by contract title."""
    if path is None:
        return {}
    out: dict[str, dict[str, str]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            out[(row.get("title") or "").strip()] = row
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed/earthquake_family_scores.csv", type=Path)
    parser.add_argument("--summary", default="data/processed/earthquake_family_summary.json", type=Path)
    parser.add_argument("--truth", type=Path, help="CSV with columns title, count, count_source")
    parser.add_argument(
        "--climatology",
        type=Path,
        help="CSV with columns title, probs (JSON list aligned to the ladder)",
    )
    args = parser.parse_args()

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    truths = read_truth(args.truth)
    climatologies = read_truth(args.climatology)

    rows: list[dict[str, Any]] = []
    for event in events:
        title = (event.get("title") or "").strip()
        match = TITLE.match(title)
        if not match:
            continue
        threshold = float(match.group("threshold"))
        ended = _iso(event.get("endDate"))
        created = _iso(event.get("startDate"))
        if ended is None:
            continue
        year = ended.year
        start_local = parse_date(match.group("start"), year)
        end_local = parse_date(match.group("end"), year)
        if end_local < start_local:
            end_local = parse_date(match.group("end"), year + 1)
        start_utc, end_utc = window_bounds(start_local, end_local)

        markets = event.get("markets") or []
        if not markets:
            continue
        buckets = []
        for market in markets:
            label = market.get("groupItemTitle") or ""
            lower, upper = parse_count_label(label)
            buckets.append(
                {
                    "label": label,
                    "lower": lower,
                    "upper": upper,
                    "market_id": str(market.get("id")),
                    "closed": bool(market.get("closed")),
                    "winner": (outcome_price_yes(market) or 0.0) > 0.99,
                }
            )
        labels = [b["label"] for b in buckets]

        winner = next((i for i, b in enumerate(buckets) if b["winner"]), None)
        truth_row = truths.get(title)
        truth_count = None
        truth_bucket = None
        if truth_row and (truth_row.get("count") or "").strip():
            truth_count = float(truth_row["count"])
            truth_bucket = bucket_index(truth_count, buckets)

        midpoint = start_utc + (end_utc - start_utc) / 2
        cutoffs = {
            "open": created.timestamp() if created else None,
            "window_start_minus_3d": (start_utc - timedelta(days=3)).timestamp(),
            "window_start": start_utc.timestamp(),
            "mid_window": midpoint.timestamp(),
            "window_end": end_utc.timestamp(),
            "settle": ended.timestamp(),
        }

        row: dict[str, Any] = {
            "title": title,
            "threshold": threshold,
            "window_start_utc": start_utc.isoformat(),
            "window_end_utc": end_utc.isoformat(),
            "legs": len(buckets),
            "labels": "|".join(labels),
            "settled": winner is not None,
            "winner_label": labels[winner] if winner is not None else "",
            "truth_count": truth_count,
            "truth_bucket_label": labels[truth_bucket] if truth_bucket is not None else "",
            "truth_in_winner_bucket": (truth_bucket == winner) if truth_bucket is not None else None,
        }

        for name, cutoff in cutoffs.items():
            prices = [last_price_before(histories.get(b["market_id"], []) or [], cutoff) for b in buckets]
            complete = all(price is not None for price in prices)
            numeric = [float(price) for price in prices if price is not None]
            verdict = coherence(numeric) if complete else coherence([])
            row[f"{name}_complete"] = complete
            row[f"{name}_price_sum"] = verdict.price_sum if complete else None
            row[f"{name}_overround"] = (verdict.price_sum - 1.0) if complete else None
            row[f"{name}_coherent"] = verdict.coherent if complete else False
            if complete and winner is not None:
                implied = [p / verdict.price_sum for p in numeric]
                row[f"{name}_implied_prob_on_winner"] = implied[winner]
                if verdict.coherent:
                    row[f"{name}_market_brier"] = multiclass_brier(implied, winner)
                    row[f"{name}_market_log_score"] = log_score(implied, winner)
                    if truth_bucket is not None:
                        # Second estimand: the same distribution scored against the
                        # catalogue count rather than against the market's own
                        # settlement.  The two differ on the windows where the
                        # USGS revised the catalogue after the market settled.
                        row[f"{name}_truth_brier"] = multiclass_brier(implied, truth_bucket)
                        row[f"{name}_truth_log_score"] = log_score(implied, truth_bucket)
                    climate_row = climatologies.get(title)
                    if climate_row and (climate_row.get("probs") or "").strip():
                        probs = json.loads(climate_row["probs"])
                        if len(probs) == len(buckets):
                            row[f"{name}_climatology_brier"] = multiclass_brier(probs, winner)
                            row[f"{name}_climatology_log_score"] = log_score(probs, winner)
                            row[f"{name}_market_beats_climatology"] = (
                                row[f"{name}_market_brier"] < row[f"{name}_climatology_brier"]
                            )
                            if truth_bucket is not None:
                                row[f"{name}_climatology_truth_brier"] = multiclass_brier(
                                    probs, truth_bucket
                                )
        rows.append(row)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if rows:
        columns: list[str] = []
        for row in rows:
            for key in row:
                if key not in columns:
                    columns.append(key)
        with args.out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)

    summary: dict[str, Any] = {
        "contracts": len(rows),
        "settled": sum(1 for r in rows if r["settled"]),
        "truth_available": sum(
            1 for r in rows if r["settled"] and r.get("truth_count") is not None
        ),
        "truth_in_winner_bucket": sum(
            1 for r in rows if r["settled"] and r.get("truth_in_winner_bucket") is True
        ),
        "truth_conflicts": sum(
            1 for r in rows if r["settled"] and r.get("truth_in_winner_bucket") is False
        ),
        "readings": {},
    }
    for name in ("open", "window_start_minus_3d", "window_start", "mid_window", "window_end", "settle"):
        coherent = [r for r in rows if r.get(f"{name}_coherent")]
        scored = [r for r in coherent if r.get(f"{name}_market_brier") is not None]
        summary["readings"][name] = {
            "complete": sum(1 for r in rows if r.get(f"{name}_complete")),
            "coherent": len(coherent),
            "scored": len(scored),
            "mean_market_brier": round(sum(r[f"{name}_market_brier"] for r in scored) / len(scored), 6)
            if scored
            else None,
            "mean_prob_on_winner": round(
                sum(r[f"{name}_implied_prob_on_winner"] for r in scored) / len(scored), 6
            )
            if scored
            else None,
            "mean_truth_brier": round(
                sum(r[f"{name}_truth_brier"] for r in scored if r.get(f"{name}_truth_brier") is not None)
                / max(1, sum(1 for r in scored if r.get(f"{name}_truth_brier") is not None)),
                6,
            )
            if any(r.get(f"{name}_truth_brier") is not None for r in scored)
            else None,
            "mean_climatology_brier": round(
                sum(
                    r[f"{name}_climatology_brier"]
                    for r in scored
                    if r.get(f"{name}_climatology_brier") is not None
                )
                / max(
                    1,
                    sum(1 for r in scored if r.get(f"{name}_climatology_brier") is not None),
                ),
                6,
            )
            if any(r.get(f"{name}_climatology_brier") is not None for r in scored)
            else None,
            "beats_climatology": sum(
                1
                for r in scored
                if r.get(f"{name}_market_beats_climatology") is True
            ),
            "mean_climatology_truth_brier": round(
                sum(
                    r[f"{name}_climatology_truth_brier"]
                    for r in scored
                    if r.get(f"{name}_climatology_truth_brier") is not None
                )
                / max(
                    1,
                    sum(
                        1
                        for r in scored
                        if r.get(f"{name}_climatology_truth_brier") is not None
                    ),
                ),
                6,
            )
            if any(r.get(f"{name}_climatology_truth_brier") is not None for r in scored)
            else None,
        }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def parse_count_label(label: str) -> tuple[float | None, float | None]:
    """Parse a count bracket label such as ``'≤6'``, ``'7'``, ``'more than 13'``."""
    text = label.strip().lower()
    if text.startswith("≤") or text.startswith("<="):
        upper = float(text[1:].strip())
        return 0.0, upper
    if text.startswith(">") or text.startswith("more than"):
        lower = float(text.replace("more than", "").strip())
        return lower + 1, None
    if "-" in text:
        low, _, high = text.partition("-")
        return float(low.strip()), float(high.strip())
    if text.isdigit():
        value = float(text)
        return value, value
    return None, None


if __name__ == "__main__":
    main()
