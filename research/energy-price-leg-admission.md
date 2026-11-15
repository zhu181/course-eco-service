# 能源价格腿（`oil_price_level`）准入评估 — 第二期票 01

> 结论一句话：**`oil_price_level` 不具备「政策与能源转型情景载体」的资格**——它有形状（只有 2 个互斥完备的月度结算价分档阶梯），但没有可审计性（免费公开序列无法核对 2026 年结算基准），且不满足第一阶段准入规则中的历史深度、期限跨度、点差三项。按第一阶段的既定阈值，该族应作为**否定证据 + 内部一致性检查**记录在案，第二期情景权重改由公开可审计序列给出。
>
> 本文回答票 01 的 **5 个问题**（族普查 / 类型定位 / 符合性协议 / 可审计性 / 可证伪阈值）。
> 原始证据在 `research/raw/`（脚本与快照，未随论文发布）；每条数值都附请求 URL、抓取日期与 JSON 字段名证据。

---

## 0. 证据基础与本次抓取状况（必读）

| 证据 | 来源 | 抓取日期 | 用途 |
| --- | --- | --- | --- |
| `research/_groups.json`（逐腿 `slug/title/token/closed/volume/liquidity/bestBid/bestAsk/start/end/res`）、`research/_table.json`（族级聚合）、`research/_universe.json.gz`（3,637 个 Gamma 事件的原始 `markets[]`） | 第一阶段快照，已提交仓库 | **2026-11-12** | 本票全部 Polymarket 数值来源 |
| `research/raw/fred_dcoilwtico_daily.csv` | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO&cosd=2023-01-01&coed=2026-11-14` | **2026-11-14** | WTI Cushing 现货日频（963 个数据行，2023-01-03 → 2026-11-11，末值 89.62） |
| `research/raw/eia_rwtc_monthly.html` | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RWTC&f=M` | **2026-11-14**（2026-11-15 复抓 HTTP 200，20,494 bytes） | WTI Cushing 现货月均（页面标题 "Cushing, OK WTI Spot Price FOB (Dollars per Barrel)"，Release Date 11/12/2026） |
| `research/raw/eia_rbrte_monthly.html` | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=M` | **2026-11-14** | Brent 现货月均（Brent 对照） |
| `research/raw/eia_rclc1_coverage.json` | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RCLC1&f=D` 与 `...&f=M` | **2026-11-15** | 近月 CL 期货结算价序列的覆盖范围核查（关键负面证据） |

**本次无法测量、明确声明为「未测」的事项（不编造）：**

1. **无法在 2026-11-14/15 重新抓取 Polymarket**：`gamma-api.polymarket.com`、`clob.polymarket.com`、`data-api.polymarket.com`、`polymarket.com` 全部返回 HTTP 000 / 超时（DNS 解析到假 IP `2001::1f0d:5f22`，属域路由问题）；代理（allorigins / codetabs / r.jina.ai）分别返回 522 / 522 / 000。按规则未做循环重试。因此本文所有 Polymarket 数值**均为 2026-11-12 第一阶段快照**，而非今日实时值。
2. **无法取得实时 CLOB 价格历史**（`/prices-history?market=<TOKEN>&interval=max&fidelity=1440`）：故**没有**实时隐含分布、**没有**结算前的历史 overround 重建、**没有**当前 live book 的成本楔子（overround）数字。本文所有 overround 只能从 2026-11-12 快照的 `bestBid/bestAsk` 求和得到。
3. **无法取得 CME 结算价原始页**：`https://www.cmegroup.com/CmeWS/mvc/Settlements/Futures/Settlements/425/FUT?tradeDate=06/30/2026&strategy=DEFAULT&pageSize=500` 与 `https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.settlements.html` → `URLError(TimeoutError(10060))`（2026-11-14、2026-11-15 两次，均超时）。
4. **Yahoo Finance CL=F 不可用**：`https://query1.finance.yahoo.com/v8/finance/chart/CL=F` → **HTTP 403**（2026-11-14、2026-11-15）；`query2` 同；stooq、Nasdaq、investing.com、barchart、WSJ、FT 的替代入口分别返回 JS 反爬门 / 403 / 仅表头。因此**「Yahoo Finance CL=F」这一常见的免费审计锚点在本环境不可用**。
5. **逐腿价格历史深度**只能引用第一阶段快照的 `hist` 字段（族级 `med_hist_days = 31.0`、最早 `earliest_hist = 2025-11-06`），无法在今日重算 `fidelity=1440` 的完整序列。

---

## 1. 问题 1：族普查（截至 2026-11-14）

### 1.1 规模、成交额、开/闭状态

数据源：`research/_table.json`（族键 `oil_price_level`）、`research/_groups.json`。

| 指标 | 数值 | 证据字段 |
| --- | --- | --- |
| 腿数 | **2,688** | `_table.json: n = 2688` |
| 不同事件标题数 | **368**（`_groups.json` 去重 `title`）；按 Gamma 事件逐个统计为 **353** 个油价事件 | `_groups.json` 去重 `title`；`_universe.json.gz` 事件计数 |
| 累计成交额 | **$326,948,828** | `volume` 求和 |
| 流动性合计 | $1,108,467 | `liquidity` 求和 |
| 未平仓（open）腿 | **74**（分布在 **12** 个未结算事件标题） | `closed == false` |
| 未平仓腿成交额 / 流动性 | $7,533,394 / **$1,107,283** | `volume` / `liquidity` |
| 已结算（closed）腿 | **2,614** | `closed == true` |
| 最早市场创建时间 | 2023-10-13T19:45:57.869Z | `start` |
| 最晚市场创建时间 | 2026-11-12T13:01:26Z | `start` |

### 1.2 点差（spread）——第一阶段头条值是**已结算残值账**的假象

用 `bestAsk − bestBid` 逐腿计算（`research/raw/oil_census2.py`）：

| 口径 | n | 中位 | p90 | max | > 0.03 的腿数 |
| --- | --- | --- | --- | --- | --- |
| 全族 | 2,688 | 0.001 | 0.001 | 1.000 | 47 |
| **仅未平仓腿** | **74** | **0.040** | **0.940** | **1.000** | **42 / 74** |
| 仅已结算腿 | 2,614 | 0.001 | 0.001 | 1.000 | 5 |

> 第一阶段报告的「中位点差 0.001」是 2,614 条**已结算腿的残值账**（结算后账面只剩 0.001 的残值）造成的统计假象。**在可交易的 live book 上，族级中位点差 0.040、42/74 条未平仓腿点差 > 0.03。** 第一阶段准入规则「未平仓腿中位点差 ≤ 0.03」在正确口径下**不通过**。

### 1.3 价格历史深度

| 指标 | 数值 | 说明 |
| --- | --- | --- |
| 族级历史长度中位 | **31.0 天** | `_table.json: med_hist_days` |
| 成交额前 20 腿的 `hist` 点数中位 | **25.5 天**（区间 6–152） | 20 个值：[6,13,15,16,16,17,22,22,22,25,26,27,31,31,32,34,34,97,130,152] |
| 族内最早历史起点 | **2025-11-06** | `earliest_hist`；**该腿是霍尔木兹海峡类地缘腿，不是价格腿** |
| 最长的价格腿历史 | 97 天（`cl-hit-high-200-by-end-of-june-677`，2026-03-04 → 2026-07-01） | `hist` 字段 |

即：**价格腿的真实历史深度中位只有 25.5 天**，远低于第一阶段要求的 90 天。

### 1.4 模板与事件级普查

由 Gamma 事件 `description`（平台规则原文，权威）与 slug 归类（`research/raw/oil_event_census.py`、`oil_basis2.py`）：

| 模板 | 事件数 | 腿数 | 成交额 | 是否价格空间的互斥完备划分 | 结算基准（平台原文） |
| --- | --- | --- | --- | --- | --- |
| `WTI_month_touch`（"What will WTI Crude Oil (WTI) hit in <Month YYYY>?"） | 8 | 263 | $155,878,067 | 否（嵌套） | Pyth（2026-04–09 为 Pyth "WTI"＝CME CL 近月；2026-10、11 为 Pyth "CLL"＝ICE Europe WTI） |
| `CL_month_end_touch`（"Will Crude Oil (CL) hit__ by end of <Month>?"） | 2 | 68 | $118,506,094 | 否（嵌套） | "official CME settlement price for the Active Month (front month) of Crude Oil (CL) futures … by the final trading day" |
| `WTI_daily_close_strike` | 143 | 1,573 | $6,961,557 | 否 | Pyth 日度 1 分钟 K 线收盘 |
| `WTI_daily_direction` | 161 | 161 | $7,281,313 | 否 | Pyth |
| `WTI_week_touch` | 33 | 507 | $3,316,376 | 否 | Pyth |
| **`CL_settle_bracket`（"What will Crude Oil (CL) settle at in <Month>?"）** | **2** | **16** | **$1,877,051** | **是（negRisk=True）** | "official CME settlement price … as it appears on the CME settlement page at the time it is first published" |
| `CL_daily_direction` / `CL_week_touch` / 其他 | 1 / 2 / 1 | 1 / 21 / 6 | $245,341 / $101,834 / $177,260 | 否 | 混合 |
| **差额（Gamma 事件普查 353 事件 / 2,616 腿 与 `_groups.json` 368 标题 / 2,688 腿之差）** | 15 | 72 | $32,603,935 | 否 | 未逐条归类（含地缘 / 产量类无价格来源腿） |
| **合计** | **353** | **2,688** | **$326,948,828** | — | — |

**只有 `CL_settle_bracket` 是温度主案例那种「档位阶梯」结构**，且仅 2 个事件、2 个已结算月份（2026-03、2026-06）。

### 1.5 结算来源：是不是 CME/NYMEX 一手结算价？——**不是族级属性**

按**规则原文（`description`）**分类（family-scoped，`research/raw/oil_basis2.py`）：

| 结算基准（规则文本） | 腿数 |
| --- | --- |
| Pyth / ICE | **2,507** |
| CME | **116** |
| 无价格来源（地缘 / 产量 / 历史新高等） | 65 |

按 Gamma `resolutionSource` **字段**统计（2,688 腿）：`pythdata.app/explore?search=WTI` 1,704；`app.pyth.com/explore?search=CLL` 718；空 81 + `null` 22；`cmegroup.com/.../light-sweet-crude.settlements.html` **48**；`pythdata.app/explore/Commodities.WTIK6%2FUSD` 23；`eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WCSSTUS1&f=W` 16；`opec.org` 7；`portwatch.imf.org` 5+2；CME quotes 页 3。

> **要点：`resolutionSource` 字段系统性低报 CME 基准（48 腿 vs 规则原文的 116 腿），因为该字段为空时平台仍按规则文本结算。** 因此族级审计必须以 `description` 为准。
> **结论：族级结算来源主体是 Pyth（≈93%），不是 CME/NYMEX 一手结算价。**「CME 一手结算可审计」只在 116 腿（占 4.3%）上成立。

### 1.6 月度可滚动性与跨年可比性

- **可滚动月度阶梯事件共 12 个**：CL touch 2026-03、CL bracket 2026-03、CL bracket 2026-06、CL touch 2026-06、WTI Apr–Nov 2026 共 8 个。
- **全族结束月份只有 15 个**：2023-12（2 腿）；2026-03（65）、04（235）、05（294）、06（401）、07（340）、08（347）、09（359）、10（400）、11（199）、12（34）；2027-01（3）、02（3）、03（5）、04（1）。
- **2024 与 2025 没有任何月度价格阶梯**；2023 只有 2 条年度型触碰腿（"Will crude oil hit $100 / $120 in 2023?"，结算源写明是 "NASDAQ's reporting on the values offered by the New York Mercantile Exchange (NYMEX)"）。
- **2027 的腿不是价格阶梯**：委内瑞拉产量、曼德海峡、历史最高价、巴拿马运河等。
- **跨月可比性被三件事破坏**：
  1. **基准在 2026-09 → 2026-10 之间换轴**：9 月 41 腿为 33 条 Pyth-WTI + 8 条 ICE-CLL 混合；10 月 35 腿、11 月 28 腿全部改为 Pyth "CLL"（ICE Futures Europe WTI Crude Futures）。规则原文差异："any Pyth 1-minute candle for the Active Month of **ICE Futures Europe** WTI Crude Futures (denoted by Pyth as 'CLL')"。
  2. **窗口约定随模板而变**：CL 事件结束于当月最后交易日（2026-03-31 / 2026-06-30T18:30Z），WTI 月度事件结束于次月月初（2026-08→09-01、2026-11→12-01）。
  3. **执行价网格逐月不同**：CL bracket 3 月 60–90 步长 5；6 月 42–84 步长 7；CL touch 3 月 40–200 步长 [5,10,20,30]、6 月 35–200 步长 [1,2,3,4,5,10,25]；WTI 月度 20–200 步长 [5,10]（7 月为 10–130、11 月为 30–160）。→ 不可直接跨月比较，必须重分箱。

### 1.7 已结算月度阶梯的**腿价之和**与成本楔子

用 Gamma `markets[].outcomePrices`（注意是 JSON 字符串，需 `json.loads`）逐腿求和（`research/raw/oil_sums.py` → `oil_settled_sums.json`）：

| 已结算阶梯 | 腿数 | Yes 腿数 | **Σ 腿价** | negRisk | 判定 |
| --- | --- | --- | --- | --- | --- |
| CL settle 2026-03 | 8 | 1 | **1.0000** | true | 真 neg-risk 分档 |
| CL settle 2026-06 | 8 | 1 | **1.0000** | true | 真 neg-risk 分档 |
| CL touch 2026-03 | 29 | 11 | 11.0000 | false | 嵌套事件，Σ≫1 **是结构性的** |
| CL touch 2026-06 | 39 | 17 | 17.0000 | false | 同上 |
| WTI touch 2026-04 | 40（39 已定价） | 19 | 19.0000 | false | 同上 |
| WTI touch 2026-05 / 06 / 07 / 08 / 09 / 10 | 30 / 27 / 33 / 29 / 41 / 35 | 13 / 6 / 13 / 8 / 18 / 15 | 13 / 6 / 13 / 8 / 18 / 15 | false | 同上 |
| WTI touch 2026-11 | 28（7 腿仍 open） | 7 | 9.9685 | false | 同上 |

**成本楔子（overround）只能在分档阶梯上定义**：由 2026-11-12 快照的 `bestBid/bestAsk` 求和，
- CL settle 2026-03：Σ bid **0.999** / Σ ask **1.007**；
- CL settle 2026-06：Σ bid **0.999** / Σ ask **1.007**；
→ 快照时点的 overround ≈ **+0.007（0.7%）**，属正常 neg-risk 定价水平。

> 按 `GLOSSARY.md` 的定义：**分档阶梯的 Σ>1 是 cost wedge（成本楔子），不是"不一致分布"；嵌套触碰阶梯的 Σ≫1 是事件嵌套的结构性结果，不能读作成本楔子，也不能读作分布。** 已结算合约的 Σ 恰为 1，历史 overround 只能由结算前价格重建——本次因 CLOB 不可达**无法重建**。

---

## 2. 问题 2：类型定位——价格量不是物理量

### 2.1 为什么"角色切换"成立

`GLOSSARY.md` 对 **Energy-price leg** 的定义是：不是可采信的物理驱动量（physical driver），但**可以作为政策链路的 proxy scenario carrier**，条件是其结算价能被公开一手序列核对（"PROVIDED its settlement price can be checked against a public primary series"）。本票的任务正是判定这个条件是否成立。

本族的实际形态是**价格量**（USD/bbl 的价格水平/路径），不是物理量（吨、桶、MW 等可加总的实物数量）。其可提供的不是"能源系统的物理状态"，而是**市场对该价格路径的信念分布**——这恰好是情景权重的语义。

因此角色切换是：**从"物理驱动量（可进入模型右端）"切换为"市场侧的情景权重来源（进入 π(scenario)）"**。切换成立的判据（本文提出，可证伪）：

**允许把一个市场价格分布用作情景权重的充要条件（全部满足才允许）：**
- **S1 完备划分**：事件是价格空间的互斥完备划分（每腿一个桶，覆盖全空间），否则读出的不是分布；
- **S2 口径可核对**：结算基准能由一个免费、公开、可机器抓取的一手序列复现（同物、同轴：同合约、同期限、同结算时点、同价格定义）；
- **S3 样本量**：至少 N 个同口径、已结算的月度阶梯（N≥6 为第一阶段最低线；本族专项要求 ≥24）；
- **S4 面板同质**：跨期不换指数、不换合约、不换窗口约定；
- **S5 时点性可处理**：分布的观测时点与情景权重所需的时点可对齐，或有明确的"从时点 t 的分布外推到期 T 的分布"的建模步骤；
- **S6 深度与流动性**：价格历史足以估计分布漂移，且未平仓簿有可用的连续报价。

**不允许（明确禁止）用作情景权重的情形：**
- 嵌套触碰阶梯（Σ≫1 结构性）→ 只能读"触及某价位的概率"，不能读分布；
- 日度方向/日度执行价（不同频、无历史）；
- 结算基准无法由公开一手序列核对的分档阶梯（本族 2026-06 即是）→ 只能作**内部一致性检查**，不得进入数值链路；
- 换轴的面板（2026-10 起 Pyth 由 CME CL 口径切到 ICE Europe 口径）→ 跨月分布不可比。

### 2.2 错配：单一时点结算 vs 持续的政策强度

这是本族最根本的语义错配，必须写进论文：

- **价格阶梯的随机变量是"某一时点的价格水平"**：`CL_settle_bracket` 结算于「当月最后交易日的近月合约官方结算价」，是一个**点态**随机变量；`touch` 阶梯结算于「窗口内是否曾触及 K」，是一个**路径的极值指示**。
- **政策强度是持续量**：碳价 / 能源转型强度是**时间积分量**（对一段时期的政策强度求和或加权平均），它与"某一天的油价"之间的映射是**积分型、且带状态依赖**的映射（例如碳价对油价的敏感度随减排强度、库存、替代弹性而变）。
- **后果**：即便价格分布完全可审计，把"单一时点价格分布"当作"持续政策强度分布"也需要一条**显式的映射假设**（本项目第二期写作中已具名为**假设 A11**：油价情景 → 碳价档位的对应，并做符号相反与弹性扰动敏感性）。**价格腿只提供映射的输入端，不提供映射本身。**因此：
  - 若研究问题是"市场对油价路径的信念"→ 价格腿直接可用（本族不满足 S1，故仍不可用）；
  - 若研究问题是"能源转型政策情景"→ 价格腿至多是**代理**，且必须附带映射假设、基差修正与基差不确定性传播；
- **进一步的不一致**：价格阶梯的窗口是"日历月"，而情景权重要求的是"政策情景的时间尺度"；本族的窗口在不同模板之间还不统一（1.6 节）。

**本族实际通过/未通过的 S 判据：** S1 仅 2 个事件通过（结构通过，样本不通过）；**S2 未通过**（见 §4）；S3 未通过（2 ≪ 24）；S4 未通过（2026-10 换轴）；S5 需要映射假设且未建模；S6 未通过（历史中位 25.5 天、live book 点差 0.040、42/74 > 0.03）。

---

## 3. 问题 3：符合性协议（与温度主案例对齐）

温度主案例**无基线**（不存在"温度的历史正常值"这种可直接对齐的物理基线；`research/method-core-evidence.md` 中 GISTEMP 1951–1980 与 pre-industrial 的 ~0.7°C 差是通约协议的第一条，指"分布形态对齐"而非"基准值对齐"）。因此油价腿的通约协议必须**逐条显式登记**，不能默认继承。

| 条目 | 温度主案例的做法 | 油价腿必须登记的内容 | 本族实测状态 |
| --- | --- | --- | --- |
| **① 窗口（window）** | 月/季/年的观测窗 vs 市场结算窗 | (a) 结算时点：**CL bracket = 当月最后交易日的官方结算价**（点态），不是月均、不是月末收盘；(b) **touch = 窗口内是否曾触及**（路径极值）；(c) 窗口起点：**每个 creation batch 各自成立**（本族 1 个事件有 5–22 个批次）；(d) 窗口终点：CL = 最后交易日 vs WTI = 次月月初 | 12 个月度阶梯事件共 5–22 批次/事件；CL touch 3 月 7 批、6 月 8 批；WTI 9 月 22 批 |
| **② 指数（index mapping）** | 站点 / 网格 → 区域代表点 | (a) **CL 近月（CME CL, active month，月底前两营业日换月）** vs (b) **WTI 现货（Cushing, EIA/FRED DCOILWTICO）** vs (c) **Brent 现货（EIA RBRTE）** vs (d) **Pyth "WTI"（= CME CL 近月）** vs (e) **Pyth "CLL"（= ICE Europe WTI）**；(f) 近月 vs 现货的 **basis/roll 修正**；(g) USD/bbl vs 其他计价 | 族级主体为 Pyth（2,507/2,688），CME 仅 116；2026-10 起换 ICE Europe 口径 |
| **③ 分布形态（distribution shape）** | 温度区间档位（等宽？归一化？） | (a) 单位 **USD/bbl**；(b) **非等宽桶**：2026-03 分档宽 5（`<$60, 60-65, 65-70, 70-75, 75-80, 80-85, 85-90, $90+`），2026-06 分档宽 7（`<$42, 42-49, 49-56, 56-63, 63-70, 70-77, 77-84, >$84`）；(c) **两端为开区间**（`$90+` / `>$84` / `<$60` / `<$42`）→ 概率质量不可截断处理；(d) 触碰阶梯的**执行价网格逐月不同、且跨批次有重复执行价**（3 月事件里 "LOW $85" 同时存在 Yes 腿与 No 腿）→ 单调性反演必须**按批次**做，不能按整事件做 | 桶宽 5 vs 7；重复执行价 1–8 个/事件；整事件反演会给出矛盾结论 |
| **④ 结算口径一致性** | — | 结算价 = "as it appears on the CME settlement page at the time it is first published"；**不含**盘中成交/高低价/买卖价/中间价；**边界值取更高档**（"If the reported value falls exactly between two brackets, then this market will resolve to the higher range bracket"） | 原文可引 |
| **⑤ 活跃月换月（roll）** | — | "the active month becomes a non-active month effective two business days prior to the spot month expiration"；WTI 规则写为 6:00 PM ET、最后交易日前两营业日 | 原文可引；这是 basis 漂移的制度来源 |

> **协议结论**：仅 ①②③⑤ 已可写全，**④ 可写全**；但协议无法"跑通"，因为没有可核对的公开一手序列（§4）。

---

## 4. 问题 4：可审计性——免费公开序列能否机器复核 CME 结算价？

### 4.1 逐个候选锚点的实测结果（2026-11-14 / 2026-11-15）

| 候选锚点 | URL | 状态 | 结论 |
| --- | --- | --- | --- |
| **EIA RCLC1（近月 CL 期货结算价）** | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RCLC1&f=D`（日/周）、`...&f=M`（月） | **HTTP 200**，日频 475,469 bytes / 2,140 个周行；月度 20,942 bytes | **物对了，但覆盖断了**：最后一周行 "2024 Apr- 1 to Apr- 5" = ["83.71","85.15","85.43","86.59","86.91"]；月度 2024 行只有 [73.86, 76.61, 80.41, 85.56]（Jan–Apr）⇒ **2024-05 起无数据，2025–2026 完全没有**。→ **无法核对 2026-03 / 2026-06 结算分档** |
| **EIA RWTC（WTI Cushing 现货月均）** | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RWTC&f=M` | HTTP 200（2026-11-14 / 2026-11-15） | 物**不对**（现货 ≠ 近月期货结算价）；仅作辅锚点。2026 年 1–10 月：60.04, 64.51, 91.38, 100.32, 102.13, 84.81, 80.46, 83.90, 97.31, 102.07 |
| **FRED DCOILWTICO（WTI Cushing 现货日频）** | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO&cosd=2023-01-01&coed=2026-11-14` | HTTP 200，963 行（2026-11-15 复抓时 timeout） | 同上：物不对；覆盖 2026 |
| **EIA RBRTE（Brent 现货月均）** | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=M` | HTTP 200 | 物不对（Brent ≠ CL）；2026 年 1–10 月：66.60, 70.89, 103.13, 117.29, 107.14, 85.40, 83.76, 91.08, 114.16, 123.93 |
| **CME 结算价原始页** | `https://www.cmegroup.com/CmeWS/mvc/Settlements/Futures/Settlements/425/FUT?tradeDate=06/30/2026&strategy=DEFAULT&pageSize=500`；`https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.settlements.html` | **超时**（2026-11-14、2026-11-15 两次） | 一手来源不可达（环境限制，非序列不存在） |
| **Yahoo Finance CL=F** | `https://query1.finance.yahoo.com/v8/finance/chart/CL=F` | **HTTP 403** | 不可用 |
| 其他 | stooq（JS 反爬门）、Nasdaq（403）、investing.com（403）、barchart（403）、FMP/twelvedata（401）、WSJ（仅表头）、FT（无表内容） | — | 均不可用作机器可核对锚点 |

> **Q4 的直接答案：不能。** 本环境内**不存在**一条同时满足"免费、公开、可引用、可机器抓取、且物与 CME 近月 CL 结算价同轴"的序列覆盖 2026 年。EIA RCLC1 是唯一物对的免费序列，但它在 **2024-04-05 停止更新**，对 2026 年的两个结算分档无能为力。

### 4.2 已结算分档阶梯的逐例核对（worked examples）

对照 `research/raw/fred_dcoilwtico_daily.csv` 与 `research/raw/eia_rwtc_monthly.html`：

**(a) 2026-03 分档**（胜出 `$90+`，$1,491,410，8 腿，negRisk=True）
- FRED DCOILWTICO 2026-03-31 收 102.86；3 月内最高 104.69 → 落在 `$90+` ✓ **一致**；
- 但 `$90+` 是**开区间上尾**，任何高于 90 的数都一致 → **不具区分力**（cannot discriminate）。
- 结论：**一致但无信息量**。

**(b) 2026-06 分档**（胜出 `$63-$70`，$385,640，8 腿，negRisk=True）
- FRED DCOILWTICO 2026-06-30 收 **70.56**；6 月内最低 **70.30**；EIA RWTC 6 月均 **84.81**。
- 现货口径落在 `$70-$77` 档，**不在胜出的 `$63-$70` 档** ⇒ 若平台结算口径与现货同轴，至少需要 **$0.56** 的基差（近月合约相对 Cushing 现货为负）才能解释；
- 而 EIA RCLC1（物对的近月结算价）**在 2026-06 无数据**，CME 原始页不可达 → **无法判定**这是"合约基差"还是"结算记录问题"。
- 结论：**公开序列无法复现** ⇒ 该分档的真值不可审计。

**(c) 2026-03 CL touch 阶梯**（29 腿，$84,160,555，CME 口径）
- 由执行价反演：HIGH $70–$100 = Yes（outcomePrices "1"），$105–$200 = No（"0"）⇒ 隐含月度**最高**结算价 ∈ [100, 110)；LOW $85/$90 = Yes、$40–$80 = No ⇒ 隐含最低 ∈ ($80, $85]。
- FRED 3 月最高 **104.69** ✓ 落在 [100,110)；最低 **71.13** ✗ 低于隐含区间 >$6.9。
- ⇒ 最高侧一致，**最低侧差 $6.9–$13.9**（结算价 vs 现货 / 换月）。

**(d) 2026-06 CL touch 阶梯**（39 腿，$34,345,539）
- 隐含最高 ∈ [75, 80)（HIGH $56–$75 Yes、$80+ No）；FRED 6 月最高 **99.76** ⇒ **高出 20+ USD**，强烈不一致。

**(e) 2026-04 WTI touch 阶梯**（40 腿，$60,617,334，Pyth 口径）
- 隐含最高 ∈ [110,115)；FRED 4 月最高 **114.58** ✓；隐含最低 ≤ $80（LOW $80/$85 均 Yes），FRED 4 月最低 **85.91** ⇒ 残差 **$0.91–$5.91**（Pyth 1 分钟 K 线 High/Low vs 日频现货收盘）。

### 4.3 逐腿复现率（按 creation batch 对齐窗口，窗口 = [腿创建日, 事件结束日]）

脚本 `research/raw/oil_batch_audit.py` → `oil_batch_audit.json`；`research/raw/oil_repro.py` → `oil_reproducibility.json`：

| 口径 | n | 一致 | 不一致 | 一致率 |
| --- | --- | --- | --- | --- |
| CL touch（CME 口径） | 68 | 65 | 3 | **95.6%** |
| WTI 月度 touch（Pyth 口径） | 262 | 237 | 25 | **90.5%** |
| 全部价格腿合计 | 330 | 302 | 28 | **91.5%** |
| CL settle bracket（分档，语义非极值检验，**此数不适用**） | 16 | 10 | 6 | — |

所有不一致都是**边界级**的：残差 ≤ $7.25，且多数 ≤ $2（例：CL HIGH 105 −7.25、CL HIGH 110 −2.25、CL LOW 70 −0.30；WTI LOW 80 −5.91、LOW 90 −4.99、HIGH 95 −4.77、LOW 85 −4.62、其余多在 −3.4…−0.01）。机制有二且**都不可通过换序列消除**：① **spot vs 近月期货的基差/换月**；② **1 分钟 K 线 High/Low vs 日频现货收盘**。

> **口径说明（避免高估失败率）**：仓库中已存在的另一版检查（`research/raw/oil_audit_output.txt`）报告"20 项子检查中 9 项不一致"。该口径把**同一事件的多个 creation batch 混在一起**做整事件执行价单调性反演，而本族的同一执行价在不同批次下结论可以相反（例：2026-03 事件的 "LOW $85" 在 2026-03-09 批次为 Yes、在 2026-03-19 批次为 No）。**按批次对齐窗口后，失败集中在边界（残差 ≤$7.25），不是结构性崩溃。** 本文的 91.5% / 95.6% / 90.5% 是可复算的批次对齐口径。

### 4.4 主张强度降级（claim-strength downgrade）

| 主张 | 原本可写的强度 | 降级后 | 理由 |
| --- | --- | --- | --- |
| 「平台结算价 = CME 近月官方结算价」 | **强断言（可机器复核）** | **中：规则文本确证，但数值不可复核** | 规则原文可引；数值核对所需的 CME 原始页/EIA RCLC1 在 2026 年不可达 |
| 「2026-03 分档结算价 ≈ $102.9」 | 精确值断言 | **弱：仅"落在 $90+ 内"** | 开区间桶，无区分力；现货 ≠ 期货 |
| 「2026-06 分档结算价 ≈ $66.x」 | 精确值断言 | **不可断言**（只能写"平台宣布 $63–$70，与公开现货序列差 ≥$0.56 且无法判定原因"） | 唯一物对的免费序列 2024-04 即断更 |
| 「触碰阶梯与公开序列 91.5% 一致」 | — | **可写（附口径说明）** | 批次对齐窗口，残差 ≤$7.25 |
| 「族级结算源是 CME 一手」 | — | **不可写（反例）** | 规则原文：CME 仅 116/2,688 腿；Pyth 2,507 腿；2026-10 起换 ICE Europe 口径 |

**总体审计判定：不成立（auditability fails）。** 该族因此**不得**作为论文中「市场侧」的真值来源，只能作**内部一致性检查 + 否定证据**。

---

## 5. 问题 5：对照第一阶段准入规则逐项达标（pass/fail）

第一阶段规则见 `research/market-strength-ranking.md` §6：族累计成交额 ≥ USD 1,000,000；≥6 条同归一化 `resolutionSource` 的腿；成交额前 20 腿的日频价格历史中位 ≥ 90 天（fidelity=1440）；面板期限跨度 ≥ 24 个月；未平仓腿中位买卖价差 ≤ 0.03。族专项：`oil_price_level` 需**同一来源（CME/EIA）的 ≥24 个月度阶梯**（第一阶段结论 PARTIAL）。

| # | 规则 | `oil_price_level` 实测 | 判定 |
| --- | --- | --- | --- |
| R1 | 族累计成交额 ≥ $1,000,000 | $326,948,828（未平仓部分 $7,533,394；最小分档事件 `cl-settle-jun-2026` 仅 $385,640） | ✅ **族通过 / 单事件不通过** |
| R2 | ≥6 条同归一化 `resolutionSource` 的腿 | 规则原文口径：CME 116 腿、Pyth 2,507 腿、eia.gov LeafHandler 16 腿；`resolutionSource` 字段口径：pythdata WTI 1,704、app.pyth CLL 718、CME settlements 48 | ✅ **通过**（但见 R3/R4 的口径警示） |
| R3 | 前 20 高成交腿的历史中位 ≥ 90 天 | **25.5 天**（族级 31.0 天；最早历史 2025-11-06 属非价格腿；最长价格腿 97 天） | ❌ **不通过**（差 3.5 倍） |
| R4 | 面板期限跨度 ≥ 24 个月 | 价格阶梯仅覆盖 2026-03…2026-12（+2023-12 的 2 条年度腿）；**2024、2025 零月度阶梯**；2027 的腿非价格 | ❌ **不通过**（15 个结束月份 ≠ 24 个月连续面板） |
| R5 | 未平仓腿中位点差 ≤ 0.03 | **0.040**（42/74 未平仓腿 > 0.03；p90 0.940） | ❌ **不通过**（头条值 0.001 是已结算残值假象） |
| R6（专项） | 同一来源的 ≥24 个月度阶梯 | CME 口径 4 个事件 / **仅 2 个不同月份**（2026-03、2026-06）；Pyth 口径 8 个事件（2026-04…11），其中 2026-10/11 换 ICE Europe 口径 | ❌ **不通过**（第一阶段 PARTIAL → 本票判定 **FAIL**） |
| R7（本票新增，审计性） | 结算价可由免费公开一手序列机器复核 | 无：CME 超时、Yahoo 403、**EIA RCLC1 止于 2024-04-05**、FRED/EIA RWTC/RBRTE 是现货非同轴 | ❌ **不通过**（决定性） |
| R8（本票新增，结构） | 存在互斥完备的月度分档阶梯可读出分布 | 2 个已结算事件（16 腿） | ❌ **不通过**（样本与结构都太薄） |

### 5.1 替代与建议

- **替代族 `gas_price_level`（第一阶段结论 FAIL，本文实测确认）**：803 腿；成交额 $3,973,138（✅ R1）；18 条未平仓腿，未平仓流动性 **$743**、未平仓成交额 $4,378；未平仓中位点差 **0.945**（17/18 > 0.03）❌ R5；族级历史中位 35.0 天 ❌ R3；结束年份 2022 / 2024 / 2026；**月度阶梯只有 5 个**（"What will Natural Gas (NG) hit in {April…August} 2026?"，14–18 腿/事件，**全部已结算**）；**完全没有任何分档（partition）/结算价档位模板** ❌ R6/R8；结算源主体为 Pyth（540 + 218 + NGDK6 21），CME 仅 9 腿。
  → **`gas_price_level` 在结构上比 `oil_price_level` 更弱**：既无分档阶梯（不能读分布），流动性也几乎为零（$743）。它不能作为 `oil_price_level` 的合格替代，只能作为"同族失败"的对照。
- **本票建议**：把 `oil_price_level` 标为 **"存在价格阶梯形态，但不可审计 → 降级为内部一致性检查/否定证据"**，不进入第二期 π(scenario) 的数值链路。
- **第二期场景权重的可行来源（承接票 02 的构造）**：用**公开可审计的 EIA RCLC1 月度近月 CL 结算价序列**作为油价历史分布源，但必须**显式披露其覆盖止于 2024-04-05**（493 个月，1983-04…2024-04，缓存于 `data/reference/eia_rclc1_monthly.csv`，首值 30.50、末值 85.56，源 URL `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m`），并把"2024-05 之后无公开近月结算价"写入局限；政策档位与油价→档位对应以显式假设（并做符号相反与弹性扰动敏感性）承载。

---

## 6. 结论（对应票 01 的 5 问）

1. **族普查**：2,688 腿 / 368 个事件标题、成交额 $326,948,828（未平仓 $7,533,394，流动性 $1,107,283）、74 未平仓 / 2,614 已结算；**live book 中位点差 0.040**（42/74 > 0.03）；价格历史中位 **25.5 天**（最早 2025-11-06 且属非价格腿）；**结算源主体是 Pyth（2,507 腿）而非 CME（116 腿）**；月度阶梯只覆盖 2026-03…12（2024/2025 零阶梯），跨月存在**换轴（2026-10 起 ICE Europe）**、窗口约定不统一、桶宽 5 vs 7；已结算分档阶梯 Σ 腿价 = **1.0000**（真 neg-risk），快照时点成本楔子 ≈ **+0.007**；触碰阶梯 Σ = 11 / 17 / 19 … 属**结构性嵌套**，不是成本楔子。
2. **类型定位**：价格量不能作物理驱动量；只有满足 S1–S6（完备划分、口径可核对、样本量、面板同质、时点处理、深度与流动性）才可作情景权重；**本族 S1/S2/S3/S4/S6 均不满足**；单一时点结算价与持续政策强度之间是**积分型、状态依赖**的映射，必须以显式假设承载（假设 A11）。
3. **符合性协议**：温度主案例无基线，故必须逐条登记 ①窗口（点态结算 vs 路径极值 vs 逐 creation batch）②指数映射（CME CL 近月 / WTI 现货 / Brent / Pyth WTI / Pyth CLL + basis-roll）③分布形态（USD/bbl、非等宽桶 5 vs 7、两端开区间、逐月执行价网格不同与批次重复执行价）④结算口径与边界归高 ⑤活跃月换月规则。
4. **可审计性**：**不成立**。唯一物对的免费序列 EIA RCLC1 **止于 2024-04-05**；CME 超时、Yahoo 403；可及序列（FRED DCOILWTICO、EIA RWTC/RBRTE）均为**现货、与近月结算不同轴**。2026-03 分档一致但无区分力（`$90+`），2026-06 分档**公开序列落在胜出档之外**（70.56 / 70.30 vs 胜出 `$63-$70`，需 ≥$0.56 基差）⇒ 主张强度全面降级；触碰阶梯按批次对齐的可复现率为 **91.5%（CL 95.6%、WTI 90.5%）**，残差 ≤ $7.25。
5. **阈值**：R1 ✅、R2 ✅、R3 ❌（25.5 天）、R4 ❌（无 2024/2025）、R5 ❌（live 0.040）、R6 ❌（CME 口径仅 2 个月度阶梯）、R7 ❌（无可审计序列）、R8 ❌（分档阶梯仅 2 个）。替代 `gas_price_level` 更弱（803 腿、$3.97M、未平仓流动性 $743、中位点差 0.945、**零分档阶梯**、月度阶梯仅 5 个且全结算）→ 不可作替代。

**净结论：不准入为「政策与能源转型情景载体」；准入为「内部一致性检查 + 否定证据」。**

---

## 附：本文新增/引用的证据文件（`research/raw/`）

| 文件 | 内容 | 产出 |
| --- | --- | --- |
| `oil_census.py` / `oil_census.json`、`oil_census2.py` | 族级与开/闭口径点差、成交额、流动性、结束月份分布 | 本票 |
| `oil_event_census.py` / `oil_event_census.json` | 事件级模板普查 | 本票 |
| `oil_basis.py`、`oil_basis2.py` | 规则原文（`description`）口径的结算基准分类；月度阶梯事件清单（腿数/批次/执行价网格） | 本票 |
| `oil_batches.py`、`oil_window.py` | creation batch 切分与窗口登记 | 本票 |
| `oil_batch_audit.py` / `oil_batch_audit.json` | 批次对齐窗口的公开序列一致性审计 | 本票 |
| `oil_repro.py` / `oil_reproducibility.json` | 逐腿复现率（330 腿，91.5%） | 本票 |
| `oil_sums.py` / `oil_settled_sums.json` | 已结算阶梯的腿级 Yes/No 计数与 Σ 腿价 | 本票 |
| `oil_open.py`、`oil_gas_detail.py` | 未平仓事件清单；`gas_price_level` 明细 | 本票 |
| `oil_final.py` | 结算日桶位核对（2026-03 / 2026-06） | 本票 |
| `eia_rclc1_coverage.json` | EIA RCLC1 覆盖范围核查（止于 2024-04-05） | 本票 |
| `fred_dcoilwtico_daily.csv`、`fred_dcoilwtico_2026.csv`、`eia_rwtc_monthly.html`、`eia_rbrte_monthly.html` | 公开现货序列快照 | 本票 / 既有 |
| `oil_audit_output.txt`、`oil_ladder_consistency.py/json`、`eia_rclc1_monthly.html`、`RCLC1m.xls` | 另一版本检查（整事件口径）与 RCLC1 快照 | 既有（口径差异见 §4.3） |

## 7. 复核（2026-11-15，VPN 可用）：按阶梯自身结算规则重做核对

### 7.1 动机

本票 §4 的核对把「touch」阶梯读成**月内最高/最低**再与公开序列比较，得到 20 项子检查 9 项不一致；§4 还指出 2026-06 的分档阶梯无法复现。两个结论都基于**读法**而不是平台自身的结算规则。本节按每条阶梯的规则原文重新核对：分档看「月末最后交易日的近月结算价落在哪一档」，触及类看「月内最后交易日是否触及/收于该执行价」。

### 7.2 数据与口径

- 平台侧：gamma-api `public-search`（查询词 8 组：oil / crude oil / crude oil settle / what will crude oil settle / WTI / WTI hit / crude oil price / oil price），命中 **133 个**事件，其中月度阶梯 **16 个**且全部 `closed=true`。
- 公开侧：**FRED DCOILWTICO 日频**（WTI 库欣现货，2026-11-11 止）与 **EIA RWTC 月均**；EIA RCLC1（近月结算价）覆盖止于 2024-04-05，只用于 2024-04 之前。
- 脚本：`research/raw/oil_settled_recheck.py`、`research/raw/probe_settle_titles.py`、`research/raw/probe_event_detail.py`；结果：`research/raw/oil_settled_recheck.json`。

### 7.3 逐条结果

| 模板 | 月份 | 胜出腿 | 公开序列参照 | 判定 |
|---|---|---|---|---|
| `monthly_settle_bracket` | 2026-02 | `$65-$70` | FRED 月末 66.96（档 65–70） | 一致 |
| `monthly_settle_bracket` | 2026-03 | `$90+` | FRED 月末 102.86（档 ≥90） | 一致 |
| `monthly_settle_bracket` | 2026-06 | `$63-$70` | FRED 月末 70.56（高出上界 0.56） | **基差容差内一致** |
| `monthly_touch_max` ×8 | 2026-03/04/05/06/07/09/10/11 | ↑$100 / ↑$105 / ↑$100 / ↑$90 / ↑$90 / ↓$80 / ↑$100 / ↑$100 | FRED 月内最高/最低 | 一致（8/8） |
| `monthly_touch_end` ×2 | 2026-03、2026-06 | ↑$100 / ↓$90 | FRED 月末与月内极值 | 一致（2/2） |
| `monthly_above_end` ×3 | 2026-02/03/06 | 上方阈值腿 | — | 规则为「月末收于上方」，非分档，不计入分档核对 |

**合计：16 个已结算月度阶梯 → 12 项一致、1 项基差容差内一致、0 项不一致；已结算分档月份 3 个。**

### 7.4 与早期审计的关系（不是矛盾，是口径不同）

- 早期「9/20 不一致」问的是：*公开序列能否重建这条阶梯的月度极值*。答案是不能——「touch ≠ 月内极值」，且公开序列与平台结算基准不同轴。
- 本节问的是：*平台按自己的规则判定得对不对*。答案是基本正确——16 条阶梯中 0 项判错。
- 两个答案都成立，且都要写进论文：**平台的判定大体正确**，但**公开序列不能替代平台阶梯**（这正是把该腿降级为内部一致性检查的原因）。

### 7.5 准入判定的更新

| 规则 | 初判（§6） | 复核后（2026-11-15） | 变化 |
|---|---|---|---|
| R3 历史 ≥ 90 天 | ❌ | ❌ | 无 |
| R4 跨度 ≥ 24 个月 | ❌ | ❌ | 无 |
| R5 open 点差 ≤ 0.03 | ❌ | ❌ | 无 |
| R6 已结算分档月份 ≥ 6 | ❌（2 个） | ❌（**3 个**） | 仍未达标 |
| R7 可审计性 | ❌ | **⚠ 部分通过（基差容差内可核对，0 项不一致）** | 主张强度上调一档 |

**结论不变：能源腿不满足准入规则，降级为内部一致性检查，不进入 π 的数值链路。** 主张强度由「规则文本确证、数值不可复核」上调为「规则文本确证 + 数值在公开代理序列的基差容差内可复核（16 条阶梯 0 项不一致）」，但仍**不可**写成「由公开序列完全核实」——严格核对需要 CME 付费/授权的原始结算文件（免费的一手近月序列 EIA RCLC1 止于 2024-04-05）。

## 8. 穷举式复核（2026-11-15，tag 爬取）

自由文本搜索有每查询 100 条的上限，可能漏检。因此对 Gamma 的 Oil(309)、crude-oil(250)、energy(404) 三个 tag 做了完整分页爬取。

| 项 | 结果 |
|---|---|
| 爬取事件数 | 610（Oil tag 604，crude-oil 2，energy 5） |
| 模板构成 | 月度结算分档 2；周度 hit 33；日度 close 142；月度 hit 11；日度结算 1；其余 421 |
| 标题含 settle / range / monthly 的事件 | 3（2026-03 月度、2026-04-08 日度、2026-06 月度） |
| 与搜索结果的并集 | 月度结算分档最多 3 个月（2026-02、2026-03、2026-06） |
| 结算核对 | 2026-03 `$90+` 一致；2026-06 `$63-$70` 在基差容差内一致（差 0.56 美元）；0 项不一致 |

**结论**：R6（月度分档阶梯 ≥ 6 个已结算月份）不通过是**终局结论**，而不是「等更多月份结算」的可执行计划——平台根本没有更多月度分档阶梯。「市场油价分布给出情景权重」这条路线关闭，情景权重只能来自公开可审计的 EIA RCLC1 序列。

证据：`research/raw/oil_bracket_census2.json`（分档逐条）、`research/raw/oil_family_census3.json`（模板普查）。
