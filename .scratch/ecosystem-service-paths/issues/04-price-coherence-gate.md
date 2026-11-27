# 把「价格自洽闸门」写成估计器的一等公民

Type: task
Status: resolved

## Question

本轮实测暴露出一个此前不存在的准入维度：**结算真值可复现 ≠ 价格含信息量**。干旱族 36/36 真值命中，但 36 个事件里只有 3 个价格集合自洽（|Σp − 1| ≤ 0.15），中位事件成交 $335，中位有挂单簿的腿只有 1 条。若不先过闸门就计算 Brier，得到的是伪像（干旱族若不设闸门，market Brier 0.0148 vs climatology 0.3210 看起来极其漂亮，但那是 2 个可评分事件、其余事件的价格集合根本不是分布）。

请把闸门写成仓库里的一等概念，而不是一次性脚本里的技巧：

1. 估计器层：新增一个明确的「价格集合自洽性」判定（|Σp − 1| ≤ 0.15），并规定**未过闸门的合约不得进入 Brier / log score 统计**，只进入诊断表。
2. 诊断层：每个合约族要产出「自洽合约数 / 已结算合约数」与「有簿腿数中位」两个指标，作为族的准入证据；这两项应写进 `research/market-strength-ranking.md` §6 的阈值表（现表只有量类门槛）。
3. 论文层：把它写成方法学主张而不是清洗技巧——「薄簿上的最后成交价拼图不是分布」，并与 `GLOSSARY.md` 的 **Risk premium in prices**、**Identifiability of WTP** 挂钩。
4. 是否要把闸门阈值 0.15 与 `research/market-strength-ranking.md` §6 的既有阈值放在一起做敏感性检查（0.05 / 0.15 / 0.30）？主案例温度阶梯 `data/processed/implied_scores.csv` 共 31 行（30 个已结算月有 Brier），raw_price_sum 区间是 0.918–1.1145，阈值取到 0.15 时全部自洽，所以主案例结论不受影响——需要把这个稳健性检查显式做出来，而不是假设。

## Notes

* 实测证据：`research/raw/drought_market_diagnostics_summary.json`（36 事件 / 3 自洽 / mean price sum 2.3335 / median legs with book 1）、`research/raw/drought_market_scores_summary.json`（不设闸门时 market Brier 0.1214 vs climatology 0.1709，market_beats_climatology 31 —— 这个漂亮数字来自 34 个可评分事件，其中大部分价格集合不自洽，必须弃用）、`research/raw/precip_city_panel_scores.csv`（46 已结算中 35 个 ≤0.15）。
* 温度主案例（`data/processed/implied_scores.csv`，31 行）不受影响，但必须显式验证而不是假设。

## Answer

闸门已写成仓库里的一等概念（`research/raw/price_coherence.py` + `research/raw/price_coherence_sensitivity.py`），并对五族做了阈值敏感性检查。**主案例结论不受影响**（显式验证，非假设）。

### 1. 估计器层：单一实现

`research/raw/price_coherence.py`：

- `coherence(prices, tolerance=0.15) -> Coherence`（含 price_sum / deviation / coherent / n_legs / legs_with_book / volume）；
- `coherence_from_sum(total, ...)`（只有腿价和时用；温度主案例的 `raw_price_sum` 就属这种）；
- `admits(verdict) -> bool`——**未过闸门的合约不得进入 Brier / log score**，只进诊断表；
- `family_summary(verdicts, thresholds)`——产出族级准入证据：自洽合约数 / 已结算合约数、中位偏差、最大偏差、中位有簿腿数、中位事件成交。

工作阈值 `DEFAULT_TOLERANCE = 0.15`，与 `SENSITIVITY_THRESHOLDS = (0.05, 0.15, 0.30)` 一起参数化。缺腿不当作 0 价（缺口本身就不是分布）。

### 2. 诊断层：五族阈值敏感性

`research/raw/price_coherence_sensitivity.py` → `price_coherence_sensitivity.csv`（145 个合约）+ `_summary.json`：

| 族 | 合约数 | 自洽@0.05 | @0.15 | @0.3 | 中位&#124;偏差&#124; | 最大偏差 | 中位有簿腿数 | 中位事件成交 |
|---|---|---|---|---|---|---|---|---|
| 温度主案例 | 31 | 24 | **31** | 31 | 0.0120 | 0.1145 | 未测 | 未测 |
| 城市月降水 | 46 | 30 | **35** | 41 | 0.0218 | 0.3920 | 未测 | $38,657 |
| 干旱（D4 + 作物） | 36 | 3 | **3** | 3 | 1.5850 | 2.3100 | 1 | $333 |
| 地震周计数 | 26 | 14 | **24** | 24 | 0.0423 | 0.5910 | 1 | $23,339 |
| 水位（湖/库/河） | 6 | 6 | **6** | 6 | 0.0000 | 0.0185 | 未测 | 未测 |

**主案例检查（显式）**：`data/processed/implied_scores.csv` 31 行，最大偏差 **0.1145 < 0.15** → **31/31 自洽**，0.30 下同样 31/31 → 已发表数字不依赖闸门。

**干旱族**：偏差中位 **1.585**、最大 **2.31**，三个阈值都只有 3 个合约通过 → 任何阈值都救不回来，只能当数据源。

**地震族**：0.15→0.30 不再增加通过数（均为 24），说明两个未通过者的偏差 > 0.30；0.05→0.15 会掉 10 个 → **0.15 不是敏感点，0.05 才是**。

**「有簿腿数中位」的口径限制**：这是**当前快照**口径（与干旱诊断同一惯例），反映「这个阶梯今天还挂不挂得起来」，不是结算时点的簿深；已结算阶梯今天往往已停挂，因此该指标只能作为**流动性上限的代理**，不能当历史簿深读。温度与降水族本轮未测（产物里没有腿的 token id），已列入待办。

### 3. 论文层：写成方法学主张

已在 `research/market-strength-ranking.md` §6 补入两条准入条件（并附五族实测表）：

6. **价格自洽闸门**：|Σp − 1| ≤ 0.15；未过闸门的合约不进 Brier / log score。
7. **有簿腿深度**：族必须报告中位有簿腿数与中位事件成交。

主张的写法：**「薄簿上的最后成交价拼图不是分布」**——它与 `GLOSSARY.md` 的 **Risk premium in prices**（价差里含风险溢价，不等于概率）与 **Identifiability of WTP**（概率不是货币边际效用）挂钩：干旱族在不过闸门时给出 market Brier 0.0148 vs climatology 0.3210 的“漂亮”数字，但那是 2 个可评分事件 + 34 个价格集合不自洽的合约拼出来的，**不能当成证据**。

### 4. 遗留

* 温度与降水族的有簿腿数未测（需按事件 slug 重新抓 gamma 快照；降水产物缺 slug 字段，需回补）。
* 阈值的**外部**合理性（0.15 与 0.05/0.30 的对比）在论文里应给出理由：0.15 ≈ 半个最小报价单位（0.01）的 15 倍，且对主案例 31/31 无感。
