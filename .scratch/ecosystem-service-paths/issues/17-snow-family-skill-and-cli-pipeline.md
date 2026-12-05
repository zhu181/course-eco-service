# 路径 I（降雪族）：技能为负的对照要不要写进论文，以及季节累积降雪那条合约的 CLI 管线

Type: task
Status: resolved
Resolved: 2026-12-01（路线二）；2026-12-04 事件 2 真值验收收口。负技能对照以一句话入正文（用户裁决修订原 Answer 1）；事件 2 结构检查已通、真值验收完成；事件 3 CLI 管线判定不可行。

## Question

第四轮扫描找到三个降雪事件（§18）。其中唯一已结算的那条（`Where will it snow first?`，5 腿划分，$74,312.15）把三件事同时做成了：

1. **真值闸干净**：ACIS `StnData?elems=snow` 逐日降雪（英寸；trace 为 `"T"`；**没有 `snowd` 元素**）+ 合同的三层并列规则（同日并列 → 当日降雪量最大 → 字母序）→ 重建赢家 Detroit，与市场结算一致；窗口必须从**市场创建**（2025-11-21）起算，否则会得出 Chicago；
2. **价格闸结构干净**：事件前最后一个读法价格和 1.029（自洽），四条腿齐全（Other 从未成交，按 0 计）；
3. **技能为负**：事件前多类 Brier **0.9427**，**差于**自建气候学 0.8600（赢家 Detroit 是次高项 0.295，Chicago 0.665）；结算前读法 0.0008，但那是 11-27 的雪已落地之后。

需要决断：

1. **要不要把「结构干净、真值干净、基准可用、市场仍无技能」写成论文里的一条对照？** 它与路径 G 互补（G：真值干净但无基准 → 无校准陈述；I：基准可用但市场更差）。两条合起来支持一句更强的表述：**通过结算闸与价格闸并不蕴含信息量**。这句话目前只散落在 §17.4 与 §18.4，要不要提到正文（需要 `paper/wording-check.md` 的措辞红线核对）？
2. **样本量边界**：路径 I 目前只有**一条**已结算事件（一城一个赢家）。若要写成对照，表述只能是「单事件、描述性」，不能给 p 值（§9 口径）。要不要在论文里显式声明这条限制，还是干脆不写、只留在 `research/`？
3. **第二个事件（`First snow of the 2026 season`，31 腿、$71,337.52、开放中，end 2026-12-04）**：每腿是「城市 × 截止日」的独立二元，且**同一城市不同截止日构成嵌套**（by Oct 31 ⊂ by Nov 15 ⊂ …）→ 需要嵌套单调性闸门（与票 15 同一个实现缺口）。它的真值还有一个额外障碍：合同把 **trace 也算作降雪**（「including trace」），而 ACIS 的 trace 记为 `"T"`、与 0 无法区分「无降雪」——**可复现性会在 trace 日上出问题**。要不要现在就为这条族写复现脚本（等 12 月结算后再验），还是等它结算后再动？
4. **第三个事件（`Which cities will get more snow than average this winter?`，5 腿、$5,046.78、end 2027-04-30）**：它是族里**唯一直接指向服务驱动量**的合约（季节累积降雪 vs 常年 → 雪水当量 → 供水），但真值需要 NWS CLI 里「SINCE JUL 1」的 OBSERVED/NORMAL（ACIS 给的是历月正常值，口径不同）→ 需要新建 CLI 文本解析管线。值不值得为 $5,046.78 成交建一条管线？如果要，NWS CLI 的历史文本档案（forecast.weather.gov 的 product 端点、IEM 的 AFOS 档案）哪一条可机器解析、能不能覆盖 2016–2025 的季节正常值？

## Notes

* 与路径 A/B/C 的关系：路径 I 是唯一一条**服务侧联系最直观、市场侧证据最负面**的降雪路径 —— 它可以说明「初雪时点作为雪水当量的代理」在市场上没有被定价出技能。
* 口径纪律（§19.4 第 1 条）在本族再次生效：窗口起点（市场创建 vs 季节开始）选错就会得出错误的赢家。
* 已排除的同族事件：`How many inches of snow in NYC on Tuesday?`（$17,700.88）描述字段只有 `qqqq` → 规则不自足 → 排除；`Where will it snow first?` 的 Other 腿成交量为 0 → 评分时按 0 计（记在 `snow_market_readings/summary.json` 的 `unpriced_legs`）。
* 已实测的数据源事实：ACIS `elems=snow` 可读（英寸）；`elems=snowd` 直接 400 → 雪深/雪水当量不可得，只能用降雪量累积代替；trace 记为 `"T"`。

## Answer

1. 负技能对照**留 `research/`，不进正文**（单事件、单城、描述性，无 p 值）。
2. 样本量限制（§9）只写在 `research/`。
3. 第二个事件（`First snow of the 2026 season`，31 腿）的复现脚本与嵌套闸门（与票 15 共用同一闸门）—— deferred 到路线二 PR。
4. 第三个事件（季节累计雪 vs 常年，$5,046.78）不建 NWS CLI 解析管线 —— deferred。

**PR #2 冻结**：本轮结束后不再向 PR #2 加新路径；路线一/二/三各自独立 PR，路径 J 的包内落地另开 PR #3。 实施随路线二（独立 PR）。

## Implementation（2026-12-01，路线二）

1. **负技能对照入正文（修订原 Answer 1）**：用户对路线二的裁决要求「负技能对照可入正文，但只能单事件、描述性，禁止 p 值」。已在 `paper/draft.md` §4.6.3 以一句话收录（Brier 0.9427 差于气候学 0.8600）。原 Answer 1「留 research 不进正文」被此裁决取代。
2. **事件 2 结构检查已通**：`research/raw/snow_event2_replay.py` → `research/raw/snow_event2_replay/summary.json`。31/31 腿、17 城；嵌套闸（容差 0.0）15/17 城自洽，Boston（−0.245）与 Buffalo（−0.1135）违反，两组价格同为 11-14 打印；价格闸 0 失败；划分闸不适用（同截止日各腿是不同城市）。
3. **trace 可复现性限制**：合同把 trace（"T"）算降雪，trace 不可测 ⇒ 脚本与产物显式标注「trace 日上可复现性有限」。
4. **事件 3 判定不可行**：forecast.weather.gov CLI 端点只留约 50 期（version 51+ → HTTP 400）；IEM AFOS `CLI<站点>` 覆盖残缺（五城六个样本窗口命中 2/6、1/6、3/6、3/6、0/6）。理由已写进研究报告 §26.5，论文不动。
5. **窗口起点**：任务书引 2026-11-21，Gamma 实测 `creationDate` = 2026-09-02T20:31:03Z；脚本用 Gamma 值并记录出入，留人审。

**遗留（2026-12-04 已收口）**：事件 2 真值验收已执行，结果见下节与研究报告 §30。

## Implementation（2026-12-04，事件 2 真值验收）

1. **脚本**：`research/raw/snow_event2_truth.py`（标准库 only，代理感知）→ `research/raw/snow_event2_replay/truth_acceptance.json`、`truth_legs.csv`、`denver_foothills_2026-11-03.csv`；并回填 `summary.json` 的 `truth_acceptance` 块，移除 `truth_acceptance_todo`。
2. **口径**：31 腿 / 17 城；ACIS `elems=snow`，窗口自 Gamma `creationDate`（2026-09-02T20:31:03Z）至各截止日；trace 计 Yes；`M` 日逐条列出并用后续 CLI `SNOWFALL / MONTH TO DATE` 对照；不重读结算后价格。
3. **结果**：真值 Yes 13、结算 Yes 14、**30/31 可重放**；1 条结算异常（Denver by November 15，KDEN 全程 0.0 却被结算为 Yes）；trace-only Yes 10；缺失日 3 腿（KMCI 11-05/06/21、KDCA 11-27）全部有 0.0 对照，0 未解释；真值嵌套违反 0。
4. **异常证据**：KDEN ACIS 逐日 0.0 至 11-15（首个 trace 11-21）；2026-10-31…11-05 的 23 份 CLIDEN 全部 0.0 或无 SNOWFALL 段；结算前最新 CLIDEN（11-03 14:29 UTC）只有 `PRECIPITATION TODAY T`、无 SNOWFALL 段；KDEN METAR 无雪编码；同日丹佛山麓 11 个 CoCoRaHS 站 T–0.2 in（合同只认 KDEN）。结论：结算不可由声明源复现，是结算端异常而非数据缺口（详见研究报告 §30.3）。
5. **论文**：§4.6 表 I 行真值闸改为「事件 2 30/31 可重放（1 腿结算与 KDEN 源不符）」；§4.6.3 路径 I 句后加一句单条异常、不作统计主张；`paper/wording-check.md` 追加「八」节自查。事件 1 的 0.9427/0.8600 与已发布数字未动。

**PR #2 冻结**：本票实施在路线二独立 PR。
