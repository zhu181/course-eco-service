# 灾害族要不要进 `src/course_eco_service/pipeline/`（前置决策）

Type: grilling
Status: resolved

## Question

`map.md` 的 Decisions still open 第一条：地震周计数族与城市月降水族，最终是**并入 `src/course_eco_service/pipeline/` 成为正式采集器/估计器**，还是**留在 `research/` 作一次性分析**？这个决定牵动票 01、03、10。

具体要回答：

1. **入管线的门槛是什么**。现有 `pipeline/` 的模块（`collect.py` / `buckets.py` / `implied.py` / `implied_counts.py`）都服务于温度主案例，且主案例的产物已冻结在 `data/processed/*_summary.json`，被 `export/check.py` 和 `scripts/checksums.py` 约束。灾害族如果入管线，是走**同一套估计器**（`implied.py` 的乘性归一化 + Brier + 气候学基线）加一个**族适配层**，还是各自实现？后者会复制两份「最后成交价 → 概率分布」的逻辑，而本轮恰恰证明了这段逻辑最容易出错（干旱族的陈旧成交拼图）。
2. **价格自洽闸门放在哪一层**。它是估计器的一部分（不通过就不产出分数），还是评估层的一部分（照样产出、但标为不可评分）？本轮两种都实现了：`drought_market_scoring.py` 走「不通过不产出分数」，`precip_city_panel.py` 走「照样产出 + `is_partition`/`overround` 标记」。要定一个。
3. **产物落点**。`data/processed/` 受校验脚本约束、且论文数字从那里读；灾害族的数字（本轮 46/26/36/28 这些）目前都在 `research/raw/`。灾害族若入主线，它们的数字是否进 `data/processed/`？若进，`scripts/checksums.py` 的清单要扩，且 `export/check.py` 的数字—产物一致性检查要加规则；若不进，论文里怎么保证「正文数字可回溯到产物」。
4. **冻结边界**。已冻结的主案例数字不能改；但灾害族要进论文正文时，会不会反过来要求修改估计器接口？如果会，改动如何不污染主案例的复现路径（`reproduce.py` 的 `run_step` 串联）。
5. **负样本的处置**。干旱族（真值 36/36 可复现、价格 3/36 自洽）是最好的对照案例。它应该进管线作为「闸门会拒绝什么」的证据，还是只留在 `research/`？

## Notes

* 本轮两个脚本的做法不一致，需要在决策里收敛：`drought_market_scoring.py` 把 coherence gate 作为**准入**（不通过不产出分数，可评分事件只有 2 个）；`precip_city_panel.py` 把 overround / 分区检查作为**标记**（照常产出 45 个可评分阶梯，其中 30 个有气候学基线）。
* 现有 `pipeline/implied.py` 与 `pipeline/implied_counts.py` 已经把「最后成交价 → 乘性归一化 → 档位打分 → Brier / log score → 气候学基线」写了两遍（连续型与计数型各一份），第三、第四族进来会变四份。
* `implied.py` 里 `outcome_price_yes` 已处理「Gamma `outcomePrices` 是 JSON 字符串」这个坑；`implied_counts.py` 复用同一套 `bucket_index` / `climatology` 思路。
* 已实测的事实（不需重做）：地震 26 个已结算阶梯中 24 个价格自洽、真值 21/26 一致（5 个冲突全由 USGS 目录事后修订解释）；城市降水 46 个已结算中 35 个自洽、真值 24 命中 6 冲突（Seattle 口径替代）与 2 城 unresolved；干旱 36 个中 3 个自洽、真值 36/36 一致。

## Answer

决策（2026-11-26）：**灾害族进管线，但只进「市场侧」；真值侧暂留 research/；估计器只有一份；闸门在估计器层；新族的数字暂不进论文正文。**

1. **入管线的门槛**：族适配层 + 同一套估计器核心（`pipeline/implied.py` 的 `last_price_before` / `bucket_index` / `multiclass_brier` / `log_score` / `outcome_price_yes`）。新模块 `pipeline/precip_family.py` 与 `pipeline/earthquake_family.py` 只做**适配**（标题解析、档位解析、日历月与 ET 窗口口径、多读法截止时刻）；「最后成交价 → 乘性归一化 → 打分」不再复制第三、第四份。

2. **闸门在估计器层**：新增 `pipeline/coherence.py` 是**唯一定义**（`DEFAULT_TOLERANCE = 0.15`、`SENSITIVITY_THRESHOLDS = (0.05, 0.15, 0.30)`、`coherence()` / `coherence_from_sum()` / `admits()` / `sensitivity()` / `family_summary()`）。不通过闸门的合约**不产出分数**，但仍留在诊断表里（`coherent=False`）。`research/raw/price_coherence.py` 已改为 re-export 包内实现，研究层与论文层不可能漂移。此前两个脚本的两种做法（干旱「不通过不产出分数」vs 降水「照样产出 + 标记」）在此收敛为一种。

3. **产物落点**：新族写 `data/processed/precip_family_scores.csv` / `earthquake_family_scores.csv` 与同名 `_summary.json`，但**本次不扩 `scripts/checksums.py` 的清单、不加 `export/check.py` 规则** —— 前置条件是「冻结快照入库并被论文采用」。当前论文数字仍全部来自温度主案例的 11 个 `_summary.json`，未被触碰。

4. **冻结边界**：主案例路径零改动（`parse_bucket`、`implied.py`、`panel.py`、`export/check.py`、`scripts/checksums.py` 均未改）。`reproduce.py` 只增加两个**默认关闭**的开关 `--with-precip-family` / `--with-earthquake-family`，不进入默认串联。

5. **负样本的处置**：干旱族留在 `research/`，但闸门本身进管线 —— 它因此成为「闸门会拒绝什么」的可引用证据（36 个事件只有 3 个自洽），且用的是包内同一份实现。

**代价与未做**：真值侧（ACIS / Met Office / USGS / USDM 的取数与重建）仍是网络绑定、逐族不同的代码，暂留 `research/raw/`；包内模块以 `--truth` CSV 接受外部真值表。若论文以后采用新族的数字，需再开一票把真值侧搬进包内并补校验规则。
