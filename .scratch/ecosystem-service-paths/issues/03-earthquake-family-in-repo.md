# 地震周计数阶梯入库级采集与 ET 窗口口径（路径 C）

Type: task
Status: resolved
Blocked by: 04, 05

## Question

把地震周计数阶梯从一次性脚本推进为仓库链路，并固定 ET 窗口口径：

1. `earthquake_count` 是否新增为 `collect.py` 的一个 `Family`？需要同时覆盖 M5.5+ 与 M6.5+ 两个阈值族（阈值不同、档位数不同：M5.5 组 9 腿 `≤6|7|…|more than 13`，M6.5 组 7 腿 `0|1|…|more than 5`）。
2. **窗口时区是这族的命门**：合约窗口为 12:00 AM – 11:59 PM **ET**（不是 UTC）。ET 偏移随夏令时变化（2026-11-01 结束夏令时，之前 UTC−4，之后 UTC−5）。本轮第一次实现把窗口起点写成 `start + 24h + offset`，导致起点晚 20 小时、真值冲突从 5 个虚增到 9 个；修正为「起点 = start − offset，终点 = end + 1day − offset − 1s」后冲突降到 5 个。这个坑必须写进代码注释与论文附录。
3. 档位完备性检查：M5.5 组的首档是 `≤6`，`buckets.covers_continuously(allowed_gap=1, lower_end=0)` 是否把「≤6」当作含 0 的开区间处理？实测 28 个阶梯的分区检查全部通过，但要确认这是检查逻辑正确而非恰好通过。
4. 真值侧：USGS `fdsnws/event/1/query`（CSV，含 `mag`/`updated` 字段）与 `fdsnws/event/1/count`（纯整数）两个端点是否都用？count 端点快但只给总数；query 端点给出逐事件，是 `earthquake_revision_probe.py` 归因修订的必需数据。要确定主链路的真值端点与 `data/reference/` 缓存格式。
5. 年度强度阶梯（`Highest earthquake magnitude in 2026?`，7 档，成交 29,577）是否与周计数族同批入库？它的真值是年度极值重放（震级可被修订），难度高于周计数。

## Notes

* 实测：26 个已结算阶梯，真值与赢家档一致 21、冲突 5（全部在 M5.5 族，M6.5 族 0 冲突）；价格自洽 24/26，mean overround 0.068327，mean P(赢家档) 0.753488，24 个可评分阶梯中 20 个市场优于气候学（market Brier 0.427308 vs climatology 0.905）。
* 5 个冲突全部可由目录事后修订解释（`research/raw/earthquake_revision_probe.json`：5/5 冲突窗口都有事后修订候选）。**真值口径因此与 ADR-0001 一致：取结算落档，不取当前目录**；当前目录只作交叉核对。
* 本票被票 04（价格自洽闸门）与票 05（事件级洪涝损失）阻塞：前者决定什么样的价格才算分布，后者决定物理腿能否成立。

## Answer

1. **新增 `earthquake_weekly` Family**：标题规则 `^How many \d+(\.\d+)? or above earthquakes worldwide`，自由文本检索（`earthquakes worldwide` / `earthquake magnitude`），无标签。M5.5+（9 腿 `≤6|7|…|more than 13`）与 M6.5+（7 腿 `0|1|…|more than 5`）**同一 Family**，按合约各自解析档位。

2. **ET 窗口口径写进代码**：`pipeline/contract_time.py` 给出城市 UTC 偏移与夏令时规则（本机无 tzdata，手写美国/欧盟规则），`pipeline/earthquake_family.py::window_bounds` 实现「起点 = start − offset，终点 = end + 1day − offset − 1s」。模块 docstring 记录了本轮的坑：第一次把起点写成 `start + 24h + offset`，起点晚 20 小时，真值冲突从 5 个虚增到 9 个；窗口内跨夏令时结束（2026-11-01）时两个边界分别取偏移。

3. **首档 `≤6` 的处理**：`parse_count_label("≤6") → (0, 6)`，即首档含 0；`covers_continuously(allowed_gap=1, lower_end=0)` 对 `lower_end` 的判定是「首档下沿 ≤ lower_end 即通过」，因此 28 个阶梯全通过是**检查逻辑正确**而非恰好通过（首档被显式映射到 0，不是开区间）。

4. **真值端点**：主链路用 `fdsnws/event/1/count`（纯整数、快）；逐事件 query 端点保留给修订归因（`research/raw/earthquake_revision_probe.py`）。包内模块以 `--truth` CSV 接受外部真值表（`title,count,count_source`）；缓存格式与 `data/reference/` 的接入留待论文采用该族数字时再定。

5. **年度强度阶梯本批不入库**：`Highest earthquake magnitude in 2026?`（7 档，成交 29,577）的真值是年度极值重放，且震级可被事后修订（与周计数同源但难度更高），单独留待一票。

**未做**：包内模块尚未用真实快照跑过（仓库里还没有 `earthquake_weekly` 的冻结快照），当前只做了合成快照的冒烟测试（窗口边界、档位解析、六个读法的截止时刻、闸门与打分路径）。完整链路要等一次真实采集 + 冻结快照。
