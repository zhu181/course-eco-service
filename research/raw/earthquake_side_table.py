"""Build the truth table the in-package earthquake family needs.

The package module (``course_eco_service.pipeline.earthquake_family``) reads a
frozen snapshot and one side table:

``earthquake_truth_table.csv``
    ``title,count,count_source`` - the number of earthquakes the USGS
    catalogue reports for the contract window.

The counts come from the research replay
(``research/raw/earthquake_weekly_replay.csv``), which queries the USGS FDSN
count endpoint for every window.  The catalogue is revised after the fact, so
the count is the catalogue's current state, not necessarily what the market
saw at settlement: five of the twenty-six settled windows differ from the
settlement outcome for that reason (see ADR-0001).  The table therefore keeps
``count_source`` explicit rather than presenting the count as ground truth
without qualification.

Usage::

    python research/raw/earthquake_side_table.py \
        --replay research/raw/earthquake_weekly_replay.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

SOURCE = "USGS FDSN count endpoint (catalogue state at the time of the replay)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", default="research/raw/earthquake_weekly_replay.csv", type=Path)
    parser.add_argument("--out", default="research/raw/earthquake_truth_table.csv", type=Path)
    args = parser.parse_args()

    rows: list[dict[str, str]] = []
    with args.replay.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            threshold = (row.get("threshold") or "").strip()
            window = (row.get("window") or "").strip()
            count = (row.get("usgs_count") or "").strip()
            if not threshold or not window or not count:
                continue
            rows.append(
                {
                    "title": f"How many {threshold} or above earthquakes worldwide {window}?",
                    "count": count,
                    "count_source": SOURCE,
                }
            )

    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["title", "count", "count_source"])
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({"rows": len(rows), "out": str(args.out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
