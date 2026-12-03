# 1762 个日阶梯的冻结快照与包内族模块

Type: task
Status: resolved

## Question

路径 J 的全量枚举结果（§20.1）有 1762 个事件 / 19,368 条腿 / $116,326,147，而目前仓库里只有两个 15 日窗口的重放产物（150 + 30 事件）。若路径 J 要进包内（票 19），需要先决断快照与模块的具体形态：

1. **快照范围**：收全部 1762 个事件（2026-06-01 → 2026-11-24），还是只收目标窗口（如 2026-11 起）？全量的价格历史体积多大 —— 需要一次实测（枚举产物 `research/raw/heat_daily_family/events.json` 18 MB / gzip 2.2 MB，但那是 gamma 元数据；CLOB 成交历史才是重头）。
2. **腿历史粒度**：每条腿的成交历史要全量（`fidelity=1440` 日频、interval=max）还是截断到结算前 N 天？11 腿 × 1762 事件 × 日频点 ≈ 19,000 条序列，量级与两个已有快照（降水 364 腿 2.2 MB、地震 224 腿 1.3 MB）相比约 50 倍 → 是否需要采样（每小时）而不是日频？
3. **读法参数化**：本族有两个读法（当地开盘 / 观测日中午），读法参数应作为包内估计器的必需输入（像 `contract_time.py` 那样提供 `city_offset_hours` 与本地日界），还是研究脚本自留？美国 2 °F 档与欧洲 1 °C 档的档位解析需要一个统一的「温度带解析器」（与 `buckets.parse_measure_bucket` 并列）。
4. **气候学基线归属**：美国城市用 ACIS `maxt`（1991–2025 日极值）与合同口径**粒度不同**（§21.2）→ 若基线仍用 ACIS，比较对象与市场口径不一致（会低估或高估市场技能）；是否把 IEM 例行观测回溯成 1991–2025 的气候学基线？欧洲城市的 Open-Meteo ERA5 再分析基线与 METAR 口径的差异同样要说明。
5. **采集脚本归属**：`heat_daily_family_enumerate.py` 是纯研究脚本（slug 枚举 + gamma 抓取），包内 `collect.py` 的 Family 需要一个稳定的事件发现机制 —— 标签？slug 前缀？两者都要？`collect.py` 现有 Family 的标题正则模式能否直接承载「日阶梯」这个族？

## Notes

* 现有两个包的族（降水 51 事件、地震 28 事件）都是「一次成族」的族；路径 J 是「每天长出一条」的面板族 → 采集机制与快照管理方式都不同（增量、去重、按日滚动）。这与 `research/raw/heat_daily_family_enumerate.py` 的枚举方式（扫 1770 个 slug）差距很大。
* 结算口径的差异会影响真值抓取成本：美国 8 城 × IEM（限流 + 退避）、巴黎/首尔 × AviationWeather METAR（需次日 + 30 小时窗口）。若要做多年气候学基线（30 年 × 365 天 × 8 城），请求量约 87,600 次 → 必须靠缓存与批量端点，IEM 的 `asos.py` 支持多年批量但响应体积大。
* 滚动面板有个副产品优势：事件按日创建，天然提供「一个有信息量的 nowcast 读法」的滚动样本 → 可以检验 §19.4 的口径纪律（「有信息读法都是 nowcast」）在日频面板上是否仍然成立。

## Answer

（2026-11-26，票 21；实测在 `.scratch/probe_*.py` 与冻结快照 `data/raw/20261126T130920Z/`）

**1. 快照范围：收三个结算窗口，不收全量 1762。** 实测推翻了这张票的前提 —— **重头不是 CLOB 成交历史，而是 Gamma 元数据**：

| 口径 | 实测 | 全季 1762 事件外推 |
|---|---|---|
| CLOB 日频历史（`fidelity=1440`, `interval=max`） | 92 B/腿，3190 腿 = 294 KB | 19,368 腿 ≈ **1.78 MB** |
| Gamma 原始事件体（逐条实测 16 个事件，三族各若干） | 45,650–89,922 B/事件 | ≈ **110–160 MB** |
| Gamma 原始事件体（**整月实测**：2026-06 全月 292 事件） | **52,511 B/事件**，合计 15,333,172 B = 14.62 MB | ≈ **92.5 MB**（以整月均值为准） |
| 投影后事件体（去掉逐腿复制的 `description`/`image`/`icon`） | **38,640 B/事件**，合计 11,282,976 B = 10.76 MB（占原始体 **73.6%**，即省 **26.4%**） | ≈ **68.1 MB**（以整月均值为准） |

**订正**：先前写的「逐腿复制的合同正文占原始载荷 83%」来自研究侧的白名单投影探针（只保留分析层读取的字段），不是采集器实际采用的投影。采集器的投影只去掉逐腿的 `description`/`image`/`icon`（事件级正文保留），**整月 292 个真实事件实测省 26.4%**（52,511 → 38,640 B/事件）；白名单投影虽能省约 83%，但会丢掉分析层尚未用到、后续可能需要的元数据（`series`、`tags`、`liquidity`、`umaResolutionStatus`、`conditionId` 等），故不采用。

整月实测（`.scratch/probe_month/20261126T145456Z/`，10 城 × 2026-06-01→06-30，300 次 slug 查询）：292 事件 / 3212 腿 —— 300 次查询命中 292 个事件，缺的 8 个正是 **2026-06-18**（美国 8 城当天没有阶梯，巴黎/首尔 30 天齐备），说明 slug 扫描的命中率与「一城一日一条」的假设一致。

逐腿重复的合同正文（每腿一份 2,952–4,583 B 的 `description`）是原始载荷里最大的一块冗余。冻结快照因此取**投影体**：事件级 `description` 保留，逐腿副本去掉，分析层读取的字段一个不少（`groupItemTitle`、`outcomePrices`、`clobTokenIds`、`id`、`endDate`、`closed`、`umaResolutionStatus` 等）。冻结快照 = 三个结算窗口（wu 2026-07-20→07-26、ts 2026-09-15→09-21、aw 2026-11-10→11-24）= **290 事件 / 3190 腿 / 11.73 MB events.json + 294 KB histories.json**。全量 1762 未收的理由：投影后仍有 68 MB 量级（整月实测外推），而三窗口已经覆盖「族级结算复现 210/210」与「150 事件面板」两处验收证据；采集器支持按日滚动增量（`--window`、`--resume-from`），面板以后可以逐日追加，不必一次收全。

**增量与去重的实测**（`.scratch/probe_resume2/`）：第一轮 `--window 2026-06-01:2026-06-02 --cities atlanta,chicago` → 4 次查询、4 个事件、44 条腿历史；第二轮 `--window 2026-06-01:2026-06-04 --resume-from <上一轮目录>` → **只查 4 次、跳过 4 次**（manifest 的 `sweep` 字段：`slug_lookups` / `slug_lookups_skipped`），快照写的是**并集**：8 个事件 / 88 条腿 / 88 条历史（其中 4 事件 + 44 条历史由上一轮带入），slug 与事件 id 均无重复。也就是说：增量扫描既不重下旧阶梯，快照又始终自洽，分析层只读一个目录。

**2. 腿历史粒度：日频（`fidelity=1440`, `interval=max`），不采样、不截断。** 实测：每腿 92 B、全窗口 3190 腿无一条空腿；小时频在**已结算的旧市场上返回空序列**（2026-06~10 的市场），只在最近几天的事件上有点，因此小时频无法承担全季快照；「截断到结算前 N 天」对体积无益 —— 日频序列本来就只跨最后 2–3 天（每腿 2–3 个点），客户端裁剪到 7 天/3 天字节数不变，裁剪到 1 天只省 250 B/腿却会切掉结算印价。补充一条实测坑：CLOB `/prices-history` **拒绝 `endTs` 参数（HTTP 400）**，截断只能在客户端做。

**3. 读法参数化：读法是包内估计器的必需输入。** `temp_daily_family.py` 的 `--reading` 是 `required=True`（choices `day_open` / `end_date`，可重复传入两个），没有静默默认值；`contract_time.py` 新增 10 个城市时区与 `local_day_start_utc(city, day)`（当地日界，跨夏令时切换日用两遍偏移解析）。温度带解析器新增在 `buckets.parse_temperature_band`（与 `parse_measure_bucket` 并列）：剥 `°F`/`°C` → 识别「N or below / or higher / A-B / 裸值」→ 负值经 ±200 平移后交给既有 `parse_bucket`（**`parse_bucket` 一字未动**，主案例冻结回归不受影响）。

**4. 气候学基线归属：仍用 ACIS `maxt` / Open-Meteo ERA5，但必须显式声明粒度混杂。** 不重建 1991–2025 的 IEM 例行观测基线：成本约 87,600 次请求且 IEM 限流，而它的收益只在「比较对象同源」这一条上。替代做法是**把混杂写进结论**：美国城市的 ACIS 日极值与合同同源例行整点观测粒度不同（系统性高约 1 °F，2 °F 档宽下约四分之一样本翻档），欧洲城市的 ERA5 再分析与 METAR 口径不同；因此 `mean_climatology_brier` 是「对非同源基线」的比较，不能直接当作市场技能证据（模块 summary 的 `estimands` 字段逐条写明每个 Brier 的比较对象）。九月窗口的基线本次用同一套 ACIS/ERA5 口径补齐（研究侧 `research/raw/heat_daily_family_tables.py`），以保证三族之间可比。

**5. 采集脚本归属：`collect.py` 新增 `SlugPanelFamily` 与 `temp_daily_high` Family，slug 是稳定发现键。** 理由写在代码注释里：路径 J 是「每天长出一条」的面板族 —— 没有单一标签、没有稳定的检索结果集、也没有「抓完」的时刻；标签爬取或自由文本检索只能返回任意切片，不能在中断后续跑、不能按日滚动、还会反复下载同一条阶梯。Gamma 的 `?slug=` 查询让 (城市, 日期) 精确映射到一个 slug，于是扫描是**增量的**（`--resume-from` 把已有快照的 slug 带入跳过集）、**去重的**（按事件 id + slug）、**可按日滚动**的；标题正则留作守卫，防止别的市场占用同一 slug。`collect.py` 现有 `Family.matches` 的标题正则模式可以承载这个族，但发现机制不能，故另立 `SlugPanelFamily`（同一 `matches` 语义：`is_partial_ladder` 过滤 + 标题正则）。

**包内模块在新冻结快照上的实测数字**（`data/processed/temp_daily_family_summary.json`，读法 `--reading day_open --reading end_date`）：契约 290 / 已结算 290 / 划分检查通过 290 / 真值命中 290 / 真值冲突 0；族计数 wu 70、ts 70、aw 150，族级结算复现 **wu 70/70、ts 70/70、aw 150/150**；aw 族（150 事件面板）两种读法自洽 146/150 与 147/150，market Brier **0.5910487525430259 / 0.5741838063349481**（按市场自己的结算档打分），truth Brier 同值（真值全部落在赢家档），气候学 1.1663752732367267 / 1.1682878963044874，胜 132/150 与 133/150 —— 与研究侧 `research/raw/heat_daily_sample/window_1110_1124/summary.json` **逐位一致**。wu 族 70/70，Brier 0.6941050628998201 / 0.670176376085791，气候学 1.0277662856538412，胜 58/70 与 57/70。

（2026-11-28，第六轮续，全量快照可行性实测）

* 全量 1762 事件 × 11 腿 = **19,382 腿**；`prices-history` 需 `interval=max&fidelity=1440`（日频），无批量端点（POST 返回 405）⇒ 每腿 1 次 GET；单腿响应 ≈81 B。
* 体积：全量 `histories.json` 2.90 MB 原始 / 1.09 MB gzip，`events.json` 17.57 MB / 2.33 MB gzip，整包 ≈5.2 MB / 3.4 MB（2026-11-01→11-24 子集：240 事件、2640 腿、≈3.4 MB / 0.48 MB）。
* 成本：8 并发 ≈9 req/s，全量 ≈36 分钟，子集 ≈5 分钟；未见 429，失败为代理侧 TLS 错误（需退避重试）。
* 键：`events.json` 只有 `clob_token_ids`（index 0 = YES，与 `pipeline/collect.py` 的 `yes_token_id()` 一致），**没有** `conditionId`/gamma id ⇒ 历史须按 `clob_token_ids[0]` 取；1.8% 腿为空。
* 结论：全量可行，但本轮不纳入（独立 PR），票 21 保持 resolved。

（2026-12-01，全量已收入库，独立 PR）

* 依据用户裁决「收全量 1762 事件」执行，快照落在 `data/raw/20261201T100900Z/`（与 `20261126T130920Z/` 同构、同一投影体；事件体按裁决以 gzip 入库）：**1762 事件 / 19,382 腿 / 19,382 条腿历史**，`events.json.gz` **8.64 MiB**（未压缩的投影体 65.97 MiB）+ `histories.json` 1.58 MiB + `manifest.json` 0.09 MiB，快照合计 10.3 MiB。采集 48 分 18 秒、并发 8、slug 查询 1770 次、腿历史 GET 19,382 次，**sweep 失败 0 / 历史失败 0**（未观测到 429）。
* 采集入口：`collect.py` 新增 `--all-season`（`temp_daily_high` 的 2026-06-01..2026-11-24 窗口）、`--concurrency N`（slug 扫描与腿历史并行，`N=1` 保持串行）、`--dry-run`（只枚举）；`_get_json` 改为 5 次指数退避并要求 429 尊重 `Retry-After`，新增 `OSError` 捕获以覆盖代理侧 TLS `SSLEOFError`；`manifest` 记录 `sweep_failures` / `history_failures` / `concurrency`。`--resume-from` 的跳过条件收紧为「该 slug 的每条腿都有历史条目」，使「事件已收、历史失败」的腿在续跑时重取。
* dry-run 与研究侧枚举 `research/raw/heat_daily_family/events.json.gz` 对齐：全季 slug 队列 1770 = 1762 个真实事件 + `2026-06-18` 的 8 个美国城市空位（研究侧 1762 个 slug 全部在队列内，每事件 11 腿）。
* 三窗口验收证据在全量快照上**逐位复现**：把新快照按三窗口切出 290 事件 / 3190 腿后用**未改动的** `temp_daily_family` 复算，与 `data/processed/temp_daily_family_summary.json` 的每个字段（含 6 个族×读法字典、总体读法、族计数、族真值）**完全相等**；aw `day_open` Brier 0.5910487525430259、气候学 1.1663752732367267、自洽 146/148、胜 132；aw `end_date` Brier 0.5741838063349481、气候学 1.1682878963044874、自洽 147/150、胜 133。切窗后 `histories.json` 与旧快照**逐字节相同**；`events.json` 的差异仅限 `series` 块里的活字段（`updatedAt`/`volume`/`volume24hr`/`liquidity`），分析层不读。
* `CHECKSUMS.sha256` 74 → 77 行（追加新快照三文件，旧 74 行逐字节不变）；`check_all.py` 4/4、`checksums --check` 77/77、`regress --check` 58/58、族对齐 120 项一致。
* 全量面板描述性统计（本次主要增量）：成交额合计 **$116,326,147.41**（与 §20.1 一致）；结算源分族 wu 824 / $71,453,756.07、ts 608 / $32,915,164.63、aw 330 / $11,957,226.71；空历史腿 47/19,382（0.24%，低于先前估计的 1.8%）；腿历史点数均值 2.30（中位 2，最大 4）；逐城逐月分布见 `_worker_f_delivery_report.md`。
* 体量裁决（2026-12-01，协调者）：未压缩的 `events.json` 65.97 MiB 触发「单文件 > 50 MB 须先报告」红线，报后裁决为**只存 gzip**（不是 Git LFS）。理由：仓库纪律是零第三方依赖，LFS 需要额外客户端支持且 `.gitattributes` 会影响所有快照路径；`gzip` 是标准库，8.64 MiB 也在校验清单可控范围。实现：新模块 `pipeline/snapshot.py` 提供 `read_events()`（优先 `.json.gz`、回退 `.json`）、`has_events()`、`read_histories()`、`events_text()`、`write_events(..., compress=True)`；压缩先按 LF 序列化文本再以固定 gzip 头（`mtime=0`、无文件名）压缩，**逐字节确定性**（重写两次 SHA-256 相同，便于 CHECKSUMS 稳定）。`collect_panel()` 写 gzip 并在 `manifest` 记 `events_file`；tag 族仍写明文 `events.json`（同样经 `write_events`）。读取端统一：`analysis/datasets.py` 与 12 个 `pipeline/*` 模块改用 `read_events()`，`--resume-from` 亦支持从 gzip 快照续跑；旧 `.json` 快照**逐字节未动**。验收在 gzip 快照上重跑，`temp_daily_family` 输出除 `snapshot` 路径字段外与冻结产物逐字段相等、scores.csv 逐单元格相等；`checksums --check` 77/77。
* 遗留（2026-12-02 已解决）：`temp_daily_family` 无窗口参数 → 已加 `--window wu|ts|aw|all`（预设三结算窗口）与
  `--date-window START:END`（可重复，含端点本地日期）；窗口只筛事件（按观测日），族识别/读法/闸门/Brier 逻辑不变；
  不带参数时输出与冻结产物**逐字节相同**（`data/processed/temp_daily_family_scores.csv` 与 summary 均 cmp 通过，
  summary 无 `date_windows` 键时零差异）。验收：全量快照 `data/raw/20261201T100900Z` + `--window all` →
  scores.csv 291 行逐单元格相等，summary 除 `snapshot` 路径与新字段 `date_windows` 外逐字段相等；
  窗口计数 wu 70 事件/770 腿、ts 70/770、aw 150/1650（合计 290/3190）。混算反例（全量不筛窗口）：
  1762 事件、1664 条可打分行，总 `mean_truth_brier` 0.6305303216185435 数值上恰与冻结总体一致（打分仅发生在有真值的 290 事件上），
但它把 2°F 档（wu/aw）与 1°C 档（ts）、三个不相交结算窗口与不同站点口径混进同一个均值，
打分总体变成 1664 行（complete 1678/1762，472 个无真值事件稀释）→ 总体口径不可比，不许混算。检查：`check_all.py` 4/4、`checksums --check` 77/77、
  `regress --check` 58/58、`export.check` ERROR=0 WARN=0。

（2026-12-03，ts 族价格级重放已闭合）此前 ts 族只有结算级比对；现已在同一全量快照与研究脚本口径下补跑价格级重放：`research/raw/heat_daily_sample/window_0915_0921/`，70 事件 / 770 腿全部有价（0 失败），truth 70/70 落赢家档，coherent 70/70；`day_open` market Brier 0.6493028529804891、price_sum 1.0368857142857142、胜 59/70；`end_date` 0.6455995121831101、price_sum 1.034、胜 59/70；成交额 3,994,763.407202。ts 的 market Brier / truth Brier / price_sum 与 `data/processed/temp_daily_family_summary.json` 逐位一致；唯一差异是气候学均值（研究 1.0981339365015048 vs 包内 1.0981340511002715，~1.1e-7），根因是 `research/raw/heat_daily_family_tables.py` 九月回填 climatology_table.csv 时 `round(p, 6)`，包内读的就是该表；待裁决，未动 `data/processed/`。`verify_family_alignment.py` 的 `SAMPLE_REPLAYS` 已接入 ts，三窗口均有价格级重放。

（2026-12-03 终态，裁决 (a) 已执行）ts 气候学精度伪影已按协调者裁决修复：`heat_daily_family_tables.py` 九月回填去掉 `round(p, 6)`，重生成 climatology_table.csv（仅 62 个 ts 行变化，≤4.5e-7），`data/processed/temp_daily_family_*` 重跑后 ts 族 mean_climatology_brier / mean_climatology_truth_brier 两种读法均为 **1.0981339365015048**，其余 ts 字段逐位不变；总体读法 mean_climatology 微移至 1.1157475714805467 / 1.1169036108279924。`verify_family_alignment.py` 135 项全 OK、0 SKIP；`check_all.py` 5/5；`CHECKSUMS.sha256` 93/93 过。
