# Worker H 交付报告：`temp_daily_family` 窗口参数（票 21 遗留）

## 改动文件

1. `src/course_eco_service/pipeline/temp_daily_family.py`
   - 新增 `WINDOW_PRESETS`（`wu` → 2026-07-20:2026-07-26、`ts` → 2026-09-15:2026-09-21、`aw` → 2026-11-10:2026-11-24、`all` = 三者）。
   - 新增 `parse_date_window(value) -> tuple[date, date]`（`START:END` 含端点本地日期）与 `in_windows(day, windows)`。
   - 新参数：`--date-window`／`--date-windows`（可重复，`START:END`）与 `--window NAME`（可重复预设，choices `aw/ts/wu/all`）；两者取并集后排序。
   - 事件循环开头按观测日过滤（`if windows and not in_windows(obs_day, windows): continue`）；窗口只筛事件，族识别、读法、闸门、Brier 逻辑一字未动。
   - 事件与历史读取改用 `pipeline/snapshot.py` 的 `read_events()` / `read_histories()`（gzip 优先、明文回退）——这是全量快照（`events.json.gz`）必需的。
   - summary 新字段 `date_windows`（仅带窗口参数时写入，逐窗口 `contracts` / `legs` / `family_counts`）；不带参数时**键整体省略**。
   - docstring 增加窗口语义说明段。
   - 写盘统一 LF：scores CSV 改为 `open(..., newline="\n")` + `DictWriter(lineterminator="\n")`，summary `write_text(..., newline="\n")`。
2. `docs/reproduce.md`（§5 冻结回归附近补一行窗口开关说明）。
3. `.scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md`（遗留条目改为"已加窗口参数"并写入验收数字）。

未动：`pipeline/buckets.py` 的 `parse_bucket`、`pipeline/implied.py`、`pipeline/snapshot.py`。无新增依赖（仅标准库 `collections.Counter`）。未 commit / push；本工作树另含 `origin/feature/full-snapshot` 的 merge（为拿到全量快照 `data/raw/20261201T100900Z` 与 `snapshot.py`，快照与模块改的是分支上已入库内容，未再改动）。

## 参数语义

- `--window wu|ts|aw|all`：预设三结算窗口；`all` 展开为三个。
- `--date-window START:END`：自定义含端点本地日期窗，可重复；与 `--window` 可混用（去重取并集）。
- 过滤只按事件的观测日（`endDate` 日期）落在任一窗口内；窗口外的统计字段完全不出现。
- 不带任何窗口参数：事件循环与原实现完全一致。

## 验收 1：默认行为逐字节不变

旧冻结快照 `data/raw/20261126T130920Z`，`--reading day_open --reading end_date` + 真值/气候学表，输出写到临时目录：

- `cmp base_scores.csv data/processed/temp_daily_family_scores.csv` → **相同**
- `cmp base_summary.json data/processed/temp_daily_family_summary.json` → **相同**

## 验收 2：全量快照 + 三窗口 = 冻结产物

`--snapshot data/raw/20261201T100900Z --window all`（同一读法/真值/气候学表）：

- scores.csv：291 行（含表头）**逐单元格相等**（`a==b` 为 True）。
- summary：除 `snapshot` 路径字段与新字段 `date_windows` 外，**所有键逐字段相等**（`family_counts`、`family_truth`、6 个族×读法字典、总体读法、estimands、reading_convention 全部一致）。
- `date_windows`：wu 2026-07-20:2026-07-26 → 70 事件 / 770 腿（wu 70）；ts 2026-09-15:2026-09-21 → 70 / 770（ts 70）；aw 2026-11-10:2026-11-24 → 150 / 1650（aw 150）。合计 290 / 3190。
- 冻结口径数字复核：aw `day_open` Brier 0.5910487525430259、气候学 1.1663752732367267、自洽 146/148、胜 132；aw `end_date` 0.5741838063349481、1.1682878963044874、147/150、胜 133；主案例 Brier 0.295878 等未触碰。

## 混算反例（全量不筛窗口）

`--snapshot data/raw/20261201T100900Z` 无窗口参数：

- 1762 事件（wu 824 / ts 608 / aw 330），complete 1678/1762，可打分 1664 行。
- 总体 `mean_truth_brier` 0.6305303216185435——数值上恰好与冻结总体一致，但只在**碰巧**成立：打分仅发生在有真值的 290 个三窗口事件上，其余 1472 个事件没有真值行。总体口径不可比：它把 2°F 档（wu/aw）与 1°C 档（ts）、三个不相交结算窗口、不同站点口径（IEM / METAR / ERA5）混进同一个均值，`complete` 率被 472 个无真值事件稀释；族级 `mean_climatology_truth_brier` 也不再是"同窗口同口径"的比较（如 ts 混算后 1.0981340511002715 是 608 个事件里 593 个可打分行的均值，而冻结 ts 窗口只有 70 事件）。结论：全量快照必须带窗口参数运行。

## 检查命令输出（本工作树，全通过）

```
uv run python scripts/check_all.py       → OK: 120 comparisons agree, 1 skipped / OK: 15 conventions ... / OK: 4 checks passed
uv run python scripts/checksums.py --check → [checksums] OK: 77 files match the manifest
uv run python scripts/regress.py --check   → [regress] OK: 58/58 artefacts match the baseline
uv run python -m course_eco_service.export.check → ERROR=0 WARN=0 INFO=13 -> paper/submission-check.md
```

## 遗留问题

- `--window` 预设日期硬编码在 `WINDOW_PRESETS`；若未来新增结算窗口需同步改代码（也可只用 `--date-window` 绕开）。
- 混算保护只是"可用工具"（窗口参数），模块对无窗口参数 + 全量快照仍会静默输出混算结果；如需硬闸（无窗口且事件数 > 阈值时报错）可作后续票。
- ts 窗口在研究侧没有价格级重放对账（`verify_family_alignment.py` 里已声明为报告的 gap，非本次引入）。
