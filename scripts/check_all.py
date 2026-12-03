#!/usr/bin/env python
"""Run every repository check that needs no network and no extra packages.

The checks are cheap and each one already exists as a single-purpose script:

  scripts/check_imports.py              every module of the package still imports
  scripts/checksums.py --check          the frozen artefacts match the manifest
  scripts/regress.py --check            the main case still matches the baseline
  scripts/verify_family_alignment.py    the package agrees with the research side
  scripts/check_convention_registry.py  the convention registry agrees with the code

One command, one exit code: this is what CI runs and what a human runs before
claiming that a change is behaviour neutral.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHECKS = (
    ("imports", ("scripts/check_imports.py",)),
    ("checksums", ("scripts/checksums.py", "--check")),
    ("regression", ("scripts/regress.py", "--check")),
    ("family alignment", ("scripts/verify_family_alignment.py",)),
    ("convention registry", ("scripts/check_convention_registry.py",)),
)


def main() -> int:
    failures: list[str] = []
    for name, argv in CHECKS:
        print(f"=== {name}: {' '.join(argv)}")
        result = subprocess.run(
            [sys.executable, *argv],
            cwd=REPO,
            capture_output=True,
            text=True,
        )
        for stream in (result.stdout, result.stderr):
            if stream.strip():
                print(stream.rstrip())
        if result.returncode != 0:
            failures.append(name)
            print(f"--- {name}: FAILED (exit {result.returncode})")
        else:
            print(f"--- {name}: ok")
        print()

    if failures:
        print(f"FAILED: {len(failures)} check(s) failed: {', '.join(failures)}")
        return 1
    print(f"OK: {len(CHECKS)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
