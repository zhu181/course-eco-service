#!/usr/bin/env python
"""Check that the truth-convention registry matches the code it describes.

Ticket 20 asks for one machine-readable place where the truth conventions
live (data/reference/resolution_sources.json). A registry that drifts from
the code is worse than no registry: it is a wrong answer with a citation.
Every entry therefore has to keep pointing at something that exists, and the
human-readable checklist (docs/data-sources.md) has to name the same ids.

What this checks:

  1. every entry carries the required fields and a known status;
  2. convention ids are unique;
  3. every path named in an evidence pointer exists, and every line
     reference lands inside that file;
  4. the registry and docs/data-sources.md name the same ids in both
     directions;
  5. the family modules still point at the checklist from their docstrings.

Exit code 0 when everything agrees, 1 otherwise.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REGISTRY = REPO / "data" / "reference" / "resolution_sources.json"
CHECKLIST = REPO / "docs" / "data-sources.md"
FAMILY_MODULES = (
    "src/course_eco_service/pipeline/precip_family.py",
    "src/course_eco_service/pipeline/earthquake_family.py",
    "src/course_eco_service/pipeline/temp_daily_family.py",
)

REQUIRED_FIELDS = (
    "family",
    "convention_id",
    "product_id",
    "product",
    "granularity",
    "window",
    "status",
    "note",
    "evidence",
)
KNOWN_STATUS = ("active", "part-of-pool", "example")
PATH_RE = re.compile(
    r"(?P<path>(?:research|data|docs|src|scripts|figures|tables)/[A-Za-z0-9_./-]+)"
    r"(?::(?P<line>\d+))?"
)
ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$")


def checklist_ids(text: str) -> set[str]:
    """Convention ids listed in the checklist's registry section.

    Only the id column of the tables in section three counts, so that prose
    mentions of other snake_case words are not mistaken for ids.
    """
    ids: set[str] = set()
    in_registry_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_registry_section = line.startswith("## 三、")
            continue
        if not in_registry_section or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        for token in re.findall(r"`([^`]+)`", cells[1]):
            if ID_RE.match(token):
                ids.add(token)
    return ids


def main() -> int:
    problems: list[str] = []

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    sources = registry.get("sources", [])
    if not sources:
        problems.append("the registry lists no sources")

    documentation = registry.get("documentation", "")
    if documentation and not (REPO / documentation).exists():
        problems.append(f"documentation pointer does not exist: {documentation}")

    seen: dict[str, int] = {}
    for index, entry in enumerate(sources):
        label = entry.get("convention_id", f"<entry {index}>")
        for field in REQUIRED_FIELDS:
            if not entry.get(field):
                problems.append(f"{label}: missing or empty field '{field}'")
        status = entry.get("status")
        if status and status not in KNOWN_STATUS:
            problems.append(f"{label}: unknown status '{status}'")
        if label in seen:
            problems.append(f"{label}: duplicate convention id (entries {seen[label]} and {index})")
        seen[label] = index

        for match in PATH_RE.finditer(entry.get("evidence", "")):
            path = REPO / match.group("path")
            if not path.exists():
                problems.append(f"{label}: evidence path does not exist: {match.group('path')}")
                continue
            line = match.group("line")
            if line and path.is_file():
                total = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
                if int(line) > total:
                    problems.append(
                        f"{label}: evidence line {line} is past the end of "
                        f"{match.group('path')} ({total} lines)"
                    )

    checklist = CHECKLIST.read_text(encoding="utf-8")
    registry_ids = {entry.get("convention_id") for entry in sources}
    for convention_id in sorted(registry_ids):
        if f"`{convention_id}`" not in checklist:
            problems.append(f"{convention_id}: not named in {CHECKLIST.name}")
    for convention_id in sorted(checklist_ids(checklist) - registry_ids):
        problems.append(f"{convention_id}: named in {CHECKLIST.name} but not in the registry")

    for module in FAMILY_MODULES:
        path = REPO / module
        if not path.exists():
            problems.append(f"missing family module: {module}")
            continue
        head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:40])
        if "docs/data-sources.md" not in head:
            problems.append(f"{module}: docstring does not point at docs/data-sources.md")

    if problems:
        print(f"FAILED: {len(problems)} problem(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"OK: {len(sources)} conventions agree with the code and the checklist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
