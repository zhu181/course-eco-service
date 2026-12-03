# Worker L 交付报告：EPA benefit-per-ton 分部门网格 → 逐吨对照表（票 16 遗留）

日期：2026-12-03。工作树：`D:/worktrees/course-eco-service/epa-bpt`（已对齐 origin/main `1321608`，未提交、未推送）。

## 1. 取数过程与最终来源

EPA 侧**有**可机器读表，不需要解析 PDF；PDF（TSD, 2021-10）没有下载。

| 项 | 值 |
|---|---|
| 页面 | `https://www.epa.gov/benmap/sector-based-pm25-and-ozone-benefit-ton-estimates` |
| archive（实际下载源） | `https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/` |
| 下载时间（文件 mtime, UTC） | PM `2026-12-03T00:34:54Z`、O3 `2026-12-03T00:34:57Z`、PM-EAF `2026-12-03T00:41:56Z`、O3-EAF 同批 |
| 版本年份 | archive 2024（分析年 2025，估值 2016 美元，2% 折现，Turner et al. 2015 健康风险） |
| 覆盖 | PM2.5 前体物（PM/SO2/NOX/NH3）与臭氧前体物（NOX/VOC）；national、9 个 Census division（仅 boilers/ICE）、NORTH/SOUTH/WEST（其余部门）；州级表存在但本轮不取 |
| 部门数 | 21（18 主部门 + boilers + ICE + EAF/IIS 合并），与 TSD 标题一致 |

SHA-256：

* `2025_BPT_PM_results_newHIF.xlsx` — `0e06b66a1b481fee0908296c1dbe4c5e7de9f82005d7fef09ce562cd0b7d84a3`（77,933 B）
* `2025_BPT_O3_results_newHIF.xlsx` — `6859598161a2c33fd7b557ec9b7c414b95df74a51dcc9304f9de47b9823ae88b`（58,160 B）
* `2025_BPT_PM_results_newHIF_eaf.xlsx` — `67b4c54885655697770a91712a012b2b81786365947c1618fc1095467686f0d2`（25,941 B）
* `2025_BPT_O3_results_newHIF_eaf.xlsx` — `b4468bd8858efe2ad8b060f58823ebc63376099932aa3e03290b11c48bbd7bca`（25,692 B）

四个工作簿（约 188 KB）与 archive 列表页放在 `research/_cache/epa_bpt/`（该目录已被 gitignore）；仓内只存 172 KB 的 CSV/JSON/MD。

**解析手段零新增依赖**：`zipfile` + `xml.etree.ElementTree` 直接读 XLSX 的 sharedStrings 与 sheet XML，没有 `openpyxl`/`pandas`/`pdfplumber`/`requests`。

过程中发现的两个真实坑（都写进了代码注释，不静默处理）：

1. 工作簿把每个 PM 估计拆成 `.lo` / `.hi`，EPA 公布的 headline 表用 `.lo`，故 `bpt_usd_per_ton` = `.lo`、`bpt_high_usd_per_ton` = `.hi`；臭氧无 lo/hi，改记 `ozone_metric = short|long`。
2. 部分单元是 `Inf` / `-Inf`（前体物排放为零导致除零）。原样保留而不删行——删掉会让「没有这一行」和「这一行无穷大」看起来一样。

## 2. 落地物

```
research/raw/epa_benefit_per_ton/
├── build_sectors.py   从 research/_cache/epa_bpt/*.xlsx 生成 sectors.csv + summary.json（标准库）
├── sectors.csv        689 行长表：source_file, scope, year, sector, precursor,
│                      region_type, region, ozone_metric, discount_pct,
│                      bpt_usd_per_ton, bpt_high_usd_per_ton, unit_basis
├── summary.json       来源元信息 + 四个文件哈希 + 覆盖 + 列名映射 + 本次用到的切片
│                      + 面积假设（两套 footprint）+ 盒模型参数 + 输入哈希
├── compare.py         从 summary.json + AirNow 快照重算对照表，标准库 only，只写 comparison.md
└── comparison.md      对照表（可重复生成；两次运行 md5 一致 1261f63734f54b34a5b22a1171bd7d66）
```

`compare.py` 会先从 AirNow 快照重算四城曝光日的区域最大 AQI，并与 `research/raw/aqi_gross_value/summary.json` 记录逐日比对，不一致就直接退出——所以对照表不是照抄旧数字。

## 3. 对照表结论（比值量级）

部门选择：**residential woodstoves 的直接排放 PM**（NORTH 408,000 美元/吨，national 479,000 美元/吨，2016 USD，2%）。理由：野火烟羽是生物质燃烧的直接排放 PM2.5，EPA 的 21 个部门里没有野火部门，木柴炉是唯一的生物质燃烧部门；四城都在 NORTH 区，而这一部门 EPA 只给到 NORTH/SOUTH/WEST（Census division 级 BPT 仅 boilers/ICE 有）。

口径 1（剂量反应，本仓已发布值）每 µg/m³·天：NYC 3,329 万、Chicago 5,662 万、Columbus 494 万、Philadelphia 1,290 万美元；毛值合计 63.49e9。

口径 2（BPT 反推）：事件 Δ 折吨（`Δ[µg/m³] × 面积[km²] × H[m] × 1e-6`，H = 1000 m 声明值）后乘 408,000 美元/吨，得 1.75e9（核心县 footprint）到 14.13e9（都会区 footprint）。

* 按每 µg/m³·天：口径 1 是口径 2 的 **9×–88×**（核心县）或 **1×–6×**（都会区）。
* 按毛值：**4×–36×**，即同一数量级内（10⁹–10¹⁰ 美元 vs 10⁹–10¹⁰ 美元）。
* 比值跨两个数量级不是发现而是警示：面积是唯一未登记的输入，够大的面积能让两个数直接相等 → 两者不可相减、也不互为校验。

面积口径必须声明：`research/raw/aqi_gross_value/summary.json` 只记人口不记面积；Census Gazetteer / QuickFacts / Census API 从本机全部 403，只能走 Wikidata P2046，并**并列两套 footprint**（核心县集 NYC 926.24 / Chicago 4,233.70 / Columbus 1,408.0 / Philadelphia 370.37 km²；都会区 13,318 / 28,120 / 8,207.7 / 11,922 km²，其中 Chicago 是 CSA 口径、NYC 的 Wikidata 单位标签写 "square mile" 而量级实为 MSA 陆地 km²）。

## 4. 是否达成「逐吨对照数值」

**达成。** 21 部门 × 区域 × 污染物的 $/吨 长表在仓里，四城两口径的逐吨对照可一键重算。裁决不变：路径 G 的单位价值仍是剂量反应函数，BPT 仍是「毛避免损失的对照物」。§28 与票 16 遗留条目均已改写为终态；未改任何已发布数字（`comparison.md` 的四城毛值与 `aqi_gross_value/summary.json` 逐分比对一致，合计 63,487,258,188.51 与登记的 .52 相差 0.01 是逐值四舍五入的浮点和，已在表下注明）。

## 5. 验证输出（实际尾行）

```
$ uv run python research/raw/epa_benefit_per_ton/compare.py
wrote research/raw/epa_benefit_per_ton/comparison.md
NYC            4 days  peak AQI  189  gross 9,827,045,678.81  $/ug-day     33,292,212  BPT-core    111,548,573  ratio       88x
Chicago        5 days  peak AQI  511  gross 46,414,125,160.84  $/ug-day     56,619,884  BPT-core  1,415,994,075  ratio       33x
Columbus       2 days  peak AQI  266  gross 1,311,272,565.22  $/ug-day      4,939,542  BPT-core    152,499,729  ratio        9x
Philadelphia   4 days  peak AQI  244  gross 5,934,814,783.65  $/ug-day     12,904,493  BPT-core     69,496,379  ratio       85x

$ uv run python scripts/check_all.py
OK: 120 comparisons agree, 1 skipped
--- family alignment: ok
OK: 15 conventions agree with the code and the checklist
--- convention registry: ok
OK: 4 checks passed

$ uv run python scripts/checksums.py --check
[checksums] OK: 93 files match the manifest
```

## 6. 未解决的问题

1. **面积没有仓内权威来源。** 两套 footprint 都是 Wikidata P2046，Census 侧全部 403。若日后要「逐吨对照」升格为可引用数字，需要先给 `aqi_gross_value/summary.json` 登记一个面积口径（这是新数据源，不在本轮范围）。
2. **混合层高度 1000 m 是声明值**，BPT 反推值对 H 线性；没做 H 敏感性表（`comparison.md` 里只写了「H = 500 m 减半、1,500 m 加一半」的规则）。
3. **3% / 7% 折现率与州级 BPT 未提取**（工作簿里有）；本轮只取 2% 与 national / NORTH 两级，够做对照但不够做折现敏感性。
4. **只用了 woodstoves/PM 一个部门切片**，跨部门散布只在 `summary.json` 里留了 PM 直接排放 national 的 min/max，没有逐部门对照表——对照的目的不是穷举部门，故按需止步。
5. `build_sectors.py` 每次运行都会刷新 `summary.json` 的 `generated_at`，即该文件哈希会随重建变化（`compare.py` 与 `comparison.md` 是幂等的）。若日后要钉哈希，需把 `generated_at` 移出被哈希的文件。
