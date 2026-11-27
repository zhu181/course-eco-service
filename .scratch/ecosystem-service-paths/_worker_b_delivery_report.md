# Worker B 交付说明（本轮裁决记录）

**日期**：2026-11-28 ｜ **分支**：`feature/ecosystem-service-paths`（PR #2，本轮之后冻结） ｜ **未 commit / 未 add**

权威源：`.scratch/ecosystem-service-paths/round-2026-11-28-decisions.md`。

## 0. 改动文件清单（git diff --stat，Worker B 只碰这 12 个文件）

```
 .scratch/ecosystem-service-paths/issues/12-truth-in-package-and-checksums.md    | 11 +++++-
 .scratch/ecosystem-service-paths/issues/13-temp-rank-family-in-pipeline.md      |  9 +++--
 .scratch/ecosystem-service-paths/issues/14-main-case-reading-window.md          | 11 ++++--
 .scratch/ecosystem-service-paths/issues/15-aqi-family-nesting-and-pipeline.md    | 11 ++++--
 .scratch/ecosystem-service-paths/issues/16-service-side-unit-values.md          | 11 ++++--
 .scratch/ecosystem-service-paths/issues/17-snow-family-skill-and-cli-pipeline.md | 10 +++--
 .scratch/ecosystem-service-paths/issues/18-cross-path-decision.md               | 13 ++++--
 .scratch/ecosystem-service-paths/issues/19-temp-daily-family-in-pipeline.md     | 10 ++++--
 .scratch/ecosystem-service-paths/issues/20-settlement-granularity-discipline.md  | 10 +++--
 .scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md |  7 ++--
 .scratch/ecosystem-service-paths/map.md                                        |  4 +++
 GLOSSARY.md                                                                     | 20 +++++++++++
 research/ecosystem-service-contract-paths.md                                    | 40 ++++++++++++++++++++++
```

`paper/draft.md` 的改动属于 Worker A（读数窗口声明 + 敏感性附录），不是本 worker 的。

## 1. 十张票的新 Status 与 Answer 首段

| 票 | 新 Status | Status 下一行 | Answer 首段 |
|---|---|---|---|
| 12 | `deferred` | `Deferral: as-of 语义本轮完成（另一 worker 在 research/raw 侧加列）；真值侧搬包内与校验清单扩展延后到论文采用该族数字时（票 02 第 3 点的原触发条件）。` | **本轮只做 as-of 语义（已完成）**：真值表增 `as_of` / `source_checked_at` 列…… |
| 13 | `resolved` | `Decided: 不进包内族模块，出口是上游稳健性证据（问法不变性）；底档标签坑记在 research/，不进包内。` | **不进包内族模块**：`pipeline/temp_rank_family.py` 不建…… |
| 14 | `resolved` | `Decided: 正文声明读数窗口并把 post_release 数字只作回声上限；读法固化为三档枚举；已发布数字逐位不动。` | 1. **正文显式声明读数窗口**：在合约截止时刻（`at_end_date`）读取…… |
| 15 | `deferred` | `Deferral: Q1 理由已定（不进包内，结构性失败）；嵌套单调性闸门与「仅作方法学对照」的正文定位随路线二实施。` | 1. **不进包内**：不建 `pipeline/aqi_family.py`、不建 `data/processed/aqi_family_*`…… |
| 16 | `deferred` | `Deferral: 单位值选型与暴露口径代理已定；实施随路线二。` | 单位值首选**剂量反应函数**（浓度 → 死亡/发病变化，乘人群暴露与基线死亡率）…… |
| 17 | `deferred` | `Deferral: 负技能对照留 research/ 已定；事件 2 复现脚本与嵌套闸门随路线二。` | 1. 负技能对照**留 `research/`，不进正文**…… |
| 18 | `resolved` | `Decided: 本轮只做路线一；路线二不要求市场侧证据、只作接口示例；路线三服务侧改写为终止条件；PR #2 冻结。` | 伞决策五条：1. **本轮只做路线一**…… |
| 19 | `deferred` | `Deferral: 入包边界、真值侧归属、服务侧只到「接口定义 + 单城示范」、暂不进正文已定；实施在独立 PR #3。` | 1. **入包内**（`pipeline/temp_daily_family.py` + `collect.py` 的 Family + `reproduce.py` 默认关闭开关 + 冻结快照），但**不在 PR #2 做**…… |
| 20 | `resolved` | `Decided: 检查清单进 docs/data-sources.md，口径 id 进 data/reference/resolution_sources.json，真值侧仍留 research/raw/。` | 1. 五问检查清单放**新建 `docs/data-sources.md`**…… |
| 21 | `deferred` | `Deferral: 快照范围与腿历史粒度依赖票 19 与实测体积，随 PR #3。` | deferred 到 PR #3（依赖票 19 与实测体积……）…… |

每张票的 Answer 末尾都有一句：

> **PR #2 冻结**：本轮结束后不再向 PR #2 加新路径；路线一/二/三各自独立 PR，路径 J 的包内落地另开 PR #3。

票 12 / 16 / 17 / 20 原文件没有 `## Answer` 小节（末尾是空的 `## Comments`），Answer 追加在文件末尾；票 13 / 14 / 15 / 18 / 19 / 21 把原来的 `## Answer`\n\n（待答）整段替换掉。

## 2. `map.md`

* `Decisions-so-far` 段末追加 **一条**（未拆成多条），日期 2026-11-28：

  > **本轮裁决（2026-11-28）：本轮只做路线一，PR #2 冻结；路线二/三与路径 J 入包各自独立 PR。** 理由：路线一零新数据源……；路线二……**不要求市场侧证据**，但明写「只作接口示例，不作市场证据」……**结构性失败**……；路线三……服务侧**改写为终止条件**——「坡地保护服务的避免损失无法货币化」……**不另建滑坡损失函数**……样本量 8–13 只够描述性对照。票 12 本轮**只做 as-of 语义**……票 20 的口径纪律落地为：五问检查清单放新建的 `docs/data-sources.md`……真值侧仍留 `research/raw/`……**PR #2 冻结**……

* `In-repo modules` 段末补：`本轮未新增包内模块（路径 J 的族模块在 PR #3）。`

## 3. `GLOSSARY.md` 新增 5 条（全文）

```markdown
## Reading convention

The convention fixing **when a contract's price is read** along its own timeline. This project uses three settings: `pre_publication` (the last print before the source publishes), `at_end_date` (the contract's own end date), and `post_publication` (after the source publishes, reportable only as an echo ceiling). Reading the price "at settlement" is **not safe across families**: settlement stamps the winning leg at 1.0, so a settlement-time reading mixes settlement information into what is supposed to be a forecast. See "Price-coherence gate" and "Settlement-time truth".

## Settlement granularity

The difference in granularity between the way a contract settles and the way its truth can be read by machine — a regional-area product against an airport station, or a routine hourly observation against a daily extreme. A truth conflict must first be checked against this gap and the sampling-granularity error excluded before it may be called a market error. See "Settlement-time truth".

## Nested monotonicity gate

The second price gate, for nested ladders (a series of dated legs such as "cleared by day d"), as opposed to the partition test carried by the "Price-coherence gate". It requires the cumulative probability by date to be non-decreasing across legs and the legs to be additive. A ladder that violates it does not price a distribution, whatever its leg count. See "Price-coherence gate".

## Service-flow present value

The discounted value, over a multi-year service period, of a flow of ecosystem-service benefits. It is **not** the same framework as gross avoided loss: a gross avoided loss is an undiscounted upper bound on the benefits of a stated event or period, while a service-flow present value additionally requires a defined service area, a service period and a discount rate. In this project the service-flow present value is not estimable for the urban-precipitation path. See "Ecosystem service value" and "Path termination condition".

## Path termination condition

A condition under which a research path is closed, as opposed to a task still to be done. For example, if the gross avoided loss cannot buy the physical asset it is meant to replace, the path terminates with what is legitimately deliverable rather than with a service valuation. This is a statement about a **path**; "Service-flow present value" is the **object** whose estimability such a condition may settle. See "Service-flow present value" and "Damage function (DDF)".
```

## 4. `research/ecosystem-service-contract-paths.md` 新增 §24「终止条件与不推荐动作（2026-11-28）」

小节结构（中文，与该文件现有语言一致）：

* `### 24.1 路径 A 的终止条件：服务流现值不可估` —— 分母从未定义；最宽松组合只买得起 11,121 英亩 = 三县土地面积的 0.37%（保守口径 517 英亩 = 0.017%）；毛值是上界（同一蓄深两种损失设定差约 20 倍）→ 合法产出 = 市场隐含月度降水分布 + nowcast 读法的信息优势 + 毛避免损失上界，**不是**服务估值。
* `### 24.2 路径 C 的终止条件（本轮新定）：避免损失无法货币化` —— 不另建滑坡损失函数；仓库唯一损失函数是洪涝不是滑坡；地震族年尺度样本 8–13 → 只描述性。
* `### 24.3 不再做的事` —— 不再把 A 升为主线；不再把 B/D/E 当市场腿；不再为 G/I 扩真值工程；不再重扫服务定价词；「在结算时刻读价」不再作为跨族约定（39/51 对 43/51 的结算印价污染证据）。
* `### 24.4 读法纪律的跨族结论` —— 市场通道的有信息读法都是 nowcast，三处证据：温度主案例（0.295878 vs 0.049195）、城市降水族（月初 0/8、开盘 1/8、月末 6/8 自洽）、地震周计数族（窗口前 18/23 自洽但 Brier 0.763 对气候学 0.826）。
* 开头一句说明本节与 ADR 的关系：**本轮不写 ADR**（不满足 ADR 三条件）。

所有数字均取自既有 `research/` 笔记与本轮裁决文件，未引入新数字，未改动任何已发布数字。

## 5. 需要协调者裁决 / 注意的冲突点

1. **resolved 票的 Status 下一行用了 `Decided:` 而不是 `Deferral:`。** 任务书只给了六张 deferred 票的 `Deferral:` 文案；四张 resolved 票（13/14/18/20）本 worker 自行用了同长度的 `Decided:` 一行摘要。**若协调者要求统一前缀，改四个词即可**，正文不受影响。
2. **`GLOSSARY.md` 里没有任何混用「终止条件」的既有词条** —— 现有 28 条中根本没有终止条件类词条，所以「拆分」是**新增两条**（`Path termination condition` 与 `Service-flow present value`）而不是改既有条目；按要求**没有删除或改名任何既有词条**，只在必要处加了 `See "..."` 互引。
3. **`GLOSSARY.md` 里没有 `Gross avoided loss` 词条**，因此 `Service-flow present value` 只能用散文说明毛避免损失的关系、无法加 See 互引。建议（供协调者决定，本 worker 未擅自新增）：后续单独补一条 `Gross avoided loss`，或在 `Service-flow present value` 里明确「毛避免损失尚无词条」——**本轮未加**，因为任务书限定只新增 5 条。
4. **混用的真正位置在研究笔记而非词表**：`research/ecosystem-service-contract-paths.md` §2.5.1 的标题是「成本侧：服务流现值不可估（路径 A 的终止条件）」，把「对象不可估」与「路径终止」并置在同一标题里。建议协调者决定是否把标题改成「路径 A 的终止条件：服务流现值不可估」并加一句指向新词条的说明——**本 worker 未改**（该文件的 §2.5.1 属于既有正文，改标题会被视为改动已发布表述）。
5. **`map.md` 的 `Decisions still open` 段现在过时**：仍写着票 13/14「未答」、票 15–21「待决」。任务书对 map.md 只授权了两处改动（Decisions-so-far 追加 + In-repo modules 补句），所以本 worker **没有动这一段**。建议协调者统一刷新该段（例如把 13/14/18/20 移到已决、15/16/17/19/21 标注 deferred 及去向）。
6. **票 12 的 as-of 语义依赖另一 worker**（裁决文件写明「另一 worker 在 research/raw 侧加列」）。本 worker 只在票 12 的 Answer 里记录该事实，未写任何列名以外的新结论、未触碰 `research/raw/`。
