"""Build both publication artefacts (LaTeX manuscript + reveal.js deck).

Usage::

    python -m course_eco_service.export.build            # both
    python -m course_eco_service.export.build --latex    # LaTeX only
    python -m course_eco_service.export.build --slides   # slides only
    python -m course_eco_service.export.build --check    # validate, write nothing
"""

from __future__ import annotations

import argparse
import sys

from . import latex, slides


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build LaTeX manuscript and slides.")
    ap.add_argument("--latex", action="store_true", help="build only the LaTeX manuscript")
    ap.add_argument("--slides", action="store_true", help="build only the slides")
    ap.add_argument("--check", action="store_true", help="validate without writing files")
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
    return status


if __name__ == "__main__":
    sys.exit(main())
