#!/usr/bin/env python
"""Check that the packaged family numbers still equal the research-side numbers.

The family module inside the package (``pipeline/temp_daily_family.py``)
recomputes the city daily high-temperature numbers from a frozen snapshot and
an external truth table.  The research side (``research/raw/``) produced the
same numbers with a different code path, and the two code paths are only
comparable while they use the same conventions.  This script turns that
comparison into something that can be re-run:

1. the package artefacts are internally consistent (the summary is the
   aggregate of the per-event rows), and
2. the package numbers equal the research-side numbers field by field.

Exit status is non-zero when a comparison fails, so it can be used as a
pre-commit hook or a CI step.  The comparisons are exact: the two sides
agree bit for bit, and a drift in the last decimal is a signal, not noise.

Two denominators differ on purpose and the script reports them separately:

* the package summary's ``mean_price_sum`` is the mean over the **coherent**
  rows (the rows it scores), while the research replay's ``mean_price_sum``
  is the mean over the rows that have **at least one priced leg**; on the
  November window these are 146 and 148 rows, so the two numbers differ
  even though every scored value agrees;
* the research replay's ``climatology_brier`` scores the climatology against
  the **truth** band, which is the package's ``climatology_truth_brier``.

Usage::

    python scripts/verify_family_alignment.py
    python scripts/verify_family_alignment.py --package-summary data/processed/temp_daily_family_summary.json
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable

REPO = Path(__file__).resolve().parent.parent

# Research-side price replays, keyed by the family of the window.  The
# September window has no price-level counterpart: the settlement audit
# exists (``heat_daily_family_truth/window_0915_0921``) but the per-reading
# price replay was never run for it, so the ts family is only compared at
# the settlement level.  That gap is reported, not hidden.
SAMPLE_REPLAYS = (
    ("wu", "heat_daily_sample/window_0720_0726/summary.json"),
    ("aw", "heat_daily_sample/window_1110_1124/summary.json"),
)

# Research-side settlement audits (family -> window directory).
FAMILY_TRUTH_WINDOWS = (
    ("wu", "heat_daily_family_truth/window_0720_0726"),
    ("ts", "heat_daily_family_truth/window_0915_0921"),
    ("aw", "heat_daily_family_truth/window_1110_1116c"),
)


class Checks:
    """Collects comparisons and renders them as a table."""

    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str, str, str]] = []

    def add(self, name: str, expected: Any, actual: Any, note: str = "") -> bool:
        """Record one comparison and return whether the values agree."""
        ok = values_equal(expected, actual)
        status = "OK" if ok else "MISMATCH"
        self.rows.append(
            (
                name,
                format_value(expected),
                format_value(actual),
                status,
                note,
            )
        )
        return ok

    def info(self, name: str, detail: str) -> None:
        """Record a remark that is not a comparison."""
        self.rows.append((name, "-", "-", "INFO", detail))

    def skip(self, name: str, reason: str) -> None:
        """Record a comparison that could not be made."""
        self.rows.append((name, "-", "-", "SKIP", reason))

    @property
    def failures(self) -> list[tuple[str, str, str, str, str]]:
        return [row for row in self.rows if row[3] == "MISMATCH"]

    def render(self) -> str:
        width = max(len(row[0]) for row in self.rows) if self.rows else 10
        lines = [
            f"{'CHECK'.ljust(width)}  {'EXPECTED':>22}  {'ACTUAL':>22}  STATUS    NOTE"
        ]
        for name, expected, actual, status, note in self.rows:
            lines.append(
                f"{name.ljust(width)}  {expected.rjust(22)}  {actual.rjust(22)}  "
                f"{status:<8}  {note}"
            )
        return "\n".join(lines)


def values_equal(expected: Any, actual: Any) -> bool:
    """Compare two summary values exactly (integers, floats, strings)."""
    if expected is None or actual is None:
        return expected is actual
    if isinstance(expected, bool) or isinstance(actual, bool):
        return bool(expected) == bool(actual)
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if math.isnan(float(expected)) and math.isnan(float(actual)):
            return True
        return float(expected) == float(actual)
    return expected == actual


def format_value(value: Any) -> str:
    """Render one summary value for the comparison table."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    return str(value)


def number(value: Any) -> float | None:
    """Parse a CSV cell into a float, mapping blanks and NaN to ``None``."""
    if value is None or value == "":
        return None
    parsed = float(value)
    return None if math.isnan(parsed) else parsed


def mean(values: Iterable[float | None]) -> float | None:
    """Mean of the non-``None`` values, or ``None`` when there are none."""
    usable = [value for value in values if value is not None]
    return sum(usable) / len(usable) if usable else None


def load_rows(path: Path) -> list[dict[str, str]]:
    """Read the per-event score rows written by the family module."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def subset(
    rows: list[dict[str, str]], family: str, start: str | None, end: str | None
) -> list[dict[str, str]]:
    """Return the rows of one family inside an observation-date window."""
    selected = []
    for row in rows:
        if row["family"] != family:
            continue
        date = row["observation_date"]
        if start and date < start:
            continue
        if end and date > end:
            continue
        selected.append(row)
    return selected


def check_internal_consistency(
    checks: Checks, summary: dict[str, Any], rows: list[dict[str, str]]
) -> None:
    """Check that the summary is the aggregate of the per-event rows."""
    settled = [row for row in rows if row["settled"] == "True"]
    partition_ok = [row for row in rows if row["partition_ok"] == "True"]
    with_truth = [row for row in rows if row["truth_value"] != ""]
    hits = [row for row in rows if row["truth_in_winner_bucket"] == "True"]
    conflicts = [
        row
        for row in settled
        if row["truth_value"] != "" and row["truth_in_winner_bucket"] != "True"
    ]

    checks.add("summary.contracts", summary["contracts"], len(rows))
    checks.add("summary.settled", summary["settled"], len(settled))
    checks.add("summary.partition_ok", summary["partition_ok"], len(partition_ok))
    checks.add("summary.truth_available", summary["truth_available"], len(with_truth))
    checks.add(
        "summary.truth_in_winner_bucket",
        summary["truth_in_winner_bucket"],
        len(hits),
    )
    checks.add("summary.truth_conflicts", summary["truth_conflicts"], len(conflicts))

    for family, expected in summary["family_counts"].items():
        actual = sum(1 for row in rows if row["family"] == family)
        checks.add(f"summary.family_counts.{family}", expected, actual)

    for family, expected in summary["family_truth"].items():
        family_rows = [row for row in rows if row["family"] == family]
        actual = {
            "contracts": len(family_rows),
            "truth_available": sum(1 for row in family_rows if row["truth_value"] != ""),
            "truth_hits": sum(
                1 for row in family_rows if row["truth_in_winner_bucket"] == "True"
            ),
            "truth_conflicts": sum(
                1
                for row in family_rows
                if row["settled"] == "True"
                and row["truth_value"] != ""
                and row["truth_in_winner_bucket"] != "True"
            ),
        }
        for key, value in expected.items():
            checks.add(f"summary.family_truth.{family}.{key}", value, actual[key])

    for family, readings in summary["family_readings"].items():
        family_rows = [row for row in rows if row["family"] == family]
        for reading, expected in readings.items():
            complete = [
                row for row in family_rows if row[f"{reading}_complete"] == "True"
            ]
            coherent = [
                row for row in family_rows if row[f"{reading}_coherent"] == "True"
            ]
            actual = {
                "complete": len(complete),
                "coherent": len(coherent),
                "scored": len(coherent),
                "mean_price_sum": mean(
                    number(row[f"{reading}_price_sum"]) for row in coherent
                ),
                "mean_market_brier": mean(
                    number(row[f"{reading}_market_brier"]) for row in coherent
                ),
                "mean_truth_brier": mean(
                    number(row[f"{reading}_truth_brier"]) for row in coherent
                ),
                "mean_climatology_brier": mean(
                    number(row[f"{reading}_climatology_brier"]) for row in coherent
                ),
                "mean_climatology_truth_brier": mean(
                    number(row[f"{reading}_climatology_truth_brier"])
                    for row in coherent
                ),
                "beats_climatology": sum(
                    1
                    for row in coherent
                    if number(row[f"{reading}_truth_brier"]) is not None
                    and number(row[f"{reading}_climatology_truth_brier"]) is not None
                    and number(row[f"{reading}_truth_brier"])
                    < number(row[f"{reading}_climatology_truth_brier"])
                ),
                "beats_climatology_market_estimate": sum(
                    1
                    for row in coherent
                    if number(row[f"{reading}_market_brier"]) is not None
                    and number(row[f"{reading}_climatology_brier"]) is not None
                    and number(row[f"{reading}_market_brier"])
                    < number(row[f"{reading}_climatology_brier"])
                ),
            }
            for key, value in expected.items():
                checks.add(
                    f"summary.family_readings.{family}.{reading}.{key}",
                    value,
                    actual[key],
                )


def check_against_research(
    checks: Checks,
    rows: list[dict[str, str]],
    research_root: Path,
) -> None:
    """Check the package numbers against the research-side artefacts."""
    for family, relative in SAMPLE_REPLAYS:
        path = research_root / relative
        if not path.is_file():
            checks.skip(
                f"research.sample.{family}",
                f"missing research artefact {path.relative_to(REPO)}",
            )
            continue
        research = json.loads(path.read_text(encoding="utf-8"))
        overall = research["overall"]
        start, end = research["window"]
        window_rows = subset(rows, family, start, end)

        checks.add(
            f"research.sample.{family}.events",
            overall["events"],
            len(window_rows),
            f"{start}..{end}",
        )
        checks.add(
            f"research.sample.{family}.truth_available",
            overall["truth_available"],
            sum(1 for row in window_rows if row["truth_value"] != ""),
        )
        checks.add(
            f"research.sample.{family}.truth_in_winner_bucket",
            overall["truth_in_winner_bucket"],
            sum(1 for row in window_rows if row["truth_in_winner_bucket"] == "True"),
        )
        for reading in ("day_open", "end_date"):
            coherent = [
                row for row in window_rows if row[f"{reading}_coherent"] == "True"
            ]
            priced = [
                number(row[f"{reading}_price_sum"])
                for row in window_rows
                if number(row[f"{reading}_price_sum"]) is not None
            ]
            checks.add(
                f"research.sample.{family}.coherent_{reading}",
                overall[f"coherent_{reading}"],
                len(coherent),
            )
            checks.add(
                f"research.sample.{family}.mean_market_brier_{reading}",
                overall[f"mean_market_brier_{reading}"],
                mean(number(row[f"{reading}_market_brier"]) for row in coherent),
            )
            checks.add(
                f"research.sample.{family}.mean_truth_brier_{reading}",
                overall[f"mean_truth_brier_{reading}"],
                mean(number(row[f"{reading}_truth_brier"]) for row in coherent),
            )
            checks.add(
                f"research.sample.{family}.mean_climatology_brier_{reading}",
                overall[f"mean_climatology_brier_{reading}"],
                mean(
                    number(row[f"{reading}_climatology_truth_brier"])
                    for row in coherent
                ),
                "research scores climatology against the truth band",
            )
            checks.add(
                f"research.sample.{family}.beats_climatology_{reading}",
                overall[f"beats_climatology_{reading}"],
                sum(
                    1
                    for row in coherent
                    if number(row[f"{reading}_truth_brier"]) is not None
                    and number(row[f"{reading}_climatology_truth_brier"]) is not None
                    and number(row[f"{reading}_truth_brier"])
                    < number(row[f"{reading}_climatology_truth_brier"])
                ),
            )
            checks.add(
                f"research.sample.{family}.mean_price_sum_{reading}",
                overall[f"mean_price_sum_{reading}"],
                mean(priced),
                "research denominator: rows with at least one priced leg",
            )
            checks.info(
                f"package.mean_price_sum.{family}.{reading}",
                "package denominator: coherent rows only "
                f"({len(coherent)} rows; research denominator "
                f"{len(priced)} rows)",
            )

    # The September window (the ts family) has no research-side price replay,
    # so there is nothing to compare the readings against.  The gap is
    # reported rather than hidden: the ts family is only checked at the
    # settlement level, below.
    missing = [
        family
        for family, _ in FAMILY_TRUTH_WINDOWS
        if family not in {name for name, _ in SAMPLE_REPLAYS}
    ]
    for family in missing:
        checks.skip(
            f"research.sample.{family}",
            "no research-side price replay for this window; "
            "the family is compared at the settlement level only",
        )

    for family, relative in FAMILY_TRUTH_WINDOWS:
        directory = research_root / relative
        summary_path = directory / "summary.json"
        events_path = directory / "events.csv"
        if not summary_path.is_file() or not events_path.is_file():
            checks.skip(
                f"research.settlement.{family}",
                f"missing research artefact {directory.relative_to(REPO)}",
            )
            continue
        research = json.loads(summary_path.read_text(encoding="utf-8"))
        expected = research["by_family"].get(family)
        if expected is None:
            checks.skip(
                f"research.settlement.{family}",
                "research summary has no entry for this family",
            )
            continue
        with events_path.open(encoding="utf-8", newline="") as handle:
            dates = [row["observation_date"] for row in csv.DictReader(handle)]
        start, end = min(dates), max(dates)
        window_rows = subset(rows, family, start, end)
        checks.add(
            f"research.settlement.{family}.events",
            expected["events"],
            len(window_rows),
            f"{start}..{end}",
        )
        checks.add(
            f"research.settlement.{family}.scored",
            expected["scored"],
            sum(
                1
                for row in window_rows
                if row["settled"] == "True" and row["truth_value"] != ""
            ),
        )
        checks.add(
            f"research.settlement.{family}.hits",
            expected["hits"],
            sum(
                1
                for row in window_rows if row["truth_in_winner_bucket"] == "True"
            ),
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--package-summary",
        type=Path,
        default=REPO / "data/processed/temp_daily_family_summary.json",
    )
    parser.add_argument(
        "--package-scores",
        type=Path,
        default=REPO / "data/processed/temp_daily_family_scores.csv",
    )
    parser.add_argument(
        "--research-root",
        type=Path,
        default=REPO / "research/raw",
    )
    args = parser.parse_args(argv)

    for path in (args.package_summary, args.package_scores):
        if not path.is_file():
            print(f"missing package artefact: {path}", file=sys.stderr)
            return 2

    summary = json.loads(args.package_summary.read_text(encoding="utf-8"))
    rows = load_rows(args.package_scores)

    checks = Checks()
    check_internal_consistency(checks, summary, rows)
    check_against_research(checks, rows, args.research_root)

    print(checks.render())
    failures = checks.failures
    if failures:
        print(f"\nFAILED: {len(failures)} comparison(s) differ")
        return 1
    print(
        f"\nOK: {sum(1 for row in checks.rows if row[3] == 'OK')} comparisons agree, "
        f"{sum(1 for row in checks.rows if row[3] == 'SKIP')} skipped"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
