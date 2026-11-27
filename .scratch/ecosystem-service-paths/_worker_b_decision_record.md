# 任务（Worker B）：本轮裁决记录 —— 票 Answer、决策台账、GLOSSARY 词条、终止条件小节

仓库：`D:/sources/course-eco-service`，分支 `feature/ecosystem-service-paths`（PR #2，本轮之后冻结）。
**不要 git commit，不要 git add**（协调者统一提交）。

**唯一权威决策源**：`.scratch/ecosystem-service-paths/round-2026-11-28-decisions.md`。不要自行改写裁决、不要扩权、不要引入新的技术结论；只做「把已定的裁决落到文件里」。

## 你可以编辑的文件（仅此四类）

1. `.scratch/ecosystem-service-paths/issues/12-*.md` … `21-*.md`（共 10 个文件）
2. `.scratch/ecosystem-service-paths/map.md`
3. `GLOSSARY.md`
4. `research/ecosystem-service-contract-paths.md`

**不要**编辑 `paper/**`、`docs/**`、`data/**`、`src/**`、`research/raw/**`、`research/*.md`（除上面第 4 项那一个文件）。有其他 worker 同时在写别的文件，别碰。

## 交付物 1：票 Answer 与状态

对 `.scratch/ecosystem-service-paths/issues/` 下的 12、13、14、15、16、17、18、19、20、21 十张票：

- 把文件末尾的 `## Answer`\n\n（待答）替换为裁决文件对应小节的内容（**压缩成可读的票级 Answer**，保留关键数字、保留「为什么」，不要整段粘贴裁决文件）。
- 把 `Status: open` 改为：`resolved`（票 13、14、18、20）或 `deferred`（票 12、15、16、17、19、21），并在 Status 下一行写一行说明，格式：
  `Deferral: <一句话说明本票哪些部分已定、剩下的部分推到哪个 PR / 为什么触发条件未满足>`。
  - 票 12：`Deferral: as-of 语义本轮完成（另一 worker 在 research/raw 侧加列）；真值侧搬包内与校验清单扩展延后到论文采用该族数字时（票 02 第 3 点的原触发条件）。`
  - 票 15：`Deferral: Q1 理由已定（不进包内，结构性失败）；嵌套单调性闸门与「仅作方法学对照」的正文定位随路线二实施。`
  - 票 16：`Deferral: 单位值选型与暴露口径代理已定；实施随路线二。`
  - 票 17：`Deferral: 负技能对照留 research/ 已定；事件 2 复现脚本与嵌套闸门随路线二。`
  - 票 19：`Deferral: 入包边界、真值侧归属、服务侧只到「接口定义 + 单城示范」、暂不进正文已定；实施在独立 PR #3。`
  - 票 21：`Deferral: 快照范围与腿历史粒度依赖票 19 与实测体积，随 PR #3。`
- 每张票的 Answer 里都要写明 PR #2 冻结的事实：路径 J 的包内落地另开 PR #3；路线一/二/三各自独立 PR。

## 交付物 2：`map.md` 的 Decisions-so-far 追加

在 `Decisions-so-far` 段末追加 **一条**（不要拆成多条），日期 2026-11-28，内容概括：路线一只做路线一；路线二不要求市场侧证据、只作接口示例；路线三服务侧改写为终止条件、不另建滑坡损失函数；票 12 本轮只做 as-of 语义；票 20 的检查清单放 `docs/data-sources.md`、口径 id 登记进 `data/reference/resolution_sources.json`、真值侧仍留 `research/raw/`；PR #2 冻结。理由要写进去（因为「为什么」是这份台账的价值所在：路线一零新数据源且修掉论文唯一已知隐患；路线二市场侧证据为结构性失败；路线三滑坡损失函数无可机器读取源且样本量 8–13 只描述性）。

同时在 map.md 的 `In-repo modules` 段末尾补一句：本轮未新增包内模块（路径 J 的族模块在 PR #3）。

## 交付物 3：`GLOSSARY.md` 新增/拆分词条

现有 28 词条，风格是英文定义、只写领域含义、不写实现细节、条目间互相 `See "..."` 交叉引用。请新增 5 条并处理一处概念拆分：

- **Reading convention** —— 读取合约价格的时刻约定；三档 `pre_publication` / `at_end_date` / `post_publication`；「在结算时刻读价」跨族不安全（结算印价会把赢家腿打成 1.0）。交叉引用 Price-coherence gate、Settlement-time truth。
- **Settlement granularity** —— 合约结算口径与可机器读取口径的粒度差异（区域产品 vs 机场站、例行整点观测 vs 日极值）；真值冲突必须先排除取数粒度误差。见 Settlement-time truth。
- **Nested monotonicity gate** —— 嵌套阶梯的第二类价格闸门（p_by 非降 + 腿间可加），与 Price-coherence gate（划分检验）并列。
- **Service-flow present value** —— 多年折现的服务流现值；与 Gross avoided loss（毛避免损失，若已有对应词条则交叉引用）不是同一框架；本项目里它对路径 A 不可估。
- **Path termination condition** —— 一条路径终止的判定条件（例如「毛避免损失买得起实物资产？」不成立 ⇒ 路径终止）；与 Service-flow present value 区分：前者是路线层面的结论，后者是估值对象。

**拆分说明**：仓库此前把「终止条件」一词同时用于「服务流现值不可估」与「路线终止」两件事，现在必须分开。若 `GLOSSARY.md` 里已有混用的词条，请在交付说明里点名，并给出你的建议（保留/改名/加 See 互引），由协调者决定是否改名。**先不要删除或改名既有词条**——只在必要处加 `See "..."` 互引。

## 交付物 4：`research/ecosystem-service-contract-paths.md` 新增小节

新增标题为「终止条件与不推荐动作」（或英文等价标题，与该文件现有语言一致；先看文件用哪种语言）的一节，内容：

- **路径 A 的终止条件**：服务流现值不可估（成本侧按英亩计价而服务侧是全市流量，分母从未定义；最宽松组合也只买得起三县土地面积的 0.37%），因此路径 A 的合法产出 = 市场隐含月度降水分布 + nowcast 读法的信息优势 + 毛避免损失上界，**不是**服务估值。
- **路径 C 的终止条件**（本轮新定）：坡地保护服务的避免损失无法货币化（不另建滑坡损失函数），与路径 A 同型。
- **不再做的事**（正式记录，避免后续会话重复提议）：不再把 A 升为主线；不再把 B/D/E 当市场腿；不再为 G/I 扩真值工程；不再重扫服务定价词；「在结算时刻读价」不再作为跨族约定。
- **读法纪律的跨族结论**：市场通道的有信息读法都是 nowcast（温度主案例、城市降水族、地震周计数族三处证据）。

## 约束

- 中文/英文语言要与各目标文件现有语言一致（`GLOSSARY.md` 与 `paper/` 是英文；`.scratch/` 与 `research/` 看现有文件）。
- 不得写入任何未在裁决文件或既有 `research/` 笔记中出现的数字。
- 不得修改任何已发布数字或结论。

## 完成的证据

- 逐文件 diff 摘要（git diff --stat + 关键段落原文）。
- 10 张票的新 Status 与 Answer 首段。
- `GLOSSARY.md` 新增 5 条的完整文本。
- 明确列出「被你判定为需要协调者裁决的冲突点」。
