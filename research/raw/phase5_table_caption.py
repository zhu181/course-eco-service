"""Add the missing table caption line for the section 4.8 table."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DRAFT = REPO / "paper" / "draft.md"


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")
    old = "| 指数 | 覆盖 | low / mid 切分点（USD/bbl） | 情景权重 |"
    new = (
        "表：不同公开油价指数下的情景权重、E[π] 与现值（2026-11-15 重算）\n\n"
        "| 指数 | 覆盖 | low / mid 切分点（USD/bbl） | 情景权重 |"
    )
    if old not in text:
        raise SystemExit("table header not found")
    if "表：不同公开油价指数下的情景权重" in text:
        print("already applied")
        return 0
    DRAFT.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("caption added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
