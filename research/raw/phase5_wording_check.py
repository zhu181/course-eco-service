"""Phase 5: append the phase-5 wording self-check section to paper/wording-check.md."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TARGET = REPO / "paper" / "wording-check.md"

SECTION = """
## 七、第五期（§4.8）新增措辞自查

| 位置 | 原文 / 旧措辞 | 改后 | 依据 |
| --- | --- | --- | --- |
| §4.8 标题 | 两项稳健性补强（油价指数映射与公开数据刷新） | 三项稳健性补强（油价指数映射、公开数据刷新、公开碳价交叉核查） | 本期新增第三项检验 |
| §4.8(1) | （无） | 「价值水平来自政策档位，不来自切分点」 | 跨指数 E[π] 极差 0.249%，切分点却移动 +10.3%/+17.4% |
| §4.8(2) | （无） | 「除记录的快照路径字符串外逐位一致」 | `research/raw/phase5_refresh_diff.py` 的逐键比对结果 |
| §4.8(3) | （无） | 「π 带应读作覆盖既有碳价观测的上界区间，而不是可实现的碳价水平」 | ICAP 公开接口 2025 年观测：最高一级拍卖价 103.78 远低于上沿 168.48 |
| §4.8(3) | （无） | 「NOAA 的 CO₂ 浓度序列不换算为价格，不参与比较」 | 避免把浓度与价格混算的误读 |
| 局限 17 | （无） | 「π 带的角色是上界区间而非可实现水平」 | 与 §4.8(3) 一致，避免结论段与限制段口径不一 |
| §6 结论 8 | （无） | 「第五期的三项检验都没有改变任何已发布数字」 | 三项检验的共同结论，且为红线表述 |

### 一致性检查

- §4.8(3) 与局限 17 与结论 8 使用同一口径（π 带 = 上界区间），三处一致。
- §4.8 中出现的数字（120.78 / 120.48 / 4.026 / 1.5064 / 73.08–168.48 / 103.78 / 83.83 / 93.56 / 65.26 / 83.63 / 72.12 / 24.78 / 29.88 / 10.01 / 6.61）全部来自产物或 `research/raw/carbon_crosscheck.json`，没有手工估算值。
- 全文保持「移动了中心情景的现值」与「几乎不贡献风险溢价」的既定措辞，未在第五期改写第一期结论。

### 刻意不改的段落

- 第一期结论段（0.296 / 0.662 / 25-of-30 与 >20pp 边界）——红线。
- 第二、三期结论段与第三期门槛数值——本期不触碰。
"""


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    if "## 七、第五期" in text:
        print("already applied")
        return 0
    TARGET.write_text(text.rstrip("\n") + "\n" + SECTION, encoding="utf-8")
    print("wording-check updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
