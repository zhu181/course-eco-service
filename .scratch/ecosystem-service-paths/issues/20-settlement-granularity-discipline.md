# 口径纪律落地：真值取数的五类误差检查清单与「口径 id」登记

Type: task
Status: open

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
