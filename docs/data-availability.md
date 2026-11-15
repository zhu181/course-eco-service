# 数据与代码可用性说明

本文件逐数据集说明：本项目用了哪些外部数据、它们提供什么、访问状态与许可、以及仓库内实际使用的副本放在哪里。
口径与 `paper/draft.md` 的「D. 数据可得性声明」一致（论文正文只使用公开、免鉴权、无需付费账户或再分发许可的数据源）。

## 一句话摘要

- 全部外部数据均以**公开、免鉴权**的端点获取，并在抓取后**冻结入库**；分析层只读快照，不回访 API。
- 完整复现**不需要联网**：`data/reference/` 下的缓存 + `data/raw/` 下的冻结快照覆盖了全部输入。
- **未使用**任何需要付费账户、鉴权或再分发许可的数据：CME 一手结算文件与实时行情、需要鉴权与 Unrestricted 层级的
  Metaculus 聚合历史均**不在本项目使用范围**（作者决定，见 `paper/draft.md` §D 与 §4.7 的边界说明）。
- 复现命令：`python -m course_eco_service.reproduce --with-exports`；产物校验：
  `python scripts/checksums.py`（写入清单）与 `python scripts/checksums.py --check`（校验清单）。

## 冻结快照（论文数字的唯一来源）

| 快照 | 家族 | 内容 | 状态 |
|---|---|---|---|
| `data/raw/20261113T100627Z/` | 温度（主案例） | 31 个事件 / 181 条腿，2024-04 → 2026-11；评分用 30 个已结算月 | **冻结**，论文全部数字由此产生 |
| `data/raw/20261113T115602Z/` | 风暴计数（扩展案例） | 5 个事件，其中 3 个可评分阶梯 | 冻结 |
| `data/raw/20261115T025554Z/` | 温度（刷新） | 2026-11-15 刷新快照，样本未增加 | 仅作**刷新证据**入库，未覆盖已发布数字 |

每个快照目录含 `events.json`（Gamma 事件原始载荷）、`histories.json`（逐腿价格历史）与
`manifest.json`（抓取时间戳、端点、参数、腿数）。刷新规则与逐次比对结果见 `data/processed/refresh_log.md`。

## 逐数据集说明

### 1. Polymarket 市场元数据与腿价历史

| 项目 | 内容 |
|---|---|
| 端点 | `https://gamma-api.polymarket.com`（事件检索与元数据）、`https://clob.polymarket.com`（CLOB 价格历史端点） |
| 提供什么 | 阶梯结构、每腿价格、成交量、结算口径与结算源；结算前价格历史用于还原隐含分布 |
| 访问状态 | 公开、免鉴权、无需付费账户 |
| 许可状态 | 平台公开接口；**批量抓取前仍须人工核实平台服务条款**（本仓库未逐条引用条款文本）[未核实] |
| 仓库副本 | `data/raw/<时间戳>/{events.json,histories.json,manifest.json}`（原始快照，逐条冻结） |
| 备注 | 本项目不依赖 CLOB API：价格历史下载在抓取脚本中默认关闭；已入库的历史来自公开端点 |

### 2. NASA GISTEMP v4（全球温度异常）

| 项目 | 内容 |
|---|---|
| URL | `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` |
| 提供什么 | 月度全球陆海温度异常（0.01 °C 精度），基线 1951–1980；是温度阶梯的结算真值 |
| 访问状态 | 公开、免鉴权 |
| 许可状态 | NASA 公开数据成果；本文仅作事实性引用与派生计算 [未核实：未逐条引用 NASA 数据使用条款] |
| 仓库副本 | `data/reference/GLB.Ts+dSST.txt`（离线缓存） |
| 派生量 | `data/first_release/gistemp_first_release.csv`（首发版，经 Wayback Machine 快照重建）；`data/processed/gistemp_check.json`（现行值与获胜档的比对，30 个月中 6 个月因数据修订而落在获胜档外） |

### 3. NOAA GML 大气 CO₂ 序列

| 项目 | 内容 |
|---|---|
| URL | `https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_gl.txt`（月均版本 `co2_mm_gl.txt`） |
| 提供什么 | 全球大气 CO₂ 年均/月均浓度；用于回归「年 CO₂ 增长率（ppm/年）对全球温度异常」的 β |
| 访问状态 | 公开、免鉴权 |
| 许可状态 | 美国政府公开数据 [未核实：未逐条引用 NOAA 数据条款] |
| 仓库副本 | `data/reference/co2_annmean_gl.txt`、`data/reference/co2_mm_gl.txt` |

### 4. Copernicus C3S 季节预报（ECMWF SEAS5）

| 项目 | 内容 |
|---|---|
| 来源 | CDS API，数据集 `seasonal-monthly-single-levels`，`originating_centre=ecmwf`，`system=51`（实时 SEAS5），变量 `2m_temperature`，产品 `monthly_mean` |
| 提供什么 | 提前一个月的季节集合预报，用作**硬基准臂**：成员全球均值的异常 → 档位概率 → 与市场分布同样的 Brier 评分 |
| 访问状态 | **需要 CDS 账号凭据**：CDS API key 与 endpoint 写在 `~/.cdsapirc`；原始 NetCDF 单次下载约 800 MB |
| 许可状态 | CC-BY-4.0 及非欧洲贡献附加许可 |
| 仓库副本 | **原始 NetCDF 不入库**；入库的是派生量：`data/reference/c3s_climatology.json`（模型自身 1993–2016  hindcast 气候态）、`data/processed/c3s_member_anomalies.json`、`data/processed/c3s_scores.csv`、`data/processed/c3s_summary.json`；下载缓存位于 `data/raw/c3s/`（`pipeline/c3s_reference.py` 可复现） |
| 备注 | 默认重放**不需要**该分支（`--with-c3s` 才触网并需要凭据）；派生结果已入库 |

### 5. EIA 油价参考序列

| 项目 | 内容 |
|---|---|
| URL | `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m`（RCLC1，WTI 近月 CL 结算价，月度）；同构页面 `&s=rwtc&f=m`（WTI 现货月均）与 `&s=rbrte&f=m`（布伦特现货月均） |
| 提供什么 | 第二期情景权重的可审计公开来源：按 RCLC1 实现月分布的三分位构造低/中/高油价情景与权重 |
| 访问状态 | 公开、免鉴权 |
| 许可状态 | 美国能源信息署公开数据 [未核实：未逐条引用 EIA 数据条款] |
| 仓库副本 | `data/reference/eia_rclc1_monthly.csv`（派生 CSV，1983-04 → 2024-04，493 个月，均值 45.96 USD/bbl）；RWTC/RBRTE 抓取证据在 `research/raw/eia_rwtc_monthly.html`、`research/raw/eia_rbrte_monthly.html` |
| 备注 | RCLC1 免费序列止于 2024-04；CME 一手结算文件**不在使用范围** |

### 6. FRED 序列

| 项目 | 内容 |
|---|---|
| URL | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPDEF&cosd=2009-01-01&coed=2026-12-31`；`https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO&cosd=2023-01-01&coed=2026-11-14` |
| 提供什么 | GDPDEF：美国 GDP 隐含价格平减指数（季度），用于把 NGFS 的 US$2010/tCO₂ 档位折算到 2025 年美元（因子 1.4380，假设 A12，敏感性 ±20%）；DCOILWTICO：WTI Cushing 现货日频，用于油价腿的公开序列一致性核对 |
| 访问状态 | 公开、免鉴权（CSV 下载，无需 API key） |
| 许可状态 | 美国联邦储备银行 FRED 公开数据 [未核实：未逐条引用 FRED 使用条款] |
| 仓库副本 | `data/reference/fred_gdpdef_quarterly.csv`（离线缓存）；`research/raw/fred_dcoilwtico_daily.csv`、`research/raw/fred_dcoilwtico_2026.csv`（核对证据，不进入论文数值） |

### 7. NGFS 情景叙事与影子碳价档位

| 项目 | 内容 |
|---|---|
| URL | 情景门户 `https://www.ngfs.net/ngfs-scenarios-portal/`；数据与资源页 `https://www.ngfs.net/ngfs-scenarios-portal/data-resources/`；情景数据下载（IIASA Transition Scenario Explorer）`https://data.ene.iiasa.ac.at/ngfs/`；叙事 PDF `https://pure.iiasa.ac.at/id/eprint/21047/1/NGFS%20scenarios%20narratives%20and%20key%20findings_0_pdf.pdf`；许可页 `https://data.ene.iiasa.ac.at/ngfs/#/license` |
| 提供什么 | 政策档位对应的影子碳价区间：Net Zero 2050（2030 年 100–260 US$2010/tCO₂）、Current Policies（2030 年 ≤10 US$2010/tCO₂）；用于第二期「油价情景 → 政策档位 → 影子价格」的映射 |
| 访问状态 | 门户与叙事 PDF 公开、免鉴权；情景数据经 IIASA 门户提供（部分下载可能需注册） |
| 许可状态 | **[未核实]**：许可页条款未逐条读取；引用限于公开发布的区间数值 |
| 仓库副本 | 引用值直接写入 `data/processed/carbon_chain_scenarios_summary.json` 的 `scenario_price_map`（含来源字符串与价格口径 US$2010/2025 USD）；情景权重来自本仓库的 EIA 序列，而非 NGFS 情景库 |
| 备注 | 油价↔政策档位的对应是**假设 A11**，反向符号作为敏感性报告 |

### 8. ICAP EUA 拍卖价格

| 项目 | 内容 |
|---|---|
| 来源 | ICAP Allowance Price Explorer / 欧盟 ETS 拍卖结果公告（EU ETS 2025 拍卖均价 EUR 73.43，二级市场均价 EUR 74.35） |
| 提供什么 | 「今天观察到的政策价格」档位（75–90 USD/tCO₂，按 ~1.13 USD/EUR 取整为区间），与 NGFS 档位并列构成三情景的政策价格 |
| 访问状态 | 公开报告、免鉴权 |
| 许可状态 | 公开发布的拍卖结果统计 [未核实：未逐条引用 ICAP 使用条款] |
| 仓库副本 | 无原始文件入库；数值与来源字符串写入 `data/processed/carbon_chain_scenarios_summary.json` |
| 备注 | ICAP 数据有约 6 个月的发布滞后，本项目只用 2025 年拍卖均价；**[未核实]**：可下载的逐次拍卖价链接当前不可得 |

### 9. NOAA / NHC 大西洋飓风季计数

| 项目 | 内容 |
|---|---|
| URL | `https://www.nhc.noaa.gov/data/tcr/index.php?season=<year>&basin=atl`（各季热带气旋报告） |
| 提供什么 | 官方命名风暴计数，用于风暴计数扩展案例的结算一致性与气候学基准（1991–2020 正常期） |
| 访问状态 | 公开、免鉴权 |
| 许可状态 | 美国政府公开数据 [未核实：未逐条引用 NHC 条款] |
| 仓库副本 | `data/reference/atlantic_season_counts.json` |

### 10. 明确未使用的数据源

| 数据源 | 状态 | 原因 |
|---|---|---|
| CME 一手近月结算文件与实时行情 | **未使用** | 需付费账户与再分发许可；作者决定排除，油价腿的一手结算核对因此不再追取 |
| Metaculus 聚合历史 | **未使用**（正文仅描述性提及题号/标题/URL） | API 需鉴权且聚合历史需 Unrestricted 层级，条款禁止未经许可的复制与再分发 |
| 其他需许可的商业数据馈送 | **未使用** | 本项目只使用公开、免鉴权数据 |
| World Bank / Global Carbon Council 的碳价口径 | 仅作背景提及 | 正文影子价格改用 NGFS 与 ICAP 的公开档位 |

## 代码可用性

- 源码位于 `src/course_eco_service/`（`pipeline/` 各阶段、`analysis/` 分析库、`export/` LaTeX 与幻灯片导出及投稿检查）。
- 环境与依赖：`pyproject.toml` + `uv.lock`（Python ≥ 3.14），`uv sync` 复现环境。
- 一条命令复现全部数值与产物：

  ```powershell
  .venv\Scripts\python.exe -m course_eco_service.reproduce --with-exports
  ```

- 逐步说明与故障排查见 `docs/reproduce.md`。
- 产物完整性清单：`data/reference/CHECKSUMS.sha256`（由 `scripts/checksums.py` 生成，覆盖 `data/raw/**`、
  `data/reference/**`、`figures/**`、`tables/**` 与 `data/processed/` 的已提交 summary JSON；当前 61 个文件）；
  `python scripts/checksums.py --check` 校验，失败返回非零。

## 已知未核实项

- ICAP EUA 拍卖价的可下载链接（当前不可得，故只使用年度拍卖均价）。
- NGFS 情景数据的许可条款文本未逐条读取。
- 各机构数据使用条款未逐条引用；本项目仅作事实性引用与派生计算。
- GISTEMP 首发版缺失的 2 个月（2026-09、2026-10）与 1 个疑似假象月（2026-07）仍为未核实项。
