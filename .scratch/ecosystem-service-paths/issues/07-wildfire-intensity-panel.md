# 野火强度族：把单次事件合约改造成可成面板的强度族（路径 E）

Type: research
Status: open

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

（待填）
