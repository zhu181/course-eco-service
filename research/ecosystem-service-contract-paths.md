# 生态系统服务导向的研究路径：灾害合约族实测评估

**日期**：2026-11-26（实测日；数据取自 2026-11-25 / 11-26 的采集与重放）
**性质**：探索性研究笔记，不进入论文正文；所有数字标注来源文件，可逐条复核。
**数据通路**：本机 `flclash` 代理 `http://127.0.0.1:7890`。
**上游笔记**：`research/natural-disaster-contracts-as-starting-point.md`（2026-11-25 可行性探索）；`research/market-strength-ranking.md`（2026-11-12 族普查与准入阈值）。

**本轮新增的可复跑脚本与产物**（全部在 `research/raw/`，未入库 `data/processed/`）：

| 脚本 | 作用 | 主要产物 |
|---|---|---|
| `disaster_family_legs.py` | 按标签 + public-search 拉事件并解析腿级结构 | `disaster_family_legs_20261126.json`、`..._search_20261126.json`、`..._wide_20261126.json` |
| `precip_city_panel.py` | 城市月降水阶梯：结算档 + 临结算价格 + 真值 + Brier | `precip_city_panel_scores.csv`、`precip_city_panel_summary.json`、`precip_truth_cache.json` |
| `urban_flood_damage_panel.py` | 城市月降水 → 县级财产损失（物理腿核查） | `urban_flood_damage_monthly.csv`、`urban_flood_damage_summary.json`、`stormevents_monthly_damage.csv`、`acis_precip_monthly_cache.json` |
| `flood_event_dedup.py` | 县级洪涝记录 → 事件级（按 state + EPISODE_ID 去重） | `flood_events_episode.csv`、`flood_events_episode_summary.json` |
| `flood_event_damage_model.py` | 事件级损失函数：事件期降水 vs 报告损失 | `flood_event_damage_model.csv`、`flood_event_damage_model_summary.json`、`acis_daily_cache.json` |
| `drought_truth_replay.py` | USDM / agindrought 真值回放 | `drought_truth_replay.csv`、`drought_truth_replay_summary.json`、`drought_truth_cache.json` |
| `drought_market_scoring.py` | 干旱族价格一致性闸门与评分 | `drought_market_diagnostics.csv`、`drought_market_diagnostics_summary.json`、`drought_market_scores.csv`、`drought_market_scores_summary.json`、`drought_price_cache.json` |
| `earthquake_weekly_replay.py` | 地震周计数阶梯：ET 窗口 + 结算档 + USGS 真值 + Brier | `earthquake_weekly_replay.csv`、`earthquake_weekly_replay_summary.json`、`earthquake_truth_cache.json` |
| `earthquake_revision_probe.py` | 地震真值冲突是否由目录事后修订解释 | `earthquake_revision_probe.json` |
| `service_contract_scan.py` | 平台上是否存在「服务定价」合约（正面进攻 WTP 不可识别性） | `service_contract_scan_20261126.json` |
| `water_level_probe.py` / `water_level_truth_probe.py` | 水位族结算源的可达性普查与序列提取试探 | `water_level_probe.json`、`water_level_truth_probe.json` |
| `water_level_contracts.py` | 抓取 6 个水位事件的规则正文与每腿价格/结算时间 | `water_level_contracts.json` |
| `water_level_truth_replay.py` | 水位族真值回放（可达性 / 可重建性 / 一致性三分类） | `water_level_truth_replay.csv`、`water_level_truth_replay_summary.json` |
| `flood_month_aggregation_test.py` | 月聚合层 vs 事件层：同一数据两种聚合的弹性对比 | `flood_month_aggregation_test.csv`、`flood_month_aggregation_test_summary.json` |
| `flood_storage_scenario.py` | 滞蓄情景：毛避免损失与服务流（事件级） | `flood_storage_scenario.csv`、`flood_storage_scenario_summary.json` |
| `nonus_loss_sources.py` | 非美等价损失源排查（24 个候选端点） | `nonus_loss_sources.json` |
| `service_contract_recall.py` | 服务定价合约的描述级召回审计 | `service_contract_recall.json` |
| `disaster_tail_bundles.py` | 尾部 / 复合合约结构普查 | `disaster_tail_bundles.json` |
| `wildfire_intensity_probe.py` | 野火强度数据源可达性实测 | `wildfire_intensity_probe.json` |
| `price_coherence.py` / `price_coherence_sensitivity.py` | 价格自洽闸门的单一实现与阈值敏感性 | `price_coherence_sensitivity.csv`、`price_coherence_sensitivity_summary.json` |
| `precip_service_bridge.py` | **服务侧桥接：市场隐含分布 × 损失函数 → 期望避免损失（含 lead-time 剖面）** | `precip_service_bridge.csv`、`precip_service_bridge_summary.json`、`precip_service_bridge_prices.json` |
| `lead_time_profile.py` | **读法的时间结构：窗口前 / 窗口中 / 结算前的 coherence 与 informativeness** | `lead_time_profile.csv`、`lead_time_profile_summary.json` |
| `eco_service_family_scan.py` | 第二轮服务族扫描（20 条检索词 × 生态服务主题） | `eco_service_family_scan.json` |
| `temp_rank_family.py` | **路径 H：温度排名族（序数阶梯 / 二元 / 排名二元）** | `temp_rank_family/scores.csv`、`temp_rank_family/summary.json` |
| `main_case_reading_sensitivity.py` | **主案例读数窗口敏感性（结算时刻 vs 发布之后）** | `main_case_reading_sensitivity/scores.csv`、`main_case_reading_sensitivity/summary.json` |

---

## 0. 一句话结论

在可自动复核真值的四个灾害族里，**只有「城市月降水」与「地震周计数」两族同时具备可成面板的结构和可读的价格**；**「干旱」族真值 100% 可复现但价格不构成分布**（36 个事件里只有 3 个价格集合自洽）；**「湖库水位」族一半可复核（Great Salt Lake 全通、莱茵河只有保留期内的 5 腿）、一半不可复核（多瑙河、Lake Powell）**，因此降级为「结算口径 → 真值重放」的样板而非主线。所以切中生态系统服务主题的研究路径只有两条能进入主线（城市降水 → 雨洪调蓄服务；地震计数 → 坡地保护服务），另有一条只能作数据源不作市场腿（干旱 → 供水与牧草服务），一条作口径样板（水位 → 供水与基流），以及一条必须作为负面证据保留的路径（服务定价合约 → Identifiability of WTP，实测 0 候选）。**服务侧的第一版乘接已完成（§2.5）**：市场隐含分布 × 月度损失函数给出期望损失与毛避免损失，但只在**月末的现在预报读法**上成立（月初读法 0/8 自洽、开盘读法 1/8 自洽），且只有一城能同时拿到合约口径真值与损失函数 → 这一族的通道性质是 nowcast，不是 forecast。**跨族核对（§1.2）把这条结论收紧了**：地震周计数族在窗口打开前**确实**给出自洽的价格集合（18/26），但它的 Brier 0.763 对气候学 0.826、P(真值档) 仅 0.217 —— **自洽的预报读法接近气候学先验**；有信息的读法一律出现在窗口被部分填满之后。**成本侧已结案（§2.5.1）**：公开的单位造价口径确实存在（CAST 2018 美元工作簿，可机器解析），但换算后市场隐含的毛避免损失只买得起 11,121 英亩不可硬化面的年化成本（占损失函数口径下三县土地面积的 0.37%，保守口径 517 英亩）→ **服务流现值不可估，路径 A 的终止条件是「毛值 + 结构性上限」，不是服务估值**。**跨城面板也被市场侧排除（§2.5.2）**：10 个候选美国城市在平台上的月降水阶梯为 0，而损失侧数据并不缺。

---

**第二轮与自我修正（§15、§16）**：第二轮服务族扫描找到一个新族 —— **温度排名族（路径 H）**：它与主案例是同一物理变量、同一份真值源，但把量写成**序数**（42 事件 / $30,099,798.92，结算可复现 40/40，价格自洽 42/42，Brier 0.058 对 0.053 对气候学 0.848）。它不提供新的生态服务通道，价值在上游：证明市场对「相对历史有多异常」的问法给出的仍然是自洽分布。**并且它暴露了一个结构事实：名次类事件不是多档 negRisk，而是若干独立二元市场 → 分布由各档 Yes 价拼成，闸门要用划分检验**。自我修正方面：结算印价污染（§14.4）在主案例上被正面检验 —— **28 个月里有 27 个月的合约 endDate 早于 GISTEMP 发布时刻（中位提前 12.36 天）→ 论文的头条数字是发布前读法，不含结算回声**；发布之后再读价，Brier 从 0.295878 掉到 0.049195、胜者概率从 0.662 升到 0.890 —— 也就是说**读法约定系统性低估了市场在知道答案后的表现，论文的数字是保守的**。读法约定固化为三档：`pre_publication` / `at_end_date` / `post_publication`（后者只作为回声上限报告）。

## 1. 评估框架：每条路径必须同时过三道闸

沿用 `research/market-strength-ranking.md` §6 的准入阈值（成交额、腿数、历史跨度、价差），本轮补一道**此前不存在的**闸门：**价格自洽闸门（price-coherence gate）**。

理由在实测中暴露得很直接。`research/raw/drought_market_diagnostics_summary.json`：

```
events 36, coherent_events 3 (|Σp − 1| ≤ 0.15), mean_price_sum 2.3335
median_event_volume $335, median_legs_with_book 1, mean_legs 5.61
scorable_events 2, market_brier 0.0148 vs climatology_brier 0.3210
winner_accuracy 0.306
```

中位事件成交 **$335**，中位有挂单簿的腿只有 **1** 条（每事件约 5.6 腿）。在这种簿深下，最后一笔成交价拼成的「腿价和」中位在 2 以上——这不是一个分布，是一个陈旧单笔成交的拼图。例（`ag-commodity-drought-cattle-2026-10-13`，6 腿）：两条腿在结算前的最后成交价是 0.24 / 0.27，结算后跳到 0.495 / 0.5；获胜腿 "45% to 54%" 为 0.805 / 0.81。若不先过自洽闸门就计算 Brier，得到的分数是伪像。

**这条闸门的普适后果**：结算真值可复现，与价格含信息量，是两个独立性质。干旱族把前者做到了 100%（见 §3），却把后者做到了近乎为零。反过来，城市降水族两者都做得到。所以「真值可重建」不能单独构成入主线的理由。

三道闸门：

1. **结构闸**：能否成面板（同族、跨事件、同口径、递进时间）。
2. **真值闸**：结算真值能否由公开源机器复核（且能识别结算时点与事后修订的差异）。
3. **价格闸**：临结算价格集合是否自洽（|Σp − 1| ≤ 0.15），以及成交与簿深是否足以支撑分布读法。

### 1.1 闸门定义的单一实现与阈值敏感性（2026-11-26 补）

闸门不再只是脚本里的技巧：`research/raw/price_coherence.py` 给出唯一定义（`coherence()` / `coherence_from_sum()` / `admits()` / `family_summary()`），并规定**未过闸门的合约只进诊断表，不进 Brier / log score**。`research/raw/price_coherence_sensitivity.py` 用同一实现跑全部五族的阈值敏感性（0.05 / 0.15 / 0.30）：

| 族 | 合约数 | 自洽@0.05 | @0.15 | @0.3 | 中位&#124;偏差&#124; | 最大偏差 | 中位有簿腿数 | 中位事件成交 |
|---|---|---|---|---|---|---|---|---|
| 温度主案例 | 31 | 24 | **31** | 31 | 0.0120 | 0.1145 | 未测 | 未测 |
| 城市月降水 | 46 | 30 | **35** | 41 | 0.0218 | 0.3920 | 未测 | $38,657 |
| 干旱（D4 + 作物） | 36 | 3 | **3** | 3 | 1.5850 | 2.3100 | 1 | $333 |
| 地震周计数 | 26 | 14 | **24** | 24 | 0.0423 | 0.5910 | 1 | $23,339 |
| 水位 | 6 | 6 | **6** | 6 | 0.0000 | 0.0185 | 未测 | 未测 |

三条读法：

* **主案例稳健**：温度 31 个阶梯在 0.15（甚至 0.30）全部自洽 → 已发表结论不依赖闸门，这是显式验证的结果，不是假设。
* **干旱族无阈值可救**：偏差中位 1.585、最大 2.31，三个阈值都只有 3 个合约通过 → 它只能当数据源。
* **自洽 ≠ 有深度**：地震族 24/26 自洽，但中位有簿腿数仍是 **1**；水位族 6/6 自洽却是样本太小的族。**自洽只说明「腿价加总像个分布」，不说明簿深够、样本够。**（簿深为当前快照口径，不是结算时点簿深。）

**闸门的一个已知例外**：部分阶梯的规则写明「each bracket includes both of its listed bounds」，而档位以 "Below 18.30" / "18.30 to 18.49" 形式并列 → 相邻档在边界值上**重叠**，阶梯不是互斥划分，此时腿价之和是**概率和的上界**而非概率和，闸门会误判（St. Johns 事件实测 sum=1.0140；蛋价族 8 腿阶梯同型）。本轮已把「档位是否重叠」写成结构检查（`research/raw/disaster_tail_bundles.py` 的 `brackets_overlap`）；对非互斥阶梯应改用「上界是否接近 1」或放弃腿价和判据。

---

### 1.2 读法的时间结构：coherence 与 informativeness 是两件事（2026-11-26 补）

闸门回答的是「价格集合像不像一个分布」，但服务估值还需要另一件事：**在什么时候读这个价格集合**。同一个阶梯可以有多个读法（开盘、窗口前、窗口中、结算前），读法不同，结论可能完全不同。`research/raw/lead_time_profile.py` 把两个主线族都跑了一遍（26 个已结算地震窗口；8 条 Seattle 月降水阶梯）。

**地震周计数族（26 个已结算窗口）**：

| 读法 | 有价格集合 | 自洽 | 可评分 | 市场 Brier | 气候学 Brier | 市场胜 | 平均 P(真值档) |
|---|---|---|---|---|---|---|---|
| 开盘（创建后 3 天中位价） | 26 | 23 | 23 | 0.757 | 0.790 | 13/23 | 0.232 |
| **窗口前 3 天中位价** | 23 | **18** | 18 | **0.763** | 0.826 | 12/18 | 0.217 |
| 窗口前最后一次成交 | 23 | 21 | 21 | 0.774 | 0.834 | 13/21 | 0.219 |
| 窗口中点后 3 天中位价 | 26 | 21 | 21 | **0.395** | 0.796 | 18/21 | 0.519 |
| 窗口结束前最后一次成交 | 26 | 22 | 22 | 0.394 | 0.773 | 19/22 | 0.560 |
| 结算前最后一次成交 | 26 | 24 | 24 | 0.427 | 0.801 | 20/24 | 0.651 |

**城市月降水族（8 条 Seattle 阶梯）**：开盘 1/8 自洽；**月初前 0/8 自洽**；月末 6/8；结算 6/8（§2.5）。

**三条结论**：

1. **预报读法在两个族里的地位完全不同。** 地震族在窗口打开**之前**就给出了自洽的价格集合（18/26、21/23）；降水族在月初根本读不到自洽集合（0/8），而且 8 条阶梯里 7 条是在月初前 0.4–7.1 天才创建的 → **「有没有预报读法」是族的性质，不是市场的普遍性质**。
2. **但 coherence ≠ informativeness。** 地震族窗口前的读法虽然自洽，Brier 只有 0.763 对气候学 0.826、P(真值档) 仅 0.217 —— 它离气候学先验很近，**几乎没有信息量**；信息是在窗口被部分填满之后才出现的（中点读法 Brier 0.395、P(真值档) 0.519；结算读法 0.427 / 0.651）。
3. **因此可以给出一个跨族的结论：在可自动复核真值的灾害族里，市场通道的有信息读法都是 nowcast。** 降水族连自洽的预报读法都没有，地震族有自洽的预报读法但它约等于气候学先验。任何要求「事前预报」的服务估值主张，都不能靠这些族支撑。

## 2. 路径 A（主线候选）：城市月降水 → 雨洪调蓄服务

### 2.1 服务接口

生态系统的**调节服务（regulating service）**中，「城市雨洪调蓄 / 洪涝避免损失」是少数同时满足三个条件的：服务流物量明确（降水量 mm 或 inch）、避免损失的损失函数有直接数据（NCEI Storm Events 县级财产损失）、以及存在逐月连续的市场合约。

现行论文的传导链（`GLOSSARY.md`: **Transmission chain**）是「隐含温度分布 → 碳汇响应 → 碳价 → 服务现值」。路径 A 把链条换成：

> 市场隐含城市降水分布 → 城市洪涝期望损失 → 雨洪调蓄服务的避免损失影子价格

与主案例不同，这一步的**损失端是直接观测的**，不需要 InVEST 这一层生物物理中介。这是路径 A 相对主案例的结构优势。

### 2.2 合约族与结构

`precip_city_monthly`：5 城（NYC、Seattle、London、Hong Kong、Seoul）× 月度连续区间阶梯，全部 `negRisk=True`。**51 个阶梯，46 个已结算，50 个通过分区检查**（唯一失败是 Hong Kong 2026-04，档位集非无缝）。

结算口径逐城核对自 gamma 事件描述：

| 城 | 合约结算口径 | 真值源 | 真值类型 |
|---|---|---|---|
| NYC | NWS “Central Park NY” 月度汇总，2 位小数 | RCC-ACIS `USW00094728`（NYC CENTRAL PARK） | **exact** |
| Seattle | NWS “Seattle City Area” 月度汇总 | RCC-ACIS `USW00024233`（SEATTLE TACOMA AIRPORT） | **substituted** |
| London | Met Office Heathrow “rain mm”，**Provisional** 值，1 位小数 | `heathrowdata.txt` | **exact** |
| Hong Kong | HKO 月雨量 | 未通 | **unresolved** |
| Seoul | KMA 区域月降水 | 未通 | **unresolved** |

三城合约文本都含「恰落在两档之间归入较高档」的边界约定；本笔记的档位索引用「下闭上开」，与之等价。Met Office 的 Provisional 与 NWS 的「首次发布即定稿」都是**结算时点取值**语义，与 `GLOSSARY.md` 的 ADR-0001（GISTEMP 用结算落档而非当前 vintage 作真值）同源。

### 2.3 市场腿表现（`precip_city_panel_summary.json`）

| 城 | 已结算 | 真值命中 | 冲突 | mean overround | market Brier | climatology Brier | 市场胜气候学 |
|---|---|---|---|---|---|---|---|
| NYC | 11 | **11** | 0 | 0.0598 | **0.0494** | 0.7721 | 11/11 |
| London | 8 | **8** | 0 | 0.0063 | 0.2266 | 0.7894 | 8/8 |
| Seattle | 11 | 5 | 6 | 0.0919 | 0.1828 | 0.8333 | 11/11 |
| Hong Kong | 8 | — | — | — | — | — | — |
| Seoul | 8 | — | — | — | — | — | — |

可复核的城市：NYC 11/11 真值落在市场获胜档内；London 8/8 一致。两个真值可复核的城市合计 **19/19**，且 19/19 市场优于气候学基线（1991–2020 同期月降水气候学分布）。

Seattle 的 6 个冲突**不是市场判错**：合约结算口径是 NOAA/NWS 的 “Seattle City Area” 区域汇总，而 ACIS 只提供机场站。ACIS 无区域口径（`StnData?sid=Seattle City Area` → no data available；`MultiStnData?sid=Seattle` → `{"data": []}`；`StnMeta` bbox 查询 → `{"meta": []}`）。Seattle 因此标记 `truth_kind="substituted"`，其 Brier 不是准确性证据。

价格自洽：46 个已结算阶梯中 |overround| ≤ 0.15 者 **35** 个、≤ 0.03 者 **27** 个，中位 |overround| **0.0218**，最大 0.3920。按城（阈值 0.15）：NYC 9/11、Seattle 8/11、London 7/8、HK 6/8、Seoul 5/8。异常样本可定位到单个腿：NYC 2026-03 overround 0.302、London 2026-06 overround −0.302、Seattle 2026-01 获胜腿价 0.269。

### 2.4 物理腿核查：损失端能不能接上

这是路径 A 最关键、也是最需要重做的一环。分两级检查。

#### 2.4.1 月级（`urban_flood_damage_summary.json`）：不成立

NCEI Storm Events 县级财产/作物损失 + RCC-ACIS 月降水：

| 城 | 配对月 | 有损失事件的月 | 财产损失合计 USD | Pearson r | Spearman ρ | OLS r² | slope t |
|---|---|---|---|---|---|---|---|
| New York | 14 | **1** | 354,000,000 | 0.278 | 0.241 | 0.077 | 1.00 |
| Seattle | 4 | 3 | 4,743,000 | 0.399 | 0.400 | 0.159 | 0.62 |
| London / Hong Kong / Seoul | — | — | — | — | — | — | 无 NCEI 覆盖 |

三个必须写进论文的发现：

1. **样本极稀**：NYC 71 个可配对月里只有 14 个月有任一损失记录，且其中 13 个月的降水真值本身有缺测日。
2. **县级重复计数陷阱**：NYC 的 3.54 亿全部来自 2021-09 Ida 残余的**同一次事件**（episode 163555），五个县各自独立报出 60M / 60M / 114M / 60M / 60M = 354M。按事件去重后观测数从 39 条县记录降到 **1 个 episode**，损失额仍为 354M（不是 1.14 亿；114M 只是纽约一县自身的合计）。不去重，任何回归都会被这一个点主导。
3. **统计上无信号**：两个城市的相关都不显著（t = 1.00、0.62），n = 14 与 n = 4 不支持任何斜率陈述。

**结论**：月级「降水 → 损失」回归在公开数据上不成立。路径 A 必须改成事件级。

#### 2.4.2 事件级（`flood_events_episode_summary.json` + `flood_event_damage_model_summary.json`）：可以估，但只有一个城市

把县级记录按 `state + EPISODE_ID` 聚成风暴事件，观测单位从「县-月」变成「风暴事件」：

| 城 | 事件数 | 有损失报告的事件 | **报告率** | 财产损失合计 USD | 中位损失 USD | 跨县事件 | 跨月事件 |
|---|---|---|---|---|---|---|---|
| New York | 182 | 4 | **2.2%** | 359,630,000 | 5,100,000 | 89 | 0 |
| Seattle | 33 | 27 | **81.8%** | 188,233,000 | 803,000 | 14 | 0 |

两城的**报告率差了一个数量级**（2.2% vs 81.8%），这是损失端最重要的口径事实：NYC 事件只有极少数被 NWS 登记了损失额，Seattle 的「Heavy Rain」类事件几乎都带损失记录。因此**损失端数据密度完全由城市决定**，不能跨城合并。

事件期降水（ACIS 逐日，事件起始日 −1 至 +3 天）与报告损失的对数-对数拟合：

| 城 | n | 斜率（弹性） | r² | slope t | 去掉最大事件后 |
|---|---|---|---|---|---|
| New York | 4 | 6.58 | 0.584 | 1.67 | n=3，斜率 2.32，t=0.34 |
| Seattle | 27 | **2.29** | 0.333 | **3.54** | n=26，斜率 2.09，t=3.03 |

Seattle 的超额-阈值型（DDF 常用形式）在阈值 0.1 inch 处最好：log(损失) 对 (降水 − 0.1) 的斜率 **0.955**（r²=0.337，t=3.56，n=27）；阈值从 0.1 扫到 2.0 英寸时斜率始终在 0.72–1.07 之间，r² 0.19–0.34，不存在尖锐的阈值断崖。

**这是本轮第一个可以写成论文句子的物理腿结果**：在 Seattle，事件期降水与报告财产损失之间存在显著的正弹性（约 2.3），且对最大单点不敏感。

但它目前**不能直接接进链条**，理由有三条，必须同时写明：

1. **报告率不是 100%**，损失额是「被登记的损失」，不是「全部损失」；Seattle 18.2% 的事件未登记损失额，回归的截距因此不是「无损失阈值」。
2. **观测单位是事件，不是市场阶梯**；市场腿是「月降水」，损失腿是「事件降水」，两者的时间尺度不同，中间缺一个「月内事件聚合」层。
3. **损失数据只覆盖美国**（NCEI 是美国国家台站数据），London / Hong Kong / Seoul 三城的合约在损失端没有对应数据 → 路径 A 的服务侧只能落在一城。

#### 2.4.3 月内事件聚合层：市场腿与损失腿终于能对齐（`flood_month_aggregation_summary.json`）

聚合层有两种做法，脚本 `research/raw/flood_month_aggregation_test.py` 把两种放在同一份数据上比较：

* **变体 A（市场对齐）**：把损失聚合到月，解释变量就是市场定价的那条**月降水序列**（ACIS 月合计）；
* **变体 B（机制对齐）**：损失留在事件层，解释变量是事件期降水（即 2.4.2 的结果）。

| 城 | 口径 | n | 斜率 | r² | t | p |
|---|---|---|---|---|---|---|
| Seattle | A 月聚合（市场对齐） | 21 | **1.77** | 0.253 | 2.54 | 0.020 |
| Seattle | B 事件级（机制对齐） | 23 | **1.90** | 0.253 | 2.67 | 0.014 |
| Seattle | A′ 月聚合（全部事件月，log1p） | 26 | 3.65 | 0.115 | 1.76 | 0.091 |
| New York | A / B | 2 | — | — | — | 不可估 |

结论：**月聚合几乎不改变弹性估计**（1.77 对 1.90，r² 相同），却把解释变量换成市场真正定价的那个量；代价是样本从 23 降到 21。带零损失月一起回归（log1p）则被稀释（r² 0.115，p=0.091），说明**零损失月必须显式处理，不能直接塞进 log-log**。NYC 则彻底不可行（90 个事件月里只有 2 个月有损失报告）。

#### 2.4.4 调蓄情景：避免损失怎么变成服务流（`flood_storage_scenario_summary.json`）

把调蓄深度 S 接进 Seattle 的事件级损失函数（log(损失) = 10.5297 + 0.9553·log(P − 0.1)）：无调蓄时超额降水 P − 0.1 直接形成损失；有调蓄时吸收 min(S, P − 0.1)，差额就是**避免损失**。

| 调蓄深度 S | 避免损失/事件 | 占模型总损失 | 年化（27 年窗口） | 有服务流的月份 |
|---|---|---|---|---|
| 0.1 inch | $3,472 | 3.8% | $3,472 | 25 |
| 0.25 inch | $8,704 | 9.5% | $8,704 | 25 |
| 0.5 inch | $17,367 | 18.9% | $17,367 | 25 |
| 1.0 inch | $32,617 | 35.4% | $32,617 | 25 |

按日历月聚合（0.5 inch）得到 25 个月的服务流，最高月为 2004-08（$35,880）与 2013-09（$34,490）——这一层可以与市场的月降水阶梯并排。

必须同时声明：线性滞蓄、无溢流、不改时序；只货币化避免损失一条通道；**未扣建设与运维成本**（毛收益，非净影子价格）；损失报告率 81.8%；**模型总损失 $2.49M 对报告总损失 $188.2M**（log-log 拟合在 log 尺度上对大事件系统性偏低），故上表是机制演示而非估值；得到的量级（1 inch → 年化 $3.26 万）远低于设施建设成本 → **避免损失通道单独不足以支撑投资**。

#### 2.4.5 非美等价损失源：实测后收缩为「美国两城」（`nonus_loss_sources.json`）

24 个候选端点实测：GDACS API 可用且机器可读（2026 年至今 75 个事件，GeoJSON），但**没有货币损失**，且 2026 年内 **GBR / HKG / KOR 事件数为 0**；EM-DAT 有注册墙；DesInventar API 不可达；Copernicus EMS 只覆盖欧盟洪水淹没与灾情分级；UK ABI 403；HK C&ED / Korea MOIS / KOSIS 只有统计门户，无事件级损失表。

**结论：London / Hong Kong / Seoul 没有可机器读取的事件级货币损失源。** 路径 A 的损失腿收缩为美国两城，且实测只有 Seattle 支撑得起损失函数。「跨城可比面板」只在**市场侧**成立，损失侧不能跨城——论文表述必须相应改写（不能写「五城面板 + 损失验证」）。这是已测得的结构性限制，不再是待办。

**结论（路径 A 当前状态）**：市场腿成立（19/19 真值一致、19/19 优于气候学）；物理腿在 Seattle 一城可估（弹性 ≈ 2.3），并且**月聚合层已搭好**（月口径弹性 1.77，与事件口径 1.90 几乎一致）；调蓄情景已给出可核对的避免损失演示与一个反向结论；损失腿收缩为美国两城。**服务侧与市场侧的乘接已在 §2.5 完成**，剩下的问题不再是「能不能接上」，而是「接上之后能声称什么」：这条链只在**结算前的现在预报**读法上成立，且只有一城能同时拿到合约口径真值与损失函数。

### 2.5 服务侧桥接：市场隐含分布 × 损失函数 → 期望避免损失

`research/raw/precip_service_bridge.py` → `precip_service_bridge.csv`、`precip_service_bridge_summary.json`。

设定：Seattle 2026 年 3–10 月的 8 条月降水阶梯；损失函数取 §2.4.3 的**月度** log-log 拟合（斜率 1.7729、截距 10.1139、n=21、r²=0.253、t=2.535），因为它与市场定价的量（月降水）同尺度；每个桶的代表值取 **1991–2020 气候学条件均值**（不是实现值）；每个月的**实现值**取合约自己的结算档（获胜档的代表值），即区间删失的合同一致真值。每一档读法都独立过价格自洽闸门（§1.1），未过闸门不进任何损失计算。

**Lead-time 剖面（这是本节最重要的结果）**：

| 读法 | 有价格集合的月 | 自洽月（\|Σp−1\| ≤ 0.15） | 说明 |
|---|---|---|---|
| `open_median3d`（创建后 3 天内的中位成交价） | 8/8 | **1/8** | 开盘不构成分布 |
| `at_month_start_median3d`（月初前 3 天内的中位成交价） | 4/8 | **0/8** | **不存在可用的预报读法** |
| `nowcast_month_end`（月末前最后一次成交） | 8/8 | **6/8** | 自洽只在这里出现 |
| `settle`（结算前最后一次成交） | 8/8 | 6/8 | 与月末读法几乎一致 |

阶梯的创建时点本身也支持这个结论：8 条阶梯里 7 条在月初前 0.4–7.1 天创建（July 那条在月初后第 9 天创建），即**市场是临近月末才建立报价的**；因此「月初预报读法」根本没有可读的价格。

**服务侧结果（6 个自洽月，同月子集）**：

| 量 | 市场（月末读法） | 气候学（同月子集） |
|---|---|---|
| 期望损失（6 个月合计） | **$817,401** | $1,092,520 |
| 0.25 inch 滞蓄的毛避免损失 | $103,696 | $122,328 |
| 0.5 inch | $196,529 | $233,794 |
| 1.0 inch | **$350,578** | $425,968 |

**精度**：月末读法对实现月降水的平均绝对误差 **0.3243 in**，气候学 **0.8911 in**（2.7 倍）；对实现月损失的期望偏差（用合同一致的区间删失实现值）市场 **$6,229**、气候学 **$82,063**（13 倍）。

**四条结论**：

1. **链条能闭上，但只在现在预报读法上闭上。** 月初读法 0/8 自洽、开盘读法 1/8 自洽 → 这一族提供的是 **nowcast 通道**，不是 forecast 通道。这是 **Structural ceiling of the market channel** 的一个具体实例：**服务的估值若要求「事前预报」，这族给不出来**；若接受「事后可知」的风险转移读法，则可以。
2. **市场读法在服务侧几乎完全吸收了实现信息**（损失偏差 $6.2k 对气候学 $82.1k）→ 「市场隐含分布 × 损失函数 = 期望避免损失」在本季是可核对的；但它是**条件于本年天气**的量，不是气候意义上的影子价格。
3. **口径的连锁约束**（真值与损失函数不能在同一城同时拿到）：Seattle 的合约结算口径是 NWS 的 “Seattle City Area” 区域汇总，而可机器读取的是机场站（替代口径）；NYC 的口径与合约完全一致（Central Park），却**没有可估的损失函数**（90 个事件月里只有 2 个月有损失报告）。因此服务侧链条**只能靠合约自己的结算档提供区间删失的实现值**才能闭上；这也解释了 §2.3 里 Seattle 那 6 个「冲突」是口径差异而不是市场判错。
4. **毛避免损失 ≠ 服务流现值**：这里的 $350,578 是 6 个月、1 inch 滞蓄的**毛避免损失**，未扣滞蓄设施的建设与运维成本，且 §2.4.4 已显示这一量级远低于设施成本；服务流现值还需要折现多年服务期。两套核算框架仍不能合成同一个 NPV（见 §11）。

### 2.5.1 成本侧：服务流现值不可估（路径 A 的终止条件）

`research/raw/cost_side_cast.py` → `cost_side_cast.csv`、`cost_side_cast_summary.json`、`cast_cost_summary_2018.csv`、`cast_practice_annual_cost.csv`、`census_land_area.json`。（探测脚本：`cost_source_probe.py`、`cost_source_probe2.py`。）

**成本源是可获得的**（第一轮按猜测 URL 探测几乎全 404，改用检索得到的真实端点后命中）：Chesapeake Bay Program 的 CAST《Developed BMP Unit Costs》工作簿（2018 年美元，xlsx，可用标准库 `zipfile` + `ElementTree` 解析，环境无 openpyxl）给出每个做法的资本成本、使用年限、运维成本与**年化总成本**；其 Assumptions 表给出年化率 5%、「已实施面积 ↔ 不可硬化面积」换算（湿塘 25:1、干式滞蓄池 10:1，来自各做法页的 % of land area）、每英亩不可硬化面每英寸滞蓄量 3,630 ft³、2018 年建设成本指数 11,062。EPA 国家雨水计算器成本文件亦可达（DOI 10.23719/1510483 的 landing 页 141 KB、LID 成本分析报告 PDF 1.35 MB、成本组件 PDF 4.4 MB）；FEMA P-2181、FEMA `haz_cost`、Seattle DPD、加州水板的 PDF 在本环境 403；data.gov CKAN API 404。

**换算到本研究的服务单位**（2018 美元／每英亩不可硬化面／年，新建口径中位数）：

| 做法 | 已实施:不可硬化 | 使用年限 | 年化总成本／已实施英亩 | **／不可硬化英亩** |
|---|---|---|---|---|
| 干式滞蓄池 | 10:1 | 23 年 | $630.50 | **$63.05** |
| 湿塘与湿塘湿地 | 25:1 | 32.5 年 | $2,124.71 | **$84.99** |

（工作簿平均值口径对应 $140.41 与 $117.18；同一工作簿另有一套「每不可硬化英亩」的原始成本块，与汇总块口径不一致，需自行换算 —— 这是成本侧的**单位系统不一致**，不是错误。）

**与避免损失流量对照**（Seattle）：

| 流量口径 | 1 inch 毛避免损失（USD/年） | 买得起的不可硬化面积（滞蓄池 $63.05） | 湿塘 $84.99 | 占三县土地面积（3.01M 英亩） |
|---|---|---|---|---|
| 事件级损失模型（1996–2022，年化） | $32,617 | 517 英亩 | 384 英亩 | 0.017% |
| 市场隐含（6 个自洽月，未年化） | $350,578 | 5,560 英亩 | 4,125 英亩 | 0.18% |
| 市场隐含（×2 年化） | $701,155 | 11,121 英亩 | 8,250 英亩 | 0.37% |

**判定：服务流现值不可估**（三条独立理由）：

1. **分母未定义。** 成本侧按「每英亩处理面积」计价，服务侧是全市流量；仓库从未定义「服务面积」。跨算必须引入本仓库数据范围之外的面积假设（三县土地面积取自 Census QuickFacts，因为 api.census.gov 与 www2.census.gov 在本环境均返回 403；脚本把这一探测结果记在 `census_land_area.json` 的 `probe` 字段）。
2. **流量买不动资产。** 即使取最宽松组合（市场隐含 ×2 年化 + 新建中位数 + 干式滞蓄池），流量也只够支付 11,121 英亩不可硬化面的年化成本，占三县土地面积的 0.37%；保守的事件级口径只有 517 英亩（0.017%）。在损失函数自身的口径（全市）下，流量覆盖不了资产。
3. **流量本身是上界，且对损失设定高度敏感。** 月级损失函数把「1 英寸滞蓄」当成「月降水减少 1 英寸」，有限滞蓄设施做不到；同一蓄深在两种损失设定下给出的避免损失相差约 20 倍（$32,617 对 $701,155）。
4. **补充**：两个公开的年化口径本身相差约一个数量级（CAST 的湿塘 $330/英亩/年 对 UMCES 的 $3,071/英亩/年），即使面积被定义，成本侧仍带一个数量级的不确定度。

**因此写成路径 A 的终止条件**：路径 A 的合法产出是「市场隐含的月度降水分布」+「现在预报读法上的信息优势」+「毛避免损失的上界」，**不是**服务估值。要走到服务估值还需要三样本仓库数据范围之外的东西：服务面积（分母）、事件级的滞蓄性能模型、可辩护的本地造价。

### 2.5.2 第三城：平台侧不存在

`research/raw/third_city_probe.py` → `third_city_probe.json`、`third_city_loss_events.csv`。对 10 个候选城（Chicago、Houston、Miami、Boston、Los Angeles、Dallas、San Francisco、Atlanta、Philadelphia、Phoenix）用 gamma public-search 12 条检索词找月降水阶梯：**平台上 51 条月降水阶梯全部属于已有的 5 城**，10 个候选城的阶梯数均为 0。而损失侧数据并不缺：Chicago 299 个事件 / 57 个有损失 / 跨 19 年，Los Angeles 685 / 322 / 30 年，Houston 249 / 171 / 30 年，Philadelphia 377 / 51 / 21 年，Seattle 33 / 27 / 17 年，New York 182 / 4 / 4 年。

结论：**约束在市场侧，不在损失侧** —— 平台的降水阶梯族只有 5 城、其中仅 2 城在美国、其中一城（New York）的损失报告率只有 2.2%；因此路径 A 的服务侧结论是**单城结论**，跨城可比面板在损失侧不是被数据排除，而是在市场侧根本不存在。

### 2.6 路径 A 的可声称边界

可以声称：市场隐含的城市月降水分布，在真值可复核的 19 个已结算城市-月里，与市场自身结算档一致，且优于 1991–2020 气候学基线。
可以声称（新增，物理腿一城）：在 Seattle，事件期降水与 NCEI 报告的财产损失之间有显著正弹性（约 2.3，t=3.5，n=27 事件），对最大单点不敏感；该关系在 0.1–2.0 英寸阈值扫描下稳定。**把损失聚合到月（与市场定价的量同尺度）后弹性几乎不变（1.77 对 1.90，r² 相同，n=21 月）**。
可以声称（新增，服务侧演示）：在 Seattle 的口径下，给定滞蓄深度 S 的**毛避免损失**可由事件级损失函数机械算出（0.5 inch → $17,367/事件，年化 $17,367，25 个月有服务流），但该量级远低于设施建设成本，且模型总损失 $2.49M 远低于报告总损失 $188.2M，故只能作为机制演示。
可以声称（新增，服务侧桥接）：在 Seattle 2026 年 3–10 月的 6 个价格自洽月里，月末读法的市场隐含降水分布 × 月度损失函数给出期望损失 $817,401（同月子集的气候学为 $1,092,520），1 inch 滞蓄的毛避免损失 $350,578（气候学 $425,968）；该读法对实现月降水的平均绝对误差 0.324 in，对气候学的 0.891 in。
可以声称（新增，结构性上限）：这一族**只在月末的现在预报读法上形成自洽分布**（月初读法 0/8 自洽、开盘读法 1/8 自洽），因此它是 nowcast 通道而非 forecast 通道。
可以声称（新增，口径约束）：在公开数据下，**合约口径真值与可估的损失函数不能在同一城同时拿到**（NYC 口径一致但无可估损失函数，Seattle 可估但真值为替代口径），服务侧链条只能以合约自己的结算档作为区间删失的实现值。
可以声称（新增，成本侧）：在公开的单位造价口径下（CAST 2018 美元，干式滞蓄池新建中位 $63.05／不可硬化英亩／年），Seattle 市场隐含的 1 inch 毛避免损失（6 个自洽月 $350,578；年化 $701,155）只买得起 5,560–11,121 英亩不可硬化面的年化成本，占损失函数口径下三县土地面积的 0.18%–0.37%；保守的事件级口径为 517 英亩（0.017%）。
可以声称（新增，第三城）：平台的月降水阶梯族只有 5 城（51 条阶梯），10 个候选美国城市**没有任何一条月降水阶梯**；损失侧事件与损失并不缺（Chicago 57 个有损失事件跨 19 年等），故路径 A 的服务侧结果是单城结论。
可以声称（新增，读法结构）：在可自动复核真值的灾害族里，市场通道**有信息的读法都是 nowcast**（地震族窗口前读法虽 18/26 自洽，但 Brier 0.763 对气候学 0.826、P(真值档) 0.217）。
不能声称：预测市场给出了城市雨洪调蓄服务的估值；或市场隐含分布可用于估计避免损失影子价格（损失端只在一城可估；§2.5 已把两者乘接起来，但只在现在预报读法上成立，且结果是毛避免损失）。

---

## 3. 路径 B（数据源，不是市场腿）：干旱 → 供水与牧草服务

### 3.1 服务接口

USDM D4（极端干旱）与 agindrought 作物 D1–D4 对应**供给服务**（供水、牧草、饲料）与**调节服务**（干旱对水文过程的调节）。这是灾害族里与生态系统服务语言最直接的一族。

### 3.2 真值：全族 100% 可复现（`drought_truth_replay_summary.json`）

| 子族 | 事件 | 真值命中 | 冲突 | 未知 |
|---|---|---|---|---|
| `states_d4_count`（48 州中 D4 面积 ≥ 0.05% 的州数，档 0/1-2/…/10+） | 8 | **8** | 0 | 0 |
| `crop_share`（全国作物 D1–D4 累积占比，档 Under 15%/15-24/…/55+） | 26 | **26** | 0 | 0 |
| `state_d4_reach`（单州是否达到 D4） | 2 | **2** | 0 | 0 |

真值端点（均为 JSON，均需 `X-Requested-With: XMLHttpRequest`）：

* 州表：`droughtmonitor.unl.edu/DmData/DataTables.aspx/ReturnTabularDMAreaPercent_state?area='<FIPS>'&statstype='1'&diff='0'` → `{"d":[{Date,D0..D4,None,DSCI,Label}]}`；已缓存 48 个本土州自 2000-01-04 至 2026-11-24 的周序列（1404 行/州）。
* 作物表：`agindrought.unl.edu/Home.aspx/ReturnCropData2020?ctype='"<crop>"'&ltype='"national"'&loc='"United States"'` → `{"d":[{Date,None,D0..D4}]}`；19 种作物同区间（1412 行）。

**这是本次探索中真值可达性最强的一族**，比温度案例（GISTEMP 需按 vintage 处理）更干净：周频公开、周频发布、口径直接写在合约文本里。

### 3.3 价格：不构成分布

见 §1 的闸门论证。补充两点：

* 干旱族成交额比降水族低 1–2 个数量级：作物阶梯中位成交 **$332.5**、州计数阶梯中位 **$432.6**、`state_d4_reach` 中位 **$11,375**（`drought_truth_replay.csv`；36 个事件整体中位 $335）；同期降水族事件成交 $2.7k–$386k。
* 36 个事件中「最后成交价最高的腿 = 真值档」只有 31%。注意这**不**等于市场判错：在薄的簿上，最后成交价最高的腿常常只是最近有人下注的那条腿。

### 3.4 路径 B 的定位

干旱族应被定位为**外部物理状态数据源**（USDM / agindrought 周序列，可直接进入生态服务侧的损失函数与状态转移），而不是市场腿。它对论文的价值在两点：

1. 提供一条**与市场无关的致灾强度指标**，可以检验「市场隐含温度分布 → 隐含干旱分布」的条件一致性（受样本量约束，见 §7）。
2. 提供**结算真值可复现但价格无信息量**这一对照案例，把价格闸门从「数据清洗技巧」提升为「方法学主张」。

---

## 4. 路径 C（主线候选）：地震周计数 → 坡地保护服务

### 4.1 服务接口

地震计数与震级对应**调节与支持服务**中的坡地稳定、滑坡防治、水土保持，以及灾后应急通道的服务流。资产侧接口是 USGS ShakeMap / PAGER 一类的暴露度—损失映射（尚未实测，本路径暂不依赖它成立）。

### 4.2 合约族

28 个周窗口（M5.5+ 与 M6.5+ 各 14 个），全部 `negRisk=True`，结算源统一 `earthquake.usgs.gov/earthquakes/search/`；其中 **26 个已结算**。合约规则：窗口为 **12:00 AM – 11:59 PM ET**，USGS 为结算源，允许结算延后 24–48 小时等目录更新。另有年度强度阶梯 `Highest earthquake magnitude in 2026?`（7 档，`negRisk=True`，成交 29,577），与主案例温度异常阶梯结构同形。

### 4.3 结果（`earthquake_weekly_replay_summary.json`）

```
settled_ladders 26, truth_matches_winner 21, truth_conflicts_with_winner 5, truth_unknown 0
coherent_ladders 24, scored_ladders 24, mean_overround 0.068327
mean_prob_on_winner 0.753488
mean_market_brier 0.427308 vs mean_climatology_brier 0.905
market_beats_climatology 20
```

* **价格**：24/26 自洽，均值 overround 0.068 属可接受楔子；24 个可评分阶梯中 **20 个市场优于气候学**。这是四个灾害族里价格质量最高的计数阶梯。
* **真值**：21/26 一致，5 个冲突全部落在 M5.5 族（M6.5 族 0 冲突）。
* **冲突归因**（`earthquake_revision_probe.json`）：对 5 个冲突窗口，拉取窗口内震级在阈值 ±0.5 带内的事件并检查 `updated` 字段是否晚于窗口结束日，**5/5 冲突窗口都存在事后修订候选**（下调候选 21 / 40 / 8 / 35 / 31 条，上调候选 6 / 10 / 7 / 13 / 4 条）。即：冲突几乎全部由 **USGS 目录事后修订使事件跨越震级阈值**造成，而不是市场判错。

**读法的时间结构**（`lead_time_profile_summary.json`）：窗口前 3 天的读法 18/26 自洽，但 Brier 0.763 对气候学 0.826、P(真值档) 仅 0.217；窗口中点读法 Brier 0.395 / P 0.519，结算读法 0.427 / 0.651 → 有信息的读法是 nowcast，详见 §1.2。

这一点的意义超出地震族本身：它与 ADR-0001（GISTEMP 结算落档 vs 当前 vintage）**同构**，并把「真值取结算时点而非当前发布」从温度案例的经验推广为一条通用规则。已尝试但未成功的补救路径：`fdsnws` 的 `includeallmagnitudes` 与 `status` 参数在 query 端点返回 HTTP 400；Wayback 对 `fdsnws/event/1/count` 无快照，`earthquakes/search/` 有 20260922 快照但为 JS 外壳，抓不到当时的计数。**因此「按结算时点重放 USGS 目录」目前不可行**，只能以「结算落档」为真值、以当前目录作保守交叉核对。

### 4.4 路径 C 的可声称边界

可以声称：地震周计数阶梯在 26 个已结算窗口里有 24 个价格集合自洽，且市场隐含分布在可评分窗口上 20/24 优于气候学基线；5 个真值冲突全部可由目录事后修订解释。
不能声称：市场定价了坡地保护服务的价值（服务侧尚未接）；也不能声称 26 个窗口构成统计上稳健的样本（年尺度样本量约束见 §7）。

---

## 5. 路径 D：湖库水位 → 供水与生态基流服务

### 5.1 为什么它在概念上最干净

水量就是服务流量本身：水库最低水位阶梯（Lake Powell，成交 64,243 / 45,743；档位如 "Above 3,510 ft"、"3,500–3,510 ft"）、Great Salt Lake 2026 最低水位（档 "4,189.3 or 4,189.4 ft"，成交 21,486）、莱茵河恢复正常水位（84,445 / 76,532）、多瑙河（`danubehis.org`）。这直接对应**供给服务**（供水、灌溉）与**支持服务**（生态基流）。

### 5.2 口径：水位族是四个灾害族里口径最清楚的一族

四类合约的规则文本自带站点 ID、参数码、基准面、触发阈值、时区与截止时刻（本轮实测存档于 `research/raw/water_level_contracts.json`）：

| 合约 | 口径（规则原文要点） | 结算源 |
|---|---|---|
| Great Salt Lake 2026 最低水位 | 站点 10010000、参数码 62614、基准面 NGVD 1929、单位 ft、区间 2026-01-01 → 2026-12-31 | `waterservices.usgs.gov/nwis/dv/?sites=10010000&parameterCd=62614&...&format=rdb` |
| 莱茵河（Kaub）恢复正常 | 站 25700100 首次读到 **≥ 77 cm**（GlW，低于此值莱茵航运结构性受阻），柏林时间，单次读数即触发 | `pegelonline.wsv.de` |
| 多瑙河（布达佩斯） | 站 HU442027 首次读到 **≥ 93 cm**（ICPDR 官方低水位） | `danubehis.org` |
| Lake Powell 最低水位 | 2026-08-17 合约创建起至 2027-03-31 的日最低库水位，USBR 公布；备用源 `lakepowell.water-data.com`，冲突时以 USBR 为准；**以 2027-04-15 时点的 USBR 数据为准** | `data.usbr.gov/catalog/2362/item/508` |

### 5.3 真值可达性重测结果（`water_level_truth_replay_summary.json`）

| 族 | 腿数 | 真值可达 | 真值可重建 | 判定 |
|---|---|---|---|---|
| GSL 最低水位 | 4 | ✅ | ✅ | 与市场最看好的档一致（腿价和 1.0185 自洽） |
| 莱茵河 Kaub | 14 | ✅ | 5/14（仅最近 30 天） | 最新事件的 5 腿全部一致；早期 9 腿部分可核或不可核 |
| 多瑙河 | 5 | ❌ | ❌ | JS 前端，找不到 JSON 端点 |
| Lake Powell | 4 | ❌ | ❌ | USBR WAF 全路径拦截，备用源是 JS 应用 |

具体：

- **GSL 破解**：先前 400 是因为 `parameterCd=626` 是截断码；用契约自带的 `parameterCd=62614&format=rdb` 即通，2026 年有 **328 个发布日**，最低值 **4189.4 ft（2026-10-10）**，落在市场最看好的档「4,189.3 or 4,189.4 ft」（Yes 0.9805）。但事件到 2027-01-02 才结束，**这是「迄今最低」的暂定真值**，不是结算真值。
- **莱茵河可达但不可重建**：WSV 的 REST API（`/webservices/rest-api/v2/stations/25700100/W/measurements.json`）返回 15 分钟水位 JSON，但**只保留约 30 天**（给更早的 `start` 也只回 30 天，`/mean.json` 404）。实测首次 ≥ 77 cm 的穿越发生在 **2026-11-17T23:00（柏林）**。因此：10 月 30 日创建、11 月 18 日结算的第三个事件 **5 腿全部一致**；8–9 月结算的两个事件，8 月那一组 5 腿**完全不可核**（区间整体早于保留窗），9 月那一组 3 腿不可核 + 2 腿部分可核。TLS 为自签证书，取数须关闭校验并在结果里标注 `tls_unverified`。
- **多瑙河**：页面 762KB 是 JS 外壳；对 14 个 script grep 请求路径、`/api/*` 猜测、ICPDR 页（403）、DanubeWatch（自签证书，路径全 404）均未找到机器可读端点。
- **Lake Powell**：契约自己写明备用源 `https://lakepowell.water-data.com/`，实测是 JS 应用（`/` 空体、`/data/` 403）；USGS 科罗拉多河各站均无 62614 湖泊高程序列，**没有 USGS 替代源**。

### 5.4 结论：路径 D 从「整族阻塞」改为「两族可测、两族不可测」

而且新增了两个必须分开记录的性质：

- **reachability**：今天能不能取到真值（GSL ✅、莱茵 ✅、多瑙 ❌、鲍威尔 ❌）；
- **reconstructability**：结算当时可见的真值今天还能不能重建（GSL ✅、莱茵只有最近 30 天 ✅）。

价格自洽性也顺带得到：GSL 事件腿价和 **1.0185**、Powell **1.0035**，两个都自洽（与干旱族 3/36 自洽形成对照）。

**路径 D 的定位因此改变**：它不是一个可成面板的族（GSL 只有 1 个事件 4 腿、莱茵 3 个事件 14 腿且多数不可重建），而是**「结算口径 → 真值重放」的程序样板**——它演示了如何把契约文本翻译成可执行的真值查询，以及在源本身只保留有限历史时如何诚实降级（`consistent` / `consistent_but_partial` / `unverifiable`）。真正的服务侧接口（供水、灌溉、生态基流）仍需另接水量—服务映射，本轮未做。

**遗留**：Lake Powell 与多瑙河仍不可复核，与「中国登陆阶梯结算源 HTTP 468」同类；若要启用这两族，须先解决真值可达性（可考虑 EnergyStream / USBR 点数据服务 / ICPDR 官方数据门户）。

### 5.5 新增可达子族：美国河流水位（St. Johns River at Cocoa）

普查尾部时发现一个此前漏掉的美国水位合约（`research/raw/disaster_tail_bundles.json`）：

- 规则：**最高河面高程（ft）**，站点 USGS `02232400`（NWS 站 `COCF1`），窗口为合约创建至 2026-11-30 23:59 ET，取窗口内**单次最高读数**（不需持续），数值按 USGS 原文不取整；
- 结算源：`https://waterservices.usgs.gov/nwis/iv/?sites=02232400&parameterCd=00065&period=P30D&format=rdb` —— **机器可读**（实测 15 分钟读数，最新 2026-11-25 为 18.44–18.46 ft）；
- 5 腿、成交 $6,738、腿价和 **1.0140**（自洽）；市场价压在「18.70 to 18.99 ft」（Yes 0.9675）；
- **限制**：`nwis/dv`（日值）对该站返回 `# No sites found` → 每日最高值序列不存在，只能靠 `nwis/iv` 的 30 天保留窗重建；窗口若超出 30 天则不可重建（同莱茵的降级问题）；
- **结构性细节**：规则写明「each bracket includes both of its listed bounds」，而档位含 "Below 18.30" 与 "18.30 to 18.49" → **相邻档在 18.30 处重叠**，腿价之和因此是**概率和的上界**而不是概率和，价格自洽闸门在此类非互斥阶梯上会误判（见 §7.1）。

**路径 D 的范围因此扩大**：可复核的水位子族从「欧洲两条 + 美国一条湖」变成「欧洲一条河 + 美国一条湖 + 美国一条河」，且新增的这条是**洪涝调节服务**（河道行洪能力）而不是供水服务。

---

## 6. 路径 E：野火强度 → 碳库与土壤保持服务

野火族 16 个事件 / 38 腿 / 2,901,221 USD，全部是**单次事件 containment 类**二元合约（是否在 X 日前完全控制、是否烧到 Santa Monica/Malibu、燃烧面积 15,000–20,000 acres），`resolutionSources` 全空。

单次事件合约跨事件不可比，**不能成面板**。但「燃烧面积（acres）」是一个**强度量**，与年度震级阶梯同构：若能找到一个逐事件、逐年的火灾强度序列（例如按火场逐日面积更新），就可以把 containment 合约改造为强度阶梯族。对应的生态系统服务是碳库损失、土壤保持与流域调蓄。

### 6.1 数据侧已实测：2026 年起逐事件可读（`wildfire_intensity_probe.json`）

NIFC/WFIGS ArcGIS hub（`services3.arcgis.com/T4QMspbfLg3qTGWY`，615 个要素服务）**完全机器可读**。`WFIGS_Interagency_Perimeters_Current`（FeatureServer/0，119 字段）每条记录给：

`poly_GISAcres` / `attr_CalculatedAcres` / `attr_IncidentSize`（过火面积，acres）、`attr_PercentContained`、`attr_FireDiscoveryDateTime`、`attr_ContainmentDateTime`、**`attr_EstimatedCostToDate`**、`attr_EstimatedFinalCost`、`attr_POOState`、`poly_DateCurrent`（周界版本时间）。

2026 年最大火灾实测：

| 事件 | 面积（acres） | 控制度 | 扑救成本估计 |
|---|---|---|---|
| Aspen Acres (US-CO) | 102,003 | 96% | $103,600,000 |
| GRASSHOPPER (US-OR) | 93,971 | 98% | $142,370,633 |
| Hagen (US-OR) | 61,380 | 99% | $96,871,635 |
| Wrights Spring (US-OR) | 55,134 | 100% | $43,418,794 |
| TIMBER (US-CA) | 25,350 | 100% | $185,257,000 |

**但合约相关的 2025 年不可达**：历史周界服务 `InterAgencyFirePerimeterHistory_2020s_Read_Only` 最新年 2024、`WFDSS_InteragencyFirePerimeterHistory_AllYears` 最新年 2023、`Historic_Geomac_Perimeters_Combined_2000_2018` 覆盖 2000–2018；当前周界服务里 Palisades / Eaton / Kenneth / Sunset **0 行**；CAL FIRE 要素服务在本环境连接重置、`www.fire.ca.gov/incidents/2026` 403；NASA FIRMS 需 API key（HTTP 400）。

### 6.2 更深的卡点：合约规则不自足

即使有数据也复核不了，因为平台的这批 containment 合约**描述只有一句话**（“This is a market on predicting the date when the Palisades fire will be fully contained.”，成交 $711,587；“50% contained?” 版 $275,506），`resolutionSource` 为空，**没有指定数据源、没有定义 “contained” 的操作口径、没有指定用哪套逐日报告**。

因此路径 E 的卡点分成两层：

* **数据层已验证**：强度阶梯所需的逐事件面积 + 控制度 + 日期，从 2026 年起机器可读 → 强度阶梯**可构造**（例如“某月内某县过火面积落在哪个区间”的 neg-risk 阶梯，与 `Highest earthquake magnitude in 2026?` 同构）；
* **契约层未解决**：现有合约**不能**充当该阶梯的已结算样本（规则无源、口径未定），所以“新造合约”不可避免（本仓库只能造研究用清单，不能造市场）。

### 6.3 服务侧接口与所需外部数据

| 接口 | 映射 | 需要的外部数据 |
|---|---|---|
| 碳库损失 | 过火面积 × 碳密度 × 燃烧严重度 | MTBS burn severity 30 m 栅格 |
| 土壤保持 | 过火面积 × 土壤流失系数 × 恢复年限 | BAER 土壤侵蚀/生产率（USFS） |
| 流域调蓄 | 过火面积 × 泥沙淤积量 × 洪峰增量 | BAER / Water Resources 泥沙输移 |

后两类外部数据本轮**未实测**可达性。

**一条附带收获**：`attr_EstimatedCostToDate` 给出**逐事件扑救成本**（上表 4,340 万至 1.85 亿美元），这是本项目第一次拿到逐事件货币量。但必须写明：**扑救成本 ≠ 总经济损失**，不能当作服务损失使用。

---

## 7. 路径 F（负面证据，必须保留）：服务定价合约 → Identifiability of WTP

`GLOSSARY.md` 的 **Identifiability of WTP** 是本项目的中心理论缺口：合约价格锁定的是概率，WTP 是货币边际效用，`E[V] = p·V_Yes + (1−p)·V_No` 在不知道 V_Yes / V_No 时无法还原。

绕过它的唯一办法是找到**以服务本身的价格结算**的合约（信用/配额/水权/PES/保险），使价格本身就是货币量。`service_contract_scan.py` 用 24 条检索词扫 gamma public-search，保留成交 ≥ $1,000 的事件共 **384 个**，累计成交 **$351,788,809**：

```
service_priced_candidates = 0
```

逐词核查显示命中全为噪声：`carbon credit` → Gemini Carbon 模型发布；`forest carbon credit` → Nottingham Forest FC 足球赛；`biodiversity credit` → Credit One Charleston Open 网球赛；`hail insurance` → 奥斯卡/电影榜；`water right(s)` → Joe Rogan 播客；`cap and trade` → SpaceX IPO 市值；`ecosystem service` → Intuit 营收与电话会议。唯一真实的非概率合约是 `natural gas price` 阶梯，但那不是生态服务。

**结论**：平台上不存在服务定价型环境合约，Identifiability of WTP 不可从市场侧绕过。这与 `research/carbon-market-scan.md`（票 07）一致，是独立复查得到的加强证据，并且应当作为论文的负面结果而非沉默略过——它正是「两通道分解」（**Two-channel decomposition**）存在的理由。

### 7.1 召回边界：描述级复查（`service_contract_recall.json`）

第一轮只看了标题，而 gamma 的检索结果同时返回描述、标签与结算源。因此用同一套词表在**描述文本**上重跑，并把检索下限从成交 $1,000 撤掉：

- 24 条检索词、**400 个去重事件**（其中仅 17 个成交 < $1,000 → **成交门槛不是零结果的原因**）；
- 三个检测器：标题级「价格词 × 服务词」**0** 命中；描述级「价格词 × 服务词」**6** 命中；环境词 × 价格词 **12** 命中；
- 18 个进入人工审读的合约**全部是假阳性**：9 条 "Major Space Weather events"（"severity level 3" + "solar" 触发）、2 条学生贷款还款（利率）、4 条 Stripe 估值（NPM Price）、1 条加拿大限制对美电力出口（关税/价格措施）、1 条「2026 年十亿美元级灾害是否破纪录」（用的是成本估算方法学）；
- **描述级命中数为 0 个真实的服务定价环境合约** → 负面结论在描述级审计下依然成立。

### 7.2 阳性对照：平台确实有价格阶梯，只是不给生态服务

同一批检索里出现一个**价格阶梯**族（`Price of dozen eggs in <month>`，结算源 FRED `APU0000708111`，BLS CPI 蛋价）：15 个事件、单事件成交最高 $329,150、合计逾 $1.7M、每事件 6–10 档。这说明：

- 平台**能**承载「价格本身」的阶梯合约（与 **Energy-price leg** 同构），因此「0 候选」不是平台能力问题，而是**环境服务没有被定价**；
- 但该族的结算源 FRED 在本机经代理**超时不可达**（`fred.stlouisfed.org/graph/fredgraph.csv` 无响应），所以它只能作为阳性对照，不能作为真值可复核的样本。

### 7.3 第四种合约结构：尾部合约（`disaster_tail_bundles.json`）

本轮普查尾部时发现三类不是阶梯的合约，它们的成交额远高于多数阶梯：

| 类型 | 例子 | 成交 | 结构 | 结算源 |
|---|---|---|---|---|
| **复合尾部二元** | "Natural Disaster in 2026?"（Cat 5 美国登陆 **或** 10kt+ 流星 **或** VEI≥6 火山 **或** 8.5+ 地震） | $255,812 | 1 腿二元 | 事件级无 `resolutionSource`，规则在上传的 PDF 里 |
| 同上 | "Major volcano eruption (VEI ≥6) in 2026?" | $148,600 | 1 腿二元 | 同上 |
| 同上 | "Will a cat 5 hurricane make US landfall during Hurricane Season 2025?" | $188,260 | 1 腿二元（已结算 No） | 同上 |
| **货币尾部** | "Will the US break its record for billion-dollar weather and climate disasters in 2026?"（>28 起十亿美元级事件，现行纪录 28，2023 年） | $3,548 | 1 腿二元 | Climate Central 十亿美元级灾害报告（托管 NOAA/NCEI 数据集） |
| **河面高程强度** | "Highest St. Johns River level at Cocoa by November 30?" | $6,738 | 5 档非互斥阶梯 | USGS `nwis/iv` 02232400 / 00065 |

三点可写进论文的观察：

1. **尾部合约的成交额集中在「复合事件」而非单族阶梯**——市场愿意为「今年会不会出大事」定价，但不为单一灾害变量定价；这与本研究「灾害族 → 服务」的路线形成对照。
2. **复合合约的真值必须逐分量复核**：它的每一个分量（NOAA 登陆、Smithsonian GVP、USGS 地震、流星目录）都要单独查，而且事件级 `resolutionSource` 为空 → 无法一键复核。
3. **货币尾部合约（十亿美元级灾害数）是一个新接口**：它的单位是**以货币计价的损失尾部**（≥ $1bn 的事件个数），既不是物理计数也不是概率，理论上比「概率阶梯」更接近服务损失侧；但 Climate Central 的 2026 年度数据要等年度发布，年内不可复核。

---

## 8. 跨路径比较

| 路径 | 服务 | 合约结构 | 真值可复核 | 价格自洽 | 价格优于气候学 | 状态 |
|---|---|---|---|---|---|---|
| A 城市月降水 | 雨洪调蓄（调节） | 51 阶梯 / 46 已结算 | **exact 2 城**（NYC、London）；Seattle 替代口径 | 35/46（≤0.15） | 30/30 有基线的可评分阶梯 | **主线候选**；损失端在 Seattle 一城可估（事件弹性 2.29，**月聚合弹性 1.77，几乎不变**）；**服务侧已乘接（§2.5）**：6 个自洽月的期望损失 $817,401 vs 气候学 $1,092,520，1 inch 毛避免损失 $350,578；但**只在月末读法自洽**（月初 0/8、开盘 1/8）→ nowcast 通道；**成本侧结案**：毛避免损失只买得起 11,121 英亩不可硬化面的年化成本（三县土地面积的 0.37%）→ **服务流现值不可估**（§2.5.1）；**跨城面板在市场侧不存在**（10 个候选城 0 条阶梯，§2.5.2） |
| B 干旱 D4 / 作物 | 供水、牧草（供给） | 36 已结算 | **36/36** | **3/36** | 仅 2 个可评分事件 | **数据源**，非市场腿 |
| C 地震周计数 | 坡地保护（调节） | 28 阶梯 / 26 已结算 | 21/26（5 冲突全归因修订） | **24/26** | 20/24 | **主线候选**，服务侧待接 |
| D 湖库水位 | 供水、基流（供给） | 6 事件 / 27 腿 | **GSL 4/4 可重建；莱茵 14 腿仅 5 可重建；多瑙、鲍威尔不可达** | GSL 1.0185、Powell 1.0035 | 不适用（未评分） | **降级为口径样板**：真值查询可执行，但样本量不足以成面板 |
| E 野火强度 | 碳库、土壤保持 | 单次事件 | **数据侧 2026 年起可读**（WFIGS：面积/控制度/日期）；**合约年 2025 不可达** | — | — | 数据侧已验证，**契约侧规则不自足** → 仍不能成面板 |
| F 服务定价合约 | 全服务 | — | — | — | — | **负面证据（0 候选，描述级复查后仍为 0）** |
| G 尾部 / 复合合约 | 全服务（损失侧） | 复合二元 + 货币尾 + 非互斥强度阶梯 | 逐分量复核；Climate Central 年内不可复核 | 河面高程 1.0140 | 不适用 | **结构补充**：成交额最高的一类，但口径最不透明 |

一句话：**真值可复核性与价格含信息量在本样本里几乎不相关**——最好的真值族（B）价格最差，次好的价格族（C、A）真值需要用结算落档而非当前目录来处理。

---

## 9. 一个尚未解决但会决定论文结构的问题：样本量

路径 C 与温度主案例之间的「条件一致性检验」（市场隐含温度分布 → 市场隐含致灾分布）在年尺度上要用 30 个月度温度观测对 4–5 个年度/周度灾害观测；路径 A 的月度城市降水有 8–10 个同月跨城观测可用，但那只是**横向**一致性，不是时间序列一致性。

`research/market-strength-ranking.md` §6 已经把「面板 ≥ 24 个月或 ≥ 3 个年度周期」列为门槛，而温度阶梯（30 个月）是唯一满足的族。**在样本量测算完成前，不应承诺任何跨族条件一致性检验的结论**，也不应把路径 A/C 写成「第二个主案例」——它们目前只能写成「在主案例旁边、并置的、机制不同的独立检验」。

## 10. 与既有票的关系

`.scratch/disaster-contract-startpoint/` 的 5 张票仍然有效，本轮的新发现影响其中三张：

* 票 01（采集地震族）：地震族已实测完毕，26/26 结算可重放，21/26 一致，5 冲突全由目录事后修订解释 → **可以推进到入库级采集**。
* 票 03（耦合检验样本量）：本轮 §9 增加了「降水族是横向、不是时序」这一约束。
* 票 05（族排行表）：本轮新增三个族（地震计数、城市降水、干旱作物），且新增了「价格自洽闸门」这一从未存在过的列。

新增票见 `.scratch/ecosystem-service-paths/`。

---

## 11. 本笔记不可声称什么

* 不能说市场为生态系统服务定价了——四族里没有一族提供服务价格。
* 不能把灾害侧的避免损失影子价格与服务流现值合成同一个 NPV（两套核算框架，见 `research/natural-disaster-contracts-as-starting-point.md` §1）。
* 不能把 Seattle 的 6 个真值冲突算作市场判错（口径替代问题）。
* 不能把 Hong Kong / Seoul 的 Brier 当作准确性证据（真值未通，`truth_kind="unresolved"`）。
* 不能声称 26 个地震窗口构成统计推断样本；不能声称 36 个干旱事件提供了价格证据。
* 不能声称 USGS 目录可以按结算时点重放（已实测不可行）。
* 不能把 Seattle 的事件级损失弹性当作「市场隐含分布可以用于估值」的证据——两者尚未接上。
* 不能把 Seattle 的损失报告率 81.8% 当作损失完整性；未登记损失的事件仍存在。
* 不能把 GSL 的「迄今最低 4189.4」当作结算真值（事件 2027-01-02 才结束）。
* 不能说莱茵河事件「已全部复核」：只有 2026-10-30 创建的那一组 5 腿在保留窗内，早期两组多数不可核。
* 不能说 Lake Powell 与多瑙河「不可达是因为源不存在」——只能说我方环境取不到。
* 不能把「服务定价合约 0 候选」说成「平台不能给环境定价」：平台有价格阶梯（蛋价族，单事件成交逾 $32 万），只是没有**环境服务**的价格阶梯。
* 不能把 St. Johns 河面高程的 5 腿当作互斥阶梯（规则含「both bounds」，与 "Below 18.30" 重叠），也不能把其 30 天保留窗以外的时期算作已复核。
* 不能把复合尾部合约（"Natural Disaster in 2026?"）的成交额当作灾害族「被市场定价」的证据：它的价格对应的是一个跨灾种的复合事件概率，不是任何单一生态服务。
* 不能把 Climate Central 的十亿美元级灾害数当作年内可复核的真值（年度发布口径）。
* 不能说路径 A 有「五城面板 + 损失验证」：损失端只覆盖美国两城，且只有 Seattle 支撑得起损失函数（NYC 90 个事件月里仅 2 个月有损失报告）。
* 不能把调蓄情景的避免损失当估值：模型总损失 $2.49M 对报告总损失 $188.2M（log-log 拟合对大事件系统性偏低），且未扣建设与运维成本。
* 不能把月聚合斜率（1.77）与事件级斜率（1.90）当成两个独立估计：两者同源同城同数据，只是聚合层级不同；月聚合把解释变量换成市场定价的那个量，代价是样本 23 → 21。
* 不能把 GDACS 当损失源：它机器可读但没有货币损失，且 2026 年内 GBR / HKG / KOR 零事件。
* 不能说野火族的真值「已解决」：WFIGS 只覆盖到 2024 年，合约年份 2025 的四个火灾在当前周界服务里 0 行，CAL FIRE 在本环境不可达。
* 不能把野火合约当强度阶梯的已结算样本：平台那批 containment 合约的描述只有一句话、`resolutionSource` 为空，没有指定数据源与 “contained” 口径。
* 不能把 `attr_EstimatedCostToDate`（扑救成本）当作火灾造成的经济损失，更不能当作生态系统服务损失。
* 不能把 §2.5 的期望避免损失当作**气候意义上的影子价格**：月末读法是条件于本年天气的现在预报，与气候学分布的差额主要是信息优势，不是气候信号。
* 不能把 §2.5 的「链能闭上」说成「服务估值已可得」：毛避免损失未扣建设与运维成本，且服务流现值需要多年折现，两套核算框架仍不能合成同一个 NPV。
* 不能把 Seattle 城市降水阶梯的 6 个「真值冲突」当市场判错：合约结算用 “Seattle City Area”，我方真值是机场站（替代口径）；服务侧链条只能用合约自己的结算档作为区间删失实现值。
* 不能把月初 / 开盘读法的不可用说成「我们没找到好价格」：8 条阶梯里 7 条在月初前 0.4–7.1 天才创建，市场本身就没有提供预报读法。
* 不能把地震族「窗口前自洽的读法」说成「市场提供了预报」：自洽不等于有信息量（窗口前 Brier 0.763 对气候学 0.826、P(真值档) 0.217），有信息的读法出现在窗口被部分填满之后。
* 不能把「某族在窗口前没有自洽读法」说成市场的一般性质：地震族有、城市降水族没有 —— 这是族的性质，必须逐族声明。
* 不能说本项目已得到「城市雨洪调蓄服务的市场估值」：单城、单季（2026 年 3–10 月，6 个自洽月）、毛损失、替代口径真值，四条限制必须同时声明。
* 不能把 §2.5.1 的「买得起的面积」说成服务估值：成本侧按每英亩计价而服务侧是全市流量，分母（服务面积）从未定义；在损失函数自身的口径下，流量覆盖不了资产（最宽松 0.37%，保守 0.017%）。
* 不能把 CAST 的单位造价当作 Seattle 的造价：2018 美元、Chesapeake 辖区口径、无太平洋西北区域指数；且同一工作簿存在两套单位系统（每不可硬化英亩 vs 每已处理英亩），公开年化口径之间还差约一个数量级（$330 对 $3,071／英亩／年）。
* 不能把 1 inch 滞蓄的毛避免损失当作物理可达的量：月级损失函数把滞蓄当成「月降水减少 1 英寸」，有限滞蓄设施做不到 → 毛避免损失是上界。
* 不能说跨城可比面板是「损失侧数据不足」：损失侧有 Chicago（57 个有损失事件跨 19 年）、LA、Houston 等大量事件，缺的是市场侧阶梯（10 个候选城 0 条）。

## 12. 复现方式

```bash
# 全部脚本使用 urllib + 7890 代理；无第三方依赖（环境无 requests）
python research/raw/disaster_family_legs.py --tags precipitation,drought,earthquake,volcano
python research/raw/precip_city_panel.py
python research/raw/urban_flood_damage_panel.py
python research/raw/flood_event_dedup.py
python research/raw/flood_event_damage_model.py
python research/raw/drought_truth_replay.py
python research/raw/drought_market_scoring.py
python research/raw/earthquake_weekly_replay.py
python research/raw/earthquake_revision_probe.py
python research/raw/service_contract_scan.py
python research/raw/water_level_probe.py
python research/raw/water_level_truth_probe.py
python research/raw/water_level_contracts.py
python research/raw/water_level_truth_replay.py
python research/raw/price_coherence_sensitivity.py
python research/raw/service_contract_recall.py
python research/raw/disaster_tail_bundles.py
python research/raw/wildfire_intensity_probe.py
python research/raw/flood_month_aggregation_test.py
python research/raw/flood_storage_scenario.py
python research/raw/nonus_loss_sources.py
python research/raw/precip_service_bridge.py
python research/raw/lead_time_profile.py
python research/raw/cost_source_probe.py
python research/raw/cost_source_probe2.py
python research/raw/third_city_probe.py
# cost_side_cast.py 需要先下载 CAST 造价工作簿（URL 见脚本 docstring）：
#   research/raw/cast_developed_bmp_unit_costs.xlsx
python research/raw/cost_side_cast.py```

包内模块（需 `PYTHONPATH=src`；两族已有冻结快照，见 §14）：

```bash
# 采集（网络）
PYTHONPATH=src python -m course_eco_service.pipeline.collect --family precip_city_monthly
PYTHONPATH=src python -m course_eco_service.pipeline.collect --family earthquake_weekly

# 市场侧：两个截止口径 / 六个读法，均过价格自洽闸门后才打分
PYTHONPATH=src python -m course_eco_service.pipeline.precip_family --snapshot data/raw/<stamp>
PYTHONPATH=src python -m course_eco_service.pipeline.earthquake_family --snapshot data/raw/<stamp>
```


注：`research/raw/precip_truth_cache.json`、`research/raw/drought_truth_cache.json`、`research/raw/acis_daily_cache.json`、`research/raw/third_city_probe_cache.json` 等缓存可删除后重跑（会显著变慢）；`research/raw/*.xlsx` 是外部工作簿副本，重跑前需手动下载。

`research/raw/` 产物不在 `scripts/checksums.py` 的校验范围（该脚本只覆盖 `data/raw`、`data/reference`、`figures`、`tables` 与 `data/processed/` 的 11 个固定文件），因此新增产物不需要更新 `CHECKSUMS.sha256`。

真值侧（ACIS / Met Office / USGS / USDM）的取数与重建仍是网络绑定、逐族不同的代码，暂留 `research/raw/`；包内模块以 `--truth` CSV 接受外部真值表（降水：`city,month,truth_value,truth_kind,truth_source`；地震：`title,count,count_source`）。价格自洽闸门的唯一定义在 `src/course_eco_service/pipeline/coherence.py`，`research/raw/price_coherence.py` 改为 re-export 它。

---

## 13. 已入库的模块（2026-11-26）

灾害族已并入 `src/course_eco_service/pipeline/`，但**只进市场侧**：估计器核心（`pipeline/implied.py`）与价格自洽闸门（`pipeline/coherence.py`）只有一份，族模块只做适配（标题与档位解析、日历月与 ET 窗口、多个读法的截止时刻）。

| 模块 | 作用 |
|---|---|
| `pipeline/coherence.py` | 价格自洽闸门（唯一实现；`research/raw/price_coherence.py` re-export 它） |
| `pipeline/contract_time.py` | 城市时区与夏令时（手写，无 tzdata 依赖）、本地日历月、合约月解析 |
| `pipeline/precip_family.py` | 城市月降水族：`month_end` 与 `end_date` 两个截止口径、各自过闸门、真值 join（`truth_kind` 三态） |
| `pipeline/earthquake_family.py` | 地震周计数族：ET 窗口、六个读法（open / 窗口前 3 天 / 窗口起点 / 窗口中点 / 窗口终点 / 结算）、闸门与打分 |
| `collect.py` | 新增 `precip_city_monthly`、`earthquake_weekly` 两个 Family（自由文本检索，无标签） |
| `reproduce.py` | 新增 `--with-precip-family`、`--with-earthquake-family`（默认关闭，不进默认串联） |

**冻结边界**：主案例路径零改动 —— `buckets.parse_bucket`、`pipeline/implied.py`、`pipeline/panel.py`、`export/check.py`、`scripts/checksums.py` 均未改；用冻结快照重跑 `pipeline.implied`，31/31 行与 `data/processed/implied_scores.csv` 逐位一致（mean_overround −0.002968、30/30 胜气候学、顶档命中 25/30、mean prob 0.661906）。新族的产物写在 `data/processed/precip_family_*.csv|json` 与 `earthquake_family_*.csv|json`，但**尚未进入 `scripts/checksums.py` 的清单**（前置条件是冻结快照入库并被论文采用）。

**未做（截至 §14 之前）**：两族没有冻结快照，包内模块只做了合成快照的冒烟测试；真值侧仍留在 `research/raw/`。§14 记录了两族的真实快照与包内复现结果，以及这一步纠正的四个事实：标签路由、标题空白、夏令时窗口、结算印价。

---

## 14. 冻结快照与包内复现（2026-11-26）

两族已各自采集成冻结快照，包内模块直接读快照复现：

| 族 | 快照 | 事件 | 腿 | 带成交历史的腿 |
|---|---|---|---|---|
| 城市月降水 | `data/raw/20261125T233014Z` | 51 | 364 | 364 |
| 地震周计数 | `data/raw/20261125T233443Z` | 28 | 224 | 224 |

### 14.1 采集这一步就纠正了两个事实

1. **自由文本检索不足以定义一个族。** 只跑 public-search 的快照只有 49 个降水阶梯，缺 2025 年 12 月的纽约与西雅图两个阶梯；补上 `precipitation` 标签（tag 103041）后才是 51，与研究侧普查一致。地震族同理补上 `earthquake` 标签（tag 100184）。教训：族的定义必须同时写清标签路由与检索词，任何一条单独的路由都不完整。
2. **四个 6.5 阶梯的标题里有两个空格**（"worldwide  September 7"）。研究脚本的正则吞掉了它们，包内模块因此一度只解析到 24 个阶梯。标题解析必须容忍空白串。

### 14.2 真值窗口：夏令时不是细节

研究 replay 用固定的 −4h 把合约窗口折算成 UTC。对 8–10 月的窗口这是对的，对 11 月的窗口是错的：2026 年夏令时在 11 月 1 日结束，此后 Eastern 是 EST（−5），00:00 Eastern = 05:00 UTC 而不是 04:00。包内 `window_bounds()` 在每个边界读偏移，因此与研究脚本在 11 月窗口上不同。

重算 26 个已结算窗口的 USGS 计数后：**计数没有一项改变**（差异只在键上）。也就是说，五个「市场结算档 ≠ 现行目录计数」的冲突不是时区造成的，来源仍是目录事后修订（ADR-0001 的同构问题）。这次重算的价值在于排除一个替代解释，而不是改数字。

### 14.3 两种估计量，必须写清

同一个隐含分布可以按两种已实现事件打分：

- **按市场自己的结算档**（`market_brier`）：主案例 `pipeline/implied.py` 用的就是这个（`realised = winning`），回答「市场有没有给自己的结算定价」。
- **按观测到的真值档**（`truth_brier`）：回答「市场有没有给实际发生的事定价」。研究 replay 的 `market_brier` 其实是这一种，比包内口径更严。

在真值 ≠ 结算档的窗口上两者必然不同。包内两个族模块现在同时输出两种，以及气候学基准的两种，摘要里分别是 `mean_market_brier` / `mean_truth_brier` / `mean_climatology_brier` / `mean_climatology_truth_brier`。

### 14.4 结算印价污染了「结算时刻」读法

降水族的 `end_date` 读法取的是合约结算时刻之前最后一条成交价 —— 但结算印价把赢家腿打成 1.0，于是价格向量里混进了结算本身的信息，而不是预测。结果：`end_date` 的自洽率（39/51）低于 `month_end`（43/51），按结算档打分的 Brier 也更差（0.133538 对 0.067538）。**月末读法才是诚实的 nowcast 读法**；地震族的 `window_end` 与 `settle` 两个读法取到同一条最后成交价、给出完全相同的数字，是同一个现象的另一种表现（结算紧接在窗口结束之后）。

### 14.5 包内数字

城市月降水（快照 `20261125T233014Z`；51 个合约、46 个已结算、50 个通过划分检查、30 个有真值、24 个真值落在赢家档、6 个冲突 —— 6 个冲突全部是西雅图，合约结算口径是 NOAA/NWS 的 "Seattle City Area" 区域汇总，我们手里只有机场站）：

| 读法 | 自洽 | 打分 | 市场 Brier（结算档） | 市场 Brier（真值档） | 气候学 Brier | 市场胜气候学 |
|---|---|---|---|---|---|---|
| `month_end` | 43 | 39 | 0.067538 | 0.395437 | 0.784103 | 26 |
| `end_date` | 39 | 35 | 0.133538 | 0.348116 | 0.806204 | 24 |

地震周计数（快照 `20261125T233443Z`；28 个合约、26 个已结算、26 个有真值、21 个真值落在赢家档、5 个冲突）：

| 读法 | 自洽 | 打分 | 市场 Brier（结算档） | 市场 Brier（真值档） | 气候学 Brier（真值档） | 市场胜气候学 |
|---|---|---|---|---|---|---|
| 窗口起点 | 23 | 21 | 0.801883 | 0.771172 | 1.586667 | 19 |
| 窗口中点 | 24 | 22 | 0.717203 | 0.693298 | 1.612727 | 20 |
| 窗口终点＝结算 | 26 | 24 | 0.276675 | 0.427308 | 1.662500 | 23 |

地震族在真值口径下与研究 replay 完全一致（`mean_truth_brier` 0.427308 对 0.427）。「窗口前 3 天」与「开盘」两个读法没有可用价格（complete = 0）：这些阶梯在窗口开始前基本没有成交。

### 14.6 复现

```bash
export HTTPS_PROXY=http://127.0.0.1:7890 HTTP_PROXY=http://127.0.0.1:7890

# 侧表（真值与气候学；气候学离线从缓存算，真值需要网络）
python research/raw/precip_side_tables.py --snapshot data/raw/20261125T233014Z
python research/raw/earthquake_truth_and_climatology.py --snapshot data/raw/20261125T233443Z

# 包内两个族
PYTHONPATH=src python -m course_eco_service.pipeline.precip_family   --snapshot data/raw/20261125T233014Z   --truth research/raw/precip_truth_table.csv   --climatology research/raw/precip_climatology.csv
PYTHONPATH=src python -m course_eco_service.pipeline.earthquake_family   --snapshot data/raw/20261125T233443Z   --truth research/raw/earthquake_truth_table.csv   --climatology research/raw/earthquake_climatology.csv
```

### 14.7 边界没有变

两个族仍然是描述性证据：样本量（§9）不允许报 p 值；降水族的服务侧结论仍然是单城结论；新族的产物虽然落在 `data/processed/`，但**仍不进入 `scripts/checksums.py` 的清单**，因为论文还没有采用它们的数字 —— 采用是进入校验清单的前置条件。

---

## 15. 路径 H：温度排名族（同一变量、序数重述）

第二轮服务族扫描（`eco_service_family_scan.py`，20 条检索词：heat / hottest / heat wave / temperature record / days above 95 / air quality / AQI / PM2.5 / smog / ozone / snowpack / snow water equivalent / snowfall / river pollution / water quality / beach closure / red tide / fish kill / power outage / wildfire smoke）命中 69 个事件、$61,600,939 成交。滤掉体育、AI 发布、选举、crypto、FAA ground stop 等噪声后，**唯一能接上主案例的族是温度排名族**：它与主案例是同一个物理变量、同一份真值源（`data/reference/GLB.Ts+dSST.txt`），但把同一个量写成**序数**而不是**区间**。

### 15.1 族的结构

用 27 条检索词扫出 83 个去重事件，其中 42 个属于本族，成交合计 **$30,099,798.92**：

| 类型 | 事件数 | 成交额 | 结构 |
|---|---|---|---|
| `month_ordinal` | 15 | $3,520,531 | 「2025 November 1st, 2nd, 3rd hottest on record?」→ 名次档（1st/2nd/3rd/4th or lower） |
| `month_binary` | 19 | $16,412,285 | 「2024 August hottest on record?」→ 单个 Yes/No |
| `month_rank_binary` | 2 | $248,063 | 「2025 August second hottest on record?」 |
| `year_ordinal` | 1 | $3,954,941 | 「Where will 2026 rank among the hottest years on record?」（6 档，仍开放） |
| `year_rank_binary` | 3 | $5,141,194 | 「Will 2025 be the hottest year on record?」等 |
| `year_threshold` | 1 | $668,040 | 「Will NASA record 2023 as the hottest year on record? (1.03°C or higher)」 |
| `any_month_binary` | 1 | $154,745 | 「Will any month of 2026 be the hottest on record?」 |

**关键结构事实**：`month_ordinal` 并不是一个多档 negRisk 事件，而是**若干独立二元市场**（每个名次档一个 Yes/No 市场，标 `negRisk=false`）。所以它的「分布」不是事件级价格向量，而是**各档 Yes 价构成的划分** → 闸门应当是划分检验 |Σp−1| ≤ 0.15，与主案例的区间阶梯同构，而不是事件级价格和检验。这一条把「序数」和「区间」在数学上对齐了，也说明平台的 negRisk 标记不能替代结构判断。

底档标签还有一个坑：部分事件的底档 `groupItemTitle` 只有一个词 **"Lower"**（如 2025-10、2025-09），按标签取不到类 → 必须回落到「含 lower 即为底档」，否则整事件会被当成二元、price_sum = 4.0。修掉之后 **42/42 事件价格自洽**（release 读法 40/40，因为两个未结算事件还没有发布后的价格）。

### 15.2 结算可复现性

真值规则：**某月只与同历月的前序年份比较**（结算语义：GISTEMP 发布时，更晚的年份还不存在），并列取最好名次。40 个已结算事件**全部复现市场自身的结算（40/40，0 冲突）**。这说明平台的名次类合约规则是自足的、可重放的 —— 与地震族的 5 个冲突（目录事后修订）形成对照。

### 15.3 两种读法与数字

沿用 §14.4 的教训，给两种读法：`settle` = 合约 endDate 严格之前最后一笔成交（**可能含结算印价**）；`release` = 目标值最早可能 GISTEMP 发布（月值次月 8 日 00:00 UTC、年值次年 1 月 8 日）严格之前最后一笔成交（**必然在发布之前**）。

| 读法 | 打分 | 市场 Brier（结算档） | 气候学 Brier | 胜气候学 |
|---|---|---|---|---|
| `settle` | 40 | 0.058243 | 0.847923 | 35 |
| `release` | 40 | 0.052560 | 0.847923 | 34 |

分族（settle / release / 气候学 / 成交）：`month_binary` 19 事件 0.063567 / 0.030427 / 0.855902 / $16,412,285；`month_ordinal` 14 已结算 0.077392 / 0.107903 / 0.932326 / $3,520,531；`month_rank_binary` 2 事件 0.000149 / 0.000152 / 0.728269 / $248,063；`year_rank_binary` 3 事件 0.011199 / 0.002911 / 0.483280 / $5,141,194；`year_threshold` 1 事件 0.000144 / 0.000162 / 无基线 / $668,040；`any_month_binary` 1 事件 0.004418 / $154,745。

**读法次序在两个子族之间是反的**：`month_ordinal` 的 settle 读法更好（0.0774 < 0.1079），因为这些合约在 GISTEMP 发布之后才结束（发布在次月 8 日，结算更晚）→ settle 读法含结算回声；`month_binary` 的 settle 读法更差（0.0636 > 0.0304），因为这些合约在发布前就截止 → settle 读法比 release 读法更早、信息更少。**结论：「在结算时刻读价」这条约定跨族不安全**，必须逐族确认合约截止相对发布时刻的位置；本族能给出的诚实读法是 release 读法。

### 15.4 它对生态服务主题意味着什么

不意味着什么。这族测的是**同一物理变量的另一种问法**，真值与服务侧都与主案例重合，因此它能提供的是**方法学证据**而非新的生态服务通道：

1. **序数化不损失信息量，反而更贴近服务叙事**：服务侧的损失函数对温度异常往往是单调的，序数排名正是「相对历史有多异常」的可观测代理；本族证明市场对序数问题给出的价格同样是自洽分布（42/42），且信息量与区间阶梯同量级（Brier 0.05–0.11 对主案例 0.295878）。
2. **它给主案例提供外部对照**：同一变量、同一真值源、另一族市场 → 若序数族与区间族的价格都指向同一档，可作为「市场对温度异常分布的定价与问法无关」的证据（这是对「温度异常定价能否转成生态服务估值」的上游稳健性）。
3. **它不提供任何服务流或避免损失**：路径 A 的终止条件（§2.5.1）不变 —— 服务流现值依然不可估。

### 15.5 复现

```bash
export HTTPS_PROXY=http://127.0.0.1:7890 HTTP_PROXY=http://127.0.0.1:7890
python research/raw/temp_rank_family.py
```

---

## 16. 主案例读数窗口敏感性（自我修正检验）

### 16.1 为什么必须做这个检验

§14.4 发现降水族的「结算时刻读法」会被结算印价污染。既然污染机制存在，就必须回头检验**主案例自己**：论文的头条数字（市场 Brier 0.295878 对气候学 1.946929、30/30 胜）是在**合约 endDate** 读的价。如果 endDate 落在 GISTEMP 发布之后，价格向量里就可能混进「答案已知」的成分，头条数字就会偏乐观。

### 16.2 读数窗口与发布时刻

`data/first_release/gistemp_first_release.csv` 的 `first_release_snapshot` 记录了每个目标值**第一次出现在 GISTEMP 快照里的时刻**（例如 April 2024 → `20240511023320`）。逐月比较：

* **28 个月有首发快照**；其中 **27 个月的合约 endDate 早于发布时刻**（中位提前 **12.36 天**，最大提前 64.34 天）；
* 只有 **August 2024** 的 endDate 晚于发布（+4.87 天），而该月两种读法取到同一条成交价，数字完全相同；
* 三个未结算月份（2026 年 9/10/11 月）还没有发布时刻。

也就是说：**温度阶梯的 endDate 读法是发布前读法**，结算无法回声。

### 16.3 数字

`research/raw/main_case_reading_sensitivity.py` 在同一冻结快照（`data/raw/20261113T100627Z`）上，用包内同一套估计器与同一份气候学基线，读两次：

| 读法 | 打分 | 自洽 | 市场 Brier（结算档） | 市场 Brier（真值档） | 胜者概率均值 | 胜气候学 |
|---|---|---|---|---|---|---|
| `settle`（合约 endDate，发布前） | 30 | 30 | **0.295878** | 0.451229 | 0.661906 | 30 |
| `post_release`（GISTEMP 发布之后） | 28 | 27 | 0.049195 | 0.392651 | 0.890159 | 28 |

气候学 Brier 均值 1.946929（与 `data/processed/calibration_tests.json` 一致）。settle 读法逐位复现已发布数字（Brier 0.295878、概率 0.661906），说明脚本与主案例管线同源，可作对照。

### 16.4 结论

1. **头条数字是保守的，不是被污染的。** 发布之后市场明显更准（Brier 0.049195 对 0.295878，胜者概率 0.890 对 0.662）—— 这正是「答案已知后价格收敛到答案」的量化幅度；而论文用的是发布前的读法，因此**不存在结算回声**，反而系统性低估了市场在知道答案后的表现。
2. **污染幅度已经量出来了**，可以直接写进论文的读法约定：任何以「结算时刻读价」为口径的族，都必须检查合约截止相对真值发布时刻的位置；本仓库已有两个反例（降水族的 `end_date`、温度排名族的 `month_ordinal` settle 读法）和一个正例（温度主案例）。
3. **读法约定应当写进方法学**：本仓库现在有三种读法 —— `pre_publication`（发布前最后一笔成交，诚实预报）、`at_end_date`（合约截止，介于两者之间，必须逐族判断）、`post_publication`（发布后，只能作为**回声上限**报告，不能当预测）。

### 16.5 复现

```bash
PYTHONPATH=src python research/raw/main_case_reading_sensitivity.py
```

输出：`research/raw/main_case_reading_sensitivity/scores.csv`（31 行逐月明细）与 `summary.json`。该脚本**不写 `data/processed/`**，主案例产物保持冻结。

