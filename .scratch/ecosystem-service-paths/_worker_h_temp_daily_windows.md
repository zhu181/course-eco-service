# Worker H 任务书：`temp_daily_family` 窗口参数（票 21 遗留）

## 背景

仓库 `course-eco-service`。城市日最高温族（路径 J）的包内模块 `src/course_eco_service/pipeline/temp_daily_family.py` 已能把一份冻结快照（`data/raw/<stamp>/events.json.gz` 或 `events.json`）读成 290 事件 / 3190 腿（三个结算窗口：wu 2026-07-20→07-26、ts 2026-09-15→09-21、aw 2026-11-10→11-24），并与 `data/processed/temp_daily_family_summary.json` 冻结产物一致。

2026-12-01 起仓库里多了一份**全量快照** `data/raw/20261201T100900Z/`（1762 事件 / 19,382 腿，覆盖 2026-06-01→2026-11-24，三个族 wu/ts/aw 交错），事件体存 `events.json.gz`（`pipeline/snapshot.py` 的 `read_events()` 统一读法）。问题：模块没有窗口概念，直接跑全量快照会把三个族的全季混算（不同族不同结算窗口不同站点口径，混算没有意义）。

## 工作目录

你被派到的 Orca 子工作树（不是 `D:/sources/course-eco-service`）。**只在你自己的工作树里改，不要碰主仓库目录**；不要 `git commit` / `git push`，改动留工作区，结束时报告改了哪些文件与结论。

## 要做的事

1. **加窗口选择参数**（名字你定，建议 `--date-windows` 可重复，`START:END` 本地日期，或 `--window NAME` 预设三窗口）：
   - 语义：按合约事件的本地日期窗口筛选事件；同一族同一窗口内的事件仍按现有逻辑（族识别、读法、闸门、Brier）处理。
   - 默认行为必须**不变**：不带参数时与今天完全一致（对 290 事件快照输出逐字节相同的摘要与 scores）；
   - 全量快照 + 三窗口参数时，三窗口结果应与现有 `data/processed/` 冻结产物**逐字段相等**（`temp_daily_family_summary.json` 里除快照路径字段外的一切，`temp_daily_family_scores.csv` 逐单元格）——这是本任务的验收核心。
2. **摘要里记录窗口**：新字段（如 `date_windows`）逐窗口写族计数 / 腿数；不带参数时写 `null` 或省略（不要改变现有键的取值）。
3. **全量快照上跑一遍并写报告**：`--snapshot data/raw/20261201T100900Z --date-windows ...` 三次（或一次带三个窗口），确认三窗口数字与冻结产物一致；再把全量不筛窗口跑一次，记录混算后会出现什么（供文档说明"为什么不许混算"）。
4. **文档**：`temp_daily_family.py` docstring 加一段窗口说明；`docs/reproduce.md` 若涉及该开关则补一行；`issues/21-temp-daily-snapshot-and-family-module.md` 的遗留条目改为"已加窗口参数"并写验收数字。

## 纪律（红线）

- 不改变任何已发布数字（主案例 Brier 0.295878 / 胜者 0.661906 / 30-of-30 / 气候学 1.946929；族级数字同 `data/processed` 冻结值）。
- 不动 `pipeline/buckets.py` 的 `parse_bucket`；不动 `pipeline/implied.py` 的行为。
- 不新增第三方依赖（纯标准库）。
- 写盘统一 LF（`newline="\n"`），否则 checksums 会因 EOL 翻车。
- 跑完必须让这些命令在你的工作树里通过并报告输出尾部：
  - `uv run python scripts/check_all.py`
  - `uv run python scripts/checksums.py --check`
  - `uv run python scripts/regress.py --check`
  - `uv run python -m course_eco_service.export.check`

## 交付

`.scratch/ecosystem-service-paths/_worker_h_delivery_report.md`：改的文件、参数语义、三窗口验收数字（逐项对照冻结产物）、混算反例、检查命令输出、遗留问题。
