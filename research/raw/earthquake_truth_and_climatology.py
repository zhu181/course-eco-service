"""Rebuild the earthquake truth and climatology tables on one window convention.

The research replay (``research/raw/earthquake_weekly_replay.py``) queries the
USGS count endpoint over a window it builds with a **fixed** Eastern offset
(-4h).  That is right for the summer windows and wrong for the November ones:
after daylight saving ends, 12:00 AM Eastern is 05:00 UTC, not 04:00.  The
package module (``course_eco_service.pipeline.earthquake_family``) reads the
offset at each boundary instead, so the two conventions disagree on exactly
the November windows - and one hour is enough to move an earthquake count.

This script rebuilds both side tables with the daylight-saving-aware
convention, so the truth table, the climatology table and the package module
all use the same window:

``research/raw/earthquake_truth_table.csv``
    ``title,count,count_source`` - the USGS count for the contract window.

``research/raw/earthquake_climatology.csv``
    ``title,probs`` - the empirical distribution of the same calendar window
    over 2016-2025, aligned to the ladder's leg order.

The counts are cached in ``research/raw/earthquake_window_counts.json`` so a
re-run needs no network.

Usage::

    python research/raw/earthquake_truth_and_climatology.py --snapshot data/raw/<stamp>
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.request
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
    r"^How many (?P<threshold>\d+(?:\.\d+)?) or above earthquakes worldwide\s+"
    r"(?P<start>[A-Za-z]+\s+\d{1,2})\s*-\s*(?P<end>[A-Za-z]+\s+\d{1,2})\?$"
)
CLIMATOLOGY_YEARS = range(2016, 2026)
USER_AGENT = "course-eco-service-research/0.1 (+course project; contact: repository owner)"
COUNT_URL = "https://earthquake.usgs.gov/fdsnws/event/1/count"


def bucket_index(value: float, bounds: list[tuple[float | None, float | None]]) -> int | None:
    """Index of the bucket that contains ``value`` (lower closed, upper open)."""
    for index, (lower, upper) in enumerate(bounds):
        if lower is not None and value < lower:
            continue
        if upper is not None and value >= upper:
            continue
        return index
    return None


def fetch_count(start: str, end: str, threshold: float) -> int | None:
    """Count the events in a window, or None when the endpoint fails."""
    url = f"{COUNT_URL}?starttime={start}&endtime={end}&minmagnitude={threshold}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            return int(response.read().decode("utf-8").strip())
    except Exception:
        return None


def key_of(start: Any, end: Any, threshold: float) -> str:
    def stamp(moment: Any) -> str:
        return moment.strftime("%Y-%m-%dT%H:%M:%SZ")

    return f"{stamp(start)}|{stamp(end)}|{threshold}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--cache", default="research/raw/earthquake_window_counts.json", type=Path)
    parser.add_argument("--truth-out", default="research/raw/earthquake_truth_table.csv", type=Path)
    parser.add_argument(
        "--climatology-out", default="research/raw/earthquake_climatology.csv", type=Path
    )
    args = parser.parse_args()

    events = json.loads((args.snapshot / "events.json").read_text(encoding="utf-8"))
    cache: dict[str, Any] = {}
    if args.cache.exists():
        cache = json.loads(args.cache.read_text(encoding="utf-8"))

    truth_rows: list[dict[str, Any]] = []
    climatology_rows: list[dict[str, Any]] = []
    missing: list[str] = []
    fetched = 0

    for event in events:
        title = (event.get("title") or "").strip()
        match = TITLE.match(title)
        if not match:
            continue
        threshold = float(match.group("threshold"))
        ended = event.get("endDate")
        if not ended:
            continue
        year = int(str(ended)[:4])
        start_local = parse_date(match.group("start"), year)
        end_local = parse_date(match.group("end"), year)
        if end_local < start_local:
            end_local = parse_date(match.group("end"), year + 1)
        markets = event.get("markets") or []
        bounds = [parse_count_label(market.get("groupItemTitle") or "") for market in markets]
        # A window that has not closed yet has no truth: the count would be zero
        # by construction, not by observation.
        window_ended = end_local.date() <= datetime.now(timezone.utc).date()

        def count_for(year_value: int) -> int | None:
            nonlocal fetched
            start, end = window_bounds(
                start_local.replace(year=year_value), end_local.replace(year=year_value)
            )
            key = key_of(start, end, threshold)
            if key not in cache:
                cache[key] = fetch_count(
                    start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    threshold,
                )
                fetched += 1
                time.sleep(0.3)
            return cache[key]

        value = count_for(year)
        if value is not None and window_ended:
            truth_rows.append(
                {
                    "title": title,
                    "count": str(value),
                    "count_source": "USGS FDSN count endpoint, daylight-saving-aware Eastern window",
                }
            )

        masses = [0.0] * len(bounds)
        hits = 0
        for climatology_year in CLIMATOLOGY_YEARS:
            historical = count_for(climatology_year)
            if historical is None:
                continue
            hits += 1
            index = bucket_index(float(historical), bounds)
            if index is None:
                index = (
                    0
                    if float(historical) < (bounds[0][0] or float("-inf"))
                    else len(bounds) - 1
                )
            masses[index] += 1.0
        total = sum(masses)
        if not total:
            missing.append(title)
            continue
        climatology_rows.append({"title": title, "probs": json.dumps([m / total for m in masses])})

    args.cache.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    # As-of semantics (ticket 12): the count of each window is a replay against
    # the *current* USGS catalogue, because no settlement-time snapshot of the
    # catalogue is archived.  ``as_of`` therefore names the vintage the replay
    # used and ``source_checked_at`` records when the count was fetched; the two
    # must not be read as "the value as published at settlement" (ADR-0001).
    checked_at = datetime.fromtimestamp(args.cache.stat().st_mtime).isoformat(timespec="seconds")
    as_of = "current-catalog replay of the settlement window (counts are revised upstream)"
    for row in truth_rows:
        row["as_of"] = as_of
        row["source_checked_at"] = checked_at
    with args.truth_out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["title", "count", "count_source", "as_of", "source_checked_at"],
        )
        writer.writeheader()
        writer.writerows(truth_rows)
    with args.climatology_out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["title", "probs"])
        writer.writeheader()
        writer.writerows(climatology_rows)
    print(
        json.dumps(
            {
                "truth_rows": len(truth_rows),
                "climatology_rows": len(climatology_rows),
                "missing_climatology": missing,
                "requests": fetched,
                "cache": str(args.cache),
            },
            ensure_ascii=False,
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
