# 口径纪律落地：真值取数的五类误差检查清单与「口径 id」登记

Type: task
Status: resolved

## Question

§21 把两轮实测的共同教训写成了一条纪律：**「真值冲突」必须先排除我方取数的误差，再谈市场判错**；误差现在是**五类**：产品级（用了另一个产品）、粒度级（同一产品不同观测粒度）、时间级（窗口 / 时区 / 夏令时错位）、族别级（同一族里多套结算口径，用错族的源重建）、观测集合级（源对了，但按取数方便裁剪了观测集合）。前三则实证已落地（降水族 Seattle 6 例 → 0 例，高温族 8/30 → 0/30，7 月窗口 5 例假冲突 → 0 例），但纪律目前只写在研究笔记里。需要决断：

1. **检查清单要不要进仓库**？建议把「取真值前必须回答的五问」写成一张可勾选的清单（产品 id 对不对？观测粒度对不对？窗口与时区对不对？合同是哪个族的口径？观测集合与合同定义一致吗？），放在 `docs/agents/domain.md` 或新建 `docs/data-sources.md`，并在每个族模块的文档字符串里引用它。放哪里合适？
2. **口径 id 怎么登记**？本轮用到几个必须记住的 id：`SEWthr` / `NYCthr` / `SEAthr`（ACIS 区域产品，只能用 id 查、不能用名称查）、IEM ASOS 的 `report_type=3`（名义整点例行报文）与 `report_type=4`（离整点报文，含 specials 与离整点例行观测）；**合同判 SPECI 看报文文本首部，不看 `report_type`**、AviationWeather METAR 的「次日 + 30 小时」窗口参数、USGS FDSN 的 ET 边界偏移。要不要把这些进 `data/reference/`（例如 `data/reference/resolution_sources.json`，字段 = 合约族 / 产品 id / 粒度 / 窗口 / 备注），让取数脚本不再各写各的？
3. **真值侧要不要进包内**？票 02 定了「真值侧暂留 `research/`，包内以 `--truth` CSV 接受外部真值表」。但本轮两族的真值都要限流退避（IEM 429）、都要维护缓存（ACIS / METAR / IEM 三套），留在研究脚本里意味着包内无法自举复现。是否把「取数 + 缓存 + 口径 id」作为一个包内模块（如 `pipeline/truth_sources.py`）落地，族模块调用它？
4. **写进论文方法学到什么程度**？这条纪律对读者是有用的（它解释了为什么「真值冲突」在本项目里多为伪冲突），但也可能被视为实现细节。要不要在方法学里加一段「真值复现的五层误差」？措辞需核对 `paper/wording-check.md` 的红线。

## Notes

* 已发生的具体损失：降水族把 6 例伪冲突写进了文档与包内摘要（用了机场站代替区域产品）；高温族首轮 8/30 翻档（用了细粒度日极值代替例行整点观测）；高温族第二轮 7 月窗口 5 例假冲突（IEM `report_type=3` 裁掉了离整点例行观测）。三处都已修正并重算，文档里留有「更正」标注。
* 包内已修一处与口径无关但同源的缺陷：`pipeline/precip_family.py` 新增 `truth_bucket_index`，因为 Seattle 2026-01 的腿序被打乱（`3-4"` 排在最后），与腿序有关的查找会提前放弃。主案例 `pipeline/implied.py` 未动。
* 三个族的真值侧目前的缓存规模差异很大：ACIS 逐日（月/季尺度足够）、IEM ASOS（逐日、限流）、AviationWeather METAR（逐日、需 30 小时窗口）。若统一进包内，需要一个统一的缓存目录约定（当前 `research/_cache/` 被 gitignore，`research/raw/` 的缓存文件部分入库）。

## Answer

（2026-11-26，部分可答 —— 票 19/21 的落地把其中两条纪律变成了包内可检查的形式，但清单落点与口径 id 登记仍未决，票保持 open）

**已经落地（本次）：**

* **族别级**：包内族模块按合同的 `resolutionSource` 判定结算族（`aviationweather.gov` → aw、`weather.gov/wrh/timeseries` → ts、`wunderground.com` → wu），并把族计数、族级真值命中（wu 70/70、ts 70/70、aw 150/150）与族级读法统计分开写进摘要。**用错族的源重建**因此在包内是可查的字段，而不是靠人记。
* **观测集合级**：仍由研究侧实现（`research/raw/heat_daily_truth.py` 的 `regular_minute_rows()` 与 `FAMILY_REPORTS`），包内只以 `--truth` 外部真值表接入；包内因此**看不到**观测集合本身，只看到按口径标注的 `truth_kind`（`aw_aw_remark_max_then_convert` / `wu_wu_observed_whole_degrees` / `ts_ts_observed_whole_degrees`）——这既是票 02 的边界，也说明「观测集合级」这一条在包内**无法自证**。
* **粒度级 / 产品级 / 时间级**：本次没有新增机制。基线仍用 ACIS `maxt` 与 ERA5（粒度不同），所以气候学比较是「非同源基线」比较；模块摘要的 `estimands` 字段逐条写明每个 Brier 的比较对象，是这条纪律在**结论措辞**上的落地，而不是在**取数**上的落地。

**仍未决（本票其余部分）：**

1. 「取真值前必须回答的五问」清单落在哪里（`docs/agents/domain.md` 还是新建 `docs/data-sources.md`），以及是否在每个族模块的 docstring 里引用 —— 本次未写。
2. 口径 id 登记（`data/reference/resolution_sources.json`：合约族 / 产品 id / 粒度 / 窗口 / 备注）—— 本次未做。已知的必须登记项：IEM `report_type=3` 与 `report_type=4`、合同判 SPECI 看报文文本首部而非 `report_type`、AviationWeather METAR 的「次日 + 30 小时」窗口、ACIS 区域产品 id 只能用 id 查。
3. 真值侧（取数 + 缓存 + 口径 id）是否落地成包内模块（`pipeline/truth_sources.py`）—— 本次明确**不搬**：高温族真值要 IEM 限流退避、要三套缓存，而票 02 已定「真值侧暂留 research/」；在清单与口径 id 落地之前搬进包内，等于把口径纪律散落进包内代码。

（2026-11-26 续，第 1、2 问已决；票保持 open）

**第 1 问：清单落在 `docs/data-sources.md`（新建），不在 `docs/agents/domain.md`。** 理由：`docs/agents/domain.md` 是**领域词汇与 ADR 的消费指南**（指向 `GLOSSARY.md` 与 `docs/adr/`），而五问是**取数前的动作清单**，与 `docs/data-availability.md`（数据从哪来）、`docs/reproduce.md`（怎么跑）同属一份「怎么做事」的文档 —— 放进 domain.md 会把「动作」与「术语」混在一处。新文件含：一句话摘要、五问表（每问带本仓库的反例）、五类取数误差与已发生的损失表（含缓存键必须带口径版本）、口径 id 登记摘要表、已登记的坑 7 条（合同判 SPECI 看报文文本首部而不看 `report_type`；常规观测判据是「该站常规发布分钟」、阈值 = 当日最忙发布分钟的一半；ACIS 区域产品只能用 id 查；AWC METAR 列表默认即常规集且 `type=SPECI`/`type=METAR` 返回 400；aw 的 T 组温度格式；气候学基线非同源；ts/wu 是等价重建）、包内引用点、边界。**三个族模块的 docstring 各加一行引用**（`pipeline/temp_daily_family.py`、`pipeline/precip_family.py`、`pipeline/earthquake_family.py`；**只改 docstring，行为不变**，主案例未动）。

**第 2 问：口径 id 落 `data/reference/resolution_sources.json`。** 字段 = `convention_id` / 合约族 / 产品 id / 粒度 / 窗口 / 备注 + 证据指针（研究侧文件或文档行）+ 顶层 `known_gaps` + `status`（`active` 在用 / `part-of-pool` 只是源池的一半 / `example` 同 id 族的例子）。现有 15 条：降水 5（`SEWthr` 区域产品在用，`NYCthr` / `SEAthr` 只是同 id 族的例子，`USW00094728` 站点产品在用，Met Office Heathrow 文本在用）、地震 1（USGS FDSN count + 夏令时感知边界 + 研究重放固定 −4h 偏移只在 11 月窗口差 1 小时）、高温 5（AWC METAR 常规集、IEM `report_type=3`、IEM `report_type=4`、仓内规则 `iem_regular_minute_rule`、NWS timeseries、Wunderground 日观测）、气候学基线 3（ACIS `maxt`、Open-Meteo ERA5、USGS 2016–2025）。**代价**：`data/reference/**` 全树在 `scripts/checksums.py` 覆盖内 → 清单 **69 → 70 行（只 +1 行）**。

**第 2 问的第二次订正（2026-11-27，事实核对）**：把登记表的每条断言逐条对回源码后，改了三处事实错误 ——（a）`report_type=3` **不是** aw 族的取法：三族实际都取 `3+4`，aw 再按**常规发布分钟**筛（`FAMILY_REPORTS` 三族都是 `ALL_REPORTS`，`regular_minute_rows` 只对 aw 生效），只取 rt3 会丢韩国的半小时常规报（Seoul 2026-11-15：市场赢家档 16 °C vs 我方 15 °C）；（b）缓存目录不是 `iem_family_rt3/` + `iem_family_rt34/` 两套，而是**按 report-type 集合命名**的一套（现为 `research/_cache/iem_family_rt34/`）；（c）降水的 `Xthr` 区域 id 族里**只有 `SEWthr` 在用**（纽约走站点产品 `USW00094728`），`NYCthr` / `SEAthr` 降级为 `status: example`。同时修正了 `research/raw/heat_daily_truth.py` 的模块 docstring —— 它还写着「aw 只取 report_type=3」，与实现相反（**只改注释，行为未动**）。

**同时把「包内 = 研究侧」脚本化。** 新增 `scripts/verify_family_alignment.py`：包内 `data/processed/temp_daily_family_summary.json` 与研究侧 `research/raw/heat_daily_sample/window_*/summary.json`、`research/raw/heat_daily_family_truth/window_*/summary.json` 逐字段比对，**不一致非零退出**（已跑负例：改一个 `mean_market_brier` → `FAILED: 1 comparison(s) differ`，退出码 1）。当前 **120 项一致 / 1 项跳过**；跳过项是 ts 族（九月窗口没有研究侧价格级重放，只在结算级比对），脚本**显式报出**而不是隐藏。顺带查出并记录一处口径差异：包内 `mean_price_sum` 的分母是**自洽行**（11 月 aw 窗口 146 行），研究侧是**至少一条腿有成交的行**（同窗口 148 行）—— 差异只来自分母，所有被打分的值一致。

**仍未决：** 第 3 问（真值侧是否落成包内模块 `pipeline/truth_sources.py`）与第 4 问（写进论文方法学到什么程度，措辞需核对 `paper/wording-check.md` 的红线）**本轮不决** —— 前者与票 02 的边界一致（真值侧暂留 `research/`），后者需人工决断。另需说明：本轮把清单与口径 id 落地后，「观测集合级」这一条在包内**仍无法自证**（包内只看到按口径标注的 `truth_kind`），这一点已写进 `resolution_sources.json` 的 `known_gaps`。

（2026-11-28，第六轮续，第 3、4 问已决）

* **第 3 问：真值侧仍留 `research/raw/`，不建 `pipeline/truth_sources.py`。** 理由与票 02、票 19 一致：真值侧搬进包内会连带把外部口径漂移（USGS 目录事后修订、IEM 限流）与取数纪律一起搬进来，而本轮论文并未采用新族数字；包内继续以 `--truth` / `--climatology` 外部真值表接入，取数纪律的清单与口径 id 已在 `docs/data-sources.md` 与 `data/reference/resolution_sources.json` 两处落地。
* **第 4 问：「五层真值误差」不进论文方法学。** 理由：它是一份取数纪律清单，不是本研究的估计量；写进正文会引入「论文声称了并未使用的方法」这一风险，与 `paper/wording-check.md` 的红线冲突。本轮论文新增的内容只有读数窗口声明与读法敏感性附录（票 14），纪律清单留在仓库文档与研究记录里。
* 本轮不写 ADR：以上裁决不满足 ADR 的三个条件（难以逆转、跨系统架构影响、无可替代方案）。

（2026-12-02，第 3 问的状态更新 —— 票转 resolved）

* **第 3 问已由票 12（PR #7）满足**：2026-12-01 起 `src/course_eco_service/pipeline/truth_sources.py` 在包内重建三个族的六张真值/气候学侧表（纯标准库、手写夏令时、as-of 两列），`reproduce.py --with-truth-sources` 默认关闭、离线默认路径不变；`docs/data-sources.md` 与 `data/reference/resolution_sources.json` 的门径（第 1、2 问）此前已落地，三个族模块的 docstring 已引用清单。第 4 问按 2026-11-28 的裁决不进论文方法学。
* 本票因此无剩余未决项；口径纪律现以「文档清单 + 机器可读登记 + 包内真值重建 + export.check 数字规则」四处落地，可被检查而非人记。
