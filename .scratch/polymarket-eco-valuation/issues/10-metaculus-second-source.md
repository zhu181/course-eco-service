# Metaculus 作为第二概率源：API 可行性与问题对齐

Type: research
Status: resolved
Blocked by: -

## Question

能否把 Metaculus 作为第二条概率来源引入本研究，用来做「官方实测分布 vs Metaculus 人群预测 vs Polymarket 市场隐含概率」的**三方对照**？本票要验证技术可行性与数据对齐方案。

要回答：

1. **API 可行性**：Metaculus 的公开/半公开接口有哪些（REST v2 `api2/questions/`、单题详情、预测时间序列、聚合口径字段）、是否需要鉴权、速率限制、能否取到**社区预测的历史时间序列**（而非只有当前值）。列出实测可用的端点、参数与响应样例。特别确认时间序列的取法——图表所用的中位/均值聚合序列从哪个端点取、聚合口径有哪些（median / mean / trimmed / weighted）、历史最早能回溯到什么时候。
2. **条款与再分发**：Metaculus 的 API 使用条款、速率要求、以及**在课程论文中引用与再分发其数据**是否被允许；有无官方导出/归档机制（如公开数据快照、Data Explorer）。
3. **气候问题的清单与对齐**：Metaculus 上有哪些与本研究驱动量对应的开放/已结题问题（全球温度异常与年度纪录、ENSO/El Niño 强度、飓风与登陆、极端降水、海平面、干旱、海洋热浪等），给出 question id、标题、结算口径（resolution criteria）、当前预测与历史深度。
4. **与 Polymarket 的逐题对齐方案**：对每个候选物理量，列出**可对齐的 Polymarket 合约**（事件/腿/slug/结算源）与 Metaculus 问题，指出：物理量是否同一、分辨率定义是否可比（时间窗口、单位、基准）、可否直接比较概率或需重标定（例如年度 vs 季节窗口）。给出一份**可直接对齐的问题配对表**，并说明哪些配对因口径不可比而被排除。
5. **新增的可检验命题**：基于能对齐的配对，列出 3–5 个可形式化的对照命题（例如「市场隐含概率相对人群中位预测更接近官方实测分布」「点差窄的市场其概率更接近实测」），并注明每个命题需要什么数据。

## Answer

资产：[research/metaculus-as-second-source.md](../../../../research/metaculus-as-second-source.md)（含对齐表 12 行、5 条可检验命题、条款摘录与 URL）。

**1. 可达性**：Metaculus REST API **可达但全线鉴权**。`/api2/questions/`、`/api2/posts/`、`/api2/questions/<id>/forecasters/`、`/api2/aggregations/`、`/api2/tags/`、以及新版 `/api/` 前缀，匿名访问一律 **HTTP 403**，响应体为「The API is only available to authenticated users… use your API token」。`api.metaculus.com` 不解析。HTML 页另有 Cloudflare 人机挑战（403 "Just a moment…"）。**无匿名读取**。可取到的权威规格是仓库内的 `https://raw.githubusercontent.com/Metaculus/metaculus/main/docs/openapi.yml`（部署版 swagger 抓不到）。

**2. 聚合历史（关键阻塞）**：Community Prediction 是**按新鲜度加权的中位数**（FAQ + 后端 `utils/the_math/aggregations.py` 的 `RecencyWeightedAggregation`/`UnweightedAggregation` 均混入 `MedianAggregatorMixin`；模型校准的 Metaculus Prediction 自 2024-11 已弃用）。API 上取历史的正确姿势是 `GET /api/posts/?with_cp=true&include_cp_history=true`，取 `aggregations[method].history[]`。但 openapi.yml 明文规定：**「aggregations.*.history, and all other aggregation methods -> Never (Unrestricted accounts only)」**；`aggregations.*.latest` 在非授权项目上为 null；普通气候题上聚合字段整体为 null，且**查询参数无法覆盖此限制**。免费受限账号只能拿到题目元数据、（开放期间的）描述与结算标准、`my_forecasts`，**拿不到聚合值，更拿不到历史**。拿到历史只有三条路：Data Needs Form 申请 **Unrestricted** 层级、加入某个项目（顺带解锁 `/api/data/download/` 与 per-post CSV 下载）、或 Bot Benchmarking 层级（projects 32977/32979，注意其中的 AI/ML 条款）。速率限制**全网未公布数值**，只有「request throttling」措辞。

**3. 对齐表（12 行）**：覆盖 8 个 Metaculus 气候题（枚举 30+）与 4 个显式缺口行。判定结果：**0 个完全可比（A）、4 个部分可比（B）、6 个不可比（C）**。部分可比的主因是**基线不同**（GISTEMP 1951–1980 vs 工业化前 1850–1900）、**窗口不同**（月度 vs 年度）、**指数不同**（Nino3.4 周 SSTA vs 峰值 RONI；命名风暴 TS+ vs 飓风 ≥64kt）、**对象形态不同**（阶梯 CDF vs 连续预测分布）。最好的三对：① Metaculus 45324/45108（Nino3.4，已结算 2.7 / above_upper_bound +2.6）↔ Polymarket `will-the-2026-27-el-nino-be-the-strongest-on-record`（0.63，$16,815，liq $2,184）与 peak-RONI 阶梯腿（0.05/0.32/0.61），同为 NOAA CPC 但指数不同（B）；② Metaculus 45281「2026 大西洋命名风暴数」（已结算 5）+ 45795「≥6 个」（已结算是）↔ Polymarket 2026 风暴数阶梯腿（1–3: 0.9815，4–6: 0.0135，7+: 0.0005），同为 NHC 但计数单位不同（B）；③ Metaculus 41165「2026 全球温度异常？」（CP 1.48 °C，707 位预测者，2027-01-01 关闭）↔ Polymarket `october-2026-temperature-increase-c-20260928t160000000z` 的 6 条 GISTEMP 腿（如 >1.49 °C 报价 0.925，每腿流动性约 $2.4k），同族但**月度 vs 年度 + 基线不同 + 阶梯 vs 连续**（B），且 41165 的结算标准在无 token 时**未能核实**（仅 21095 确认基于 GISTEMP）。

**4. 五条可检验命题**：P1 市场 vs 人群在已结算配对上的对数分/CRPS 评分；P2 **基线换算足以反转排名**；P3 Polymarket 点差可预测人群-市场分歧；P4 流动性是「可三方对齐市场」的约束性瓶颈；P5 结算源匹配的 Metaculus 题比源不匹配的更准确。

**5. 条款（Last Modified 2026-09-21）**：非商业学术使用**允许**但须走 licensed API（禁止 API 之外的自动抓取）；API 页附加「数据不得用于训练、评估或以任何方式创建/开发 AI/ML 模型或算法，未经书面许可；任何商业使用需另签书面协议」；**引用与再分发不被允许**——「No materials from the Service may be copied, reproduced, modified, republished, downloaded, uploaded, posted, transmitted, or distributed in any form… without Metaculus's prior written permission」，无研究豁免、无 CC 许可、无仅署名例外。这直接约束论文的数据可得性声明：**不得把 Metaculus 数据存入仓库**，数值引用前需取得书面许可。

**6. 由此得到的一个方法学结论（对本研究反而有利）**：即便拿到完整 API，跨平台对同一物理量的预测**默认不可通约**（基线、窗口、指数、分布形态四项错配），且 0 个配对完全可比。因此「让不同平台的概率可通约」本身就是本研究可以主张的方法贡献——一张**通约协议**（基线换算 + 窗口对齐 + 指数映射 + 阶梯↔分布映射）本身就是论文方法章的骨架。

**对路线的影响**：Metaculus **不能**作为「顺手加一个数据源」。它要么走（注册 + token + Data Needs Form/项目授权 + 引用许可）这条带审批与时限的路径，要么降级为**描述性提及 + 方法学对照的存在性证明**（只写题号、标题、URL、日期，不落库、不引用数值），并把「三方通约协议」作为方法贡献独立成立。

**抓取约束（2026-11-12）**：本机已切到 TUN 代理，`gamma-api`/`clob.polymarket.com` 直连可用；Metaculus 域名的直连可达性需先实测（`www.metaculus.com`、`api.metaculus.com`）。探测请先用一条最小请求确认可达性，再决定走直连还是代理。
