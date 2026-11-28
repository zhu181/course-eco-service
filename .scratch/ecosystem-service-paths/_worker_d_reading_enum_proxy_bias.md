# 任务（Worker D）：读法约定固化为包内参数 + 发布时刻代理偏差量化

仓库：`D:/sources/course-eco-service`，分支 `feature/ecosystem-service-paths`（PR #2，本轮之后冻结）。
**不要 git commit，不要 git add**（协调者统一提交）。

**权威裁决**：`.scratch/ecosystem-service-paths/round-2026-11-28-decisions.md` 的「票 14」小节。

## 你可以编辑的文件

1. `src/course_eco_service/pipeline/implied.py`（以及确有必要的同目录单文件改动）
2. **新建** `research/gistemp-release-proxy-bias.md`（量化报告；数据与脚本产物放 `research/raw/`）

**不要**编辑 `paper/**`、`.scratch/**`、`docs/**`、`data/**`、`GLOSSARY.md`、`research/ecosystem-service-contract-paths.md`、`research/raw/` 之外的 `research/*.md`（有其他 worker 同时在写别处）。

## 交付物 1：读法枚举与 `window_offset_days`

在 `pipeline/implied.py`（必要时新建 `pipeline/reading_convention.py`）里：

- 定义显式读法枚举，三档：`pre_publication`（发布前最后一笔成交）、`at_end_date`（合约截止时刻）、`post_publication`（发布之后，**只作回声上限报告**）。
- 主案例默认 `at_end_date`，**行为必须与现状逐位一致**。
- 主案例产物里新增输出 `window_offset_days` = 合约 endDate − GISTEMP 发布时刻（可为负）。它是**新增字段**，不得改动既有字段的数值。
- 读法枚举要能让调用方显式选择；`post_publication` 的产物必须带标记（字段或 summary 里的标记），以便下游把它标成「回声上限」。

**红线（务必遵守）**：

- 不得修改 `pipeline/buckets.py` 的 `parse_bucket`（主案例阶梯有序，改它会破坏冻结回归）。
- 不得改变任何已发布数字。回归必须逐位一致，至少核对：**市场 Brier 0.295878、胜者概率 0.661906、30/30 胜气候学、气候学 Brier 1.946929**，以及主案例 **31/31 行逐位一致**（降水/地震族的开关默认关闭，不要动它们的产物）。
- 「已结算」判定等既有语义不要改。

**验证方式**：离线复现（不需要网络）：

```
python -m course_eco_service.reproduce            # 或 uv run python -m course_eco_service.reproduce
```

仓库需要 Python ≥ 3.14（机器上有 3.15）。依赖用 `uv`（`uv sync` / `uv run`）。若因网络无法安装依赖而跑不了复现，**不要跳过**：如实报告「复现因依赖不可用未执行」，并给出静态论证（列出你读了哪些函数、默认值如何保证逐位一致）。**不要**因为跑不通就去改数字或改语义。

## 交付物 2：发布时刻代理偏差量化

写 `research/gistemp-release-proxy-bias.md`，量化「`first_release_snapshot`（该值第一次出现在本仓库 GISTEMP 快照里的时刻）≠ 官方发布时刻」带来的偏差：

- 用仓库已有资产：`data/first_release/gistemp_first_release.csv`（含首发快照信息；**先读它实际有哪些列**，可能有官方日期列）、`data/reference/GLB.Ts+dSST.txt`、`research/raw/main_case_reading_sensitivity.py`（已实测：中位提前 12.36 天、最大 64.34 天；唯一例外 August 2024 晚 4.87 天）。
- 目标：给出代理误差的**量级与方向**——代理偏晚 ⇒ 判定「endDate 在发布前」偏保守（更多月份被判为发布前）。请用可核对的数字支撑：例如每个月的代理时刻 vs 官方发布日（或 vs 常规发布日「次月 8 日」规则）的差值分布（最小/中位/最大、多少个月差 > 7 天）。
- 若官方日期列不存在或不可得，明确写「不可得」，并用「常规发布日规则」作为**有声明的近似**，写出该近似的偏差方向与量级；不要把近似当事实。
- 若需要新增一个小脚本做量化，放 `research/raw/`（命名自明，例如 `gistemp_release_proxy_bias.py`），并在 md 里贴出它的输出与调用方式。
- 结论一段要能直接被论文引用：「读数窗口声明中『endDate 在发布前』这一判定的保守方向与量级」。

## 完成的证据

- `pipeline/implied.py` 的 diff（枚举定义、默认值、新增字段、`post_publication` 标记）。
- 复现命令的输出（逐位一致的核对行：0.295878 / 0.661906 / 30-of-30 / 1.946929 / 31/31），或依赖不可用时的如实说明 + 静态论证。
- `research/gistemp-release-proxy-bias.md` 全文 + 量化脚本输出。
