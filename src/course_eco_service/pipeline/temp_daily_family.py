"""City daily high-temperature ladders: the family module for path J.

The truth conventions behind this family (contract family, product id,
granularity, window) are registered in ``data/reference/resolution_sources.json``;
the five questions to answer before calling a truth conflict a market error
are written down in ``docs/data-sources.md``.

The city daily high-temperature ladders (``Highest temperature in <City> on
<date>?``) form a *panel* rather than a one-off contract family: one ladder
appears per city per day, with eleven mutually exclusive legs.  Each ladder
is a temperature band ladder, so the legs partition the temperature axis and
the family can be scored with the same machinery as the other two families
(:mod:`course_eco_service.pipeline.precip_family` and
:mod:`course_eco_service.pipeline.earthquake_family`).

Two readings are supported and one of them has to be named explicitly on the
command line, because the reading decides what the numbers mean:

``day_open``
    the price at the local open of the observation day, i.e. before the
    observation day has produced its own weather.  This is the honest
    nowcast reading.
``end_date``
    the price at the contract's own settlement instant.  The market prints
    the settlement outcome at that point, so this reading is contaminated by
    the settlement print for the winning leg.

The two estimands are reported separately and never mixed:

``mean_market_brier``
    the market's implied distribution scored against the market's own
    settlement band (the winning leg).  This measures how well the price
    that the market printed matches the outcome the market printed.
``mean_truth_brier``
    the market's implied distribution scored against the truth band, i.e.
    the band that contains the independently reconstructed observation.  This
    is the estimand that says something about the weather.

``--date-window`` / ``--window``

    optional selection of the settlement windows.  The family is a panel:
    the same eleven-leg ladder grows one day at a time across the whole
    season, and the three contract families settle in three disjoint local
    date windows (wu 2026-07-20→07-26, ts 2026-09-15→09-21, aw
    2026-11-10→11-24).  Running the module over the full-season snapshot
    without windows would mix three families with different settlement
    windows and station conventions into one aggregate, which is why the
    selection exists.

    ``--date-window START:END`` (repeatable) keeps the events whose
    observation day falls in the inclusive local date range; ``--window
    NAME`` (repeatable) expands a named preset (``wu``, ``ts``, ``aw``) to
    the same range.  A window filters events only: inside a window the
    family identification, the price readings, the coherence gate and the
    Brier scoring run exactly as without it.  With no selection the output
    is identical to the unfiltered run (and the summary carries no
    ``date_windows`` key).  With a selection the summary gains a
    ``date_windows`` field that reports, per window, the contract and leg
    counts with the family breakdown.

The window presets are read from the snapshot's ``manifest.json`` when it
names the same three disjoint settlement windows; otherwise they fall back
to :data:`WINDOW_PRESETS`.  A manifest that records one wide sweep range
(the full-season snapshot) is a collection parameter, not a settlement
window, so it is not adopted.  When a selection is active the summary
records ``window_source`` (``"manifest"`` or ``"builtin"``).

Mixed-window guard
------------------

The unfiltered run is only safe on a snapshot that stays inside the frozen
panel.  Running the full-season snapshot without a window silently aggregates
events from many observation days, three settlement windows and three station
conventions into one mean, so the module refuses to do that by default.

After classifying every event by the preset window that contains its
observation day, the guard fires when **at least two disjoint preset windows
are covered** and either (a) any event lies outside all three frozen windows,
or (b) the number of scorable events inside the covered windows exceeds the
frozen scorable size of that window set (wu 70, ts 70, aw 150; 290 in total).
A snapshot restricted to one window, or to a subset of one window, is not a
mixture and passes.  The frozen three-window snapshot passes silently because
its 290 events sit exactly at the frozen scale and none fall outside.

The error names the event counts per window and points at the three escapes::

    --window all              reproduce the frozen three-window panel
    --date-window START:END   select another settlement window explicitly
    --allow-mixed-windows     keep the mixed aggregate deliberately; the
                              summary gets "mixed_windows": true and a
                              warning is printed on stderr

Truth and climatology come from outside the package as CSV tables
(``--truth``, ``--climatology``); the fetching and reconstruction of the
observations stays in ``research/raw`` (see ticket 02).

Example::

    python -m course_eco_service.pipeline.temp_daily_family \
        --snapshot data/raw/<stamp> \
        --reading day_open --reading end_date \
        --truth research/raw/heat_daily_family/truth_table.csv \
        --climatology research/raw/heat_daily_family/climatology_table.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timezone
from collections import Counter
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import covers_continuously, parse_temperature_band
from course_eco_service.pipeline.contract_time import local_day_start_utc
from course_eco_service.pipeline.coherence import coherence
from course_eco_service.pipeline.implied import last_price_before, log_score, multiclass_brier, outcome_price_yes
from course_eco_service.pipeline.snapshot import read_events, read_histories

# The contract title: "Highest temperature in Atlanta on November 10?" and
# "Highest temperature in Seoul (Incheon) on November 10?".
TITLE = re.compile(r"^Highest temperature in (?P<city>.+?) on (?P<month>[A-Za-z]+) (?P<day>\d{1,2})\?$")

# The slug carries the city token used by the truth and climatology tables:
# "highest-temperature-in-atlanta-on-november-10-2026".
SLUG = re.compile(r"^highest-temperature-in-(?P<city>[a-z\-]+)-on-[a-z]+-\d{1,2}-\d{4}$")

# The three contract shapes of path J, named after the data source the
# contract settles on.  The source is named in the contract's own
# ``resolutionSource``, so the family can be recognised from the snapshot
# alone.
FAMILY_SOURCES = (
    ("aviationweather.gov", "aw"),
    ("weather.gov/wrh/timeseries", "ts"),
    ("wunderground.com", "wu"),
)

# The label of a leg: "61°F or below", "62-63°F", "80°F or higher", "9°C".
LEGITIMATE_LADDER = re.compile(r"^(?:[-+]?\d+(?:\.\d+)?\s*(?:°|º)?\s*[FC]?\s*(?:or\s+(?:below|less|higher|more))?|[-+]?\d+(?:\.\d+)?\s*(?:-|to|–|—)\s*[-+]?\d+(?:\.\d+)?\s*(?:°|º)?\s*[FC]?|[-+]?\d+(?:\.\d+)?\s*(?:°|º)?\s*[FC])$")

# The temperature ladders are written on whole degrees, so the legs are
# inclusive intervals of integers ("62-63" is 62 and 63).  The label writes
# the closed upper edge, which leaves a one-unit gap between two
# neighbouring legs; the partition check has to allow exactly that.
LADDER_GAP = 1.0

# The named settlement-window presets.  The dates are the local observation
# days of the three frozen windows of path J (ticket 21); ``all`` expands to
# the three of them, so one flag reproduces the frozen panel from the
# full-season snapshot.
#
# These are the fallback values.  ``load_window_presets`` prefers the
# snapshot manifest when it names exactly these three disjoint windows.
WINDOW_PRESETS: dict[str, tuple[tuple[str, str], ...]] = {
    "wu": (("2026-07-20", "2026-07-26"),),
    "ts": (("2026-09-15", "2026-09-21"),),
    "aw": (("2026-11-10", "2026-11-24"),),
    "all": (
        ("2026-07-20", "2026-07-26"),
        ("2026-09-15", "2026-09-21"),
        ("2026-11-10", "2026-11-24"),
    ),
}

# Scorable events (a settled winner leg) in the frozen three-window panel,
# per window and in total.  The mixed-window guard compares the events it
# actually sees against these frozen sizes; the values are the counts in
# ``data/processed/temp_daily_family_summary.json`` (wu 70, ts 70, aw 150).
FROZEN_WINDOW_SCORABLE: dict[str, int] = {"wu": 70, "ts": 70, "aw": 150}
FROZEN_SCORABLE_EVENTS = sum(FROZEN_WINDOW_SCORABLE.values())


def load_window_presets(snapshot: Path) -> tuple[dict[str, tuple[tuple[date, date], ...]], str]:
    """The named settlement windows and where they came from.

    The snapshot manifest is authoritative when its ``date_windows`` names
    exactly the same three disjoint settlement windows as the built-in
    presets (in any order).  The full-season manifest records one wide sweep
    range (the collection parameter) rather than three settlement windows,
    so it falls back to :data:`WINDOW_PRESETS`.  Returns ``(presets, source)``
    with ``source`` in ``{"manifest", "builtin"}``.
    """
    builtin = {
        name: tuple((date.fromisoformat(start), date.fromisoformat(end)) for start, end in windows)
        for name, windows in WINDOW_PRESETS.items()
        if name != "all"
    }
    order = list(builtin)

    def expand(mapping: dict[str, tuple[tuple[date, date], ...]]) -> dict[str, tuple[tuple[date, date], ...]]:
        return {**mapping, "all": tuple(window for name in order for window in mapping[name])}

    fallback = expand(builtin)
    try:
        manifest = json.loads((Path(snapshot) / "manifest.json").read_text(encoding="utf-8"))
        raw_windows = manifest.get("date_windows") or []
        parsed = [
            (date.fromisoformat(str(item["start"])), date.fromisoformat(str(item["end"])))
            for item in raw_windows
        ]
    except (OSError, ValueError, KeyError, TypeError):
        return fallback, "builtin"

    by_range = {window: name for name, windows in builtin.items() for window in windows}
    matched: dict[str, tuple[tuple[date, date], ...]] = {}
    for window in parsed:
        name = by_range.get(window)
        if name is None or name in matched:
            return fallback, "builtin"
        matched[name] = (window,)
    if set(matched) != set(builtin):
        return fallback, "builtin"
    ordered = {name: matched[name] for name in order}
    return expand(ordered), "manifest"


def is_scorable(event: dict[str, Any]) -> bool:
    """True when a ladder has a settled winner leg, i.e. can be scored."""
    return any((outcome_price_yes(market) or 0.0) > 0.99 for market in event.get("markets", []))


def classify_window(day: date | None, presets: dict[str, tuple[tuple[date, date], ...]]) -> str:
    """The preset window that contains ``day``, or ``"outside"``."""
    if day is not None:
        for name, windows in presets.items():
            if name == "all":
                continue
            if any(start <= day <= end for start, end in windows):
                return name
    return "outside"


def mixed_window_report(
    events: list[dict[str, Any]], presets: dict[str, tuple[tuple[date, date], ...]]
) -> dict[str, Any] | None:
    """Describe a mixed-window aggregate, or return ``None`` when it is safe.

    A mixture needs at least two disjoint preset windows plus either an event
    outside all frozen windows or more scorable events than the frozen scale
    of the covered windows.  See the module docstring for the rationale.
    """
    counts = {name: 0 for name in presets if name != "all"}
    outside = 0
    outside_days: set[date] = set()
    scorable_inside = 0
    for event in events:
        day = observation_date(event)
        window = classify_window(day, presets)
        if window == "outside":
            outside += 1
            if day is not None:
                outside_days.add(day)
            continue
        counts[window] += 1
        scorable_inside += int(is_scorable(event))
    covered = [name for name, count in counts.items() if count]
    frozen_scale = sum(FROZEN_WINDOW_SCORABLE[name] for name in covered)
    mixed = len(covered) >= 2 and (outside > 0 or scorable_inside > frozen_scale)
    if not mixed:
        return None
    return {
        "events": len(events),
        "window_counts": counts,
        "outside": outside,
        "outside_days": len(outside_days),
        "covered": covered,
        "scorable_inside": scorable_inside,
        "frozen_scale": frozen_scale,
    }


def parse_date_window(value: str) -> tuple[date, date]:
    """Parse an inclusive ``START:END`` local-date window."""
    parts = value.split(":")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(f"expected START:END, got {value!r}")
    try:
        start = date.fromisoformat(parts[0])
        end = date.fromisoformat(parts[1])
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
    if end < start:
        raise argparse.ArgumentTypeError(f"window end before start: {value!r}")
    return start, end


def in_windows(day: date | None, windows: list[tuple[date, date]]) -> bool:
    """True when the observation day falls in any of the inclusive windows."""
    if day is None:
        return False
    return any(start <= day <= end for start, end in windows)


def _iso(stamp: str) -> datetime | None:
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None


def city_of(event: dict[str, Any]) -> str:
    """The city token of an event, taken from the slug.

    The slug is the stable key of a ladder (``highest-temperature-in-atlanta
    -on-november-10-2026``) and the truth and climatology tables are keyed
    by the same token, so the lookup does not depend on the title wording
    (which differs between "Seoul" and "Seoul (Incheon)").
    """
    match = SLUG.match(str(event.get("slug", "")))
    if match:
        return match.group("city")
    title = TITLE.match(str(event.get("title", "")))
    return title.group("city").lower() if title else ""


def family_of(event: dict[str, Any]) -> str:
    """The contract family of an event: ``wu``, ``ts`` or ``aw``.

    The contract names its own resolution source, so the family is read from
    the snapshot.  The description is used as a fallback because some
    contracts only name the source there.
    """
    blob = f"{event.get('resolutionSource') or ''} {event.get('resolution_source') or ''} {event.get('description') or ''}"
    for needle, name in FAMILY_SOURCES:
        if needle in blob:
            return name
    return "other"


def observation_date(event: dict[str, Any]) -> date | None:
    """The observation day of a ladder.

    The contract's ``endDate`` is the observation day at midday UTC, which
    is also the settlement instant of the ``end_date`` reading.
    """
    ended = _iso(event.get("endDate") or event.get("end_date") or "")
    if ended is None:
        return None
    return ended.date()


def truth_bucket_index(value: float, bands: list[dict[str, Any]]) -> int | None:
    """Index of the band that contains ``value``, independent of leg order.

    The legs of a ladder are published in the market's own order, which need
    not be the order of the temperature axis, so the band is searched by
    value and not by position.  When more than one band contains the value
    the tightest one (the highest lower bound) wins.
    """
    hits = []
    for index, band in enumerate(bands):
        lower, upper = band["lower"], band["upper"]
        if lower is not None and value < lower:
            continue
        if upper is not None and value > upper:
            continue
        hits.append((lower if lower is not None else float("-inf"), index))
    if not hits:
        return None
    hits.sort()
    return hits[-1][1]


def read_table(path: Path | None, key_fields: tuple[str, ...]) -> dict[tuple[str, ...], dict[str, str]]:
    """Read an optional CSV into a dict keyed by the given fields."""
    table: dict[tuple[str, ...], dict[str, str]] = {}
    if path is None:
        return table
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = tuple((row.get(field) or "").strip() for field in key_fields)
            table[key] = {k: (v or "").strip() for k, v in row.items() if k}
    return table


def implied_from_prices(prices: list[float]) -> list[float]:
    """Normalise leg prices into a probability vector (multiplicative)."""
    total = sum(prices)
    if total <= 0:
        return [1.0 / len(prices)] * len(prices)
    return [price / total for price in prices]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True, help="frozen snapshot directory")
    parser.add_argument("--out", type=Path, default=Path("data/processed/temp_daily_family_scores.csv"))
    parser.add_argument("--summary", type=Path, default=Path("data/processed/temp_daily_family_summary.json"))
    parser.add_argument(
        "--truth",
        type=Path,
        help="CSV with columns city, observation_date, truth_value, truth_source, truth_kind, truth_label",
    )
    parser.add_argument(
        "--climatology",
        type=Path,
        help="CSV with columns city, observation_date, labels, probs (JSON lists aligned to the ladder)",
    )
    parser.add_argument(
        "--reading",
        action="append",
        required=True,
        choices=["day_open", "end_date"],
        help="the price reading to score; repeat to report several readings",
    )
    parser.add_argument(
        "--date-window",
        "--date-windows",
        action="append",
        dest="date_windows_raw",
        type=parse_date_window,
        metavar="START:END",
        help="keep events whose observation day is in the inclusive local date range; repeat for several windows",
    )
    parser.add_argument(
        "--window",
        action="append",
        dest="window_presets",
        choices=sorted(WINDOW_PRESETS),
        help="named settlement-window preset (wu, ts, aw, or all); repeat to combine",
    )
    parser.add_argument(
        "--allow-mixed-windows",
        action="store_true",
        help="allow an unfiltered aggregate that mixes settlement windows (records mixed_windows in the summary and warns)",
    )
    args = parser.parse_args()

    snapshot = Path(args.snapshot)
    presets, window_source = load_window_presets(snapshot)
    windows: list[tuple[date, date]] = []
    for name in args.window_presets or []:
        for start, end in presets[name]:
            pair = (start, end)
            if pair not in windows:
                windows.append(pair)
    for start, end in args.date_windows_raw or []:
        if (start, end) not in windows:
            windows.append((start, end))
    windows.sort()

    readings = list(dict.fromkeys(args.reading))
    events = read_events(snapshot)
    histories = read_histories(snapshot)

    # Hard gate: an unfiltered run must not silently mix the settlement
    # windows.  A deliberate mixture is still possible with
    # --allow-mixed-windows, but it is marked in the summary and on stderr.
    mixed_windows = False
    if not windows:
        report = mixed_window_report(events, presets)
        if report is not None:
            counts = ", ".join(f"{name}={count}" for name, count in report["window_counts"].items())
            if not args.allow_mixed_windows:
                parser.error(
                    "refusing to mix settlement windows in one aggregate: "
                    f"{report['events']} events, {counts}, outside={report['outside']} "
                    f"({report['outside_days']} observation days); covered windows "
                    f"{', '.join(report['covered'])} hold {report['scorable_inside']} scorable events "
                    f"against a frozen scale of {report['frozen_scale']}. "
                    "Pass --window all to reproduce the frozen three-window panel, "
                    "--date-window START:END to select a window, or "
                    "--allow-mixed-windows to keep the mixed aggregate "
                    "(the summary records \"mixed_windows\": true and a warning is printed)."
                )
            mixed_windows = True
            print(
                "warning: mixing settlement windows in one aggregate "
                f"({report['events']} events, {counts}, outside={report['outside']}); "
                "summary records mixed_windows=true",
                file=sys.stderr,
            )

    truths = read_table(args.truth, ("city", "observation_date"))
    climatologies = read_table(args.climatology, ("city", "observation_date"))

    rows: list[dict[str, Any]] = []
    family_counts: dict[str, int] = {}
    family_truth: dict[str, dict[str, int]] = {}
    truth_conflicts = 0
    truth_available = 0
    truth_in_winner = 0
    partition_ok_count = 0
    settled_count = 0

    for event in events:
        city = city_of(event)
        obs_day = observation_date(event)
        if windows and not in_windows(obs_day, windows):
            continue
        family = family_of(event)
        family_counts[family] = family_counts.get(family, 0) + 1
        buckets = []
        for market in event.get("markets", []):
            label = str(market.get("groupItemTitle") or "")
            lower, upper = parse_temperature_band(label)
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
        partition_ok, partition_problems = covers_continuously(
            [(bucket["lower"], bucket["upper"]) for bucket in buckets],
            allowed_gap=LADDER_GAP,
        )
        winner = next((index for index, bucket in enumerate(buckets) if bucket["winner"]), None)
        settled = winner is not None
        settled_count += int(settled)
        partition_ok_count += int(partition_ok)

        truth_row = truths.get((city, obs_day.isoformat() if obs_day else ""))
        truth_value = None
        truth_index = None
        if truth_row:
            truth_available += 1
            try:
                truth_value = float(truth_row.get("truth_value", ""))
            except ValueError:
                truth_value = None
            if truth_value is not None:
                truth_index = truth_bucket_index(truth_value, buckets)
        in_winner = truth_index is not None and winner is not None and truth_index == winner
        if truth_index is not None:
            if in_winner:
                truth_in_winner += 1
            else:
                truth_conflicts += 1
        family_bucket = family_truth.setdefault(family, {"contracts": 0, "truth_available": 0, "truth_hits": 0, "truth_conflicts": 0})
        family_bucket["contracts"] += 1
        family_bucket["truth_available"] += int(truth_row is not None and truth_value is not None)
        family_bucket["truth_hits"] += int(in_winner)
        family_bucket["truth_conflicts"] += int(truth_index is not None and not in_winner)

        cutoffs: dict[str, float] = {}
        if obs_day is not None:
            cutoffs["day_open"] = local_day_start_utc(city, obs_day).timestamp()
        ended = _iso(event.get("endDate") or event.get("end_date") or "")
        if ended is not None:
            cutoffs["end_date"] = ended.timestamp()

        row: dict[str, Any] = {
            "city": city,
            "observation_date": obs_day.isoformat() if obs_day else "",
            "family": family,
            "legs": len(buckets),
            "labels": [bucket["label"] for bucket in buckets],
            "partition_ok": partition_ok,
            "partition_problems": partition_problems,
            "settled": settled,
            "winner_label": buckets[winner]["label"] if winner is not None else "",
            "truth_value": truth_value,
            "truth_kind": (truth_row or {}).get("truth_kind", ""),
            "truth_source": (truth_row or {}).get("truth_source", ""),
            "truth_bucket_label": buckets[truth_index]["label"] if truth_index is not None else "",
            "truth_in_winner_bucket": in_winner,
        }

        climatology_row = climatologies.get((city, obs_day.isoformat() if obs_day else ""))
        climatology_probs: list[float] | None = None
        if climatology_row:
            try:
                labels = json.loads(climatology_row.get("labels", "[]"))
                probs = json.loads(climatology_row.get("probs", "[]"))
            except json.JSONDecodeError:
                labels, probs = [], []
            # The climatology table is aligned to the legs of its own ladder, so
            # the probabilities are matched by label and not by position: the
            # leg order of a snapshot is the market's own order.
            by_label = dict(zip(labels, probs))
            if len(by_label) == len(buckets) and all(
                bucket["label"] in by_label for bucket in buckets
            ):
                climatology_probs = [float(by_label[bucket["label"]]) for bucket in buckets]

        for reading in readings:
            cutoff = cutoffs.get(reading)
            prices = [
                last_price_before(histories.get(bucket["market_id"], []) or [], cutoff) for bucket in buckets
            ]
            numeric = [price for price in prices if price is not None]
            complete = len(numeric) == len(buckets) and bool(buckets)
            verdict = coherence(numeric) if complete else coherence([])
            row[f"{reading}_complete"] = complete
            row[f"{reading}_price_sum"] = verdict.price_sum
            row[f"{reading}_overround"] = verdict.deviation
            row[f"{reading}_coherent"] = verdict.coherent
            if verdict.coherent:
                implied = implied_from_prices(numeric)
                if winner is not None:
                    row[f"{reading}_market_brier"] = multiclass_brier(implied, winner)
                    row[f"{reading}_market_log_score"] = log_score(implied, winner)
                if truth_index is not None:
                    row[f"{reading}_truth_brier"] = multiclass_brier(implied, truth_index)
                    row[f"{reading}_truth_log_score"] = log_score(implied, truth_index)
                if climatology_probs is not None:
                    row[f"{reading}_climatology_brier"] = multiclass_brier(climatology_probs, winner if winner is not None else truth_index)
                    if truth_index is not None:
                        row[f"{reading}_climatology_truth_brier"] = multiclass_brier(climatology_probs, truth_index)

        rows.append(row)

    # Per-reading statistics.  The two estimands stay apart: the market
    # estimand is scored against the market's own settlement band, the truth
    # estimand against the truth band.
    def reading_stats(subset: list[dict[str, Any]], reading: str) -> dict[str, Any]:
        complete = [row for row in subset if row.get(f"{reading}_complete")]
        coherent = [row for row in complete if row.get(f"{reading}_coherent")]

        def mean(key: str) -> float | None:
            values = [row[key] for row in coherent if row.get(key) is not None]
            return sum(values) / len(values) if values else None

        beats = sum(
            1
            for row in coherent
            if row.get(f"{reading}_truth_brier") is not None
            and row.get(f"{reading}_climatology_truth_brier") is not None
            and row[f"{reading}_truth_brier"] < row[f"{reading}_climatology_truth_brier"]
        )
        beats_market = sum(
            1
            for row in coherent
            if row.get(f"{reading}_market_brier") is not None
            and row.get(f"{reading}_climatology_brier") is not None
            and row[f"{reading}_market_brier"] < row[f"{reading}_climatology_brier"]
        )
        return {
            "complete": len(complete),
            "coherent": len(coherent),
            "scored": len(coherent),
            "mean_price_sum": mean(f"{reading}_price_sum"),
            "mean_market_brier": mean(f"{reading}_market_brier"),
            "mean_truth_brier": mean(f"{reading}_truth_brier"),
            "mean_climatology_brier": mean(f"{reading}_climatology_brier"),
            "mean_climatology_truth_brier": mean(f"{reading}_climatology_truth_brier"),
            "beats_climatology": beats,
            "beats_climatology_market_estimate": beats_market,
        }

    reading_summary: dict[str, Any] = {
        reading: reading_stats(rows, reading) for reading in readings
    }
    # The three contract families settle on different sources and their
    # settlement windows do not overlap, so the family breakdown is reported
    # next to the total.
    family_readings: dict[str, Any] = {}
    for family in sorted(family_counts):
        subset = [row for row in rows if row["family"] == family]
        family_readings[family] = {
            reading: reading_stats(subset, reading) for reading in readings
        }

    # Per-window counts, written only when a window selection is active: the
    # unfiltered run has to stay byte-identical to the frozen summary.
    window_summary: dict[str, Any] | None = None
    if windows:
        window_summary = {}
        for start, end in windows:
            subset = [row for row in rows if start <= date.fromisoformat(row["observation_date"]) <= end]
            window_summary[f"{start.isoformat()}:{end.isoformat()}"] = {
                "contracts": len(subset),
                "legs": sum(int(row["legs"]) for row in subset),
                "family_counts": dict(sorted(Counter(row["family"] for row in subset).items())),
            }

    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="\n", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in columns})

    summary = {
        "contracts": len(rows),
        "settled": settled_count,
        "partition_ok": partition_ok_count,
        "truth_available": truth_available,
        "truth_in_winner_bucket": truth_in_winner,
        "truth_conflicts": truth_conflicts,
        "family_counts": family_counts,
        "family_truth": family_truth,
        "family_readings": family_readings,
        "readings": reading_summary,
        "estimands": {
            "mean_market_brier": "market implied distribution scored against the market's own settlement band (the winning leg)",
            "mean_truth_brier": "market implied distribution scored against the truth band (the band that contains the reconstructed observation)",
            "mean_climatology_brier": "climatology distribution scored against the market's own settlement band",
            "mean_climatology_truth_brier": "climatology distribution scored against the truth band",
        },
        "reading_convention": {
            "day_open": "price at the local open of the observation day, before the day produced its own weather (honest nowcast reading)",
            "end_date": "price at the contract settlement instant (contaminated by the settlement print on the winning leg)",
        },
        "snapshot": str(snapshot),
        **({"date_windows": window_summary} if window_summary is not None else {}),
        **({"window_source": window_source} if window_summary is not None or mixed_windows else {}),
        **({"mixed_windows": True} if mixed_windows else {}),
        "truth_table": str(args.truth) if args.truth else None,
        "climatology_table": str(args.climatology) if args.climatology else None,
    }
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
