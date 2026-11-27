"""Shared settlement-truth rules for the city daily temperature ladder family.

The family ships three contract shapes for the same city and the same day,
and each shape resolves on a different source with a different rounding
rule.  This module is the single implementation of those rules; the research
scripts (``heat_daily_sample_replay.py`` for prices and scoring,
``heat_daily_family_truth.py`` for the per-family replication audit) both
import it so that the two never disagree about what the truth is.

``aw`` -- AviationWeather METAR
    The qualifying value is the highest temperature reported in the *hourly
    temperature remark* of any **routine** (METAR) observation on the
    observation date, taken in tenths of a degree Celsius as reported, then
    converted to the ladder's unit and rounded to a whole degree.
``ts`` -- NOAA/NWS timeseries
    The qualifying value is the highest reading under the "Temp" column, in
    whole degrees.
``wu`` -- Wunderground daily observations
    Same measurement, whole degrees.

Two details decide whether a reconstruction lands in the bracket the market
resolved to:

* the **observation set**.  The IEM archive separates routine reports from
  off-hour ones by report type (``3`` and ``4``), but the contract does not
  use that classification: the ``aw`` shape calls a report routine when its
  listing line does not begin with ``SPECI``, and the IEM feed carries no
  such label.  The source pool is therefore always ``report_type=3``
  **and** ``report_type=4``, and the family then filters that pool:
  - the ``aw`` shape keeps the reports published on the station's regular
    publishing minutes (see :func:`regular_minute_rows`).  Taking the
    routine reports only (``report_type=3``) would drop the off-hour
    routine reports, which the contract does not exclude -- the Seoul
    station's half-hourly ``:30`` reports are the known case.  Taking
    every report without the minute rule overstates the day by one degree
    on the days when a peak-wind or thunderstorm report carries the
    highest reading.
  - the ``ts`` and ``wu`` shapes resolve on a *table of all times* of the
    day -- the NWS timeseries page and the Wunderground daily observations
    table both list every observation of the day, specials included -- so
    they keep the whole pool.  Asking for the routine reports alone drops
    the off-hour observations, which is where the hottest value of a
    convective day usually sits; that error alone produced five spurious
    one-degree conflicts in the July window.
* the **rounding order**.  The ``aw`` shape rounds once, after converting
  the tenth of a degree Celsius; the ``ts``/``wu`` shapes round each
  observed whole-degree value.
"""

from __future__ import annotations

import json
import math
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
IEM_CACHE = Path("research/_cache/iem_family_rt34")
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"

# Stations per family.  The city name never determines the station: Denver
# resolves on KDEN for the AviationWeather shape and on KBKF for the
# timeseries and Wunderground shapes.
FAMILY_STATION = {
    "atlanta": {"aw": "KATL", "ts": "KATL", "wu": "KATL"},
    "chicago": {"aw": "KORD", "ts": "KORD", "wu": "KORD"},
    "dallas": {"aw": "KDAL", "ts": "KDAL", "wu": "KDAL"},
    "denver": {"aw": "KDEN", "ts": "KBKF", "wu": "KBKF"},
    "houston": {"aw": "KHOU", "ts": "KHOU", "wu": "KHOU"},
    "los-angeles": {"aw": "KLAX", "ts": "KLAX", "wu": "KLAX"},
    "miami": {"aw": "KMIA", "ts": "KMIA", "wu": "KMIA"},
    "nyc": {"aw": "KLGA", "ts": "KLGA", "wu": "KLGA"},
    "paris": {"aw": "LFPB", "ts": "LFPB", "wu": "LFPB"},
    "seoul": {"aw": "RKSI", "ts": "RKSI", "wu": "RKSI"},
}

STATION_TZ = {
    "KATL": "America/New_York",
    "KMIA": "America/New_York",
    "KLGA": "America/New_York",
    "KORD": "America/Chicago",
    "KDAL": "America/Chicago",
    "KHOU": "America/Chicago",
    "KLAX": "America/Los_Angeles",
    "KDEN": "America/Denver",
    "KBKF": "America/Denver",
    "LFPB": "Europe/Paris",
    "RKSI": "Asia/Seoul",
}

LADDER_UNIT = {
    "atlanta": "F",
    "chicago": "F",
    "dallas": "F",
    "denver": "F",
    "houston": "F",
    "los-angeles": "F",
    "miami": "F",
    "nyc": "F",
    "paris": "C",
    "seoul": "C",
}

# The IEM endpoint accepts the ICAO code for every station used here.
IEM_ID = {
    "KATL": "ATL",
    "KMIA": "MIA",
    "KLGA": "LGA",
    "KORD": "ORD",
    "KDAL": "DAL",
    "KHOU": "HOU",
    "KLAX": "LAX",
    "KDEN": "DEN",
    "KBKF": "BKF",
    "LFPB": "LFPB",
    "RKSI": "RKSI",
}

T_GROUP = re.compile(r"\bT(\d)(\d{3})(\d{4})\b")
BODY_TEMP = re.compile(r"\b(M?\d{2})/(M?\d{2})\b")
VALID = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}")

# The report types that make up the observation set of each family.
#
# ``aw`` contracts settle on the AviationWeather listing, which labels every
# report it publishes as ``METAR`` or ``SPECI``.  A report is published as
# ``METAR`` when it is one of the station's scheduled observations, and as
# ``SPECI`` when it is an off-schedule special; the contract counts a report
# only when its listing line does not begin with ``SPECI``.  The IEM feed
# does not carry that label, so the family takes every report and then keeps
# the scheduled ones (see :func:`regular_minute_rows`).  The other two
# families settle on tables of all times of the day and take every report.
ROUTINE_REPORTS = ("3",)
ALL_REPORTS = ("3", "4")
FAMILY_REPORTS = {
    "aw": ALL_REPORTS,
    "ts": ALL_REPORTS,
    "wu": ALL_REPORTS,
}

# Share of the busiest minute's reports that a minute must reach for it to
# count as part of the station's regular schedule.
REGULAR_MINUTE_SHARE = 0.5

# Ladder labels: "62-63°F", "80°F or higher", "-1°C or below", "26°C".
_BAND_SPAN = re.compile(
    r"^(-?\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(-?\d+(?:\.\d+)?)$"
)
_BAND_SINGLE = re.compile(r"^(-?\d+(?:\.\d+)?)$")
_BAND_EDGE_LOW = re.compile(r"^(-?\d+(?:\.\d+)?)\s*or\s+below$", re.I)
_BAND_EDGE_HIGH = re.compile(r"^(-?\d+(?:\.\d+)?)\s*or\s+higher$", re.I)


# --------------------------------------------------------------------------
# ladder parsing
# --------------------------------------------------------------------------
def parse_band(label: str) -> tuple[float | None, float | None]:
    """The numeric range of one ladder label.

    Returns ``(low, high)`` with ``None`` for an open end.  The bands are
    half-open on the upper side, matching the contract rule that a value
    exactly on a boundary belongs to the higher band.
    """
    text = (label or "").strip().replace("°", "").replace("F", "").replace("C", "")
    text = text.strip()
    edge = _BAND_EDGE_LOW.match(text)
    if edge:
        return None, float(edge.group(1))
    edge = _BAND_EDGE_HIGH.match(text)
    if edge:
        return float(edge.group(1)), None
    span = _BAND_SPAN.match(text)
    if span:
        return float(span.group(1)), float(span.group(2))
    single = _BAND_SINGLE.match(text)
    if single:
        value = float(single.group(1))
        return value, value
    return None, None


def band_index(value: float, bands: list[tuple[float | None, float | None]]) -> int | None:
    for index, (low, high) in enumerate(bands):
        if low is not None and value < low:
            continue
        if high is not None and value > high:
            continue
        return index
    return None


# --------------------------------------------------------------------------
# observations
# --------------------------------------------------------------------------
def opener() -> urllib.request.OpenerDirector:
    op = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    op.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
        ("Accept", "text/plain"),
    ]
    return op


def _fetch(url: str, op, tries: int = 6) -> str:
    for attempt in range(tries):
        try:
            with op.open(url, timeout=180) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            if error.code == 429:
                time.sleep(20 * (attempt + 1))
                continue
            time.sleep(6 * (attempt + 1))
        except Exception:
            time.sleep(6 * (attempt + 1))
    return ""


def iem_observations(
    station: str,
    day: date,
    op,
    report_types: tuple[str, ...] = ALL_REPORTS,
) -> list[dict]:
    """Every observation of one local day, with its raw report.

    ``report_types`` selects the observation set: ``("3",)`` are the routine
    METAR reports, ``("3", "4")`` adds the special reports.  The cache is
    kept per report-type set, because a cache written for one set cannot
    answer for the other.
    """
    iem_id = IEM_ID.get(station, station)
    tag = "rt" + "".join(report_types)
    cache_dir = Path("research/_cache") / f"iem_family_{tag}"
    cache = cache_dir / f"{iem_id}_{day.isoformat()}.json"
    if cache.exists():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except Exception:
            cache.unlink(missing_ok=True)
    query = {
        "station": iem_id,
        "data": "metar",
        "year1": day.year,
        "month1": day.month,
        "day1": day.day,
        "year2": (day + timedelta(days=1)).year,
        "month2": (day + timedelta(days=1)).month,
        "day2": (day + timedelta(days=1)).day,
        "tz": STATION_TZ[station],
        "format": "onlycomma",
        "latlon": "no",
        "elev": "no",
        "missing": "M",
        "trace": "T",
        "direction": "no",
        "report_type": list(report_types),
    }
    text = _fetch(IEM + urllib.parse.urlencode(query, doseq=True), op)
    rows: list[dict] = []
    for line in text.splitlines()[1:]:
        parts = line.split(",", 2)
        if len(parts) < 3:
            continue
        stamp, report = parts[1].strip(), parts[2]
        if not VALID.match(stamp):
            continue
        if stamp[:10] != day.isoformat():
            continue
        if report.startswith("SPECI"):
            continue
        rows.append({"time": stamp, "report": report})
    if rows:
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(rows), encoding="utf-8")
        except Exception:
            pass
    return rows


def tenths_celsius(report: str) -> float | None:
    """The hourly temperature remark of a report, in tenths of a degree C.

    The remark group is ``T`` plus exactly eight digits: one sign digit,
    three digits of tenths of a degree Celsius, and four digits of dew point
    that the contract ignores.
    """
    match = T_GROUP.search(report)
    if not match:
        return None
    sign = -1.0 if match.group(1) == "1" else 1.0
    return sign * int(match.group(2)) / 10.0


def body_celsius(report: str) -> float | None:
    """The body temperature group, in whole degrees Celsius."""
    match = BODY_TEMP.search(report)
    if not match:
        return None
    raw = match.group(1)
    number = int(raw.lstrip("M"))
    return -number if raw.startswith("M") else float(number)


def round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def fahrenheit(celsius: float) -> float:
    return celsius * 9.0 / 5.0 + 32.0


def aw_truth(rows: list[dict], unit: str) -> tuple[float | None, int]:
    """The AviationWeather rule.

    The qualifying value is the highest hourly temperature remark of the day
    in tenths of a degree Celsius; a routine observation without that remark
    falls back to its body temperature group.  The maximum is taken in
    Celsius and only then converted to the ladder's unit and rounded.
    """
    best: float | None = None
    for row in rows:
        value = tenths_celsius(row["report"])
        if value is None:
            value = body_celsius(row["report"])
        if value is None:
            continue
        if best is None or value > best:
            best = value
    if best is None:
        return None, 0
    if unit == "F":
        return float(round_half_up(fahrenheit(best))), len(rows)
    return float(round_half_up(best)), len(rows)


def observed_whole_degrees(rows: list[dict], unit: str) -> tuple[float | None, int]:
    """The timeseries and Wunderground rule.

    Both shapes resolve on the highest *observed* value of the day, which the
    source reports in whole degrees.  The raw reports carry the same series
    in tenths of a degree Celsius, so the whole-degree value is the rounded
    observation of the hottest report, not the rounded maximum.
    """
    best: float | None = None
    for row in rows:
        value = tenths_celsius(row["report"])
        if value is None:
            value = body_celsius(row["report"])
        if value is None:
            continue
        if unit == "F":
            whole = float(round_half_up(fahrenheit(value)))
        else:
            whole = float(round_half_up(value))
        if best is None or whole > best:
            best = whole
    if best is None:
        return None, 0
    return best, len(rows)


def contract_family(event: dict) -> str:
    """Which of the three contract shapes an event belongs to."""
    blob = (event.get("description") or "") + " " + (event.get("resolution_source") or "")
    if "aviationweather.gov" in blob:
        return "aw"
    if "timeseries" in blob:
        return "ts"
    if "wunderground" in blob:
        return "wu"
    return "other"


def regular_minute_rows(rows: list[dict]) -> list[dict]:
    """Keep the reports issued on the station's regular reporting minutes.

    The AviationWeather listing publishes a report as ``METAR`` when it is
    one of the station's scheduled observations and as ``SPECI`` otherwise.
    The IEM feed carries no such label, but the schedule is visible in the
    report times themselves: a scheduled minute repeats on every day of the
    year, while an off-schedule report lands on a minute of its own.  A
    minute counts as scheduled when it carries at least
    ``REGULAR_MINUTE_SHARE`` of the busiest minute's reports.
    """
    if not rows:
        return rows
    counts: dict[str, int] = {}
    for row in rows:
        minute = row["time"][14:16]
        counts[minute] = counts.get(minute, 0) + 1
    threshold = max(2, REGULAR_MINUTE_SHARE * max(counts.values()))
    keep = {minute for minute, count in counts.items() if count >= threshold}
    return [row for row in rows if row["time"][14:16] in keep]


def family_observations(
    family: str, station: str, day: date, op
) -> list[dict]:
    """The observation set of one contract family on one local day.

    The AviationWeather listing names routine reports, so the ``aw`` family
    keeps the reports on the station's regular reporting minutes.  The
    timeseries and Wunderground shapes resolve on a table of all times of
    the day, so they take the routine and the special reports together.
    """
    rows = iem_observations(station, day, op, FAMILY_REPORTS.get(family, ALL_REPORTS))
    if family == "aw":
        return regular_minute_rows(rows)
    return rows


def truth_for_event(
    event: dict, city: str, op, *, family: str | None = None
) -> tuple[float | None, str, int]:
    """Reconstruct the settlement value of one event.

    Returns ``(value, rule, observations)``.  ``value`` is in the ladder's
    unit (Fahrenheit for the US cities, Celsius for Paris and Seoul) and is
    already rounded the way the contract rounds.
    """
    family = family or contract_family(event)
    if family not in ("aw", "ts", "wu"):
        return None, "unknown_family", 0
    station = FAMILY_STATION[city][family]
    unit = LADDER_UNIT[city]
    day = date.fromisoformat(event["end_date"][:10])
    rows = family_observations(family, station, day, op)
    if family == "aw":
        value, count = aw_truth(rows, unit)
        return value, "aw_remark_max_then_convert", count
    value, count = observed_whole_degrees(rows, unit)
    return value, f"{family}_observed_whole_degrees", count
