"""Build the side tables the in-package precipitation family needs.

The package module (``course_eco_service.pipeline.precip_family``) reads a
frozen snapshot and two side tables:

``precip_truth_table.csv``
    ``city,month,truth_value,truth_kind,truth_source`` - the observed monthly
    total and where it came from.  Taken from the research replay
    (``precip_city_panel_scores.csv``); ``truth_kind`` keeps the three states
    apart (``exact`` / ``substituted`` / ``unresolved``).

``precip_climatology.csv``
    ``city,month,probs`` - the 1991-2020 empirical distribution of that
    calendar month, aligned to the ladder's leg order.  Computed from the
    cached ACIS monthly totals and the Met Office Heathrow series, using the
    research script's own ``climatology`` function so that the benchmark is
    the one already documented in the research notes.

Both tables are keyed by ``(city, YYYY-MM)`` and use the leg order of the
gamma markets, which is the order the package module reads.

Usage::

    python research/raw/precip_side_tables.py \
        --snapshot data/raw/<stamp> --legs research/raw/precip_city_panel_scores.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "src"))

import precip_city_panel as panel  # noqa: E402

from course_eco_service.pipeline.buckets import parse_measure_bucket  # noqa: E402
from course_eco_service.pipeline.contract_time import (  # noqa: E402
    named_month,
    resolve_contract_month,
)
from course_eco_service.pipeline.precip_family import normalise_city  # noqa: E402

TITLE = re.compile(r"^Precipitation in (?P<city>[A-Za-z ]+?) in (?P<month>[A-Za-z]+)\?$")


def _iso(value: Any) -> Any:
    if not value:
        return None
    from datetime import datetime

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--legs", default="research/raw/precip_city_panel_scores.csv", type=Path)
    parser.add_argument("--cache", default="research/raw/precip_truth_cache.json", type=Path)
    parser.add_argument("--truth-out", default="research/raw/precip_truth_table.csv", type=Path)
    parser.add_argument("--climatology-out", default="research/raw/precip_climatology.csv", type=Path)
    args = parser.parse_args()

    events = json.loads((args.snapshot / "events.json").read_text(encoding="utf-8"))
    cache: dict[str, Any] = {}
    if args.cache.exists():
        cache = json.loads(args.cache.read_text(encoding="utf-8"))

    climatology_rows: list[dict[str, Any]] = []
    missing_climatology: list[str] = []
    for event in events:
        match = TITLE.match((event.get("title") or "").strip())
        if not match:
            continue
        city = normalise_city(match.group("city"))
        month_number = named_month(match.group("month"))
        if month_number is None:
            continue
        created = _iso(event.get("startDate"))
        ended = _iso(event.get("endDate"))
        try:
            year, month, _ = resolve_contract_month(month_number, created, ended, city)
        except ValueError:
            continue
        markets = event.get("markets") or []
        buckets = [
            parse_measure_bucket(market.get("groupItemTitle") or "") for market in markets
        ]
        probs = panel.climatology(city, month, buckets, cache)
        key = f"{year:04d}-{month:02d}"
        if probs is None:
            missing_climatology.append(f"{city} {key}")
            continue
        climatology_rows.append({"city": city, "month": key, "probs": json.dumps(probs)})

    with args.climatology_out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["city", "month", "probs"])
        writer.writeheader()
        writer.writerows(climatology_rows)

    months = {name: index + 1 for index, name in enumerate(panel.MONTHS)}
    # As-of semantics (ticket 12): the truth value of a month is the series as
    # fetched from the area product, not a snapshot of the source as published at
    # settlement (ADR-0001).  ``as_of`` names that vintage and
    # ``source_checked_at`` records when the series was fetched.
    checked_at = (
        datetime.fromtimestamp(args.cache.stat().st_mtime).isoformat(timespec="seconds")
        if args.cache.exists()
        else ""
    )
    as_of = "series as fetched from the area product (no settlement-time snapshot archived)"
    truth_rows: list[dict[str, Any]] = []
    with args.legs.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            month = months.get((row.get("month") or "").strip())
            year = (row.get("year") or "").strip()
            if month is None or not year:
                continue
            truth_value = (row.get("truth_value") or "").strip()
            truth_rows.append(
                {
                    "city": (row.get("city") or "").strip(),
                    "month": f"{int(year):04d}-{month:02d}",
                    "truth_value": truth_value,
                    "truth_kind": (row.get("truth_kind") or "").strip(),
                    "truth_source": (row.get("truth_source") or "").strip(),
                    "as_of": as_of if truth_value else "",
                    "source_checked_at": checked_at if truth_value else "",
                }
            )
    with args.truth_out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "city",
                "month",
                "truth_value",
                "truth_kind",
                "truth_source",
                "as_of",
                "source_checked_at",
            ],
        )
        writer.writeheader()
        writer.writerows(truth_rows)

    print(
        json.dumps(
            {
                "climatology_rows": len(climatology_rows),
                "climatology_missing": missing_climatology,
                "truth_rows": len(truth_rows),
                "snapshot": str(args.snapshot),
            },
            ensure_ascii=False,
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
