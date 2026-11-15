"""Patch the phase-4 ADR/handoff text to match the final verified state."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PHASE = REPO / ".scratch" / "polymarket-eco-value-chain-phase4"


def patch(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise SystemExit(f"pattern not found in {path}: {old[:40]}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def main() -> int:
    adr = REPO / "docs" / "adr" / "0004-manuscript-single-source-standard-math-and-submission-check.md"
    patch(
        adr,
        "- **本次结果**：`ERROR=0`、`WARN=0`；`paper/latex/main.pdf` 23 页，编译日志 0 错误、"
        "0 缺字、0 未定义引用、0 LaTeX 警告。",
        "- **本次结果**：`ERROR=0`、`WARN=0`；`paper/latex/main.pdf` 23 页，编译日志 0 错误、"
        "0 缺字、0 未定义引用；唯一提示是 1 条字体形状回退警告"
        "（`OMS/TimesNewRoman/m/n` 数学符号回退到 Computer Modern，不影响内容）。\n"
        "- **矢量产物可复现**：SVG 固定 `svg.hashsalt` 并去掉嵌入日期，PDF 去掉创建/修改时间，"
        "因此 `figures/*.svg` 与 `figures/*.pdf` 重跑后逐字节一致；PNG 未受影响。",
    )

    handoff = PHASE / "handoff-phase4-2026-11-15.md"
    patch(
        handoff,
        "| `paper/latex/main.tex` / `main.pdf` | XeLaTeX + ctex 生成物，23 页，编译 0 错误 |",
        "| `paper/latex/main.tex` / `main.pdf` | XeLaTeX + ctex 生成物，23 页，编译 0 错误 |",
    )
    patch(
        handoff,
        "## 5. 下一期（用户已确认顺序）",
        "## 4b. 本期附带修复\n\n"
        "- 矢量图产物改为确定性输出（固定 SVG hashsalt、去掉嵌入日期），"
        "重跑后 `figures/*.svg`、`figures/*.pdf` 逐字节一致。\n\n"
        "## 5. 下一期（用户已确认顺序）",
    )
    print("patched ADR and handoff")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
