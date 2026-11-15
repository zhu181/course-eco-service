# 00 — 第五期范围（终稿交付 / 公开数据刷新 / 稳健性补强 / 打包归档）

- Status: resolved
- Date: 2026-11-15

## 问题

第四期交付了可投稿的稿件形态。第五期要回答的问题是：**这份研究在数据刷新、映射选择和交付形态三个方向上是否还站得住，以及能否以可复现、可分发的形态交出去？**

## Answer

用户选择了全部四项（A/B/C/D），并附注「不使用 word，只使用 latex 作为终稿」。

**A 终稿与数据可用性**
- `paper/draft.md` 保持唯一真源；`paper/latex/main.pdf`（XeLaTeX，25 页）为终稿；不导出 Word。
- 新增 `docs/data-availability.md`：10 个数据集的 URL、许可状态、仓库内副本路径，以及明确声明「不使用需付费或授权的数据（CME 结算文件、实时行情）」。
- 新增 `docs/reproduce.md`：15 步复现流程与 9 行故障排查（含 MiKTeX 字体回退告警、VPN 需求、PDF 需两次 XeLaTeX）。

**B 公开数据刷新与差异报告**
- VPN 开启后重新抓取：`data/raw/20261115T095546Z`（31 事件 / 181 腿，含 CLOB 历史）。
- 全链条重放 + 逐键比对（`research/raw/phase5_refresh_diff.py`）：**除记录的快照路径字符串外逐位一致**；校准 0.295878 / 0.661906 / 25-of-30、NPV 5.7842e12、市场/无市场 1.5064、E[π] 120.78、比值 4.026、门槛 3.7729e-04 / σ* 0.38467 / f* 0.015046 全部不变。
- 已发布产物用 `git checkout -- data/processed figures tables` 还原；新快照只作为证据留档。报告见 `research/refresh-2026-11-15.md`。

**C 稳健性补强**
- C2 油价指数映射：RCLC1 / RWTC / RBRTE 三条序列，E[π] 120.78 / 120.78 / 120.48（极差 0.249%），比值极差 0.010，市场/无市场恒 1.5064；切分点移动 +10.3%/+17.4%。
- C1 公开碳价交叉核查：ICAP 公开接口 + ECB 汇率，10 个体系 2025 年均值与 π 带（73.08–168.48）比较；结论：**π 带是覆盖既有观测的上界区间**，不是可实现水平；不改变任何数字。
- 写入论文 §4.8（3 小节）、局限 17、结论第 8 点、附录 D 与参考文献 [15][16]。

**D 打包归档**
- `README.md` 重写：所有头条数字从 `data/processed/*_summary.json` 读取，不硬编码。
- `scripts/checksums.py`（stdlib only，`--check`/`--repo-root`）+ `data/reference/CHECKSUMS.sha256`（61 文件）。
- 由打包子任务发现的修正：`export/latex.py` 只写 `main.tex`，PDF 需另跑两次 XeLaTeX——已写入 `docs/reproduce.md`。

## 验收

- `python -m course_eco_service.export.check` → ERROR=0、WARN=0。
- XeLaTeX 两遍 → `paper/latex/main.pdf` 25 页，0 错误。
- `python -m course_eco_service.reproduce --with-exports` 跑通后 `git status` 干净。
- 已发布数字零改动（红线）。
