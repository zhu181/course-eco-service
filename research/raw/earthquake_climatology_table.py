"""Build the earthquake climatology table the in-package family needs.

For every weekly earthquake-count ladder the benchmark is the empirical
distribution of the same calendar window over the previous ten years
(2016-2025), taken from the USGS FDSN count endpoint.  The counts are read
from the research replay's cache, so the table is built offline:

``research/raw/earthquake_climatology.csv``
    ``title,probs`` - the ten-year distribution, aligned to the ladder's leg
    order (the order of the gamma markets).

Usage::

    python research/raw/earthquake_climatology_table.py \
        --snapshot data/raw/<stamp> --cache research/raw/earthquake_truth_cache.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from course_eco_service.pipeline.earthquake_family import (  # noqa: E402
    parse_count_label,
    parse_date,
    window_bounds,
)

TITLE = re.compile(
    r"^How many (?P<threshold>\d+(?:\.\d+)?) or above earthquakes worldwide "
    r"(?P<start>[A-Za-z]+ \d{1,2}) - (?P<end>[A-Za-z]+ \d{1,2})\?$"
)
CLIMATOLOGY_YEARS = range(2016, 2026)


def bucket_index(value: float, bounds: list[tuple[float | None, float | None]]) -> int | None:
    """Index of the bucket that contains ``value`` (lower closed, upper open)."""
    for index, (lower, upper) in enumerate(bounds):
        if lower is not None and value < lower:
            continue
        if upper is not None and value >= upper:
            continue
        return index
    return None


def cache_key(start: datetime, end: datetime, threshold: float) -> str:
    """The key the research replay uses for one cached USGS count."""
    def stamp(moment: datetime) -> str:
        return moment.strftime("%Y-%m-%dT%H:%M:%SZ")

    return f"{stamp(start)}|{stamp(end)}|{threshold}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--cache", default="research/raw/earthquake_truth_cache.json", type=Path)
    parser.add_argument("--out", default="research/raw/earthquake_climatology.csv", type=Path)
    args = parser.parse_args()

    events = json.loads((args.snapshot / "events.json").read_text(encoding="utf-8"))
    cache: dict[str, Any] = {}
    if args.cache.exists():
        cache = json.loads(args.cache.read_text(encoding="utf-8"))

    rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for event in events:
        title = (event.get("title") or "").strip()
        match = TITLE.match(title)
        if not match:
            continue
        threshold = float(match.group("threshold"))
        ended = event.get("endDate")
        if not ended:
            continue
        year = datetime.fromisoformat(str(ended).replace("Z", "+00:00")).year
        start_local = parse_date(match.group("start"), year)
        end_local = parse_date(match.group("end"), year)
        if end_local < start_local:
            end_local = parse_date(match.group("end"), year + 1)

        markets = event.get("markets") or []
        bounds = [parse_count_label(market.get("groupItemTitle") or "") for market in markets]
        masses = [0.0] * len(bounds)
        hits = 0
        for climatology_year in CLIMATOLOGY_YEARS:
            start, end = window_bounds(
                start_local.replace(year=climatology_year), end_local.replace(year=climatology_year)
            )
            value = cache.get(cache_key(start, end, threshold))
            if value is None:
                continue
            hits += 1
            index = bucket_index(float(value), bounds)
            if index is None:
                index = 0 if float(value) < (bounds[0][0] or float("-inf")) else len(bounds) - 1
            masses[index] += 1.0
        total = sum(masses)
        if not total:
            missing.append(title)
            continue
        rows.append({"title": title, "probs": json.dumps([m / total for m in masses])})

    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["title", "probs"])
        writer.writeheader()
        writer.writerows(rows)
    print(
        json.dumps(
            {"rows": len(rows), "missing": missing, "out": str(args.out)}, ensure_ascii=False, indent=1
        )
    )


if __name__ == "__main__":
    main()
