# 第三期交接文档（course-eco-service，2026-11-15）

> 本文件是第三期的交接入口。前两期见 `../polymarket-eco-value-chain/handoff-phase2-2026-11-15.md`（第二期）与第一期交接（已并入第二期文件）。

## 1. 本期做成了什么

第三期 = **门槛化**（主任务）+ **传播型交付**（并行项），均已落地、已入库、已提交。

| 任务 | 结果 | 位置 |
|---|---|---|
| A 门槛化 | 第二期预先承诺的「市场通道份额 >5% 则改写」从**未触发的承诺**变成**可计算的门槛**：结构性上限 ≈0.04%，两个反事实例外 σ\* = 0.385 °C、f\* = 0.015 | `paper/draft.md` §4.7、§5.3 局限 14–16、§6 结论 7 |
| A 门槛化（代码） | 新模块 `pipeline/threshold.py`，四个旋钮扫描 + 两个门槛的数值求解，48 行扫描表 | `src/course_eco_service/pipeline/threshold.py` |
| A 门槛化（产物） | `data/processed/threshold_summary.json`、`data/processed/threshold_sweep.csv`、`tables/table6_market_channel_threshold.md` | 同左 |
| D 传播型交付 | 整篇 LaTeX 稿（XeLaTeX + ctex，21 页 PDF）+ 中文 reveal.js 幻灯片（14 页），**由脚本从 `paper/draft.md` 生成** | `src/course_eco_service/export/`、`paper/latex/`、`paper/slides/` |
| 矢量图 | fig1–fig5 同时输出 PNG / SVG / PDF（PNG 逐字节不变） | `pipeline/exports.py` 的 `save_figure()` |
| 归档 | ADR 0003（accepted）、GLOSSARY 新增两条术语、A13 假设入 §3.6、本交接文档、提交 | `docs/adr/`、`GLOSSARY.md` |

## 2. 红线与不变项（务必保留）

- 第一期已交付结论**一字不改**：校准 0.296 / 0.662 / 25-of-30、四臂比较、方法四件套、§4.4 的 +51% / 0.4% / 99.2%。
- 第二期已交付结论**一字不改**：E[π] = 120.78 USD/tCO₂、价值水平 ×4.03、市场/无市场 1.5064、物理份额 0.0001%–0.0041%。
- 第三期只做加法：新章节 §4.7、新假设 A13、新局限 14–16、新结论第 7 点、新表 6。
- §4.7 的主张是**上限论 + 两个反事实例外**，不是「市场恒定无贡献」。

## 3. 第三期关键数字（全部来自 `data/processed/threshold_summary.json`）

| 量 | 值 |
|---|---|
| 基线物理通道份额（30 月均值） | 1.2216e-05 |
| 结构性上限（Dirichlet c = 0.01） | 3.7729e-04（比 5% 目标低约 133 倍） |
| dS 缩放饱和值（k = 10⁶） | 1.1153e-04（逐月解析上限中位 9.33e-05，均值口径 1.1247e-04） |
| σ\*（市场错价门槛） | 0.38467 °C（pooled 0.38705；逐月 0.3509 / 0.3886 / 0.4406） |
| σ\* 的量纲 | 1.60 个阶梯步长；12.73× 阶梯可表达的最大离散；后验 sd 的 70.8× |
| f\*（π 离散门槛） | 0.015046（pooled 0.015290） |
| f\* 的量纲 | π 的 sd 从 108.79 压到 1.637 USD/tCO₂（收窄 66.46 倍） |
| 阶梯步长中位数 | 0.24（0.19–0.32） |

## 4. 一键复现

```powershell
# 全量离线复现（第一~三期，含门槛化）
python -m course_eco_service.reproduce --snapshot data/raw/20261113T100627Z

# 附带生成 LaTeX 稿与幻灯片
python -m course_eco_service.reproduce --with-exports

# LaTeX 编译（MiKTeX，需 xelatex；生成器只写 .tex）
cd paper\latex; xelatex -interaction=nonstopmode -halt-on-error main.tex
```

- `paper/draft.md` 是**唯一真源**；`paper/latex/main.tex` 与 `paper/slides/index.html` 是生成物，不得手改。
- 幻灯片用 reveal.js 4.6.1 CDN，离线阅读见 `paper/slides/README.md`。
- 快照默认取 `data/processed/panel_summary.json` 里记录的冻结快照，不用磁盘最新（刷新快照另存为证据）。

## 5. 交付物清单（新增/改动）

- 新增：`src/course_eco_service/pipeline/threshold.py`、`src/course_eco_service/export/{__init__,latex,slides,build}.py`
- 新增产物：`data/processed/threshold_summary.json`、`data/processed/threshold_sweep.csv`、`tables/table6_market_channel_threshold.{csv,md}`
- 新增交付：`paper/latex/{main.tex,main.pdf,figures.md,README.md}`、`paper/slides/{slides.md,index.html,README.md}`
- 新增图件：`figures/fig{1..5}_*.svg`、`figures/fig{1..5}_*.pdf`
- 新增文档：`docs/adr/0003-market-channel-threshold-and-delivery-form.md`、`research/raw/threshold_probe*.{py,json,md}`
- 改动：`paper/draft.md`（§3.6 A13、§4.7、§5.3 14–16、§6 结论 7、附录 C/D/E、首页表号范围）、`paper/wording-check.md`（新增第五节）、`GLOSSARY.md`、`src/course_eco_service/reproduce.py`、`src/course_eco_service/pipeline/exports.py`

## 6. 已知限制与未核实项

1. 门槛结论随**合约结构**变化：平台若出现更细档位或连续报价，§4.7 的上限与门槛需重算（§5.3 局限 15）。
2. σ\* 与 f\* 是**模型装置**下的门槛（市场信念为 Dirichlet 后验、错价为高斯），不是平台行为的估计量。
3. 油腿仍只到「内部一致性检查」层级：第一手 CME 结算文件（2025–2026）需付费/授权，未获取（附录 E）。
4. LaTeX 转换限制：缩进公式以 `verbatim` 呈现（只有已写成 `$…$` 的公式原样透传）；`$` 的货币/数学歧义用启发式处理；≥6 列表格用 `\resizebox`；单元格内不支持 `|`。
5. 幻灯片依赖 CDN，离线环境需自带 reveal.js 副本。

## 7. 遗留工作（下一期候选）

- 若平台出现更细阶梯或连续报价：重算 §4.7（结构变了，上限与门槛都要重算）。
- 第一手 CME 结算文件到位后：把油腿从代理核对升级为一手核对，可能恢复「市场油价分布给出情景权重」的版本。
- CLOB `prices-history` 仍 403，overround 的逐日重建暂不可行。
- 论文投稿版本（Word/期刊模板）按用户决定暂缓。
