"""Build the LaTeX manuscript from ``paper/draft.md``.

Usage::

    python -m course_eco_service.export.build            # manuscript + checker
    python -m course_eco_service.export.build --check    # validate, write nothing

The typesetting checker (``course_eco_service.export.check``) runs as part of
every build; it writes ``paper/submission-check.md`` and returns non-zero when
the manuscript has ERROR-level findings.

The slide deck is not built here: ``paper/slides/slides.qmd`` is rendered by
Quarto (see ``paper/slides/README.md``), which is an external tool and stays out
of the Python pipeline on purpose.
"""

from __future__ import annotations

import argparse
import sys

from . import check, latex


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the LaTeX manuscript.")
    ap.add_argument("--check", action="store_true", help="validate without writing files")
    ap.add_argument(
        "--skip-check",
        action="store_true",
        help="do not run the typesetting checker",
    )
    args = ap.parse_args(argv)

    status = 0
    print("== LaTeX ==")
    status |= latex.main(["--check-only"] if args.check else [])
    if not args.skip_check:
        print("== typesetting check ==")
        status |= check.main([] if not args.check else ["--check-only"])
    return status


if __name__ == "__main__":
    sys.exit(main())
