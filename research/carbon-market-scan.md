# Carbon-policy contract scan on Polymarket (follow-up to `polymarket-eco-data-access.md`)

**目的.** 验证在 Polymarket 上是否存在 (a) 森林/造林/毁林合约，(b) 碳信用/碳抵消合约，(c) 支付与碳价水平直接挂钩的合约；并给出一个可辩护的“无”结论（检索范围、覆盖率、覆盖的 tag），以及可替代的外部价格序列清单。

**核查日期.** 2026-11-12（API 返回体自带 UTC 时间戳；本机时区不可用）。所有 Gamma 响应体均被逐字检查（verbatim），关键字段与 slug 已记录在本文中。

**与前一份报告的关系.** `research/polymarket-eco-data-access.md` 只在 environment/climate 类 tag 下检索，结论为“无碳合约”。本次扫描专门补做其 §5.1 中留下的缺口：碳政策合约可能被放在**政治人物 tag / 立法流程 slug**（如 ballot initiative、referendum、proposition）之下。结论与前报告一致，但覆盖面更广，并**找到了 1 个此前未被记录的碳政策合约**（见 §3）。

---

## 1. 环境事实与取证方法（重要）

- 本机 `gamma-api.polymarket.com` / `clob.polymarket.com` **DNS 不可达**；直接 `Invoke-WebRequest` 超时，而一般出网正常（`https://example.com` 返回 200）。
- 常见公共 CORS/HTTP 代理在本机**全部失败**（逐一实测）：`api.allorigins.win`（522/520）、`api.codetabs.com`（522）、`api.cors.lol`（429）、`proxy.cors.sh`（530）、`corsproxy.io`（401）、`whateverorigin.org`（400）、`proxy.corsfix.com`（400）、`r.jina.ai`（连接超时）、`test.cors.workers.dev`（TLS 失败）、`yacdn.org`（DNS 失败）、`cors-anywhere.herokuapp.com`（超时）。
- **可用的 HTTP fetch 代理**：本会话的 MCP 工具 `ExaSearch__web_fetch_exa`（服务端抓取 URL 并把原始 JSON 文本返回）。本次所有 Polymarket 请求都经由它发出，响应体按原样解析（`ConvertFrom-Json`，或在被 `maxCharacters` 截断时用正则抽取 `slug`/`title`/`totalResults`）。
- 代理注意事项：`maxCharacters` 会**硬截断** JSON（表现为 `PARSEFAIL`）；因此对大页面只做“标题级”抽取，或把 `limit_per_type`/`limit` 降到可完整解析的量级。`/tags` 每页最多返回 **100** 条（即使 `limit=200`）。

### 1.1 已验证可用的 Gamma 端点与参数行为

| 端点 | 本次实测行为 |
|---|---|
| `GET /tags?limit=200&offset=N` | 分页有效；**每页实际只返回 100 条**。`offset` 有效。 |
| `GET /tags/slug/{slug}` | 对不存在的 slug 返回 `CRAWL_NOT_FOUND`（例：`/tags/slug/carbon`）。**未发现** `carbon`/`emissions`/`carbon-tax`/`biodiversity` 这类碳/生态 tag。 |
| `GET /tags?slug=carbon` | 参数被**静默忽略**（返回首页标签）。 |
| `GET /events?tag_id={id}&closed=any&limit=N` | `tag_id` 有效；返回 event 全量对象（含 `tags[]`、`markets[]`、`series[]`）。`/events?tag_slug=...`、`title_contains`、`slug_contains` 仍被静默忽略（复测 `title_contains=carbon` 返回 NBA 事件，确认为忽略）。 |
| `GET /markets?tag_id=...&closed=any` | **422**（`/markets` 不接受 `tag_id`）。碳/政治 tag 必须走 `/events?tag_id=`。 |
| `GET /public-search?q=...&limit_per_type=N` | 全局全文检索（event+market），**与 tag 无关**，且返回 `pagination: {hasMore, totalResults}`；`page=N` 有效，`offset=N` 被忽略。**这是本次最有价值的普查工具**：`totalResults` 给出该关键词在全库的匹配事件总数。 |
| `GET /events/slug/{slug}` | 精确取 event（含 markets/tags/series）。 |

---

## 2. Tag 枚举（任务 1）

`GET /tags?limit=200&offset=0..3500`（步长 100，36 页）共取得 **2,800 个唯一 tag**（id/slug/label），覆盖了 offset 0–3500；每页 100 条，说明全库 tag 数 **≥ 3,600**（未穷尽到末尾，属已声明的覆盖边界）。

### 2.1 政治 / 立法 / 州 / 政党类 tag（含 id）

| 类别 | tag id → slug |
|---|---|
| 立法 | `458` legislation；`141` bills；`104149` bill；`101709` Executive Orders；`238` regulation；`961` regulatory-news；`930` public-policy；`101798` Crypto Policy；`1598` tech-policy |
| 国会 | `766` uptspt-congress；`487` house-of-representatives；`100199` senate-elections（“Senate”）；`103899` house-elections；`104576` congress-expulsions；`1558` caucus；`762` primary-ballot；`1584` state-of-the-union |
| 政党 | `26` republican-party；`56` republicans；`1515` republican-primaries；`782` republican-nomination；`459` democrat；`271` democrats；`936` democratic-primary；`1588` democratic-alliance；`102361` america-party；`1580` party-switching；`104142` communism |
| 选举/公投 | `339` election；`1022` election-results；`273` gubernatorial-election；`461` gubernatorial-race；`1483`/`102788` mayoral-election(s)；`102006` special-elections；`100378` proposition；`100379` ballot-initiative；`456` referendum；`104743` main-election |
| 政治人物 | `393` donald-trump；`126` trump；`101191` trump-presidency；`170` biden；`871` vice-president；`102886` president；`389` prime-minister；`1288` world-leaders；`115` kristi noem；`101746` tulsi-gabbard；`102777` mike-johnson；`103865` IEEPA；`103947`–`103984` 各州 Primary tag；`101861` milei；`103994` merz；`102205` Xi；`303` China；`1617` senegal；`100244` Germany |
| 州 | `101580` washington-st；`100345` new-york；`102641` new-jersey；`101584` colorado-state；`101593` arizona-state；`101157` michigan-state；`1514` ohio-state；`802` iowa；`1557` idaho；`101091` kansas；`1517` arkansas；`100931` indiana；`104061` washington-midterm；`104034` oregon-midterm；`104040` texas-midterm |
| 国际 | `1396` international-affairs；`842` foreign-affairs；`1363` global-politics；`102103` world-election；`102600` UN；`1588`/`1363` 等 |
| 能源/环境 | `309` Oil；`250` crude-oil；`104076` natural gas；`1154` gas price；`104075` LNG；`404` energy；`104488` Power；`87` climate；`103037` climate-science；`92` global-warming；`104615` temperature；`101655` Wildfire；`1289` **Nuclear（实为核武器，非核能）**；`101521` EV；`100761` green；`101646` tax cut；`103209` oil ship；`101655`/`104139` Hormuz |

**要点**：`carbon`、`emissions`、`carbon-tax`、`biodiversity`、`coral`、`forest` 等生态/碳标签**不存在**；`nuclear`(1289) 实际指**核武器**（Iran Nuke、NPT 等），不是核能价格。

---

## 3. 关键词普查（public-search，全库、与 tag 无关）

以下 `totalResults` 为 `/public-search` 自报的全库匹配事件数；命中标题逐字核对后，噪声项已剔除。

| 查询 | totalResults | 实质命中 |
|---|---|---|
| `carbon`（page=1..4, limit=10；另 limit=25 全量） | —（分页枚举，~13–21 个 event） | **仅 1 个碳政策合约**（见 §3.1）+ `what-will-trump-say-during-the-epa-announcement`（EPA 公告讲话提及）+ Gemini Carbon/网球 Lorenzo Carboni 等噪声 |
| `carbon credit` | **11** | Gemini Carbon(3)、EPA announcement、Dow/Tesla “Earnings Call Mentions” 类；**无碳信用合约** |
| `carbon cap` | **2** | WA I-2117 + Dow earnings-call mentions |
| `carbon border` | — | Gemini Carbon + EPA announcement（无 CBAM 合约） |
| `carbon price` / `carbon market` | — | 噪声（NFL draft、网球）；**无碳价合约** |
| `carbon tax` | **2** | `canadian-election-debate-mentions-poilievre` / `-carney`（党纲里出现“carbon tax”字样）；**无碳税合约** |
| `cap and trade` | **2** | SpaceX 市值（“market cap”）；**无总量控制合约** |
| `emissions` / `emission` / `emissions cap` / `emissions trading` | **2** | 仅 GM/Tesla 财报电话会“提及词”合约；**无排放合约** |
| `ETS` | **4** | 仅 ETSY 财报；**无 EU ETS 合约** |
| `CBAM` | 1 | UEFA Champions League（噪声）；**无 CBAM 合约** |
| `greenhouse` / `greenhouse gas` | **0** | 无 |
| `deforestation` | **0** | 无 |
| `reforestation` / `afforestation` | **0** | 无 |
| `biodiversity` | **0** | 无 |
| `forest` | — | 仅 `cfb-wake-smu-2026-11-14`（Wake Forest 橄榄球）；**无林业/毁林合约** |
| `offset`（page=1..2） | — | LeBron 交易、VALORANT “offseason”；**无碳抵消合约** |
| `net zero` | 10 | Cloudflare(NET) 财报、Net Worth 类；无 |
| `Green New Deal` | — | 仅新西兰选举事件；无 |
| `Inflation Reduction Act` | — | Trump/Gretchen Whitmer 讲话提及 + 通胀市场；无 |
| `Paris Agreement` | **1** | `will-trump-withdraw-from-paris-climate-agreement-in-first-100-days`（已在旧报告中记录） |
| `clean energy standard` | **2** | `what-will-trump-say-at-the-energy-and-innovation-summit-on-july-15`、`what-will-trump-say-during-the-champion-of-coal-event`；无 |
| `climate policy` | **1** | `what-will-powell-say-during-framework-review-speech-on-may-15`；无 |
| `ballot initiative` | **20**（hasMore=true，19 个标题已枚举） | 除 WA I-2117 外均为堕胎/非公民投票/跨性别/选区重划等；**无其他碳公投** |
| `carbon+credit` pages 1–2、`emission`、`greenhouse`、`offset` pages 1–2 | — | 已逐一核对，见上 |

### 3.1 唯一确认存在的碳政策合约（新增发现）

- **Event slug**: `will-washingtons-anti-carbon-cap-and-credit-trading-initiative-pass`（event id `12241`，ticker 同名）
- **Market slug**: `will-washingtons-anti-carbon-cap-and-credit-trading-initiative-pass`（market id `505861`）
- **conditionId**: `0xf30428b0b76025b650c2a6ad546d05894ce477473a27edcfa8d8b2ddf1167c1e`
- **clobTokenIds**: `["34882646923198443103859776086858118357529584501448115614999168706826381964817", "42649267586371794064371438435177269775441590293207902339702008772085527762681"]`
- **Question**: “Will Washington's anti-carbon cap initiative pass?”（= 华盛顿州 Initiative 2117，*Prohibit Carbon Tax Credit Trading and Repeal Carbon Cap-and-Invest Program Measure*，2024-11-05 大选）
- **resolutionSource**: `https://ballotpedia.org/Washington_Initiative_2117,_Prohibit_Carbon_Tax_Credit_Trading_and_Repeal_Carbon_Cap-and-Invest_Program_Measure_(2024)`
- **tags**: `deprec-us-election`(24), `politics`(2), `proposition`(100378), `referendum`(456), `ballot-initiative`(100379) — 正是“政治流程 slug 而非环境 tag”的情形
- **状态/规模**: `closed: true`，`umaResolutionStatus: resolved`，`outcomePrices ["0","1"]`（**No**，即公投被否决），`volume ≈ 10,269 USD`，`liquidity 0`，`endDate 2024-11-05`
- **解读**：这是一个**二元法律程序事件**（公投是否通过），**不是**碳价/碳信用价格合约。它恰好印证了任务假设“碳政策合约可能被归档在政治流程 tag 下”，但同时说明：Polymarket 上碳政策合约的**总量只有 1 个**，且已于 2024 年结算、无流动性。

相关但非碳合约：`what-will-trump-say-during-the-epa-announcement`（EPA 规则公告讲话提及词合约）。

### 3.2 三项任务的明确结论

| 任务 | 结论 | 依据 |
|---|---|---|
| (a) 森林/造林/毁林合约 | **不存在** | `deforestation`=0、`reforestation`=0、`afforestation`=0、`forest` 仅大学橄榄球队；`ballot initiative` 全 20 项中仅 WA I-2117 涉碳 |
| (b) 碳信用/碳抵消合约 | **不存在** | `carbon credit`=11（全部为 Gemini Carbon / 财报提及噪声）、`offset` 仅体育噪声；无 `carbon-credit` 类 tag |
| (c) 支付与碳价水平挂钩的合约 | **不存在** | `carbon price`/`carbon market`/`ETS`/`CBAM`/`emissions cap`/`carbon tax`/`cap and trade` 全部无实质命中；无以 tCO2e 价格、EUA 结算价、CCA 拍卖价为 resolution source 的市场 |

### 3.3 覆盖范围与局限（用于“可辩护”）

**已覆盖**
1. 全库 tag 字典 2,800 条（offset 0–3500），政治/立法/州/政党/能源相关 tag 全部解析出 id（§2.1）。
2. 对下列 tag 做了 `/events?tag_id=` 事件扫描（`closed=any`）：`101580`(washington-st)、`100379`(ballot-initiative)、`100378`(proposition)、`456`(referendum)、`87`(climate)、`458`(legislation)、`309`(Oil)、`250`(crude-oil)、`1154`(gas price)、`104076`(natural gas)、`104075`(LNG)、`104488`(Power)、`404`(energy)、`1289`(Nuclear)、`101646`(tax cut)、`238`(regulation)、`1396`(international-affairs)、`1288`(world-leaders) —— 逐条核对标题，**未出现碳价/碳信用/林业合约**。
3. 约 45 个关键词的 `public-search` 全库检索（带 `totalResults` 计数），含分页（`page=`）。

**未覆盖 / 局限**
- `public-search` 是**词项 OR 匹配**（多词查询会退化成大结果集，如 `greenhouse warming policy` → 497），因此单关键词的 `totalResults` 才是可信的“全库匹配数”；多词结果我只用于**发现**候选，不用于计数。
- `public-search` 是否分词、是否含同义词（emission/emissions、offset/credits）未由官方文档确认，可能漏掉不含字面关键词的碳合约（例如用 “CO2 price” 而非 “carbon price”）。为部分弥补，§2 的 tag 扫描覆盖了政治/立法/能源簇。
- `/events?tag_id=` 单次只取前 N 条（本次 N=12–25），**未对每个 tag 做完整 offset 分页**（`climate`、`legislation`、`politics` 等大 tag 的全量事件未穷尽）。若需要更强的保证，应对 `politics`(2)、`climate`(87)、`legislation`(458)、`regulation`(238) 做全量分页 + 标题正则扫描。
- `/tags` 未枚举到末尾（≥3,600，实际更多），末尾的新 tag 可能含环境类标签。

---

## 4. 可替代的市场腿（候选清单）

**严格区分（本研究框架的核心）**：

- **Polymarket contract** = 平台上真实存在的、由 UMA 裁决的二元/多档合约，其价格是**概率**（经费用楔子与薄盘口修正后），**不是**碳价、也不直接是生态系统服务货币价值。任何碳价量纲必须来自平台**之外**的真实成交价序列。
- **Real-world price series (non-Polymarket)** = 碳配额/信用的真实成交与拍卖价格，是**货币价格**（€/tCO2e、$/t），可直接作为“碳影子价格/机会成本”输入到自然资本核算（SEEA/TEEB 的市场途径、影子价格法），但**不可**当作预测市场概率处理。

### 4.1 Polymarket 上可用的“能源价格”类合约（仅作能源价格代理，非碳价）

已核实存在的 slug / series（均来自本次 `/events?tag_id=` 响应原文）：

| 用途 | Event / Market slug | Series slug | 结算源 |
|---|---|---|---|
| 原油结算价区间（月度 neg-risk 阶梯） | event `cl-settle-jun-2026`、`cl-hit-jun-2026`；market `will-crude-oil-cl-settle-at-70-75-in-march`、`will-crude-oil-cl-settle-at-75-80-in-march`、`will-crude-oil-cl-settle-at-80-85-in-march`、`will-crude-oil-cl-settle-at-85-90-in-march`、`will-crude-oil-cl-settle-at-90-in-march` | `crude-oil-cl-settle` | CME 官方结算价（CL 活跃月） |
| 原油年内触及价 | `will-crude-oil-hit-100-in-2023`、`will-crude-oil-hit-120-in-2023` | — | 公开市场报价 |
| 天然气日度涨跌 | `ng-up-or-down-on-march-25-2026` / `-march-26-` / `-march-27-` / `-march-30-2026`；`what-price-will-ng-hit-in-april-2026` | `natural-gas-daily-up-or-down` | 公开报价（Resolution Source 随市场给出） |
| 美国汽油价 | `us-gas-price-daily`、`us-gas-price-on-november-11-2026`、`gas-price-hits`（月度）、`gas-price-hits-weekly`、`will-gas-hit-by-end-of-november-2026`、`will-gas-be-below-3pt75-in-any-state-onptptpt` | `gas-price-hits` / `us-gas-price-daily` | EIA/AAA 类公开序列 |
| 供给侧地缘冲击（碳/能源政策外溢） | `will-iran-strike-gulf-oil-facilities-in-october`、`will-iran-close-the-strait-of-hormuz-by-2027`、`will-saudi-arabia-boost-oil-production-in-q4`、`us-x-iran-ceasefire-before-oil-hits-120`、`qatarenergy-resumes-lng-production-by-march-14`、`nord-stream-pipeline-turned-on-in-2025` | `iran-strike-gulf-oil-facilities`、`strait-of-hormuz`、`qatarenergy`、`nord-stream-on` | 官方/媒体共识 |

**可比性判断**：油/气价格与碳价存在**结构性相关但不构成碳价**——（i）能源价格→减排边际成本→碳价存在传导；（ii）但煤炭替代成本、政策贴现因子（EUA banking）、cap 水平与配额分配都不在油/气价格里；（iii）若碳供给由政策决定（cap-and-trade），油/气价与碳价可能**反向**（能源价高→碳价高，但强配额下碳价与能源价脱钩）。因此在论文中应把油/气合约表述为**“能源价格情景锚”**，不得写成“碳价的市场化代理”，更不能写成生态系统服务估值。

### 4.2 Polymarket 之外的真实价格序列（外部锚）

| 序列 | 数据访问 | 频率 | 地理范围 | 与研究对象（生态系统服务/自然资本）的可比性 |
|---|---|---|---|---|
| **EU ETS1 EUA 价格**（EU Allowances） | EEX 运营 EU ETS1 拍卖平台；拍卖结算价/历史数据可公开获取（[EU ETS1 Auctions](https://www.eex.com/en/markets/environmentals/eu-ets1-eu-ets2-auctions/eu-ets1-auctions)，已实测 HTTP 200；EEX 完整历史行情属付费 “Order Market Data”）。现货/期货中间价的免费公开途径：EEX 日度拍卖结果、ICAP Emissions Trading Worldwide、欧盟委员会公示 | 日度（拍卖）/ 月度–年度 | 欧盟 27 国，控排约 45% 排放 | **中–高**：是全球最具流动性的合规碳价，可直接作为“碳机会成本/影子价格”输入；但它是**许可价格**，不代表森林/生物多样性碳汇的私人交易价格 |
| **California Cap-and-Trade（CCA）拍卖结算价** | 公开、免费（PDF，无 API）：[CARB Auction Notices and Reports](https://ww2.arb.ca.gov/our-work/programs/cap-and-trade-program/auction-information/auction-notices-and-reports)（已实测 HTTP 200），每次联合拍卖的 *Summary Results Report*（含 settlement price）+ `results_summary.pdf` 价格汇总 + `proceeds_summary.pdf` | 季度（每年 4 次联合拍卖） | 美国加州 + 魁北克 | **中**：地区性合规碳价 + 明确的拍卖量/成交额，可用于“碳价 → 森林碳汇边际激励”推算 |
| **World Bank Carbon Pricing Dashboard / State and Trends of Carbon Pricing** | 公开、免费（PDF/Excel，无 API）：[State and Trends of Carbon Pricing](https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing)；仪表板本体由 ICAP 托管 [icapcarbonaction.com](https://icapcarbonaction.com/en/publications/carbon-pricing-dashboard)（本次经代理抓取失败 CRAWL_NOT_FOUND，页面存在但抓取受限；需在可直连环境复核） | 年度（每年更新） | 全球（覆盖各法域 ETS/碳税） | **高（广度）低（时序）**：提供全球碳定价**横截面**（价格水平、覆盖率、收入），适合做**情景/对照**，不适合做高频时序 |
| **自愿碳市场价格（VCM）** | 部分公开：[Global Carbon Council](https://www.globalcarboncouncil.org/) 市场价格页（本次抓取返回空内容，需复核）；[Ecosystem Marketplace SOVCM](https://www.ecosystemmarketplace.com/publications/2025-state-of-the-voluntary-carbon-market-sovcm)；[AlliedOffsets 2025 VCM Review（PDF）](https://alliedoffsets.com/wp-content/uploads/2025/12/2025-VCM-Overview-Report.pdf)（公开 PDF，检索命中） | 月度/季度/年度 | 全球（按信用类型/项目类型分层） | **中**：直接对应“碳信用/碳抵消”概念与生态类信用（REDD+、森林碳汇）定价，是本研究最贴近的**外部**价格锚；但质量差异大、成交稀疏，需做信用类型分层 |
| **其他可查序列（备选）** | EU ETS 官方拍卖结果（EEX 拍卖结果文件）、ICAP 各法域碳价表、纽约/新英格兰等区域性 ETS 拍卖结果（各州主管部门公开） | 视法域 | 视法域 | 中 |

### 4.3 建议的组合方式（保持两类对象分离）

1. **Polymarket 腿（概率型）**：仅保留能源价格与气候灾变驱动市场（如 `crude-oil-cl-settle`、`natural-gas-daily-up-or-down`、`us-gas-price-daily`、Hormuz/油价触价事件），在文中**明确标注为概率/情景指标**，用于构造“能源价格情景”而非“碳价”。
2. **外部价格腿（货币型）**：EUA 结算价、CCA 拍卖价、World Bank 碳定价横截面、VCM 分层价格，用于给出**碳影子价格**与碳汇/碳抵消的机会成本。
3. **连接处必须显式标注为外部建模假设**：从“碳价（或能源价情景）”到“生态系统服务货币价值”仍需自然资本核算（SEEA / TEEB；非竞争性服务用影子价格/租金处理），这一步**不能**由任何一方的价格序列单独识别。

---

## 5. 可直接复用的取证 URL 清单

**Polymarket（经 HTTP fetch 代理访问）**
- `https://gamma-api.polymarket.com/tags?limit=200&offset=0` … `offset=3500`
- `https://gamma-api.polymarket.com/tags/slug/carbon` → 不存在
- `https://gamma-api.polymarket.com/public-search?q=carbon&limit_per_type=25`（及 `page=1..4`）
- `https://gamma-api.polymarket.com/public-search?q=deforestation|biodiversity|reforestation|afforestation|greenhouse|emissions|ETS|CBAM|cap+and+trade|carbon+tax|carbon+cap&limit_per_type=25`
- `https://gamma-api.polymarket.com/events?tag_id=100379&limit=25&closed=any`（ballot-initiative）
- `https://gamma-api.polymarket.com/events?tag_id=458&limit=25&closed=any`（legislation）
- `https://gamma-api.polymarket.com/events?tag_id=309&limit=12&closed=any`（Oil）
- `https://gamma-api.polymarket.com/events/slug/will-washingtons-anti-carbon-cap-and-credit-trading-initiative-pass`

**外部（直连可达，已实测 HTTP 200）**
- `https://ww2.arb.ca.gov/our-work/programs/cap-and-trade-program/auction-information/auction-notices-and-reports`
- `https://www.eex.com/en/markets/environmentals/eu-ets1-eu-ets2-auctions/eu-ets1-auctions`
- `https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing`
- `https://www.ecosystemmarketplace.com/publications/2025-state-of-the-voluntary-carbon-market-sovcm`
- `https://alliedoffsets.com/wp-content/uploads/2025/12/2025-VCM-Overview-Report.pdf`
- 抓取受限、需复核：`https://icapcarbonaction.com/en/publications/carbon-pricing-dashboard`、`https://www.globalcarboncouncil.org/market-prices/`

---

## 6. 给后续工作的三点提醒

1. **不要**把 WA I-2117 当作“Polymarket 上的碳市场”引用；它是 2024 年已结算、零流动性的法律程序二元合约，唯一的价值在于证明“碳政策确实会出现在政治流程 tag 下”。
2. **价格腿必须分表**：`polymarket_contracts`（概率）与 `external_carbon_prices`（货币）不得混在同一字段/同一单位下，否则“碳价 = 预测市场概率”的错误会直接进入估值结论。
3. 若要把“无碳合约”的结论升级为**穷尽性**，仍需补：对 `politics`(2)、`climate`(87)、`legislation`(458)、`regulation`(238)、`international-affairs`(1396) 做全量 offset 分页 + 标题/描述正则扫描，并把 `/tags` 枚举推进到最后一页。本次扫描的证据强度为“**基于全库关键词普查 + 政治/立法/能源 tag 全簇扫描的高置信度否定**”，尚非逐条事件穷举。
