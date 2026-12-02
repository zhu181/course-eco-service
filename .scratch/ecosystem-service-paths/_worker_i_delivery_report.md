# Worker I 交付报告：AirNow 日表纳入 `data/raw/` 冻结快照体系（票 15 遗留）

日期：2026-12-02 · 工作树：`D:/worktrees/course-eco-service/airnow-snapshot`（未 commit / 未 push）

## 0. 前置修复

本工作树最初停在 `a6c2147`（pathj-in-package），**没有** `research/raw/aqi_gross_value.py`。
已 `git merge --ff-only origin/feature/route2-nested-gate-and-interface` 快进到 `88b4f9f`（路线二），
该脚本及其 summary 才存在。基线重跑一次确认起点数字：合计 **63,487,258,188.52** ✓。

## 1. 快照目录设计

`data/raw/20261202T110108Z_airnow/`（family `"airnow_daily"`，`_airnow` 后缀避免与 CLOB 快照混淆）：

- **按日分文件**（不是单个大 .dat）：`<YYYYMMDD>_daily_data_v2.dat` × 15（2026-07-14…28），**原始字节保存**，无重新序列化。
  理由：逐日文件让"覆盖了哪些天"可从目录清单直接读出，checksum 逐日可验证，补抓新的一天不动旧文件。
- `manifest.json` 字段：
  - `family: "airnow_daily"`、`source_base`、`url_template`、`fetched_at_utc`
  - `coverage`：start / end / n_days / days（ISO 日期集合）
  - `files[]`：每文件的 day / file / bytes / **sha256** / records（行数）/ stations（去重站点数）
  - `regions`：四城 core / extended 县 FIPS 表（core = 结算集，extended = 稳健性集）
  - `notes`：AQI 列号（`split('|')[8]`，仅取第 4 列 `PM2.5` 开头行）、区域最大口径（成员县 FIPS 取 max）、
    原始字节保存声明、重放命令与验收合计、站点全量行在 .dat 文件内（manifest 只记计数）

## 2. 代码改动清单

| 文件 | 改动 |
|---|---|
| `data/raw/20261202T110108Z_airnow/` | 新增：15 个日文件 + manifest.json |
| `src/course_eco_service/pipeline/snapshot.py` | **新增**读取入口：`latest_airnow_daily()` / `airnow_daily_path(snapshot, day)` / `airnow_daily_files(snapshot)` / `read_airnow_daily(snapshot[, day])` / `parse_airnow_daily(raw)` / `region_max(counties, membership)` / `read_airnow_regions(snapshot, regions)`，纯标准库，风格对齐 `analysis/datasets.py` 的 `events()` 读法（先 manifest/family 后文件） |
| `research/raw/aqi_gross_value.py` | 加 `--snapshot` 参数；`resolve_snapshot_dir()`（显式参数 > 自动发现最新 `data/raw/*_airnow` > 回退 `research/_cache/aqi_daily/`）；`series_from_snapshot()` 用包内 `parse_airnow_daily` 解析；summary.json 记 `airnow_input`（mode/snapshot/family）与新的 `airnow_snapshot_note`（替换原 `airnow_not_in_data_raw`）；snapshot 路径写入 summary 时转为仓库相对 POSIX 路径（跨机可复现） |
| `data/reference/CHECKSUMS.sha256` | `scripts/checksums.py` 重新生成：77 → **90 行**（+15 个 .dat +1 个 manifest.json） |
| `docs/data-sources.md` | §三新增 AirNow 条目：URL 模板、AQI 列号、区域最大口径、缓存即快照（快照优先、缓存是降级路径）、2018 及更早 404 |
| `.scratch/ecosystem-service-paths/issues/15-aqi-family-nesting-and-pipeline.md` | Resolved 行更新 + 文首补充块：AirNow 已入 data/raw 快照体系、验收数字、上文第 3 条自本轮作废 |
| `research/raw/aqi_gross_value/summary.json` | 重放再生成：**仅** `airnow_input`/`airnow_snapshot_note` 两处新增，全部数字逐位不变 |
| `paper/submission-check.md` | `export.check` 在本工作树重新生成（仅稿件路径字符串因工作树而异，属既有惯例） |

未改任何已发布数字；纯标准库；LF 写盘；`research/_cache/` 未入库（.gitignore 第 18 行仍在）。

## 3. 重放对照数字

`uv run python research/raw/aqi_gross_value.py --snapshot data/raw/20261202T110108Z_airnow`：

| 城市 | 天数 | peak AQI | excess deaths | gross USD | 与发布值 |
|---|---|---|---|---|---|
| NYC | 4 | 189 | 1128.882 | 9,827,045,678.81 | 一致 |
| Chicago | 5 | 511 | 5331.823 | 46,414,125,160.84 | 一致 |
| Columbus | 2 | 266 | 150.632 | 1,311,272,565.22 | 一致 |
| Philadelphia | 4 | 244 | 681.762 | 5,934,814,783.65 | 一致 |
| **合计** | | | | **63,487,258,188.52** | **一致** |

无 `--snapshot` 时自动发现同一目录，结果相同；缓存回退路径仍可用（本机有缓存时行为不变）。

## 4. 检查输出（尾部）

- `uv run python scripts/checksums.py --check` → `[checksums] OK: 90 files match the manifest`
- `uv run python scripts/check_all.py` → `OK: 120 comparisons agree, 1 skipped` / `family alignment: ok` / `OK: 15 conventions agree` / `OK: 4 checks passed`
- `uv run python scripts/regress.py --check` → `[regress] OK: 58/58 artefacts match the baseline`
- `uv run python -m course_eco_service.export.check` → `ERROR=0 WARN=0 INFO=13 -> paper/submission-check.md`

## 5. 遗留问题

1. 快照只覆盖 2026-07-14…28（重放所需窗口）。若将来重放 2019–2025 类比基线（`aqi_analog_baseline`），
   需按同一模式补抓约 1000+ 个日文件并登记新快照目录——未做，属独立工作量。
2. `docs/data-sources.md` 的 AirNow 条目未登记进 `resolution_sources.json`（该表是结算口径 id 登记表，
   AirNow 是 research 侧重放输入，非包内结算口径；如需登记可加 `airnow_daily_data_v2` 口径 id）。
3. 票 15 既有遗留不变：§17.2 Chicago 暴露天数（6 vs 5）未改正文（发布数字红线）。
