# Worker F — 1762 事件全量快照（路径 J 完整面板，独立 PR）

## 背景

仓库 D:/sources/course-eco-service，分支基点 = main (d0b67ae)。路径 J（城市日最高温阶梯）已入库（票 19/21 resolved）：冻结快照 `data/raw/20261126T130920Z/` 收了**三个结算窗口**（wu 2026-07-20→07-26、ts 2026-09-15→09-21、aw 2026-11-10→11-24）= 290 事件 / 3190 腿。用户已裁决**收全量 1762 事件**（2026-06-01 → 2026-11-24，10 城 × 11 腿互斥划分）作为完整面板。

## 已有实测结论（来自此前的测量，勿重复踩坑）

- prices-history 端点需 `interval=max & fidelity=1440`（日频）；无批量端点（POST 返回 405）⇒ 每腿 1 个 GET，共 19,382 腿次。
- 全量体量：原始 ≈5.2 MB / gzip ≈3.4 MB（此前对 1762 事件、11 腿的估计）；**采用票 21 已定的投影体形式**（事件级 `description` 保留，逐腿重复副本去掉；分析层字段一个不少：`groupItemTitle`、`outcomePrices`、`clobTokenIds`、`id`、`endDate`、`closed`、`umaResolutionStatus` 等——以 `src/course_eco_service/pipeline/collect.py` 现有投影逻辑为准）。
- events.json 自带 `clob_token_ids`（索引 0 = YES，与 `collect.py` 的 `yes_token_id()` 一致）， histories 按该 id 键入。
- 并发 8、约 9 req/s、全量 ≈36 分钟；未观测到 429；失败主要是代理侧 TLS `SSLEOFError` ⇒ 带退避重试。
- 约 1.8% 腿为空历史（正常，记录即可）。

## 任务

1. **通读** `src/course_eco_service/pipeline/collect.py`（Family、`yes_token_id()`、`--window` / `--resume-from` 增量逻辑）与票 21 的裁决（`.scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md`）。
2. **采集全量**：新增/扩展采集入口（建议给 collect.py 的温度日族加 `--all-season` 或等价开关，可分期/断点续传：`--resume-from`）。落位 `data/raw/<新UTC戳>/`，与 20261126T130920Z 同构（events.json + histories.json，投影体）。
   - 采集时用 8 并发 + 指数退避重试（TLS 错误重试，429 尊重 Retry-After）。
   - 先 dry-run（只枚举不下发）确认 1762 个事件、11 腿覆盖与既有枚举 `research/raw/heat_daily_family/events.json` 一致，再实采。
3. **验收（硬性）**：
   - 全量面板上复算三窗口验收证据：族级重建 210/210；11 月窗口自洽 146/150（与 147/150）、market Brier 0.5910487525430259 / 0.5741838063349481、气候学 1.1663752732367267 / 1.1682878963044874、胜 132/150 与 133/150 —— **必须逐位一致**（用同一代码路径对比，不许改口径）。
   - 新快照进入 checksums：`data/reference/CHECKSUMS.sha256` 扩容（在 `scripts/checksums.py` 覆盖规则内自动或手动加行均可，旧 74 行逐字节不变）。
   - `python scripts/check_all.py` 4/4；`python scripts/checksums.py --check` 全过；`python scripts/regress.py --check` 58/58。
   - 顺带产出全量面板的描述性统计（事件数、成交额合计应 ≈ $116,326,147、逐城逐月分布），写进交付报告——这是收全量的主要增量价值。
4. **记录**：更新 `.scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md`（追加 2026-12-01 条目：全量已收、体量、理由）；若快照结构有出入，说明差异与原因。

## 红线

- 不改 `paper/draft.md`、`paper/slides/`、`data/processed/` 的任何既有产物数字。
- 三窗口旧快照 `data/raw/20261126T130920Z/` 逐字节不动。
- **不要 git commit / git add**（数据文件大，先留在工作区由我审阅；若单文件超 50MB 须先报告再决定 LFS/外置）。
- 网络失败重试要有界（每腿 ≤5 次退避重试），并输出失败清单而不是无限卡住。

## 交付报告

写到 `.scratch/ecosystem-service-paths/_worker_f_delivery_report.md`：新快照路径与体量、采集时长/失败重试统计、验收对比结果、全量面板描述性统计、check 结果、遗留问题。
