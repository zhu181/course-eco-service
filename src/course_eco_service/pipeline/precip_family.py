"""Monthly city precipitation ladders: calendar, cutoffs, coherence gate.

The truth conventions behind this family (contract family, product id,
granularity, window) are registered in ``data/reference/resolution_sources.json``;
the five questions to answer before calling a truth conflict a market error
are written down in ``docs/data-sources.md``.

The monthly precipitation ladders settle on the last day of the contract
month **in the city's local time**, and three of the 2026 contracts were
settled eight days late.  Two cutoffs therefore exist for every ladder and
both are reported:

``month_end``
    the last second of the contract month in the settlement city's local
    time.  This is the reading a forecaster would have used at the end of
    the month, before any settlement delay.
``end_date``
    the moment the contract actually settled.  For the delayed contracts
    this is eight days later and the reading contains information that did
    not exist at the end of the month.

The distinction is not cosmetic: the lead-time profile in
``research/ecosystem-service-contract-paths.md`` §1.2 shows that the family
only forms a coherent price set in the last days of the month, so the two
cutoffs answer different questions.

Every reading is put through the price-coherence gate before it may be
scored (see :mod:`course_eco_service.pipeline.coherence`).  A ladder whose
leg prices do not add up to one is kept in the diagnostic table and is not
scored: on this family the incoherent readings are the ones that would
otherwise look like the sharpest forecasts.

Usage::

    python -m course_eco_service.pipeline.precip_family --snapshot data/raw/<stamp>
    python -m course_eco_service.pipeline.precip_family --snapshot data/raw/<stamp> \
        --truth research/raw/precip_truth_table.csv --climatology research/raw/precip_climatology.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import covers_continuously, parse_measure_bucket
from course_eco_service.pipeline.contract_time import (
    month_end_utc,
    named_month,
    resolve_contract_month,
)
from course_eco_service.pipeline.coherence import coherence
from course_eco_service.pipeline.implied import (
    bucket_index,
    # ``bucket_index`` is kept for reference: ladders may publish their legs
    # out of order, so truth lookups use ``truth_bucket_index`` below instead.
    last_price_before,
    log_score,
    multiclass_brier,
    outcome_price_yes,
)
from course_eco_service.pipeline.snapshot import read_events

TITLE = re.compile(r"^Precipitation in (?P<city>[A-Za-z ]+?) in (?P<month>[A-Za-z]+)\?$")
UNIT_MM = re.compile(r"mm", re.IGNORECASE)
UNIT_INCH = re.compile(r"(\"|inches|inch|in\b)", re.IGNORECASE)

CITY_ALIASES = {
    "nyc": "NYC",
    "new york": "NYC",
    "new york city": "NYC",
    "seattle": "Seattle",
    "london": "London",
    "hong kong": "Hong Kong",
    "seoul": "Seoul",
}


def normalise_city(name: str) -> str:
    """Map the city name in a contract title to the settlement city."""
    cleaned = name.strip()
    if cleaned in CITY_ALIASES:
        return CITY_ALIASES[cleaned]
    lowered = cleaned.lower()
    for alias, canonical in CITY_ALIASES.items():
        if lowered == alias:
            return canonical
    return cleaned


def truth_bucket_index(value: float, buckets: list[dict[str, Any]]) -> int | None:
    """Index of the bucket containing ``value``, independent of leg order.

    Some ladders publish their legs out of order (Seattle 2026-01 lists
    ``3-4"`` last), and the shared ``bucket_index`` scan stops at the first band
    whose lower bound exceeds the value.  This helper inspects every band and
    keeps the containing one with the tightest lower bound.
    """
    hits: list[tuple[int, float]] = []
    for index, bucket in enumerate(buckets):
        lower, upper = bucket["lower"], bucket["upper"]
        if lower is not None and value < lower:
            continue
        if upper is not None and value > upper:
            continue
        hits.append((index, float("-inf") if lower is None else lower))
    if not hits:
        return None
    hits.sort(key=lambda item: item[1])
    return hits[-1][0]


def unit_of(labels: list[str]) -> str:
    """The measurement unit of a ladder, read from its labels."""
    joined = " ".join(labels)
    if UNIT_MM.search(joined):
        return "mm"
    if UNIT_INCH.search(joined):
        return "inch"
    return "unknown"


def _iso(stamp: Any) -> datetime | None:
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None


def read_table(path: Path | None, key_fields: tuple[str, ...]) -> dict[tuple[str, ...], dict[str, str]]:
    """Read an optional side table (truth or climatology) keyed by some fields."""
    if path is None:
        return {}
    rows: dict[tuple[str, ...], dict[str, str]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows[tuple((row.get(field) or "").strip() for field in key_fields)] = row
    return rows


def implied_from_prices(prices: list[float]) -> list[float]:
    """Multiplicative normalisation of the leg prices into a distribution."""
    total = sum(prices)
    if total <= 0:
        return [1.0 / len(prices)] * len(prices)
    return [price / total for price in prices]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed/precip_family_scores.csv", type=Path)
    parser.add_argument("--summary", default="data/processed/precip_family_summary.json", type=Path)
    parser.add_argument(
        "--truth",
        type=Path,
        help="CSV with columns city, month (YYYY-MM), truth_value, truth_kind, truth_source",
    )
    parser.add_argument(
        "--climatology",
        type=Path,
        help="CSV with columns city, month (YYYY-MM), probs (JSON list aligned to the ladder)",
    )
    args = parser.parse_args()

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    truths = read_table(args.truth, ("city", "month"))
    climatologies = read_table(args.climatology, ("city", "month"))

    rows: list[dict[str, Any]] = []
    for event in events:
        title = event.get("title", "")
        match = TITLE.match(title.strip())
        if not match:
            continue
        city = normalise_city(match.group("city"))
        month_number = named_month(match.group("month"))
        if month_number is None:
            continue

        created = _iso(event.get("startDate"))
        ended = _iso(event.get("endDate"))
        try:
            year, month, month_source = resolve_contract_month(month_number, created, ended, city)
        except ValueError:
            continue

        markets = event.get("markets") or []
        if not markets:
            continue
        buckets = []
        for market in markets:
            label = market.get("groupItemTitle") or ""
            lower, upper = parse_measure_bucket(label)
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
        unit = unit_of(labels)
        partition_ok, partition_problems = covers_continuously(
            [(b["lower"], b["upper"]) for b in buckets], allowed_gap=0.0, lower_end=0.0
        )

        cutoff_month_end = month_end_utc(year, month, city).timestamp()
        cutoff_end_date = ended.timestamp() if ended else None

        readings: dict[str, list[float | None]] = {}
        for name, cutoff in (
            ("month_end", cutoff_month_end),
            ("end_date", cutoff_end_date),
        ):
            readings[name] = [
                last_price_before(histories.get(bucket["market_id"], []) or [], cutoff)
                for bucket in buckets
            ]

        winner = next((i for i, b in enumerate(buckets) if b["winner"]), None)
        key = (city, f"{year:04d}-{month:02d}")
        truth_row = truths.get(key)
        truth_value = None
        truth_kind = None
        truth_bucket = None
        if truth_row:
            raw = (truth_row.get("truth_value") or "").strip()
            truth_value = float(raw) if raw else None
            truth_kind = (truth_row.get("truth_kind") or "").strip() or None
            if truth_value is not None:
                truth_bucket = truth_bucket_index(truth_value, buckets)

        row: dict[str, Any] = {
            "city": city,
            "month": f"{year:04d}-{month:02d}",
            "contract_month_source": month_source,
            "legs": len(buckets),
            "labels": "|".join(labels),
            "unit": unit,
            "partition_ok": partition_ok,
            "partition_problems": "|".join(partition_problems),
            "settled": winner is not None,
            "winner_label": buckets[winner]["label"] if winner is not None else "",
            "truth_value": truth_value,
            "truth_kind": truth_kind,
            "truth_bucket_label": buckets[truth_bucket]["label"] if truth_bucket is not None else "",
            "truth_in_winner_bucket": (truth_bucket == winner) if truth_bucket is not None else None,
        }

        for name, prices in readings.items():
            complete = all(price is not None for price in prices)
            numeric = [float(price) for price in prices if price is not None]
            verdict = coherence(numeric) if complete else coherence([])
            row[f"{name}_complete"] = complete
            row[f"{name}_price_sum"] = verdict.price_sum if complete else None
            row[f"{name}_overround"] = (verdict.price_sum - 1.0) if complete else None
            row[f"{name}_coherent"] = verdict.coherent if complete else False
            if complete:
                implied = implied_from_prices(numeric)
                row[f"{name}_implied_top_label"] = labels[max(range(len(implied)), key=lambda i: implied[i])]
                if winner is not None:
                    row[f"{name}_implied_prob_on_winner"] = implied[winner]
                    if verdict.coherent:
                        row[f"{name}_market_brier"] = multiclass_brier(implied, winner)
                        row[f"{name}_market_log_score"] = log_score(implied, winner)
                        if truth_bucket is not None:
                            # Second estimand: the same distribution scored against
                            # the observed monthly total rather than against the
                            # market's own settlement.  The two differ on the
                            # ladders whose settlement source could not be
                            # matched to the contract's own station.
                            row[f"{name}_truth_brier"] = multiclass_brier(implied, truth_bucket)
                            row[f"{name}_truth_log_score"] = log_score(implied, truth_bucket)
                    else:
                        row[f"{name}_market_brier"] = None
                        row[f"{name}_market_log_score"] = None
                climate = climatologies.get(key)
                if climate and climate.get("probs"):
                    probs = json.loads(climate["probs"])
                    if len(probs) == len(buckets) and winner is not None:
                        row[f"{name}_climatology_brier"] = multiclass_brier(probs, winner)
                        row[f"{name}_climatology_log_score"] = log_score(probs, winner)
                        if truth_bucket is not None:
                            row[f"{name}_climatology_truth_brier"] = multiclass_brier(
                                probs, truth_bucket
                            )
                        row[f"{name}_market_beats_climatology"] = (
                            row[f"{name}_market_brier"] is not None
                            and row[f"{name}_market_brier"] < row[f"{name}_climatology_brier"]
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

    def scored(prefix: str) -> list[dict[str, Any]]:
        return [r for r in rows if r.get(f"{prefix}_market_brier") is not None]

    summary = {
        "contracts": len(rows),
        "settled": sum(1 for r in rows if r["settled"]),
        "partition_ok": sum(1 for r in rows if r["partition_ok"]),
        "truth_available": sum(1 for r in rows if r["truth_value"] is not None),
        "truth_in_winner_bucket": sum(1 for r in rows if r["truth_in_winner_bucket"] is True),
        "truth_conflicts": sum(1 for r in rows if r["truth_in_winner_bucket"] is False),
        "readings": {},
    }
    for prefix in ("month_end", "end_date"):
        subset = scored(prefix)
        coherent = [r for r in rows if r.get(f"{prefix}_coherent")]
        summary["readings"][prefix] = {
            "complete": sum(1 for r in rows if r.get(f"{prefix}_complete")),
            "coherent": len(coherent),
            "scored": len(subset),
            "mean_market_brier": round(sum(r[f"{prefix}_market_brier"] for r in subset) / len(subset), 6)
            if subset
            else None,
            "mean_truth_brier": round(
                sum(
                    r[f"{prefix}_truth_brier"]
                    for r in subset
                    if r.get(f"{prefix}_truth_brier") is not None
                )
                / max(1, sum(1 for r in subset if r.get(f"{prefix}_truth_brier") is not None)),
                6,
            )
            if any(r.get(f"{prefix}_truth_brier") is not None for r in subset)
            else None,
            "mean_climatology_brier": round(
                sum(r[f"{prefix}_climatology_brier"] for r in subset if r.get(f"{prefix}_climatology_brier") is not None)
                / max(1, sum(1 for r in subset if r.get(f"{prefix}_climatology_brier") is not None)),
                6,
            )
            if any(r.get(f"{prefix}_climatology_brier") is not None for r in subset)
            else None,
            "beats_climatology": sum(
                1
                for r in subset
                if r.get(f"{prefix}_climatology_brier") is not None
                and r[f"{prefix}_market_brier"] < r[f"{prefix}_climatology_brier"]
            ),
        }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
