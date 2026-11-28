# GISTEMP 发布时刻代理偏差量化（`first_release_snapshot` ≠ 官方发布时刻）

**关联决策**：`.scratch/ecosystem-service-paths/round-2026-11-28-decisions.md` 票 14（主案例读数窗口）。
**关联代码**：`src/course_eco_service/pipeline/reading_convention.py`（读法枚举、`window_offset_days`）、`src/course_eco_service/pipeline/implied.py`（主案例产物新增字段）。
**量化脚本**：
- `research/raw/gistemp_release_proxy_bias.py` → `research/raw/gistemp_release_proxy_bias.csv`，stdout 见 `research/raw/gistemp_release_proxy_bias_output.txt`；
- `research/raw/gistemp_release_trade_window_check.py` → `research/raw/gistemp_release_trade_window.csv`，stdout 见 `research/raw/gistemp_release_trade_window_output.txt`。

---

## 1. 问题

主案例的读数窗口声明是「合约 `endDate` 落在 GISTEMP 该月值的发布时刻**之前**，因此截止时刻读到的价格不含结算回声」。这个声明里的「发布时刻」在包内是一个**代理**：`first_release_snapshot` —— 该值**第一次出现在本仓库 GISTEMP 快照里**的时刻。它不是官方发布时刻。

代理偏晚 ⇒ 「`endDate` 在发布前」这一判定更容易成立 ⇒ 声明覆盖的月份比真实日历覆盖的更多。本文的任务就是把这个偏差的**量级与方向**钉死，并给出它在读价层面的后果，使论文可以把它当成有边界的近似来引用，而不是当成事实。

## 2. 资产与可得性（先说清楚「官方日期不可得」）

| 资产 | 内容 |
| --- | --- |
| `data/first_release/gistemp_first_release.csv` | 逐月的首发快照信息：`month`、`month_key`、`first_release_snapshot`（`YYYYMMDDHHMMSS`，UTC）、`n_snapshots_carrying`、`revision_series`（后续快照的 **HHMMSS 时刻**，无日期）等 |
| `data/reference/GLB.Ts+dSST.txt` | GISTEMP 月值本体（离线可用），发布时刻不在其中 |
| `data/raw/20261113T100627Z/`（`events.json`、`histories.json`） | 冻结快照：合约 `endDate` 与成交历史 |
| `research/raw/main_case_reading_sensitivity/` | 已实测的读法敏感性结果（本文用它交叉核对） |

**官方发布日期列不存在，且不可得。** `gistemp_first_release.csv` 只有快照首现时刻，没有 GISS 官方发布日；`revision_series` 只记 `HHMMSS` 时刻、不带日期，无法反推发布日；仓库也没有提交完整的抓取清单（因此无法用「前一次未携带该值的抓取」给出发布时刻的下界）。

**替代办法（有声明的近似，不是事实）**：GISTEMP 月度更新按**常规发布日规则**在**次月 8 日 00:00 UTC** 发布。下文所有「规则」数字都由这条规则生成，文中一律称之为**常规发布日规则 / 名义发布日**，不声称它等于官方发布时刻。

- 覆盖：30 个主案例月份中 **28 个月有代理**（2026-09、2026-10 尚无首现快照）。
- 代理是官方发布时刻的**上界**（值在官方发布之后才可能被抓到），因此代理偏晚的方向是确定的：代理时刻 ≥ 真实发布时刻。

## 3. 方法

`research/raw/gistemp_release_proxy_bias.py` 对 28 个有代理的月份逐月计算：

- `proxy`：首现快照时刻（包内代理）；
- `rule`：常规发布日规则给出的名义发布时刻（次月 8 日 00:00 UTC）；
- `proxy − rule`：代理滞后量（正 = 代理偏晚）；
- `end − proxy` / `end − rule`：合约 `endDate` 相对两种「发布时刻」的位置（负 = 在发布之前）；
- 归档密度诊断：抓取节奏 `365 / n_snapshots_carrying`（粗略估计）作为抓取滞后的上界，给出每月的 `echo_state`。

`research/raw/gistemp_release_trade_window_check.py` 另做一项**与发布日无关**的检查：主案例读到的价格是「`endDate` 之前最后一笔成交」，本脚本取出该成交的时刻，与代理比较。

调用方式（离线，无需网络）：

```sh
uv run python research/raw/gistemp_release_proxy_bias.py
uv run python research/raw/gistemp_release_trade_window_check.py --snapshot data/raw/20261113T100627Z
```

## 4. 结果

### 4.1 代理滞后于常规发布日的量级

`proxy − rule`（天，n = 28）：

| 统计量 | 值 |
| --- | --- |
| 最小 | **0.95** 天 |
| 中位 | **8.95** 天 |
| 均值 | 13.73 天 |
| 最大 | **57.50** 天 |
| 代理晚于规则 | **28 / 28** 个月（无一个月代理早于规则） |
| 差 > 7 天 | **17** 个月 |
| 差 > 14 天 | **10** 个月 |

**代理在全部 28 个月都晚于常规发布日**，中位滞后约 9 天，17 个月超过一周。

### 4.2 尾部来自归档覆盖缺口，不是发布延迟

`gistemp_first_release.csv` 的 `n_snapshots_carrying` 显示：**2026-07 与 2026-08 各只有 1 个携带该值的快照**（都是 2026-10-04 抓到的），即归档在这两个月的发布窗口内根本没有抓到文件。其代理滞后分别达到 **57.50 天**与 **26.50 天**，也正是 4.1 节最大值的来源。**剔除这两个归档缺口月后，代理滞后的中位为 8.72 天、最大为 40.00 天**（2025-09），即**极端滞后主要由归档覆盖稀疏造成，而不是 GISS 发布被推迟**。

### 4.3 合约截止日相对两种「发布时刻」

- `end − proxy`（天，n = 28）：最小 **−64.34**、中位 **−13.16**、均值 −16.91、最大 **+4.87**。
  - 中位 **−12.36 天**（28 个值排序后的第 15 个）是 `research/raw/main_case_reading_sensitivity.py` 与论文附录 F 的口径；严格中位数（14、15 两项平均）为 −13.16 天。两者只差半天量级，不影响结论。
  - 唯一的例外是 **August 2024**：`endDate` 比代理晚 **4.87 天**。
- `end − rule`（天，n = 28）：最小 **−8.00**、中位 **−6.83**、均值 −3.18、最大 **+7.50**。

### 4.4 「`endDate` 在发布前」这一判定的翻转量

| 口径 | 判定为「发布前」的月份数 |
| --- | --- |
| 用代理 `first_release_snapshot` | **27 / 28** |
| 用常规发布日规则（名义发布日） | **17 / 28** |

**10 个月（2024-09、2025-09、2025-10、2025-11、2025-12、2026-01…2026-05）只因代理偏晚才被判为「发布前」**：它们的 `endDate` 落在名义发布日之后 **+2.0 ~ +7.5 天**（即合约在发布日之后数日内结算），但仍早于代理首现时刻。剩下的第 28 个月是 **August 2024**（`endDate` 比代理还晚 4.87 天），在两种口径下都不判为「发布前」。

规则的小时敏感性：把规则时刻取 00:00Z / 06:00Z / 08:00Z / 12:00Z / 18:00Z，判定为「发布前」的月份数**恒为 17**（`rule_hour_sensitivity_end_before_rule`），翻转的 10 个月对发布时刻在一天之内的小幅移动不敏感。

### 4.5 读价成交时刻的独立检查（不依赖发布日）

主案例读到的价格是「`endDate` 之前最后一笔成交」。把这笔成交的时刻与代理比较（脚本 `gistemp_release_trade_window_check.py`）：

- **28 / 28 个月**：读价成交发生在**代理之前**（`trade − proxy` ≤ **−0.63 天**，中位约 −13 天，最大幅度 July 2026 的 −64.5 天）。**没有任何一个月的读价成交发生在代理之后**，即主案例从不是一个「发布后成交价」。
- **11 / 28 个月**：读价成交晚于名义发布日（September 2024 的读价成交比名义发布日晚 **7.0 天**；其余 10 个月各晚 **1 ~ 2 天**）。这 11 个月正是 4.4 节里 10 个翻转月 + August 2024。
- 其余 17 个月：读价成交比名义发布日**早 7 ~ 9 天**（`rule − trade` 取值只有 7.0 / 8.0 / 9.0 三档），也就是在常规日历下离回声还很远。

由此得到一个比日期级判定更锐利的结论：**主案例与严格 `pre_publication` 读法在 28 个月里取到的是同一条成交价**（因为每一月的最后一笔成交都早于代理，`min(endDate, 代理 − 1 秒)` 与 `endDate` 两个切点落在同一笔成交上）——逐列核对（28 个月 × 13 个数值列：`raw_price_sum`、`overround`、`implied_top_bucket`、`implied_top_bucket_prob`、`implied_prob_on_realised`、`market_brier`、`market_log_score`、`climatology_brier`、`climatology_log_score`、`climatology_top_bucket`、`realised_bucket_settled`、`legs`、`gistemp_current`）**零差异**，因此两者的市场臂数字完全相同（见 §6）。

### 4.6 归档密度诊断：把「发布本身晚」与「抓取晚」分开

代理滞后 = **发布滞后** + **抓取滞后**。仓库未提交完整抓取清单，无法精确分解；但 `n_snapshots_carrying` 提供了归档密度：一个月度值在文件中存活约一年、被 `n` 个快照携带，故抓取节奏约为 `365 / n` 天（**粗略估计，非事实**）。把「一个抓取节奏」当作抓取滞后的上界，可给出每月的回声状态诊断（脚本列 `echo_state`）：

| 诊断结果 | 月份数 | 含义 |
| --- | --- | --- |
| `certified_echo_free` | **19** | 即使把发布时刻前移一个抓取节奏，仍晚于合约 `endDate` ⇒ 截止读价确定不含回声 |
| `undetermined` | **8** | 发布时刻可能落在 `endDate` 与代理之间 ⇒ 不可判定 |
| `echo` | **1**（August 2024） | 确定已含回声 |

8 个 `undetermined` 月份中，**3 个（2026-06、2026-07、2026-08）的 `endDate` 本来就早于名义发布日**（在常规日历下已属无回声），只有 **5 个（2025-11、2025-12、2026-01、2026-03、2026-05）既晚于名义发布日、归档也无法排除回声**——这是代理偏差真正留下不确定性的地方（占可测月份的 5/28 ≈ 18%）。

反过来看 4.4 节那 10 个「只因代理偏晚才判为发布前」的月份：其中 **5 个（2024-09、2025-09、2025-10、2026-02、2026-04）在归档密度诊断下仍是 `certified_echo_free`**，即 GISS 的发布本身确实晚于合约截止，代理只是更晚而已。

### 4.7 三类月份（可直接写进论文）

| 类别 | 月份数 | 含义 |
| --- | --- | --- |
| 读价成交早于名义发布日 | 17 | 常规日历下即已无回声（读价成交比名义发布日早 7 ~ 9 天）；归档证据一致（没有任何携带该值的抓取早于名义发布日），**结论稳健** |
| 读价成交晚于名义发布日、早于代理 | 10 | **代理滞后决定了判定**：其回声状态在包内证据下**不可判定**（真实发布时刻落在名义发布日与代理之间），其中 5 个被归档密度诊断判为确定无回声 |
| 读价成交晚于代理 | 0 | —— |
| `endDate` 晚于代理 | 1（August 2024） | 唯一确定「可能已含回声」的月份；论文已注明该月两种读法取到同一成交价、数字完全相同 |

## 5. 方向与量级（可被论文直接引用的结论段）

> **读数窗口声明中「`endDate` 在发布前」这一判定的保守方向与量级。** 包内使用的发布时刻是代理值 `first_release_snapshot`（该值首次出现在本仓库 GISTEMP 快照中的时刻），而非官方发布时刻；官方发布日期在仓库资产中**不可得**。以**有声明的近似**——GISTEMP 月度更新的常规发布日规则（次月 8 日 00:00 UTC）——衡量，该代理在 28 个可测月份中**全部偏晚**，中位滞后 **8.95 天**、最大 **57.50 天**（17 个月超过 7 天；极端值来自归档在该月发布窗口内未抓到文件的两个月份）。代理偏晚使「`endDate` 在发布前」的判定**偏保守（更容易成立）**：按代理判定为「发布前」的月份数为 **27/28**，按名义发布日判定则为 **17/28**，即**最多 10 个月（占可测月份的 36%）是仅凭代理滞后才被判为「发布前」**；这 10 个月的读价成交恰在名义发布日之后 **1 ~ 2 天**（September 2024 为 7 天），是回声最可能出现的月份。以归档密度（携带该值的快照数）粗估抓取滞后后，28 个月中 **19 个月可判定为确定不含回声、1 个月（August 2024）确定含回声、8 个月不可判定**，其中只有 **5 个月（2025-11、2025-12、2026-01、2026-03、2026-05，≤ 18%）既晚于名义发布日、又无法用归档证据排除回声**。另一项与发布日无关的检查给出更锐利的证据：主案例读到的成交价在 **28/28 个月都早于代理首现时刻**（最多早 0.63 天，中位约 13 天），因此主案例读法与严格 `pre_publication` 读法在全部 28 个月取到**同一条成交价**，代理偏差**不改变任何已发布的数字**。因此，本文关于「截止读价不含结算回声」的陈述**只在「首现时刻」口径下成立**，不应被读作逐月与官方发布时刻一致。

## 6. 对头条数字的影响：代理偏差的实测边界

因为 4.5 节中主案例与 `pre_publication` 在 28 个月取到同一条成交价，两者的市场臂数字必然相同。逐月核对（主案例 28 个有代理的月份 vs `pre_publication` 读法）：

| 读法 | 月份 | 市场 Brier | 气候学 Brier | 胜者概率 | 市场胜气候学 |
| --- | --- | --- | --- | --- | --- |
| `at_end_date`（主案例，30 个已评分月） | 30 scored | **0.295878** | 1.946929 | **0.661906** | 30/30 |
| `at_end_date`（同上，限于 28 个有代理的月） | 28 scored | **0.315661** | 1.944589 | **0.646070** | 28/28 |
| `pre_publication`（严格发布前对照） | 28 scored | **0.315661** | 1.944589 | **0.646070** | 28/28 |
| `post_publication`（**回声上限**，仅作上限报告） | 28 scored | 0.049195 | 1.944589 | 0.890159 | 28/28 |

- 主案例与严格发布前读法的市场臂数字**逐位相同**，说明代理偏差（即使把 10 个翻转月全部视为含回声的最不利情形）**也不会改变头条数字**：Brier 0.2959、胜者概率 0.6619、市场胜气候学 30/30。
- 若把 5 个无法判定的月份全部视为含回声，回声的方向是**让市场显得更准**（`post_publication` 口径下 Brier 0.049195、胜者概率 0.890159），因此该风险的方向是**偏乐观**的；但由 §4.5 的成交时刻证据，它并不改变主案例的读价。
- 需要声明：0.315661 本身也是代理口径的读数（切点仍取自首现时刻），故它是回声效应的**上界**，不是精确反事实。

## 7. 局限

1. 官方发布时刻**不可得**，本文全部对比均基于**有声明的近似**（常规发布日规则），不得当作事实引用。
2. 代理是官方发布时刻的**上界**，真实发布时刻落在「上一次未携带该值的抓取」与「首现抓取」之间；仓库未提交完整抓取清单，因此无法给出该窗口的下界（`revision_series` 只有 `HHMMSS`、无日期）。
3. `endDate` 与成交历史取自冻结快照 `data/raw/20261113T100627Z`；2026-09、2026-10 两个月没有首现快照，不在本报告的 28 个月统计内。
4. 规则小时敏感性只覆盖「名义发布日在一天之内移动」，不覆盖 GISS 实际晚发布的情况（那种情况会让判定**更**保守）。
5. §4.6 的抓取节奏估计 `365 / n_snapshots_carrying` 是**粗略近似**（抓取清单未提交、且月度值在文件中的存活期未必恰好一年），它给出的 `echo_state` 是**诊断**而非证明；结论的稳健部分来自 §4.1–§4.5 的直接计数。
6. §4.5 的成交时刻检查只覆盖**有代理的 28 个月**；另外 3 个月（2026-09、2026-10、2026-11）既无代理，也不在主案例的已评分集合内。

## 8. 复现

```sh
uv run python research/raw/gistemp_release_proxy_bias.py          # §4.1–§4.6
uv run python research/raw/gistemp_release_trade_window_check.py   # §4.5
uv run python -m course_eco_service.reproduce                      # 主案例回归（离线）
uv run python -m course_eco_service.pipeline.implied --reading-convention pre_publication \
    --out research/raw/reading_convention/implied_scores_pre_publication.csv
uv run python -m course_eco_service.pipeline.implied --reading-convention post_publication \
    --out research/raw/reading_convention/implied_scores_post_publication.csv
```

逐月明细见 `research/raw/gistemp_release_proxy_bias.csv` 与 `research/raw/gistemp_release_trade_window.csv`；stdout 全文见同目录的 `*_output.txt`。
