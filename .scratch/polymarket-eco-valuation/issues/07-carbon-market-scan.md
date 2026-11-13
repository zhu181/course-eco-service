# 碳政策/碳市场合约的补充扫描

Type: research
Status: resolved
Blocked by: -

## Question

Polymarket 上真的**没有**碳政策与碳市场合约吗？这一条决定整条传导链的形态，必须查实。

票 01 在生态标签与自由文本检索中未发现碳信用、碳价、EU ETS、CBAM、毁林、碳税类合约。但碳政策合约很可能挂在**政治人物标签**或**立法进程**下（例如「某议员是否会提出某法案」「某州是否会通过碳排放标准」「IRA 是否被废除」），而不挂环境标签。

要回答：

1. 用**政治人物标签 + slug 关键词扫描**（carbon / emissions / ETS / CBAM / carbon tax / cap-and-trade / repeal / IRA / Paris / green new deal / deforestation / biodiversity / offset / reforestation）遍历 Gamma，确认是否存在碳政策或碳价合约；给出确切清单或确证不存在。
2. 顺带核实两个高价值类别是否存在：**森林/造林/毁林**相关合约、**碳信用/碳抵销**相关合约（这两类与生态系统服务最直接）。
3. 若确实不存在：写清「Polymarket 无碳腿」这一事实，并给出**替代市场腿**候选清单（例如油价/天然气价格合约能否充当能源价格代理、EU ETS 或 World Bank 碳价序列能否作外部锚），标注每个候选的市场可得性与可比性。
4. 明确区分：哪些是「Polymarket 上的合约」，哪些是「Polymarket 之外的真实市场价格序列（碳价、碳信用价格）」——后者可以进模型，但不是预测市场数据，论文中必须分别表述。

## Answer

资产：[research/carbon-market-scan.md](../../../../research/carbon-market-scan.md)。

**结论：高置信度否定——Polymarket 上没有碳价/碳信用类合约。**

1. **方法与覆盖**：枚举 2,800 个 tag（`/tags` 36 页），政治/立法/州/政党/能源类 tag 已成表（legislation=458, regulation=238, public-policy=930, proposition=100378, ballot-initiative=100379, congress=766, senate=100199, energy=404, climate=87 …）。注意 `nuclear=1289` 实为**核武器**而非核能；`carbon`/`emissions`/`biodiversity` 等生态 tag 不存在。`/markets?tag_id=` 返回 422，必须用 `/events?tag_id=`；`tag_slug`/`slug_contains`/`title_contains` 仍被静默忽略。用 `/public-search` 的 `pagination.totalResults` 做全库词项普查（约 45 个关键词）。
2. **唯一命中的碳政策合约**：**「Will Washington's anti-carbon cap initiative pass?」**（WA 州 I-2117 公投是否通过）。slug `will-washingtons-anti-carbon-cap-and-credit-trading-initiative-pass`，event id 12241，market id 505861，结算源 Ballotpedia，tags = proposition/ballot-initiative/referendum/politics，2024-11-05 已结算 **No**，成交量约 $10.3k、流动性 0。它证明**碳政策合约确实会被归档在政治流程 tag 下**，但本身只是二元法律程序事件，**不是碳价合约**。
3. **逐类否定**：森林/造林/毁林 = 0（`forest` 命中全是橄榄球队）；碳信用/碳抵消 = 0（`carbon credit` 的 11 条命中全是 Gemini 财报等提及词噪声；`offset` 全是体育）；碳价挂钩合约 = 0（`carbon price`/`carbon market`/`ETS`(4，全是 ETSY)/`CBAM`(1，UEFA 噪声)/`emissions cap`(2，GM/Tesla 财报)/`carbon tax`(2，加拿大辩论提及)/`cap and trade`(2，SpaceX 市值) 均无实质命中）；无以 EUA/CCA 拍卖价为结算源的市场。
4. **替代市场腿（已核实）**：Polymarket 能源价合约 `crude-oil-cl-settle` 系列（CME 结算价）、`natural-gas-daily-up-or-down`、`us-gas-price-daily`、`gas-price-hits`、霍尔木兹海峡关闭合约——只能作**能源价格情景锚**，不是碳价。外部真实价格序列：EEX EU ETS1 拍卖结算价（已验证 HTTP 200）、CARB Cap-and-Trade 拍卖结算价 PDF、World Bank *State and Trends of Carbon Pricing*（年度横截面）、Ecosystem Marketplace / AlliedOffsets 2025 VCM Review（自愿信用分层价）。
5. **口径纪律**：报告中显式区分「Polymarket 合约（概率）」与「真实市场价格序列（EUR/USD per tCO₂e）」；把「碳影子价格 → 生态系统服务估值」一步标注为**外部建模假设**，不是市场数据。
6. **否定结论的局限（需在论文中如实声明）**：`public-search` 是词项 OR 匹配（多词退化），可能漏掉不用字面关键词的合约；`/events?tag_id=` 仅取前 N 条未全量分页；`/tags` 未枚举到末尾（≥3,600）。要升级为**穷尽性否定**，需对 politics/climate/legislation/regulation/international-affairs 做全量分页扫描。

**对路线的影响**：原定的「碳政策概率 → 碳价情景 → 生态碳汇价值」链路正式判定**不可行**（市场腿不存在）。传导链必须以**气候/灾害物理量的隐含分布**为起点；碳价只能作为**外部真实价格序列**（影子价格锚）进入货币化环节，且在论文中必须与 Polymarket 数据分开表述。生态服务落点因此转向「对气候与灾害敏感的服务」（见票 02）。
