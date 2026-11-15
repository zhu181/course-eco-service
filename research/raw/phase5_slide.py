"""Phase 5: add the phase-5 slide to the deck and regenerate the HTML.

The deck is the single-source slides.md; the HTML is generated from it.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SLIDES = REPO / "paper" / "slides" / "slides.md"

SLIDE = """# 第五期：三项检验都不改数字

- 油价指数映射：换成 WTI 现货 / Brent 现货，E[π] 极差仅 **0.249%**（120.48–120.78）→ 价值水平来自政策档位，不来自切分点
- 公开数据刷新（新快照 2026-11-15）：全链条重跑，论文数字 **逐位一致**（仅记录路径变化）
- 公开碳价交叉核查（ICAP 公开接口，2025）：多数碳价在 π 带内或带下，最高一级拍卖价 103.78 远低于上沿 168.48 → π 带应读作**上界区间**

> 结论：第二、三期的数字对「数据来源的选择」稳健；而 π 带的角色被钉死为覆盖既有观测的上界。

"""

CONCLUSION = """# 讨论问题
"""


def main() -> int:
    text = SLIDES.read_text(encoding="utf-8")
    if "第五期：三项检验都不改数字" in text:
        print("already applied")
        return 0
    if CONCLUSION not in text:
        raise SystemExit("discussion slide anchor not found")
    text = text.replace(CONCLUSION, SLIDE + CONCLUSION, 1)
    SLIDES.write_text(text, encoding="utf-8")
    print("slide added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
