# 气候驱动市场强度排序

Type: research
Status: resolved
Blocked by: -

## Question

既然路线已定「**市场腿强度优先**」，就必须先把候选驱动量家族的市场强度量化排序——否则「服务落点」只是凭印象选。

要回答：

1. **按家族统计**：对每个候选驱动量家族（全球温度异常阶梯、厄尔尼诺/ENSO、飓风登陆/强度、极端降水/洪水、山火、海平面、干旱/干旱指数、海洋热浪、电价/天然气价、油价），统计 Polymarket 上的：市场数（按事件与按腿）、累计成交量、当前流动性、买卖点差、结算状态（已结算/开放）、**价格历史深度**（最早可回溯时间、可用粒度）。
2. **排序口径**：给出「市场腿强度」的可比指标（例如：成交额 + 流动性 + 点差 + 历史深度 + 是否重复出现/可滚动），并明确各家族的**可重复性**——一次性事件（如单场飓风）市场腿难以滚动使用，而可周期重复的家族（每年温度阶梯、每月油价）才能支撑时间序列研究。
3. **与生态系统服务的可对接性**：每个强市场家族对应哪些**可被气候驱动改变**的生态系统服务（列出候选，并标注该服务货币化方法的成熟度：InVEST 类 / 灾害损害函数 / 自然资本核算 / 影子价格），以及外部可得的损害函数与基线数据（全球/中国口径）。
4. **可证伪门槛**：每个家族在什么证据强度下才值得进论文（最小成交量、最少同源市场数、最低历史深度）。

## Answer

资产：[research/market-strength-ranking.md](../../../../research/market-strength-ranking.md)（含 MLSS 打分脚本、逐市场记录 `_groups.json`、原始响应缓存 `_cache/`，全部请求于 2026-11-12 经 TUN 直连完成，无速率拒绝）。

**MLSS 排序（19 个家族，前 6）**：

| # | 家族 | MLSS | CLOB 腿数 | 成交量 USD | 开放流动性 | 中位点差 | 历史深度 | 可重复 |
|---|---|---|---|---|---|---|---|---|
| 1 | `city_temp` 城市日最高温 | 82.3 | 18,391 | 202.8M | 6.34M | 0.001 | 2 天 | 日 |
| 2 | `oil_price_level` 原油阶梯 | 81.9 | 2,688 | 326.9M | 1.11M | 0.001 | 31 天 | 月 |
| 3 | `global_temp` 年度排名阶梯 | 77.7 | 7 | 4.44M | 226k | 0.010 | 364 天 | 年 |
| 4 | **`global_temp_bracket` 月度 GISTEMP 阶梯** | **76.4** | **249** | **45.5M** | 45.3k | 0.001 | 40 天 | **月** |
| 5 | `oil_geo` 地缘油市 | 71.6 | 1,349 | 499.4M | 2.65M | 0.007 | 54 天 | 弱 |
| 6 | **`hurricane_season_count` 大西洋风暴计数** | **71.0** | **63** | 7.36M | 20.4k | 0.025 | 179 天 | **年** |

尾部：`precip_city_monthly` 60.6（381 腿，7 个权威源含香港天文台与中国气象局 KMA）、`gas_price_level` 57.5、`drought_us_d4` 50.7、`hurricane_landfall` 47.8（一次性）、`enso` 41.4（仅 1 个 episode）、`wildfire_event` 37.7（全部结算、零流动性）、`sea_level` 16.6。

**关键结论**：成交量最高的两个家族（城市气温、油价）**不是合格的物理气候驱动量**——城市气温是天气尺度（单腿历史仅 2 天，无经济估值内容），油价是价格而非物理量。因此本路线的候选集只剩 `global_temp_bracket`、`hurricane_season_count`、`precip_city_monthly` 三家，而它们中市场强度最高者恰是 **`global_temp_bracket`**。

**主案例（研究建议）**：`global_temp_bracket`——全球月温度异常阶梯（NASA GISTEMP `GLB.Ts+dSST.txt`，56 条腿直连该源）。它同时满足：物理气候驱动量 ✓、自 2024-04 起**同模板逐月重复**（59 个标题 / 249 腿 / 约 31 个月）✓、单一免费一手结算源、可与任意生物物理模型对接 ✓、且**阶梯本身就是物理量上的概率分布**——即本研究最干净的「市场隐含分布」对象。货币化成熟度也最高（InVEST Carbon Storage / NPP / SDR + SEEA 式自然资本核算，GISTEMP 即物理基线）。

**第二腿（稳健性/第二案例）**：`hurricane_season_count`（2023–2026 四季、63 腿、历史 179 天）——损害函数链条最成熟（IBTrACS → NHC TCR → EM-DAT → DDF → 海岸防护服务货币化）。弱点是大西洋/美国中心；中国口径需用 `hurricane_landfall` 中 6 条以中国台风数据中心为结算源的腿，但该家族按横截面门槛未达标。

**明确不推荐**：`wildfire_event`（全结算、零流动性）、`enso`（单 episode、点差 0.04）、`sea_level`（单事件、点差 0.30）、`city_temp`（天气尺度）。

**预设门槛（可直接用作论文的排除规则）**：家族累计成交 ≥$1M；≥6 条腿同一 `resolutionSource`；成交前 20 腿的中位日频历史 ≥90 天；面板跨度 ≥24 个月（或年频家族 ≥3 个周期）；开放腿中位点差 ≤0.03。按此：`global_temp_bracket` **PASS**；`hurricane_season_count` **PASS**；`global_temp`（年度）FAIL（仅 2 个事件）、`precip_city_monthly` FAIL（跨度自 2025-12 起）、`drought_us_d4` FAIL（历史仅 8 天）、`enso`/`wildfire_event`/`sea_level`/`hurricane_landfall` FAIL。

**无法测量的部分（如实记录）**：海洋热浪（不存在该市场家族）；海平面（仅 1 事件）；2026 年以前的 ENSO 合约（Gamma 未上架）；`weather` 标签全量普查在 2,000 事件处截断（故 `city_temp` 成交量为下界）；中国台风数据中心 `tcdata.typhoon.org.cn` 返回 HTTP 468（WAF）无法核验，但 CMA `data.cma.cn` 返回 200。已结算腿在 `fidelity=60` 下返回空序列——**日内分析只能在合约开放期间做**，这是复现性上必须写进论文的硬约束。

**抓取约束（2026-11-12 更新）**：用户已切换到 **TUN 代理**，本机现在**直连可用**（`gamma-api.polymarket.com` 与 `clob.polymarket.com` 均 HTTP 200，已实测：`/markets?slug=...` 取元数据、`/prices-history?market=<clobTokenIds[0]>&interval=max&fidelity=1440` 取日频历史）。此前 SOCKS 端口 40000 在 TUN 模式下已失效（返回 error 4），**采集脚本应走直连**，并在配置中留出代理开关以便迁移环境。
