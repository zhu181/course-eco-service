# 路径 J（城市日最高温阶梯）：入库边界、服务侧逐日流量接口写到什么程度

Type: task
Status: resolved

## Question

第五轮枚举出本仓库规模最大的可用阶梯面板（§20）：2026-06-01 → 2026-11-24，10 城 × 每日一条 11 腿互斥划分阶梯，共 1762 个事件 / 19,368 条腿 / 成交 $116,326,147。主窗口（2026-11-10 → 11-24，150 事件）真值 150/150 命中、两种读法自洽 146/150 与 147/150、market Brier 0.591 / 0.574 对气候学 1.166、胜 132/150 与 133/150。

需要决断：

1. **入库边界**：路径 J 是否像降水族与地震族那样进 `src/course_eco_service/pipeline/`（新增 `temp_daily_family.py` + `collect.py` 的 Family + `reproduce.py` 开关），并采集成冻结快照？若要，快照粒度怎么定 —— 1762 个事件 × 11 条腿的成交历史体积不小（本轮枚举产物 18 MB，gzip 后 2.2 MB），是否只收目标窗口（如 2026-11 起）？
2. **真值侧放哪**：高温族的真值必须用合同同源产品（美国：IEM ASOS 例行整点观测 `report_type=3`；欧洲：AviationWeather 例行 METAR），而 `ACIS maxt` 是**粒度不同**的替代品（§20.3）。按票 02 的决定「真值侧暂留 `research/`」，高温族的真值抓取（IEM 有 429 限流）是否也留在 `research/raw/`，还是把「口径 id」（`report_type=3`、区域产品 `Xthr`、METAR 窗口参数）登记进 `data/reference/` 并把取数搬进包内？
3. **服务侧写到哪一步**：高温的生态服务含义是逐日健康损害流量 → 服务侧乘接在结构上闭合（不涉及资产存量，绕开路径 A 的终止条件）。但它需要两个仓库外的量：剂量反应系数与人群暴露量。要写到「接口定义 + 单城示范（用市场隐含分布算逐日超额暴露概率）」这一层，还是要给出完整的服务流现值？后者等于引入外部单价，必须记来源与版本。
4. **是否进论文正文**：路径 J 是第一条「服务侧乘接结构闭合」的市场案例，若进正文，需要一句明确的限定：读法是 nowcast（`day_open` 已经是当日开盘前的诚实读法），且市场优势相对气候学只是中等（132/150）。要不要把它作为正文小节，还是留作 `research/` 证据？

## Notes

* 结构上这是本仓库**最干净**的一族：11 腿互斥划分 → 直接用既有划分检验闸门；不需要路径 G 的嵌套单调性，也不像路径 A 的月降水那样有跨月口径问题。
* 服务侧与路径 A 的区别要说清楚：路径 A 的终止条件是「毛避免损失买不买得起实物资产」（§2.5.1），路径 J 只涉及逐日流量的贴现和，因此**不受该终止条件约束**；但它受另一个约束：暴露量口径（城市单点最高温 vs 人口加权暴露）会高估损害，代理偏差方向已知、量级未量化。
* 观测粒度是本族的主要陷阱（§21.2）：合同结算用例行整点观测，ACIS `maxt` 高 1 °F，2 °F 档宽下约四分之一样本翻档。若要复用路径 A/C 的做法，必须在真值侧显式固定粒度。
* IEM 端点会 429 限流；巴黎/首尔的 METAR 窗口必须覆盖整个当地日（`date=<次日>T02:00Z&hours=30`），否则漏掉午后峰值。
* 2026 年 12 月起的阶梯仍在开放（事件按日滚动创建），可作为滚动监控的天然面板。

## Answer

（2026-11-26，票 19；配套实测见票 21）

**1. 入库边界：进。** 路径 J 现在是包内第三族，与降水族、地震族同形：

* `src/course_eco_service/pipeline/temp_daily_family.py`（新）—— 读快照 + 外部真值表 → 与既有族同形状的摘要（族计数、按读法的自洽率、两种 Brier、truth hits / conflicts），读法 `--reading` 是必需输入；
* `src/course_eco_service/pipeline/collect.py` —— 新增 `SlugPanelFamily` 与 `temp_daily_high` Family，slug 模板扫描 + 事件 id 去重 + `--resume-from` 增量（发现机制与理由见票 21 第 5 点与代码注释）；
* `src/course_eco_service/reproduce.py` —— 新增 `--with-temp-daily-family`，**默认关闭**，与 `--with-precip-family` / `--with-earthquake-family` 一致；
* `src/course_eco_service/pipeline/contract_time.py` —— 新增 10 个路径 J 城市的时区与 `local_day_start_utc`（当地日界），既有城市行为不变；
* `src/course_eco_service/pipeline/buckets.py` —— 新增 `parse_temperature_band`（2 °F 档 / 1 °C 档 / 负值 / 单位剥离），`parse_bucket` 一字未动。

快照粒度：**三个结算窗口（290 事件 / 3190 腿）**，不收全量 1762 —— 实测全量投影体仍有 60 MB 量级，而三窗口已覆盖「族级结算复现 210/210」与「150 事件面板」两处验收证据，且采集器支持按日滚动增量。冻结快照落在 `data/raw/20261126T130920Z/`（events.json 11.73 MB + histories.json 294 KB），已重算 `data/reference/CHECKSUMS.sha256`（新增 3 行，其余 66 行不变）。

**2. 真值侧放哪：留在 `research/`（票 02 不变），包内只以 `--truth` / `--climatology` CSV 接入。** IEM / AviationWeather 的抓取逻辑**没有**搬进包内：合同同源产品的抓取有 IEM 429 限流、有缓存与产品级口径（`report_type=3` 例行 / `report_type=4` 含 special / 合同判 SPECI 看报文文本首部），它属于口径纪律的一部分，而口径纪律本身还没定清单与口径 id 的登记位置（票 20）。本次只在研究侧新增 `research/raw/heat_daily_family_tables.py`：把三个窗口的既有研究产物合并成包内可读的真值表与气候学表（`research/raw/heat_daily_family/truth_table.csv` 290 行、`climatology_table.csv` 290 行，九月基线按同一套 ACIS `maxt` / ERA5 口径补齐以保证三族可比）。**口径 id 登记（`data/reference/resolution_sources.json`）本次不做**，留在票 20。

**3. 服务侧写到哪一步：本票不写服务侧。** 服务侧乘接（剂量反应系数 × 人群暴露 × 逐日超额暴露概率）需要两个仓库外的量，且与路径 A 的终止条件差异、以及暴露量口径偏差（城市单点最高温 vs 人口加权暴露）都还需要人工决断；这类分歧按分工停在票 18/22，不在本票自行扩大范围。本票只保证包内**给出了逐日超额暴露概率所需的输入**：按读法自洽的市场隐含分布（`day_open` 是当日开盘前的诚实 nowcast 读法）与同源的外部真值表。

**4. 是否进论文正文：不进。** 新族数字按票 02 不进论文正文、不进 `data/processed/` 的 checksums 清单；本族数字的正文采用（含 nowcast 读法与「优势相对气候学只是中等」的限定句）等票 18/22 的路线决断。

**验收证据**（`data/processed/temp_daily_family_summary.json`，快照 `data/raw/20261126T130920Z/`，读法 day_open + end_date）：契约 290 / 已结算 290 / 划分通过 290 / 真值命中 290 / 真值冲突 0；族计数 wu 70、ts 70、aw 150，族级结算复现 **wu 70/70、ts 70/70、aw 150/150**；aw 族 150 事件面板自洽 146/150 与 147/150，market Brier **0.5910487525430259 / 0.5741838063349481**，truth Brier 同值，气候学 1.1663752732367267 / 1.1682878963044874，胜 132/150 与 133/150 —— 与研究侧 `research/raw/heat_daily_sample/window_1110_1124/summary.json` 逐位一致。主案例冻结回归：改动前后 `reproduce.py` 默认路径 58 个产物全部一致（`data/processed/implied_scores.csv` 32 行逐位一致，即 31/31 行）。
