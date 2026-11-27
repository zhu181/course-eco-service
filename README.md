# course-eco-service — 从预测市场价格到生态系统服务估值

本仓库是论文《从预测市场价格到生态系统服务估值》的研究代码库。核心问题：以 Polymarket 的月度全球温度异常阶梯为价格信号，
把市场隐含的概率分布沿「温度异常 → 碳汇响应 → 碳价 → 服务现值」这条链传导，得到生态系统服务价值的分布估计；
并通过第二期（影子价格改为情景函数）与第三期（市场通道门槛化）检验该链条在什么条件下成立。

全部数字来自 `data/processed/*_summary.json`，正文与表格不手工写死数值。论文手稿是唯一真源：`paper/draft.md`；
`paper/latex/main.pdf` 与 `paper/slides/index.html` 均为生成物。

## 主要结果

口径：冻结快照 `data/raw/20261113T100627Z`（31 个事件 / 181 条腿），评分单位为**已结算月份**，共 30 个月。

| 项目 | 数值 | 产物 |
|---|---|---|
| 市场 Brier 均值 | 0.295878 | `data/processed/calibration_tests.json` |
| 气候学 Brier 均值 | 1.946929 | 同上 |
| 配对差（市场 − 气候学） | −1.651050，置换检验 p = 5e-05（20000 次） | 同上 |
| 顶档命中 | 25 / 30 | 同上 |
| 真实档位上的平均概率 | 0.661906 | 同上 |
| 持续性基线 Brier / 市场胜出月数 | 0.884921 / 26（配对差 −0.589043，sign-flip p = 0.0001） | `data/processed/persistence_summary.json` |
| C3S 季节预报 Brier（硬基准） | 0.866077，市场 27 个月胜、C3S 3 个月胜 | `data/processed/c3s_summary.json` |
| CO₂ 增长对温度异常的回归斜率 β | 1.5837 ppm/°C（R² = 0.5869，n = 46，bootstrap sd 0.2112） | `data/processed/carbon_chain_summary.json` |
| 服务现值 NPV（风险中性，均值） | 5.7842e+12 USD；无市场基线 3.8388e+12 USD；比值 1.5064 | 同上 |
| 方差份额（市场信念 / β / 碳价） | 0 / 0.0088 / 0.992 | 同上 |
| 第二期情景影子价格 E[π] | 120.78 USD/tCO₂（区间 73.08–168.48），情景 NPV/一期常数价比 4.026 | `data/processed/carbon_chain_scenarios_summary.json` |
| 第三期市场通道份额 | 基线 1.22e-05，结构上限 3.77e-04；需把 π 离散度压缩到 f* = 0.015046 才达 5% 目标 | `data/processed/threshold_summary.json` |
| 敏感性矩阵 | 40 个配置，其中 2 个使平均 Brier 位移 > 0.05 | `data/processed/sensitivity_summary.json` |
| 风暴计数扩展案例 | 5 个事件，3 个可评分阶梯，4 个与官方 NOAA 计数一致，平均 overround 0.0193 | `data/processed/storm_count_summary.json` |

已知口径提醒：30 个评分月中有 6 个月的现行 GISTEMP 值已落在获胜档之外（数据修订），见 `data/processed/gistemp_check.json`。

## 环境

- Python ≥ 3.14（`pyproject.toml` 的 `requires-python`）；本仓库开发环境为 CPython 3.14.5。
- 包管理器 `uv`（本仓库锁定 0.13.8，`uv.lock` 已提交）。

```powershell
uv sync                      # 建 .venv 并以可编辑方式安装本包
.venv\Scripts\python.exe -V  # 应为 3.14.x
```

若使用仓库外的解释器直接跑脚本，需自行把 `src` 加入模块搜索路径（PowerShell）：

```powershell
$env:PYTHONPATH = "src"
```

## 一条命令复现

```powershell
.venv\Scripts\python.exe -m course_eco_service.reproduce --with-exports
```

该命令按序执行 panel → implied → persistence → calibration → sensitivity → carbon_chain → exports → 第二期
（oil_reference → scenario_map → carbon_chain_scenarios → phase2_sensitivity）→ 第三期（threshold）；
`--with-exports` 额外重生成 `paper/latex/main.tex`、生成 `paper/slides/index.html`，
并运行投稿检查 `paper/submission-check.md`（LaTeX 导出只写 `.tex`，编译 PDF 需另用 XeLaTeX，见 `docs/reproduce.md`）。默认快照取 `data/processed/panel_summary.json` 中记录的冻结快照，
因此重跑不会因为磁盘上存在更新的快照而改变已发布数字。

## 离线可用性

以下缓存已入库，完整重放**不需要联网**：

- `data/reference/GLB.Ts+dSST.txt`（NASA GISTEMP v4 表）
- `data/reference/fred_gdpdef_quarterly.csv`（FRED GDPDEF 季度平减指数）
- `data/reference/eia_rclc1_monthly.csv`（EIA 近月 CL 月度序列）
- `data/reference/co2_annmean_gl.txt`、`data/reference/co2_mm_gl.txt`（NOAA GML 大气 CO₂）
- `data/reference/c3s_climatology.json`（C3S 派生气候态）、`data/raw/c3s/`（C3S 原始下载缓存）
- `data/reference/atlantic_season_counts.json`（NOAA/NHC 季节计数）
- `data/raw/<时间戳>/`（Polymarket 冻结快照，含 `events.json`、`histories.json`、`manifest.json`）

需要联网的步骤是可选的：`--with-collect`（重新抓取 Polymarket）、`--with-c3s`（重新下载 C3S，需 CDS 凭据）、
`--with-storm`（风暴扩展案例）。逐数据集的来源、许可状态与存放位置见 `docs/data-availability.md`。

## 目录结构

```
src/course_eco_service/    pipeline/ 各阶段脚本；analysis/ 分析库；export/ LaTeX、幻灯片与投稿检查
data/raw/                  冻结的原始快照（Polymarket 事件与腿价历史）
data/reference/            离线参考缓存（外部数据）+ CHECKSUMS.sha256
data/processed/            面板、隐含分布、评分与各期 summary JSON/CSV
figures/ tables/           生成的图与表
paper/                     draft.md（唯一真源）、latex/、slides/、submission-check.md
docs/                      reproduce.md、data-sources.md、data-availability.md、adr/、agents/
scripts/checksums.py       生成/校验 SHA-256 清单
research/                  研究笔记与原始抓取证据（不进论文正文）
```

## 校验数据完整性

```powershell
.venv\Scripts\python.exe scripts\checksums.py          # 重算并写入 data/reference/CHECKSUMS.sha256
.venv\Scripts\python.exe scripts\checksums.py --check  # 校验现有清单（不一致返回非零）
```

清单覆盖 `data/raw/**`、`data/reference/**`（不含清单自身）、`figures/**`、`tables/**` 与
`data/processed/` 中的已提交 summary JSON；当前共 67 个文件（具体数量以脚本实际输出为准）。

## 参考文献

文献清单的唯一真源是 `paper/draft.md` 的「参考文献」一节（GB/T 7714-2015 数字制，正文以 `[n]` 标注）；
排版结果见 `paper/latex/main.pdf` 的「参考文献」。投稿前的一致性检查由
`python -m course_eco_service.export.check` 执行，报告写入 `paper/submission-check.md`。

## 术语与决策记录

领域术语见根目录 `GLOSSARY.md`；设计决策见 `docs/adr/`。协作与问题跟踪规则见 `AGENTS.md` 与 `docs/agents/`。
