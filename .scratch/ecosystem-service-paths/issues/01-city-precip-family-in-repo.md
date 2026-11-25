# 城市降水族入库级采集与评分（路径 A）

Type: task
Status: open

## Question

把城市月降水阶梯从一次性脚本 `research/raw/precip_city_panel.py` 推进为仓库内可复跑的链路（采集 → 面板 → 划分检查 → 隐含分布 → 评分），口径与主案例对齐：

1. `precip_city_monthly` 是否新增为 `src/course_eco_service/pipeline/collect.py` 的一个 `Family`？标题规则需要覆盖 5 城（NYC、Seattle、London、Hong Kong、Seoul）、区分「月降水阶梯」与同城的其他物理量（如降雪、日最高温）合约，避免误采。
2. 档位解析：降水标签带 `"`（英寸）、`mm` 后缀、以及 `190mm+` 这种「数值+单位+加号」的写法，现有 `buckets.parse_bucket` 只认前缀式 `190+` 且不剥单位。需要扩写解析器，还是在降水族上单独写一个？两种做法对主案例（温度异常标签）的影响要评估。
3. 面板口径：合同时区。5 城的结算时刻都在 UTC 00:00（实测 2026-09/10/11 三个月的结算日为 2026-12-08 / 2027-01-08 / 2027-02-08），月度归集需按合约的**城市本地日历月**，不是 UTC 月。
4. 定价口径：结算日延后到下月 8 日的城市（2026-09/10/11），「临结算前价格」应取延后结算时刻之前，还是原月末时刻之前？两种口径都要记录，不能只留一个。
5. 真值侧：`truth_kind` 三态（exact / substituted / unresolved）如何进入 `data/processed/` 的产物 schema？主案例的产物由 `export/check.py` 做数字—产物一致性核对，新字段需同步。

## Notes

* 实测：51 阶梯 / 46 已结算 / 50 通过分区检查（唯一失败 Hong Kong 2026-04 非无缝）；NYC 11/11 真值命中、London 8/8；46 个已结算中 35 个 |overround| ≤ 0.15，中位 |overround| 0.0218；30 个有气候学基线的可评分阶梯全部市场胜。
* 排除项：Seattle 的 6 个冲突是口径替代（`truth_kind="substituted"`），Hong Kong / Seoul 真值未通（`unresolved`）。后两者的 Brier **不是**准确性证据，不得进入汇总表。
* 温度主案例的数字已冻结在 `data/processed/*_summary.json`，本次入库不得改动它们。

## Answer

（待填）
