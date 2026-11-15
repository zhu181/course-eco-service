# 油价分布 → 碳价分布的映射：外部证据笔记

> Phase-2 ticket 02（决策项）：`how should the oil-price distribution map to a carbon-price distribution?`
> 撰写日期：2026-11-14。所有 URL 与数值均在该日 fetch；凡未能亲自打开/读到原文的条目，一律标注 **[未验证]**。
> 目标读者：本仓库方法层作者（`paper/draft.md` 的 value layer、`src/course_eco_service/pipeline/carbon_chain.py` 的 carbon chain）。

---

## 0. 本笔记要解决的决策，以及仓库内的三个锚点

决策：π（carbon-price shadow price）目前是**外部常量**；若要让 π 随 oil-price scenario 变化，需要一条**外部可引用的、量化的** oil→carbon 映射。三条锚点：

1. `paper/draft.md:147`：`V_market = Σ_k p_k · V(T_k)`，其中 `V(T) = [S_base + β·(T − T_ref)] · π`；`paper/draft.md:246,254`：shadow price 解释 99.2% 的 value variance；`paper/draft.md:258`：shadow price 是外部输入，不随 market scenario 变化。
2. `src/course_eco_service/pipeline/carbon_chain.py:54`：`CARBON_PRICE_RANGE = (15.0, 45.0)`（USD/t），第 336 行做 **uniform** 抽样；第 230/316/336 行支持 `--carbon-price` CLI 覆盖；第 568 行注释 "The carbon price is an external input, not market data"。
3. `GLOSSARY.md:87`（scenario-dependent shadow price）、`GLOSSARY.md:91`（WTI 月度阶梯作为 scenario carrier，前提是 "its settlement price can be checked against a public primary series"）；`docs/adr/0002-shadow-price-becomes-a-scenario-function.md`。

**关键的量级事实（必须在做任何映射前先说清）**：仓库当前的 π 区间 15–45 USD/t 与真实 EUA 市场价不在一个量级。ICAP 记录 2025 年 EUA 拍卖均价 **EUR 73.43（USD 82.97）**、二级市场均价 **EUR 74.35（USD 84.01）**（https://icapcarbonaction.com/en/ets/eu-emissions-trading-system-eu-ets，2026-11-14）；欧盟委员会 2025-11-17 专刊给出 2022–2023 年均价约 **EUR 80**、2024 年 **EUR 65**、2025 年在 **EUR 60–80** 之间波动（https://economy-finance.ec.europa.eu/trends-carbon-intensity-and-macroeconomic-role-eu-emissions-trading-system_en，2026-11-14）。非官方来源给出 2026-11-13 现货 **EUR 87.80**（https://tradingeconomics.com/commodity/carbon，2026-11-14，**[非官方，仅作量级参照]**）。
⇒ 结论 A：任何"把 oil 分布映射成碳价分布"的方案，必须先声明 π 的语义是 **EUA 市场价格**（USD/t，量级 ~65–90）还是**碳链隐含单位成本**（仓库现值 15–45）。二者不可混用；若把 EUA 市场价格直接代入现有 carbon chain 常数，value 会整体放大约 3–5 倍。这本身就是第一个可伪证点（见 §8）。

---

## 1. 家族 A：policy-tier scenarios（按政策情景分档，而不是按油价回归）

### 1.1 可用的一手数据：NGFS scenario data

| 项目 | 内容 |
|---|---|
| 情景门户 | https://www.ngfs.net/ngfs-scenarios-portal/ （2026-11-14 fetch） |
| 数据与资源页 | https://www.ngfs.net/ngfs-scenarios-portal/data-resources/ （版本 5，2024 年 11 月发布） |
| 数据下载（IIASA Transition Scenario Explorer） | https://data.ene.iiasa.ac.at/ngfs/ ，RestAPI 说明 https://data.ene.iiasa.ac.at/ngfs/#/extra/API ，Python 包 https://github.com/IAMconsortium/pyam |
| 许可 | https://data.ene.iiasa.ac.at/ngfs/#/license （需在页面上确认具体条款；本笔记未逐条读取条款文本 → **[部分未验证]**） |
| 用户指南（明确列出 carbon price 为提供变量） | https://www.ngfs.net/system/files/2025-01/NGFS%20User%20Guide%20for%20NGFS%20Scenario%20Data%20Access%20%28Updated%20for%20Phase%20V%29.pdf |
| 技术文档 | https://www.ngfs.net/system/files/2025-01/NGFS%20Climate%20Scenarios%20Technical%20Documentation.pdf |
| 交互式结果 | http://climate-impact-explorer.climateanalytics.org/ |
| 更新节奏 | 版本化发布（当前 v5，2024-11）；下一批 **2026 年底**（页面自述） |
| **重要 caveat（数据可用性）** | Kotz et al. (2024) 的 physical-risk 论文已被 *Nature* 撤稿（https://www.nature.com/articles/s41586-025-09320-4.epdf 、https://www.nature.com/articles/s41586-025-09206-5 ，2026-11-14 fetch）；受影响输出为 REMIND-MAgPIE Integrated Physical Damages、NiGEM physical/combined damages 与 "Kotz-Wenz" GDP 变量；**carbon price（transition）变量不受影响** |

### 1.2 NGFS 情景的碳价数值（可引用作"政策档位"锚）

来源：NGFS, *NGFS Scenarios Narratives and Key Findings*（https://pure.iiasa.ac.at/id/eprint/21047/1/NGFS%20scenarios%20narratives%20and%20key%20findings_0_pdf.pdf ，2026-11-14 fetch 本地 PDF）：

| 情景 | 碳价数值 | 出处位置 |
|---|---|---|
| Net Zero 2050（Orderly） | 全球 **100–260 US$2010/tCO2（2030）**、**500–1,250 US$2010/tCO2（2050）** | §2.3 / 图 2.6 附近 |
| Net Zero（IAM 区间） | 2030 年 **100–250 US$/tCO2**、2040 年 **320–430 US$/tCO2**；2070 年左右约 **1,000 USD** | §2.3.5 |
| Regional R5 OECD+EU | 2050 年 **450–1,500 US$/tCO2**（NZ2050 下 OECD+EU 达 **1,500 US$/t**） | §2.4/§2.5 |
| Current Policies | 变化"negligible"；**2030 年至多 10 US$2010/tCO2、2100 年 28 US$2010/tCO2**；REMIND-MAgPIE 假设全球收敛到 **25 US$/tCO2**，GCAM 维持 **0 US$/tCO2** | §3.1、§3.3.5、图 3.14 |
| Delayed Transition | **[本笔记未取到该情景的具体碳价数值 → 未验证]** | — |

**可辩护性评估**：NGFS 给出的是 **shadow carbon price（全球/区域、IAM 口径、US$2010、不含通胀、5 年步长）**，既不是 EUA 现货价格，也不是"油价条件下的碳价"。它的正确用法是 **policy tier 的上限/下限（bounding）**，例如用 "Current Policies ≈ 0–28 US$/t" 与 "Net Zero 2050: 2030 年 100–260 US$/t" 作为 **π 的 plausible band**；把它当作 oil-price 的**函数**没有证据支撑。

### 1.3 另一条 policy-tier 线索：欧盟 ETS 自身的制度档位（比 NGFS 更贴近 EUA）

来源：欧盟委员会专刊（2025-11-17，2026-11-14 fetch，URL 同上）：

- ETS1 现为 **Phase 4（2021–2030）**；cap 2026 年 **1,185.4 MtCO2e**；LRF 2024–2027 为 **4.3%/yr**，2028 起 **4.4%/yr**（ICAP factsheet 亦同）。
- **期货曲线**（policy-implied tier）："Future markets signal only slight ETS1 price increases by 2027: around EUR 2 higher in December 2026 than in December 2025, and EUR 4 higher in December 2027"，且 2026 年之后流动性有限。
- **ETS2 档位**：MSR 触发价 **EUR 45/t（2020 年价）= EUR 58（2027 年价）**；EC(2021b) 的 ETS2 2030 碳价 **EUR 48/t（2015 年价）= EUR 69（2030 年价）**；EC(2025) 的 ETS2 2027 碳价 **EUR 30/t（2023 年价）= EUR 33（2027 年价）**；European Economic Forecast 采用 **EUR 46/t（2027）**。
⇒ 这一族天然给出"**制度驱动的价格阶梯**"（MSR 触发价、拍卖节奏、LRF），与 oil ladder 的情形对应关系是 **policy-driven 而非 pass-through-driven**。

---

## 2. 家族 B：oil-price elasticity of the carbon price（油价弹性映射）

这是唯一有**可引用回归系数**的一族。下面每一条都给出：样本期、频率、被解释变量、系数、标准误/显著性、R²（若有）、出处。

### 2.1 Moulim, Soumbara & El Ghini (2025) —— ARDL，弹性最大的一组
- 出处：*AIMS Environmental Science* 12(1): 165–192，DOI **10.3934/environsci.2025008**；全文 PDF https://www.aimspress.com/aimspress-data/aimses/2025/1/PDF/Environ-12-01-008.pdf （2026-11-14 fetch，存 `research/raw/moulim2025_aims.txt`）。
- 样本：**月度 2015–2023**（Phase III→IV）；被解释变量：**ICE Dec EUA futures**（year-ahead），价格转欧元；解释变量：Brent front-month、TTF gas、Rotterdam coal、电力价格、收入、产出、CPI、汇率。
- **长期（Table 7，ARDL）**：`ln PCoil,t−1 = 0.5834***`（SE 0.1043，t = 5.5952）⇒ **油价上涨 10% ⇒ EUA 长期上涨约 5.8%**；对照 `ln PGas = 0.0742***`、`ln PElec = −0.1154***`、`ln PCoil = 0.0090`（不显著）、`ln PC02,t−1 = −0.5921***`（误差修正）。
- **短期（Table 8）**：`Δln POil,t = 1.0238***`（SE 0.0149，t = 68.57）；`Δln POil,t−1 = 0.2047***`；`Δln PCoil = −0.0196`（不显著）；`Δln PGas,t = 0.0526***`。
- 相对重要性（LMG/CAR）：**油价贡献 83–90%**；模型 **R² = 97.21%**（PCO2 变动）。
- **相关矩阵**：PCO2–POil = **0.99***（近乎共线！），PCO2–PElec = 0.77，PCO2–S = 0.86。
- 解读与警示：**0.99 的相关系数与 1.02 的短期单位弹性在结构上不可信**（价格水平近乎同步的共同宏观驱动，而非传导），且短期弹性接近 1 与长期 0.58 互相矛盾。**应作为"上界/警示"使用，不宜直接作为主映射。**

### 2.2 Lutz, Pigorsch & Rotfuss (2013) —— 弹性最小、最稳健的一组
- 出处：*Energy Economics* 40: 222–232，DOI **10.1016/j.eneco.2013.05.022**；工作论文 PDF https://www.zew.de/fileadmin/FTP/dp/dp13001.pdf （2026-11-14 fetch，存 `research/raw/lutz2013_zew_dp13001.txt`）。
- 样本：**日频 2008-01-01 → 2012-12-31，1,286 obs**；EUA 为最近月 Dec 合约期货；Brent oil；EUA 收益以百分点计。
- **非状态转换 GARCH(1,1)**：Oil **0.0946***（SE 0.0318）、Coal 0.0739**、Gas **0.3536***、DJES50 0.2202***、CRBI 0.2115**、Default spread 0.0068（ns）、Temperature 0.0183（ns）。
- **Markov 状态转换**：Oil **0.0846***（regime 1）/ **0.1205***（regime 2）；Coal 出现符号翻转（0.1645** vs −0.0955*）；似然比检验拒绝 γ(0)=γ(1)（15.821 vs 15.507）。
- 解读：**油价对 EUA 的弹性 ≈ 0.09–0.12（level-of-logs）**，且 regime-dependent；煤的符号翻转提示符号不稳定是常态。

### 2.3 Ma, Yan, Wu & Li (2021) —— 双向、非线性 STR
- 出处：*Frontiers in Energy Research* 9: 735665，DOI **10.3389/fenrg.2021.735665**；全文 https://www.frontiersin.org/journals/energy-research/articles/10.3389/fenrg.2021.735665/full （2026-11-14 fetch，存 `research/raw/ma2021_frontiers.txt`）。
- 样本：**周频 2018-01-08 → 2020-05-27，1,993 obs**（WIND）；STR（LSTR1），被解释变量 ln P_CER，解释变量 WTI futures 与 WTI spot。
- **正向传导（oil→carbon）**：线性 `lnpyy(t−1) = 0.02879`（t = 1.93，**p = 0.0538**，仅边际显著）；`lnpcer(t−1) = 0.30616`（t = 5.01，**p = 0.0000**）；非线性 `lnpyy(t) = 0.23918`（t = 3.97，**p = 0.0001**），γ = 3.70655，c = 3.90187。
- **反向（carbon→oil）**：为正（γ = 232.00853）⇒ **双向反馈**，oil→carbon 的单向结构解释不成立。
- 解读：0.03–0.31 的量级与 Lutz 的 0.09 一致；Ma 的线性主效应在 5% 水平**勉强不显著**（p = 0.0538）。

### 2.4 Maxand (2024) —— 符号随经济周期翻转（决定性的识别性证据）
- 出处：Maxand, S., *European carbon pricing in boom and bust times*，https://smaxand.github.io/maxand_EUcprice.pdf （2026-11-14 fetch，32 页）。
- 方法：**ST-SVAR**，**月度 2006M9–2023M2**；变量：工业产出、dEUA（EUA 期货对数差分）、dBrent、dGas（coal 因与 oil 共线被剔除）。
- 原文："The impact of energy prices on carbon prices is **positive (and significant for an oil price shock) in recession times and negative in expansion times.** This is in line with the results of Friedrich et al. [2020]. In their nonlinear model, they find a positive relation between oil prices and carbon prices which is less strong for the recession period located after 2009."
- 另：识别出的 oil shock 与 Känzig (2023) 识别的 carbon shock 相关系数 **0.33**；carbon→oil 效应在衰退期为负、扩张期为正。
- 解读（**对设计的直接含义**）：**oil→carbon 的符号不是结构参数，而是 regime-dependent 的**；任何"单一斜率"映射必须附带 regime 条件或符号翻转约束（见 §8）。

### 2.5 支持/反对"oil 是碳价的结构性驱动"的旁证
- **Koch, Fuss, Grosjean & Edenhofer (2014)**，*Energy Policy* 73: 676–685，"Causes of the EU ETS price drop: Recession, CDM, renewable policies or a bit of everything?" —— 强调 EUA 价格波动的主要驱动是**政策/监管事件**（cap 收紧、CDM 配额、renewable 政策），而非能源价格本身。**[正文未读，仅经二手引用 → 部分未验证]**
- **Koch et al. (2015)**，*JEEM* 78: 121–139，"Politics matters" —— 监管事件作为 EUA 价格催化剂。**[同上：部分未验证]**
- **de Salles & Lima (2024)**，*Naše gospodarstvo / Our Economy* 70(1): 1–12，DOI **10.2478/ngoe-2024-0001**，CC BY-NC-ND；摘要（https://www.econstor.eu/handle/10419/302747 ，2026-11-14 fetch）：用 causality/cointegration/VECM/GARCH 检验国际碳信用与原油收益的相互作用，结论是"存在短期与长期互动"、"两市场波动率显著关联"。**具体相关系数与 VECM 系数未读到（PDF 直链在本机返回 HTTP 500）→ [未验证]**
- **"The dynamic linkages among crude oil price, climate change and carbon price in China"**（DOI 10.1016/j.esr…，见 https://ouci.dntb.gov.ua/en/works/4EVDXMzl/ ）—— 存在同方向的中国证据，**[未取原文 → 未验证]**。

### 2.6 家族 B 的可辩护性小结
| 论文 | 弹性（oil→carbon） | 样本 | 建议用途 |
|---|---|---|---|
| Lutz et al. 2013 | **0.09–0.12**（GARCH/MRS，日频 2008–2012） | 1286 obs | **主斜率候选（保守）** |
| Ma et al. 2021 | 线性 0.0288 (p=0.0538)；非线性 0.2392 (p=0.0001)；反向亦显著 | 1993 obs, 周频 2018–2020 | 非线性/双向警示 |
| Moulim et al. 2025 | 长期 **0.5834**；短期 1.0238；R² 97.2%；corr 0.99 | 月频 2015–2023 | **上界 + 共线性警示** |
| Maxand 2024 | 符号随 regime 翻转（衰退正、扩张负） | 月频 2006M9–2023M2 | **regime 条件与伪证依据** |

⇒ 若必须给单一斜率，**推荐取 0.05–0.10（level-of-logs，基于 Lutz 2013 与 Ma 2021 的保守端），并把 0.58（Moulim 2025）作为敏感性上界**，而不是反过来。

---

## 3. 家族 C：bounding-only sensitivity（只做边界，不做函数）

这是最"诚实"、也最容易被审稿人接受的一族：**不声称 π 是 oil 的函数**，而是把 π 当作**外生情景变量**，并用公开数据给出 (i) 中心值、(ii) plausible band、(iii) 与"当前 pipeline 默认区间"的关系。

可用锚点（全部 2026-11-14 fetch）：
- **EUA 市场水平**：ICAP 2025 拍卖均价 EUR 73.43（USD 82.97）、二级市场均价 EUR 74.35（USD 84.01）（https://icapcarbonaction.com/en/ets/eu-emissions-trading-system-eu-ets）；欧盟委员会专刊：2022–23 均价 EUR 80、2024 EUR 65、2025 EUR 60–80，期货隐含 2026-12 约 +EUR 2、2027-12 约 +EUR 4（https://economy-finance.ec.europa.eu/trends-carbon-intensity-and-macroeconomic-role-eu-emissions-trading-system_en）。
- **制度边界（policy floor / cap）**：ETS2 MSR 触发价 EUR 45/t（2020 价）= EUR 58（2027 价）；ETS2 2030 模型价 EUR 69（2030 价）；ETS2 2027 的 EEF 假设 EUR 46；ETS1 2025 上限约 EUR 80。
- **长期情景边界（policy tier）**：NGFS Current Policies 0–28 US$2010/t vs Net Zero 2050 2030 年 100–260 US$2010/t（见 §1.2）。
- **仓库现值**：`CARBON_PRICE_RANGE = (15.0, 45.0)`（carbon_chain.py:54），uniform 抽样。
- **可辩护性**：bounding 族不依赖任何 oil→carbon 的因果主张，因此不受 §4 识别性质疑影响；代价是它**不解释 π 随情景变化**，只能在 sensitivity 分析中作为上下界，且必须显式说明"π 与 oil scenario 解耦"。

---

## 4. 公开数据源清单（可用性、端点、许可、更新节奏）

### 4.1 EUA / carbon price
| 源 | 端点（2026-11-14 探测结果） | 频率/更新 | 许可与可得性 | 备注 |
|---|---|---|---|---|
| **ICAP Allowance Price Explorer** | https://icapcarbonaction.com/en/ets-prices （**200，JS 应用**） | "Allowance prices and revenues are updated **manually and quarterly**" | 使用条款（https://icapcarbonaction.com/en/terms-use-and-documentation-notes-allowance-price-explorer，**200**）：仅供非商业用途，需 ICAP 书面许可，并须同时引用 ICAP 与原始数据源 | **本机唯一可直接下载的 EUA 序列**：EUA（from 2019, download）= **ICE weekly average，6 个月滞后**；EEX 现货（至 2018-12-31）**不可下载**；EEX 拍卖价**不可下载**；ICE end-of-day 仅图形可见。ICE 数据对应"**最接近的 12 月交割**"合约 |
| **EEX** | 数据源页 https://www.eex.com/en/market-data/eex-group-datasource ；拍卖 https://www.eex.com/en/markets/environmentals/eu-ets1-eu-ets2-auctions/eu-ets1-auctions ；指数 https://www.eex.com/en/markets/environmentals/environmental-indices | 拍卖每日/每周 | 拍卖与结算数据**不提供免费下载**（依 ICAP 条款） | 只可作引用锚点，不能作数据管道 |
| **ICE（EUA 期货）** | https://www.ice.com/index （ICAP 引用为 2019 年后 EUA 现货/周均来源） | 日频 | 商用需 ICE Data 许可（ICAP 页面附 ICE 免责声明，禁止未经许可分发/商用） | 商用路径 |
| **Ember Carbon Price Tracker** | https://ember-energy.org/data/carbon-price-tracker/ （**403，本机不可达**） | 年度/不定期 | 免费但需注册与否未验证 | 与 https://ember-energy.org/data/european-electricity-prices-and-costs/ 一并核对（403） |
| **World Bank Carbon Pricing Dashboard** | https://carbonpricingdashboard.worldbank.org/ （**403**）；报告页 https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing （**200**） | 年度（State & Trends，通常每年 6 月前后） | 免费阅读 | CPD 的**下载数据文件路径未验证**（403）；State & Trends PDF 提供各 ETS 的当期碳价区间（可作外部锚点） |
| **EEA EU ETS 数据** | https://www.eea.europa.eu/data-and-maps/data/european-union-emissions-trading-system-17/eu-ets-data-download-latest-version | 年度 | 免费 | 排放/配额量而非价格 |
| **California ARB 拍卖** | https://ww2.arb.ca.gov/our-work/programs/cap-and-trade-program/auction-information/auction-notices-and-reports （**200**） | 季度拍卖 | 免费 | 用于"碳价对拍卖结果的敏感度"外部对照 |
| **TradingEconomics 碳** | https://tradingeconomics.com/commodity/carbon （**200**） | 日频 | **非官方**，条款限制再分发 | 仅作量级/最新报价核对 |
| 失败记录 | FRED `fredgraph.csv?id=DCOILWTICO` 超时；`api.eia.gov` 403（需 API key）；`ember-energy.org` 全路径 403；`www.eex.com` 猜测路径 404；`carbonpricingdashboard.worldbank.org` 403；`rff.org` World Carbon Pricing Database 403（bot check）；cmegroup.com 超时；stooq.com JS 挑战；MDPI 403；econstor PDF 500；diva-portal 超时 | — | — | 记录以免重复尝试 |

### 4.2 WTI / CL
| 源 | 端点（2026-11-14 探测） | 频率 | 许可 | 备注 |
|---|---|---|---|---|
| **EIA Cushing OK WTI 现货** | 日：https://www.eia.gov/dnav/pet/hist/RWTCD.htm ；Excel：https://www.eia.gov/dnav/pet/hist_xls/RWTCd.xls ；月：https://www.eia.gov/dnav/pet/hist_xls/RWTCm.xls | 日/月 | 美国政府公开数据 | **现货**口径（非期货结算） |
| **EIA Cushing OK 原油期货 Contract 1** | 月：https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m （**200**）；Excel：https://www.eia.gov/dnav/pet/hist_xls/RCLC1m.xls ；日：.../s=rclc1&f=d 、RCLC1d.xls | 日/月 | 同上 | 系列名："**Cushing, OK Crude Oil Future Contract 1 (Dollars per Barrel)**"；最早可回溯至 **1983 年**（1983-01 = 30.50）。**这是与 CME CL front-month 结算价最接近的免费公开月度口径** |
| **EIA 开放数据** | https://www.eia.gov/opendata/browser/petroleum-pri.php | — | 需注册 API key（本机 api.eia.gov 返回 403） | |
| **CME** | cmegroup.com 本机超时 | 日（结算价） | 结算价免费、连续合约需 licence | 结算价的权威源，但本机不可达 → **[未验证]** |
| **Yahoo CL=F** | https://query1.finance.yahoo.com/v8/finance/chart/CL=F （**403**，含浏览器 UA） | 日 | 非官方、再分发受限 | 仅作交叉核对 |

---

## 5. 月度对齐与结算日约定（settlement-date convention）

- **油阶梯（Polymarket）**：本仓库记录的油阶梯为 "Will Crude Oil (CL) hit __ by end of March?" 与 "What will WTI Crude Oil (WTI) hit in April 2026?"（`research/market-strength-ranking.md:238-240`，该处记录的 oil_price_level 来源为 **Pyth feeds、CME CL settlements、EIA**）；≥24 个月度阶梯，可用年份覆盖 2023/2026/2027（`research/market-strength-ranking.md:295`，评级 PARTIAL）。
- **本机无法验证的部分**：polymarket.com 与 gamma-api.polymarket.com 在本机均**超时**，因此油阶梯的**官方 resolution wording / 结算价定义（是否 "CME CL settlement"、是否 "daily settlement"、是否 "any time in the month"）本笔记无法确认** → **[未验证；须由能访问 Polymarket 的会话补齐]**。`data/raw/20261113T115602Z/events.json` 内不含油阶梯的 resolution 文本（grep 无 WTI/barrel 命中）。
- **对齐建议（可执行）**：
  1. **结算日口径**：以 **CME CL front-month 结算价**为第一优先（与 ladder 名称 "CL" 一致），**EIA RCLC1**（front-month 期货，月均为日结算价平均）为**免费可复核的代理**；EIA RWTC（现货月均）仅作第二条参照。若二者与 ladder 实际口径不同（例如 ladder 用"月内任一日触及"而非"月末结算"），必须在文档中写明这是"月均 vs 月末/触及"的**结构性差异**，并在 sensitivity 中给出两种口径的价差。
  2. **频率对齐**：月度映射须把油价格序列统一到**同一结算日历**（同一时区、同一交易日），并用**同一月末**对齐碳价（EUA 用同一月的周均/月均），禁止用"油用月末结算、碳用月均"这种混合口径。
  3. **窗口对齐**：当前可得的碳价序列（ICAP/ICE）有 **6 个月滞后**，因此**回测只能用滞后 6 个月的窗口**，否则构成前视偏差（look-ahead bias）——这是 π 作为外生输入时最容易被忽略的缺陷。

---

## 6. 可识别性 / 内生性（oil 能否"识别"carbon price？）

综合证据方向一致：**oil→carbon 存在稳定但很弱的正向关系，且被三条线索严重削弱**：

1. **双向性**：Ma et al. (2021) 的 STR 显示 carbon→oil 亦显著为正（γ = 232.00853）；Maxand (2024) 的 SVAR 显示 carbon→oil 在衰退期为负、扩张期为正 ⇒ **oil 不是碳价的外生工具变量（instrument）**。
2. **符号不稳定**：Maxand (2024)：oil shock 对 carbon price 的影响**在衰退期为正且显著、在扩张期为负**；Lutz et al. (2013) 的 Markov 切换中 coal 的系数在两 regime 间**符号翻转**（0.1645** vs −0.0955*），oil 系数虽稳定（0.0846*/0.1205***）但幅度随 regime 变。
3. **共同宏观驱动 / 近共线**：Moulim et al. (2025) 的相关矩阵给出 **PCO2–POil = 0.99***、模型 R² = 97.21%、油价相对重要性 83–90% ⇒ 两者几乎同步变动，**"oil 解释了碳价"与"两者共同响应宏观冲击"在统计上难以区分**（identification 不足）。
4. **政策才是主因**：Koch et al. (2014, *Energy Policy*) 与 Koch et al. (2015, *JEEM*, "Politics matters") 把 EUA 价格波动主要归因于**监管/政策事件**（cap、CDM、renewable 政策、拍卖节奏、MSR）——这与欧盟委员会专刊的期货隐含路径（2026/2027 仅 +EUR 2/+EUR 4）一致：碳价的短期路径几乎不含能源价格成分。**[Koch 两文正文未读 → 部分未验证，但由欧盟委员会一手材料独立佐证]**
5. **概念层面的区分**：NGFS 明确 "shadow carbon price" 是**政策雄心的代理**（policy ambition proxy），而不是化石燃料价格的函数（https://pure.iiasa.ac.at/id/eprint/21047/1/NGFS%20scenarios%20narratives%20and%20key%20findings_0_pdf.pdf ，2026-11-14 fetch）。

**结论**：把 oil→carbon 当作**结构性传导渠道**（如"油价高 → 碳价高 → 生态服务价值高"）在文献上**证据薄弱**；可辩护的用法只有两种：(i) **弱弹性 + 强符号约束的敏感性通道**；(ii) **bounding-only**，π 与 oil 解耦。

---

## 7. 三族映射的可比表（供决策用）

| 家族 | 输入 | 输出 | 外部证据强度 | 需要的最少假设 | 风险 |
|---|---|---|---|---|---|
| **A. policy-tier** | 政策情景（NGFS tier、ETS1/ETS2 制度档位） | π 取档位中点/区间 | **高**（官方数据集 + 一手政策文件） | π 语义 = 政策隐含碳价（非 EUA 现货） | 数值量级（10–1250 US$2010/t）与 EUA 现货（65–90 USD/t）不同源、不同单位年代，不可混用 |
| **B. oil-price elasticity** | oil 分布（monthly ladder） | π 分布 = f(oil)，斜率取回归系数 | **中**（4+ 篇同行评议，系数 0.03–0.58，但样本期、频率、regime 依赖） | 斜率是结构参数且符号稳定 | 双向性、regime 符号翻转、0.99 共线；短期弹性 1.02 不可信 |
| **C. bounding-only** | 无 | π 固定 + sensitivity band | **高**（ICAP/欧委会一手数值） | 承认 π 与 oil 解耦 | 不产生情景依赖性，无法满足 ADR-0002 的"scenario function"目标 |

**推荐组合（供 ticket 02 决策）**：以 **C 为 baseline（π 的中心与 band 来自 EUA 市场价格与 ETS2/ETS1 制度档位）**，以 **B 作为 sensitivity 通道（主斜率 0.05–0.10，上界 0.58，配 regime 符号约束）**，以 **A 作为长期 policy-tier 的对照上界**；三者在文档中并列呈现，而不是把 B 写成"发现的结构性传导"。

---

## 8. 建议的可伪证（falsification）判据（定量）

选定映射后，用下列 2–3 条量化判据决定"保留 / 降级为 sensitivity / 拒绝"：

**F1 —— 斜率可辨识性（拒绝"斜率≈0"）**
在任一公开复现数据（建议用 EIA RCLC1 月度 × ICAP/ICE EUA 月均，2019–2026，**注意 ICE 6 个月滞后**）上估计 oil→carbon 的 log-log 斜率 β：
- **保留条件**：95% CI 下界 > 0 且点估计 **β ∈ [0.03, 0.60]**（覆盖 Lutz 0.09、Moulim 0.58 两端）。
- **拒绝条件 A**：CI 包含 0，或 |β| < 0.01 ⇒ 映射无信号，π 不应随 oil 变化。
- **拒绝条件 B**：|β| > 0.8（油价 10% 变动 ⇒ 碳价 >8%），则该斜率不可信（见 §2.1 的 1.0238 与 0.99 共线）。
- **附加**：`Δln POil` 系数若落在 [0.9, 1.1] 且与水平相关 > 0.95 ⇒ 判为共同宏观驱动，直接拒绝结构传导解释。

**F2 —— 符号稳定性（拒绝 regime-dependent 符号翻转）**
把样本切成三段（建议 2009 前 / 2009–2016 / 2017–2026；若 EUA 历史只到 2019，则改为 2019–2021 / 2022 / 2023–2026）：
- **保留条件**：**至少 3 段中的 2 段** β 同号，且全样本点估计同号。
- **拒绝条件**：出现符号翻转（Maxand 2024 显示衰退正、扩张负；Lutz 2013 显示 coal 翻转）⇒ 单一斜率映射被拒绝，只保留 bounding-only。

**F3 —— 隐含碳价的 plausibility band（拒绝跑出合理美元区间）**
把油分布的 5th/95th 分位代入映射，检查隐含 π：
- **保留条件**：隐含 π 落在 **[15, 100] USD/t**（与 ICAP 2025 二级市场均价 USD 84.01 同量级；仓库现值 15–45 为 subset 时须另行说明）。
- **拒绝条件**：π < 5 USD/t 或 π > 150 USD/t ⇒ 该映射把 oil 情景放大/压缩到了不可信区间，必须降级或截断。
- 若 π 的语义是"碳链隐含单位成本"（仓库 15–45 口径）而非 EUA 现货，则 **F3 需先做口径标定**（见 §0 结论 A），否则判据无意义。

**F4（可选，识别性）**：若 oil 在解释 EUA 变动的**partial R² < 0.10**（即共同宏观项已吸收绝大部分），则 oil→carbon 通道不得作为"结构性发现"写入论文，只能作为 scenario-dependent sensitivity 的构造方式（与 ADR-0002 的"scenario function"定位一致）。

---

## 9. 未能验证 / 未能取得的条目清单（诚实标注）

1. Polymarket 油阶梯的**官方 resolution wording 与结算价定义**（本机 polymarket.com、gamma-api 均超时）→ 决定 §5 的对齐口径是否成立。**[未验证]**
2. **Friedrich et al. (2020)**（Maxand 2024 引用的非线性 oil–carbon 模型原文与系数）—— 未取得原文。**[未验证]**
3. **Koch et al. (2014) *Energy Policy* 73:676-685** 与 **Koch et al. (2015) *JEEM* 78:121-139** 的具体回归系数。**[未验证，仅经二手引用]**
4. **de Salles & Lima (2024)**（DOI 10.2478/ngoe-2024-0001）的相关系数与 VECM/GARCH 系数（PDF 直链 HTTP 500）。**[未验证]**
5. **"The dynamic linkages among crude oil price, climate change and carbon price in China"**（10.1016/j.esr…）原文与系数。**[未验证]**
6. **Ember Carbon Price Tracker** 与 **World Bank Carbon Pricing Dashboard** 的具体下载文件与许可条款（403）；NGFS IIASA license 条款细节（仅链接，未逐条读取）。**[部分未验证]**
7. **NGFS Delayed Transition 情景**的具体碳价数值。**[未验证]**
8. **CME CL 结算价页面**（cmegroup.com 超时）—— 权威结算价定义未从官方页面确认。**[未验证]**
9. **EIA RCLC1 的官方口径描述**（是否为"最活跃月"的结算价均值、月份归属规则）—— 仅从页面标题确认序列名称与数值（1983 年起），**口径描述未读到**。**[部分未验证]**
10. Applied Energy 2022 "The determinants of CO2 prices in the EU emission trading system"（https://www.sciencedirect.com/science/article/pii/S0306261921012162 ，403 captcha）—— 该文的能源价格→碳价模型**未读到**，可能包含可用的偏弹性系数。**[未验证；建议后续用机构访问补齐]**

---

## 10. 参考清单（全部 2026-11-14 fetch）

**文献（一手/可下载）**
- Lutz, Pigorsch & Rotfuss (2013), *Energy Economics* 40:222–232, DOI 10.1016/j.eneco.2013.05.022；WP: https://www.zew.de/fileadmin/FTP/dp/dp13001.pdf
- Ma, Yan, Wu & Li (2021), *Front. Energy Res.* 9:735665, DOI 10.3389/fenrg.2021.735665；https://www.frontiersin.org/journals/energy-research/articles/10.3389/fenrg.2021.735665/full
- Moulim, Soumbara & El Ghini (2025), *AIMS Environ. Sci.* 12(1):165–192, DOI 10.3934/environsci.2025008；https://www.aimspress.com/aimspress-data/aimses/2025/1/PDF/Environ-12-01-008.pdf
- Maxand, S. (2024), *European carbon pricing in boom and bust times*；https://smaxand.github.io/maxand_EUcprice.pdf
- de Salles & Lima (2024), *Naše gospodarstvo/Our Economy* 70(1):1–12, DOI 10.2478/ngoe-2024-0001；https://www.econstor.eu/handle/10419/302747
- Koch, Fuss, Grosjean & Edenhofer (2014), *Energy Policy* 73:676–685 **[部分未验证]**；Koch et al. (2015), *JEEM* 78:121–139 **[部分未验证]**

**制度 / 数据源**
- ICAP Allowance Price Explorer: https://icapcarbonaction.com/en/ets-prices ；条款与数据源表: https://icapcarbonaction.com/en/terms-use-and-documentation-notes-allowance-price-explorer ；EU ETS factsheet: https://icapcarbonaction.com/en/ets/eu-emissions-trading-system-eu-ets
- 欧盟委员会专刊 (2025-11-17): https://economy-finance.ec.europa.eu/trends-carbon-intensity-and-macroeconomic-role-eu-emissions-trading-system_en
- NGFS 情景门户: https://www.ngfs.net/ngfs-scenarios-portal/ ；数据: https://www.ngfs.net/ngfs-scenarios-portal/data-resources/ ；IIASA: https://data.ene.iiasa.ac.at/ngfs/ ；pyam: https://github.com/IAMconsortium/pyam ；narratives PDF: https://pure.iiasa.ac.at/id/eprint/21047/1/NGFS%20scenarios%20narratives%20and%20key%20findings_0_pdf.pdf ；Climate Impact Explorer: http://climate-impact-explorer.climateanalytics.org/ ；撤稿声明: https://www.nature.com/articles/s41586-025-09320-4.epdf 、https://www.nature.com/articles/s41586-025-09206-5
- EIA: WTI 现货日 https://www.eia.gov/dnav/pet/hist/RWTCD.htm ；现货月 xls https://www.eia.gov/dnav/pet/hist_xls/RWTCm.xls ；期货 Contract 1 月 https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m ；期货日 https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=d ；xls: RCLC1m.xls / RCLC1d.xls ；开放数据 https://www.eia.gov/opendata/browser/petroleum-pri.php
- World Bank: https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing ；CPD（403）https://carbonpricingdashboard.worldbank.org/
- Ember（403）: https://ember-energy.org/data/carbon-price-tracker/ ；https://ember-energy.org/data/european-electricity-prices-and-costs/
- California ARB 拍卖: https://ww2.arb.ca.gov/our-work/programs/cap-and-trade-program/auction-information/auction-notices-and-reports
- TradingEconomics 碳（非官方）: https://tradingeconomics.com/commodity/carbon
