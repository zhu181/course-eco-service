# 任务：把路径 J（城市日最高温阶梯）纳入包内族模块（票 19 + 票 21）

你在 `D:/sources/course-eco-service` 仓库的**新工作树**里工作（worktree current 的 HEAD 是
`26c4ce5`，分支 `feature/ecosystem-service-paths`）。主案例（温度月阶梯）**不得有任何行为改动**。

## 背景（必读，可直接采信）

- 仓库研究主线文档：`research/ecosystem-service-contract-paths.md`（路径 J 相关章节 §20/§21）、
  决策台账 `.scratch/ecosystem-service-paths/map.md`（先读 Decisions-so-far 最后若干条与
  「In-repo modules」一节）。
- 待决票：`.scratch/ecosystem-service-paths/issues/19-temp-daily-family-in-pipeline.md`、
  `.scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md`。
  **这两张票你要给出 Answer 并把 Status 改成 resolved**；票 12 若因本任务变得可答，也写明结论。
- 已有可参考实现（照它们的结构写，别自创风格）：
  - `src/course_eco_service/pipeline/precip_family.py`（城市月降水族）
  - `src/course_eco_service/pipeline/earthquake_family.py`（地震周计数族）
  - `src/course_eco_service/pipeline/coherence.py`（价格自洽闸门，唯一实现）
  - `src/course_eco_service/pipeline/contract_time.py`（城市时区 / 夏令时 / 本地日历）
  - `src/course_eco_service/pipeline/collect.py`（`Family` dataclass + `fetch_tag_events` /
    `fetch_public_search_events` / `fetch_price_history`）
  - `src/course_eco_service/reproduce.py`（`--with-precip-family` / `--with-earthquake-family`
    两个**默认关闭**的开关，以及 `resolve_family_snapshot` 机制）
- 真值侧（**留在 `research/`，不进包内**）：
  `research/raw/heat_daily_truth.py` 是路径 J 真值口径的**唯一实现**（`FAMILY_REPORTS`、
  `family_observations`、`truth_for_event`），族级复核器 `research/raw/heat_daily_family_truth.py`
  与样本重放 `research/raw/heat_daily_sample_replay.py` 共用它。包内模块按票 02 的既有约定
  以 `--truth` 外部真值表（CSV）接入，**不要**把 IEM/AviationWeather 抓取逻辑搬进包内。
- 已确立的事实（不要重新论证，直接当作前提）：
  - 路径 J = 城市每日最高温阶梯，2026-06-01 → 2026-11-24 共 1762 事件 / 19,368 腿 /
    $116,326,147，10 城，11 腿互斥划分；美国 2 °F 档、巴黎/首尔 1 °C 档。
  - 族级结算复现 210/210：wu 70/70（7 月）、ts 70/70（9 月）、aw 70/70（11 月）；
    11 月样本面板 150/150。
  - 合同族随月份切换：06–07 全 wu、08 wu+ts、09 全 ts、10 ts+aw、11 全 aw。
  - 观测集合是**合同的属性**：aw 族只计行首非 `SPECI` 的观测（判据 = 该站常规发布分钟，
    代理实现 `regular_minute_rows()`）；ts/wu 族计当日全部观测，且它们是「按合同规则等价重建」，
    不是「从合同引用的源直接读到的值」。
  - 「真值冲突」必须先排除我方取数误差（产品级 / 粒度级 / 时间级 / 族别级 / 观测集合级五类），
    再谈市场判错。
  - 读法（reading convention）在本族有两档：`day_open`（当地开盘前）与 `end_date`（结算读法）；
    **结算印价污染「结算时刻」读法**（赢家腿被打成 1.0），诚实的 nowcast 读法是 `day_open`。
  - 口径纪律：档位解析要**剥单位**再复用既有解析器（见 `pipeline/buckets.py` 的
    `parse_measure_bucket`）；**不得修改 `parse_bucket`**（主案例阶梯有序，改它会破坏冻结回归）。
  - 气候学基线口径混杂已知：美国城市用 ACIS `maxt` 的日极值与合同同源例行整点观测**粒度不同**
    （ACIS 系统性高约 1 °F，2 °F 档宽下约四分之一样本翻档）→ 比较对象与市场口径不一致。
    这是**已知且必须显式声明**的混杂，不要用未加声明的 ACIS 基线去声称市场技能。
  - 新族数字**不进论文正文**、不进 `data/processed/` 的 checksums 清单（票 02 决定）；
    快照落在 `data/raw/**` → 进入 `data/reference/CHECKSUMS.sha256` 覆盖范围，
    提交前必须重算该清单。

## 要交付的东西

1. **包内族模块** `src/course_eco_service/pipeline/temp_daily_family.py`：
   - 读快照 + 外部真值表 → 输出与 `precip_family.py` / `earthquake_family.py` 同形状的摘要
     （族计数、按读法的自洽率、Brier、胜率、truth hits / conflicts 等，口径名要与既有族一致）。
   - 明确区分两种估计量并分别报告：按市场自己的结算档打分（`mean_market_brier`）与按真值档打分
     （`mean_truth_brier`）；报告里必须写明用的是哪一种。
   - 真值档查找必须**与腿序无关**（参考 `precip_family.py` 的 `truth_bucket_index` 做法）。
   - 读法参数化：`day_open` / `end_date`（或你论证过的等价命名）作为**必需输入**；
     本地日界 / 城市时区复用 `contract_time.py`。
   - 温度带解析：新增一个「温度档解析器」（处理 2 °F 档、1 °C 档、负值、单位剥离），
     **不要改** `buckets.parse_bucket`。
   - 价格自洽判定复用 `pipeline/coherence.py`（唯一实现）。
2. **采集接线**：
   - `pipeline/collect.py` 增加一个 `temp_daily_high` Family，并给出**稳定的事件发现机制**：
     路径 J 是「每天长出一条」的面板族，与现有「一次成族」的 Family 不同 → 需要能按日滚动、
     增量、去重的发现逻辑（标签路由 + 标题/取值模式，或 slug 模式），并把选择理由写进代码注释。
   - `reproduce.py` 增加 `--with-temp-daily-family`，**默认关闭**（与两个既有族开关一致）。
3. **快照（票 21）**：做一次**实测**并写数字，不要拍脑袋：
   - 快照范围候选：全量 1762 事件 vs 目标窗口（如 2026-11 起）。给出各自的**实测体积**
     （CLOB 成交历史才是大头；枚举元数据 18 MB / gzip 2.2 MB 只是参照）。
   - 腿历史粒度：日频（`fidelity=1440`, `interval=max`）全量 vs 截断到结算前 N 天 vs 采样（每小时）。
     给出实测体积与代价，给出**明确取舍**。
   - 落地一个**冻结快照**到 `data/raw/<UTC时间戳>/`，并**重算** `data/reference/CHECKSUMS.sha256`。
     若因体积决定只收目标窗口，就只收目标窗口，并把「全量未收」的原因与实测数字写进票 21。
   - `data/processed/temp_daily_family_*` **不进** checksums 清单。
4. **票与台账**：写 19 与 21 的 Answer（含实测数字与取舍理由），Status → resolved；
   更新 `.scratch/ecosystem-service-paths/map.md` 的 Decisions-so-far 与 In-repo modules；
   票 20 若因此部分可答，一并写明。
5. **验收证据**（必须给出可复跑的证据，不要只写结论）：
   - 主案例冻结回归：改动前后 `reproduce.py` 默认路径（温度月阶梯）**逐位一致**，31/31 行一致，
     贴出比对命令与输出摘要。
   - 新族模块在**新冻结快照**上跑通，给出族计数、读法自洽率、两种 Brier、truth hits/conflicts。
   - 包内模块的结算复现数字应与研究侧已知值对得上（aw 族 11 月窗口 70/70；
     11 月 150 事件面板 150/150）。若对不上，**先排查口径**（读法、观测集合、档位解析、腿序），
     排查过程写进票；不要调参数去凑数字。

## 硬约束

- **不得修改**主案例路径的任何行为：`pipeline/implied.py`、`pipeline/implied_counts.py`、
  `buckets.parse_bucket`、温度主案例的采集与回归产物，一律保持不变。
- 不新增运行时依赖（`pyproject.toml` 的依赖集不要变）。
- 网络访问可用但要克制：全季 1762 事件 × 8 站的真值回放在 IEM 429 限流下需数小时 → **不要**跑全季
  回放；只跑你要收的快照窗口。快照采集本身走 Polymarket 公共接口即可。
- 代码风格照抄既有族模块与 `AGENTS.md`；中文注释与文档措辞照 `map.md` 既有语气。
- 工作树里不要提交远端推送；提交到**本工作树自己的分支**即可（每个提交信息第一行写清楚做了什么）。
- 遇到需要人工决断的分歧（正文结构、路线取舍）**不要**自行扩大范围，停在票 18 那些票上。

## 报告方式

结束时（worker_done）给出：交付物清单（文件路径）、实测数字（体积 / 复现率 / Brier / 自洽率）、
做出的取舍与理由、遗留问题与未做的部分、以及所有引用的命令与输出位置。
若某一步因网络或限流失败，明确写失败原因与已尝试的替代方案，不要静默跳过。
