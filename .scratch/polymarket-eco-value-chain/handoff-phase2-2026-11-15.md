# 第二期交接：course-eco-service（影子价格情景化）

日期：2026-11-15　分支：main（无远程仓库）　工作目录：`D:\source\course-eco-service`

## 1. 本期做了什么（一句话）

第一期自认的缺口是「**缺政策合约一环**」——外部碳影子价格 π 被当作**不随情景变化的外置常数**。第二期把 π 写成情景函数 **π(scenario)**：用公开可审计的 EIA 月度近月 CL 结算价分布切出三个油价情景、按历史频率加权，每个情景绑定一个**公开政策价格档位**（NGFS / ICAP），再把 π 代入现值框架做**双通道方差分解**。

同时交付一个**否定证据**：平台自己的能源价格腿 `oil_price_level` **不满足准入规则**（详见 §4；2026-11-15 复核后：按阶梯自身结算规则对照 FRED DCOILWTICO，16 个已结算月度阶梯 0 项不一致，但已结算分档月份仅 3 个、公开序列只是基差代理），按设计审查的止损条款降级为内部一致性检查，不进入 π 的数值链路。

## 2. 红线与不变量（务必保持）

- 第一期已交付结论**一个字未改**：校准 0.296 / 0.662 / 25-of-30、四臂对照、方法四件套、§4.4 全部数字。
- 第二期**只做加法**：新章节 §4.6、新假设 A11、新表 4/5、新图（无）、新 ADR 0002。
- **可复现性检查**：`python -m course_eco_service.reproduce` 重跑后，第一期已入库的 `data/processed/`、`figures/`、`tables/` **逐字节不变**（`git status` 干净），新产物单独新增。

## 3. 新增/改动的文件

**代码（`src/course_eco_service/`）**
- `pipeline/oil_reference.py`：抓取并解析 EIA 月度 RCLC1 页面 → 缓存 `data/reference/eia_rclc1_monthly.csv`（493 个月，1983-04–2024-04，均值 45.96 USD/bbl）。
- `pipeline/scenario_map.py`：政策档位表 `POLICY_TIERS`、情景→档位对应（基线 A11-a / 反向 A11-b）、有界弹性扰动 `ELASTICITY_BOUNDS=(0.03,0.10,0.58)`；产出 `data/processed/scenario_price_map.json`、`tables/table4_scenario_price.{csv,md}`。
- `pipeline/carbon_chain_scenarios.py`：π(scenario) 下的逐月现值 + **双通道方差分解**（物理通道 vs 价格通道 + 交互项）；复用第一期 `carbon_chain` 的全部助手函数；产出 `data/processed/carbon_chain_scenarios.{csv,_summary.json}`。函数化重构：`compute()` / `write_outputs()`，CLI 保留 `--reversed-sign`、`--elasticity`。
- `pipeline/phase2_sensitivity.py`（新）：基线 / 符号相反 / 三个有界弹性变体 → `data/processed/phase2_sensitivity.csv`、`tables/table5_scenario_sensitivity.md`。
- `reproduce.py`：新增 `--without-phase2` 开关；默认顺序 = 第一期七步 → 第二期四步（oil_reference → scenario_map → carbon_chain_scenarios → phase2_sensitivity）→ 图表；headline 打印新增第二期六行。

**文档**
- `paper/draft.md`：§3.6 新增 A11 行；§3.5 尾注指向 §4.6；**新增 §4.6**（七小节：否定证据 / π 构造 / 水平抬升 / 不变量 / 双通道 / 敏感性 / 边界声明）；§5.3 局限 8–10；§6 结论第 6 点；附录 C 第二期命令（含新表 5 的生成命令）；附录 D 新增 EIA / FRED / NGFS / ICAP 数据来源；附录 E 新增未核实项。
- `docs/adr/0002-shadow-price-becomes-a-scenario-function.md`：proposed → **accepted**，附「定案（2026-11-15）」。
- `GLOSSARY.md`：改写「Scenario-dependent shadow price」「Energy-price leg」「Two-channel decomposition」三条，与降级后的口径一致。
- `research/energy-price-leg-admission.md`（新，票 01 论证）、`research/oil-to-carbon-price-mapping.md`（新，票 02 论证）、`research/raw/`（证据脚本与原始件，已入库）。
- `.scratch/polymarket-eco-value-chain/`：票 01/02/03 全部写 `## Answer` 且 Status → resolved；`map.md` 补三条决策记录与新的「Not yet specified」。

## 4. 关键数字（4,000 draws，seed 20261114，快照 data/raw/20261113T100627Z，30 个月）

- 情景划分：low ≤24.70、mid ≤57.53、high >57.53 USD/bbl；权重 0.335/0.333/0.333。
- **E[π] = 120.78 USD/tCO₂**（加权带 73.1–168.5，情景离散 sd 101.2）；各档位已统一到 **2025 年美元**（假设 A12：NGFS 的 US$2010 档位按美国 GDP 隐含平减指数 FRED GDPDEF 因子 1.4380 换算，敏感性 ±20%）。
- 价值水平：第一期常数 π（30 中值）5.78×10¹² → 第二期 2.33×10¹³ USD，**×4.03**（外部价格档位修正 + 价格年份换算；第一期 15–45 低于观察到的 EUA ≈83）。
- **不变量**：市场/无市场 = **1.5064（+51%）**，与第一期逐位一致；30/30 月同向。
- 双通道：物理 0.00011%–0.0041%；价格 ≥99.95%；交互 −0.08%–+0.047%。**预先承诺的 5% 改写阈值未触发**（第一期结论保持并被加强）。
- 敏感性：符号相反 −0.4%；弹性 0.03 −2.4%、0.10 −8.0%、0.58 −46.7%（仍比第一期高 114%）；平减指数 ×0.8 −15.5%、×1.2 +15.5%。
- **油价样本窗口稳定性**：E[π] 在 120.48–121.60 之间（弹性 0.58 变体 62.48–63.04），但油价三分位切点随窗口大幅移动（1980 年代 18.6/21.8 vs 2004–2014 的 65.6/92.4）→ 油价情景只有**相对位置**意义。
- **否定证据（含 2026-11-15 复核）**：`oil_price_level` 族 2,688 腿 / 3.27 亿美元成交额 / 353 事件；**点差口径修正**：族级中位 0.001 是已结算残值账假象，open 腿中位 0.040、42/74 > 0.03（R5 ❌）；R3 历史 ❌（前 20 高成交腿中位 25.5 天）、R4 跨度 ❌（2024/2025 零月度阶梯）、R6 分档阶梯 ❌（复核后 **3 个**，仍 < 6）；touch 阶梯**不是划分**。**复核结果**：gamma-api 重新普查得 **16 个已结算月度阶梯**（3 分档 + 8 月内触及 + 2 月末触及 + 3 月末收上方），按阶梯**自身结算规则**对照 FRED DCOILWTICO → **12 项一致、1 项基差容差内一致（2026-06 `$63-$70`，FRED 月末 70.56 vs 档上界 70）、0 项不一致**；早期「20 项子检查 9 项不一致」是把 touch 阶梯读成月内极值所致，两种口径问的不是同一个问题。**核查硬约束仍存在**：唯一免费的一手近月结算价序列 EIA RCLC1 **覆盖止于 2024-04-05**，日频代理 FRED DCOILWTICO 只能给出基差容差内的核对，严格核对需 **CME 付费/授权结算文件**。→ **结论不变：降级为内部一致性检查**；**主张强度上调一档**（「规则文本确证 + 数值在基差容差内可复核」，0 项不一致）。证据：`research/raw/oil_settled_recheck.json`。
- **同族替代天然气腿更弱**：803 腿 / $3,973,138，零分档阶梯、open 中位点差 0.945、open 流动性 $743 → 不接入（§5.3 局限 12）。

## 5. 复现方式

```powershell
.venv\Scripts\python.exe -m course_eco_service.reproduce --snapshot data/raw/20261113T100627Z
```

离线可跑（GISTEMP 与 EIA 序列均已缓存入库）；`--without-phase2` 只跑第一期；`--with-storm` / `--with-c3s` / `--with-collect` 为可选网络支路。

## 6. 还没做的事（下一位接手须知）

1. **数据刷新**：**2026-11-15 已成功一次**（新快照 `data/raw/20261115T025554Z`，需 Warp VPN）：已结算样本没有增加（N 仍 30），全链路关键数字**逐位不变**；唯一差异是未结算的 2026-11 阶梯实时报价（overround 1.040→1.031），已回滚以保持已发布产物冻结。`reproduce.py` 的默认快照改为读取 `panel_summary.json` 记录的快照。详见 `data/processed/refresh_log.md`。
2. **能源腿复核（已终局）**：2026-11-15 的穷举式 tag 爬取确认全平台月度结算分档阶梯最多 3 个月，R6 不通过是终局结论，「市场油价分布作情景权重」的路线已关闭；剩余唯一硬约束是**一手 CME 结算文件**（2025–2026，付费/授权），在此之前该腿只能作为内部一致性检查。
2b. **能源腿复核（历史）**：**已用 gamma-api 做过一轮（16 个已结算月度阶梯，0 项不一致）**。剩余缺口是 CME **付费/授权的原始结算文件**（免费的一手近月序列 EIA RCLC1 止于 2024-04-05），把基差容差核对升级为一手核对；该路线已被穷举复核关闭（见第 2 条），此处保留为历史记录。
3. ~~π 档位的价格年份统一~~ **已做（假设 A12）**：NGFS 的 US$2010 档位用美国 GDP 平减指数（FRED GDPDEF，因子 1.4380）折算到 2025 年美元，敏感性 ±20%（E[π] 102.11–139.45）。遗留：换算只做了全经济平减指数这一种口径，未做碳市场专用指数的对照。
4. **天然气腿已核查并关闭**：同族更弱（零分档阶梯、open 点差 0.945），本期不接入；若将来平台出现可审计的政策合约腿，此项重新打开。
5. **论文导出**：本期只改 Markdown 稿，尚未导出 Word/期刊版式（若需要，用 `nature-paper2word`）。

## 7. 约定与禁忌

- `~/.cdsapirc` 凭证**永不入库**；Polymarket 批量抓取前须人工核实条款。
- 写代码与注释用**英文**；票、地图、论文正文可用中文。
- 每张票一个决策；不可逆决策记 `docs/adr/`；术语记根目录 `GLOSSARY.md`。
- 需要决策时用 `grilling` + `domain-modeling`；需要外部事实时用 `research`。
- 网络现状：EIA 可达；gamma-api 在开启 Warp VPN 后可达（2026-11-15 的集中批次即在 VPN 下完成）；clob 仍返回 403。
- 已失败的端点不要重试：ember-energy.org / carbonpricingdashboard.worldbank.org / rff.org / api.eia.gov / cmegroup / Yahoo CL=F / stooq / econstor / diva-portal / MDPI / fredgraph.csv。
