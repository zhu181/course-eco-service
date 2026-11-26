"""Replay the city daily temperature ladder family (path J candidate).

Structure: ``Highest temperature in <city> on <date>?`` -- 11 mutually
exclusive bands (2 degrees Fahrenheit for the US cities, 1 degree Celsius for
Paris and Seoul).  Unlike the monthly precipitation family this family is
daily, so it offers many observations per city and many cities per day.

Truth:
* US cities resolve on the NWS timeseries "Temp" column of one airport
  station.  RCC-ACIS exposes the same products (station series, and the
  ``LGAthr`` area series for LaGuardia), so the daily maximum is machine
  readable.
* Paris and Seoul resolve on the AviationWeather METAR archive, which is the
  exact resolution source: routine METARs only, hourly temperature remark in
  tenths of Celsius, local date, rounded to the nearest whole degree.

Prices come from the CLOB history (package helper), read at two cutoffs:
``day_open`` (local midnight of the observation day) and ``end_date`` (the
event's own end date, midday on the observation day).  A partition check
(``|sum(p) - 1| <= 0.15``) gates the scoring, as in the other families.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, "src")
from course_eco_service.pipeline.collect import fetch_price_history  # noqa: E402


def _load_truth_module() -> object:
    """Import the shared settlement-rule implementation.

    The three contract shapes of this family resolve on three different
    sources with three different rounding rules, so the truth logic lives in
    one place (``research/raw/heat_daily_truth.py``) that the per-family
    replication audit imports as well.  Both scripts therefore cannot
    disagree about what the settlement value is.
    """
    path = Path("research/raw/heat_daily_truth.py")
    spec = importlib.util.spec_from_file_location("heat_truth", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


TRUTH = _load_truth_module()

PROXY = "http://127.0.0.1:7890"
IEM_CACHE = Path("research/_cache/iem")
EVENTS = Path("research/raw/heat_daily_family/events.json")
OUT_DIR = Path("research/raw/heat_daily_sample")
TOLERANCE = 0.15

# city slug -> configuration
CITIES: dict[str, dict] = {
    "nyc": {
        "name": "NYC",
        "station": "KLGA",
        "iem": "LGA",
        "tz": "America/New_York",
        "acis": "LGAthr",
        "unit": "F",
        "std_offset": -5,
        "dst": "US",
    },
    "chicago": {
        "name": "Chicago",
        "station": "KORD",
        "iem": "ORD",
        "tz": "America/Chicago",
        "acis": "USW00094846",
        "unit": "F",
        "std_offset": -6,
        "dst": "US",
    },
    "miami": {
        "name": "Miami",
        "station": "KMIA",
        "iem": "MIA",
        "tz": "America/New_York",
        "acis": "USW00012839",
        "unit": "F",
        "std_offset": -5,
        "dst": "US",
    },
    "dallas": {
        "name": "Dallas",
        "station": "KDAL",
        "iem": "DAL",
        "tz": "America/Chicago",
        "acis": "USW00013960",
        "unit": "F",
        "std_offset": -6,
        "dst": "US",
    },
    "houston": {
        "name": "Houston",
        "station": "KHOU",
        "iem": "HOU",
        "tz": "America/Chicago",
        "acis": "USW00012918",
        "unit": "F",
        "std_offset": -6,
        "dst": "US",
    },
    "atlanta": {
        "name": "Atlanta",
        "station": "KATL",
        "iem": "ATL",
        "tz": "America/New_York",
        "acis": "USW00013874",
        "unit": "F",
        "std_offset": -5,
        "dst": "US",
    },
    "los-angeles": {
        "name": "Los Angeles",
        "station": "KLAX",
        "iem": "LAX",
        "tz": "America/Los_Angeles",
        "acis": "USW00023174",
        "unit": "F",
        "std_offset": -8,
        "dst": "US",
    },
    "denver": {
        "name": "Denver",
        "station": "KDEN",
        "iem": "DEN",
        "tz": "America/Denver",
        "acis": "USW00003017",
        "unit": "F",
        "std_offset": -7,
        "dst": "US",
    },
    "paris": {
        "name": "Paris",
        "station": "LFPB",
        "iem": None,
        "tz": "Europe/Paris",
        "acis": None,
        "unit": "C",
        "std_offset": 1,
        "dst": "EU",
    },
    "seoul": {
        "name": "Seoul",
        "station": "RKSI",
        "iem": None,
        "tz": "Asia/Seoul",
        "acis": None,
        "unit": "C",
        "std_offset": 9,
        "dst": None,
    },
}

# Open-Meteo coordinates for the two non-US cities (climatology only).
REANALYSIS = {
    "paris": (48.9694, 2.4414, "Europe/Paris"),
    "seoul": (37.4602, 126.4407, "Asia/Seoul"),
}

# The station a contract resolves on is written in its own description; it is
# not always the airport that shares the city name (Denver resolves on Buckley
# Space Force Base, KBKF).  Timezones for the stations that appear in this
# family.
STATION_TZ = {
    "KATL": "America/New_York",
    "KMIA": "America/New_York",
    "KLGA": "America/New_York",
    "KORD": "America/Chicago",
    "KDAL": "America/Chicago",
    "KHOU": "America/Chicago",
    "KLAX": "America/Los_Angeles",
    "KBKF": "America/Denver",
    "LFPB": "Europe/Paris",
    "RKSI": "Asia/Seoul",
}
WU_URL_RE = re.compile(
    r"(https://www\.wunderground\.com/history/daily/[a-z]{2}/[^/\s]+(?:/[^/\s]+)?/([A-Z0-9]{3,4}))"
)
TS_URL_RE = re.compile(r"(https://www\.weather\.gov/wrh/timeseries\?site=[a-z0-9]+)")


def contract_source(event: dict) -> tuple[str | None, str | None, str | None]:
    """Return (station, timezone, wunderground_url) named by the contract."""
    description = event.get("description") or ""
    match = WU_URL_RE.search(description)
    if match:
        url = match.group(1)
        station = match.group(2)
        return station, STATION_TZ.get(station), url
    match = TS_URL_RE.search(description)
    if match:
        site = match.group(1).rsplit("=", 1)[-1].upper()
        return site, STATION_TZ.get(site), None
    return None, None, None


def wunderground_daily_max(url: str, op) -> tuple[float | None, int]:
    """Highest whole-degree Celsius observation in a Wunderground daily table.

    The European contracts resolve on the whole-degree Celsius values of the
    Wunderground daily observations table, so the table is read directly.  The
    temperature column is the first ``temp`` cell of each row (the dew point
    follows it and is never larger).
    """
    try:
        with op.open(url, timeout=120) as response:
            html = response.read().decode("utf-8", "replace")
    except Exception:
        return None, 0
    table = re.search(
        r'<table class="observations-table">.*?</table>', html, re.S
    )
    if not table:
        return None, 0
    values: list[int] = []
    for row in re.findall(r"<tr>(.*?)</tr>", table.group(0), re.S):
        cells = re.findall(r'<td class="temp">\s*(-?\d+)\s*°C</td>', row)
        if cells:
            values.append(int(cells[0]))
    if not values:
        return None, 0
    return float(max(values)), len(values)


def opener() -> urllib.request.OpenerDirector:
    op = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    op.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
        ("Accept", "application/json"),
    ]
    return op


def get_json(url: str, op: urllib.request.OpenerDirector | None = None) -> dict:
    op = op or opener()
    with op.open(url, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


# --------------------------------------------------------------------------
# timezone helpers (no tzdata on this machine)
# --------------------------------------------------------------------------
def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """Date of the n-th ``weekday`` (0=Monday) of a month; n=-1 -> last."""
    if n > 0:
        first = date(year, month, 1)
        delta = (weekday - first.weekday()) % 7
        return first + timedelta(days=delta + 7 * (n - 1))
    if month == 12:
        last = date(year, 12, 31)
    else:
        last = date(year, month + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def local_offset(city: str, day: date) -> int:
    """UTC offset in hours for a city on a local calendar day."""
    cfg = CITIES[city]
    offset = cfg["std_offset"]
    kind = cfg["dst"]
    if kind == "US":
        start = _nth_weekday(day.year, 3, 6, 2)  # second Sunday of March
        end = _nth_weekday(day.year, 11, 6, 1)  # first Sunday of November
        if start <= day < end:
            offset += 1
    elif kind == "EU":
        start = _nth_weekday(day.year, 3, 6, -1)
        end = _nth_weekday(day.year, 10, 6, -1)
        if start <= day < end:
            offset += 1
    return offset


def local_midnight_utc(city: str, day: date) -> datetime:
    offset = local_offset(city, day)
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc) - timedelta(
        hours=offset
    )


# --------------------------------------------------------------------------
# ladder parsing
# --------------------------------------------------------------------------
_UNIT = re.compile(r"°[FC]", re.IGNORECASE)
_RANGE = re.compile(r"^(-?\d+(?:\.\d+)?)\s*-\s*(-?\d+(?:\.\d+)?)$")


def parse_band(label: str) -> tuple[float | None, float | None]:
    """Parse '61F or below' / '62-63F' / '5C' / '9C or higher' into bounds."""
    text = _UNIT.sub("", label).strip()
    lowered = text.lower()
    if "or below" in lowered or "or less" in lowered:
        value = float(re.search(r"-?\d+(?:\.\d+)?", text).group(0))
        return None, value
    if "or higher" in lowered or "or more" in lowered or "or above" in lowered:
        value = float(re.search(r"-?\d+(?:\.\d+)?", text).group(0))
        return value, None
    range_match = _RANGE.match(text)
    if range_match:
        return float(range_match.group(1)), float(range_match.group(2))
    bare = re.search(r"-?\d+(?:\.\d+)?", text)
    if bare:
        value = float(bare.group(0))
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
# truth
# --------------------------------------------------------------------------
def iem_daily_max(
    station: str,
    day: date,
    tz: str,
    op,
    pause: float = 2.0,
    report_types: tuple[str, ...] = ("3",),
) -> tuple[float | None, float | None, int]:
    """Highest routine METAR observation of a local day.

    Returns ``(max_fahrenheit, max_celsius, observations)``.  The raw METAR
    text is read because the contracts resolve on a *whole degree* value: the
    ``T0`` group of a report carries tenths of a degree Celsius, and the
    body temperature carries whole degrees Celsius.  The American contracts
    quote whole degrees Fahrenheit and the European ones whole degrees
    Celsius, so both raw scales are returned.
    """
    import time as _time

    y, m, d = day.year, day.month, day.day
    end = day + timedelta(days=1)
    query = {
        "station": station,
        "data": "metar",
        "year1": y,
        "month1": m,
        "day1": d,
        "year2": end.year,
        "month2": end.month,
        "day2": end.day,
        "tz": tz,
        "format": "onlycomma",
        "latlon": "no",
        "elev": "no",
        "missing": "M",
        "trace": "T",
        "direction": "no",
        "report_type": list(report_types),
    }
    url = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + urllib.parse.urlencode(
        query, doseq=True
    )
    cache_file = IEM_CACHE / f"{station}_{day.isoformat()}.json"
    if cache_file.exists():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            return cached["max_f"], cached["max_c"], cached["n"]
        except Exception:
            cache_file.unlink(missing_ok=True)
    text = None
    for attempt in range(6):
        try:
            with op.open(url, timeout=180) as response:
                text = response.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as error:
            if error.code == 429:
                # IEM rate-limits bursts; back off hard and try again.
                _time.sleep(20 * (attempt + 1))
                continue
            _time.sleep(6 * (attempt + 1))
        except Exception:
            _time.sleep(6 * (attempt + 1))
    if not text:
        return None, None, 0
    _time.sleep(pause)
    fahrenheit: list[float] = []
    celsius: list[float] = []
    for line in text.splitlines()[1:]:
        parts = line.split(",", 2)
        if len(parts) < 3:
            continue
        report = parts[2]
        group = re.search(r"T0(\d{4})", report)
        if group:
            # The T group is ``T`` + sign/precision + three digits of whole
            # degrees + one decimal digit, so the four captured digits are
            # hundredths of a degree Celsius (23.8 C is ``T0238``).
            value_c = int(group.group(1)) / 100.0
        else:
            body = re.search(r"\s(\d{2})/(\d{2})\s", report + " ")
            if not body:
                continue
            value_c = float(body.group(1))
        celsius.append(value_c)
        fahrenheit.append(value_c * 9.0 / 5.0 + 32.0)
    if not celsius:
        return None, None, 0
    try:
        IEM_CACHE.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(
            json.dumps(
                {
                    "max_f": max(fahrenheit),
                    "max_c": max(celsius),
                    "n": len(celsius),
                }
            ),
            encoding="utf-8",
        )
    except Exception:
        pass
    return max(fahrenheit), max(celsius), len(celsius)


def round_half_up(value: float) -> int:
    import math

    return int(math.floor(value + 0.5))


def acis_daily_max(sid: str, start: date, end: date, op) -> dict[str, float]:
    url = (
        "https://data.rcc-acis.org/StnData?"
        + urllib.parse.urlencode(
            {
                "sid": sid,
                "sdate": start.isoformat(),
                "edate": end.isoformat(),
                "elems": "maxt",
                "output": "json",
            }
        )
    )
    payload = get_json(url, op)
    out: dict[str, float] = {}
    for row in payload.get("data") or []:
        try:
            out[row[0]] = float(row[1])
        except (TypeError, ValueError, IndexError):
            continue
    return out


def acis_climatology(sid: str, start: str, end: str, op) -> dict[tuple[int, int], list[float]]:
    url = (
        "https://data.rcc-acis.org/StnData?"
        + urllib.parse.urlencode(
            {
                "sid": sid,
                "sdate": start,
                "edate": end,
                "elems": "maxt",
                "output": "json",
            }
        )
    )
    payload = get_json(url, op)
    buckets: dict[tuple[int, int], list[float]] = defaultdict(list)
    for row in payload.get("data") or []:
        try:
            value = float(row[1])
        except (TypeError, ValueError, IndexError):
            continue
        day = date.fromisoformat(row[0])
        buckets[(day.month, day.day)].append(value)
    return buckets


def reanalysis_climatology(
    city: str, start: str, end: str, op
) -> dict[tuple[int, int], list[float]]:
    lat, lon, tz = REANALYSIS[city]
    url = (
        "https://archive-api.open-meteo.com/v1/archive?"
        + urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "start_date": start,
                "end_date": end,
                "daily": "temperature_2m_max",
                "timezone": tz,
            }
        )
    )
    payload = get_json(url, op)
    daily = payload.get("daily") or {}
    times = daily.get("time") or []
    values = daily.get("temperature_2m_max") or []
    buckets: dict[tuple[int, int], list[float]] = defaultdict(list)
    for stamp, value in zip(times, values):
        if value is None:
            continue
        day = date.fromisoformat(stamp)
        buckets[(day.month, day.day)].append(float(value))
    return buckets


_METAR_TIME = re.compile(r"\b(\d{2})(\d{2})(\d{2})Z\b")
_T_GROUP = re.compile(r"\bT(\d)(\d{3})(\d{4})\b")
_BODY_TEMP = re.compile(r"\b(M?\d{2})/(M?\d{2})\b")


def _round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5)) if value >= 0 else -int(math.floor(-value + 0.5))


def metar_daily_max(text: str, city: str, day: date) -> tuple[float | None, int]:
    """Highest routine METAR temperature on the local ``day``, in whole degrees.

    Returns (value, observation_count).  Values are already rounded to the
    ladder unit (whole degrees Celsius).
    """
    offset = local_offset(city, day)
    best: float | None = None
    count = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("SPECI"):
            continue
        time_match = _METAR_TIME.search(line)
        if not time_match:
            continue
        day_part, hour, minute = (int(part) for part in time_match.groups())
        if hour == 24:
            hour = 0
        stamp = datetime(2000, 1, day_part, hour, minute, tzinfo=timezone.utc)
        # The archive window is at most a couple of days long: pick the year
        # and month that place the observation closest to the window end.
        best_delta = None
        chosen = None
        for year in (day.year, day.year - 1):
            for month in (day.month, day.month - 1 or 12):
                try:
                    candidate = datetime(year, month, day_part, hour, minute, tzinfo=timezone.utc)
                except ValueError:
                    continue
                delta = abs((candidate - datetime(day.year, day.month, day.day, tzinfo=timezone.utc)).total_seconds())
                if best_delta is None or delta < best_delta:
                    best_delta = delta
                    chosen = candidate
        if chosen is None:
            continue
        local_day = (chosen + timedelta(hours=offset)).date()
        if local_day != day:
            continue
        remark_split = line.split(" RMK ", 1)
        body = remark_split[0]
        remark = remark_split[1] if len(remark_split) > 1 else ""
        value: float | None = None
        t_match = _T_GROUP.search(remark)
        if t_match:
            tenths = int(t_match.group(2))
            sign = -1 if t_match.group(1) == "1" else 1
            value = sign * tenths / 10.0
        else:
            b_match = _BODY_TEMP.search(body)
            if b_match:
                raw = b_match.group(1)
                number = int(raw.lstrip("M"))
                value = -number if raw.startswith("M") else number
        if value is None:
            continue
        count += 1
        if best is None or value > best:
            best = value
    if best is None:
        return None, count
    return float(_round_half_up(best)), count


# --------------------------------------------------------------------------
# prices and scoring
# --------------------------------------------------------------------------
def last_price_before(history: list[dict], cutoff: float) -> float | None:
    best = None
    for point in history:
        if point["t"] <= cutoff:
            best = point["p"]
    return best


def multiclass_brier(probabilities: list[float], realised: int) -> float:
    return sum(
        (p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities)
    )


def log_score(probabilities: list[float], realised: int) -> float:
    p = max(min(probabilities[realised], 1 - 1e-12), 1e-12)
    return -math.log(p)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2026-11-10")
    parser.add_argument("--end", default="2026-11-24")
    parser.add_argument("--cities", default=",".join(CITIES))
    parser.add_argument("--max-events", type=int, default=0)
    parser.add_argument(
        "--out",
        default="research/raw/heat_daily_sample",
        help="directory for summary.json and events.csv",
    )
    args = parser.parse_args()

    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)
    cities = [c for c in args.cities.split(",") if c in CITIES]
    op = opener()

    payload = json.loads(EVENTS.read_text(encoding="utf-8"))
    events = [
        event
        for event in payload["events"]
        if event["city_slug"] in cities
        and event["closed"]
        and start <= date.fromisoformat(event["end_date"][:10]) <= end
    ]
    if args.max_events:
        events = events[: args.max_events]

    # truth caches -----------------------------------------------------------
    acis_cache: dict[tuple[str, str, str], dict[str, float]] = {}
    for city in cities:
        cfg = CITIES[city]
        if not cfg["acis"]:
            continue
        key = (cfg["acis"], start.isoformat(), end.isoformat())
        acis_cache[key] = acis_daily_max(cfg["acis"], start, end, op)

    clim_cache: dict[str, dict[tuple[int, int], list[float]]] = {}
    for city in cities:
        cfg = CITIES[city]
        if cfg["acis"]:
            clim_cache[city] = acis_climatology(
                cfg["acis"], "1991-01-01", "2025-12-31", op
            )
        else:
            clim_cache[city] = reanalysis_climatology(
                city, "1991-01-01", "2025-12-31", op
            )

    metar_cache: dict[str, str] = {}

    def fetch_metar(url: str) -> str:
        if url not in metar_cache:
            with op.open(url, timeout=120) as response:
                metar_cache[url] = response.read().decode("utf-8", "replace")
        return metar_cache[url]

    rows: list[dict] = []
    for event in events:
        city = event["city_slug"]
        cfg = CITIES[city]
        labels = [leg["group_item_title"] for leg in event["legs"]]
        bands = [parse_band(label) for label in labels]
        obs_day = date.fromisoformat(event["end_date"][:10])

        truth_value = None
        truth_source = None
        truth_kind = None
        acis_value = None
        wu_value = None
        observations = None
        family = TRUTH.contract_family(event)
        station = TRUTH.FAMILY_STATION.get(city, {}).get(family)
        station_tz = TRUTH.STATION_TZ.get(station) if station else None
        _, _, wu_url = contract_source(event)
        if cfg["acis"]:
            series = acis_cache[(cfg["acis"], start.isoformat(), end.isoformat())]
            acis_value = series.get(obs_day.isoformat())
        if wu_url:
            # The Wunderground table is the source some contracts cite, but for
            # the European stations it reads one degree below the METAR
            # series, so it is kept as a cross-check rather than as the truth.
            wu_value, _ = wunderground_daily_max(wu_url, op)
        # The settlement value follows the rule of the contract's own family:
        # the station the contract names, the observation set that family
        # resolves on, and that family's rounding order.
        truth_value, rule, observations = TRUTH.truth_for_event(event, city, op)
        if truth_value is not None:
            truth_kind = f"{family}_{rule}"
            truth_source = (
                f"{family} rule, station {station}, "
                f"{len(TRUTH.FAMILY_REPORTS.get(family, TRUTH.ALL_REPORTS))} report type(s)"
            )
        elif cfg["acis"]:
            truth_value = acis_value
            truth_kind = "acis_maxt_substitute"
            truth_source = f"ACIS {cfg['acis']} maxt"
        elif wu_value is not None:
            truth_value = wu_value
            truth_kind = "wunderground_observations_c"
            truth_source = f"Wunderground daily observations {station} (whole C)"

        truth_index = (
            band_index(truth_value, bands) if truth_value is not None else None
        )
        winner_index = None
        for index, leg in enumerate(event["legs"]):
            prices = leg.get("outcome_prices") or []
            if prices and str(prices[0]) in ("1", "1.0"):
                winner_index = index
                break

        # climatology probabilities on this event's ladder
        clim = clim_cache[city]
        key = (obs_day.month, obs_day.day)
        samples = clim.get(key) or clim.get((obs_day.month, 28)) or []
        clim_probs = [0.0] * len(bands)
        for sample in samples:
            index = band_index(sample, bands)
            if index is not None:
                clim_probs[index] += 1.0
        total = sum(clim_probs)
        clim_probs = [p / total for p in clim_probs] if total else []

        rows.append(
            {
                "city": city,
                "city_name": cfg["name"],
                "slug": event["slug"],
                "title": event["title"],
                "observation_date": obs_day.isoformat(),
                "end_date": event["end_date"],
                "volume": event.get("volume"),
                "labels": labels,
                "bands": bands,
                "truth_value": truth_value,
                "truth_source": truth_source,
                "truth_kind": truth_kind,
                "station": station,
                "acis_value": acis_value,
                "wu_value": wu_value,
                "observations": observations,
                "truth_index": truth_index,
                "truth_label": labels[truth_index] if truth_index is not None else None,
                "winner_index": winner_index,
                "winner_label": labels[winner_index] if winner_index is not None else None,
                "truth_in_winner_bucket": (
                    truth_index is not None and truth_index == winner_index
                ),
                "climatology_probs": clim_probs,
                "legs": event["legs"],
                "end_ts": datetime.fromisoformat(
                    event["end_date"].replace("Z", "+00:00")
                ).timestamp(),
                "day_open_ts": local_midnight_utc(city, obs_day).timestamp(),
            }
        )

    # prices -----------------------------------------------------------------
    def price_job(row: dict) -> None:
        readings = {"day_open": [], "end_date": []}
        for leg in row["legs"]:
            tokens = leg.get("clob_token_ids") or []
            if not tokens:
                continue
            try:
                history = fetch_price_history(str(tokens[0]))
            except Exception:
                continue
            readings["day_open"].append(
                last_price_before(history, row["day_open_ts"])
            )
            readings["end_date"].append(
                last_price_before(history, row["end_ts"])
            )
        for name, prices in readings.items():
            usable = [p for p in prices if p is not None]
            total = sum(usable)
            row[f"prices_{name}"] = prices
            row[f"price_sum_{name}"] = total
            row[f"n_priced_{name}"] = len(usable)
            row[f"coherent_{name}"] = (
                len(usable) == len(row["legs"]) and abs(total - 1.0) <= TOLERANCE
            )
            if row[f"coherent_{name}"] and total > 0:
                probs = [p / total for p in prices]
                row[f"probs_{name}"] = probs
            else:
                row[f"probs_{name}"] = None

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(price_job, rows))

    # scoring ----------------------------------------------------------------
    for row in rows:
        for name in ("day_open", "end_date"):
            probs = row.get(f"probs_{name}")
            if not probs or row["truth_index"] is None:
                continue
            if row["winner_index"] is not None:
                row[f"market_brier_{name}"] = multiclass_brier(probs, row["winner_index"])
                row[f"market_log_{name}"] = log_score(probs, row["winner_index"])
            row[f"truth_brier_{name}"] = multiclass_brier(probs, row["truth_index"])
            row[f"truth_log_{name}"] = log_score(probs, row["truth_index"])
        clim = row.get("climatology_probs")
        if clim and row["truth_index"] is not None:
            row["climatology_brier"] = multiclass_brier(clim, row["truth_index"])
            row["climatology_log"] = log_score(clim, row["truth_index"])

    def mean(values):
        values = [v for v in values if v is not None]
        return sum(values) / len(values) if values else None

    def block(subset: list[dict]) -> dict:
        out = {
            "events": len(subset),
            "truth_available": sum(1 for r in subset if r["truth_index"] is not None),
            "truth_in_winner_bucket": sum(1 for r in subset if r["truth_in_winner_bucket"]),
            "volume": sum(float(r["volume"] or 0) for r in subset),
        }
        for name in ("day_open", "end_date"):
            coherent = [r for r in subset if r.get(f"coherent_{name}")]
            out[f"coherent_{name}"] = len(coherent)
            out[f"mean_price_sum_{name}"] = mean(
                [r[f"price_sum_{name}"] for r in subset if r[f"n_priced_{name}"]]
            )
            out[f"mean_market_brier_{name}"] = mean(
                [r.get(f"market_brier_{name}") for r in coherent]
            )
            out[f"mean_truth_brier_{name}"] = mean(
                [r.get(f"truth_brier_{name}") for r in coherent]
            )
            out[f"mean_climatology_brier_{name}"] = mean(
                [r.get("climatology_brier") for r in coherent]
            )
            out[f"beats_climatology_{name}"] = sum(
                1
                for r in coherent
                if r.get(f"truth_brier_{name}") is not None
                and r.get("climatology_brier") is not None
                and r[f"truth_brier_{name}"] < r["climatology_brier"]
            )
        return out

    summary = {
        "window": [args.start, args.end],
        "cities": cities,
        "overall": block(rows),
        "by_city": {city: block([r for r in rows if r["city"] == city]) for city in cities},
        "tolerance": TOLERANCE,
        "estimator": "last CLOB price strictly before the cutoff, normalised multiplicatively",
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (out_dir / "events.csv").open("w", encoding="utf-8", newline="") as handle:
        columns = [
            "city",
            "observation_date",
            "title",
            "volume",
            "winner_label",
            "truth_value",
            "truth_label",
            "truth_source",
            "truth_kind",
            "acis_value",
            "wu_value",
            "truth_in_winner_bucket",
            "price_sum_day_open",
            "coherent_day_open",
            "market_brier_day_open",
            "truth_brier_day_open",
            "climatology_brier",
        ]
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    # Side tables for downstream work (service-side bridge, package module).
    # The implied probability vectors and the climatology vectors are needed
    # to turn a market distribution into a physical quantity (exceedance
    # probability), and neither is recoverable from events.csv alone.
    with (out_dir / "probs.csv").open("w", encoding="utf-8", newline="") as handle:
        columns = [
            "city",
            "observation_date",
            "title",
            "volume",
            "reading",
            "coherent",
            "price_sum",
            "n_priced",
            "labels",
            "probs",
            "truth_index",
            "truth_value",
            "truth_label",
            "winner_index",
            "winner_label",
            "truth_in_winner_bucket",
            "climatology_probs",
        ]
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            for reading in ("day_open", "end_date"):
                writer.writerow(
                    {
                        "city": row["city"],
                        "observation_date": row["observation_date"],
                        "title": row["title"],
                        "volume": row["volume"],
                        "reading": reading,
                        "coherent": row.get(f"coherent_{reading}"),
                        "price_sum": row.get(f"price_sum_{reading}"),
                        "n_priced": row.get(f"n_priced_{reading}"),
                        "labels": json.dumps(row["labels"], ensure_ascii=False),
                        "probs": json.dumps(row.get(f"probs_{reading}") or []),
                        "truth_index": row.get("truth_index"),
                        "truth_value": row.get("truth_value"),
                        "truth_label": row.get("truth_label"),
                        "winner_index": row.get("winner_index"),
                        "winner_label": row.get("winner_label"),
                        "truth_in_winner_bucket": row.get("truth_in_winner_bucket"),
                        "climatology_probs": json.dumps(
                            row.get("climatology_probs") or []
                        ),
                    }
                )

    with (out_dir / "truth_table.csv").open("w", encoding="utf-8", newline="") as handle:
        columns = [
            "city",
            "observation_date",
            "truth_value",
            "truth_source",
            "truth_kind",
            "truth_label",
        ]
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    with (out_dir / "climatology_table.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        columns = ["city", "observation_date", "labels", "probs"]
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "city": row["city"],
                    "observation_date": row["observation_date"],
                    "labels": json.dumps(row["labels"], ensure_ascii=False),
                    "probs": json.dumps(row.get("climatology_probs") or []),
                }
            )

    print(json.dumps(summary["overall"], indent=2))
    for city, stats in summary["by_city"].items():
        print(city, json.dumps(stats))


if __name__ == "__main__":
    main()
