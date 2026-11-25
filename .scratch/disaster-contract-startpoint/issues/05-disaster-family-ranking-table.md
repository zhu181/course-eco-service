# 灾害族普查落表，并按 2026-11-12 阈值逐族复核

Type: task
Status: open

## Question

把 2026-11-25 的普查固化成仓库可引用的族表，并补齐 `research/market-strength-ranking.md` §6 的可证伪门槛复核（当前只做路线筛选，未逐族复核）：

1. 生成 `research/disaster-family-ranking-20261125.md`：族 → 事件/腿/成交/未平腿/中位价差/结算源/年份跨度/历史深度（对照 `research/market-strength-ranking.md` 的 MLSS 表结构）。
2. 逐族复核门槛：累计成交 ≥ USD 1,000,000；同一主结算源 ≥ 6 腿；前 20 高成交腿的中位日历史跨度 ≥ 90 天；面板跨度 ≥ 24 个月（年频族 ≥ 3 个周期）；未平腿中位价差 ≤ 0.03。
3. 记录两处口径警告：`weather` 标签 `closed=true` 仍被 2,000 事件分页截断（族量为下界）；2026-11-12 与 2026-11-25 的族边界不同（本次含地震/火山/台风标签），引用必须带日期。
4. 补一条：**计数阶梯的 overround 与温度阶梯不可直接比较**（实测：计数 1.019，温度 −0.003），需说明楔子处理统一方式。

## Notes

* `research/raw/disaster_census_20261125.json` 是原始证据；本票产出的是可引用的族表（Markdown）。
* 门槛口径沿用 `research/market-strength-ranking.md` §6，不新造标准。

## Answer

（待填）
