#!/usr/bin/env python
"""Import every module of the package, so a cross-module rename cannot hide.

WHY THIS EXISTS

PR #14 replaced ``pipeline/snapshot.py`` with an older copy and deleted
``read_events`` / ``has_events`` / ``read_histories`` / ``events_text`` /
``write_events`` / ``EVENTS_GZ``. Seven modules still imported those names,
but every existing check stayed inside its own subject: ``checksums`` hashes
files, ``regress`` compares artefacts, ``verify_family_alignment`` compares
numbers, and the convention registry reads JSON. All four passed on a tree
where ``from course_eco_service.pipeline import collect`` raised ImportError.

An import sweep is the cheapest check that sees the whole package at once: it
resolves every module-level name binding without running any command, needs
no network, and fails loudly when a symbol disappears.

What this checks:

  1. every ``*.py`` under ``src/course_eco_service`` imports cleanly;
  2. the public entry points named in the reproduction docs still import
     (``reproduce``, ``pipeline.collect``, ``pipeline.snapshot``,
     ``analysis.datasets``, ``export.check``);
  3. ``snapshot`` still exposes the reader API the pipeline calls.

Exit code 0 when everything imports, 1 otherwise.
"""

from __future__ import annotations

import importlib
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
PACKAGE = SRC / "course_eco_service"

ENTRY_POINTS = (
    "course_eco_service",
    "course_eco_service.reproduce",
    "course_eco_service.pipeline.snapshot",
    "course_eco_service.pipeline.collect",
    "course_eco_service.analysis.datasets",
    "course_eco_service.export.check",
)

SNAPSHOT_API = (
    "events_path",
    "has_events",
    "read_events",
    "read_histories",
    "events_text",
    "write_events",
    "manifest",
    "snapshot_family",
)


def module_names() -> list[str]:
    """Every importable module path under the package, ``__pycache__`` excluded."""
    names = []
    for path in sorted(PACKAGE.rglob("*.py")):
        relative = path.relative_to(SRC).with_suffix("")
        parts = list(relative.parts)
        if parts[-1] == "__init__":
            parts.pop()
        names.append(".".join(parts))
    return names


def main() -> int:
    sys.path.insert(0, str(SRC))
    failures: list[str] = []

    names = module_names()
    for name in names:
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001 - any failure is the finding
            failures.append(name)
            print(f"FAIL {name}")
            print(traceback.format_exc(limit=3).rstrip())

    for name in ENTRY_POINTS:
        if name in names:
            continue
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001
            failures.append(name)
            print(f"FAIL {name}")
            print(traceback.format_exc(limit=3).rstrip())

    snapshot = importlib.import_module("course_eco_service.pipeline.snapshot")
    missing = [attr for attr in SNAPSHOT_API if not hasattr(snapshot, attr)]
    for attr in missing:
        print(f"FAIL course_eco_service.pipeline.snapshot.{attr}: missing")
    if missing:
        failures.append("pipeline.snapshot API")

    if failures:
        print(f"FAILED: {len(failures)} import failure(s)")
        return 1
    print(f"OK: {len(names)} modules import, snapshot API complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
