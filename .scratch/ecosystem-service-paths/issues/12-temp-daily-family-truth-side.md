
（2026-11-30，触发条件成立：论文已采用族级数字）

Status: resolved (superseded by 12-truth-in-package-and-checksums.md)

* **触发条件「论文采用该族数字」已成立**：2026-11-28 的范围决定把路径 F/A/C/J 写进 `paper/draft.md` §4.6（十条族三闸门表）与 §2.2，主案例以外的族级数字首次进入正文 ⇒ 第 3 问的两件事本轮执行：
  * **checksums 清单扩容**：`scripts/checksums.py` 的 `PROCESSED_FILES` 增加 `precip_family_summary.json`、`earthquake_family_summary.json`、`temp_daily_family_summary.json` 三个已采用摘要，清单由 71 行变为 **74 行（只 +3 行）**，其余 71 行逐字节不变（`python scripts/checksums.py --check` → "OK: 74 files match the manifest"）。逐族明细 CSV（`*_family_scores.csv`）仍不进清单 —— 正文只引用摘要级数字。
  * **`export/check.py` 加「论文数字—产物一致」规则**：新增 13 条 `ArtefactCheck`（降水族 4 条、地震族 5 条、日高温族 4 条），把 §4.6 表里被采用的每个族级数字钉到产生它的键上（真值落档 30、月末自洽 43、市场/气候学 Brier 0.0675/0.7647、真值档与市场档两对 Brier、11 月窗口自洽 146、胜 132 等）；`export.check` → ERROR=0 WARN=0 INFO=13，`paper/submission-check.md` 的产物表新增 13 行且全部「✓ 一致」。
* **本轮顺带纠正了两处被钉住的错误**（正因规则缺失才存活到今天）：
  * §4.6 路径 A 行的「气候学 0.7841」在任何产物中都不存在（研究报告 §19.1 的旧数，估计量与包内月末读法不同）→ 改为包内 `readings.month_end.mean_climatology_brier` = **0.7647**，并补上分母「胜 26/39」；
  * §4.6 路径 C 行的真值闸「26/26」吞掉了两个限定语 → 改为「**26/26 可重放**（5 个冲突归因目录事后修订，一致 21/26）」，价格闸补「真值档 / 市场档」两个估计量各自的 Brier 对（0.4273 对 1.6625；0.2767 对 1.6875，胜 23/24）。路径 A 真值闸同步改为「30/30（NYC 11、Seattle 11、London 8；0 冲突）」，与 §21.1 的区域产品更正一致。
* **第 1 问（真值侧搬进包内）与第 5 问（气候学基线入包）仍 deferred**：论文采用的数字来自包内 `data/processed/*_summary.json`，其真值/气候学输入仍由 `research/raw/` 的 `--truth` / `--climatology` CSV 传入并以 as-of 两列记录；包内模块化取数需要 stdlib urllib、无 tzdata 的手写夏令时与「真值漂移」的 as-of 语义，成本未估。第 4 问按本票原定触发条件执行（论文采用即扩），无需再决。
* **口径注意点更新**：2026-11-28 的落盘修复后，包内所有产物写盘统一 LF（`Path.write_text(newline="\n")`、csv `lineterminator="\n"`、matplotlib SVG 走 BytesIO 再按 UTF-8 文本落盘），因此清单**按文件原始字节计算即可**，不再需要「LF 归一化后再算」的 workaround（该 workaround 仅在 2026-11-26 的窗口内有效）。
