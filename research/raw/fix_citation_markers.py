"""Remove the leaked ``@@N`` markers from the manuscript and expand citation ranges.

The phase-4 rewrite left internal ``@@N`` bookkeeping markers next to the
``[n]`` citation markers; they are not part of the manuscript text.  The
``[10-12]`` range marker is expanded into three separate markers so that the
reference checker can resolve every entry.
"""

from __future__ import annotations

import re
from pathlib import Path

DRAFT = Path(__file__).resolve().parents[2] / "paper" / "draft.md"


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")
    before = text.count("@@")
    text = re.sub(r"@@\d+", "", text)

    def expand(match: re.Match[str]) -> str:
        start, end = int(match.group(1)), int(match.group(2))
        return "".join("[%d]" % n for n in range(start, end + 1))

    text = re.sub(r"\[(\d+)-(\d+)\]", expand, text)

    DRAFT.write_text(text, encoding="utf-8")
    print("removed @@ markers:", before, "->", text.count("@@"))
    print("citation markers:", len(re.findall(r"\[\d+\]", text)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
