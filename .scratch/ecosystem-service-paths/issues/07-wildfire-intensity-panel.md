# 野火强度族：把单次事件合约改造成可成面板的强度族（路径 E）

Type: research
Status: resolved

## Question

野火族（16 事件 / 38 腿 / 2,901,221 USD）全部是单次事件 containment 类二元合约（是否在 X 日前完全控制、是否烧到 Santa Monica/Malibu、燃烧面积 15,000–20,000 acres），`resolutionSources` 全空，跨事件不可比，因此**不能成面板**。

请评估改造可行性：

1. 找一个机器可读的**火灾强度时间序列**（逐事件、逐日的燃烧面积或过火面积），候选：NIFC 的 Interagency Fire Center / WFIGS 数据、California CAL FIRE 的 incident 页面或 GIS 要素服务、NASA FIRMS 的火点与燃烧面积产品、Sentinel/Landsat 面积产品、或 FIRMS 的日烧毁面积栅格。逐个测可达性、字段、历史跨度、是否需要 API key。
2. 判断能否构造「同口径强度阶梯」：例如「某月内某县的烧毁面积落在哪个区间」的 neg-risk 阶梯族，与地震年度强度阶梯（`Highest earthquake magnitude in 2026?`）结构同构。
3. 判断能否构造**契约匹配**：现有 38 条野火腿里，「燃烧面积 15,000–20,000 acres」这类档位如果能与官方逐日面积对齐，就可作为该强度阶梯的**已结算样本**；如果对齐不上，就明确判定为不可用，并说明「单次事件合约 → 强度族」的改造需要**新造**合约（本仓库只能造研究用清单，不能造市场）。
4. 服务侧接口确认：过火面积 → 碳库损失（burn severity → 碳储量变化）、土壤保持、流域调蓄（泥沙淤积）。需要指出每个接口需要哪一份外部数据。

## Notes

* 现有野火腿的成交额 2.9M 美元是四个灾害族里最高的（降水 3.33M、飓风 3.33M），因此这条路径的价值不低；但**成交额不能替代结构**。
* 与路径 C 的关系：两者都是「把事件型合约改造成强度族」，可以把方法合写成一段（强度阶梯的构造规则），并在 `GLOSSARY.md` 的「强度阶梯」词条里共用定义（见 `.scratch/disaster-contract-startpoint/issues/04-glossary-terms.md` 第 2 条）。
* 本轮**未实测**任何野火数据源，本票全部结论需从零开始。

## Answer

已实测（`research/raw/wildfire_intensity_probe.py` → `research/raw/wildfire_intensity_probe.json`）。

### 1. 数据源可达性

| 源 | 结果 | 说明 |
|---|---|---|
| **NIFC/WFIGS ArcGIS hub**（`services3.arcgis.com/T4QMspbfLg3qTGWY`） | ✅ **完全机器可读** | 615 个要素服务；`WFIGS_Interagency_Perimeters_Current` 含 119 个字段：过火面积 `poly_GISAcres` / `attr_CalculatedAcres` / `attr_IncidentSize`（acres）、`attr_PercentContained`、`attr_FireDiscoveryDateTime`、`attr_ContainmentDateTime`、**`attr_EstimatedCostToDate`**、`attr_EstimatedFinalCost`、`attr_POOState`、`poly_DateCurrent`（周界版本时间） |
| `InterAgencyFirePerimeterHistory_2020s_Read_Only` | ⚠️ 覆盖到 **2024** | 最新年 2024（`FIRE_YEAR_INT`） |
| `WFDSS_InteragencyFirePerimeterHistory_AllYears` | ⚠️ 最新年 2023 | |
| `Historic_Geomac_Perimeters_Combined_2000_2018` | ⚠️ 2000–2018 | |
| CAL FIRE 要素服务 `gis-services.fire.ca.gov` | ❌ 连接重置 / 站点 403 | 本环境不可达 |
| NASA FIRMS `api/country/csv/...` | ❌ HTTP 400 | 需 API key |
| `nifc.gov` HTML | ❌ 404 | 路径已变 |

### 2. 强度序列：**从 2026 年起可构造，合约年份（2025）不可**

- **当前年（2026）逐事件数据完全可得**，实测最大火灾（按面积）：
  | 事件 | 面积（acres） | 控制度 | 扑救成本估计 |
  |---|---|---|---|
  | Aspen Acres（US-CO） | 102,003 | 96% | $103,600,000 |
  | GRASSHOPPER（US-OR） | 93,971 | 98% | $142,370,633 |
  | Hagen（US-OR） | 61,380 | 99% | $96,871,635 |
  | Wrights Spring（US-OR） | 55,134 | 100% | $43,418,794 |
  | TIMBER（US-CA） | 25,350 | 100% | $185,257,000 |
- **合约相关年份（2025：Palisades、Eaton、Kenneth、Sunset）查不到**：三个历史服务都不覆盖 2025，当前周界服务里这四个名字 **0 行**；CAL FIRE 在本环境不可达 → **现有 38 条野火腿无法与官方逐日面积对齐**。

### 3. 契约匹配：不能，且卡点比数据更深

即使有数据也卡在**规则不自足**：平台的 containment 合约（“When will the Palisades wildfire be fully contained?”、成交 $711,587；“50% contained?” $275,506）**描述只有一句话**（“This is a market on predicting the date when the Palisades fire will be fully contained.”），`resolutionSource` 为空，没有指定数据源、没有定义“contained”的操作口径、没有定义用哪套逐日报告。

因此结论分两层：

- **数据层**：强度阶梯所需的逐事件面积 + 控制度 + 日期，从 2026 年起机器可读 → 强度阶梯**可构造**（例如“某月内某县过火面积落在哪个区间”的 neg-risk 阶梯，与 `Highest earthquake magnitude in 2026?` 同构）；
- **契约层**：现有合约**不能**充当该阶梯的已结算样本（规则无源、口径未定），因此“新造合约”不可避免（本仓库只能造研究用清单，不能造市场）。

### 4. 服务侧接口与所需外部数据

| 接口 | 映射 | 需要的外部数据 |
|---|---|---|
| 碳库损失 | 过火面积 × 碳密度 × 燃烧严重度（high/low severity 比例） | **MTBS burn severity** 栅格（Google/Fire Dynamics 提供的 30 m 严重度产品） |
| 土壤保持 | 过火面积 × 土壤流失系数 × 恢复年限 | 火烧迹地土壤侵蚀/生产率数据（**BAER** 模型输出，USFS） |
| 流域调蓄 | 过火面积 × 泥沙淤积量 × 洪峰增量 | 火烧后泥沙输移数据（**BAER/Water Resources**） |

### 5. 对路径 E 的结论

路径 E 从「结构上可行、数据未验证」改为：**数据侧已验证（2026 年起逐事件面积/控制度/日期可读），但契约侧规则不自足、合约年份（2025）历史数据在本环境不可达 → 仍不能成面板**。

另有一条独立的收获：`attr_EstimatedCostToDate` 给出**逐事件扑救成本**（上表 4 千万至 1.85 亿美元），这是本项目第一次拿到**逐事件货币损失**。但必须写明：**扑救成本 ≠ 总经济损失**，不能当作服务损失使用；它只能作为“火被官方认为花了多少钱”的量级参考。

### 6. 遗留

* 逐事件**逐日**序列（而不只是当前周界版本）需从周界版本历史重建（`poly_DateCurrent` 是版本时间），未做。
* MTBS / BAER 两类外部数据本轮**未实测**可达性。
