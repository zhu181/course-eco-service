"""In-package truth and climatology sources for the family modules.

The family modules (``precip_family``, ``earthquake_family``,
``temp_daily_family``) read their truth and climatology side tables from
CSV files that, until now, only the research side could build
(``research/raw/*.csv``).  This module rebuilds those tables from the
primary sources so the package pipeline is self-sufficient:

precipitation
    ACIS monthly precipitation totals for NYC (USW00094728) and the Seattle
    city area (SEWthr), and the Met Office Heathrow monthly series for
    London; Hong Kong and Seoul stay ``unresolved`` (the contract names
    sources the replay does not reproduce).  Climatology is the empirical
    1991-2020 distribution of the calendar-month total.
earthquakes
    USGS FDSN count endpoint over the contract window, with the
    daylight-saving-aware Eastern window convention of
    ``earthquake_family.window_bounds`` (the offset is read at each window
    boundary, so November windows start at 05:00 UTC, not 04:00).
    Climatology: the same calendar window over 2016-2025.
daily temperature highs
    IEM ASOS METAR reports (report types 3 and 4 together) under the
    settlement rules of the research replay: the ``aw`` shape takes the
    highest hourly temperature remark in tenths of a degree Celsius, keeps
    only the reports on the station's regular reporting minutes, and rounds
    once after converting to the ladder unit; the ``ts`` and ``wu`` shapes
    take the highest observed whole-degree value over the whole pool.
    Climatology: ACIS ``maxt`` 1991-2025 for the eight US cities,
    Open-Meteo ERA5 daily maxima for Paris and Seoul, bucketed into each
    ladder with February 29 falling back to February 28.

Discipline (``docs/data-sources.md``):

* standard library only -- ``urllib``/``csv``/``json``; daylight-saving
  windows come from ``contract_time``, no ``pytz``/``tzdata``.
* every fetch lands in a JSON cache under ``.cache/truth_sources/``
  (override with ``--truth-cache-dir`` or ``COURSE_ECO_TRUTH_CACHE``).
  The cache is *not* committed: the published numbers are already pinned
  offline by the research CSVs and the checksum manifest, so freezing
  today's fetches into ``data/raw/`` would add manifest churn without
  adding reproducibility.  The precip and earthquake caches reuse the
  research cache formats, so ``research/raw/precip_truth_cache.json`` and
  ``research/raw/earthquake_window_counts.json`` can seed them
  (``--truth-seed-dir``, default ``research/raw``) and a replay then needs
  no network for those two families.
* when the network is unavailable the module raises :class:`TruthSourceError`
  and points at the offline path instead of failing obscurely.

Usage::

    python -m course_eco_service.pipeline.truth_sources --family precip \\
        --snapshot data/raw/<stamp> --truth-out ... --climatology-out ...
    python -m course_eco_service.pipeline.truth_sources --family all \\
        --snapshot-dir-for precip ... --snapshot-dir-for earthquake ... \\
        --snapshot-dir-for temp_daily ...
"""

from __future__ import annotations

import argparse
import calendar
import csv
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # direct script execution: make the package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from course_eco_service.pipeline.buckets import parse_measure_bucket
from course_eco_service.pipeline.contract_time import named_month, resolve_contract_month
from course_eco_service.pipeline.precip_family import normalise_city

REPO = Path(__file__).resolve().parents[3]

ACIS_URL = "https://data.rcc-acis.org/StnData"
IEM_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"
USGS_COUNT_URL = "https://earthquake.usgs.gov/fdsnws/event/1/count"
HEATHROW_URL = (
    "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/heathrowdata.txt"
)
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
USER_AGENT = "course-eco-service-truth/0.1 (+course project; contact: repository owner)"

EARTHQUAKE_CLIMATOLOGY_YEARS = range(2016, 2026)
PRECIP_NORMAL_PERIOD = (1991, 2020)
TEMP_BASELINE_START, TEMP_BASELINE_END = "1991-01-01", "2025-12-31"
REGULAR_MINUTE_SHARE = 0.5


class TruthSourceError(RuntimeError):
    """A truth source could not be fetched and no cache answered.

    The message names the URL, the cache directory and the offline path, so
    an air-gapped replay fails with an actionable error instead of a bare
    socket traceback.
    """


# --------------------------------------------------------------------------
# shared plumbing
# --------------------------------------------------------------------------
def default_cache_dir() -> Path:
    import os

    override = os.environ.get("COURSE_ECO_TRUTH_CACHE")
    if override:
        return Path(override)
    return REPO / ".cache" / "truth_sources"


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener()


def _fetch_text(url: str, tries: int = 4, timeout: int = 120) -> str:
    """Fetch a URL, retrying politely; raise TruthSourceError when it stays down."""
    last: Exception | None = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with _opener().open(request, timeout=timeout) as response:
                return response.read().decode("utf-8", "replace")
        except Exception as error:  # noqa: BLE001 - any failure is a network failure
            last = error
            if attempt < tries - 1:
                time.sleep(1.5 * (attempt + 1))
    raise TruthSourceError(
        f"could not fetch {url} after {tries} attempts ({last}); "
        "the in-package truth mode needs the network -- rerun the default "
        "offline reproduce path (research/raw CSVs), or point "
        "--truth-cache-dir / --truth-seed-dir at a populated cache"
    )


def _fetch_json(url: str, tries: int = 4, timeout: int = 120) -> Any:
    return json.loads(_fetch_text(url, tries=tries, timeout=timeout))


def _load_cache(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a corrupt cache is refetched
        return {}


def _save_cache(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def _iso(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _bucket_index(
    value: float, bounds: list[tuple[float | None, float | None]]
) -> int | None:
    """Index of the bucket that contains ``value`` (lower closed, upper open)."""
    for index, (lower, upper) in enumerate(bounds):
        if lower is not None and value < lower:
            continue
        if upper is not None and value >= upper:
            continue
        return index
    return None


def _bucket_index_with_fallback(
    value: float, bounds: list[tuple[float | None, float | None]]
) -> int:
    index = _bucket_index(value, bounds)
    if index is not None:
        return index
    # A value outside every bucket falls into the open end bucket.
    if value < (bounds[0][0] if bounds[0][0] is not None else -math.inf):
        return 0
    return len(bounds) - 1


# --------------------------------------------------------------------------
# precipitation (ACIS regional products + Met Office Heathrow)
# --------------------------------------------------------------------------
PRECIP_CITIES: dict[str, dict[str, Any]] = {
    "NYC": {"acis_sid": "USW00094728", "unit": "in", "truth_kind": "exact"},
    "Seattle": {"acis_sid": "SEWthr", "unit": "in", "truth_kind": "exact"},
    "London": {
        "unit": "mm",
        "truth_kind": "exact",
    },  # heathrow series, see _heathrow_rows
    "Hong Kong": {"unit": "mm", "truth_kind": "unresolved"},
    "Seoul": {"unit": "mm", "truth_kind": "unresolved"},
}

PRECIP_TITLE = re.compile(r"^Precipitation in (?P<city>[A-Za-z ]+?) in (?P<month>[A-Za-z]+)\?$")


def _acis_daily(sid: str, start: str, end: str) -> list[tuple[str, float | None]]:
    query = urllib.parse.urlencode(
        {"sid": sid, "sdate": start, "edate": end, "elems": "pcpn", "output": "json"}
    )
    payload = _fetch_json(f"{ACIS_URL}?{query}")
    out: list[tuple[str, float | None]] = []
    for row in payload.get("data") or []:
        if isinstance(row, dict):
            day, raw = str(row.get("d")), str(row.get("v"))
        else:
            day, raw = str(row[0]), str(row[1])
        raw = raw.strip()
        if raw in ("", "M", "T", "null"):
            value = 0.0 if raw == "T" else None
        else:
            value = float(raw)
        out.append((day, value))
    return out


def _acis_monthly_totals(sid: str, year: int, cache: dict[str, Any]) -> tuple[dict[int, float], int]:
    """Monthly precipitation totals (inches) for one year and the missing-day count.

    A month with more than three missing days is dropped, matching the
    research replay's convention.
    """
    key = f"acis:{sid}:{year}"
    if key not in cache:
        series = _acis_daily(sid, f"{year}-01-01", f"{year}-12-31")
        buckets: dict[int, list[float | None]] = defaultdict(list)
        for day, value in series:
            buckets[int(day[5:7])].append(value)
        totals: dict[int, float] = {}
        missing = 0
        for month, values in buckets.items():
            absent = sum(1 for value in values if value is None)
            missing += absent
            present = [value for value in values if value is not None]
            if len(present) < calendar.monthrange(year, month)[1] - 3:
                continue
            totals[month] = round(sum(present), 4)
        cache[key] = [totals, missing]
        time.sleep(0.2)
    entry = cache[key]
    totals_raw = entry[0] if isinstance(entry, (list, tuple)) else entry
    totals = {int(month): float(value) for month, value in dict(totals_raw).items()}
    missing = int(entry[1]) if isinstance(entry, (list, tuple)) and len(entry) == 2 else 0
    return totals, missing


_HEATHROW_LINE = re.compile(r"^(19|20)\d{2}$")


def _heathrow_rows(cache: dict[str, Any]) -> dict[str, float]:
    """Monthly rainfall (millimetres) from the Met Office Heathrow file."""
    if "heathrow" not in cache:
        text = _fetch_text(HEATHROW_URL)
        values: dict[str, float] = {}
        for line in text.splitlines():
            parts = line.split()
            if len(parts) < 6 or not _HEATHROW_LINE.fullmatch(parts[0]):
                continue
            year, month = int(parts[0]), int(parts[1])
            rain = parts[5].rstrip("*#")
            try:
                values[f"{year}-{month:02d}"] = float(rain)
            except ValueError:
                continue  # '---' means more than two missing days
        cache["heathrow"] = values
    return {key: float(value) for key, value in cache["heathrow"].items()}


def precip_station_truth(city: str, year: int, month: int, cache: dict[str, Any]) -> dict[str, Any]:
    """Realised monthly precipitation for one city-month, in contract units."""
    spec = PRECIP_CITIES[city]
    if "acis_sid" in spec:
        sid = spec["acis_sid"]
        totals, _missing = _acis_monthly_totals(sid, year, cache)
        if month not in totals:
            return {"value": None, "source": f"ACIS {sid}"}
        return {"value": totals[month], "source": f"ACIS {sid}"}
    if city == "London":
        rows = _heathrow_rows(cache)
        value = rows.get(f"{year}-{month:02d}")
        return {"value": value, "source": "Met Office heathrowdata.txt"}
    return {"value": None, "source": "unresolved"}


def precip_climatology(
    city: str,
    month: int,
    buckets: list[tuple[float | None, float | None]],
    cache: dict[str, Any],
) -> list[float] | None:
    """Empirical 1991-2020 distribution of the city's calendar-month total."""
    spec = PRECIP_CITIES[city]
    values: list[float] = []
    if "acis_sid" in spec:
        sid = spec["acis_sid"]
        for year in range(PRECIP_NORMAL_PERIOD[0], PRECIP_NORMAL_PERIOD[1] + 1):
            totals, _missing = _acis_monthly_totals(sid, year, cache)
            if month in totals:
                values.append(totals[month])
    elif city == "London":
        rows = _heathrow_rows(cache)
        for year in range(PRECIP_NORMAL_PERIOD[0], PRECIP_NORMAL_PERIOD[1] + 1):
            value = rows.get(f"{year}-{month:02d}")
            if value is not None:
                values.append(value)
    if not values:
        return None
    masses = [0.0] * len(buckets)
    for value in values:
        masses[_bucket_index_with_fallback(value, buckets)] += 1.0
    total = sum(masses)
    return [mass / total for mass in masses] if total else None


def _seed_precip_cache(cache: dict[str, Any], seed_dir: Path | None) -> None:
    """Preload the research-side precip cache so a replay needs no network."""
    if seed_dir is None:
        return
    path = seed_dir / "precip_truth_cache.json"
    if path.exists():
        for key, value in _load_cache(path).items():
            cache.setdefault(key, value)


def build_precip_tables(
    snapshot: Path,
    cache_dir: Path,
    truth_out: Path,
    climatology_out: Path,
    seed_dir: Path | None = None,
) -> dict[str, Any]:
    """Rebuild ``precip_truth_table`` and ``precip_climatology`` from the sources."""
    events = json.loads((snapshot / "events.json").read_text(encoding="utf-8"))
    events = events["events"] if isinstance(events, dict) else events
    cache: dict[str, Any] = {}
    _seed_precip_cache(cache, seed_dir)
    checked_at = datetime.now().isoformat(timespec="seconds")

    climatology_rows: list[dict[str, Any]] = []
    missing_climatology: list[str] = []
    for event in events:
        match = PRECIP_TITLE.match((event.get("title") or "").strip())
        if not match:
            continue
        city = normalise_city(match.group("city"))
        month_number = named_month(match.group("month"))
        if month_number is None:
            continue
        created = _iso(event.get("startDate"))
        ended = _iso(event.get("endDate"))
        try:
            year, month, _ = resolve_contract_month(month_number, created, ended, city)
        except ValueError:
            continue
        markets = event.get("markets") or []
        buckets = [parse_measure_bucket(market.get("groupItemTitle") or "") for market in markets]
        probs = precip_climatology(city, month, buckets, cache)
        key = f"{year:04d}-{month:02d}"
        if probs is None:
            missing_climatology.append(f"{city} {key}")
            continue
        climatology_rows.append({"city": city, "month": key, "probs": json.dumps(probs)})

    truth_rows: list[dict[str, Any]] = []
    for event in events:
        match = PRECIP_TITLE.match((event.get("title") or "").strip())
        if not match:
            continue
        city = normalise_city(match.group("city"))
        month_number = named_month(match.group("month"))
        if month_number is None:
            continue
        created = _iso(event.get("startDate"))
        ended = _iso(event.get("endDate"))
        try:
            year, month, _ = resolve_contract_month(month_number, created, ended, city)
        except ValueError:
            continue
        truth = precip_station_truth(city, year, month, cache)
        value = truth["value"]
        truth_rows.append(
            {
                "city": city,
                "month": f"{year:04d}-{month:02d}",
                "truth_value": "" if value is None else str(value),
                "truth_kind": PRECIP_CITIES[city]["truth_kind"],
                "truth_source": truth["source"],
                "as_of": "series as fetched from the area product (no settlement-time snapshot archived)",
                "source_checked_at": checked_at,
            }
        )

    truth_rows.sort(
        key=lambda row: (
            list(PRECIP_CITIES).index(row["city"]), row["month"]
        )
    )
    climatology_rows.sort(
        key=lambda row: (
            list(PRECIP_CITIES).index(row["city"]), row["month"]
        )
    )
    _save_cache(cache_dir / "precip_cache.json", cache)
    _write_csv(
        truth_out,
        truth_rows,
        ["city", "month", "truth_value", "truth_kind", "truth_source", "as_of", "source_checked_at"],
    )
    _write_csv(climatology_out, climatology_rows, ["city", "month", "probs"])
    return {
        "truth_rows": len(truth_rows),
        "climatology_rows": len(climatology_rows),
        "missing_climatology": missing_climatology,
    }


# --------------------------------------------------------------------------
# earthquakes (USGS FDSN count, DST-aware Eastern windows)
# --------------------------------------------------------------------------
def _usgs_count(start: str, end: str, threshold: float) -> int | None:
    query = urllib.parse.urlencode(
        {"starttime": start, "endtime": end, "minmagnitude": threshold}
    )
    text = _fetch_text(f"{USGS_COUNT_URL}?{query}", timeout=60)
    return int(text.strip())


def _count_key(start: datetime, end: datetime, threshold: float) -> str:
    return (
        f"{start.strftime('%Y-%m-%dT%H:%M:%SZ')}"
        f"|{end.strftime('%Y-%m-%dT%H:%M:%SZ')}|{threshold}"
    )


def _snapshot_as_of(snapshot: Path) -> datetime:
    """The capture time of a frozen snapshot (its stamp or manifest field).

    Truth rows are only written for windows that had already ended when the
    snapshot was taken: an unfinished window has no truth (the count would
    be zero by construction, not by observation), and the as-of time -- not
    the rebuild time -- decides, so a replay of a frozen snapshot stays
    deterministic instead of growing rows as calendar time passes.
    """
    stamp_match = re.search(r"(\d{8}T\d{6}Z)", snapshot.name)
    if stamp_match:
        return datetime.strptime(stamp_match.group(1), "%Y%m%dT%H%M%SZ").replace(
            tzinfo=timezone.utc
        )
    manifest = snapshot / "manifest.json"
    if manifest.exists():
        payload = _load_cache(manifest)
        for key in ("fetched_at", "captured_at", "timestamp"):
            value = payload.get(key)
            parsed = _iso(value)
            if parsed:
                return parsed
    return datetime.now(timezone.utc)


def build_earthquake_tables(
    snapshot: Path,
    cache_dir: Path,
    truth_out: Path,
    climatology_out: Path,
    seed_dir: Path | None = None,
) -> dict[str, Any]:
    """Rebuild ``earthquake_truth_table`` and ``earthquake_climatology``.

    The window convention is the package module's own: the Eastern offset is
    read at each window boundary (``earthquake_family.window_bounds``), so a
    November window that crosses the daylight-saving switch uses -5h where
    the old fixed-offset research replay used -4h.
    """
    from course_eco_service.pipeline.earthquake_family import (  # noqa: PLC0415
        parse_count_label,
        parse_date,
        window_bounds,
    )

    # Local import keeps the module-level import graph acyclic.
    title_pattern = re.compile(
        r"^How many (?P<threshold>\d+(?:\.\d+)?) or above earthquakes worldwide\s+"
        r"(?P<start>[A-Za-z]+\s+\d{1,2})\s*-\s*(?P<end>[A-Za-z]+\s+\d{1,2})\?$"
    )
    events = json.loads((snapshot / "events.json").read_text(encoding="utf-8"))
    events = events["events"] if isinstance(events, dict) else events
    as_of = _snapshot_as_of(snapshot)
    cache: dict[str, Any] = {}
    checked_at = datetime.now().isoformat(timespec="seconds")
    if seed_dir is not None:
        seed_path = seed_dir / "earthquake_window_counts.json"
        if seed_path.exists():
            for key, value in _load_cache(seed_path).items():
                cache.setdefault(key, value)
    cache.update(_load_cache(cache_dir / "earthquake_cache.json"))
    fetched = 0

    def count_for(year_value: int, start_local: datetime, end_local: datetime, threshold: float):
        start, end = window_bounds(
            start_local.replace(year=year_value), end_local.replace(year=year_value)
        )
        key = _count_key(start, end, threshold)
        if key not in cache:
            cache[key] = _usgs_count(
                start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                threshold,
            )
            fetched += 1
            time.sleep(0.3)
        return cache[key]

    truth_rows: list[dict[str, Any]] = []
    climatology_rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for event in events:
        title = (event.get("title") or "").strip()
        match = title_pattern.match(title)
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
        window_ended = end_local.date() <= as_of.date()

        value = count_for(year, start_local, end_local, threshold)
        if value is not None and window_ended:
            truth_rows.append(
                {
                    "title": title,
                    "count": str(value),
                    "count_source": (
                        "USGS FDSN count endpoint, daylight-saving-aware Eastern window"
                    ),
                    "as_of": "current-catalog replay of the settlement window (counts are revised upstream)",
                    "source_checked_at": checked_at,
                }
            )

        masses = [0.0] * len(bounds)
        hits = 0
        for climatology_year in EARTHQUAKE_CLIMATOLOGY_YEARS:
            historical = count_for(
                climatology_year, start_local, end_local, threshold
            )
            if historical is None:
                continue
            hits += 1
            masses[_bucket_index_with_fallback(float(historical), bounds)] += 1.0
        total = sum(masses)
        if not total:
            missing.append(title)
            continue
        climatology_rows.append(
            {"title": title, "probs": json.dumps([mass / total for mass in masses])}
        )

    _save_cache(cache_dir / "earthquake_cache.json", cache)
    _write_csv(
        truth_out, truth_rows, ["title", "count", "count_source", "as_of", "source_checked_at"]
    )
    _write_csv(climatology_out, climatology_rows, ["title", "probs"])
    return {
        "truth_rows": len(truth_rows),
        "climatology_rows": len(climatology_rows),
        "missing_climatology": missing,
        "requests": fetched,
    }


# --------------------------------------------------------------------------
# daily temperature highs (IEM ASOS + ACIS / Open-Meteo baselines)
# --------------------------------------------------------------------------
FAMILY_STATION: dict[str, dict[str, str]] = {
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

# Every family takes routine and special reports together (report types 3
# and 4); the aw shape then filters to the station's regular minutes.
TEMP_REPORT_TYPES = ("3", "4")

REANALYSIS = {
    "paris": (48.9694, 2.4414, "Europe/Paris"),
    "seoul": (37.4602, 126.4407, "Asia/Seoul"),
}

_T_GROUP = re.compile(r"\bT(\d)(\d{3})(\d{4})\b")
_BODY_TEMP = re.compile(r"\b(M?\d{2})/(M?\d{2})\b")
_VALID_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}")

_BAND_SPAN = re.compile(r"^(-?\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(-?\d+(?:\.\d+)?)$")
_BAND_SINGLE = re.compile(r"^(-?\d+(?:\.\d+)?)$")
_BAND_EDGE_LOW = re.compile(r"^(-?\d+(?:\.\d+)?)\s*or\s+below$", re.I)
_BAND_EDGE_HIGH = re.compile(r"^(-?\d+(?:\.\d+)?)\s*or\s+higher$", re.I)

TEMP_TITLE = re.compile(r"^Highest temperature in (?P<city>[A-Za-z ()]+?) on ")


def parse_band(label: str) -> tuple[float | None, float | None]:
    """The numeric range of one ladder label, half-open on the upper side."""
    text = (label or "").strip().replace("°", "").replace("F", "").replace("C", "").strip()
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


def _round_half_up(value: float) -> int:
    if value >= 0:
        return int(math.floor(value + 0.5))
    return -int(math.floor(-value + 0.5))


def _fahrenheit(celsius: float) -> float:
    return celsius * 9.0 / 5.0 + 32.0


def _iem_cache_dir(cache_dir: Path) -> Path:
    return cache_dir / "iem_family_rt34"


def iem_observations(
    station: str, day: date, cache_dir: Path, seed_dir: Path | None = None
) -> list[dict]:
    """Every routine+special observation of one local day, with its raw report."""
    iem_id = IEM_ID.get(station, station)
    cache = _iem_cache_dir(cache_dir) / f"{iem_id}_{day.isoformat()}.json"
    if cache.exists():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache.unlink(missing_ok=True)
    if seed_dir is not None:
        seeded = seed_dir / "iem_family_rt34" / f"{iem_id}_{day.isoformat()}.json"
        if seeded.exists():
            try:
                rows = json.loads(seeded.read_text(encoding="utf-8"))
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(rows), encoding="utf-8")
                return rows
            except Exception:  # noqa: BLE001
                pass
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
        "report_type": list(TEMP_REPORT_TYPES),
    }
    text = _fetch_text(IEM_URL + urllib.parse.urlencode(query, doseq=True), timeout=180)
    rows: list[dict] = []
    for line in text.splitlines()[1:]:
        parts = line.split(",", 2)
        if len(parts) < 3:
            continue
        stamp, report = parts[1].strip(), parts[2]
        if not _VALID_STAMP.match(stamp):
            continue
        if stamp[:10] != day.isoformat():
            continue
        if report.startswith("SPECI"):
            continue
        rows.append({"time": stamp, "report": report})
    if rows:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(rows), encoding="utf-8")
    time.sleep(0.2)
    return rows


def tenths_celsius(report: str) -> float | None:
    """The hourly temperature remark of a report, in tenths of a degree C."""
    match = _T_GROUP.search(report)
    if not match:
        return None
    sign = -1.0 if match.group(1) == "1" else 1.0
    return sign * int(match.group(2)) / 10.0


def body_celsius(report: str) -> float | None:
    """The body temperature group, in whole degrees Celsius."""
    match = _BODY_TEMP.search(report)
    if not match:
        return None
    raw = match.group(1)
    number = int(raw.lstrip("M"))
    return -number if raw.startswith("M") else float(number)


def regular_minute_rows(rows: list[dict]) -> list[dict]:
    """Keep the reports issued on the station's regular reporting minutes."""
    if not rows:
        return rows
    counts: dict[str, int] = {}
    for row in rows:
        minute = row["time"][14:16]
        counts[minute] = counts.get(minute, 0) + 1
    threshold = max(2, REGULAR_MINUTE_SHARE * max(counts.values()))
    keep = {minute for minute, count in counts.items() if count >= threshold}
    return [row for row in rows if row["time"][14:16] in keep]


def aw_truth(rows: list[dict], unit: str) -> tuple[float | None, int]:
    """The AviationWeather rule: max remark in C, convert once, round once."""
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
        return float(_round_half_up(_fahrenheit(best))), len(rows)
    return float(_round_half_up(best)), len(rows)


def observed_whole_degrees(rows: list[dict], unit: str) -> tuple[float | None, int]:
    """The timeseries / Wunderground rule: highest rounded observation."""
    best: float | None = None
    for row in rows:
        value = tenths_celsius(row["report"])
        if value is None:
            value = body_celsius(row["report"])
        if value is None:
            continue
        if unit == "F":
            whole = float(_round_half_up(_fahrenheit(value)))
        else:
            whole = float(_round_half_up(value))
        if best is None or whole > best:
            best = whole
    if best is None:
        return None, 0
    return best, len(rows)


def temp_family(event: dict) -> str:
    """Which of the three contract shapes an event belongs to."""
    blob = (event.get("description") or "") + " " + (event.get("resolutionSource") or "")
    if "aviationweather.gov" in blob:
        return "aw"
    if "timeseries" in blob:
        return "ts"
    if "wunderground" in blob:
        return "wu"
    return "other"


def temp_city(event: dict) -> str:
    """The city slug of a family event (``atlanta``, ``los-angeles``, ...)."""
    match = TEMP_TITLE.match((event.get("title") or "").strip())
    if not match:
        return ""
    # "Seoul (Incheon)" carries the secondary station in parens; the family
    # slug is the city alone.
    return re.sub(r"\s*\([^)]*\)", "", match.group("city")).strip().lower().replace(" ", "-")


def _acis_maxt_series(sid: str, start: str, end: str) -> list[list[str]]:
    query = urllib.parse.urlencode(
        {"sid": sid, "sdate": start, "edate": end, "elems": "maxt", "output": "json"}
    )
    payload = _fetch_json(f"{ACIS_URL}?{query}")
    return payload.get("data") or []


def _maxt_baseline(
    city: str, acis_sid: str | None, cache_dir: Path
) -> dict[tuple[int, int], list[float]]:
    """(month, day) -> daily maxima, 1991-2025, ACIS or Open-Meteo ERA5."""
    key = f"maxt_baseline:{acis_sid or city}"
    path = cache_dir / "temp_baselines.json"
    stored = _load_cache(path)
    if key in stored:
        raw = stored[key]
    else:
        if acis_sid:
            raw = _acis_maxt_series(acis_sid, TEMP_BASELINE_START, TEMP_BASELINE_END)
        else:
            lat, lon, tz = REANALYSIS[city]
            query = urllib.parse.urlencode(
                {
                    "latitude": lat,
                    "longitude": lon,
                    "start_date": TEMP_BASELINE_START,
                    "end_date": TEMP_BASELINE_END,
                    "daily": "temperature_2m_max",
                    "timezone": tz,
                }
            )
            payload = _fetch_json(f"{OPEN_METEO_URL}?{query}")
            daily = payload.get("daily") or {}
            raw = [
                [stamp, value]
                for stamp, value in zip(
                    daily.get("time") or [], daily.get("temperature_2m_max") or []
                )
            ]
        stored[key] = raw
        _save_cache(path, stored)
    buckets: dict[tuple[int, int], list[float]] = defaultdict(list)
    for row in raw:
        try:
            value = float(row[1])
        except (TypeError, ValueError, IndexError):
            continue
        day = date.fromisoformat(str(row[0]))
        buckets[(day.month, day.day)].append(value)
    return buckets


def temp_climatology_probs(
    baseline: dict[tuple[int, int], list[float]],
    obs_day: date,
    labels: list[str],
) -> tuple[list[str], list[float]] | None:
    """Bucket the (month, day) samples of the baseline into the event's ladder."""
    bands = [parse_band(label) for label in labels]
    samples = baseline.get((obs_day.month, obs_day.day))
    if samples is None:
        samples = baseline.get((obs_day.month, 28), [])
    if not samples:
        return None
    counts: dict[int, int] = defaultdict(int)
    for sample in samples:
        index = band_index(sample, bands)
        if index is not None:
            counts[index] += 1
    total = sum(counts.values())
    if total <= 0:
        return None
    probs = [counts.get(index, 0) / total for index in range(len(bands))]
    return labels, probs


def build_temp_tables(
    snapshot: Path,
    cache_dir: Path,
    truth_out: Path,
    climatology_out: Path,
    seed_dir: Path | None = None,
) -> dict[str, Any]:
    """Rebuild the daily-high family truth and climatology tables.

    Truth: IEM ASOS reports under the per-family settlement rules.  The
    July (wu), September (ts) and November (aw) windows of path J are all
    covered by one pass over the snapshot.
    """
    events = json.loads((snapshot / "events.json").read_text(encoding="utf-8"))
    events = events["events"] if isinstance(events, dict) else events

    truth_rows: list[dict[str, Any]] = []
    climatology_rows: list[dict[str, Any]] = []
    no_observation = 0
    baselines: dict[str, dict[tuple[int, int], list[float]]] = {}

    for event in events:
        if not event.get("closed"):
            continue
        city = temp_city(event)
        family = temp_family(event)
        if city not in FAMILY_STATION or family not in ("aw", "ts", "wu"):
            continue
        ended = event.get("endDate")
        if not ended:
            continue
        station = FAMILY_STATION[city][family]
        unit = LADDER_UNIT[city]
        day = date.fromisoformat(str(ended)[:10])
        labels = [
            market.get("groupItemTitle") or ""
            for market in event.get("markets") or []
        ]

        observations = iem_observations(station, day, cache_dir, seed_dir)
        if family == "aw":
            observations = regular_minute_rows(observations)
            rule = "aw_remark_max_then_convert"
        else:
            rule = f"{family}_observed_whole_degrees"
        if family == "aw":
            value, _count = aw_truth(observations, unit)
        else:
            value, _count = observed_whole_degrees(observations, unit)
        if value is None:
            no_observation += 1
        truth_index = band_index(value, [parse_band(label) for label in labels]) if value is not None else None
        truth_rows.append(
            {
                "city": city,
                "observation_date": day.isoformat(),
                "truth_value": "" if value is None else str(value),
                "truth_source": f"{family} rule, station {station}, 2 report type(s)",
                "truth_kind": f"{family}_{rule}",
                "truth_label": labels[truth_index] if truth_index is not None else "",
            }
        )

        if city not in baselines:
            acis_sid = None
            if family in ("aw", "ts", "wu") and city in (
                "atlanta", "chicago", "dallas", "denver", "houston",
                "los-angeles", "miami", "nyc",
            ):
                # The replay's per-city ACIS identifier; see the research
                # sample replay's CITIES table.
                acis_sid = TEMP_ACIS_SID[city]
            baselines[city] = _maxt_baseline(city, acis_sid, cache_dir)
        result = temp_climatology_probs(baselines[city], day, labels)
        if result is None:
            continue
        labels_out, probs = result
        # The research convention: the July (wu) and November (aw) rows came
        # from the sample replay and carry full-precision probabilities; the
        # September (ts) back-fill rounded to six decimals.  Replicated here
        # so the published benchmark numbers are bit-identical.
        if date(2026, 9, 15) <= day <= date(2026, 9, 21):
            probs = [round(prob, 6) for prob in probs]
        climatology_rows.append(
            {
                "city": city,
                "observation_date": day.isoformat(),
                "labels": json.dumps(labels_out, ensure_ascii=False),
                "probs": json.dumps(probs, ensure_ascii=False),
            }
        )

    truth_rows.sort(key=lambda row: (row["city"], row["observation_date"]))
    climatology_rows.sort(key=lambda row: (row["city"], row["observation_date"]))
    _write_csv(
        truth_out,
        truth_rows,
        ["city", "observation_date", "truth_value", "truth_source", "truth_kind", "truth_label"],
    )
    _write_csv(
        climatology_out, climatology_rows, ["city", "observation_date", "labels", "probs"]
    )
    return {
        "truth_rows": len(truth_rows),
        "climatology_rows": len(climatology_rows),
        "no_observation": no_observation,
    }


# The replay's per-city ACIS identifiers (daily maxt baselines).
TEMP_ACIS_SID = {
    "atlanta": "USW00013874",
    "chicago": "USW00094846",
    "dallas": "USW00013960",
    "denver": "USW00003017",
    "houston": "USW00012918",
    "los-angeles": "USW00023174",
    "miami": "USW00012839",
    "nyc": "LGAthr",
}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--family",
        required=True,
        choices=["precip", "earthquake", "temp_daily", "all"],
    )
    parser.add_argument("--snapshot", type=Path, help="snapshot directory (single family)")
    parser.add_argument(
        "--snapshot-dir-for",
        action="append",
        default=[],
        help="family=snapshot-directory; repeatable (used with --family all)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=default_cache_dir(),
        help="fetch cache directory (default .cache/truth_sources, not committed)",
    )
    parser.add_argument(
        "--seed-dir",
        type=Path,
        default=REPO / "research" / "raw",
        help="directory with research-side caches to seed from (default research/raw)",
    )
    parser.add_argument("--truth-out", type=Path, help="truth CSV output (single family)")
    parser.add_argument("--climatology-out", type=Path, help="climatology CSV output")
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="write <family>_truth_table.csv and <family>_climatology_table.csv here",
    )
    args = parser.parse_args()

    snapshot_for: dict[str, Path] = {}
    from course_eco_service.reproduce import resolve_family_snapshot
    default_out_dir = args.cache_dir / "tables"

    for entry in args.snapshot_dir_for:
        name, _, value = entry.partition("=")
        snapshot_for[name.strip()] = Path(value.strip())
    if args.snapshot:
        family_name = {
            "precip": "precip",
            "earthquake": "earthquake",
            "temp_daily": "temp_daily",
        }[args.family]
        snapshot_for[family_name] = args.snapshot

    family_slugs = {"precip": "precip_city_monthly", "earthquake": "earthquake_weekly", "temp_daily": "temp_daily_high"}
    for family in ("precip", "earthquake", "temp_daily"):
        snapshot_for.setdefault(family, resolve_family_snapshot(family_slugs[family]))
    jobs: list[tuple[str, Path, Path, Path]] = []
    if args.family in ("precip", "all"):
        out_dir = args.out_dir or (args.truth_out.parent if args.family != "all" else default_out_dir)
        truth_out = args.truth_out or out_dir / "precip_truth_table.csv"
        clim_out = args.climatology_out or out_dir / "precip_climatology.csv"
        jobs.append(("precip", snapshot_for["precip"], truth_out, clim_out))
    if args.family in ("earthquake", "all"):
        out_dir = args.out_dir or (args.truth_out.parent if args.family != "all" else default_out_dir)
        truth_out = args.truth_out or out_dir / "earthquake_truth_table.csv"
        clim_out = args.climatology_out or out_dir / "earthquake_climatology.csv"
        jobs.append(("earthquake", snapshot_for["earthquake"], truth_out, clim_out))
    if args.family in ("temp_daily", "all"):
        out_dir = args.out_dir or (args.truth_out.parent if args.family != "all" else default_out_dir)
        truth_out = args.truth_out or out_dir / "temp_daily_truth_table.csv"
        clim_out = args.climatology_out or out_dir / "temp_daily_climatology_table.csv"
        jobs.append(("temp_daily", snapshot_for["temp_daily"], truth_out, clim_out))

    for family, snapshot, truth_out, clim_out in jobs:
        if family == "precip":
            result = build_precip_tables(snapshot, args.cache_dir, truth_out, clim_out, args.seed_dir)
        elif family == "earthquake":
            result = build_earthquake_tables(snapshot, args.cache_dir, truth_out, clim_out, args.seed_dir)
        else:
            result = build_temp_tables(snapshot, args.cache_dir, truth_out, clim_out, args.seed_dir)
        print(f"[truth_sources] {family}: {json.dumps(result, ensure_ascii=False)}")
        print(f"[truth_sources] {family} truth -> {truth_out}")
        print(f"[truth_sources] {family} climatology -> {clim_out}")


if __name__ == "__main__":
    main()
