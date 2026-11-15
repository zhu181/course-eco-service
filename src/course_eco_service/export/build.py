"""Build both publication artefacts (LaTeX manuscript + reveal.js deck).

Usage::

    python -m course_eco_service.export.build            # both
    python -m course_eco_service.export.build --latex    # LaTeX only
    python -m course_eco_service.export.build --slides   # slides only
    python -m course_eco_service.export.build --check    # validate, write nothing

The typesetting checker (``course_eco_service.export.check``) runs as part of
every build; it writes ``paper/submission-check.md`` and returns non-zero when
the manuscript has ERROR-level findings.
"""

from __future__ import annotations

import argparse
import sys

from . import check, latex, slides


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build LaTeX manuscript and slides.")
    ap.add_argument("--latex", action="store_true", help="build only the LaTeX manuscript")
    ap.add_argument("--slides", action="store_true", help="build only the slides")
    ap.add_argument("--check", action="store_true", help="validate without writing files")
    ap.add_argument(
        "--skip-check",
        action="store_true",
        help="do not run the typesetting checker",
    )
    args = ap.parse_args(argv)

    want_latex = args.latex or not args.slides
    want_slides = args.slides or not args.latex

    status = 0
    if want_latex:
        print("== LaTeX ==")
        status |= latex.main(["--check-only"] if args.check else [])
    if want_slides:
        print("== slides ==")
        status |= slides.main(["--check-only"] if args.check else [])
    if not args.skip_check:
        print("== typesetting check ==")
        status |= check.main([] if not args.check else ["--check-only"])
    return status


if __name__ == "__main__":
    sys.exit(main())
