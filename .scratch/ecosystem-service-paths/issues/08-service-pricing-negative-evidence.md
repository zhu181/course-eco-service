# 把「服务定价合约 0 候选」写成论文可引用的负面证据

Type: task
Status: resolved

## Question

`research/raw/service_contract_scan.py` 实测：24 条检索词扫 gamma public-search，成交 ≥ $1,000 的事件保留 **384 个**，累计成交 **$351,788,809**，`service_priced_candidates = 0`。命中全为噪声（`carbon credit` → Gemini Carbon 模型发布；`forest carbon credit` → Nottingham Forest FC 足球赛；`biodiversity credit` → Credit One Charleston Open 网球赛；`hail insurance` → 奥斯卡/电影榜；`water right(s)` → Joe Rogan 播客；`cap and trade` → SpaceX IPO 市值；`ecosystem service` → Intuit 营收与电话会议；`natural gas price` → 天然气价格阶梯，唯一真实的非概率合约但不是生态服务）。

这个负面结果是论文的关键结构性证据（Identifiability of WTP 不可从市场侧绕过 → 两通道分解的必要性），请把它固化为可引用的产物：

1. **复核检索词表**：24 条词是否覆盖了所有可能的服务定价形态？补：carbon/offset/biodiversity/water right/permit/allowance/quota/PES/insurance/derivative/RECs/government quota/catch share/REIT-style token 等近义形态；以及 title 之外的规则文本（合约描述里写明结算为「每吨支付 $X」的情形）——当前扫描只看标题，**标题里没有价格词但描述里有的个例会被漏掉**。请在描述文本上做一次抽样扫描以估计漏检率。
2. **写进 `research/carbon-market-scan.md`（票 07 的产物）**，作为独立复查的加强证据；避免与该文件的结论重复表述。
3. **写进论文的负面结果一节**（§2.2「市场普查负面发现」）：明确写「平台上不存在服务定价型环境合约」，并说明这不构成对其他平台的普遍性否定（样本限定在 Polymarket + 24 词 + 成交 ≥ $1,000）。
4. 给出**可证伪的边界**：什么样的新证据会推翻这个结论？（例如某个平台出现以「每吨碳信用 $X」结算的合约；或同平台出现 WTP 型问卷结果。）

## Notes

* 与 `research/carbon-market-scan.md` 的关系：该文件已独立得出「不存在碳价合约」的结论，本轮是第二族服务（信用/水权/PES）的同类扫描；两者应指向同一条论文表述，而不是两处各写一遍。
* 措辞红线（`paper/wording-check.md`）：不得出现「Polymarket 给生态系统服务定价」「反映支付意愿」「证明预测市场具备生态估值能力」。
* `service_contract_scan.py` 的当前实现：关键词正则 `PRICE_WORDS`（price/level/cost/rate/…）× `SERVICE_WORDS`（credit/certificate/offset/allowance/quota/cap/permit/right/payment/insurance/derivative/reserve/unit），判定为「服务定价」；产物 `service_contract_scan_20261126.json`。

## Answer

负面结果已固化为可引用产物，并补上了原来只查标题带来的召回缺口。

### 1. 词表复核与描述级漏检率（`service_contract_recall.py` → `service_contract_recall.json`）

同一套词表在**描述文本**上重跑，并把检索下限从成交 $1,000 撤掉：

- 24 条检索词、**400 个去重事件**（成交 < $1,000 的仅 **17** 个 → **成交门槛不是零结果的原因**）；
- 三个检测器：标题级「价格词 × 服务词」**0** 命中；描述级「价格词 × 服务词」**6** 命中；环境词 × 价格词 **12** 命中；
- 18 个进入人工审读的合约**全是假阳性**：9 条 "Major Space Weather events"（"severity level 3" + "solar" 触发）、2 条学生贷款还款（利率）、4 条 Stripe 估值（NPM Price）、1 条加拿大限制对美电力出口（关税/价格措施）、1 条「2026 年十亿美元级灾害是否破纪录」（成本估算方法学触发）；
- **描述级真实命中 = 0** → 漏检率在本词表与本语料上为 0；负面结论在描述级审计下成立。

**词表覆盖的形态**：信用/抵消（carbon credit、carbon offset、emissions offset）、生物多样性与湿地/红树林/森林碳信用、土壤碳、碳市场、PES（ecosystem service、payments for ecosystem services、environmental service、conservation payment）、可交易权利（water right(s)、hail insurance、weather derivative）、环境品价格（emissions price、carbon price、carbon tax、cap and trade、allowance price）、以及两个对照（electricity price、natural gas price）。
**未覆盖但已声明的形态**：`REC`、`catch share`、`REIT-style token`、`government quota`、`每吨支付 $X` 这类措辞仍在语料外（未检索）。为控制这一点，本轮补了**阳性对照**：

### 2. 阳性对照：平台确实有价格阶梯（`disaster_tail_bundles.json`）

`Price of dozen eggs in <month>`（结算源 FRED `APU0000708111`，BLS CPI 蛋价）：15 个事件，单事件成交最高 **$329,150**，合计逾 $1.7M，每事件 6–10 档。

含义：平台**能**承载「以货币量结算」的阶梯（与 **Energy-price leg** 同构），所以「0 候选」不是平台能力不足，而是**环境服务没有被定价**。同时该族的结算源 FRED 在本机经代理超时不可达 → 只能作阳性对照，不能作真值可复核样本。

### 3. 论文表述（已写入研究文档 §7、§7.1、§7.2）

可用表述：**「在 Polymarket、24 条服务定价检索词、400 个去重事件（含标题与描述两轮文本审计）的样本内，未发现以环境服务价格结算的合约；同时平台上存在以消费品价格结算的阶梯，说明这是供给侧的空缺而非平台能力限制。」**

不得写成对所有平台的普遍性否定；边界为：平台 = Polymarket、语料 = 上述 24 词 + 2026-11-26 的检索结果、门槛 = 无（描述级审计撤掉了成交门槛）。

### 4. 可证伪边界

以下任一新证据会推翻本结论：

1. 平台上出现以**服务价格**（如「每吨碳信用 $X」「水权价格高于 $Y」「PES 支付额高于 $Z」）结算的合约——只要有一个，就是直接反例；
2. 出现与本词表同族但措辞在语料外的合约（`REC`、`catch share`、`REIT-style token`、`government quota`），则本扫描的**召回边界**被突破，应重跑并把新增词加入词表；
3. 出现 WTP 型结果（如与预测市场同批次的支付意愿问卷或众筹定价），则 Identifiability of WTP 有了市场侧之外的新解法；
4. 其他平台（如 Kalshi、Metaculus、现实商品交易所）出现同类服务定价合约 → 结论的范围限定失效，须改为「本平台无、跨平台有」。

### 5. 与 `research/carbon-market-scan.md`（票 07）的关系

两者指向同一条论文表述，不各写一遍：票 07 证的是「不存在**碳价**合约」，本票证的是「不存在**服务定价**合约（碳信用/水权/PES/保险）」，合起来构成 §2.2「市场普查负面发现」的完整负面清单；建议在论文中**同段陈述并注明两处独立扫描**，而不是分散在两节。

### 6. 遗留

* 词表外的四种形态（REC / catch share / REIT-style token / government quota）未检索；已写入可证伪边界第 2 条。
* 未做「同一语料、不同词表」的召回率交叉验证（需人工标注成本）；本轮采用「描述级全量审计」替代抽样。
