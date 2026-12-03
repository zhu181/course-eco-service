# 路径 G（空气质量阶梯）：入管线，还是只作服务侧接口的样板

Type: task
Status: resolved
Resolved: 2026-12-01（路线二）。闸门进包内；G 只作方法学对照（论文 §4.6.3）；AirNow 已入 data/raw 快照体系（2026-12-02 更新，见文末）。

补充（2026-12-02，票 15 遗留项）：**AirNow 档案已入 `data/raw/` 冻结快照体系**。新增 `airnow_daily` 快照类型：
`data/raw/20261202T110108Z_airnow/`，逐日一份原始字节 `<YYYYMMDD>_daily_data_v2.dat`（2026-07-14…28，共 15 文件）
+ `manifest.json`（family/URL 模板/覆盖日期/每文件 SHA-256 与记录数/区域县表/AQI 列号与区域最大口径）。
包内读取入口 `src/course_eco_service/pipeline/snapshot.py`（`latest_airnow_daily` / `airnow_daily_path` /
`read_airnow_daily` / `region_max`）。`research/raw/aqi_gross_value.py` 加 `--snapshot`，优先读登记快照、
找不到才回退 `research/_cache/aqi_daily/`。**验收数字**：`--snapshot data/raw/20261202T110108Z_airnow` 复现
路径 G 合计 **USD 63,487,258,188.52**（NYC 9,827,045,678.81 / Chicago 46,414,125,160.84 /
Columbus 1,311,272,565.22 / Philadelphia 5,934,814,783.65），四个城值逐项与原一致；
`scripts/checksums.py --check` OK（清单 77 → 90 行）；`check_all.py`、`regress.py --check`、
`export.check` 全部 OK。上文第 3 条「AirNow 不进 data/raw」自本轮起作废。

## Question

第三轮扫描（`research/raw/eco_service_family_scan.json`，检索词含 AQI / air quality / PM2.5 / smog / ozone）找到四个「PM2.5 日 AQI 何时跌破 100」的嵌套日期阶梯（NYC / Chicago / Columbus / Philadelphia，合计成交 $95,330.54），实测结果见 §17：

* **结算真值 4/4 可复现**：AirNow 观测档案 `https://files.airnowtech.org/airnow/<年>/<YYYYMMDD>/daily_data_v2.dat` 逐日重建区域最大 AQI，得到消散日期 NYC 07-19 / Chicago 07-21 / Columbus 07-18 / Philadelphia 07-19，与市场结算一致，且对区域成员定义（core / extended 两套县集合）不敏感；
* **没有事件前读法**：16 条腿的首笔成交全部在 2026-07-18T00:00:0x（烟雾已持续两天，Chicago 峰值 511 在 7/16）；
* **价格不构成分布**：嵌套单调性在 16 个（城市 × 读法）组合里有 9 个被违反（NYC d4 = 0.973/0.989/0.977，Columbus d2 = 0.750/0.440/0.830/0.555）；
* **没有可用基准**：2019–2025 年 6–8 月档案里 NYC 8 段、Chicago 13 段、Columbus 5 段、Philadelphia 4 段烟雾事件，没有一段在 7 月 17 日仍在持续（Columbus 仅 2023-07-17 一段）→ 条件类比池 0/0/0/1；无条件气候学退化为 p_by ≡ 1。

需要决断：

1. **要不要进包内族模块**（如 `src/course_eco_service/pipeline/aqi_family.py` + `data/processed/aqi_family_*`）？按票 02 的边界（灾害族只进市场侧、真值侧暂留 `research/`），本族的价格不自洽、无基准，**建议不进包内**，但这需要显式记录理由，否则下一个会话会重新提议入包。
2. **要不要把「嵌套单调性」写成第三类价格闸门**？现在的 `coherence()` 只实现划分检验 |Σp−1| ≤ 0.15（互斥档用）；嵌套阶梯（日期腿、条件 Yes/No）需要的是 p_by 非降 + 腿间可加性（p_by(d_i) − p_by(d_{i−1}) ≥ 0）。本族 9/16 违反 → 若闸门成立，这一族直接出局，不用人工判断。
3. **AirNow 档案要不要进 `data/raw/` 冻结快照体系**？它不是 CLOB 数据，与现有 `data/raw/<stamp>/` 的结构不同。若将来要进，需要新的快照类型 + `scripts/checksums.py` 的清单规则（票 12 同一类问题）。
4. **路径 G 的定位写在哪**：它是**服务侧接口最干净、市场侧最弱**的族（合约时间轴 = 服务流时间轴：消散时点 → 每日避免健康损害的贴现和）。要不要把它写成论文里的「接口样板」（展示乘接该长什么样），还是只留在 `research/`？
5. **类比池锚点窗口的敏感性**：现在的锚点固定在 7 月 17 日（类比池 0/0/0/1）。放宽到 ±3 天会带来更多类比，但引入选择自由度（锚点宽度是事后选的）。要不要做这个敏感性，还是干脆记录「本族无可用基准」并停在这里？

## Notes

* 与票 04（价格自洽闸门）的关系：本族是「嵌套结构不能用划分检验」的第一个实例 → 闸门实现要按结构族分派，不能一个 `coherence()` 打天下。
* 与票 11（服务侧桥接缺口）的关系：路径 G 的乘接是**对日期求和**而不是标量相乘，与路径 A 的乘接形式不同；若要写进论文，需要统一定义两种乘接的关系（单期标量 vs 贴现和）。
* 被排除的数据源（已实测，写进文档避免重复探查）：Open-Meteo 空气质量 API（CAMS 再分析）2026-07-14…28 的 `us_aqi` 与 AirNow 观测系统性错位，四个城市里三个的消散日晚一天 → 只能当粗略指标；AirNow 档案 2018 及更早 404。
* 样本量：一次事件、四个城市 → 按 §9 只做描述性对照，不报 p 值。

## Answer

1. **不进包内**：不建 `pipeline/aqi_family.py`、不建 `data/processed/aqi_family_*`。理由须写明：真值 4/4 可复核，但 ① 16 条腿首笔成交全在烟雾已持续之后（无事件前读法）、② 嵌套单调性 9/16 被违反（价格不构成分布）、③ 条件类比池 0/0/0/1（无基准、无校准陈述）——是**结构性失败**，不是这一次失败。
2. **嵌套单调性闸门**作为第三类价格闸门（p_by 非降 + 腿间可加），deferred 到路线二 PR。
3. AirNow 档案**不进** `data/raw/` 冻结快照系统（类型不同；若将来要进需新快照类型 + 校验清单规则），deferred。
4. 定位：**仅作方法学对照**（标量乘接 vs 对日期求和），不作成交市场证据；deferred 到路线二 PR。
5. 类比池锚点窗口 ±3 天敏感性 —— 记「无可用基线」并停止，deferred。

**PR #2 冻结**：本轮结束后不再向 PR #2 加新路径；路线一/二/三各自独立 PR，路径 J 的包内落地另开 PR #3。 本票的实施全部随路线二（独立 PR）。

## Implementation（2026-12-01，路线二）

1. **嵌套单调性闸门已进包内**：`src/course_eco_service/pipeline/coherence.py` 新增 `nested_coherence()` / `nested_sensitivity()` / `NestedCoherence`，默认 `DEFAULT_NESTED_TOLERANCE = 0.0`，敏感性括号 `(0.0, 0.01, 0.05)`；容差依据写在 docstring 与研究报告 §26.1（严格 0.0 复现已发布 9/16；tick 噪声 0.001–0.01 解释不了 −0.310 的结构缺口；划分闸的 0.15 语义不同不可继承）。
2. **研究侧复算**：`research/raw/aqi_nested_gate_replay.py` → `research/raw/aqi_nested_gate_replay/summary.json`，16 组合违反数 9/4/1，与缓存 legs.csv 对照 mismatches = 0，违反清单逐条一致。
3. **AirNow 不进 `data/raw/`**：留在 git-ignored `research/_cache/aqi_daily/`；非 CLOB 数据、冻结体系无对应快照类型（理由记录于研究报告 §26.2）。
4. **正文定位已落地**：`paper/draft.md` 新增 §4.6.3「三种乘接形式与接口可测性：一个失败样板」——路径 G 作为「接口形式对而输入全缺」的失败样板。
5. **±3 天锚点敏感性已做**：`research/raw/aqi_gross_value.py` 中锚点 7/14、7/17、7/20 的条件类比池分别 NYC 0/0/1、Chicago 1/0/0、Columbus 0/1/0、Philadelphia 0/0/1 → 「无可用基准」不是锚点宽度的伪影。

**遗留**：§17.2 的 Chicago 暴露天数（6）与本轮复算（5）不一致，已记录未改正文（发布数字红线），建议今次触及 §17 时复核。

**PR #2 冻结**：本票实施在路线二独立 PR。

## 补充（2026-12-03）：遗留在「人口加权偏差量化」上的终态

2026-12-02 的「区域最大 AQI 代理偏差只保留方向声明、不投入量化」在本轮改判为**已量化、已终态**（不是改口径）：

* 产物：`research/raw/aqi_proxy_bias/summary.json` + `replay.py` + `README.md`（标准库 only，两次运行逐字节一致；15/15 城市日的站点最大 AQI 复现毛值用的区域最大 AQI）；
* 成文：`research/ecosystem-service-contract-paths.md` §29「区域最大 AQI 代理的偏差：方向与量级」；
* 量级：浓度口径下区域最大相对站点加权平均的因子为 **1.10–1.45（事件合并 1.31，AQI 口径只有 1.17）**；把已发布毛值按浓度逐日线性缩放得到 **43.6–44.6 十亿美元（约 0.69 倍）** 的**区间估计**。这不是新的毛值，也不是服务流现值；
* 为什么仍不能当新口径：无人口栅格、无站点暴露权重（质心不是人口中心）、一次事件 15 个城市日（只作描述性对照）；且毛值 ≠ 服务流现值的终止条件不变。

因此本票的「遗留在人口加权偏差量化」一项转为终态；路径 G 的失败判定（§17.4 三个否决点）与「仅作方法学对照」的定位（§26）不受影响。仍然开放的遗留只有 §17.2 的 Chicago 暴露天数记录（已由 §26.7 第 2 条裁决为 5 天，正文表已改）。
