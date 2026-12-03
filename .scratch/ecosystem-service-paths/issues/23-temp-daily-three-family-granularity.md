# 城市日高温族的三族结算口径与可复刻性

Type: task
Status: resolved

## Question

城市日最高温阶梯（§20）不是一个同质的族，而是**每个城市三族合同**（aw 824 / ts 608 / wu 330），每族的结算源、观测粒度、取整规则与兜底规则都不同，Denver 甚至同城跨族换站（aw → KDEN，ts/wu → KBKF）。本轮已把规则逐条读出并写成文档（§20.2），但口径的**归属**尚未决断：

1. **按族分别实现，还是只实现一族？** 三族的重建路径不同：aw 族可从 IEM 归档的 raw METAR 复原（T 组 = 符号 + 3 位十分之一摄氏度 + 4 位露点，正文温度组为整摄氏度兜底；取整按合同：美族先 °C→°F 再半值向上取整，欧族直接半值向上取整）；ts 族的 NWS timeseries 是 JS 门户、底层 Synoptic API 需要未公开 key，**今天没有机器可读路径**；wu 族观测表可解析但单位固定为 °C，对美族整 °F 档有损。是三族都写（ts 族写「不可复刻」的显式降级），还是只保留 aw + wu、把 ts 族整体标为不可复刻？
2. **包内要不要放这个族？** 若放，入口是新增 `pipeline/temp_daily_family.py`（类似 `precip_family` / `earthquake_family`）还是先只留研究脚本？快照范围如何定（全量 1762 事件约 $116M 成交、19,368 腿，与现有两个快照同量级，但 `heat_daily_family/events.json` 明文 18 MB，需 gzip 后入库）？
3. **真值侧放在包内还是研究侧？** 与票 12 同一个问题：aw 族的 IEM METAR 拉取需要 429 退避与本地缓存，ts/wu 族则依赖页面解析。若放包内，需要定义缓存目录与可复现边界；不放，则包内模块只能接受外部真值表（像 `precip_family --truth` 那样）。
4. **读法怎么定义？** 现有两个读法 `day_open`（当地零点 UTC 前最后一笔成交）与 `end_date`（事件 endDate = 观测日中午 12:00Z，不含结算印价）。日频族还可以定义「次日首条观测发布后」这一读法（对应合同的实际结算时刻）。是否把三档都实现并报告？
5. **这只族要不要进论文正文？** 它是本仓库规模最大的可用阶梯面板（1762 事件）、且服务侧乘接在结构上闭合（§22），但真值复刻率目前只在诊断窗口上验证过（30/30，用的是与合同同族的 IEM 例行观测）。若正文只能容纳一条扩展案例，路径 J 与路径 C（地震）哪一个更值得？

## Notes

* 族计数与站点映射（程序化统计 1762 事件得出）：
  * 族：**wu 824 / ts 608 / aw 330**。
  * 站点：nyc KLGA、chicago KORD、dallas KDAL、denver **aw=KDEN / ts=kbkf / wu=KBKF**、houston KHOU、los-angeles KLAX、miami KMIA、atlanta KATL、paris LFPB、seoul RKSI。
* 三族的源可达性实测：
  * **aw**：`https://aviationweather.gov/api/data/metar?ids=<ICAO>&format=raw&date=…&hours=30` 只保留约 15 天 → 历史必须走 IEM：`https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=<IEM码>&data=metar&…&tz=<当地时区>&report_type=3`（返回 raw METAR 文本；`report_type=3` 为 routine；IEM 会 429，需 20×(attempt+1) 退避）。
  * **ts**：`https://www.weather.gov/wrh/timeseries?site=klga` 返回 64.8 KB 的 JS 门户，数据来自 `https://api.synopticdata.com/v2/stations/timeseries?STID=`，需 API key，页面内无公开 key → **不可复刻**。
  * **wu**：`https://www.wunderground.com/history/daily/us/ny/new-york-city/KLGA/date/2026-11-1` 可解析观测表（`<table class="observations-table">`，每行第一个 `<td class="temp">`），但**单位固定 °C**（页面 54 处 `°C`、0 处 `°F`；`?units=english` 与 `?metric=0` 均无效）→ 美族整 °F 档只能有损换算（且表只覆盖当日夜段到次日凌晨，白天峰值不在表内）。
* T 组格式以实测为准（订正了先前「FAA 式前 4 位十分之一华氏」的判断）：KLGA 2026-11-01 逐时 raw METAR 为 `T01110011`、`T01000011`、`T00940017`、`T00890011`、`T00830022`、`T00830017`，与合同正文一致（符号 + 3 位十分之一摄氏度 + 4 位露点）；正文温度组 `11/01`、`10/01`、`09/02` 等为整摄氏度。同日 IEM `tmpf` 列给 52.00 / 50.00 / 49.00 → 与 °C 口径一致（11.1 °C = 52.0 °F）。
* 已有诊断证据：窗口 2026-11-22 → 11-24（30 事件）用 ACIS `maxt` 只命中 22/30，换成合同同源的例行整点观测后 30/30（§20.3）。
* 桥接脚本 `research/raw/heat_service_bridge.py` 的夏季窗口（2026-07-20 → 07-26，70 事件，成交 $5,881,671）已跑完，价格闸 70/70 自洽，价格和 1.0384 / 1.0301（开盘 / 观测日中午读法），market Brier 0.692965、气候学 0.962311、胜 46/56。
* 体积注意：`research/raw/heat_daily_family/events.json` 明文 18 MB，已 gzip 为 2.2 MB 并入库；`.gitignore` 里加了明文路径一行。

## Answer

（2026-11-26 答。五问逐条；其中第 1 问已由票 24 的实测证据完全定案，第 4 问的实现已在研究侧落地。）

1. **按族分别实现，三族都做，不缩到 aw 族。** 三族的重建路径已各自跑通并逐事件命中：wu 70/70、ts 70/70、aw 70/70（合计 210/210，见 §23.1）。旧的「只有 aw 族可精确复刻」的判断要修正：ts / wu 两族的**源**不可直接读（Synoptic key 未公开；WU 页面单位固定 °C），但**按合同规则用 IEM 归档等价重建可以逐事件命中** → 不是近似，是「来源不同、规则相同」的等价重建；引用时必须写「等价重建」而不是「从合同引用的源读到的值」（§23.4 第 4 条）。实现集中在唯一真值模块 `research/raw/heat_daily_truth.py` 的 `FAMILY_REPORTS`（aw = routine；ts / wu = routine + special），族级复核器与样本面板重放共用它。
   * 族内规则的差异必须保留：aw 是「先取最大十分之一摄氏度 → 换算 → 半值向上取整」；ts / wu 是「逐条观测先取整 → 再取最大」。两者的差别在边界值上会翻档。

2. **包内暂不放这个族。** 理由：(i) 快照体积未定（1762 事件 / 19,368 腿，明文 18 MB，已 gzip 为 2.2 MB）；(ii) 读法与真值口径在本轮还在改（观测集合按族区分就是刚定案的），冻结过早会把未定口径写进包内；(iii) 沿用既有决策（票 02）：**新族数字不进 `data/processed/`、不进 checksums 清单，直到论文采用其数字**。包内族模块与快照范围由票 21 决定，仍开放。

3. **真值侧留在研究侧。** 理由：IEM 拉取需要 429 退避与本地缓存（`research/_cache/iem_family_rt3/` 与 `..._rt34/`，按口径版本分目录），页面解析（WU）与 METAR 归档都依赖外部服务状态；包内模块沿用 `precip_family --truth` 的形态，只接受外部真值表，真值获取脚本留在 `research/raw/`。

4. **两档读法（`day_open` / `end_date`）已实现并都报；第三档「次日首条观测发布后」不作为读法实现，而是作为结算时刻参照。** 理由：日高温族的结算发生在**次日**（合同：次日首条观测发布或次日 23:59 ET 孰早），因此 `end_date`（观测日中午 12:00Z）**不含结算印价**——这与路径 A 的月降水族不同（那里 endDate 已被结算印价污染）。所以不需要第三档；真正需要警惕的是「次日首条观测发布后」那个时刻，它属于结算回声，只能作回声上限报告，与主案例读数窗口的三档约定（§16）一致。

5. **建议：正文容纳扩展案例时选路径 J，路径 C 作为方法可迁移证据保留。** 理由：路径 J 的面板规模大两个数量级（1762 事件 vs 地震 28 阶梯），族级结算复现 210/210（vs 26/26），且是唯一在结构上闭合的服务侧乘接（§22；路径 A 的服务流现值已按终止条件结案）。路径 C 的独特价值在别处：它是**唯一有事件前自洽读法**的灾害族（窗口前 3 天 18/23 自洽），因此它是「市场通道何时有信息」的对照点，不该被当作第二个扩展案例丢掉。**这一条是建议而非决定**——正文结构取舍属人工决断，且在论文尚未采用这些数字之前，两族都不进正文（票 13/14/18 同此状态）。

## Follow-up（2026-12-03，ts 窗口价格级重放已闭合）

此前 ts 族只有结算级比对（`heat_daily_family_truth/window_0915_0921`），没有价格级重放；本条遗留已闭合：用与 wu/aw 相同的 `research/raw/heat_daily_sample_replay.py` 跑了 `--start 2026-09-15 --end 2026-09-21`，产物落在 `research/raw/heat_daily_sample/window_0915_0921/`（summary.json / events.csv / probs.csv / truth_table.csv / climatology_table.csv）。实际数字：70 事件 / 770 腿全部有价（0 失败）、truth 70/70 且全部落在赢家档、两种读法 coherent 70/70；`day_open`：price_sum 1.0368857142857142、market Brier 0.6493028529804891、气候学 1.0981339365015048、胜 59/70；`end_date`：price_sum 1.034、market Brier 0.6455995121831101、胜 59/70。成交额 3,994,763.407202，与结算审计一致。`scripts/verify_family_alignment.py` 已把 `("ts", "heat_daily_sample/window_0915_0921/summary.json")` 接入 `SAMPLE_REPLAYS`，三窗口均有价格级重放。
已知残留（待裁决，不在本票内处理）：ts 族的 mean_climatology_brier 与包内 `data/processed/temp_daily_family_summary.json` 差 ~1.1e-7（1.0981339365015048 vs 1.0981340511002715），根因是 `research/raw/heat_daily_family_tables.py` 在九月回填 `climatology_table.csv` 时对概率做了 `round(p, 6)`，而重放是全精度；wu/aw 两族行直接来自重放故逐位一致。其余 ts 字段与包内逐位一致。

## Follow-up（2026-12-03 终态，裁决 (a) 已执行）

协调者裁决：两处 1.1e-7 的 ts 气候学差异按研究侧 9 月回填的精度伪影处理，修法是让两侧表示一致（去掉 `research/raw/heat_daily_family_tables.py:190` 的 `round(p, 6)`），而不是在 verify 里放容差。已执行：重生成 `climatology_table.csv`（git diff 确认只有 62 个 ts 行变化、最大概率差 4.5e-7、非 ts 行逐字节不变）；用新表重跑 `data/processed/temp_daily_family_{scores.csv,summary.json}`（只有 ts 行的 4 个 climatology 列变化），ts 族 `mean_climatology_brier` / `mean_climatology_truth_brier` 两种读法均为 **1.0981339365015048**；总体读法的 mean_climatology 同步微移至 1.1157475714805467（day_open）/ 1.1169036108279924（end_date）；`CHECKSUMS.sha256` 已重写并 `--check` 93/93 过；`verify_family_alignment.py` **135 项全 OK、0 SKIP**；`check_all.py` 5/5、`regress --check` 58/58、`export.check` ERROR=0 WARN=0。paper/draft.md 与研究文档均未引用旧值（已 grep）。
