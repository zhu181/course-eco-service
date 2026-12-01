"""Reading and writing the frozen snapshots under ``data/raw/<utc-stamp>/``.

A snapshot carries the Gamma event payloads (``events.json``), the per-leg
CLOB price history (``histories.json``) and a ``manifest.json``.  Large
snapshots (the city daily high-temperature panel is 66 MiB of projected
events) are stored gzip-compressed as ``events.json.gz``; the small ones stay
plain.  Both spellings are read the same way, so a caller never has to care
which one a given snapshot uses: :func:`read_events` prefers the compressed
file and falls back to the plain one.

The compressed spelling is written deterministically (``mtime=0``, no
embedded file name), so re-writing the same payload yields the same bytes and
the checksum manifest stays stable.  The text is serialised first and then
compressed, so the LF convention of the payload is fixed before gzip sees it.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

EVENTS_JSON = "events.json"
EVENTS_GZ = "events.json.gz"
HISTORIES_JSON = "histories.json"
MANIFEST_JSON = "manifest.json"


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
    path = Path(snapshot) / HISTORIES_JSON
    return json.loads(path.read_text(encoding="utf-8"))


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
