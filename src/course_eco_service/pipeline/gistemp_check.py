"""Check the GISTEMP settlement question against the current GISTEMP file.

PROTOTYPE (ticket 09, flagged item T2/T3). Two questions matter for the
paper's numbers:

1. BASELINE OFFSET. GISTEMP reports anomalies against 1951-1980. Literature
   and forecasting platforms often use a pre-industrial (1850-1900) baseline.
   The offset between the two is estimated here from the GISTEMP annual mean
   anomalies of the baseline decades, which average close to zero by
   construction on the 1951-1980 baseline.

2. FIRST RELEASE vs REVISED VALUES. Polymarket ladders settle against the
   value GISTEMP published at the time of resolution (the first release of
   the monthly value). The file we read today contains revised values. This
   script compares the current value for every settled month with the bracket
   that actually won on the market, and reports the months where the current
   value falls in a different bracket.

Usage::

    python -m course_eco_service.pipeline.gistemp_check --panel data/processed/ladder_panel.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

GISTEMP_URL = "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt"
REPO = Path(__file__).resolve().parents[3]
GISTEMP_CACHE = REPO / "data" / "reference" / "GLB.Ts+dSST.txt"
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def fetch_gistemp(force_download: bool = False) -> tuple[dict[tuple[int, int], float], dict[int, float], str]:
    """Return {(year, month): anomaly}, {year: annual mean anomaly}, header.

    The table is cached under ``data/reference/GLB.Ts+dSST.txt`` so that the
    whole pipeline can be replayed offline and so that every run sees the
    same GISTEMP vintage. The cache is refreshed only on request (or when it
    is missing).
    """
    text = ""
    if not force_download and GISTEMP_CACHE.exists():
        text = GISTEMP_CACHE.read_text(encoding="utf-8", errors="replace")
    if not text:
        request = urllib.request.Request(GISTEMP_URL, headers={"User-Agent": "course-eco-service/0.1"})
        with urllib.request.urlopen(request, timeout=60) as response:
            text = response.read().decode("utf-8", errors="replace")
        GISTEMP_CACHE.parent.mkdir(parents=True, exist_ok=True)
        GISTEMP_CACHE.write_text(text, encoding="utf-8", newline="\n")

    monthly: dict[tuple[int, int], float] = {}
    annual: dict[int, float] = {}
    header = ""
    for line in text.splitlines():
        if line.startswith("*") or not line.strip():
            continue
        if "base period" in line.lower() or "GLOBAL Land-Ocean" in line:
            header = line.strip()
            continue
        parts = line.split()
        if not parts or not parts[0].isdigit():
            continue
        year = int(parts[0])
        # The file stores hundredths of a degree ("in 0.01 degrees Celsius").
        values: list[float] = []
        for token in parts[1:]:
            if re.match(r"^-?\d+$", token):
                values.append(int(token) / 100.0)
            elif values:
                break
        for index, value in enumerate(values[:12]):
            monthly[(year, index + 1)] = value
        if len(values) >= 13:
            annual[year] = values[12]
    return monthly, annual, header


def month_key(label: str) -> tuple[int, int] | None:
    """Map a ladder month label such as 'April 2024' to (2024, 4)."""
    parts = label.split()
    if len(parts) != 2 or parts[0] not in MONTHS or not parts[1].isdigit():
        return None
    return int(parts[1]), MONTHS.index(parts[0]) + 1


def bracket_contains(lower: float | None, upper: float | None, value: float) -> bool:
    if lower is not None and value < lower:
        return False
    if upper is not None and value > upper:
        return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", default="data/processed/ladder_panel.csv", type=Path)
    parser.add_argument("--out", default="data/processed/gistemp_check.json", type=Path)
    args = parser.parse_args()

    monthly, annual, header = fetch_gistemp()
    rows = list(csv.DictReader(args.panel.open(encoding="utf-8")))

    # Group legs by ladder month.
    ladders: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        ladders.setdefault(row["month"], []).append(row)

    comparisons: list[dict[str, Any]] = []
    for month, legs in sorted(ladders.items()):
        key = month_key(month)
        if key is None or key not in monthly:
            continue
        value = monthly[key]
        winner = None
        for leg in legs:
            price = leg.get("snapshot_price_yes")
            if price not in (None, "") and float(price) > 0.99 and leg.get("closed") == "True":
                winner = leg
                break
        if winner is None:
            continue
        lower = float(winner["lower"]) if winner["lower"] else None
        upper = float(winner["upper"]) if winner["upper"] else None
        comparisons.append(
            {
                "month": month,
                "gistemp_current": value,
                "winning_bracket": winner["leg_label"],
                "lower": lower,
                "upper": upper,
                "current_value_in_winning_bracket": bracket_contains(lower, upper, value),
            }
        )

    revised_moves = [c for c in comparisons if not c["current_value_in_winning_bracket"]]

    # Baseline offset: mean annual anomaly over 1850-1880 relative to the
    # 1951-1980 baseline is negative; the pre-industrial offset is its
    # magnitude (a pre-industrial baseline sits below the 1951-1980 mean).
    pre_industrial = [annual[y] for y in range(1880, 1901) if y in annual]
    offset = sum(pre_industrial) / len(pre_industrial) if pre_industrial else None

    result = {
        "gistemp_url": GISTEMP_URL,
        "gistemp_header": header,
        "settled_months_compared": len(comparisons),
        "months_where_current_value_left_winning_bracket": len(revised_moves),
        "details": comparisons,
        "revisions_detail": revised_moves,
        "pre_industrial_offset_vs_1951_1980": offset,
        "note": (
            "A negative offset means the pre-industrial (1880-1900) mean "
            "anomaly lies below the 1951-1980 baseline, so a GISTEMP value of "
            "X corresponds to roughly X + |offset| above pre-industrial."
        ),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "settled_months_compared": result["settled_months_compared"],
                "months_where_current_value_left_winning_bracket": result["months_where_current_value_left_winning_bracket"],
                "pre_industrial_offset_vs_1951_1980": offset,
                "header": header,
            },
            ensure_ascii=False,
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
