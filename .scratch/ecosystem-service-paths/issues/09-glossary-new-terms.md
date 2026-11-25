# 术语补齐：价格自洽闸门、结算落档真值、服务定价合约、事件级去重

Type: task
Status: open

## Question

本轮实测引入了四个新概念，`GLOSSARY.md` 里目前都没有。按 `docs/agents/domain.md`（术语若不在 GLOSSARY 里就是语言缺口，应补而不是绕开用词）起草并合入：

1. **价格自洽闸门 (price-coherence gate)**：在把一组互斥合约的最后成交价当作概率分布之前，必须先检查价格和是否落在 1 附近（本研究用 |Σp − 1| ≤ 0.15）；未过闸门的合约集合不得进入评分统计，只进入诊断。理由：薄簿上的「各腿最后成交价」是一个陈旧单笔成交的拼图，不是一个分布。
2. **结算落档真值 (settlement-time truth)**：合约真值取**结算时刻的发布值 / 结算落档**，而不是数据源当前的发布值；数据源在结算后对数值的修订（震级重算、指标重算）会造成与市场判定的差异，必须在重放中显式区分。温度案例见 ADR-0001，地震案例见 `research/raw/earthquake_revision_probe.json`。
3. **服务定价合约 (service-priced contract)**：以服务本身的价格（而非事件概率）结算的合约；本项目实测平台上不存在此类环境合约（24 词 / 384 事件 / 0 候选），因此 **Identifiability of WTP** 不能从市场侧绕过。
4. **事件级去重 (event-level deduplication)**：损失统计中同一场灾害事件在多个行政单元各记一次的口径问题；跨单元求和会重复计数，必须按事件去重后再进入回归。

## Notes

* 与 `.scratch/disaster-contract-startpoint/issues/04-glossary-terms.md` 的分工：该票负责灾害合约侧的结构术语（计数阶梯 / 强度阶梯 / 登陆集合 / 避免损失影子价格），本票负责本轮新增的概念。两票都改 `GLOSSARY.md`，**需协调合入顺序**（建议先合该票，再合本票，避免同文件并行冲突）。
* 现有 GLOSSARY 里有一条重复词条「Shadow price」（第 41 行与第 81 行各一次），本轮顺带核实并清理。
* 定义只写定义，不写实现细节（`GLOSSARY.md` 开头的约定）。

## Answer

（待填）
