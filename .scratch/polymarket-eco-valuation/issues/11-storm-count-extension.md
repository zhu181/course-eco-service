# 风暴计数家族：采集器与首次评分

Type: task
Status: resolved
Blocked by: 04

## Question

把扩展案例 `hurricane_season_count` 家族的采集与分析链路做出来：家族成员识别、档位解析、结算真值交叉核对、以及按票 09 估计器的首次评分。

用户指示（2026-11-13）：**可以开始写风暴计数**；快照入库；不使用小时序列。

## Answer

### 1. 家族成员（实测，2026-11-13）

标签 `hurricanes` = **id 85**（`/tags` 全量爬取 3,000 条后确认；`climate-weather`=1474、`record-temperatures`=426、`climate-science`=103037 亦命中但非风暴计数）。该标签下 51 个事件，其中**季节计数阶梯仅 5 个**：

| event id | 标题 | 期 | 腿 | 结果 |
|---|---|---|---|---|
| 901913 | How many named storms during Atlantic Hurricane Season? | 2023 | 2 | `19+` / `21+` |
| 10558 | How many named storms during Atlantic Hurricane Season? | 2024 | 4 | `<16` / `16-20` / `21-25` / `>25` |
| 12656 | # of named storms during Atlantic Hurricane Season? | 2024 | 3 | `<11` / `11-14` / `>14` |
| 22443 | How many named storms during Atlantic Hurricane Season? | 2025 | 5 | `<12` / `12-15` / `16-19` / `20-23` / `>23` |
| 765230 | How many hurricanes will form during the Atlantic Hurricane Season in 2026? | 2026 | 4 | `0` / `1-3` / `4-6` / `7+`（**仍开放**） |

**明确排除**（标题相近但物理量不同，已在采集器正则中排除）：`When will the first hurricane form…`（时间量）、`Where will a hurricane make landfall…`（地点量）、`Atlantic Named Storms forecast for 2026?`（CSU 预报值，不是实际季节计数）。

### 2. 家族识别与解析的实现

- 采集器参数化：`python -m course_eco_service.pipeline.collect --family storm_count`（家族定义含标题正则、标签 id、`bucket_kind="count"`）；另有 `china_landfall` 家族已登记（`How many tropical cyclones will make landfall in China during 2026?`，6 腿，$243k）备用。
- 档位解析：`buckets.parse_bucket(label, kind="count")` 把 `<11` 读作 0–10、`>14` 读作 15+、`1-3` 读作 1–3，**保持相邻档互斥且无缝**；并新增 `covers_continuously()` 做**划分完备性检查**（`allowed_gap=1` 用于计数档、`0.05` 用于温度档；计数档允许下界为 0）。
- 面板：`panel.py` 现在按家族的 `bucket_kind` 解析并把期标签换成**年份**（温度档是月）；输出 `data/processed/storm_count_panel.csv` 与 `panel_summary.json`（含 `partition_failures`）。

### 3. 结算真值与官方计数交叉核对

- **结算真值**同样取「市场赢下的那一档」，无需外部历史数据。
- 官方计数取自 **NOAA/NHC 季节总结**（写入 `implied_counts.NOAA_SEASON_COUNTS`：2023=20、2024=18、2025=13）。
- 另用 **HURDAT2**（`hurdat2-1851-2025-092326.txt`）构建 1991–2020 常态期气候学基准，落盘 `data/reference/atlantic_season_counts.json`。**注意**：HURDAT2 逐风暴计数比 NHC 季节总结高 1–2 个（2020：31 vs 30；2022：16 vs 14；2018：16 vs 15），故**结算核对用 NHC 数字，气候学基准才用 HURDAT2**——这一差异已写进参考文件的 caveat。

### 4. 首次评分结果（票 09 的估计器，临结算前价格 → 乘性归一）

| 赛季 | 腿 | 划分完备 | 获胜档 | 隐含众数 | P(获胜档) | 腿价和 | 官方计数 | 官方落在获胜档 | 市场 Brier | 气候学 Brier |
|---|---|---|---|---|---|---|---|---|---|---|
| 2023 | 2 | ✗ | `19+` | `19+` | 0.996 | 1.002 | 20 | ✓ | 不评分（非划分） | — |
| 2024 (10558) | 4 | ✓ | `16-20` | `16-20` | 0.956 | 1.034 | 18 | ✓ | 0.0029 | 0.771 |
| 2024 (12656) | 3 | ✓ | `>14` | `>14` | 0.859 | 0.983 | 18 | ✓ | 0.0376 | 0.376 |
| 2025 | 5 | ✓ | `12-15` | `12-15` | 0.986 | 1.013 | 13 | ✓ | 0.0003 | 0.660 |

**汇总**：5 个事件中 4 个划分完备、**官方计数 4/4 全部落在市场获胜档内**（结算一致性成立）；3 个可评分阶梯的平均 P(获胜档) = **0.934**；平均腿价和 = **1.019**（overround 约 +1.9%，远低于温度阶梯的 −0.003，符合「年度、流动性集中」的特征）。2026 赛季仍开放，获胜档为空，仅作观察。

**实施细节（写进代码的自然副产品）**：开放事件里已结算的腿是**提前退出的腿**（如 2026 年首个飓风生成后 `0` 档即退市），它们在划分检查中保留、但不参与评分分子的归一——这是稳健的做法，否则会把退市腿当作「概率为 0 的档位」。

### 5. 结论与后续

- **扩展案例的数据链路已完整可跑**：采集 → 面板 → 划分检查 → 隐含分布 → 与官方计数交叉核对 → 气候学基准评分。
- 与主案例的方法**完全同构**（同一估计器、同一评分、同一真值口径），因此论文里可作为「同一方法在不同物理量家族上的可迁移性」证据。
- **样本量是硬限制**：仅 3 个可评分赛季，只能作**示例性迁移证据**，不能作统计推断；论文中必须明确标注（与票 06 的「扩展占位」定位一致）。
- `china_landfall` 家族已登记但未采集——若要做中国口径的地理扩展，这是最直接的入口（1 个开放事件、6 腿、$243k）。
