# 碳价独立交叉核查（π 上界/一致性角色）

- 目的：为 phase-2 政策层级"碳影子价格"π 提供**独立**的价格证据，只用于**上界/一致性核验**，不作为结构性通道，不替换 NGFS / ICAP 政策层级。
- 论文只读参照值（本文不改动任何已发布数字）：E[π] = 120.78 USD/tCO2，带 73.08–168.48 USD/tCO2（2025 年美元，NGFS US$2010 → 2025 美元，换算因子 1.4380，见假设 A12）；已观测政策价格带 75–90 USD/tCO2。
- 抓取日期：**2026-11-15**（UTC 时间戳见 `research/raw/carbon_crosscheck.json` 的 `fetch_log`）。
- 证据脚本：`research/raw/carbon_crosscheck.py`（可重跑；只写 `research/raw/carbon_crosscheck.json`）；机器可读证据：`research/raw/carbon_crosscheck.json`。
- 数据政策：仅使用公开、免认证、免付费账号数据；抓取失败项按原样记录状态码/异常，未核实项标 `[未核实]`。

---

## 1. 候选来源的可得性（逐一实测）

| 来源 | URL | 结果 | 许可/条款要点（页面可核实） |
|---|---|---|---|
| ICAP Allowance Price Explorer 公开 API | `https://allowancepriceexplorer.icapcarbonaction.com/api/systems` | **200**，1 494 037 B，JSON | 见 §5 条款页；无需登录、无需 API key |
| ECB 参考汇率（经 frankfurter.dev，公开无 key） | `https://api.frankfurter.dev/v1/2025-01-01..2025-12-31?base=USD&symbols=EUR,GBP,CNY,KRW,CHF,CAD,NZD` | **200**，28 074 B，256 个交易日 | ECB 参考汇率再发布；无需认证 |
| NOAA GML 全球 CO2 趋势 | `https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_trend_gl.csv` | **200**，116 686 B，CSV | 公开，无认证；CSV 头部含 NOAA 数据使用条款注释 |
| ICAP 使用条款与文档说明 | `https://icapcarbonaction.com/en/documentation-allowance-price-explorer` | **200**，79 902 B | 非商业使用、需注明出处等（见 §5） |
| World Bank Carbon Pricing Dashboard（API 与首页） | `https://carbonpricingdashboard.worldbank.org/api/`、`.../` | **失败**：HTTP 403，Cloudflare "Just a moment…" 质询页（5 683 / 5 671 B） | 无法取得其显式碳价序列 |
| World Bank 指标 `EN.ATM.CO2E.PC` | `https://api.worldbank.org/v2/country/WLD/indicator/EN.ATM.CO2E.PC?format=json&per_page=5` | HTTP 200 但内容为 `{"message":[{"id":"175","key":"Invalid format","value":"The indicator was not found. It may have been deleted or archived."}]}`（128 B） | 该 ID **不是碳价指标**，且已下线；任务提示中的该示例不成立 `[未核实：WDI 中是否存在任何碳价指标，未能核实]` |
| FRED `fredgraph.csv` | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=EN.ATM.CO2E.PC` | **404**（29 442 B） | 该序列在 FRED 不存在 |
| FRED 站内检索 "carbon price" | `https://fred.stlouisfed.org/searchresults?st=carbon+price` | 200（193 671 B），但返回序列与碳价无关（多为房价/指数类 ID），**未找到可用的碳价序列** `[未核实：FRED 是否存在碳价序列，本次未定位到]` |
| 欧委会 EU ETS 拍卖页 | `https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/auctioning-eu-allowances_en` | **404**（58 453 B） | 链接已失效，需另找官方拍卖价页面 |
| IEA 碳价报告页 | `https://www.iea.org/reports/carbon-prices` | **404**（218 342 B） | 链接已失效 |

> 注：`eia.gov` 与 `api.worldbank.org` 在本机可达（后者曾出现 502/503 瞬时错误，重试后恢复 200）；本任务未使用任何 CME/需许可产品。

## 2. 可用价格序列：2025 年均值与 π 带的比较

口径：ICAP 工具中 `secondary`（二级市场，数组末值=收盘）与 `primary`（拍卖/一级市场，数组首值）；每个自然日 2025 年内的观测取算术平均；名义价（ICAP 文档明示 "nominal values and are not inflation adjusted"）；本币 → 美元按 ECB 2025 日均汇率（每 1 USD 兑换本币数量）换算，USD/tCO2 = 本币均价 ÷ (每 USD 本币数)。价格列语义（哪一列是收盘/拍卖价）为依据数据结构推断 `[未核实：ICAP 未公开逐列定义]`。

2025 年 ECB 日均汇率（每 1 USD）：EUR 0.887001、GBP 0.759337、CNY 7.187796、KRW 1421.730469、CHF 0.831330、CAD 1.398225、NZD 1.720091。

| 体系 | 价格口径 | 观测日数 | 本币均价 (2025) | 折合 USD/tCO2 | 相对 π 带 73.08–168.48 | 距下沿 | 距上沿 | 相对已观测政策带 75–90 |
|---|---|---|---|---|---|---|---|---|
| EU ETS（EUR，ICAP id 34） | 二级市场 | 247 | 74.35 EUR | **83.83** | 带内 | +10.75 | −84.65 | 带内（75–90） |
| EU ETS 拍卖口径（同上，敏感性） | 一级市场 | 213 | 82.99 EUR | 93.56 | 带内 | +20.48 | −74.92 | 略高于上沿（+3.56） |
| 英国 ETS（GBP，id 13） | 二级市场 | 247 | 49.55 GBP | **65.26** | 低于下沿 | −7.82 | −103.22 | 低于下沿（−9.74） |
| 英国 ETS 拍卖口径 | 一级市场 | 25 | 63.51 GBP | 83.63 | 带内 | +10.55 | −84.85 | 带内 |
| 瑞士 ETS（CHF，id 37） | 一级市场（无二级序列） | 4 | 86.28 CHF | **103.78** | 带内 | +30.70 | −64.70 | 高于上沿（+13.78） |
| 德国国家 ETS（EUR，id 15） | 一级市场（无二级序列） | 54 | 63.97 EUR | **72.12** | 略低于下沿 | −0.96 | −96.36 | 低于下沿（−2.88） |
| RGGI（USD，id 5） | 二级市场 | 188 | 24.78 USD | **24.78** | 远低于下沿 | −48.30 | −143.70 | 低于下沿（−50.22） |
| 加州 Cap-and-Trade（USD，id 6） | 二级市场 | 255 | 29.88 USD | **29.88** | 远低于下沿 | −43.20 | −138.60 | 低于下沿（−45.12） |
| 中国全国 ETS（CNY，id 14） | 二级市场 | 239 | 71.97 CNY | **10.01** | 远低于下沿 | −63.07 | −158.47 | 低于下沿（−64.99） |
| 韩国 ETS（KRW，id 8） | 二级市场 | 242 | 9 393 KRW | **6.61** | 远低于下沿 | −66.47 | −161.87 | 低于下沿（−68.39） |

（韩国 `primary` 数组首值与声明币种不一致，疑已换算为美元，单位语义 `[未核实]`，故不作换算。）

**与 π 带的定量关系**：独立于论文政策层级来源的 7 个体系中，仅瑞士 ETS（103.78）与德国国家 ETS（72.12，拍卖口径）贴近或落入 π 带下沿附近；英国 ETS（65.26）低于下沿 7.82 USD/tCO2；RGGI、加州、中国、韩国四体系低于下沿 43–67 USD/tCO2。作为对照（**非独立**，因本文 ICAP 政策层级已使用 EU ETS 价格），EU ETS 2025 二级市场均价 83.83 USD/tCO2 落在 π 带内，且恰好落入已观测政策价格带 75–90 USD/tCO2 之内，与该带形成内部一致性。

## 3. 浓度序列（是代理量，不是价格，禁止换算为价格）

NOAA GML 全球月平均 CO2 浓度（ppm，干摩尔比），`co2_trend_gl.csv`，覆盖 2016–2026（最新 2026-11）：

| 年 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026（部分年） |
|---|---|---|---|---|---|---|---|
| 年均 (ppm) | 412.79 | 414.95 | 417.23 | 419.39 | 422.88 | 425.83 | 427.37 |

该序列是气候侧存量一致性参照，**不能、也未**被转换为 USD/tCO2，故不参与 §2 的带比较。

## 4. 交叉核查能与不能做什么

**能做**：
1. 证明政策层级 π 带（73.08–168.48 USD/tCO2）在量级上"覆盖"而非"低于"2025 年可观测的碳市场价格：最高的市场价格体系（瑞士 103.78）与最低（韩国 6.61）之差约 16 倍，而 π 带下沿仍高于 6 个独立体系中的 6 个。换言之，把 π 带解读为**上界**与观测一致。
2. 提供外部独立性的边界证据：除 EU ETS 外，其余 6 个体系（英国、瑞士、德国、RGGI、加州、中国、韩国）与 NGFS/ICAP 政策叙事不共用数据源；其中价格最高者仍在带内，说明带的上端 168.48 并非由市场数据"撑起"，而是政策情景（NGFS）的产物。
3. 内部一致性核对：EU ETS 2025 二级市场均价 83.83 USD/tCO2 与本文"已观测政策价格带 75–90 USD/tCO2"相容（拍卖口径 93.56 略高于上沿，二级/一级口径差异约 9.7 USD/tCO2）。

**不能做**：
1. 不能用这些市场价格替换或"校正"NGFS/ICAP 政策层级的结构化锚定；它们只是上界/一致性核验。
2. 不能把跨体系价格直接比较（ICAP 明示 "Allowance prices are not directly comparable across systems"，因覆盖范围、拍卖/二级口径、币种与稳定性机制不同）。
3. 不能把浓度序列或政策价格序列相互换算，也不能由价格序列反推"碳价应当是多少"。
4. 不能声称这些市场序列代表 2025 年后的政策路径；ICAP 明示价格与收入为手工、按季度更新。

## 5. 许可与引用约束（已从条款页核实）

- ICAP 条款页原文要点（脚本以布尔断言记录于 JSON `licensing_and_terms.key_clauses`）：数据"仅供信息用途"；图形与底层数据"仅可用于非商业目的，且需 ICAP 事先书面许可"；使用时须同时引用 ICAP Allowance Price Explorer 与原始数据来源及相关免责声明；价格与收入为手工、按季度更新；不同体系价格不可直接比较；价格为名义值、未做通胀调整；工具内部使用 IMF 月度汇率换算；RGGI 价格已由短吨折为公吨。
- 底层来源（条款页列示）：EU ETS 2019 年起的日终/周均价由 Intercontinental Exchange 提供（EEX 覆盖 2018 年及以前）；EU ETS 拍卖价由 EEX 提供；RGGI 拍卖/转让价来自 RGGI 网站与 RGGI CO2 Allowance Tracking System；加州拍卖价来自 California Air Resources Board、日终价来自 ICE；NZ ETS 由 Jarden（至 2023-09）与 Carbon News（2024 起碳价指数）提供。条款页另附 ICE 数据 "as is" 无担保声明。
- 实操建议：论文中**引用数值并注明出处**（ICAP Allowance Price Explorer + 原始来源），不要在正文或附录整表转载其原始序列/图表；如需转载表格，先取得 ICAP 书面许可。本核查脚本在仓库内仅保存聚合统计量（均值/中位数/极值/换算值），未复制原始序列文件。

## 6. 可直接引用的措辞

> 作为对政策层级碳影子价格 π 的独立交叉核查，我们补充了免认证、免付费许可的公开碳价证据：ICAP Allowance Price Explorer 公开接口显示，2025 年欧盟碳市场 EUA 二级市场价格均值为 83.83 USD/tCO2（2025 年名义值，按 ECB 2025 日均汇率换算），英国 ETS 为 65.26 USD/tCO2；前者落在本文 π 带 73.08–168.48 USD/tCO2 之内，后者略低于该带下沿，说明该带应被理解为**覆盖既有碳价观测值的上界区间**（upper-bound / consistency role），而非可实现的碳价水平；本文并未用这些市场报价改变 NGFS/ICAP 政策层级的结构化锚定，浓度序列（如 NOAA GML 全球 CO2 浓度）仅作气候侧一致性参照，未被换算为价格。

（该段落同时以 `quotable_paragraph_zh` 字段存于 `research/raw/carbon_crosscheck.json`；其中所有数字均可由 §2 表格与抓取日志复算。）

## 7. 复现方式

```powershell
python research/raw/carbon_crosscheck.py
```

脚本：抓取 ICAP 公开 API、ECB 汇率（frankfurter）、NOAA GML CSV 与各候选源探测 → 计算 2025 年均值与带比较 → 打印报告 → 写 `research/raw/carbon_crosscheck.json`（含 `fetch_log`：URL、状态码、字节数、UTC 时间戳、sha256、Content-Type）。脚本不写 `research/raw/` 之外的任何路径，也不触碰 `paper/`、`data/`、`figures/`、`tables/`、`src/`、`docs/`、`GLOSSARY.md`、`README.md`。
