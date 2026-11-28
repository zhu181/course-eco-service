"""Quantify the bias of the GISTEMP release proxy used by the main case.

The main case's reading-window declaration ("the contract's end date lies
*before* the GISTEMP publication, so the end-date price vector cannot
contain the settlement echo") is checked against a *proxy* for the
publication moment: ``first_release_snapshot``, the timestamp of the first
archived snapshot of the GISTEMP file that carries the month's value.

A snapshot's first appearance is not the publication instant.  The archive
captures the file after GISS has updated it, so the proxy is *late*: the
true publication moment lies somewhere in the window between the previous
capture and the first capture that carries the value.  A late proxy makes
the test "end date before publication" fire *more often* than it should,
i.e. the claim "the end-date reading contains no settlement echo" is made
conservatively.

This script quantifies the proxy error against the *declared* regular
release rule (GISS publishes the monthly update on the 8th of the
following month, 00:00 UTC).  The official publication date is **not
available** in the repository -- ``data/first_release/gistemp_first_release.csv``
carries no official-date column -- so the rule is used only as a stated
approximation and never as a fact.

Inputs (all committed):
  * ``data/first_release/gistemp_first_release.csv`` -- release proxies
  * ``research/raw/main_case_reading_sensitivity/scores.csv`` -- contract end dates

Outputs:
  * ``research/raw/gistemp_release_proxy_bias.csv`` -- one row per month
  * stdout -- the summary reproduced in the report

Usage::

    uv run python research/raw/gistemp_release_proxy_bias.py
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from course_eco_service.pipeline.reading_convention import (  # noqa: E402
    conventional_release_date,
    load_release_proxies,
    rule_date_at,
)

FIRST_RELEASE_CSV = REPO / "data" / "first_release" / "gistemp_first_release.csv"
END_DATES_CSV = REPO / "research" / "raw" / "main_case_reading_sensitivity" / "scores.csv"
OUT_CSV = REPO / "research" / "raw" / "gistemp_release_proxy_bias.csv"


def read_carrying_counts() -> dict[str, int]:
    """Number of archived snapshots that carry each month's value.

    A count of 1 means the archive captured the file only once in that
    month, so the release proxy for that month is late by construction.
    """
    counts: dict[str, int] = {}
    if not FIRST_RELEASE_CSV.exists():
        return counts
    with FIRST_RELEASE_CSV.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row.get("month_key") or "").strip()
            if not key:
                continue
            try:
                counts[key] = int(row.get("n_snapshots_carrying") or 0)
            except ValueError:
                counts[key] = 0
    return counts


def read_end_dates() -> dict[tuple[int, int], datetime]:
    """Contract end dates of the temperature ladders (from the reading-sensitivity artefact)."""
    ends: dict[tuple[int, int], datetime] = {}
    if not END_DATES_CSV.exists():
        return ends
    with END_DATES_CSV.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            stamp = (row.get("end_date") or "").strip()
            key = (row.get("month") or "").strip()
            if not stamp or not key:
                continue
            try:
                ends[_month_of(key)] = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                continue
    return ends


MONTHS = [
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
]


def _month_of(label: str) -> tuple[int, int]:
    """'April 2024' -> (2024, 4)."""
    parts = label.split()
    return int(parts[1]), MONTHS.index(parts[0].lower()) + 1


def stats(values: list[float]) -> dict[str, float | None]:
    """Min / median / max / mean of a list of day differences."""
    if not values:
        return {"min": None, "median": None, "max": None, "mean": None, "n": 0}
    ordered = sorted(values)
    middle = len(ordered) // 2
    median = (
        ordered[middle]
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2
    )
    return {
        "min": round(ordered[0], 2),
        "median": round(median, 2),
        "max": round(ordered[-1], 2),
        "mean": round(sum(ordered) / len(ordered), 2),
        "n": len(ordered),
    }


def days(delta: datetime) -> float:
    return round(delta.total_seconds() / 86400.0, 2)


def capture_cadence_days(n_snapshots_carrying: int) -> float:
    """Order-of-magnitude estimate of the archive's capture cadence.

    A month's value stays in the file for roughly a year and is carried by
    ``n_snapshots_carrying`` archived snapshots, so the snapshot cadence is
    about 365 / n days.  This is a *heuristic* (the capture list is not
    committed), used only to split "the release itself was late" from
    "the capture was late".
    """
    return 365.0 / n_snapshots_carrying if n_snapshots_carrying >= 2 else 365.0


def echo_state(end_date: datetime, proxy: datetime, n_carrying: int) -> str:
    """Classify the echo status of a month under the archive evidence.

    * ``echo``          -- end date is after the proxy: certainly echo-bearing
    * ``certified_echo_free`` -- even one capture cadence before the proxy the
      release had not happened yet, so the end-date reading cannot carry it
    * ``undetermined``  -- the release may have fallen between the end date
      and the proxy
    """
    if end_date > proxy:
        return "echo"
    lower = proxy - timedelta(days=capture_cadence_days(n_carrying))
    return "certified_echo_free" if lower > end_date else "undetermined"


def main() -> None:
    proxies = load_release_proxies(FIRST_RELEASE_CSV)
    end_dates = read_end_dates()
    carrying = read_carrying_counts()

    rows: list[dict[str, object]] = []
    for (year, month), proxy in sorted(proxies.items(), key=lambda item: item[1].first_appearance):
        end_date = end_dates.get((year, month))
        rule_date = conventional_release_date(year, month)
        proxy_minus_rule = days(proxy.first_appearance - rule_date)
        end_minus_proxy = days(end_date - proxy.first_appearance) if end_date else None
        end_minus_rule = days(end_date - rule_date) if end_date else None
        n_carrying = carrying.get(proxy.month_key, 0)
        cadence = round(capture_cadence_days(n_carrying), 2)
        state = echo_state(end_date, proxy.first_appearance, n_carrying) if end_date else ""
        rows.append(
            {
                "month_key": proxy.month_key,
                "release_proxy": proxy.first_appearance.isoformat(),
                "rule_date_next_month_8th": rule_date.isoformat(),
                "proxy_minus_rule_days": proxy_minus_rule,
                "end_date": end_date.isoformat() if end_date else "",
                "end_minus_proxy_days": end_minus_proxy if end_minus_proxy is not None else "",
                "end_minus_rule_days": end_minus_rule if end_minus_rule is not None else "",
                "end_before_proxy": (
                    "" if end_date is None else bool(end_date < proxy.first_appearance)
                ),
                "end_before_rule": (
                    "" if end_date is None else bool(end_date < rule_date)
                ),
                "snapshots_carrying": carrying.get(proxy.month_key, ""),
                "capture_cadence_days_est": cadence,
                "release_lag_lower_bound_days": round(proxy_minus_rule - cadence, 2),
                "echo_state": state,
            }
        )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    proxy_minus_rule = [float(row["proxy_minus_rule_days"]) for row in rows]
    end_minus_proxy = [
        float(row["end_minus_proxy_days"]) for row in rows if row["end_minus_proxy_days"] != ""
    ]
    end_minus_rule = [
        float(row["end_minus_rule_days"]) for row in rows if row["end_minus_rule_days"] != ""
    ]
    months_with_end = [row for row in rows if row["end_date"] != ""]
    before_proxy = [row for row in months_with_end if row["end_before_proxy"] is True]
    before_rule = [row for row in months_with_end if row["end_before_rule"] is True]
    flipped = [
        row["month_key"]
        for row in months_with_end
        if row["end_before_proxy"] is True and row["end_before_rule"] is False
    ]

    summary = {
        "months_with_release_proxy": len(rows),
        "months_with_end_date": len(months_with_end),
        "official_publication_date_available": False,
        "official_date_note": (
            "data/first_release/gistemp_first_release.csv has no official-date "
            "column; the regular release rule (8th of the following month, "
            "00:00 UTC) is used as a declared approximation, not as a fact."
        ),
        "proxy_minus_rule_days": stats(proxy_minus_rule),
        "proxy_later_than_rule_months": sum(1 for value in proxy_minus_rule if value > 0),
        "proxy_minus_rule_gt_7_days": sum(1 for value in proxy_minus_rule if value > 7),
        "proxy_minus_rule_gt_14_days": sum(1 for value in proxy_minus_rule if value > 14),
        "end_minus_proxy_days": stats(end_minus_proxy),
        "end_minus_rule_days": stats(end_minus_rule),
        "end_before_proxy_months": len(before_proxy),
        "end_before_rule_months": len(before_rule),
        "months_flipped_by_the_proxy": flipped,
        "rule_hour_sensitivity_end_before_rule": {
            f"{hour:02d}:00Z": sum(
                1
                for (year, month), proxy in proxies.items()
                if (year, month) in end_dates
                and end_dates[(year, month)] < rule_date_at(year, month, hour)
            )
            for hour in (0, 6, 8, 12, 18)
        },
        "archive_gap_months": [
            row["month_key"] for row in rows if row["snapshots_carrying"] == 1
        ],
        "echo_state_counts": {
            state: sum(1 for row in rows if row["echo_state"] == state)
            for state in ("certified_echo_free", "undetermined", "echo")
        },
        "undetermined_and_after_rule_months": [
            row["month_key"]
            for row in rows
            if row["echo_state"] == "undetermined" and row["end_minus_rule_days"] != ""
            and float(row["end_minus_rule_days"]) > 0
        ],
        "proxy_minus_rule_excluding_archive_gaps": stats(
            [
                float(row["proxy_minus_rule_days"])
                for row in rows
                if row["snapshots_carrying"] != 1
            ]
        ),
        "direction": (
            "the proxy is late, so 'end date before publication' fires more "
            "often under the proxy than under the regular release rule: the "
            "echo-free reading claim is conservative"
        ),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print()
    print(f"{'month':>9} {'proxy':>21} {'rule':>21} {'proxy-rule':>11} "
          f"{'end-proxy':>10} {'end-rule':>9}")
    for row in rows:
        print(
            f"{str(row['month_key']):>9} {str(row['release_proxy']):>21} "
            f"{str(row['rule_date_next_month_8th']):>21} "
            f"{row['proxy_minus_rule_days']:>11} {str(row['end_minus_proxy_days']):>10} "
            f"{str(row['end_minus_rule_days']):>9}"
        )


if __name__ == "__main__":
    main()
