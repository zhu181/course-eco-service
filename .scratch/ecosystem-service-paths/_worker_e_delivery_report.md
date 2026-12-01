# Worker E 交付报告 — 票 12 第 1/5 问：真值侧与气候学基线搬进包内

日期：2026-12-01 · 分支基点 main (d0b67ae) · 未 commit / 未 add（改动留工作区）

## 实现文件清单

| 文件 | 改动 |
|---|---|
| `src/course_eco_service/pipeline/truth_sources.py` | **新增**（约 1080 行，仅标准库 urllib/csv/json/re/hashlib/datetime，无 pytz/tzdata） |
| `src/course_eco_service/reproduce.py` | 新增 `--with-truth-sources` / `--truth-cache-dir` / `--truth-seed-dir`；打开时先逐族重建真值/气候学表再跑族模块；默认路径完全不变 |
| `.gitignore` | 追加 `.cache/`（取数缓存与重建表不进 git） |
| `.scratch/ecosystem-service-paths/issues/12-truth-in-package-and-checksums.md` | 追加 2026-12-01 段落：第 1 问 resolved + 选型理由 + 验收结果 |

选型：**统一取数层单文件**（`truth_sources.py`），不按族拆模块 —— 三族共享 HTTP 取数/重试/缓存/错误语义；每族一个 `build_*_tables()` 入口 + CLI `--family precip|earthquake|temp_daily|all`。

## 每个真值源的口径决策（含 DST）

### 降水（ACIS 区域产品 + Met Office Heathrow）
- NYC `USW00094728`、Seattle `SEWthr`：ACIS `StnData elems=pcpn` 逐日合计 → 月合计 `round(,4)`，缺日 >3 的月弃用；`T`→0.0，`M`/空→缺日。
- London：`heathrowdata.txt` 文本第 6 列（`*`/`#` 后缀剥离，`---` 跳过）。
- Hong Kong / Seoul：`truth_kind=unresolved`（与研究侧一致，不取数）。
- 气候学：1991–2020 月合计分桶，与研究侧 `precip_city_panel.climatology` 同规则。
- 真值行按 `PRECIP_CITIES` 声明顺序 + 月份排序（研究侧为事件序；键值集合一致，顺序是唯一非语义差异）。

### 地震（USGS FDSN count）
- 窗口边界：ET 00:00:00 → ET 23:59:59，**逐边界**用 `earthquake_family.window_bounds` / `contract_time.city_offset_hours` 的 DST 感知偏移（美国 DST 手写：3 月第 2 个周日 07:00 UTC – 11 月第 1 个周日 06:00 UTC）。
- **as-of 语义**：`window_ended` 以**快照捕获时刻**（快照目录名 `YYYYMMDDTHHMMSSZ`）判定，而非当前时刻。这复刻了研究侧建表时的行为（20261125T233443Z 快照排除当时未结算的 11-23→11-29 两个窗口），并使复现不随日历时间漂移。
- 气候学：2016–2025 逐年窗口计数分桶（`parse_count_label` / `band_index` 与包内族模块同一实现）。

### 日高温（IEM/AWC 例行观测，三窗口）
- 站点/时区/IEM id/单位：照抄研究侧 `heat_daily_truth.py` 的 `FAMILY_STATION` / `STATION_TZ` / `IEM_ID` / `LADDER_UNIT`（atlanta KATL, chicago KORD, dallas KDAL, denver aw=KDEN / ts,wu=KBKF, houston KHOU, los-angeles KLAX, miami KMIA, nyc KLGA, paris LFPB, seoul RKSI）。
- `report_type=("3","4")`，去 SPECI，`REGULAR_MINUTE_SHARE=0.5`（阈值 `max(2, 0.5×最多报文分钟数)`，仅 AWC 规则用）。
- AWC 规则：remark 十分之一摄氏度（`T` 组，含负号位）与 body `DD/DD` 兜底，**摄氏度取 max → 一次转换 → 一次 round-half-up**（负数也用 `floor(x+0.5)`，与研究侧一致）；ts/wu 规则：**逐条取整后取 max**。
- 标题解析：`"Seoul (Incheon)"` 剥掉括号取 `seoul`（9 月 ts / 11 月 aw 的 22 个事件）。
- 气候学基线：ACIS `maxt`（`1991-01-01`–`2025-12-31`）为主，paris/seoul 用 Open-Meteo archive API（ERA5，`temperature_2m_max`，站点时区），2/29→2/28 回退；9 月回填行 probs `round(,6)`，7 月/11 月行全精度 —— 逐位复刻研究侧两条产线的历史精度差异（非新口径）。
- 本地偏移 DST 手写（UTC 锚点：美国 3 月第 2 个周日 07:00 UTC 起、11 月第 1 个周日 06:00 UTC 止；欧盟 3 月最后周日 01:00 UTC – 10 月最后周日 01:00 UTC），与 `contract_time.py` 同源，无 pytz/tzdata。

## 缓存纪律（二选一的理由）

选 **`.cache/truth_sources/`（git 忽略，不进 checksums 清单）**，理由：
1. `scripts/regress.py` 会把 `data/processed/` 下任何非清单文件报为 unexpected（实测 EXTRA → FAILED），重建表不能落那里；
2. `data/raw/**` 全覆盖进 `CHECKSUMS.sha256`，未登记的新文件会破坏 checksums，冻结快照方案需改清单，超出本问范围；
3. 取数缓存可用 `--seed-dir research/raw` 从研究侧冻结缓存播种（`precip_truth_cache.json`、`earthquake_window_counts.json`、IEM 逐日缓存），首跑即可 **0 网络请求** 复现全部表（已实测 `requests: 0`）。

## 对比验证（包内真值 vs research CSV，6 张表）

`csv.DictReader` → 行字典多重集合逐行比对：

| 表 | 结果 |
|---|---|
| `precip_truth_table.csv` | MATCH（键值完全一致；仅行序按城市声明序重排） |
| `precip_climatology.csv` | MATCH |
| `earthquake_truth_table.csv` | MATCH（含 as-of 排除的 2 个未结算窗口） |
| `earthquake_climatology.csv` | MATCH |
| `heat_daily_family/truth_table.csv`（290 行） | MATCH（含 Seoul (Incheon) 22 行） |
| `heat_daily_family/climatology_table.csv`（290 行） | MATCH |

## 族模块产物对比

用包内重建的表跑三族模块，与已发布 `data/processed/*_family_summary.json` 比对：
- `precip_family_summary.json`：**逐字节相同**；
- `earthquake_family_summary.json`：**逐字节相同**；
- `temp_daily_family_summary.json`：除 `truth_table` / `climatology_table` 两个**溯源路径字段**外全部一致（这两个字段不被 checksums / regress / verify_family_alignment 任何一方钉住）。

## check 结果（验收硬性项）

| 检查 | 结果 |
|---|---|
| `python scripts/check_all.py`（改动前后各跑一次） | **OK: 4 checks passed** |
| `python scripts/checksums.py --check` | **OK: 71 files match**（清单实有 71 行；票面 "74/74" 为笔误） |
| `python scripts/regress.py --check` | **OK: 58/58**（0.295878 / 0.661906 / 30-of-30 / 1.946929 等已发布数字逐位不变） |
| `python -m course_eco_service.export.check` | **ERROR=0 WARN=0** |
| `--with-truth-sources` 端到端（三族 + 真值重建 + 价值链） | 全部 stage 成功（仅 exports 阶段因本机缺 matplotlib 失败 —— 与本改动无关的既有环境限制，离线路径同样如此） |
| 断网错误路径（不可达代理实测） | `TruthSourceError`，信息含两条出路：改走默认离线路径，或 `--truth-cache-dir` / `--truth-seed-dir` 指向已填充缓存 |

## 遗留问题

0. **CLI 默认值修复（集成时补）**：`truth_sources.py` 的 `--family all` 直接调用时缺省 `--out-dir` 会 `None / str` 报错，且无快照时会 `KeyError`。已修复：`--out-dir` 缺省落到 `.cache/truth_sources/tables/`，快照缺省用 `reproduce.resolve_family_snapshot`。
0. **as-of 两列补齐（集成时补）**：`precip_truth_table.csv` / `earthquake_truth_table.csv` 现写出 `as_of` / `source_checked_at` 两列（与 PR #4 后 research 侧约定一致；`as_of` 文案与 research 完全相同，`source_checked_at` 为构建时刻）。六张表与 research/raw 逐行键值比对（忽略两列溯源时间戳）全部 MATCH。

1. 票 12 其余 4 问（checksums 清单扩族、export/check 新规则、触发条件、as-of 列进 CSV）未动 —— 第 2 问的 as-of 语义目前体现在**行选择规则**（快照时刻判定已结算）而非新增 CSV 列，若票面要求列级落档需另行扩展。
2. `docs/data-sources.md` / `resolution_sources.json` 未改：本包内实现是既有口径的忠实复刻，未改任何取数口径。
3. exports 阶段需 matplotlib（本机 Python 3.13 环境未装），离线/在线路径均如此，与本任务无关。
4. 重建表落在 `.cache/truth_sources/tables/`（git 忽略），不作为交付物入库；如需冻结快照入库方案（`data/raw/` + checksums 登记），需按票 12 第 3/5 问一并决断清单规则。
