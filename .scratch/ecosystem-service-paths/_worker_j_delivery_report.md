# Worker J 交付报告：`temp_daily_family` 混算硬闸 + 窗口预设出处

工作树：`D:/worktrees/course-eco-service/mixed-window-gate`
基线：先按协调者要求 `git merge --ff-only origin/main`，HEAD 从 `a6c2147` 快进到 `1321608`。
未 commit、未 push，未改动 `D:/sources/course-eco-service`。

## 改动文件清单

1. `src/course_eco_service/pipeline/temp_daily_family.py`
   - 新增混算硬闸、`--allow-mixed-windows`、窗口预设的 manifest 读取与 `window_source` 记录。
   - 模块 docstring 增加 “Mixed-window guard” 一节，写清判据与三种出路。
2. `src/course_eco_service/pipeline/snapshot.py`
   - **必要的集成修复**：`origin/main` 的 PR #14（AirNow，`f603c08`）在重写 `snapshot.py` 时丢失了 PR #9（全量快照，`b1c54df`）加入的 `read_events` / `read_histories` / `events_text` / `write_events`，导致 `implied.py`、`collect.py`、`temp_daily_family.py` 在 `1321608` 上直接 ImportError。已从 `b1c54df` 恢复这 4 个函数及 `gzip`/`Any` 导入，同时保留 AirNow 的全部函数。
3. `.scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md`
   - 把「混算保护仅是可用工具」的遗留条目改写为已实现，写入判据与验证命令。
4. 本报告。

未改：`pipeline/buckets.py` 的 `parse_bucket`、`pipeline/implied.py`、`pipeline/collect.py`、`data/processed/` 产物、`paper/draft.md`、`paper/*.tex`、`paper/latex/main.pdf`。
`uv run python -m course_eco_service.export.check` 会重写 `paper/submission-check.md`（只把其中的工作树路径换成本工作树）；已用 `git checkout -- paper/submission-check.md` 还原，交付中不含该文件改动。

## 判据定义与理由

事件先按观测日 `observation_date(event)` 归入三个预设结算窗口（wu 2026-07-20..07-26、ts 2026-09-15..09-21、aw 2026-11-10..11-24）；不在任何预设窗口内记为 `outside`。

**硬闸触发条件**（仅在未给 `--window` / `--date-window` 时检查）：

```
覆盖的预设窗口数 >= 2
且（ outside > 0
     或 覆盖窗口内可打分事件数 > 该窗口集的冻结规模 )
```

其中「可打分」= 阶梯已有结算赢家腿（`outcome_price_yes > 0.99`）；冻结规模取 `data/processed/temp_daily_family_summary.json` 的族计数：wu 70、ts 70、aw 150，合计 290。

理由：

- 单看「事件数 > 290」不够鲁棒：一份包含大量未结算/无真值事件的快照可能总数大却仍只覆盖一个窗口；反过来，恰好 290 个事件也可能是跨窗口重复。先按窗口分类，再看「窗口集合 + 冻结规模」更接近「是否构成混算」。
- 默认离线三窗口快照：覆盖 wu/ts/aw 三个窗口，`outside=0`，可打分 290，等于冻结规模 290，因此**静默通过**。
- 全量快照 `data/raw/20261201T100900Z`：覆盖同样三个窗口，但 `outside=1472`（分布在另外 148 个观测日），触发硬闸。
- 只跑一个窗口（或一个窗口内的子集）：覆盖窗口数 < 2，不触发，保持原有的单窗口用法。
- 额外事件落在冻结窗口之外且同时覆盖 ≥2 个预设窗口时，即使可打分总数没超过 290，也视为混算（窗口外事件本身就把另一个结算窗口带进了同一均值）。

错误信息包含：总事件数、各窗口计数、窗口外事件数与观测日数、覆盖窗口内的可打分事件数与冻结规模，并给出三条指令：

- `--window all`：复现冻结三窗口；
- `--date-window START:END`：显式指定窗口；
- `--allow-mixed-windows`：确实要混算时放行，summary 写 `"mixed_windows": true`，stderr 警告。

**窗口预设出处**：`load_window_presets(snapshot)` 优先读取快照 `manifest.json` 的 `date_windows`；只有当地址恰好是三个冻结结算窗口（顺序可不同）时才采用，来源记为 `manifest`。全量快照的 manifest 只有一个宽扫描区间 `2026-06-01..2026-11-24`，那是采集参数、不是结算窗口，因此回退到 `WINDOW_PRESETS`，来源记为 `builtin`。`window_source` 只在带窗口选择（或放行混算）时写入 summary；不带参数时 summary 不新增任何键，保持逐字节不变。

## 验证命令与实际输出尾行

1. `uv run python scripts/check_all.py`

```
--- family alignment: ok
=== convention registry: scripts/check_convention_registry.py
OK: 15 conventions agree with the code and the checklist
--- convention registry: ok

OK: 4 checks passed
```

2. `uv run python scripts/checksums.py --check`

```
[checksums] OK: 93 files match the manifest
```

3. `uv run python scripts/regress.py --check`

```
[regress] OK: 58/58 artefacts match the baseline
```

4. `uv run python -m course_eco_service.export.check`

```
ERROR=0 WARN=0 INFO=13 -> paper/submission-check.md
```

5. 默认离线复现（`--snapshot data/raw/20261126T130920Z`，两个 `--reading`，truth/climatology 用 `research/raw/heat_daily_family/`）

```
exit=0
CSV-OK
JSON-OK
```

`cmp A.csv data/processed/temp_daily_family_scores.csv` 与 `cmp A.json data/processed/temp_daily_family_summary.json` 均通过（summary 也全等，不只是除 `snapshot` 外）。

6. 全量快照无窗口 → 必须非零退出

```
exit=2
... error: refusing to mix settlement windows in one aggregate: 1762 events,
wu=70, ts=70, aw=150, outside=1472 (148 observation days); covered windows
wu, ts, aw hold 290 scorable events against a frozen scale of 290. Pass
--window all to reproduce the frozen three-window panel, --date-window
START:END to select a window, or --allow-mixed-windows to keep the mixed
aggregate (the summary records "mixed_windows": true and a warning is printed).
```

7. 全量快照 `--window all`

```
exit=0
   291 .scratch/_worker_j_tmp/C.csv
   291 data/processed/temp_daily_family_scores.csv
CSV-IDENTICAL
rows 290 290 cols 34 34
cell diffs 0 []
```

（291 行 = 1 行表头 + 290 条事件；逐单元格与 `data/processed/temp_daily_family_scores.csv` 相等。）

8. 全量快照无窗口 + `--allow-mixed-windows`

```
exit=0
warning: mixing settlement windows in one aggregate (1762 events,
wu=70, ts=70, aw=150, outside=1472); summary records mixed_windows=true
{'contracts': 1762, 'mixed_windows': True, 'window_source': 'builtin', ...}
mean_truth_brier 0.6305303216185435
```

9. 附加检查：默认快照 `--window all` → `window_source` 为 `manifest`，`date_windows` 计数 wu 70/770 腿、ts 70/770、aw 150/1650。

```
exit=0
manifest {'2026-07-20:2026-07-26': {'contracts': 70, 'legs': 770, ...}, ...}
```

## 未解决的问题

- `origin/main`（`1321608`）本身在 PR #14 合并后 `snapshot.py` 缺少快照读取函数，`implied.py` / `collect.py` 无法导入。本工作树已修复，但**该修复需要随本次改动一起合并**，否则任何基于 `1321608` 的运行都会 ImportError。这不是本任务引入的问题，但会影响其他 worker。
- 硬闸的冻结规模（70/70/150，合计 290）是常量，与 `data/processed/temp_daily_family_summary.json` 绑定；如果冻结面板将来扩容，需要同步更新 `FROZEN_WINDOW_SCORABLE`。当前冻结产物未变。
