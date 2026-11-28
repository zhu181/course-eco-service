# 温度排名族（路径 H）是否进管线，以及序数化能否作为跨族稳健性证据

Type: task
Status: resolved
Decided: 不进包内族模块，出口是上游稳健性证据（问法不变性）；底档标签坑记在 research/，不进包内。

## Question

第二轮服务族扫描里唯一能接上主案例的族是温度排名族（§15）：42 个事件、$30,099,798.92 成交，事件类型分 `month_ordinal`（15）、`month_binary`（19）、`month_rank_binary`（2）、`year_ordinal`（1）、`year_rank_binary`（3）、`year_threshold`（1）、`any_month_binary`（1）。真值用仓库已有的 `data/reference/GLB.Ts+dSST.txt`（GISTEMP）+ `data/first_release/gistemp_first_release.csv`，结算可复现 40/40，价格自洽 42/42。需要决断：

1. **要不要进包内族模块**（`src/course_eco_service/pipeline/temp_rank_family.py`），像降水族与地震族那样产出 `data/processed/temp_rank_family_scores.csv` 与 `_summary.json`？如果不进，理由是什么（例如「与主案例同变量，不构成独立证据」）？
2. **序数族的估计器口径**：实测 `month_ordinal` 在平台上**不是多档 negRisk 事件，而是若干独立二元市场**（每个名次档一个 Yes/No，标 `negRisk=false`）→ 分布要由各档 Yes 价组成，闸门用划分检验 |Σp−1| ≤ 0.15。包内现在的估计器是按「事件级多腿价格向量」写的（降水、地震都是），序数族要不要新写一类（**由多个独立二元拼出的划分**），还是复用 `coherence` 并把腿级价格改成档级 Yes 价？
3. **真值的 as-of 语义**（与票 12 同源）：名次真值按「同历月对前序年份排名」算，但**结算语义要求只用结算时点已存在的年份**；GISTEMP 的现行 vintage 会事后修订（`data/first_release/` 已有 6 个 vintage 冲突月的记录）→ 排名真值要不要带 as-of（用首发值还是现行值），以及要不要像 ADR-0001 那样区分「结算落档」与「现行目录」？
4. **读法**：这一族的两种读法次序在子族之间是反的（`month_ordinal` settle 0.0774 < release 0.1079，因为合约在发布后才结束；`month_binary` settle 0.0636 > release 0.0304，因为合约在发布前就截止）。若入包，估计器要不要按「合约截止相对发布时刻」自动选择读法？
5. **要不要进论文正文**：它不提供任何新的生态服务通道（真值与服务侧都与主案例重合），价值是**上游稳健性**：区间问法与序数问法是否指向同一档、价格是否与问法无关。若进正文，按 §9 的样本量口径它属于「同一变量的重复测量」，不进 p 值检验，但可作为「问法不变性」的一句话证据。

## Notes

* 本票与票 02（灾害族入管线边界）的关系：票 02 的边界是「只进市场侧、真值侧暂留 `research/`、新族数字不进论文正文」。本族如果入包，需要决定它算不算「新族」——它与主案例同变量，可能会被要求走主案例的校验规则（票 12 的触发条件）。
* 底档标签坑：部分事件底档 `groupItemTitle` 只有 `Lower`（如 2025-10、2025-09），按标签取类会失败并把整事件当二元（price_sum = 4.0）。任何实现都要先处理这个标签形态。
* 与主案例读数窗口（票 14）的关系：序数族的 `settle` 读法会含结算回声，这正是票 14 要固化的读法约定的直接证据来源之一。

## Answer

**不进包内族模块**：`pipeline/temp_rank_family.py` 不建，`data/processed/temp_rank_family_*` 不建。本族的出口是**上游稳健性证据**——区间问法与序数问法是否指向同一档、价格是否与问法无关（一句「问法不变性」证据）；它不构成独立证据，不报 p 值（§9 样本量纪律）。

底档标签坑（部分事件底档 `groupItemTitle` 只有 `Lower`，按标签取类会失败并把整事件当二元，price_sum = 4.0）作为**已知实现陷阱**记录在 `research/`，不进包内。

**PR #2 冻结**：本轮结束后不再向 PR #2 加新路径；路线一/二/三各自独立 PR，路径 J 的包内落地另开 PR #3。 本票不产生任何包内文件。
