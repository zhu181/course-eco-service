"""Build the merged truth and climatology tables for the path J family module.

The package module (``course_eco_service.pipeline.temp_daily_family``) reads
truth and climatology from outside the package as CSV tables (ticket 02), and
the three contract families of path J settle in three non-overlapping windows
(ticket 19).  This script merges the per-window research artefacts into one
table per side:

truth
    July (wu) and November (aw) rows come from the sample replay windows;
    September (ts) has no sample replay, so its rows are taken from the
    per-family settlement audit (``heat_daily_family_truth``) and the rule id
    is mapped to the ``<family>_<rule>`` convention the replay uses.
climatology
    July and November rows come from the sample replay windows; September is
    back-filled here with the same baselines the replay uses (ACIS ``maxt``
    1991-2025 for the eight US cities, Open-Meteo ERA5 daily maxima for
    Paris and Seoul), bucketed into each event's ladder.

Usage::

    python research/raw/heat_daily_family_tables.py \
        --start 2026-09-15 --end 2026-09-21

The output lands in ``research/raw/heat_daily_family/`` (research side only;
nothing here enters the package).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import heat_daily_sample_replay as replay  # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "heat_daily_family"
SAMPLE = ROOT / "heat_daily_sample"
FAMILY_TRUTH = ROOT / "heat_daily_family_truth"
ENUMERATION = ROOT / "heat_daily_family" / "events.json.gz"

# The three settlement windows of path J (ticket 19): the contract family
# switches by month, so each window belongs to exactly one source.
WINDOWS = {
    "wu": (date(2026, 7, 20), date(2026, 7, 26)),
    "ts": (date(2026, 9, 15), date(2026, 9, 21)),
    "aw": (date(2026, 11, 10), date(2026, 11, 24)),
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, str]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def load_events() -> list[dict]:
    with gzip.open(ENUMERATION, "rt", encoding="utf-8") as handle:
        return json.load(handle)["events"]


def window_events(events: list[dict], window: tuple[date, date]) -> list[dict]:
    start, end = window
    selected = []
    for event in events:
        if not event.get("closed"):
            continue
        day = date.fromisoformat(event["end_date"][:10])
        if start <= day <= end:
            selected.append(event)
    return selected


def merge_truth() -> list[dict[str, str]]:
    rows: dict[tuple[str, str], dict[str, str]] = {}
    for name in ("window_0720_0726", "window_1110_1124"):
        for row in read_csv(SAMPLE / name / "truth_table.csv"):
            rows[(row["city"], row["observation_date"])] = dict(row)
    # The September window has no sample replay; the per-family settlement
    # audit carries the truth value and the rule id.
    for row in read_csv(FAMILY_TRUTH / "window_0915_0921" / "events.csv"):
        family = row["family"]
        rows[(row["city"], row["observation_date"])] = {
            "city": row["city"],
            "observation_date": row["observation_date"],
            "truth_value": row["truth_value"],
            "truth_source": f"{family} rule, station {row['station']}, 2 report type(s)",
            "truth_kind": f"{family}_{row['rule']}",
            "truth_label": row["truth_label"],
        }
    return [rows[key] for key in sorted(rows)]


def climatology_for(
    city: str, obs_day: date, labels: list[str], baselines: dict[str, dict]
) -> tuple[list[str], list[float]] | None:
    """Climatology probabilities for one ladder, mirroring the replay.

    The replay buckets the (month, day) samples of the city's baseline into
    the event's bands and normalises the counts; February 29 falls back to
    February 28.  The same convention is used here so the September rows are
    comparable with the July and November rows.
    """
    bands = [replay.parse_band(label) for label in labels]
    baseline = baselines.get(city)
    if baseline is None:
        return None
    samples = baseline.get((obs_day.month, obs_day.day))
    if samples is None:
        samples = baseline.get((obs_day.month, 28), [])
    if not samples:
        return None
    counts: dict[int, int] = defaultdict(int)
    for sample in samples:
        index = replay.band_index(sample, bands)
        if index is not None:
            counts[index] += 1
    total = sum(counts.values())
    if total <= 0:
        return None
    probs = [counts.get(index, 0) / total for index in range(len(bands))]
    return labels, probs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2026-09-15")
    parser.add_argument("--end", default="2026-09-21")
    args = parser.parse_args()

    truth_rows = merge_truth()
    write_csv(
        OUT_DIR / "truth_table.csv",
        truth_rows,
        ["city", "observation_date", "truth_value", "truth_source", "truth_kind", "truth_label"],
    )
    print(f"truth rows: {len(truth_rows)}")

    climatology_rows: list[dict[str, str]] = {}
    for name in ("window_0720_0726", "window_1110_1124"):
        for row in read_csv(SAMPLE / name / "climatology_table.csv"):
            climatology_rows[(row["city"], row["observation_date"])] = dict(row)
    print(f"climatology rows from the replay windows: {len(climatology_rows)}")

    # September back-fill: one baseline request per city, then the same
    # bucketing the replay uses.
    baselines: dict[str, dict] = {}
    op = replay.opener()
    for slug, cfg in replay.CITIES.items():
        city = slug
        if cfg.get("acis"):
            baselines[city] = replay.acis_climatology(cfg["acis"], "1991-01-01", "2025-12-31", op)
        else:
            baselines[city] = replay.reanalysis_climatology(slug, "1991-01-01", "2025-12-31", op)
        print(f"baseline {city}: {sum(len(v) for v in baselines[city].values())} samples")

    events = load_events()
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    backfilled = 0
    for event in window_events(events, (start, end)):
        city_slug = event.get("city_slug", "")
        obs_day = date.fromisoformat(event["end_date"][:10])
        if (city_slug, obs_day.isoformat()) in climatology_rows:
            continue
        labels = [leg["group_item_title"] for leg in event.get("legs", [])]
        result = climatology_for(city_slug, obs_day, labels, baselines)
        if result is None:
            continue
        labels_out, probs = result
        # Keep full precision: the replay windows (wu/aw) store unrounded
        # probabilities, and the package verify requires bit-exact agreement.
        climatology_rows[(city_slug, obs_day.isoformat())] = {
            "city": city_slug,
            "observation_date": obs_day.isoformat(),
            "labels": json.dumps(labels_out, ensure_ascii=False),
            "probs": json.dumps(probs, ensure_ascii=False),
        }
        backfilled += 1
    print(f"September rows back-filled: {backfilled}")

    rows = [
        climatology_rows[key]
        for key in sorted(climatology_rows)
        if climatology_rows[key].get("labels") and climatology_rows[key].get("probs")
    ]
    write_csv(
        OUT_DIR / "climatology_table.csv",
        rows,
        ["city", "observation_date", "labels", "probs"],
    )
    print(f"climatology rows written: {len(rows)}")


if __name__ == "__main__":
    main()
