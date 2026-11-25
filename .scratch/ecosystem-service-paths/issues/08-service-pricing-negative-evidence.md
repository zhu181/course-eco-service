# 把「服务定价合约 0 候选」写成论文可引用的负面证据

Type: task
Status: open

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

（待填）
