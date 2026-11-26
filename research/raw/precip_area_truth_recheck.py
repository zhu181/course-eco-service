"""Re-check the precipitation family truth with the contract's own area series.

The precipitation contracts resolve on NWS *area* products ("Central Park
NY", "Seattle City Area").  The first pass could only reach station series
(USW00094728 for New York, USW00024233 for Seattle), and the six
Seattle months were therefore marked ``truth_kind="substituted"`` and counted
as conflicts with the market's own settlement.

RCC-ACIS also exposes the area series themselves (``NYCthr``,
``SEWthr``).  This script recomputes the monthly totals from those series and
compares them with the market's winning bracket, which is the contract's own
resolution口径.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, "research/raw")
import precip_city_panel as pcp  # noqa: E402

SCORES = Path("research/raw/precip_city_panel_scores.csv")
OUT = Path("research/raw/precip_area_truth_recheck.json")

AREAS = {
    "NYC": "NYCthr",
    "Seattle": "SEWthr",
}

MONTH_NUMBER = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}


def main() -> None:
    rows = list(csv.DictReader(SCORES.open(encoding="utf-8")))
    cache: dict[tuple[str, int], dict[int, float]] = {}
    results = []
    for row in rows:
        city = row["city"]
        if city not in AREAS or row["settled"] != "True":
            continue
        year = int(row["year"])
        month = MONTH_NUMBER[row["month"]]
        sid = AREAS[city]
        key = (sid, year)
        if key not in cache:
            totals, _missing = pcp.acis_monthly_totals(sid, year)
            cache[key] = totals
        area_total = cache[key].get(month)
        labels = row["labels"].split("|")
        buckets = [pcp.parse_precip_bucket(label) for label in labels]
        winner = row["winner_label"]
        winner_index = labels.index(winner) if winner in labels else None
        area_index = (
            pcp.bucket_index(area_total, buckets) if area_total is not None else None
        )
        station_value = float(row["truth_value"]) if row["truth_value"] else None
        station_index = (
            pcp.bucket_index(station_value, buckets)
            if station_value is not None
            else None
        )
        results.append(
            {
                "city": city,
                "month": row["month"],
                "year": year,
                "acis_area_sid": sid,
                "area_total": area_total,
                "area_bucket_label": labels[area_index] if area_index is not None else None,
                "area_in_winner_bucket": (
                    area_index is not None and area_index == winner_index
                ),
                "station_value": station_value,
                "station_bucket_label": (
                    labels[station_index] if station_index is not None else None
                ),
                "station_in_winner_bucket": (
                    station_index is not None and station_index == winner_index
                ),
                "winner_label": winner,
                "winner_index": winner_index,
                "area_index": area_index,
                "station_index": station_index,
            }
        )

    area_hits = sum(1 for r in results if r["area_in_winner_bucket"])
    station_hits = sum(1 for r in results if r["station_in_winner_bucket"])
    summary = {
        "months": len(results),
        "area_matches_winner": area_hits,
        "area_conflicts_with_winner": len(results) - area_hits,
        "station_matches_winner": station_hits,
        "station_conflicts_with_winner": len(results) - station_hits,
        "months_where_area_differs_from_station": sum(
            1
            for r in results
            if r["area_bucket_label"] != r["station_bucket_label"]
        ),
    }
    OUT.write_text(
        json.dumps({"summary": summary, "months": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    for r in results:
        if r["area_bucket_label"] != r["station_bucket_label"]:
            print(
                f"- {r['city']:8s} {r['year']}-{MONTH_NUMBER[r['month']]:02d} "
                f"winner={r['winner_label']:>10s} area={r['area_total']} -> {r['area_bucket_label']} "
                f"| station={r['station_value']} -> {r['station_bucket_label']}"
            )


if __name__ == "__main__":
    main()
