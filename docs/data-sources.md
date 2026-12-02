# 取真值前的口径纪律：五问清单与口径 id 登记

本文件是票 20 的落点：**「取真值前必须回答的五问」清单**放在这里，**口径 id 登记**放在
`data/reference/resolution_sources.json`（合约族 / 产品 id / 粒度 / 窗口 / 备注），三个族模块的
docstring 都引用本文件。

## 一句话摘要

- **「真值冲突」必须先排除我方取数的误差，再谈市场判错。** 取数误差有五类：产品级、粒度级、
  时间级、族别级、观测集合级；本仓库已发生的伪冲突全部落在前三类与第五类上。
- 本文件是**取数前的检查清单**，不是事后解释；口径 id 登记是让取数脚本不再各写各的。
- 真值侧仍在 `research/`（票 02）：包内以 `--truth` CSV 接受外部真值表，本文件**不放抓取代码**。
- 每次改动族模块或真值脚本后，跑 `python scripts/verify_family_alignment.py` 确认包内数字与研究侧
  仍逐字段一致。

## 一、取真值前必须回答的五问

| # | 问 | 判据 | 本仓库的反例 |
|---|---|---|---|
| 1 | **产品 id 对不对？** | 合同引用的那个产品是不是真的发布了？能不能用它的 id 查到？ | 降水族 Seattle 的 6 例伪冲突：合同引用 NOAA/NWS “Seattle City Area”，ACIS **确实**发布该区域产品（`SEWthr`），只是**不能用区域名称查、只能用 id 查** → 换用区域产品后 6 例冲突全部消失（6 → 0） |
| 2 | **观测粒度对不对？** | 合同结算用的是哪种观测（例行整点、日极值、还是日汇总）？ | 高温族首轮 8/30 翻档：合同结算用**例行整点观测**，我方却用 ACIS `maxt` 的**细粒度日极值**，系统性高约 1 °F，在 2 °F 档宽下约四分之一样本翻档（8/30 → 0/30） |
| 3 | **窗口与时区对不对？** | 窗口按谁的日历？夏令时算不算？边界是开是闭？ | 地震族研究重放用**固定 −4h** 的东部偏移，11 月（DST 已结束）窗口错 1 小时；包内改为**夏令时感知的边界**。高温族的「当日」按**站点当地时区（含夏令时）**判定，巴黎/首尔与美城不同 |
| 4 | **合同是哪个族的口径？** | 合同的 `resolutionSource` 指向哪个结算源？该源给的是哪一套观测？ | 高温族的合同族**随月份切换**（06–07 全 wu、08 wu+ts、09 全 ts、10 ts+aw、11 全 aw）；用错族的源重建就是族别级误差。包内按 `resolutionSource` 判族并写进摘要字段 |
| 5 | **观测集合与合同定义一致吗？** | 合同规定了「哪些观测算」，我方取的集合是否**逐条**等于它？ | 高温族 7 月窗口 5 例假冲突：我方按 IEM `report_type=3` 取数，**裁掉了离整点发布的常规观测**，而合同明确只排除行首 `SPECI` 的观测 → 假冲突率 7.1%，方向单一（市场永远更高） |

**用法**：这五问是**前置**检查。任何一次真值与市场结算档不一致，都要先在这五问上找到落点，
再把剩下的差异叫作「市场判错」。找不到落点的差异才允许写进论文。

## 二、五类取数误差与已发生的损失

| 类别 | 定义 | 本仓库实证 | 现状 |
|---|---|---|---|
| 产品级 | 用了另一个产品 | 降水族 Seattle 6 例伪冲突（机场站代替区域产品） | 已修（区域产品 `SEWthr`），6 → 0 |
| 粒度级 | 同一产品不同观测粒度 | 高温族 8/30 翻档（ACIS `maxt` 日极值代替例行整点观测） | 已修（换成例行整点观测），8/30 → 0/30 |
| 时间级 | 窗口 / 时区 / 夏令时错位 | 地震族固定 −4h 偏移在 11 月窗口错 1 小时 | 已修（包内按边界读偏移），计数无一改变 |
| 族别级 | 同一族里多套结算口径，用错族的源重建 | 高温族合同族随月份切换（wu / ts / aw） | 包内按 `resolutionSource` 判族，族级结果分列 |
| 观测集合级 | 源对了，但按取数方便裁剪了观测集合 | 高温族 7 月窗口 5 例假冲突（`report_type=3` 裁掉离整点常规观测） | 已修（三族都取 `report_type=3`+`=4`，aw 再按常规发布分钟筛），5 → 0 |

**缓存键必须带口径版本**：缓存目录按**取数的 report-type 集合**命名（`research/_cache/iem_family_rt34/`，即
report_type 3+4 的组合），换口径即换缓存键 —— 缓存掩盖口径变更，是这类错误最难发现的传播路径。

## 三、口径 id 登记

登记表：`data/reference/resolution_sources.json`。字段 = 合约族 / 产品 id / 粒度 / 窗口 / 备注。
下面的表是它的摘要，**细节以 JSON 为准**。

改完这张表（或改了取数代码）要跑 `python scripts/check_convention_registry.py`：它检查每条证据指向的文件还在、
每条口径 id 在两处都在、三个族模块的 docstring 还指着本文档。CI 也跑这一条。

| 族 | 口径 id | 产品 | 粒度 | 窗口 |
|---|---|---|---|---|
| aw | `aviationweather_metar_routine` | AWC METAR 列表（合同引用的结算源） | 常规整点 METAR 的 hourly temperature remark（十分之一摄氏度） | 次日 + 30 小时（结算：次日首条观测发布或次日 23:59 ET 孰早） |
| 三族共用 | `iem_asos_report_type_3` | IEM ASOS（`asos.py`） | 名义整点例行报文（**只当源池的一半，不单独用**） | 观测日 UTC |
| 三族共用 | `iem_asos_report_type_4` | IEM ASOS（`asos.py`） | 离整点报文（含 specials 与离整点例行观测） | 观测日 UTC |
| aw | `iem_regular_minute_rule` | 仓内规则 `regular_minute_rows` | 落在该站常规发布分钟上的报文（阈值 = 最忙分钟次数的一半，下限 2 条） | 观测日（站点当地日，含夏令时） |
| ts | `nws_timeseries_temp_daily` | weather.gov/wrh/timeseries 的 Temp 列 | 当日全部时刻 | 观测日（站点当地日） |
| wu | `wunderground_daily_observations` | Wunderground 日观测表 | 当日全部观测 | 观测日（站点当地日） |
| 降水 | `acis_area_sewthr`（**在用**） | ACIS 区域产品（`Xthr`） | 区域月汇总 | 合约月（结算时区见合同） |
| 降水 | `acis_area_nycthr`、`acis_area_seathr`（**只是同族例子**） | ACIS 区域产品 id 族 | 区域月汇总 | —— |
| 降水 | `acis_station_usw00094728`（**在用**） | ACIS 站点产品（纽约中央公园） | 站点日降水（in） | 合约月 |
| 降水 | `metoffice_heathrow_text`（**在用**） | Met Office Heathrow 站点文本 | 月降水（mm，发布时临时值） | 合约月 |
| 地震 | `usgs_fdsn_count` | USGS FDSN `event/1/count` | 固定震级阈值下的全球计数 | 美东时区窗口（夏令时感知边界） |
| 基线 | `acis_maxt_daily_maximum` | ACIS `maxt` | **日极值**（与合同的例行整点观测粒度不同） | 各族的基线期 |
| 基线 | `open_meteo_era5` | Open-Meteo ERA5 | **日极值**（同上，粒度不同） | 各族的基线期 |
| 基线 | `usgs_fdsn_count_baseline` | USGS FDSN `event/1/count` | 固定震级阈值下的周计数 | 2016–2025 |

**三族的实际取数方式**（口径 id 之外的组合，务必按这条走）：

* **aw**：`rt3 + rt4` 全取 → 再按**常规发布分钟**筛（`iem_regular_minute_rule`）。
* **ts / wu**：`rt3 + rt4` 全取，**不再筛**（合同就是「当日全部时刻」）。
* **三族都不单独用 `rt3`**：对 ts/wu，单独 rt3 会丢掉离整点观测（七月窗口 5 例假冲突）；对 aw，单独 rt3 会丢掉
  离整点发布的常规报文（韩国每半小时一次 → Seoul 2026-11-15 少算一档）。
* **降水的区域 id 族（`Xthr`）只有一个在用**：Seattle 合同引用的是 Seattle City Area → `SEWthr`；
  纽约合同用的是**站点产品** `USW00094728`（`NYCthr` 是同族例子）；`SEAthr` 是更宽的都会区系列，
  登记在册是为了让它永远不会被悄悄替换。

* **空气质量（路径 G，research 侧，不进包内族模块）**：AirNow 逐日档案
  `https://files.airnowtech.org/airnow/<年>/<YYYYMMDD>/daily_data_v2.dat`。AQI 是 `split('|')[8]`（第 9 列，
  0 起算第 8）；只取第 4 列以 `PM2.5` 开头的行；区域读数 = 该区域成员县 FIPS（`split('|')[1][:5]`）上的**最大**
  日 AQI（合同自身的结算量）。已入 `data/raw/` 冻结快照体系：`data/raw/<utc stamp>_airnow/`，family =
  `"airnow_daily"`，逐日一份原始字节 `<YYYYMMDD>_daily_data_v2.dat` + `manifest.json`（记 URL 模板、覆盖日期、
  每文件 SHA-256、区域县表、列号与区域最大口径）；读取入口在
  `src/course_eco_service/pipeline/snapshot.py`（`read_airnow_daily` 等）。重放脚本
  `research/raw/aqi_gross_value.py --snapshot <dir>` 优先读登记快照，找不到才回退 git-ignored 的
  `research/_cache/aqi_daily/`（缓存即快照的降级路径，不再是无快照类型的例外）。2018 及更早年份 404。

## 四、已登记的坑（细则）

1. **合同判 SPECIAL 看报文文本首部，不看 `report_type`。** IEM 把离整点例行观测归到 `report_type=4`，
   而合同定义与 IEM 的分类不是一回事；两种朴素做法各错一族：按 `=3` 取会漏掉韩国的半小时常规报
   （Seoul 2026-11-15：市场赢家档 16 °C，`150530Z` 的正文温度组 `16/07` 算常规，而只取 rt3 会得 15 °C），
   按 `=3,4` 全取又会多算美国的临时报文 → 正确做法是「全取 + 按常规发布分钟筛」。
2. **常规观测的判据是「该站常规发布分钟」**，不是标签：取全部报文，保留发布分钟构成该站常规节奏的那些，
   阈值 = 当日最忙发布分钟出现次数的一半（`REGULAR_MINUTE_SHARE = 0.5`，下限 2 条，
   即 `max(2, 0.5 × 最忙分钟次数)`）。
3. **ACIS 区域产品只能用 id 查**：区域产品 id 形如 `Xthr`（`SEWthr` = Seattle City Area、
   `NYCthr` = New York City Central Park Area、`SEAthr` = Seattle Tacoma Area），用区域**名称**查返回
   “no data available”。
4. **AWC METAR 列表默认就是常规集**：`?ids=<ICAO>&format=raw&date=<iso>&hours=<window>` 返回的每行都以
   `METAR ` 开头；`type=SPECI` / `type=METAR` 参数会 HTTP 400。
5. **aw 族的温度取 hourly temperature remark**：T 组 = 字母 `T` 后恰好 8 位（1 位符号 + 3 位十分之一摄氏度
   + 4 位露点），例 `T01390133` = 13.9 °C、`T10171022` = −1.7 °C；无 T 组时取正文温度组（整摄氏度，
   `18/12` = 18 °C、`M11/M17` = −11 °C）。
6. **气候学基线与合同口径的粒度不同，比较时要显式声明**：美国城市用 ACIS `maxt` 的日极值，合同结算用
   例行整点观测，前者系统性高约 1 °F，2 °F 档宽下约四分之一样本翻档 → 这是**非同源基线**，未加声明的
   ACIS 基线不能用来声称市场技能。包内摘要的 `estimands` 字段逐条写明每个 Brier 的比较对象。
7. **ts / wu 两族是「按合同规则等价重建」，不是「从合同引用的源直接读到的值」**（底层 Synoptic API 需
   未公开 key；wu 页面单位固定 °C 且白昼峰值不在表内）→ 引用时必须区分这两者，否则等于把「等价重建」
   伪装成「直接读」。

## 五、包内引用点

- `src/course_eco_service/pipeline/precip_family.py`（城市月降水族）
- `src/course_eco_service/pipeline/earthquake_family.py`（地震周计数族）
- `src/course_eco_service/pipeline/temp_daily_family.py`（城市日最高温族，路径 J）

三个模块的 docstring 都指向本文件；口径 id 的机器可读版本在 `data/reference/resolution_sources.json`。

## 六、边界（仍未决）

- **真值侧要不要进包内**（票 20 第三问）：本轮明确**不搬**。高温族真值要 IEM 限流退避、要三套缓存，
  而票 02 已定「真值侧暂留 `research/`」；在清单与口径 id 落地之前搬进包内，等于把口径纪律散落进
  包内代码。
- **写进论文方法学到什么程度**（票 20 第四问）：本文件是仓库内的工程纪律；是否在方法学里加一段
  「真值复现的五层误差」，措辞需核对 `paper/wording-check.md` 的红线，尚未决。
- **包内看不到观测集合本身**：包内只以 `--truth` 外部真值表接入，看到的是按口径标注的 `truth_kind`
  （`aw_aw_remark_max_then_convert` / `wu_wu_observed_whole_degrees` / `ts_ts_observed_whole_degrees`，
  写进 `data/processed/temp_daily_family_scores.csv` 的 `truth_kind` 列，形态是 `<族>_<规则>`），
  对应的研究侧实现是 `research/raw/heat_daily_truth.py` 的族规则与 `contract_family()`，
  所以「观测集合级」这一条在包内**无法自证**。
