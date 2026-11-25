# 灾害族要不要进 `src/course_eco_service/pipeline/`（前置决策）

Type: grilling
Status: open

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

（待填）
