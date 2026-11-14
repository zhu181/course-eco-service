# 提质三件套与数据刷新（执行）

Type: task
Status: resolved
Blocked by: 00

## Question

第二期的并行执行项：在不依赖上述三张决策票的前提下，把交付质量做上去，并按刷新规则更新样本。本票**没有需要决策的内容**，只有验收标准。

三项：

1. **一键复现**：把论文附录 C 的八条命令串成一个入口（`scripts/reproduce.ps1` 或 `python -m course_eco_service.reproduce`），参数化 `--snapshot`，默认取最新快照；跑完打印产物清单与关键数字摘要（与 `data/processed/*_summary.json` 对齐）。
   **验收**：从干净工作树出发，一条命令跑完后 `figures/`、`tables/`、`data/processed/` 与当前提交一致（git status 干净）。
2. **措辞通读**：按第一期既有的措辞规范（票 03 §5）逐条自查论文 §4.2、§4.4、§5.2、结论，列出**所有**可能被读成「Polymarket 给生态系统服务定价」的表述并改写；确认「市场移动中心、不贡献风险溢价」这句出现在结论与方法两处且措辞一致。
   **验收**：一份自查清单（`paper/wording-check.md`），每条含原文/改后/依据（哪条识别假设或哪条红线）。
3. **图表规范化**：`figures/` 五张图的字号、宽度统一（建议 300 dpi、单幅宽 7–8 英寸、字体 ≥9pt），图 3 功效热图放大可读性；表格列名与单位统一（USD 用科学计数法或 10¹² 量级标注，避免裸大数）。
   **验收**：`exports.py` 的设置集中到模块顶部常量；五张图重生成后与表格数字一致。

**数据刷新**（规则已由票 00 定案）：只纳入**已结算**月份；每次刷新后重跑 `exports` 并核对论文正文是否仍引用生成物（不硬编码）；若刷新改变了任何关键数字（Brier、命中率、NPV），在 `data/processed/refresh_log.md` 记一行（日期、样本 N、变化量），供论文附录 C 引用。

## Answer

（2026-11-14 定案，三项全部落地；本票无决策内容。）

**1. 一键复现**：新增 `src/course_eco_service/reproduce.py`（入口 `python -m course_eco_service.reproduce`），串联 panel → implied → persistence → calibration → sensitivity → carbon_chain → exports，参数 `--snapshot`（默认最新快照）、`--with-collect` / `--with-c3s` / `--with-storm`；跑完从 `data/processed/*_summary.json` 回读并打印正文引用的关键数字与产物清单。快照路径在记录时统一转成仓库相对路径（`as_repo_path()`），避免机器相关的绝对路径污染 `panel_summary.json` / `sensitivity_summary.json`。**GISTEMP 离线化**：`pipeline/gistemp_check.py` 增加缓存，`data/reference/GLB.Ts+dSST.txt` 入库，因此全链路可在无网络环境下重跑。**验收**：从已提交快照跑一条命令后 `data/processed/`、`figures/`、`tables/` 与提交一致（`git status` 对这些路径干净）。
   - 附带发现：`carbon_chain.py` 的 `--draws` 默认值原为 10,000，但入库产物由 **4,000**（种子固定 20261114）生成；10,000 会把 β 的方差份额从 0.0088 挪到 0.0083，与正文「β 0.9%」不符。已把默认值改回 4,000 并在正文 §3.5 同步表述（属产物与文字对齐，不是结论修改）。

**2. 措辞通读**：自查清单 `paper/wording-check.md`（逐条含原文 / 改后 / 依据）。改动集中在 §4.2、§4.4、§5.2、§6：①§4.4 开头新增**口径说明**（USD 数值 = 外部影子价格假设下的情景加权现值，不是市场对服务的定价，也不是支付意愿）；②「市场把中心情景抬高了 / 把现值中心抬高 51%」统一为「**移动了中心情景的现值**」，「几乎不改变风险的构成」统一为「**几乎不贡献风险溢价**」——结论章与结果章现用同一组短语、同一组数字；③§5.2「市场隐含分布是有效且可校准的」改为「在**档位层面与已结算结果一致**（只能排除 >20pp 量级的失准）」；④§4.2「预测市场定价」→「预测市场（对档位）定价」。第一期结论数字一律未动。

**3. 图表规范化**：`exports.py` 的设置集中到模块顶部常量 `FIG_DPI=300`、`PANEL_WIDTH=3.6`、`PANEL_HEIGHT=4.0`、`BASE_FONT_SIZE=10`、`MIN_FONT_SIZE=9`（含 `rcParams`）；五张图统一 `dpi=FIG_DPI`、字号 ≥9pt、宽度按面板数推导；图 3 功效热图单元格文字按底色深浅切换黑/白并放大到 9pt；密集的月份轴改用 `short_month()`/`thin_month_labels()` 的「YY-MM」紧凑标签（每 3 个月一个刻度、90°），并修掉三处被裁切的标题与图 1 的假图例。表格：列名带单位（「NPV risk-neutral (USD)」「gistemp_current (degC)」「implied anomaly shift (degC)」），USD 列在 Markdown 中以 ×10¹² 呈现（CSV 保留原始数值），MD 顶部注明口径。五张图重生成后与表格数字一致。

**数据刷新**：按规则只纳入已结算月份。2026-11-14 的刷新尝试因出口路由不可达失败（`gamma-api.polymarket.com` WinError 10060，属已知 HTTP 000 类问题，需 Warp VPN），**未产生半成品快照，分析层仍读原快照，N 仍为 30，论文数字不变**。尝试详情、检查清单与日志表见 `data/processed/refresh_log.md`。

**产物**：`src/course_eco_service/reproduce.py`、`paper/wording-check.md`、`data/processed/refresh_log.md`、`data/reference/GLB.Ts+dSST.txt`、`src/course_eco_service/pipeline/{exports,gistemp_check,carbon_chain}.py`、更新后的 `paper/draft.md`（附录 C 改一条命令 + MC 次数对齐）、`figures/`、`tables/`。