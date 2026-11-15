"""Fix the two checker warnings introduced by the phase-5 integration."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DRAFT = REPO / "paper" / "draft.md"


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")

    old_table = "| 碳市场体系 | 口径 | 2025 年均值（USD/tCO₂） | 相对 π 带（73.08–168.48） |"
    new_table = (
        "表：2025 年公开碳价观测与本文 π 带（73.08–168.48 USD/tCO₂）的位置关系\n\n"
        "| 碳市场体系 | 口径 | 2025 年均值（USD/tCO₂） | 相对 π 带（73.08–168.48） |"
    )
    if old_table in text and "表：2025 年公开碳价观测" not in text:
        text = text.replace(old_table, new_table, 1)

    text = text.replace(
        "16. EUROPEAN CENTRAL BANK. Euro foreign exchange reference rates, 2025 daily averages[DB/OL].",
        "16. EUROPEAN CENTRAL BANK. Euro foreign exchange reference rates, 2025 daily averages[EB/OL].",
        1,
    )

    DRAFT.write_text(text, encoding="utf-8")
    print("warnings fixed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
