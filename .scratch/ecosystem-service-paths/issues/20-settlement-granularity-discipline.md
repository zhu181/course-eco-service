# 口径纪律落地：真值取数的三类误差检查清单与「口径 id」登记

Type: task
Status: open

## Question

§21 把两轮实测的共同教训写成了一条纪律：**「真值冲突」必须先排除我方取数的误差，再谈市场判错**；三类误差是产品级（用了另一个产品）、粒度级（同一产品不同观测粒度）、时间级（窗口 / 时区 / 夏令时错位）。两则实证都已落地（降水族 Seattle 6 例 → 0 例，高温族 8/30 → 0/30），但纪律目前只写在研究笔记里。需要决断：

1. **检查清单要不要进仓库**？建议把「取真值前必须回答的三问」写成一张可勾选的清单（产品 id 对不对？观测粒度对不对？窗口与时区对不对？），放在 `docs/agents/domain.md` 或新建 `docs/data-sources.md`，并在每个族模块的文档字符串里引用它。放哪里合适？
2. **口径 id 怎么登记**？本轮用到几个必须记住的 id：`SEWthr` / `NYCthr` / `SEAthr`（ACIS 区域产品，只能用 id 查、不能用名称查）、IEM ASOS `report_type=3`（例行整点观测；`report_type=4` 是 specials，会比合同口径高）、AviationWeather METAR 的「次日 + 30 小时」窗口参数、USGS FDSN 的 ET 边界偏移。要不要把这些进 `data/reference/`（例如 `data/reference/resolution_sources.json`，字段 = 合约族 / 产品 id / 粒度 / 窗口 / 备注），让取数脚本不再各写各的？
3. **真值侧要不要进包内**？票 02 定了「真值侧暂留 `research/`，包内以 `--truth` CSV 接受外部真值表」。但本轮两族的真值都要限流退避（IEM 429）、都要维护缓存（ACIS / METAR / IEM 三套），留在研究脚本里意味着包内无法自举复现。是否把「取数 + 缓存 + 口径 id」作为一个包内模块（如 `pipeline/truth_sources.py`）落地，族模块调用它？
4. **写进论文方法学到什么程度**？这条纪律对读者是有用的（它解释了为什么「真值冲突」在本项目里多为伪冲突），但也可能被视为实现细节。要不要在方法学里加一段「真值复现的三层误差」？措辞需核对 `paper/wording-check.md` 的红线。

## Notes

* 已发生的具体损失：降水族把 6 例伪冲突写进了文档与包内摘要（用了机场站代替区域产品）；高温族首轮 8/30 翻档（用了细粒度日极值代替例行整点观测）。两处都已修正并重算，文档里留有「更正」标注。
* 包内已修一处与口径无关但同源的缺陷：`pipeline/precip_family.py` 新增 `truth_bucket_index`，因为 Seattle 2026-01 的腿序被打乱（`3-4"` 排在最后），与腿序有关的查找会提前放弃。主案例 `pipeline/implied.py` 未动。
* 三个族的真值侧目前的缓存规模差异很大：ACIS 逐日（月/季尺度足够）、IEM ASOS（逐日、限流）、AviationWeather METAR（逐日、需 30 小时窗口）。若统一进包内，需要一个统一的缓存目录约定（当前 `research/_cache/` 被 gitignore，`research/raw/` 的缓存文件部分入库）。

## Answer

（待答）
