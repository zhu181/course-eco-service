# 把「价格自洽闸门」写成估计器的一等公民

Type: task
Status: open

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

（待填）
