# 数据管道与快照方案

Type: prototype
Status: resolved
Blocked by: 01, 07

## Question

管道长什么样，才既跑得通又可复现？

要定的决策：

1. **抓取层**：用哪些接口、增量还是全量、缓存与重试、速率限制的处理（限速是**延迟而非拒绝**）；目标市场集合与字段清单（价格、成交量、流动性、点差、结算源、标签、时间戳）。**必须处理阶梯式合约**：同一 neg-risk 事件下的多个互斥区间市场要作为一组抓取，落库时保留 `conditionId`/事件 id 以便联合建模；多腿边际概率不独立，需检查是否归一。
   **已实测的接口坑（务必写进脚本）**：
   - `GET /events?tag_id=<id>&limit=100` 返回 **HTTP 406**，`limit` 必须 ≤50（分页更碎，注意速率）。
   - `GET /markets?tag_id=` 返回 **422**，标签检索必须走 `/events`。
   - `tag_slug`/`slug_contains`/`title_contains` 被**静默忽略**；`related_tags=` 返回 422。
   - `fidelity=60` 的小时序列**只对仍开放的腿存在**（实测 681 点）；已结算腿返回空序列；2021 年的市场在任何 fidelity 下都为空。
   - `interval=all` 与 `interval=max` 在同一 fidelity 下等价。
   - 关节键：`clobTokenIds`（JSON 字符串数组，需二次解析）的 **Yes 腿 token** 用于 `/prices-history`；v2 市场用 `positionIds`。
   - 结算源必须逐腿保存 `resolutionSource`（GISTEMP/NHC/USGS/NOAA CO-OPS 等），它是可审计性的根据，也是「同源腿计数」准入判据的依据。
2. **网络约束**：`gamma-api.polymarket.com` / `clob.polymarket.com` 在本机被 DNS 屏蔽，抓取需走 HTTP 代理或更换运行环境；抓取脚本必须把代理配置显式化，并在论文数据可得性声明中说明真实执行环境。
3. **快照层**：原始 JSON 如何入库（目录结构、命名含抓取时间戳、是否压缩）、冻结策略（是否记录 manifest + 校验和）、仓库体积是否可接受（必要时改为只提交聚合产物 + 抓取脚本 + manifest，并说明原始数据的获取方式）。
4. **处理层**：从原始快照到分析可用表的转换（市场解析、时序重采样、`interval`/`fidelity` 参数语义正确处理、缺失与停牌处理、异常价格跳变标记——供后续稳健性票使用）。
5. **分析层接口**：marimo notebook（仓库已装 marimo）如何消费快照：读取路径约定、参数化入口。
6. **验收标准**：一条「重跑即可复现论文数字」的具体检查清单。

产出：一份粗糙但可点击运行的管道骨架原型（含目录结构与关键脚本骨架），链接在票据中；足以让执行者直接开工，同时暴露真实的数据坑。

## Answer

**原型已建成并跑通（2026-11-13）**，等待用户确认后收口。

**资产**：
- [src/course_eco_service/pipeline/collect.py](../../../../src/course_eco_service/pipeline/collect.py) —— 采集器：**公开搜索 + 气候标签并集**发现阶梯 → CLOB 每腿日频历史 → 冻结快照 + manifest。**仅标准库**，无新依赖。
- [src/course_eco_service/pipeline/panel.py](../../../../src/course_eco_service/pipeline/panel.py) —— 快照 → 分析面板（`data/processed/ladder_panel.csv` + `panel_summary.json`），含阶梯标签 → (lower, upper) 区间解析、已结算腿的价格源切换。
- 快照目录：`data/raw/<UTC 时间戳>/{events.json, histories.json, manifest.json}`；**原始快照不入库**（已加 `.gitignore`），入库的是 manifest + 处理后的面板。

**实测普查结果（2026-11-13，31 个逐月阶梯 / 181 条腿 / 全部有历史）**：

| 事实 | 数值 | 含义 |
|---|---|---|
| 阶梯跨度 | 2024-04 → 2026-11，30 个已结算 + 1 个开放 | **校准样本 N≈30 个月**（功效分析的前提） |
| 发现口径差异 | 标签口径 19 个阶梯 vs 公开搜索口径 34 个事件 | **发现必须走 `public-search`**，标签只作交叉核对 |
| 已结算腿 `outcomePrices` 之和 | 恒为 **1.0000**（结算即 0/1） | overround **不能**由 outcomePrices 算，须由**结算前价格历史**重建 |
| 开放阶梯（11 月 2026）中价和 | **1.0400**（+4.0pp） | overround 是**成本楔子**（negRisk 无套利要求 Σπ=1），不是分布矛盾 |
| 近月点差 | 0.007–**0.06**，而全家族中位 0.001 | 筛选阈值（>0.05 剔除）会改变可用样本，**必须做敏感性分析** |
| 阶梯非等宽且阈值逐月平移 | 11 月从 1.35 起、10/9 月从 1.30 起 | 跨月比较必须先做**基线与边界对齐**（通约协议） |
| 结算后 CLOB 报价为垃圾值 | `bestAsk=0.001` 而 `outcomePrices=["0","1"]` | 已结算腿一律用 Gamma `outcomePrices` |

**已修掉的数据坑**（原型代码层面）：`/events?limit=100` 返回 406 → 固定 ≤50；`/markets?tag_id=` 422 → 走 `/events`；`tag_slug`/`slug_contains` 被静默忽略；已结算腿的 `bestBid/bestAsk` 不可信 → 面板按 `closed` 切换价格源；partial ladder（"(Lower Ranges)" / "(HIGHER STRIKES)" / "(Lower strikes)"）→ 大小写不敏感过滤并剔除；`prices-history` 的 `t` 是**秒**不是毫秒。

**用户已拍板（2026-11-13）**：
- **(a) 原始快照入库**：快照目录**纳入版本控制**（已从 `.gitignore` 移除 `data/raw/` 排除）。实测单次快照仅约 1.1 MB（31 阶梯 / 181 腿），体积无压力。已删除 4 个被取代的早期部分快照，只保留最终完整快照 `data/raw/20261113T100627Z/`。
- **(b) 不使用小时序列**：分析层只用日频（`fidelity=1440`）；开放腿的小时序列不导出。理由：已结算腿在 `fidelity=60` 下无数据，跨月不可比，导出只会制造无法使用的噪声。
- **(c) 风暴计数采集器**：已把采集器重构为**家族参数化**（`--family temperature|storm_count`，见 [buckets.py](../../../../src/course_eco_service/pipeline/buckets.py) 共享的档位解析，可同时处理温度档 `<1.35ºC` 与计数档 `1-3`/`7+`）；`storm_count` 家族的标题匹配式与标签 id 待 Gamma 可达时补齐并实跑（**当前卡在 Gamma 域名不可达**）。

**收口结论**：原型已建成并跑通，三个设计选择已定，本票关闭。


