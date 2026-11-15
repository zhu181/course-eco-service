"""Phase 5: add section 4.8 (robustness add-ons) to the paper.

Two add-ons so far: the oil index-mapping robustness check and the 2026-11-15
refresh replay. No published number changes.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DRAFT = REPO / "paper" / "draft.md"

SECTION = """### 4.8 第五期：两项稳健性补强（油价指数映射与公开数据刷新）

第二期的数值链是：月度油价序列 → 情景权重 → 政策档位 → $\\pi$ → 现值。链上有两个环节可以质疑：**情景权重依赖哪一条油价序列**，以及**已发布数字在公开接口刷新后是否仍然成立**。本节各做一次检验，两者都不改动任何已发布数字。

**（1）油价指数映射：切分点会动，价值水平不动。** 基准用 EIA RCLC1（CL 近月期货月度结算价，1983-04 至 2024-04）。把情景权重的定义序列换成同源公开的 **RWTC（WTI 现货月均）** 与 **RBRTE（Brent 现货月均）**，并用仓库自身的代码路径重算（三分位 → 权重 → 政策档位 → $\\pi$ → 现值，4000 次抽样、种子 20261114、快照 `data/raw/20261113T100627Z`）：

| 指数 | 覆盖 | low / mid 切分点（USD/bbl） | 情景权重 | E[π]（USD/tCO₂） | 平均现值（USD） | 相对第一期 | 市场/无市场 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RCLC1（CL 近月期货） | 1983-04–2024-04 | 24.70 / 57.53 | 0.3347 / 0.3327 / 0.3327 | 120.78 | 2.3281×10¹³ | 4.026 | 1.5064 |
| RWTC（WTI 现货） | 1986-01–2026-10 | 24.53 / 63.46 | 0.3347 / 0.3327 / 0.3327 | 120.78 | 2.3281×10¹³ | 4.026 | 1.5064 |
| RBRTE（Brent 现货） | 1987-05–2026-10 | 24.87 / 67.54 | 0.3333 / 0.3333 / 0.3333 | 120.48 | 2.3224×10¹³ | 4.016 | 1.5064 |

切分点明显不同（mid 档上沿从 57.53 升到 63.46 与 67.54 USD/bbl，+10.3% 与 +17.4%），但**情景权重几乎不变**（三档经验频率在任一序列上都 ≈ 1/3），因而 E[π] 的跨指数极差只有 **0.249%**（120.48–120.78），平均现值与相对第一期视角的比值差异同样在 0.25% 以内（4.016–4.026），市场/无市场之比恒为 **1.5064**。把序列截断到共同窗口（2024-04）后结果同样稳定（RWTC 120.79 / 4.0263；RBRTE 120.48 / 4.0160）。结论：**第二期的价值水平来自公开政策价格档位本身，而不是所选油价指数的切分点**；基准结果 E[π] = 120.78 USD/tCO₂ 与比值 4.026 不受油价指数选择的影响（脚本与逐键结果见 `research/oil-index-mapping-robustness.md`）。

**（2）公开数据刷新：逐位不变。** 用公开、免鉴权接口（`gamma-api` 事件元数据 + CLOB 公开行情端点 `prices-history`）于 2026-11-15 重新抓取温度族快照 `data/raw/20261115T095546Z`（31 个事件 / 181 条腿，与冻结快照同结构），在新快照上重跑整条链条并与已发布产物逐键比较：Brier 0.295878、气候臂 1.946929、概率臂 0.661906、25/30、NPV 5.7842×10¹²、市场/无市场 1.5064、E[π] 120.78、比值 4.026、门槛上限 3.7729×10⁻⁴、σ* 0.385 °C、f* 0.015 —— **全部逐位一致**，唯一的差异是产物里记录的快照路径。复核后已用 `git checkout` 还原已发布产物，新快照只作为可复现性证据入库。因此 §4.7 的前提条件「合约结构不变」在 2026-11-15 仍然成立（详见 `research/refresh-2026-11-15.md`）。

"""


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")
    if "### 4.8 第五期" in text:
        print("already applied")
        return 0
    anchor = "\n---\n\n## 5. 讨论\n"
    if anchor not in text:
        raise SystemExit("section 5 anchor not found")
    text = text.replace(anchor, "\n" + SECTION + "---\n\n## 5. 讨论\n", 1)
    DRAFT.write_text(text, encoding="utf-8")
    print("section 4.8 inserted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
