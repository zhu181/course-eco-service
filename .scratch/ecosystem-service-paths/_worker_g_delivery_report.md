# Worker G 交付报告：路线二（票 15 + 16 + 17）

日期：2026-12-01　仓库：`D:/sources/course-eco-service`（main d0b67ae 基点）
工作方式：直接在主工作目录改，未 `git add` / `git commit`，改动留工作区。

---

## 1. 嵌套单调性闸门（票 15 第 2 问）

**位置**：`src/course_eco_service/pipeline/coherence.py`（+116 行，`Coherence` 与 `coherence_from_sum` 未改动）。

新增内容：
- `DEFAULT_NESTED_TOLERANCE = 0.0`、`NESTED_SENSITIVITY_THRESHOLDS = (0.0, 0.01, 0.05)`；
- `@dataclass NestedCoherence`（labels / p_by / increments / min_increment / max_p_by / coherent / tolerance / n_legs / violations / note + `as_row()`）；
- `nested_coherence(p_by, tolerance=0.0, *, labels=None, note="")`：三条判据——① 值域 `[0−tol, 1+tol]`；② 沿截止日期**非降**（违反串 `staircase:<晚>-<早>=<差>`）；③ 增量序列（首个 0.0 起）。腿间可加性在嵌套阶梯上是单调性的直接推论，不另设判据；
- `nested_sensitivity(p_by, thresholds=NESTED_SENSITIVITY_THRESHOLDS)`。

**容差依据**（已写入 docstring 与研究报告 §26.1）：
1. **可复现已发布数字**：严格 0.0 精确复现 9/16；0.01 → 4/16；0.05 → 1/16。用宽松容差作主口径就无法复现已发布的 9/16。
2. **结构原因**：腿是各自独立的二元市场，每天一次成交打印；tick 噪声 0.001–0.01 只能解释微抖，解释不了 Columbus d2 的 −0.310 结构性缺口（该缺口在三个括号下都违反）。
3. **语义不同不可继承**：划分闸 `DEFAULT_TOLERANCE = 0.15` 针对「和 ≈ 1」的加总噪声；嵌套闸针对方向性矛盾，两者不是同一类误差。

**研究侧复算**：`research/raw/aqi_nested_gate_replay.py` → `research/raw/aqi_nested_gate_replay/summary.json`。从 CLOB 重拉 16 腿价格历史，三档容差违反数 **9 / 4 / 1**，与缓存 `aqi_market_timing/legs.csv` 交叉核对 **mismatches = 0**，违反清单逐条一致（NYC d4、NYC settle、Chicago d3、Chicago settle、Columbus d2、Columbus d4、Columbus settle、Philadelphia d3、Philadelphia d4）。

**降雪事件 2 的 31 腿结构检查**：见第 4 节（15/17 城自洽，2 城违反）。

---

## 2. 路径 G 接口对照与毛值（票 15 第 3 问 + 票 16）

脚本 `research/raw/aqi_gross_value.py` → 产物 `research/raw/aqi_gross_value/summary.json`。

**暴露日段复算**（AirNow `daily_data_v2.dat`，缓存 git-ignored `research/_cache/aqi_daily/`）：取含峰值日的连续段。

| 城市 | 复算暴露日 | 天数 | 峰值 AQI | 与 §17.2 |
|---|---|---|---|---|
| NYC | 07-15 … 07-18 | 4 | 189 | 一致 |
| Chicago | 07-16 … 07-20 | 5 | 511 | **天数不一致（§17.2 记 6）** |
| Columbus | 07-16 … 07-17 | 2 | 266 | 一致 |
| Philadelphia | 07-15 … 07-18 | 4 | 244 | 一致 |

Chicago 的 07-21 是合约结算日（AQI 首次 < 100），故 5 天与结算逻辑自洽；§17.2 的 6 天计数存疑。**未改正文**（发布数字红线），已记入研究报告 §26.7 遗留。

**单位值版本与年份**（全部记来源）：
- 剂量反应：Krewski et al. (2009) ACS 全因死亡，RR = 1.06 / 10 µg/m³（EPA BenMAP-Box 中心 CRF），β = ln(1.06)/10；
- 反事实浓度 5 µg/m³（WHO 2021 年均指导值，显式假设）；
- AQI→浓度：EPA 2024 年 3 月修订版 PM2.5-24hr 断点表，段内线性插值，AQI > 500 按顶段斜率外推；
- VSL 8,705,114（2015 USD，EPA 2024 Table 22，同路径 J）；
- 基准死亡率 9.2/1000/年（WDI SP.DYN.CDRT.IN 2023，同路径 J）；
- 人口（都市圈，Wikidata P1082 最大口径）：NYC 19,940,274、Chicago 10,055,638、**Columbus 2,138,926（Q5149985，本轮新取）**、**Philadelphia 6,245,051（Q1925894，本轮新取）**。
- EPA benefit-per-ton：**只引标题**（Technical Support Document "Estimating the Benefit per Ton of Reducing PM2.5 and Ozone Precursors from 21 Sectors"）作避损对照，未解析分部门网格、未采用数值。

**毛值结果**：

| 城市 | 暴露天数 | 峰值 AQI | 超额死亡 | 毛值（USD） |
|---|---|---|---|---|
| NYC | 4 | 189 | 1,128.882 | 9,827,045,678.81 |
| Chicago | 5 | 511 | 5,331.823 | 46,414,125,160.84 |
| Columbus | 2 | 266 | 150.632 | 1,311,272,565.22 |
| Philadelphia | 4 | 244 | 681.762 | 5,934,814,783.65 |
| **合计** | | | | **63,487,258,188.52** |

**代理偏差方向**：区域最大 AQI ≥ 人口加权暴露 ⇒ 高估 ⇒ **毛值是上界**（方向声明，不检验）。
**额外警告**：Krewski CRF 校准域约 5–30 µg/m³，Chicago 烟雾日约 505 µg/m³ ⇒ 毛值是结构性上界，**不是可用服务流估计**。
**边界**：与路径 A 同型终止条件——只报毛值 + 结构性上限，不报服务流现值。

**±3 天锚点敏感性**（票 15 遗留）：条件类比池在 7/14、7/17（基线）、7/20 下为 NYC 0/0/1、Chicago 1/0/0、Columbus 0/1/0、Philadelphia 0/0/1 → 放宽锚点仍近乎为零，「无可用基准」不是锚点宽度的伪影。

**AirNow 不进 `data/raw/`**：非 CLOB 数据，冻结快照体系无对应类型；留 `research/_cache/aqi_daily/`（git-ignored），理由写入研究报告 §26.2。

---

## 3. 论文小节 diff 摘要

`paper/draft.md`：**仅新增 12 行**，插入在 §4.6.2 末段之后、`## 5. 讨论` 之前，标题 `### 4.6.3 三种乘接形式与接口可测性：一个失败样板`。`git diff --stat` 显示 `paper/draft.md | 12 +++`，全部为新增，无删改。

内容：
1. 三种乘接形式逐条：路径 A 标量毛值（US$350,578，毛值后终止）；路径 J 贴现流（唯一闭合，只引 §4.6.1 不引新数字）；路径 G 贴现流失败样板（接口最干净 + 三个输入全缺：无事件前读法、9/16 嵌套违反、类比池 0/0/0/1）。
2. 路径 I 一句话负技能对照：闸门通过**不蕴含**信息量，Brier 0.9427 差于气候学 0.8600，明写「单事件、描述性口径，不做显著性检验」，**无 p 值**。
3. 判别式收束句：乘接能否闭合取决于服务量的时间结构；市场腿能否接入取决于三个条件——缺一个就不能声称市场有信息。

**红线核对**：§4.6.1 / §4.6.2 / 摘要 / §5.2 / §6 一字未动；已发布数字（0.295878 / 0.661906 / 30-of-30 / 1.946929 / 99.2% / 族级数字）未触碰；无「市场校准良好 / 有技能」类断言。

`paper/wording-check.md` 追加「七、路线二新增 §4.6.3 措辞自查」共 5 条（G 段数字一致性与无校准断言、I 句无 p 值、A 数字逐位不动、判别式句是否定式边界、未动相邻小节），附 `grep` 复核命令。

---

## 4. 事件 2 复现脚本状态

`research/raw/snow_event2_replay.py` → `research/raw/snow_event2_replay/summary.json` + `histories.json`。**跑通**。

- 合同口径：城市 × 截止日二元腿，「any snowfall, including trace」，NWS 气候日，窗口自市场创建起算；ACIS `elems=snow`，trace 记 `"T"`。
- 实际取数：**31/31 腿解析成功**，17 城（Boston、Buffalo、Chicago、Cincinnati、Dallas、Denver、Detroit、Indianapolis、Kansas City、Minneapolis、Nashville、NYC、Philadelphia、Pittsburgh、SLC、St. Louis、Washington）。
- **嵌套闸（容差 0.0）**：15/17 城自洽；**2 城违反**——Boston `P(≤11/30)=0.55 < P(≤11/15)=0.795`（−0.2450）、Buffalo `P(≤11/30)=0.6165 < P(≤11/15)=0.73`（−0.1135）。两组价格均为 2026-11-14 的成交打印，**不是陈旧读数**，且两个违反在 0.0/0.01/0.05 三个括号下都成立。
- **价格闸**：0 失败（全部 YES 价格 ∈ [0,1]）。
- **划分闸**：不适用（同截止日的各腿是不同城市，概率和不以 1 为界）——已在产物里写明。
- **trace 可复现性**：合同把 trace 算降雪，trace 定义上不可测（< 0.1 in），脚本与产物显式标注「trace 日上可复现性有限」。
- **真值验收**：**TODO，限 2026-12-04 结算后**（脚本内 `truth_acceptance_todo` 字段 + 模块 docstring 双重标注）。
- **出入记录**：任务书称窗口从「市场创建 2026-11-21」起算，Gamma `creationDate` 实测 **2026-09-02T20:31:03Z**。脚本用 Gamma 值并在产物 `discrepancy_note` 中记录，留人审。

---

## 5. 事件 3 可行性结论：不可行

`$5,046.78` 的季节累计降雪合约需要「NWS CLI `SINCE JUL 1` OBSERVED / NORMAL」文本档案覆盖 2016–2025。两条路由实测：

1. **forecast.weather.gov product 端点**（`product.php?product=CLI&version=N`）：只保留最近约 50 期，`version` 1–50 可取（NYC/OKX version=50 → 2026-11-06），**51+ 直接 HTTP 400** → 深度约 3 周，对 2016–2025 完全不够。
2. **IEM AFOS 档案**（`mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py?pil=CLI<站点>&fmt=text&sdate=…&edate=…`）：CLI 文本确实含机读的 `SNOWFALL (IN)` 段（`SINCE JUL 1` 行给 OBSERVED / NORMAL / DEPARTURE），但**覆盖残缺**：五城六个样本窗口（2017-01、2019-02、2021-01、2023-01、2024-12、2025-01）命中 NYC 2/6、Chicago 1/6、Philadelphia 3/6、SLC 3/6、Minneapolis 0/6；`CLINYC` 最早命中约 2026-09。逐年扫描理论上可行但不能保证连续，重建出的是缺洞序列，不能作对照基准。

**结论**：不建 `research/raw/snow_season_normal.py`，理由写入研究报告 §26.5，**论文不动**。（另：ACIS 日雪深累加 / 月正常值与合同「NWS CLI SINCE JUL 1」口径不同型，不改口径原则下不可用。）

---

## 6. 记录与状态更新

- `research/ecosystem-service-contract-paths.md` 新增 **§26**（7 个小节：闸门定义与容差、G 接口对照与毛值、I 对照、事件 2 状态、事件 3 不可行、正文改动与红线核对、遗留）。
- 票 15 / 16 / 17 状态 → **resolved**（含 Implementation 段与遗留）。票 17 的 Answer 1「负技能对照留 research 不进正文」已被用户本轮裁决**显式取代**（可入正文，单事件、描述性、禁 p 值），在票内写明。
- `GLOSSARY.md`：`Nested monotonicity gate` 已存在（未改），新增 `Dose-response unit value` 与 `Regional-maximum exposure proxy` 两条（本轮引入的术语）。
- `paper/wording-check.md`：见第 3 节。

---

## 7. check 结果

| 检查 | 结果 |
|---|---|
| `python scripts/check_all.py`（改动后） | **OK: 4 checks passed**（manifest、frozen main case、package vs research、convention registry；内部 120 项比对一致、1 项 SKIP） |
| `PYTHONPATH=src python -m course_eco_service.export.check` | **ERROR=0 WARN=0 INFO=13** → `paper/submission-check.md` |
| `aqi_nested_gate_replay.py` 复算 | 9/4/1 违反，与缓存对照 mismatches=0 |
| `snow_event2_replay.py` | 31/31 腿，15/17 城嵌套自洽，价格闸 0 失败 |
| `aqi_gross_value.py` | 四城毛值 + ±3 天锚点敏感性出数 |

**注意**：检查期间工作区还有**其他 worker 的未提交改动**（`src/course_eco_service/pipeline/collect.py` 已被修改，非本 worker 所为；`.scratch/.../_worker_e_*.md`、`_worker_f_*.md` 为他人文件；`paper/submission-check.md` 由 export.check 重新生成）。我只改了本票范围的文件：`paper/draft.md`、`paper/wording-check.md`、`GLOSSARY.md`、`research/ecosystem-service-contract-paths.md`、`src/course_eco_service/pipeline/coherence.py`、issues 15/16/17、`research/raw/` 下新增脚本与产物。未动 `collect.py`、`data/raw`、`data/processed`、`scripts/checksums.py`、`reproduce.py`。

---

## 8. 遗留问题

1. **事件 2 真值验收**：2026-12-04 结算后执行（脚本内 TODO）。当前只有结构检查：Boston / Buffalo 两城嵌套违反需在结算后判断是否为真实定价失败。
2. **§17.2 的 Chicago 暴露天数（6）与复算（5）不一致**：未改正文（发布数字红线），建议今次触及 §17 时复核；若确认应为 5，则 §17.2 表需一处更正。
3. **事件 2 的 `creationDate` 出入**（Gamma 2026-09-02 vs 任务书 2026-11-21）：已记录在产物，留人审。
4. **EPA benefit-per-ton 分部门数值网格**未解析：本轮只按票 16 裁决引标题作对照，若要逐吨数值须另起一轮（不阻塞裁决执行）。
5. **`coherence.py` 的嵌套闸暂无包内消费者**：降雪族按裁决留在 `research/`，闸门目前由研究侧脚本调用（`snow_event2_replay.py`、`aqi_nested_gate_replay.py`）。若未来降雪族入包，可直接复用，无需改闸门。
