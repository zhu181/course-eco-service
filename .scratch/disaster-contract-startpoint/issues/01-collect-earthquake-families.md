# 采集地震契约族（周计数阶梯 + 年度震级强度阶梯）

Type: task
Status: open

## Question

把 2026-11-25 实测发现的两个地震族接入仓库现有链路（采集 → 面板 → 划分检查 → 隐含分布 → 评分）：

1. `How many M+ earthquakes worldwide <week> - <week>?`（周频，negRisk，7–9 档，结算源 USGS）。实测 26 个周窗口（2026-03-16 → 2026-11-29）× 2 个阈值（M5.5+、M6.5+）。
2. `Highest earthquake magnitude in 2026?`（年度，negRisk，7 档连续：7.9 or below / 8.0–8.1 / … / 9.0 or above，结算源 USGS，未平）。

具体问题：

* 采集器是否新增 `earthquake_count` / `earthquake_peak` 两个 family（`collect.py` 的 `Family` 定义 + 标题正则与排除规则）？
* 计数档的 `bucket_kind` 复用现有 `"count"`，但地震周档含 `≤6`、`7`、`more than 13` 这类写法，与大西洋计数档的 `<11`/`19+` 写法不同——`buckets.parse_bucket` 是否要扩写？
* 划分完备性检查：`≤6` 作为下界档是否满足 `covers_continuously(allowed_gap=1)` 的计数档规则？
* 结算真值：USGS `fdsnws/event/1/count` 可按时间窗与震级阈值重放；需确定「周窗口」的时区与边界（M5.5+/M6.5+ 各一条规则），并落一份 `data/reference/` 缓存。

## Notes

* 实测样本：`How many 6.5 or above earthquakes worldwide November 23 - November 29?` 7 档、成交 24,135 USD、未平、bid/ask 0.005–0.057。
* 未查项：周阶梯是否有退市腿；开盘历史仅约 5 天（临结算前价格是否可用需与主案例口径对齐）。

## Answer

（待填）
