"""Read-side entry points for frozen snapshots under ``data/raw/``.

Two snapshot families are supported:

* the Gamma/CLOB event snapshots (``events.json`` + ``histories.json`` +
  ``manifest.json``, written by :mod:`course_eco_service.pipeline.collect`);
* the AirNow daily-archive snapshots (family ``"airnow_daily"``, one
  ``<YYYYMMDD>_daily_data_v2.dat`` file per UTC day plus ``manifest.json``).

Reading a snapshot through this module (rather than hand-parsing the files)
keeps the column and filter conventions in one place: the AirNow daily AQI is
``split('|')[8]`` of PM2.5 rows only, and a region's daily reading is the
maximum across its member counties.

Usage::

    from course_eco_service.pipeline import snapshot

    snap = snapshot.latest_airnow_daily()          # data/raw/<stamp>_airnow
    paths = snapshot.airnow_daily_files(snap)      # {date: Path}
    series = snapshot.read_airnow_daily(snap)      # {iso-date: {county: aqi}}
"""

from __future__ import annotations

import gzip
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW = REPO_ROOT / "data" / "raw"

EVENTS_JSON = "events.json"
EVENTS_GZ = "events.json.gz"
HISTORIES_JSON = "histories.json"

_DAILY_FILE = re.compile(r"^(\d{8})_daily_data_v2\.dat$")


def events_path(snapshot: Path) -> Path:
    """The events file of a snapshot: ``events.json.gz`` if present, else ``.json``."""
    snapshot = Path(snapshot)
    compressed = snapshot / EVENTS_GZ
    if compressed.exists():
        return compressed
    return snapshot / EVENTS_JSON


def has_events(snapshot: Path) -> bool:
    """True when the snapshot directory carries an events file in either spelling."""
    snapshot = Path(snapshot)
    return (snapshot / EVENTS_GZ).exists() or (snapshot / EVENTS_JSON).exists()


def read_events(snapshot: Path) -> list[dict[str, Any]]:
    """Read the Gamma event payloads of a snapshot (gzip preferred, plain fallback)."""
    path = events_path(snapshot)
    if path.name == EVENTS_GZ:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads(path.read_text(encoding="utf-8"))


def read_histories(snapshot: Path) -> dict[str, list[dict[str, float]]]:
    """Read the per-leg price history of a snapshot, keyed by market id."""
    return json.loads((Path(snapshot) / HISTORIES_JSON).read_text(encoding="utf-8"))


def events_text(events: list[dict[str, Any]]) -> str:
    """The canonical serialisation of an events payload (indent 1, LF, no trailing NL)."""
    return json.dumps(events, ensure_ascii=False, indent=1)


def write_events(snapshot_dir: Path, events: list[dict[str, Any]], compress: bool = False) -> Path:
    """Write the events payload, plain or gzip-compressed, and return the path.

    The compressed spelling is byte-deterministic: a fixed gzip header
    (``mtime=0``, no file name) over the canonical text, so the same payload
    always yields the same bytes.
    """
    snapshot_dir = Path(snapshot_dir)
    text = events_text(events).encode("utf-8")
    if compress:
        path = snapshot_dir / EVENTS_GZ
        with path.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle:
                handle.write(text)
        return path
    path = snapshot_dir / EVENTS_JSON
    path.write_text(text.decode("utf-8"), encoding="utf-8", newline="\n")
    return path


def manifest(snapshot: Path) -> dict:
    """The snapshot manifest: what was fetched, when, with which parameters."""
    return json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))


def snapshot_family(snapshot: Path) -> str:
    """Family of a snapshot (``manifest.json`` → ``family``).

    Event snapshots written before the collector became family-parameterised
    carry no ``family`` field; they are all temperature ladders.
    """
    path = snapshot / "manifest.json"
    if not path.exists():
        return "temperature"
    return json.loads(path.read_text(encoding="utf-8")).get("family") or "temperature"


def latest_airnow_daily(raw_root: Path | None = None) -> Path:
    """Most recent AirNow daily snapshot directory under ``data/raw``.

    A directory counts when its manifest declares ``family ==
    "airnow_daily"``.  Raises ``FileNotFoundError`` when none is present.
    """
    root = raw_root or RAW
    candidates = sorted(
        path for path in root.iterdir()
        if path.is_dir() and (path / "manifest.json").exists()
        and manifest(path).get("family") == "airnow_daily"
    )
    if not candidates:
        raise FileNotFoundError(f"no airnow_daily snapshot found under {root}")
    return candidates[-1]


def airnow_daily_path(snapshot: Path, day: str | date) -> Path:
    """Path of the AirNow daily file for one UTC day inside ``snapshot``.

    ``day`` is an ISO date string or a :class:`datetime.date`; the file is
    named ``<YYYYMMDD>_daily_data_v2.dat``.  Raises ``FileNotFoundError``
    when the day is not covered by the snapshot.
    """
    stamp = day.strftime("%Y%m%d") if isinstance(day, date) else str(day).replace("-", "")
    path = snapshot / f"{stamp}_daily_data_v2.dat"
    if not path.exists():
        raise FileNotFoundError(f"{snapshot} does not cover day {day}")
    return path


def airnow_daily_files(snapshot: Path) -> dict[str, Path]:
    """The snapshot's daily files, keyed by ISO date, sorted by day."""
    out: dict[str, Path] = {}
    for path in snapshot.iterdir():
        match = _DAILY_FILE.match(path.name)
        if match:
            key = f"{match.group(1)[:4]}-{match.group(1)[4:6]}-{match.group(1)[6:]}"
            out[key] = path
    return dict(sorted(out.items()))


def parse_airnow_daily(raw: bytes) -> dict[str, int]:
    """Parse one ``daily_data_v2.dat`` into ``{county FIPS: daily PM2.5 AQI}``.

    Conventions (see ``docs/data-sources.md``): AQI is ``split('|')[8]``; only
    rows whose 4th field starts with ``PM2.5`` are kept; non-integer and
    negative AQI values are skipped; per county the maximum wins.
    """
    counties: dict[str, int] = {}
    for line in raw.decode("utf-8", "replace").splitlines():
        parts = line.split("|")
        if len(parts) < 12 or not parts[3].startswith("PM2.5"):
            continue
        try:
            aqi = int(float(parts[8]))
        except ValueError:
            continue
        if aqi < 0:
            continue
        county = parts[1][:5]
        counties[county] = max(counties.get(county, -1), aqi)
    return counties


def read_airnow_daily(snapshot: Path, day: str | date | None = None) -> dict:
    """Read AirNow daily AQI values from a frozen snapshot.

    With ``day`` given, returns ``{county FIPS: daily PM2.5 AQI}`` for that
    day.  Without it, returns ``{iso-date: {county FIPS: AQI}}`` for every day
    the snapshot covers.
    """
    if day is not None:
        return parse_airnow_daily(airnow_daily_path(snapshot, day).read_bytes())
    return {key: parse_airnow_daily(path.read_bytes())
            for key, path in airnow_daily_files(snapshot).items()}


def region_max(counties: dict[str, int], membership: list[str]) -> int | None:
    """Maximum daily AQI across a region's member counties (``None`` if empty)."""
    values = [counties[county] for county in membership if county in counties]
    return max(values) if values else None


def read_airnow_regions(snapshot: Path, regions: dict[str, list[str]]) -> dict[str, dict[str, int | None]]:
    """Per-region daily maximum AQI series: ``{region: {iso-date: max AQI}}``.

    ``regions`` maps a region label to its county FIPS list (the manifest's
    ``regions`` field holds the core/extended sets used by path G).
    """
    series = read_airnow_daily(snapshot)
    return {region: {day: region_max(counties, membership) for day, counties in series.items()}
            for region, membership in regions.items()}
