# Worker M 交付报告：区域最大 AQI 代理的偏差量化

工作树 `D:/worktrees/course-eco-service/aqi-proxy-bias`，基线 `origin/main` = `1321608`
（按协调者要求先 `git fetch && git reset --hard origin/main`，工作树原为旧的 `a6c2147`；
未 commit / push，未触碰 `D:/sources/course-eco-service`）。

## 1. 做了什么

新增 `research/raw/aqi_proxy_bias/`：

* `replay.py` — 标准库 only，读登记快照 `data/raw/20261202T110108Z_airnow/` 与
  `research/raw/aqi_gross_value/summary.json`（暴露日与毛值只读、不重算），写出 `summary.json`；
* `summary.json` — 逐日逐城站点分布（PM2.5 主、OZONE-8HR 附）、两种权重、逐日/逐城/事件因子、
  映射后的毛值区间、口径与局限；
* `README.md` — 一句话回答什么、不能用来干什么。

另改：

* `research/ecosystem-service-contract-paths.md` 新增 **§29**（方向 → 量级；为什么仍不是新口径；
  证明它不改变路径 G 失败判定）。注意：仓内最后一节原为 §27，没有 §28；按任务指定用了 §29。
* `.scratch/ecosystem-service-paths/issues/15-aqi-family-nesting-and-pipeline.md` 文末追加
  「补充（2026-12-03）：遗留在人口加权偏差量化上的终态」。
* `.scratch/ecosystem-service-paths/map.md` 两处台账（Decisions-so-far 与「仍延后」）同步改为已量化/终态。
* `research/raw/aqi_gross_value/summary.json` 的 `proxy_bias` 字段**只追加指路句**，数值一字未动；
  同时改了生成器 `research/raw/aqi_gross_value.py` 的同一字符串，使重跑不会丢这句话。
  重跑生成器确认输出仍为 `TOTAL gross 63,487,258,188.52 USD`。
* `GLOSSARY.md` 的 “Regional-maximum exposure proxy” 词条把「not tested」更新为已量化并指路 §29。

**方法**：站点 = AQSID，坐标取字段 10/11，同站同日同污染物取最大 AQI；浓度用路径 G 自己的
EPA 2024 断点表折算（AQI>500 顶档外推，与毛值一致）；两种权重 = 站点等权平均 / 以监测网质心为核的
`1/(1+d_km)`（`1/d²` 只作敏感性）；因子 = 区域最大浓度 / 加权平均浓度；毛值按浓度**逐日**线性缩放后求和。
自检：15/15 城市日的站点最大 AQI 等于毛值用的区域最大 AQI（证明站点过滤没跑偏）。

## 2. 偏差因子

| 城市 | 暴露日 | 站点数/日 | 逐日 max/中位（浓度） | 事件因子·等权 | 事件因子·距离衰减 | AQI 口径·等权 |
|---|---|---|---|---|---|---|
| NYC | 07-15…07-18 | 9–10 | 1.13–1.29 | 1.238 | 1.270 | 1.106 |
| Chicago | 07-16…07-20 | 8 | 1.13–1.59 | 1.401 | 1.453 | 1.234 |
| Columbus | 07-16…07-17 | 4 | 1.20–1.34 | 1.197 | 1.104 | 1.162 |
| Philadelphia | 07-15…07-18 | 6 | 1.22–1.39 | 1.278 | 1.256 | 1.139 |

逐日浓度因子 1.09–1.59；城市事件因子 **1.10–1.45**；事件级（15 个城市日，浓度-日求和）
**1.309（等权）/ 1.311（距离衰减）**，AQI 口径仅 1.17。

## 3. 毛值量级映射（区间估计，不是新口径）

| 城市 | 已发布毛值 | 等权映射 | 距离衰减映射 |
|---|---|---|---|
| NYC | 9,827,045,678.81 | 7,892,264,175.01 | 7,682,052,640.47 |
| Chicago | 46,414,125,160.84 | 31,005,207,994.63 | 29,989,299,231.89 |
| Columbus | 1,311,272,565.22 | 1,102,641,729.24 | 1,192,853,796.43 |
| Philadelphia | 5,934,814,783.65 | 4,631,336,512.14 | 4,712,175,448.93 |
| 合计 | **63,487,258,188.52** | **44,631,450,411.02** | **43,576,381,117.72** |

即约 **0.69 倍 / 4.36–4.46 十亿美元**。用事件级合并因子粗算（总量 ÷ 因子）得 48.43–48.50 十亿
（0.76 倍），差异来自「逐日缩放再求和」vs「总量除以合并因子」对高值日的处理；两者同量级。
线性缩放本身保守：CRF 对 ΔC 是凸的，逐日照浓度重算会更低——所以不应把 43.6–44.6 十亿读成下限。

## 4. 方法局限 / 为什么不能当新口径

1. 无人口栅格、无站点服务人口权重；「距离衰减」的核是**监测网质心**，不是人口中心
   （`aqi_gross_value/summary.json` 没有记录都市圈人口中心坐标）。
2. 无站点代表面积、室内/室外渗透率、年龄结构与暴露时长 → 加权平均浓度是「浓度对站点平均」，
   不是「浓度对人平均」。
3. 一次事件、四城、15 个城市日；按 §9 只作描述性对照，不报 p 值，不能当跨事件稳定换算系数。
4. Chicago 07-16（AQI 511、浓度 514.2、站点中位 359）单日主导事件因子；去掉它因子会明显下降。
5. AQI 口径会低估偏差（分段断点），结论必须用浓度口径。
6. 区域最大 AQI 仍是合约结算量；本工作未改任何已发布数字、任何结算日、任何毛值。

## 5. 未解决 / 需要知道的

* **任务书里的暴露日与 `summary.json` 不一致**：任务书写 NYC 07-16…20、Chicago 07-16…20、
  Columbus 07-17…18、Philadelphia 07-16…19；`summary.json`（与 §17.2、票 15 一致）记录的是
  NYC 07-15…18、Chicago 07-16…20、Columbus 07-16…17、Philadelphia 07-15…18。按任务
  「以 summary.json 记录的暴露天为准」执行，未使用任务书括号里的日期。若任务书日期另有来源，
  需要人来裁决（本工作不受影响的地方：站点分布与因子都按结算暴露日算）。
* 任务指定新增 §29，但仓内没有 §28（最后一节为 §27）。若另一工作树同时写 §28，合并时注意编号；
  若 §28 不会出现，可改号为 §28。
* Philadelphia 的已发布城市毛值 5,934,814,783.65 与其逐日四舍五入值之和 5,934,814,783.64 差 1 分；
  事件总额用已发布总额，`summary.json` 里两个数都记了并写明来源。
* 若要继续加强这一结论，需要的是**人口栅格 + 站点服务人口权重**（新数据源），不是再算一遍同一快照；
  在拿到它们之前，43.6–44.6 十亿只能作为「毛值上界的量级」引用。

## 6. 验证（实际输出尾行）

```
$ uv run python research/raw/aqi_proxy_bias/replay.py   # 跑两遍，sha256 相同
event factor equal 1.309  dist 1.311
event gross 63,487,258,188.52 -> band 43,576,381,117.72 … 44,631,450,411.02
41134630d79bdd5b6e2289430c3103b98141edd4c4ff137300a0fb7fa2f4bc44  research/raw/aqi_proxy_bias/summary.json
41134630d79bdd5b6e2289430c3103b98141edd4c4ff137300a0fb7fa2f4bc44  research/raw/aqi_proxy_bias/summary.json

$ uv run python scripts/check_all.py
OK: 4 checks passed

$ uv run python scripts/checksums.py --check
[checksums] OK: 93 files match the manifest

$ uv run python scripts/regress.py --check
[regress] OK: 58/58 artefacts match the baseline
```
