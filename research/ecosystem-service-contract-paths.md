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

---

## 0. 一句话结论

在可自动复核真值的四个灾害族里，**只有「城市月降水」与「地震周计数」两族同时具备可成面板的结构和可读的价格**；**「干旱」族真值 100% 可复现但价格不构成分布**（36 个事件里只有 3 个价格集合自洽）；**「湖库水位」族一半可复核（Great Salt Lake 全通、莱茵河只有保留期内的 5 腿）、一半不可复核（多瑙河、Lake Powell）**，因此降级为「结算口径 → 真值重放」的样板而非主线。所以切中生态系统服务主题的研究路径只有两条能进入主线（城市降水 → 雨洪调蓄服务；地震计数 → 坡地保护服务），另有一条只能作数据源不作市场腿（干旱 → 供水与牧草服务），一条作口径样板（水位 → 供水与基流），以及一条必须作为负面证据保留的路径（服务定价合约 → Identifiability of WTP，实测 0 候选）。

---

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

**结论（路径 A 当前状态）**：市场腿成立（19/19 真值一致、19/19 优于气候学），物理腿在一城上可估（Seattle，弹性 ≈ 2.3），但两者之间的**月度聚合层与损失完整性口径还没搭起来**。这是路径 A 剩下的唯一硬阻塞，已拆成票 05。

### 2.5 路径 A 的可声称边界

可以声称：市场隐含的城市月降水分布，在真值可复核的 19 个已结算城市-月里，与市场自身结算档一致，且优于 1991–2020 气候学基线。
可以声称（新增，物理腿一城）：在 Seattle，事件期降水与 NCEI 报告的财产损失之间有显著正弹性（约 2.3，t=3.5，n=27 事件），对最大单点不敏感；该关系在 0.1–2.0 英寸阈值扫描下稳定。
不能声称：预测市场给出了城市雨洪调蓄服务的估值；或市场隐含分布可用于估计避免损失影子价格（损失端只在一城可估，且市场腿是月尺度、损失腿是事件尺度，两者尚未接上）。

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
| A 城市月降水 | 雨洪调蓄（调节） | 51 阶梯 / 46 已结算 | **exact 2 城**（NYC、London）；Seattle 替代口径 | 35/46（≤0.15） | 30/30 有基线的可评分阶梯 | **主线候选**；损失端事件级已在一城可估（Seattle 弹性 ≈ 2.3），但市场腿（月）与损失腿（事件）尚未接上 |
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
* 不能说野火族的真值「已解决」：WFIGS 只覆盖到 2024 年，合约年份 2025 的四个火灾在当前周界服务里 0 行，CAL FIRE 在本环境不可达。
* 不能把野火合约当强度阶梯的已结算样本：平台那批 containment 合约的描述只有一句话、`resolutionSource` 为空，没有指定数据源与 “contained” 口径。
* 不能把 `attr_EstimatedCostToDate`（扑救成本）当作火灾造成的经济损失，更不能当作生态系统服务损失。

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
```

`research/raw/` 产物不在 `scripts/checksums.py` 的校验范围（该脚本只覆盖 `data/raw`、`data/reference`、`figures`、`tables` 与 `data/processed/` 的 11 个固定文件），因此新增产物不需要更新 `CHECKSUMS.sha256`。
