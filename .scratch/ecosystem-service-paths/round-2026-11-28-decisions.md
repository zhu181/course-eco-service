# 本轮裁决（2026-11-28）— 来源：作者对 grilling 第一、二轮 Q1–Q6 的全部确认

本文件是本轮唯一权威决策源。任何 worker 只能引用本文件的结论，不得自行扩权或改写裁决。

## 伞决策（票 18）

1. **本轮只做路线一**（零新数据源：路径 H 的上游稳健性 + 主案例读数窗口检验 = 票 14 + 票 13 的出口）。
2. **路线二**（路径 G 作为乘接形式的方法学对照）**不要求市场侧证据**，但明写「只作接口示例，不作市场证据」；本轮不实施，deferred。
3. **路线三**（路径 C 地震）服务侧**改写为终止条件**（「坡地保护服务的避免损失无法货币化」，与路径 A 同型），不另建滑坡损失函数；本轮不实施，deferred。
4. **不推荐动作**正式记录：写进 `research/ecosystem-service-contract-paths.md` 的「终止条件 / 不推荐动作」小节，**不写 ADR**（本轮不满足 ADR 三条件）。
5. **PR #2 冻结**：本轮结束后不再向 PR #2 加新路径。后续路线一/二/三与路径 J 入包各自独立 PR。

## 票 12 — 真值侧搬进包 + 校验清单

**Answer（部分）**：本轮**只做 as-of 语义**——真值表增 `as_of` / `source_checked_at` 列，并在包内/研究侧显式区分「结算落档」与「当前发布」（ADR-0001 同构）。真值侧搬进包内（`pipeline/*_truth.py` vs 统一取数层）、`scripts/checksums.py` 清单扩展、`export/check.py` 的「论文数字—产物一致」规则、气候学基线入库 —— **deferred**，触发条件不变：**论文采用该族数字**。
**状态**：deferred（本轮完成 as-of 语义部分）。

## 票 13 — 温度排名族（路径 H）是否进管线

**Answer**：**不进包内族模块**（`pipeline/temp_rank_family.py` 不建、`data/processed/temp_rank_family_*` 不建）。出口 = **上游稳健性证据**：区间问法与序数问法是否指向同一档、价格是否与问法无关（一句「问法不变性」证据），不构成独立证据、不报 p 值（§9 样本量纪律）。底档标签坑（`groupItemTitle` 仅 `Lower` ⇒ price_sum = 4.0）作为已知实现陷阱记录在 `research/`，不进包内。
**状态**：resolved。

## 票 14 — 主案例读数窗口

**Answer**：
1. 正文**显式声明读数窗口**：在合约截止时刻（`at_end_date`）读取，价格早于 GISTEMP 发布，不含结算回声；并把 `post_release` 数字（Brier 0.049195、胜者概率 0.890159）作为**回声上限**写进敏感性附录。**已发布数字一律不动**（0.295878 / 0.661906 / 30-of-30 / 气候学 1.946929 逐位不变）。
2. 读法约定固化为三档枚举：`pre_publication` / `at_end_date` / `post_publication`（后者只能作回声上限报告）；主案例默认 `at_end_date`，并输出 `window_offset_days`（endDate − 发布时刻）。中位提前 12.36 天、最大 64.34 天；唯一例外 August 2024 晚 4.87 天且两读法同价。
3. 三个未结算月份（2026-09/10/11）**不刷新**；冻结产物不动；`main_case_reading_sensitivity.py` 产物按现状处理（研究脚本不进 `data/processed/`）。
4. 发布时刻代理偏差**必须量化**并写入附录或 `research/`：快照首现时刻 ≠ 官方发布时刻（如 2024-04 的值 2024-05-11 才出现），用快照官方日期列或 NASA 发布日历比对；若代理使「endDate 在发布前」的判定偏保守，明说方向与量级。
5. 三个正反例必须一起写：正例 = 温度主案例（endDate 在发布前）；反例 = 城市降水族 `end_date`（结算印价污染，自洽率 39/51 对月末 43/51）；反例 = 温度排名族 `month_ordinal` 的 `settle` 读法（合约发布后才结束，settle 含回声）。
**状态**：resolved。

## 票 15 — 路径 G（AQI 嵌套阶梯）

**Answer**：
1. **不进包内**（不建 `pipeline/aqi_family.py`、不建 `data/processed/aqi_family_*`），理由须写明：真值 4/4 可复核，但 ① 16 条腿首笔成交全在烟雾已持续后（无事件前读法）、② 嵌套单调性 9/16 被违反（价格不构成分布）、③ 条件类比池 0/0/0/1（无基准、无校准陈述）——是**结构性失败**，不是这一次失败。
2. **嵌套单调性闸门**作为第三类价格闸门（p_by 非降 + 腿间可加），deferred 到路线二 PR。
3. AirNow 档案**不进** `data/raw/` 冻结快照系统（类型不同；若将来要进需新快照类型 + 校验清单规则），deferred。
4. 定位：**仅作方法学对照**（标量乘接 vs 对日期求和），不作成交市场证据；deferred 到路线二 PR。
5. 类比池锚点窗口 ±3 天敏感性 —— 记「无可用基线」并停止，deferred。
**状态**：deferred（Q1 的理由已定，其余随路线二）。

## 票 16 — 服务侧单位值（路径 G）

**Answer**：单位值首选**剂量反应函数**（浓度 → 死亡/发病变化，乘人群暴露与基线死亡率），因为它对应「生态系统服务（空气调节）」而不是「避免损失」；EPA PM2.5 benefit-per-ton 只作「避免损失」对照量。暴露口径：合约用区域最大日 AQI，作人口加权暴露的代理，**偏差方向 = 高估损害 ⇒ 毛值是上界**。毛值 / 服务流现值边界沿用路径 A 的终止条件（只报毛值与结构上界，不报服务流现值）。本轮不实施。
**状态**：deferred（随路线二）。

## 票 17 — 路径 I（雪族）

**Answer**：
1. 负技能对照**留 `research/`，不进正文**（单事件、单城、描述性，无 p 值）。
2. 样本量限制（§9）只写在 `research/`。
3. 第二个事件（`First snow of the 2026 season`）的复现脚本与嵌套闸门 —— deferred 到路线二 PR（与票 15 共用嵌套闸门）。
4. 第三个事件（季节累计雪 vs 常年，$5,046.78）不建 NWS CLI 解析管线 —— deferred。
**状态**：deferred（Q1/Q2 的结论已定：留 research/）。

## 票 18 — 跨路径裁决

**Answer**：见上「伞决策」五条。
**状态**：resolved。

## 票 19 — 路径 J（城市日最高温阶梯）入库边界

**Answer**：
1. **入包内**（`pipeline/temp_daily_family.py` + `collect.py` 的 Family + `reproduce.py` 默认关闭开关 + 冻结快照），但**不在 PR #2 做**，独立 PR（PR #3）；spec 保留在 `.scratch/ecosystem-service-paths/_spec_pathj_in_package.md`。
2. 真值侧**仍留 `research/raw/`**（票 02 的边界不变），包内以 `--truth` CSV 接入；口径 id（`report_type=3`、区域产品 `Xthr`、METAR 次日+30 小时窗口）登记进 `data/reference/resolution_sources.json`。
3. 服务侧**只写到「接口定义 + 单城示范」**（用市场隐含分布算逐日超额暴露概率），**不做完整服务流现值**（那需要引入外部单价并记来源与版本）。
4. **暂不进论文正文**（留 `research/` 证据）；读法是 nowcast（`day_open` 已是诚实读法），市场优势中等（132/150）须写明。
**状态**：deferred（边界已定，实施在 PR #3）。

## 票 20 — 口径纪律落地

**Answer**：
1. 五问检查清单放**新建 `docs/data-sources.md`**（不放 `docs/agents/domain.md`，那是 agent 手册），并从族模块文档字符串引用。
2. 口径 id 登记进 **`data/reference/resolution_sources.json`**，字段 = 合约族 / 产品 id / 粒度 / 窗口 / 备注。
3. 真值侧**仍留 `research/raw/`**（不建 `pipeline/truth_sources.py`），包内继续 `--truth` CSV；缓存目录约定（`research/_cache/` 被 gitignore，`research/raw/` 部分入库）在 `docs/data-sources.md` 里写明。
4. 「五层真值误差」**不进论文方法学**（本轮只写读数窗口声明）。
**状态**：resolved。

## 票 21 — 1762 个日阶梯的快照与族模块

**Answer**：deferred 到 PR #3（依赖票 19 与实测体积：快照范围、腿历史粒度、日频 vs 小时频、读法参数化、气候学基线归属、采集机制）。本轮不改任何文件。
**状态**：deferred。

## PR #2 冻结清单（本轮交付物）

- `.scratch/ecosystem-service-paths/issues/12..21` 各自的 Answer + Status。
- `.scratch/ecosystem-service-paths/map.md` 追加本轮裁决（Decisions-so-far）。
- `GLOSSARY.md` 新增词条：Reading convention、Settlement granularity、Nested monotonicity gate、Service-flow present value、Path termination condition（拆分「终止条件」一词的两种用法）。
- `research/ecosystem-service-contract-paths.md` 新增「终止条件与不推荐动作」小节。
- `paper/draft.md`：读数窗口声明 + 敏感性附录（票 14）。
- `docs/data-sources.md`（新建）、`data/reference/resolution_sources.json`（新建）、真值表 as-of 列（票 12/20）。

**不含**：路径 J 包内族模块与快照、票 12 的校验清单扩展、路线二/三的任何实现、任何新 ADR。
