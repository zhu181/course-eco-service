# 任务（Worker A）：票 14 —— 主案例读数窗口的正文声明与敏感性附录

仓库：`D:/sources/course-eco-service`，分支 `feature/ecosystem-service-paths`（PR #2，本轮之后冻结）。
**不要 git commit，不要 git add**（协调者统一提交）。**只允许编辑 `paper/draft.md`**（如需说明性脚注可另建 `paper/` 下的新 md，但不要动 `paper/latex/**`、`paper/slides/**`）。

## 必读

- `.scratch/ecosystem-service-paths/issues/14-main-case-reading-window.md`（本票全文与已实测数字）
- `.scratch/ecosystem-service-paths/round-2026-11-28-decisions.md` 的「票 14」小节（**权威裁决**）
- `paper/draft.md`（正文源文件）
- `paper/wording-check.md`（**红线清单**，逐条对照）
- `paper/submission-check.md`（自检口径参考）
- `research/raw/main_case_reading_sensitivity.py`（数字来源脚本，只读，不要改）

## 已实测数字（不得改动、不得重算、不得四舍五入）

- 冻结快照 `data/raw/20261113T100627Z`；28 个月有 GISTEMP 首发快照，其中 27 个月合约 endDate 早于发布时刻，中位提前 **12.36** 天、最大 **64.34** 天；仅 August 2024 晚 **4.87** 天且两种读法取到同一条成交价。
- `settle`（= at_end_date，发布前）：市场 Brier **0.295878**、真值档 Brier 0.451229、胜者概率 **0.661906**、30/30 胜气候学（气候学 Brier **1.946929**）——与已发布产物逐位一致。
- `post_release`（= 发布之后）：市场 Brier **0.049195**、真值档 Brier 0.392651、胜者概率 **0.890159**、28/28 胜气候学 → 作为**回声上限**报告。

## 要交付的东西

1. **正文新增一段「读数窗口」声明**（放在方法学里描述价格读取时刻的那一处，不要新开结论节）：说明价格在**合约截止时刻**读取（读法 `at_end_date`）、该时刻早于 GISTEMP 发布、价格不含结算回声；并说明读法约定有三档（`pre_publication` / `at_end_date` / `post_publication`），后一档只能作为**回声上限**报告，不得作为市场表现陈述。
2. **新增一个敏感性附录小节**：给出 `post_release` 的数字并明确它是回声上限；结论方向是「头条数字偏保守而非被污染」。
3. **同时写出三个正反例**（这是票 14 的硬要求）：
   - 正例：温度主案例（endDate 在发布前，27/28 个月）。
   - 反例一：城市降水族的 `end_date` 读法受结算印价污染（结算把赢家腿打成 1.0），自洽率 39/51 对月末读法 43/51，Brier 0.133538 对 0.067538。
   - 反例二：温度排名族 `month_ordinal` 的 `settle` 读法（合约在发布后才结束，settle 读法含回声，0.0774 差于 release 0.1079）。
   → 由此得出可写进正文的教训：**「在结算时刻读价」这条约定跨族不安全**。
4. **发布时刻代理的偏差**：正文或附录里必须点明 `first_release_snapshot` 是「该值第一次出现在本仓库 GISTEMP 快照里的时刻」，不是官方发布时刻（例如 2024-04 的值 2024-05-11 才出现在快照里，而常规发布约在次月 8 日），因此「endDate 在发布前」的判定**方向上偏保守**（快照滞后 → 更晚出现 → 更多月份被判为发布前）；若正文里没有量化数字，写明「代理误差的量化由 `research/gistemp-release-proxy-bias.md`（另一 worker 正在写）承担」并写清量级待补的语义边界，不要编造数字。
5. **不得改动任何已发布数字**、不得改动 §4 的结论方向、不得改动既有表格与图的数字。

## 约束

- `paper/wording-check.md` 的每一条红线都要逐条对照；在你的交付说明里给出一张「红线 → 你的改动是否触碰 → 依据」对照表。若某条红线与「加一段声明」冲突，**不要自行放宽措辞**——在交付说明里指出冲突并给出两三个可选措辞，由协调者决定。
- 术语必须用仓库既有词（见 `GLOSSARY.md`）：gross avoided loss（毛避免损失）不得写成服务价值；价格自洽闸门写作 price-coherence gate；不要新造同义词。
- 不要改 `paper/latex/main.tex`、`paper/latex/main.pdf`（协调者用 `python -m course_eco_service.reproduce --with-exports` + XeLaTeX 重新生成）。
- 风格：与 `paper/draft.md` 现有行文一致；这一稿的方法学语气偏证据驱动，不要写营销式表述。

## 完成的证据

- `paper/draft.md` 的 diff（git diff 贴出新增段落原文）。
- 红线对照表。
- 明确列出「改了哪些小节标题」与「没有改动的数字清单」（至少点名 0.295878 / 0.661906 / 30-of-30 / 1.946929 未变）。
