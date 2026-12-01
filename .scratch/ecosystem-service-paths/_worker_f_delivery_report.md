# Worker F 交付报告 — 1762 事件全量快照（路径 J 完整面板）

日期：2026-12-01　基点：main `d0b67ae`　范围：`collect.py`、`data/raw/20261201T100900Z/`、`data/reference/CHECKSUMS.sha256`、票 21。

## 1. 新快照

`data/raw/20261201T100900Z/`（与 `20261126T130920Z/` 同构：事件 + `histories.json` + `manifest.json`，投影体；**事件体按协调者裁决 2026-12-01 以 gzip 形式入库**，见 §1.1）

| 文件 | 体量 |
|---|---|
| `events.json.gz` | 8.64 MiB（9,063,019 B；未压缩的投影体 65.97 MiB / 69,175,222 B） |
| `histories.json` | 1.58 MiB（1,654,195 B） |
| `manifest.json` | 0.09 MiB（89,238 B） |
| **快照合计** | **10.3 MiB** |

面板：**1762 事件 / 19,382 腿 / 19,382 条腿历史**，`date_windows = 2026-06-01..2026-11-24`，`concurrency = 8`，`sweep = {slug_lookups: 1770, slug_lookups_skipped: 0, events_found: 1762}`，`events_file = events.json.gz`。

投影体总量：原始事件体 106.72 MiB → 投影后 65.97 MiB（省 38.2%，`raw_events_bytes` 111,906,076 / `projected_events_bytes` 69,175,222）。

### 1.1 事件体改为 gzip 的裁决与实现

未压缩的 `events.json` 65.97 MiB 触发「单文件 > 50 MB 须先报告」红线，已报告协调者；裁决为 **方案 (d)：只存 gzip**，理由是仓库纪律零第三方依赖 —— Git LFS 需要额外的客户端支持且 `.gitattributes` 会影响所有快照路径，而 `gzip` 是标准库、8.64 MiB 也在校验清单可控范围内。

- 新模块 `src/course_eco_service/pipeline/snapshot.py`：`EVENTS_JSON` / `EVENTS_GZ` 常量，`events_path()`（优先 `.json.gz`，回退 `.json`）、`has_events()`、`read_events()`、`read_histories()`、`events_text()`（规范序列化：`indent=1`、LF、无尾随换行）、`write_events(snapshot_dir, events, compress=False)`。
- 压缩写入是**确定性**的：先把文本按 LF 序列化，再用固定 gzip 头（`GzipFile(filename="", mtime=0)`）压缩，所以同一 payload 重写得到同一字节流（已实测两次写入 SHA-256 相同：`28d718eaec7404b3ffe57ab613f51bfdf4e06750c04507eb45936c6de285e3ab`），校验清单因此稳定。
- 采集端：`collect_panel()` 改用 `write_events(..., compress=True)`，`manifest` 记录 `events_file`；`collect()`（tag 族，快照较小）继续写明文 `events.json`（同样走 `write_events`），`manifest` 记 `events_file = events.json`。
- 读取端统一：`analysis/datasets.py` 与 12 个 `pipeline/*` 模块（`c3s_reference`、`carbon_chain`、`carbon_chain_scenarios`、`earthquake_family`、`implied`、`implied_counts`、`panel`、`persistence`、`precip_family`、`sensitivity`、`temp_daily_family`、`threshold`）原先各自 `json.loads((snapshot / "events.json")...)`，现全部改为 `read_events(snapshot)`；`datasets.latest_snapshot()` 用 `has_events()`，`--resume-from` 也走 `read_events()`，因此可以从 gzip 快照续跑。
- 旧快照 `data/raw/20261126T130920Z/` 与更早的 `.json` 快照**逐字节未动**（`git status` 无该目录改动），回退分支保证了它们的读取路径不变。

### 与旧三窗口快照的差异（唯一一处）

把新快照按三窗口切出 290 事件 / 3190 腿后与 `20261126T130920Z/` 对比（该对比在 gzip 化之前用未压缩投影体做的，结论与压缩方式无关）：

- `histories.json` **逐字节相同**（294,103 B，SHA-256 一致）；
- `events.json` 不是逐字节相同，差异**全部且仅**来自事件级 `series` 块里的活字段：`updatedAt`、`volume`、`volume24hr`、`liquidity`（例：事件 719613 的 `series[0].volume24hr` 16,465.16 → 32,109.17）。事件 id 集合、市场 id 集合、每层 key 集合完全一致；分析层不读 `series`，故所有分数逐位一致（§3）。
- 体积差 527 B 即由这几处数值差与 `updatedAt` 时间戳带来。

## 2. 采集实现（`src/course_eco_service/pipeline/collect.py`）

- `--all-season`：`temp_daily_high` 全季窗口 `2026-06-01..2026-11-24`；给了它就以它覆盖 `--window`。
- `--concurrency N`：`SlugPanelFamily` 的 slug 扫描与腿历史下载都走有界线程池（`_concurrent_map`）；`N=1` 保持原有串行行为（其它族默认 1，行为不变）。
- `--dry-run`：只枚举 slug 扫描队列，零请求。
- `_get_json`：重试 5 次、指数退避（2 s→30 s 封顶），429 尊重 `Retry-After`（封顶 60 s），5xx 同上；**新增 `OSError` 捕获**以覆盖代理侧 TLS `SSLEOFError`（原实现只捕 `URLError`/`TimeoutError`）。
- 失败清单：`manifest.json` 新增 `sweep_failures` / `history_failures` / `concurrency` 三个字段，失败项逐条记录而不是中断。
- `--resume-from` 的跳过语义收紧：现在只有当该 slug 的**每条腿都有历史条目**时才跳过（原先只要 slug 存在就跳过），于是「事件收到但历史取失败」的腿会在续跑时重取。历史下载本身仍只对新增事件进行（沿用原行为）。

### dry-run 核对（与既有枚举 `research/raw/heat_daily_family/events.json.gz`）

- 全季 slug 队列 **1770** 条 = 研究侧 1762 事件 + 8 个已知空位（`2026-06-18` 的 8 个美国城市当天没有阶梯，票 21 已记）；研究侧 1762 个 slug **全部在队列内**（差集为空）。
- 腿覆盖：研究侧 1762 事件**每个都是 11 腿**，合计 19,382 腿 —— 与实采结果一致。

## 3. 验收（硬性）—— 在同一代码路径上复算，逐位一致

方式：把新全量快照按三窗口切出 `events.json.gz`/`histories.json`（290 事件 / 3190 腿），用**未改动的** `python -m course_eco_service.pipeline.temp_daily_family --reading day_open --reading end_date --truth ... --climatology ...` 复算，与冻结的 `data/processed/temp_daily_family_summary.json` 逐字段比对（这一步同时验证 gzip 读取路径端到端可用）：

| 字段 | 结果 |
|---|---|
| `contracts` / `settled` / `partition_ok` / `truth_available` / `truth_in_winner_bucket` / `truth_conflicts` | 290 / 290 / 290 / 290 / 290 / 0，**全部 IDENTICAL** |
| `family_counts`、`family_truth`（含族级 210/210：wu 70/70、ts 70/70、aw 70/70 的 11-10..11-16 切片；整窗口 aw 150/150） | **IDENTICAL** |
| `family_readings.wu / ts / aw` × `day_open / end_date`（6 个字典 c̄） | **IDENTICAL** |
| `readings.day_open / end_date`（总体） | **IDENTICAL** |

关键数字逐位复现：aw `day_open` market Brier **0.5910487525430259**、气候学 **1.1663752732367267**、自洽 **146/148**、胜 **132**；aw `end_date` market Brier **0.5741838063349481**、气候学 **1.1682878963044874**、自洽 **147/150**、胜 **133**。

逐字段比对结果：`summary.json` 除 `snapshot`（记录本次输入路径 `D:\tmp\wincheck\20261201T100900Z`，旧值 `data\raw\20261126T130920Z`）外**所有字段相等**；`temp_daily_family_scores.csv` 290 行 × 34 列**逐单元格相等**（字节差仅来自 CSV 引号风格，解析后无差异）。

⚠️ 归因：在**未切窗口**的全量快照上直接跑模块，`family_of()` 按结算源归族，会把全季各月混在一起（wu 824 / ts 608 / aw 330），分数自然不同（例如 aw `day_open` 从 146 行变 266 行）。这不是口径差异，而是模块没有窗口参数；验收因此按「同一模块 + 窗口切片的输入」比较，模块代码一字未改。

## 4. 全量面板描述性统计（收全量的主要增量价值）

- 事件 **1762**，腿 **19,382**（每事件恰好 11 腿），成交额合计 **$116,326,147.41**（与研究侧 §20.1 的 $116,326,147 一致）。
- 腿历史：19,382 条全部有键，其中**空序列 47 条（0.24%）**；价格点数合计 44,581，均值 2.30 点/腿，中位 2，最大 4（日频序列只覆盖结算前 2–3 天）。
- 结算源分族：wu **824** 事件 / $71,453,756.07；ts **608** / $32,915,164.63；aw **330** / $11,957,226.71。

逐城 × 逐月事件数（2026）：

| 城市 | 6 月 | 7 月 | 8 月 | 9 月 | 10 月 | 11 月 | 合计 | 成交额 $ |
|---|---|---|---|---|---|---|---|---|
| atlanta | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 8,165,214 |
| chicago | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 8,319,381 |
| dallas | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 9,210,617 |
| denver | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 6,303,977 |
| houston | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 7,136,772 |
| los-angeles | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 10,611,448 |
| miami | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 10,228,147 |
| nyc | 29 | 31 | 31 | 30 | 31 | 24 | 176 | 16,191,070 |
| paris | 30 | 31 | 31 | 30 | 31 | 24 | 177 | 17,233,347 |
| seoul | 30 | 31 | 31 | 30 | 31 | 24 | 177 | 22,926,174 |
| **月合计** | 292 | 310 | 310 | 300 | 310 | 240 | **1762** | **116,326,147** |

6 月 = 30 天 × 10 城 − 8（`2026-06-18` 美国 8 城当日无阶梯）= 292；7/8/10 月各 310 天×城满格，9 月 300、11 月 240（只到 11-24）。

## 5. checksums 与检查

- `data/reference/CHECKSUMS.sha256`：74 行 → **77 行**，新增 3 行（新快照 `events.json.gz` / `histories.json` / `manifest.json`，按文件原始字节登记），**旧 74 行逐字节不变**（`diff` 只显示 `35a36,38` 三条追加）。
- `python scripts/checksums.py --check` → `OK: 77 files match the manifest`
- `python scripts/regress.py --check` → `OK: 58/58 artefacts match the baseline`
- `python scripts/verify_family_alignment.py` → `OK: 120 comparisons agree, 1 skipped`
- `python scripts/check_convention_registry.py` → `OK: 15 conventions agree`
- `python scripts/check_all.py` → `OK: 4 checks passed`（4/4）

**注意**：跑检查时工作区里同时存在其他 worker 的未完成改动（`coherence.py`、`paper/*`、`research/ecosystem-service-contract-paths.md`、aqi 研究脚本等）。上面的 4/4 是在这棵混合树上取得的，即他人的改动当时没有破坏这四项检查；本报告只对这些检查与本人路径负责。

## 6. 采集时长与失败统计

- 时长 **48 分 18 秒**（1770 次 slug 查询 + 19,382 次腿历史 GET，并发 8，约 7 req/s）。
- `sweep_failures = []`，`history_failures = []`；全程**未观测到 429**，代理侧偶发连接慢由 5 次指数退避吸收。
- 网络前置条件：本机需 `HTTPS_PROXY=http://127.0.0.1:7890`（与 `research/ecosystem-service-contract-paths.md` 记法一致）；不加代理时 TLS 连接直接超时。

## 7. 遗留问题 / 待决定

1. ~~单文件 65.97 MiB 超 50 MB 红线~~ —— **已裁决为方案 (d) 只存 gzip**，新快照落位 `events.json.gz`（8.64 MiB），读取端统一走 `snapshot.read_events()`，旧 `.json` 快照逐字节未动（详见 §1.1）。
2. `--resume-from data/raw/20261201T100900Z` 的 dry-run 仍报 8 条待查：`2026-06-18` 的 8 个美国城市 slug 从来没有对应事件，因此永远进不了「已知」集，每次续跑会白查 8 次（可忽略，记录备查）。
3. 模块 `temp_daily_family` 没有窗口参数：全量快照上直接跑会把三族全季混算。若后续要「全季族级」估计量，需要给模块加 `--window`/`--date-range`（本次按「不改口径」的要求未加）。
4. 未做 `git add` / `git commit`（按红线）。
