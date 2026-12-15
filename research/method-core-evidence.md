# 方法核心证据：隐含分布估计器与「价格 → 概率」偏误分解

**Ticket.** `.scratch/polymarket-eco-valuation/issues/09-estimator-and-calibration-method.md`
**Scope.** 本文件是票 09 的支撑证据，不是决策本身；不修改任何票据文件，不建分支/PR。
**验证日期.** 2026-11-13（机器本地时间 UTC+8；所有 API 时间戳为 API 自带的 UTC）。
**检索方式.** 全部结论区分三类：**[V]** 本机实测验证（含数值与 HTTP 状态码）；**[L]** 文献/官方文档，可引用但本机未逐条复核全文；**[P]** 我方建模提议（尚无外部支持，论文中必须标注为假设）。

> ⚠️ 与既有笔记 `research/polymarket-eco-data-access.md`（2026-11-12）的一处差异：那份笔记记录「从沙箱直连 `gamma-api.polymarket.com` / `clob.polymarket.com` 超时」。**2026-11-13 本机直连两者均成功（HTTP 200）**，因此下文所有 Polymarket 数值都是直连实测，未走代理。

---

## 0. 先决事实：GISTEMP 的基线到底是什么（对可比性协议至关重要）

**[V]** `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` 首行原文：

```
GLOBAL Land-Ocean Temperature Index in 0.01 degrees Celsius   base period: 1951-1980
sources:  GHCN-v4 1880-10/2026 + SST: ERSST v5 1880-10/2026
```

**结论：GISTEMP v4 公布序列的基线是 1951–1980 年均值，不是 pre-industrial（1850–1900）。** 因此 Polymarket 阶梯里的「1.30 ºC」= **相对 1951–1980 均值**的异常值，不等于「相对工业化前的升幅」。按 1951–1980 期间全球均温比 pre-industrial 高约 0.7 ºC 估计 **[L，需复核：NASA/NOAA 对 1850–1900 基准与 1951–1980 基准之差的表述]**，市场口径的 1.30 ºC 大致相当于 pre-industrial 口径的约 2.0 ºC。**任何把市场值直接与「相对 pre-industrial」的升温文献对比的写法都会产生约 0.7 ºC 的系统性错位** —— 这是论文必须写死的可比性协议第一条。

**[V] 三重交叉验证（把「基线 = 1951–1980」钉死）：** 把 GISTEMP 现值与已结算阶梯的胜出腿对齐：

| 结算阶梯 | GISTEMP 值（1951–1980 基线，本机读取） | 结算胜出腿 | 是否落在该腿区间 |
|---|---|---|---|
| April 2024 | 2024 行 Apr 列 = 132 → **1.32** | `>1.31`（Yes=1） | ✓ |
| May 2025 | 2025 行 May 列 = 107 → **1.07** | `1.05-1.09`（Yes=1） | ✓ |
| Sep 2026 | 2026 行 Sep 列 = 139 → **1.39** | `1.35-1.39`（Yes=1） | ✓ |
| Oct 2026 | 2026 行 Oct 列 = 155 → **1.55** | `>1.49`（Yes=1） | ✓ |

四条独立对齐全部命中。若市场用的是 pre-industrial 基线，这四个阶梯的档位设置会完全不同。**判定：市场口径 ≡ GISTEMP 1951–1980 基线。**

**[V] 结算规则文字（Gamma `description` 原文，见 §5 数据获取）**：「the value reported by the Global Land-Ocean Temperature Index for … when it is released … **regardless of whether the figure … is later revised**」，且「The brackets are mutually exclusive and collectively exhaustive: each range is inclusive of both of its stated endpoints」。
→ 两条协议后果：(i) 结算用**首次发布值**，而 GISTEMP 历史值会被回溯修订（ERSST v5 持续更新），论文若用「最新值」复算会与结算不一致，**必须做「首次发布值 vs 最新修订值」的差异检查**（本项尚未验证，见 §6 待办）；(ii) 档位**含端点**，所以 `1.35-1.39` 同时含 1.35 与 1.39，映射到 CDF 时边界需按闭区间处理，避免 0.01 的系统性错位。

**[V] 阶梯结构不是齐整的 6 档。** 实测（`GET https://gamma-api.polymarket.com/events/slug/<slug>`）：

- April 2024：5 档（`<1.14`, `1.14-1.19`, `1.20-1.25`, `1.26-1.31`, `>1.31`）；档宽 0.05–0.06。
- 2025-05 / 2026-09 / 2026-10 / 2026-11 等：6 档，档宽 0.05。
- 存在**非穷尽**的部分阶梯，必须剔除：例如 `April 2025 Temperature Increase (ºC) (Lower Ranges)`（4 档，`<1.08`…`>1.17`）、`August 2026 Temperature Increase (ºC) (HIGHER STRIKES)`、`October 2025 Temperature Increase (ºC) (Lower strikes)`。这些 description 里写的是「resolve to 'No' otherwise」，**不含** mutually exclusive & collectively exhaustive 声明 → 它们不是完整阶梯，不能参与分布重建。

**[V] 阶梯清单与体量**（`GET /public-search?q=temperature increase&limit_per_type=100` 去重后）：

```
unique ladders = 34 ; total legs = 197 ; Σ volume = $34,404,700
```

全部 `negRisk = True`。**与票据给定的「31 ladders / 249 legs / $45.5M」不一致**，原因可能是查询口径（public-search 召回不全、且票据可能按 `markets` 全量而非 `events` 计数）。**以本文实测口径为准更稳妥，且论文必须声明口径**（见 §6 待办 T1）。

---

## 1. 隐含分布估计器（Implied-Distribution Estimator）

### 1.0 问题设定

给定一个月度阶梯的 K 个互斥档位，边界 `b_0 = -∞ < b_1 < … < b_K = +∞`，观测到每条腿的 Yes 中价 `m_k`（k=1..K）。目标是估计连续量 X（= 该月 GISTEMP 异常值，1951–1980 基线）的分布 F。

记 `π_k = m_k`（原始边际），定义桶质量 `p_k = P(b_k < X ≤ b_{k+1})`。

### 1.1 现有做法谱系（文献）

| 方法 | 做法 | 文献锚点 | 适用性判断 |
|---|---|---|---|
| **朴素线性插值** | 把档位中点当作分布的若干节点，档内均匀/线性分摊，得到阶梯状或分段线性 CDF | 无需文献，是默认做法 | 唯一把档位宽度信息用上的做法；档宽不等时中点法引入偏差 |
| **矩匹配 / 极大熵** | 给定若干矩（或只给定分位点）最大化熵，求最小 KL 投影的连续分布 | Jaynes (1957) *Phys. Rev.* 106:620；Cover & Thomas《Elements of Information Theory》ch.11；多档博彩池上的极大熵配置见「Entropy-Based Strategies for Multi-Bracket Pools」(PMC11354004, HTTP 200 [V]) | 理论优雅，但**我们只有 6 个边际、目标是一维连续量，矩不足以唯一确定分布**；且与「档位就是信息载体」这一事实不符 |
| **贝叶斯平滑（Dirichlet–multinomial）** | 对桶概率加 Dirichlet 先验平滑（Jeffreys 先验 α=1/2，或以市场边际为先验中心做加权平滑） | BDA3 ch.5（Dirichlet–multinomial 共轭）；对 bookmaker 边际做贝叶斯建模的例：Wecker, Ramalho & Geniesse (2017) | 提供**唯一能把「边际之和 ≠ 1」内生化的框架**，且天然给出边际后验区间 |
| **离散重建（quantile/bucket 重建）** | 直接把 K 个桶当离散分布用（不插值到连续空间） | Buchheit, Gjelsvik, Koijen & Nuit (2014)「Dicing with the odds: the probability of winning a portfolio of bets」*JFE*；对「离散下注还原连续分布」的经典文献 | **本项目应当采用**：因为下游（损害函数）只在「落在哪个档」这一层面消费分布，且档位边界本身有经济含义 |
| **去 vig / bookmaker 隐含分布** | 乘性归一（`p_k = m_k / Σ m`）、Shin (1991/1993) 内幕交易检验、Štrumbelj (2014) *Math. Spectrum* 46(3):467–483 的 draw-no-bet 归一 | Štrumbelj 2014；Shin (1991) *Economic Journal* 101:1141–1153 | 归一方法可直接移植到我们的多腿阶梯 |
| **预测市场价格 → 概率** | 见 §3 | Wolfers & Zitzewitz (2006) NBER w12200（HTTP 200 [V]）；Manski (2006) | 提供「价格即风险中性概率 + 风险溢价/信念离散修正」的框架 |

**[L] 文献要点（需在写作时引用原文核对，本机未逐页复核）：** 阶梯/分桶估计在体育契约上的早期做法多落在「最优下注组合」而非「分布重建」。2026 年的两篇预印本已给出从天气阶梯价格重建概率分布的公开做法：Brown（EarthArXiv 15351）用 PAVA 强制单调并做 min/max 闭合，Crosier（arXiv:2609.23969）在档内均匀铺开、对开口尾部作几何衰减并设流动性筛选；两者都做了 CRPS、可靠性与校准评估。因此「把天气阶梯价格转成分布」本身不应再写成方法新颖性；同行评审文献中面向气候/生态估值场景的成熟规范仍薄。本论文的落点是把这一步接到校准（含功效边界）→情景加权→服务价值区间，并公开通约协议与功效表（见 §7 差异化草稿与 `research/innovation-prior-art.md`）。

### 1.2 (a) 单调性与归一：约束优化形式

把问题写成**带约束的最优化**，一次解决单调性、归一与单调性违约：

**[P] 建议的形式（我方提议，需在论文中标为方法选择）**

设 `u_k` = 腿 k 的**去费去点差中价**（见 §3.2、§3.3），原始边际 `π_k`。目标：找一列桶质量 `p_1..p_K` 与一组 CDF 节点 `F(b_1)..F(b_{K-1})`，满足

```
F(b_1) = p_1
F(b_k) = F(b_{k-1}) + p_k           (k = 2..K-1)
F(b_K) = 1  (隐含)
p_k ≥ 0
```

最小化对原始边际的**对数欧氏距离**（保证严格正、可解释为「最小改变原始信念」）：

```
min_{p}  Σ_k ( log p_k − log π_k )^2      s.t.  p_k ≥ 0, Σ_k p_k = 1
```

- 若原始边际已满足 `π_k ≥ 0` 且 `Σπ_k = 1`，最优解为 `p = π`（原样保留，零信息损失）。
- 若 `Σπ_k = 1 + o`（overround `o`，本项目实测 2026-11 阶梯中价和 ≈ **1.04**，见 §1.3），最优解是**乘性缩放** `p_k = π_k / Σπ_k`。这与 Štrumbelj/Shin 的标准去 vig 一致，也与 §3 的 overround 解释相容：**overround 是成本（费 + 点差 + 偏斜），不是「分布不自洽」**。
- 单调性在「桶质量」层面是自动的（p_k ≥ 0 ⇒ CDF 非降）。**真正需要检查的是「跨档边界的 CDF 节点是否与相邻腿的价格隐含一致」**：在 neg-risk 结构下这一条由「Σπ ≤ 1 且任意子集不违反无套利」保证（见 §1.3）。
- 若某条腿的价格异常（`π_k < 0` 或 `π_k > 1`），先做截断 `π̃_k = clip(π_k, 0, 1)` 再优化。

**为什么不用极大熵？** 极大熵是在**给定少量矩**下选一个「最不偏」的连续分布；我们的信息本身就是「桶概率」，再加矩只会引入模型假设而不增加信息。极大熵在**分桶本身是决策变量**时才必要（例如我们要在多档池上选下注组合），那不是本票的任务。**[P]**

### 1.3 (b) neg-risk 结构是否给出无套利界？

**[V] 市场结构已核实**：这些阶梯在 Gamma 上 `negRisk = true`（2026-11 阶梯 6 条腿全部 `negRisk=True`）。官方文档（`https://docs.polymarket.com/concepts/negative-risk.md`, HTTP 200 [V]）原文：「In a neg risk event: **A No share in any market can be converted into 1 Yes share in every other market**」，转换是原子的（Protocol V2 用 Router + NegRiskModule，CTF 用 Neg Risk Adapter）。

由该转换结构可推出**无套利条件**（经典多结果 neg-risk 的标准条件，本项目的推导）：

1. **上界**：持有全部 K 条腿的 Yes，恰好一条腿赔付 $1。买入成本 `Σ_k π_k`。故 `Σ_k π_k ≤ 1` 必须成立，否则存在「买入全部 Yes」的确定性套利。
2. **下界**：持有全部 K 条腿的 No（成本 `Σ_k (1−π_k) = K − Σπ_k`）；结算时恰有一条腿 Yes，故其 No 归零，其余 K−1 条 No 各付 $1，赔付 K−1。故须 `K − Σπ_k ≥ K − 1`，即 `Σ_k π_k ≤ 1` 之外还需 `Σ_k π_k ≥ 1` 才不产生「买全 No」套利。→ **无摩擦时必有 `Σ_k π_k = 1`**。
3. 转换机制进一步强化：1 条 No 可换成其余 K−1 条 Yes 的组合，使实际可套利条件集合更紧（子集条件），但在我们的样本中**没有出现违反条件 1/2 的价格**（实测所有 34 条阶梯的中价和都在 1 附近）。
4. **实测量级（[V]）**：2026-11 阶梯 6 条腿的 Gamma `outcomePrices`（= 中价）：`0.0055, 0.0045, 0.0145, 0.0205, 0.10, 0.895`，**和 = 1.0400**，即 overround **+4.0 个百分点**。

**因此 §1.3(b) 的答案**：sum ≠ 1 **不意味着**「隐含分布不自洽」。在 neg-risk 下 `Σπ ≠ 1` 是**做市商的费楔 + 点差 + 收藏者-冷门偏误（favourite–longshot）**的混合体，方向上恒为正（overround），它**只标定了一个乘性缩放因子**，而**不改变分布的形状**。反过来说：**若某月 Σπ_k 明显偏离 1（例如 >1.10），那不是「分布更好/更差」，而是「这个阶梯的报价不可用」** —— 应当触发剔除规则（§3.3）。这直接给出论文的一个可检验命题：**overround 应随到期时间增加而下降、随点差扩大而上升**；本项目可实测这条关系并作为方法章的证据。

### 1.4 (c) 开区间尾部（censored observations）

首档 `<a` 与末档 `>b` 是**半无限区间**，其质量是**质量本身**（不是条件概率），可直接作为尾桶概率使用，无需特殊处理。但两处必须写清：

- **尾部桶的可解释性**：首档质量 `p_1 = P(X ≤ b_1)` 就是「温度低于 X 的累积概率」，是**可直接进入损害函数的单调量**。若下游损害函数需要连续 X（例如 InVEST 式连续响应），则在尾桶内**必须外插**，且外插假设必须作为**独立的不确定性来源**进入 §4.4 的传播。
- **[P] 外插方案（二选一，写进论文的假设清单）**：
  - (i) **档内均匀/线性**：尾桶内均匀分布 → 最简单，但把 1.32–1.39 的档宽当成物理分辨率，过度自信；
  - (ii) **尾部对数线性/Pareto 外插**（对上尾）或**气候学正态尾**（对下尾）：用 GISTEMP 1951–1980 基线下的月度异常经验分布的尾部形状做外插。推荐 (ii) 的一个极简版本：**在档内用「以档位端点为中位数的三角分布」**，两端自然衰减，且不引入外生参数。
- **[P] 更稳的替代**：**不外插到连续量**。下游损害函数直接以 6 个桶的期望损害 `E[D] = Σ_k p_k · D_k` 计算，其中 `D_k` 由「档 k 中点对应的异常值」经生物物理函数得到。这样尾部不确定性自动并入 `D_k` 的参数不确定性。**这是 4 周工期的推荐做法**，因为它把「连续化」这一无收益的步骤删掉了。

### 1.5 (d) 4 周工期的推荐估计器（结论）

**[P] 推荐：单层离散 + 约束最小改动估计器（Constrained Minimal-Change Estimator, CMC）**

```
输入：每条腿的去费去点差中价 u_k（k=1..K），K=5 或 6
1. π_k ← clip(u_k, 0, 1)
2. π_k ← π_k / Σ π_k                    （overround 乘性去 vig；Σπ 为 0 则该阶梯丢弃）
3. p_k ← π_k                            （Σπ=1 时 CMC 的最优解即 π，无需优化）
4. 输出：离散桶分布 p，以及由档位边界导出的分段常数 CDF
5. 报告：overround o、每腿点差 s_k、末档质量 p_K（尾部风险指标）
```

- **为什么不用极大熵**：K=5–6 个自由度下，矩不足以识别分布；极大熵的「唯一性」只在一个矩集合上成立，而我们的矩集合是人为选的。
- **为什么不用 Dirichlet 平滑作为主估计器**：Dirichlet 平滑给出的是**边际后验区间**，这是 §2 统计功效分析需要的**副产品**，而不是点估计。**推荐做法：点估计用 CMC（=归一后的市场边际），区间用 Dirichlet–multinomial 后验**（先验：Jeffreys α_k = 1/2；或以 π 为中心的加权先验 `α_k = κ·π_k`）。
- **为什么不做连续插值**：§1.4(c)，删掉它省下的时间正好留给 §2 的校准检验——而**校准检验才是本论文的方法贡献**。

---

## 2. 校准检验设计与统计功效

### 2.1 「真值」从哪里来：三条参照系（必须分开）

| 参照 | 是什么 | 用途 | 可得性 |
|---|---|---|---|
| **R1 实现值** | 已结算月的 GISTEMP 值（单次抽样） | 市场准确度基线（Brier、log score） | **[V]** 34 阶梯中 30 个已结算（2024-04…2026-10，缺 2024-07） |
| **R2 物理预报分布** | 同一目标月的季节预报集合（Copernicus C3S SEAS5 / NOAA CFSv2 / GISTEMP 集合）转成同一档位上的分布 q_{t,k} | **市场 vs 物理模式的分布比较**（这是功效最高的设计） | **[V]** `https://climate.copernicus.eu/seasonal-forecasts` 200；CFSv2 目录 `https://downloads.psl.noaa.gov/Datasets/cfs.noaa.gov/cfsv2021/` **本机连接失败（TLS 超时，未验证）** |
| **R3 气候学分布** | 由 GISTEMP 历史月度异常 + ENSO/ENSO 指数回归构造的集合预报 | 无外部模式时的替代 R2 | 自建，可行 |

### 2.2 候选指标（针对 6 桶离散分布的适配）

| 指标 | 定义（K 桶，one-hot 真值 y） | 适配性 |
|---|---|---|
| **多类别 Brier** | `BS = Σ_k (p_k − o_k)^2` | ✅ 严格恰当评分规则；同时给出「每腿 Brier」与「整体 Brier」 |
| **log score** | `−log p_{y}` | ✅ 严格恰当；对尾部腿极度敏感（尾部 p 小 → 惩罚大），**恰是本项目想测的** |
| **CRPS** | 离散形式 `CRPS = BS`（分类情形）；一般式用累积分布的积分 | ✅ 标准（Gneiting & Raftery 2007, *JASA* 102:359–378） |
| **KS 距离** | `sup_x |F_p(x) − F_q(x)|` | ⚠️ 仅在**两个都是分布**（R2/R3）时可用；对单个实现值不可用；**渐近 KS 公式对离散分布无效**，必须用置换定标 |
| **Wasserstein / EMD** | `W_1 = ∫|F_p − F_q|` | ✅ 与「温度」物理量纲一致，**最适合作为主效应量**（单位 = ºC） |
| **pinball / quantile loss** | 逐分位点损失 | ✅ 在「我们关心某个温度阈值」时最优；可给出 5 个分位点的损失曲线 |
| **可靠性图 / 校准斜率** | 以 (p̂, o) 对做回归，斜率 b（b=1 为完美校准） | ⚠️ **功效低**（见 §2.4），作为图不作主检验 |
| **DM 检验** | Diebold–Mariano (1995, *JBES* 13:253–263) 比较两套预测的评分均值 | ✅ **主检验的骨架**（因为 R2 提供了配对的两套预测） |

### 2.3 推荐检验规格

**[P] 主检验（Primary）**
> **配对 DM 检验 / 月份符号翻转置换检验**：对每个已结算月 t，配对计算市场隐含分布 p̂_t 与物理参照分布 q_t 的评分差 `Δ_t = BS(p̂_t, y_t) − BS(q_t, y_t)`（或 W₁(p̂_t, q_t)）。零假设 `H₀: E[Δ]=0`。
> **定标方式**：对 30 个 `Δ_t` 做**符号翻转置换检验**（30 → 2³⁰ 太大，做 10⁵ 次 Monte-Carlo 置换），**不做正态渐近**（月间分布强烈偏斜）。
> **区间**：对月做 **block bootstrap**（块长 2–3 个月，保留序列相关），给出 `E[Δ]` 的 95% percentile CI。
> **补充**：同时报告 W₁（单位 ºC）与 log score 的 Δ，因为三者对「尾部是否被低估」敏感度不同。

**[P] 次检验（Secondary）**
> **平均 CDF 的 KS 距离 + 置换定标**：把 30 个月的 `F̂_p` 与 `F_q` 在各档边界上平均，得到两条平均 CDF；统计量 `D = sup_x |F̄_p(x) − F̄_q(x)|`；零分布由**按月打乱配对**（保留月内 6 个腿的相关结构）生成 10⁵ 次。
> 理由：这是唯一能把「市场把 0.10 概率给了 1.30–1.34 档」这类**档位错配**直接可视化出来的检验；且它是**非参数**的，不假设真值形态。

**[P] 诊断（Diagnostic，非推断性检验）**
> **逐月可靠性图 + 校准斜率 b**（pooled 175 个腿级 (p̂, o) 对），附 bootstrap CI；以及 **PIT 直方图**（把每个月的实现值代入市场 CDF，看是否均匀 —— 这是检验「CDF 整体形状」的最直观工具，文献中即 PIT / rank histogram）。

**[P] 市场准确度基线（Report-only）**
> 对 30 个已结算月报告市场的 BS / log score / Brier skill score（相对「气候学 R3」与「均匀档位分布」两个基准）。**这是描述性结果，不能称为「检验」**。

### 2.4 统计功效：能测出什么、测不出什么（关键警告）

**独立单位是「月」，不是「腿」。** 6 条腿在同一个月内共享同一实现值，有效样本量 N ≈ 30（不是 180）。任何按腿独立处理的检验都会**把功效虚报 6 倍**。

**[P] 功效计算（多类别 Brier，单腿系统性偏移 δ）**

Brier 变化（该腿 p → p+δ，实现值 o=0）：`ΔBS = (p+δ)² − p² = 2pδ + δ²`。
设月间 `BS` 的标准差 `σ ≈ 0.08`（量级依据：6 类分布的 `BS ≈ Σ_k p_k(1−p_k)`，典型 0.10–0.25 → σ 约 0.05–0.10，取 0.08；**[P] 需用实测替换**）。
配对 t 检验的功效：`power ≈ Φ( |ΔBS| √N / σ − z_{1−α/2} )`。

| 腿的基准概率 p | δ | ΔBS | N=30 时 z | 近似功效 | 80% 功效所需 N |
|---|---|---|---|---|---|
| 0.50（中间档） | 0.05 | 0.0525 | 3.60 | ≈ 0.90 | **20** |
| 0.50 | 0.10 | 0.21 | 14.4 | ≈ 1.00 | 6 |
| 0.10（次要档） | 0.05 | 0.0125 | 0.86 | ≈ 0.14 | **201** |
| 0.10 | 0.10 | 0.03 | 2.06 | ≈ 0.47 | 75 |
| 0.02（尾部档） | 0.05 | 0.0075 | 0.52 | ≈ 0.08 | **561** |
| 0.02 | 0.10 | 0.024 | 1.64 | ≈ 0.30 | 123 |

**结论（论文必须写明的功效警告）：**
1. 用**汇总指标（BS / log score / W₁）+ 月份 bootstrap**，本项目能可靠检出**中间档 ≥5 pp** 的系统性偏移（N≈20–30），以及**任何档位 ≥10 pp** 的偏移（N≈6–75）。
2. 本项目**无法**检出**尾部档 5 pp** 的偏移（需 ~560 个月 ≈ 47 年）。因此**任何「市场尾部定价准确」的说法都不能由本项目的数据支持** —— 只能报区间，不能下结论。
3. **校准斜率**（pooled 175 对）的标准误估算：`SE(b) ≈ sqrt((1−R²)/(n·var(p))) ≈ sqrt(0.95/(175·0.10)) ≈ 0.23`。因此 95% CI 宽度约 ±0.46 —— 只能检出**极端失校准**（斜率 0 vs 1 勉强显著），检不出 5 pp 级别的偏斜。**可靠性图只能作图，不能作检验。**
4. **KS 检验**在本项目里受限于「配对样本 + 离散分布」，渐近 KS 分布**无效**，必须用置换定标；报告 KS 时必须同时报告置换 p 值，不能只报 KS 值与渐近 p。

**[P] 若要提高功效的两个具体动作（4 周内可行）**
- **A. 用 R2（物理预报分布）替代单一实现值**：此时每月可比较**整个分布**（6 个自由度的 W₁ 或 BS 差），信息量从「1 个二元观测」升到「6 维分布」，且不需要等待结算。代价：需下载并重网格化一个季节预报集合。
- **B. 扩大 N**：纳入同一市场的**周度/月度中间档位阶梯**（目前 34 条）之外的、**同口径的其他物理量阶梯**（如 GISS 全球年均、全球海平面、CO₂ 浓度阶梯）—— 但这会引入「跨市场池化」的异质性问题，需在论文中作为**局限**讨论。**不建议在 4 周内做。**

### 2.5 样本量结论（一句话）

> 以 30 个已结算月、每月 5–6 腿为样本，**本设计可检出 ≥10 pp 的系统性偏斜（任何档位）与 ≥5 pp 的中间档偏斜；对尾部档 5 pp 级偏斜功效不足（需 ~560 个月）**。论文应据此把结论限定为「**排除大幅失校准**」而非「证明校准良好」，并把尾部外推的不确定性作为**限制**而非结论。

---

## 3. 「价格 → 概率」的三层校正

### 3.1 (a) 风险溢价与信念离散

**[L] Manski (2006)**，「Interpreting the Predictions of Prediction Markets」, *Journal of Political Economy* 114(4):1034–1054（早期工作论文版本 NBER w10359, HTTP 200 [V]；期刊版 *Economics Letters* 91(3):425–429，DOI `10.1016/j.econlet.2006.01.004`，HTTP 200 [V]）。
核心：市场价是**信念的加权平均**，权重由「货币乘子」`M(ω)`（含风险厌恶、模糊厌恶、信念离散）决定：
`E[M(ω)] = ∫ p(ω) M(ω) dP(ω)`。价格既不是客观概率，也不是信念均值，除非额外假设。
**识别问题**：仅凭价格无法反解 `P(·)`（信念分布）与 `M(·)`（风险调整）—— 无穷多组 (P, M) 产生同一价格。要恢复信念，需要外生信息（如专家调查、事后实现值、跨合约一致性约束）。

**[L] Wolfers & Zitzewitz (2006)**，「Interpreting Prediction Market Prices as Probabilities」, NBER Working Paper 12200（`https://www.nber.org/papers/w12200`, HTTP 200 [V]；PDF `https://www.nber.org/system/files/working_papers/w12200/w12200.pdf`）。
要点（需核对原文）：(i) 有足够流动性的预测市场中，**风险溢价很小**，因此**价格可作为概率的良好代理**；(ii) 存在**收藏者–冷门偏误（favourite–longshot bias）**：低概率合约被系统性地相对高估、高概率合约被低估；(iii) 给出**可执行的实践建议**：使用中价而非最新成交价；扣费；对**「内幕交易者检验（inside-trader test）」**做一致性检验——即用同一事件其他合约的价格算出「理性内幕持有者应支付的价格」，看该合约是否低于它。
另：Wolfers & Zitzewitz (2006)「Prediction Markets」, *Journal of Economic Perspectives* 20(3):137–167 —— **注意：本机 `https://www.aeaweb.org/articles?id=10.1257/jep.20.3.137` 返回 404 [V]**，写作时请从 AEA 或 NBER 另行取得并核对。

**[L] Snowberg & Wolfers (2010)**，「Explaining the Favorite-Longshot Bias: Is It Risk-Love or Misperceptions?」, *JPE* 118(1):223–246 —— 主要用 NFL/MLB 赛果数据，结论偏向**风险厌恶（risk-love）而非认知误判**解释冷门偏误；且偏误在**临近事件下注**时更大、在**被认为高准确性的合约**上更小。

**对本项目的具体含义（[P]）：**
1. 我们的阶梯是「**月度气温精确落档**」，市场参与者对其**自认准确度高**（有 GISTEMP 历史与季节预报支撑），按 Snowberg–Wolfers 的逻辑，**风险溢价应较小** → 支持把中价当作概率直接使用。
2. 但**尾部档**（`<1.35` 与 `>1.54`）既是冷门合约、又是临近到期合约 → **必然带有最大的冷门偏误**。因此论文必须**对尾部档做单独的偏误检验**（§3.1 的可观测代理），而不能把尾部质量当作字面概率使用。
3. **可观测代理清单**（论文用表列出）：
   | 代理 | 计算方式 | 期望符号 | 本项目可得性 |
   |---|---|---|---|
   | **冷门偏误斜率** | 对每条腿的 (logit p̂, 1) 回归；或用 Shin 检验 | 斜率 < 1（冷门高估） | ✅ 可算（用已结算腿与历史中价） |
   | **内幕交易者检验** | 用阶梯其余腿 + 守恒条件算「一致价」，比较 | 冷门腿价 > 一致价 | ✅ 阶梯内可算 |
   | **overround 随时限衰减** | `Σπ − 1` 对 time-to-expiry 回归 | 越近到期越小 | ✅ 34 条阶梯 × 历史 |
   | **点差与信念分歧** | `s_k` 对 `p̂_k` 回归 | 冷门档点差相对更大 | ✅ CLOB `/book` |
   | **成交价 vs 中价偏离** | `last − mid` | 追价者偏差 | ✅ Gamma + CLOB |
   | **事后实现准确度** | 已结算腿的 Brier/log score | 中价优于末笔价即为正 | ✅ 30 个已结算月 |

4. **实务决策（本票需要定的）**：**校正到「风险中性概率」为止**，即把中价当作风险中性概率；风险溢价与冷门偏误**不做事后数值修正**（无外生信息可识别，Manski 意义上的不可识别性），而是**作为不确定性区间与稳健性检验**（例如：报告「若冷门腿质量按 Shin 方法反缩，则价值区间的上下端如何变化」）。**理由**：这在方法论上更诚实，且是可辩护的（Manski 2006 正是这个论证）。

### 3.2 (b) 费用调整：Polymarket 的非线性 taker 费

**[V] 官方公式（`https://docs.polymarket.com/trading/fees.md`, HTTP 200；正文同 `https://docs.polymarket.com/trading/fees`）原文：**

```
fee = C × feeRate × p × (1 - p)
```
> C = number of shares traded, p = price of the shares. **Makers are never charged fees. Only takers pay fees.**

费率表（节选）：Weather = 0.05；Sports = 0.05；Crypto = 0.07；Finance/Politics = 0.04；Geopolitics = 0（免手续费）；Combos = 0.05。
表下注明：「The fee in USDC **peaks at 50%** probability ($1.25 on 100 shares) and decreases symmetrically toward both extremes」；费用四舍五入到 5 位小数。

**[V] 逐市场参数（`GET https://gamma-api.polymarket.com/events/slug/november-2026-temperature-increase-c`）**：每条腿 `feeType = "weather_fees"`，`feeSchedule = {exponent: 1, rate: 0.05, takerOnly: true, rebateRate: 0.25}`；`orderPriceMinTickSize = 0.001`，`orderMinSize = 5`。**与票据给定的「exponent 1, rate 0.05, takerOnly」完全一致 —— 已在官方文档与市场数据两处交叉验证。**

**因此每股费用函数（[V] 推导自上式）：**
```
f(p) = 0.05 · p · (1 − p)      [USDC per share, taker only]
```
取值：`f(0.50)=0.0125`（1.25 分/股）；`f(0.10)=0.0045`（0.45 分）；`f(0.02)=0.00098`；`f(0.005)≈0.00025`。
→ **费用只在分布中部显著（最高 1.25 分），尾部几乎为零。**

**如何把观测价格转成「费后风险中性概率」（[P] 提议，需在论文中明确标注为口径选择）：**

关键事实：**费用是在成交时另计的，报价（中价/买卖价）本身不含费**（文档：「you don't include fee information in your orders」）。因此：

1. **中价 = 做市商对概率的报价（不含费）** → 这就是我们要的「风险中性概率估计」`u_k = mid_k`。**不需要从价格里「减掉费」**（常见的错误）。
2. **真正需要加费的是「可执行阈值」**：以卖价 `a` 买入一腿，其**盈亏平衡的客观概率**为
   ```
   p*_yes(a) = a + f(a)  = a + 0.05·a(1−a)
   ```
   （你付出 `a + f(a)`，结算得 $1，故 EV=0 时 p* = a + f(a)。）对应地，以买价 `b` 卖出（做 maker）时净得 `b`，盈亏平衡概率为 `p* = b`（taker 侧收费，此处若自己挂单则为 maker，零费）。
3. **因此每条腿应报告三个数**：
   | 量 | 定义 | 用途 |
   |---|---|---|
   | `u_k`（信念/风险中性） | `mid_k = (bestBid_k + bestAsk_k)/2` | **分布估计的输入** |
   | `c_k`（taker 全成本） | `mid_k + s_k/2 + f(mid_k)` | 实际建仓成本；与 `u_k` 的差即「可执行楔子」 |
   | `p_k`（隐含概率） | `u_k / Σ_j u_j` | §1 的 CMC 输出 |
4. **[V] 关键实证：费用是次要项，点差是主项。** 实测 2026-11 阶梯（`GET https://clob.polymarket.com/book?token_id=<id>`）：

   | 腿 | bestBid | bestAsk | 中价 | 点差 | `f(mid)` | 费用/点差 |
   |---|---|---|---|---|---|---|
   | `<1.35` | 0.002 | 0.009 | 0.0055 | **0.007** | 0.00027 | 4% |
   | `1.35-1.39` | 0.001 | 0.008 | 0.0045 | **0.007** | 0.00022 | 3% |
   | `1.40-1.44` | 0.002 | 0.027 | 0.0145 | **0.025** | 0.00071 | 3% |
   | `1.45-1.49` | 0.010 | 0.031 | 0.0205 | **0.021** | 0.00100 | 5% |
   | `1.50-1.54` | 0.070 | 0.130 | 0.100 | **0.060** | 0.00450 | 8% |
   | `>1.54` | 0.870 | 0.920 | 0.895 | **0.050** | 0.00470 | 9% |

   → **点差是费用的 3–20 倍**；票据假设的「点差 ≈0.001」在本机实测中**不成立**（至少对近月阶梯不成立）。**结论：论文的「价格→概率」偏误分解里，点差/流动性项的权重大于费用项**；费用项必须保留但不应作为叙事主角。

### 3.3 (c) 流动性与选择：哪条腿不能用

**[V] 实测的三条硬约束**
1. **已结算腿的报价字段不可用**：`lastTradePrice` / `bestBid` / `bestAsk` 在结算后是残留值（实测 2026-05 与 2026-09 阶梯**所有腿**的 `last=1`，但 `outcomePrices` 显示只有一条腿 Yes=1）。→ **已结算阶梯必须用 Gamma `outcomePrices`，不要用 `lastTradePrice`**。CLOB `/book` 对已结算 token 返回 **404**（实测）。
2. **点差筛选**：[V] 近月（2026-11）阶梯点差 0.007–0.060；远月/冷门档点差更大。**建议规则**：剔除 `s_k > 0.05` 或 `bestBid_k = 0`（单边报价）的腿；若某月剔除后剩余腿的 `Σπ` 偏离 1 超过 0.05，则**整月剔除**（避免用 3 条腿重建 6 桶分布）。
3. **成交额筛选**：剔除 `volume < $1,000` 的腿（实测 2026-08 阶梯总成交额仅 $15,902，全阶梯低于量级门槛）。

**[V] 历史价格序列的三个坑**
- `prices-history?market=<Yes clobTokenId>&interval=max&fidelity=1440` **可用**（HTTP 200 [V]）；返回 `{"history":[{"t":<unix 秒>, "p":<price>}]}`。**注意 `t` 是秒不是毫秒**（实测 `t=1793376025` → 2026-11-01）。
- **`fidelity=60`（小时）实测对已结算腿仍返回数据**（2026-10 阶梯的 `>1.49` 腿返回了完整小时序列），**与票据「closed legs 在 12h 以下粒度返回空」的假设不符** [V]。→ 结论：不必依赖小时数据，但可作为交叉校验。
- **`startTs` / `endTs` 参数在本部署上返回 HTTP 400**（实测 4 种组合全部 400）→ **时间窗过滤必须客户端做**，不能靠服务端参数 [V]。
- **日频序列只有约 1 点/天**：实测一条 2026-09-30 创建的腿在 `fidelity=1440` 下只有 **14–15 个点**（=存续天数）。→ 31 条阶梯的日频历史 ≈ 数百到数千点，**完全可下载**；但「每条腿的完整历史」长度与腿的创建时间强相关，**不能假设每条腿都有同样长的历史**。

**[P] 推荐的预处理流水线（论文方法章直接采用）**

```
Step 0  阶梯识别：抓取所有含 "Temperature Increase (ºC)" 的 event；
        只保留 description 含 "mutually exclusive and collectively exhaustive" 的完整阶梯；
        剔除 "(Lower Ranges)" / "(Lower strikes)" / "(HIGHER STRIKES)" 变体。
Step 1  档位解析：从 groupItemTitle 解析出每条腿的 (下界, 上界) 与开/闭区间；
        记录 K（5 或 6）与档宽；断言档位无重叠、无缝隙、上下端开放。
Step 2  历史抓取：prices-history(fidelity=1440) 逐腿下载（token id 来自 Gamma clobTokenIds[0]，
        即 Yes 腿）；客户端按月分箱，得到每个 (月, 腿) 的中价时间序列。
        额外抓 /book 得到当期 bid/ask（仅对未结算腿）。
Step 3  报价净化：u_k(t) = (bestBid + bestAsk)/2；缺失时回退到当日 last trade，并标记 quality flag。
Step 4  费用处理：记录 f(u_k)=0.05·u_k(1−u_k)；**不从中价中减费**；
        另算 taker 全成本 c_k = u_k + s_k/2 + f(u_k)。
Step 5  一致性/选择：剔除 s_k>0.05、单边报价、volume<$1,000 的腿；
        若剔除后 Σu 偏离 1 超过 0.05 → 整月剔除。
Step 6  归一（CMC）：p_k = clip(u_k,0,1) / Σ clip(u_k,0,1)；记录 overround o = Σu − 1。
Step 7  不确定性：Dirichlet(α=1/2) 后验给出 p 的边际区间（用于 §4.4 传播）。
Step 8  参照系：把 R2/R3 的物理预报集合映射到同一档位边界 → q_{t,k}。
```

### 3.4 三层校正小结（论文可用的「偏误分解」表述）

| 层 | 成分 | 本项目的处理 | 幅度（实测量级） |
|---|---|---|---|
| L0 | 市场原始报价 | `mid_k` | 基准 |
| L1 | **点差 / 流动性楔子** | 不修正到中价以外的任何价；用中价；记录 `s_k` | **主导项**：0.007–0.060 |
| L2 | **费用楔子** | 不从中价中扣除；单列为 taker 全成本 | 次要项：0.0002–0.0047（≤ 点差的 9%） |
| L3 | **风险溢价 / 冷门偏误** | **不做事后数值修正**（Manski 不可识别）；以区间与稳健性检验呈现 | 未量化；预计尾部档最大 |

---

## 4. 生物物理链接与影子价格

### 4.1 (a) 温度异常 → NPP / 碳汇：可引用的输入

| 来源 | 内容 | URL | 本机状态 |
|---|---|---|---|
| IPCC AR6 WG1 | 陆碳汇反馈、碳循环反馈 | `https://www.ipcc.ch/report/ar6/wg1/` | **403**（本机被拒；文献可引用，文件需另寻镜像） |
| IPCC AR6 WG1 Ch.5 | 全球碳循环章节 | `https://www.ipcc.ch/report/ar6/wg1/chapter/chapter-5/` | **403** |
| Tierney et al. 2021, *Sci. Adv.* | 「Sensitivity of global terrestrial carbon sink to temperature」 | `https://www.science.org/doi/10.1126/sciadv.abe1608` | **403** |
| Tierney et al. 2020, *Science* | 「Observational constraints on the climate carbon cycle」 | `https://www.science.org/doi/10.1126/science.aaz8743` | **403** |
| ORNL Carbon Cube (Miller et al. 2019) | 1982–2016 全球 0.5° NPP 与碳汇预算栅格 | `https://doi.org/10.3334/ORNLDAAC/1671`；`https://daac.ornl.gov/cgi-bin/dsviewer.pl?ds_id=1671`；镜像 `https://figshare.com/articles/dataset/Net_Primary_Production_and_Carbon_Sinks_1982-2016/8760729` | **200 / 200 / 202** [V] |
| NASA MODIS NPP (MOD17A3 v061) | 8 天/月的 NPP 栅格（500 m） | `https://lpdaac.usgs.gov/products/mod17a3v061/` | **200** [V] |
| NOAA ERSST v5 | 海温再分析（用于季节预报/ENSO） | `https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/netcdf/` | **200** [V] |
| Copernicus C3S seasonal forecasts | 季节预报集合（R2 参照系） | `https://climate.copernicus.eu/seasonal-forecasts` | **200** [V] |
| NOAA CFSv2 | 另一个季节预报集合 | `https://downloads.psl.noaa.gov/Datasets/cfs.noaa.gov/cfsv2021/` | **连接失败（TLS 超时）** [V] |

**[L] 文献要点（引用前须核对原文与具体数值 —— 本文件不给出未经核对的系数）**：Tierney et al. 2021 给出全球陆地碳汇对温度的敏感性；IPCC AR6 WG1 Ch.5 给出「变暖削弱陆地碳汇」的定性结论与不确定度区间（对**量级**给出的置信度较低）。**本文明确不写具体数值**，因为本机无法访问原文（403）。

**[P] 本项目可辩护的生物物理形式（写进论文的假设清单）**

```
E[ΔES(ΔT)] = ΔT · ( β_NPP · V_NPP^0  +  β_C   · V_C^0 )
```
其中 `V_NPP^0`、`V_C^0` 是**基线生态系统服务流**（来自 InVEST / Carbon Cube / MOD17），`β_NPP`（%/°C）与 `β_C`（PgC 或 t$/°C）是**文献标定的温度敏感系数**，是本文**唯一**的新增自由参数，必须给区间（用文献上下界，或用 R2 集合预报回归出的经验斜率）。

**更强的设计（[P]，建议采纳）**：不要硬编码 `β`，而是用 **R2 集合预报直接标定**：
用季节预报集合中每个成员在 GISTEMP 口径下的温度异常 `T_m` 与其对应的 NPP/碳汇异常 `N_m` 做回归 → 得到经验 `β̂` 与其标准误。这就把「生物物理参数不确定性」与「预报集合不确定性」统一起来了，且**不需要访问被 403 拦截的文献数值**。**这是本项目在受限网络下最稳的路线。**

### 4.2 (b) InVEST：模型、输入与全球栅格获取

**[V] InVEST 版本与模型清单（本机实测 GitHub API）**：`natcap/invest` 最新 release = **3.20.2**，资产清单含
- `InVEST_3.20.2_sample_data.zip`（378 MB）→ `https://github.com/natcap/invest/releases/download/3.20.2/InVEST_3.20.2_sample_data.zip` **HTTP 200 [V]**
- `InVEST_3.20.2_userguide.zip`（34 MB）、`invest_3.20.2_workbench_win32_x64.exe`、`natcap_invest-3.20.2-cp3xx-*.whl`（pip 安装）**均 200 [V]**

**[V] 重要更正 —— InVEST 3.20.2 没有 NPP 模型。**
- GitHub 仓库 `src/natcap/invest/` 下的模型目录清单（实测）：`annual_water_yield, carbon, coastal_blue_carbon, coastal_vulnerability, crop_production_percentile, crop_production_regression, delineateit, forest_carbon_edge_effect, habitat_quality, hra, internationalization, ndr, pollination, recreation, reports, routedem, scenario_gen_proximity, scenic_quality, sdr, seasonal_water_yield, stormwater, urban_cooling_model, urban_flood_risk_mitigation, urban_mental_health, urban_nature_access, wave_energy, wind_energy` —— **没有 `npp`**。
- 整个仓库的 git tree（542 个条目，实测）**无任何 `npp` 或 `carbon_pool` 文件**。
- 官方模型页 `https://naturalcapitalalliance.stanford.edu/invest/models`（HTTP 200 [V]）**不含 "Net Primary Production" 字样**。
→ **票据中「InVEST 的 NPP 模型」这一前提对 3.20.2 不成立**；最接近的是 **Carbon Storage and Sequestration**（模块 `natcap.invest.carbon.carbon`，`model_id="carbon"`，userguide `carbonstorage.html`）。NPP 应改用 **MOD17A3 / CASA / Carbon Cube**。**（较早版本的 InVEST 是否曾有 NPP 模型本机未查证 → 标为未验证。）**

**[V] Carbon Storage and Sequestration 的确切输入参数（取自 `src/natcap/invest/carbon/carbon.py` 源码的 `MODEL_SPEC`）**：

| 参数 id | 含义 | 备注 |
|---|---|---|
| `workspace_dir`, `results_suffix`, `n_workers` | 通用 | |
| `lulc_bas_path` | 基线土地利用覆盖栅格（单波段，投影坐标系，米） | 所有像元值必须在碳库表中出现 |
| `carbon_pools_path` | **碳库查找表（CSV）**：每个 LULC 码对应地上/地下/土壤/枯落物四库碳量 | 模板见用户手册 |
| `calc_sequestration` | 是否计算固碳（需要基线+备选两期 LULC） | 估值模式必填 |
| `lulc_alt_path` | 备选情景 LULC 栅格 | |
| `do_valuation` | 是否做价值评估 | |
| `lulc_bas_year`, `lulc_alt_year` | 两期年份 | |
| `price_per_metric_ton_of_c` | **每公吨碳的价格**（= 影子碳价的入口） | |
| `discount_rate` | 贴现率 | |
| `rate_change` | 年变化率 | |

模型四个碳池：**aboveground biomass, belowground biomass, soil, dead organic matter**（源码 docstring 原文）。

**[V] 全球栅格的获取路径与障碍**
- 官方数据下载页 `https://naturalcapitalalliance.stanford.edu/invest/downloads`（**200** [V]）实际重定向到 `/saml/login?destination=/invest/downloads` —— **需要 Stanford 账号登录**（[V]，页面链接实测）。
- 数据说明页 `https://naturalcapitalalliance.stanford.edu/invest/downloads-data` → **404** [V]（页面结构已改）。
- → **全球 LULC 与碳库表必须自备**：例如 GLC (Global Land Cover) 或 ESA WorldCover 作为 LULC，IPCC 2006/2019 缺省碳库参数作为 `carbon_pools_path` 的内容。

**[P] 架构建议（重要）**：**InVEST 不是全球气温异常的消费者**。它是逐像元的景观模型。我们的正确用法是：
1. InVEST（或 Carbon Cube / MOD17）计算**基线**生态系统服务存量与流量（`V_C^0`、`V_NPP^0`，按区域/全球聚合）；
2. 气温异常通过**转移函数** `g(ΔT)`（由 §4.1 的 `β` 或集合预报回归得到）作用于这些基线量；
3. `price_per_metric_ton_of_c` 取 §4.3 的影子碳价。
→ 这样既保留了 InVEST 的「生物物理 × 影子价格」骨架，又避免让 InVEST 处理它无法处理的自变量。**在 4 周内，建议主案例走「全球聚合 + 转移函数」，把 InVEST 逐像元版本作为扩展/附录**（或用 sample data 做一个小的区域示范）。

### 4.3 (c) 影子碳价：可下载的序列

| 来源 | 内容 | URL | 本机状态 [V] | 程序化可得性 |
|---|---|---|---|---|
| World Bank, *State and Trends of Carbon Pricing* | 各国碳定价覆盖与价格水平 | `https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing`（**200**）；报告页 `https://data.worldbank.org/indicator/EN.ATM.CO2E.PC`（**200**） | 200 | 报告 PDF/数据页可下载 |
| World Bank Carbon Pricing Dashboard | 交互式仪表盘与底层数据 | `https://carbonpricingdashboard.worldbank.org/` | **403** | 底层 CSV/XLSX 需另寻直链 |
| World Bank API | `EN.ATM.CO2E.PC`（人均 CO₂ 排放，非碳价——**注意指标名易误用**） | `https://api.worldbank.org/v2/country/WLD/indicator/EN.ATM.CO2E.PC?format=json` | **连接被取消（TLS 超时）** | 未知 |
| RFF *World Carbon Pricing Database* | 碳定价数据库与 GitHub 源码 | `https://www.rff.org/publications/data-tools/world-carbon-pricing-database` | **403** | 声称含可下载的原始/格式化数据与 GitHub 代码 |
| `worldcarbonpricingdatabase` GitHub | 上述仓库 | `https://github.com/worldcarbonpricingdatabase` | **404** | **[V] 该路径不存在，勿在论文中引用** |
| EU ETS EUA 拍卖价 | 欧盟碳价主基准 | `https://www.eex.com/...` 多个候选路径 | **全部 404**（EEX 站点结构已变） | **[V] 未验证可下载路径** |
| Global Carbon Council | 自愿碳信用价格调查 | `https://globalcarboncouncil.org/` | **200** | 站点可达，年度价格报告需抓取 |
| Trading Economics | EUA 报价（备用参考） | `https://tradingeconomics.com/commodity/carbon` | **200** | 非官方，需谨慎引用 |

**[P] 建议的影子价格序列构造（4 周可行）**：
- **主序列 = EU ETS EUA 现货/拍卖价的公开时间序列**（需要找到可下载直链 —— **本机未验证**，作为待办 T5）。
- **备选/兜底 = World Bank *State and Trends of Carbon Pricing* 的年度全球加权平均碳价**（可程序化抓取 PDF 中的表格或仪表盘数据）。
- **区间化处理**：不用单点价格，而是用 `[EU ETS 历史 P10, 全球自愿信用价格, 当前 EUA]` 三点构造影子价区间，区间宽度直接进入 §4.4 的传播。
- **诚实标注**：若最终只能用年度值而非日度值，论文必须写明「影子碳价在月尺度上视为常数，其价格不确定性以区间而非方差形式处理」。

### 4.4 (d) 不确定性的传播

**[P] 建议的三层蒙特卡洛（M = 10,000 次）**

```
对 m = 1..M：
  1. 抽一条腿的价格扰动：u_k^{(m)} = u_k · exp(N(0, (s_k/2)^2))   （用半点差作为报价噪声尺度）
     或按 §3.3 Step 7 的 Dirichlet 后验抽 p_k^{(m)}
  2. 抽生物物理系数 β^{(m)} ~ 其文献/回归后验（正态或截断）
  3. 抽影子碳价 c^{(m)} ~ 其区间（三角分布）
  4. 计算 E[ΔES]^{(m)} = Σ_k p_k^{(m)} · ΔES(ΔT_k^{(m)}; β^{(m)}, c^{(m)})
     其中 ΔT_k 为第 k 档的代表温度（档宽不等时取档内均值或三角分布的均值）
输出：E[ΔES] 的 P5 / P50 / P95，以及
      方差分解（对 p / β / c 三个来源做 one-at-a-time 或 Sobol 分解）
```

**这一步是本论文最有价值的可交付**：它把「市场价格 → 概率 → 物理损害 → 货币价值」的**每一环的不确定性**显式列出，并**量化各环的贡献占比**——这正是「方法层新意」的具体体现（§7）。

**[P] 同时报告「分层区间」**：除综合区间外，报告
`[价格楔子主导的区间] / [生物物理主导的区间] / [碳价主导的区间]` 三个单因素区间，让读者看到**哪一环是瓶颈**。

---

## 5. 4 周最小方法流水线（可直接开工的规格）

### 5.1 代码模块与读写

| 模块 | 做什么 | 读 | 写 |
|---|---|---|---|
| `fetch_markets.py` | 抓全部温度阶梯事件与腿元数据 | Gamma `/public-search`, `/events/slug/<slug>` | `data/raw/events.json`, `data/raw/markets.csv` |
| `fetch_prices.py` | 逐腿下载历史价 + 当期订单簿 | CLOB `/prices-history`, `/book` | `data/raw/prices/<token>.csv`, `data/raw/books/<token>.json` |
| `build_ladders.py` | 档位解析、完整性校验、阶梯过滤 | 上述 | `data/interim/ladders.csv`（含 K、边界、腿序、flag） |
| `implied_distribution.py` | §3.3 Step 3–7：中价、费用、筛选、CMC 归一、Dirichlet 后验 | ladders + prices | `data/interim/implied_<month>.csv`（p_k、u_k、s_k、f_k、overround、posterior） |
| `reference_distribution.py` | 把 R2/R3 集合预报映射到同一档位 | C3S/CFSv2 + GISTEMP | `data/interim/reference_<month>.csv`（q_k） |
| `calibration_test.py` | §2.3 主/次/诊断检验 + 功效表 | implied + reference + GISTEMP | `outputs/calibration.json`, `outputs/fig_calibration.pdf` |
| `biophysical.py` | §4.1 转移函数标定与 `ΔES(ΔT; β, c)` | Carbon Cube / MOD17 / 集合预报 | `outputs/biophysical.json`（β̂、SE、R²） |
| `valuation.py` | §4.4 蒙特卡洛传播 | implied + biophysical + 碳价 | `outputs/value_interval.json` |
| `figures.py` / `tables.py` | §5.3 的三图三表 | 上述 | `outputs/fig*.pdf`, `outputs/tab*.md` |

### 5.2 数据输入清单（含本机 HTTP 状态核验，2026-11-13）

| # | 数据 | URL | 状态 [V] | 备注 |
|---|---|---|---|---|
| 1 | GISTEMP 全球陆海温指数 v4（月度异常，1951–1980 基线） | `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` | **200** | 纯文本；`Divide by 100` 得 °C；2026 年数据已到 10 月 |
| 2 | Polymarket 事件/腿元数据 | `https://gamma-api.polymarket.com/events/slug/<slug>`；`https://gamma-api.polymarket.com/public-search?q=temperature%20increase&limit_per_type=100` | **200** | `clobTokenIds`/`outcomePrices` 是 **JSON 编码字符串**，需二次解析 |
| 3 | 腿历史价格 | `https://clob.polymarket.com/prices-history?market=<YesTokenId>&interval=max&fidelity=1440` | **200** | `t` 为**秒**；`startTs/endTs` **400**，客户端过滤 |
| 4 | 腿订单簿 | `https://clob.polymarket.com/book?token_id=<YesTokenId>` | **200** | 已结算 token → **404** |
| 5 | 费用文档 | `https://docs.polymarket.com/trading/fees.md` | **200** | `fee = C×rate×p×(1−p)`；Weather rate 0.05 |
| 6 | neg-risk 文档 | `https://docs.polymarket.com/concepts/negative-risk.md` | **200** | No→Yes 转换规则 |
| 7 | InVEST 代码与样例数据 | `https://github.com/natcap/invest/releases/download/3.20.2/InVEST_3.20.2_sample_data.zip` | **200** | v3.20.2；模型 `carbon`（**无 NPP**） |
| 8 | InVEST 模型源码（输入参数） | `https://raw.githubusercontent.com/natcap/invest/main/src/natcap/invest/carbon/carbon.py` | **200** | 参数 id 见 §4.2 |
| 9 | InVEST 官方数据页 | `https://naturalcapitalalliance.stanford.edu/invest/downloads` | **200** | 需登录；`/invest/downloads-data` → **404** |
| 10 | ORNL Carbon Cube | `https://doi.org/10.3334/ORNLDAAC/1671`；`https://daac.ornl.gov/cgi-bin/dsviewer.pl?ds_id=1671` | **200** | 全球 NPP/碳汇栅格 |
| 11 | MOD17A3 NPP | `https://lpdaac.usgs.gov/products/mod17a3v061/` | **200** | 500 m，8 天合成 |
| 12 | 季节预报（C3S） | `https://climate.copernicus.eu/seasonal-forecasts` | **200** | R2 参照系 |
| 13 | 季节预报（CFSv2） | `https://downloads.psl.noaa.gov/Datasets/cfs.noaa.gov/cfsv2021/` | **连接失败** | 备选 |
| 14 | ERSST v5 | `https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/netcdf/` | **200** | |
| 15 | World Bank 碳定价 | `https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing`；`https://data.worldbank.org/indicator/EN.ATM.CO2E.PC` | **200** | |
| 16 | World Bank 碳价仪表盘 | `https://carbonpricingdashboard.worldbank.org/` | **403** | |
| 17 | Global Carbon Council | `https://globalcarboncouncil.org/` | **200** | |
| 18 | EU ETS EUA（EEX） | `https://www.eex.com/...` | **404（候选路径全失败）** | 未找到可下载直链 |
| 19 | NBER w12200 / w10359 | `https://www.nber.org/papers/w12200`；`.../w10359` | **200** | |
| 20 | Science / IPCC / EEX / ORNL / RFF 部分路径 | science.org, ipcc.ch, eex.com, data.ornl.gov, rff.org | **403 / 404** | 需另寻镜像或引用不校验 URL |

### 5.3 论文的三图三表

| 编号 | 内容 | 数据来源 |
|---|---|---|
| **图 1** | **阶梯结构与价格时间序列**：上 = 34 条阶梯的档位边界随时间（左轴：温度，右轴：档位）；下 = 一个代表性阶梯（如 2026-11）的 6 条腿中价演化 + overround 曲线 | §5.1 `build_ladders` / `implied_distribution` |
| **图 2** | **市场隐含分布 vs 物理参照分布**：上 = 若干月的并排分布（市场 p̂ vs R2 q）；下 = **平均 CDF** 的 KS 曲线（主统计量） | §2.3 |
| **图 3** | **价值区间**：横轴 = 温度异常情景，纵轴 = 服务价值变化，扇形 = §4.4 的 P5–P95；叠加各不确定性来源的贡献（stacked contributions） | §4.4 |
| **表 1** | **数据与阶梯清单**：每个月的 K、档位边界、overround、中价、点差、成交量、是否入样 | §5.1 |
| **表 2** | **校准检验结果与功效**：主检验（DM/置换）Δ 与 CI、次检验 KS 与置换 p 值、诊断（校准斜率、PIT）、以及 §2.4 的功效表 | §2.3–2.4 |
| **表 3** | **价值结果与敏感性**：P5/P50/P95 价值、β 与碳价敏感度、以及**单因素楔子分解**（点差 / 费 / 冷门偏误 / 生物物理 / 碳价各贡献多少） | §3.4 + §4.4 |

### 5.4 四周排期（4 周 × 每天约 3 小时有效工时）

| 周 | 任务 | 交付 |
|---|---|---|
| W1 | `fetch_*` + `build_ladders` + 档位解析 + 完整性校验；把 §3.3 流水线跑通 | 全部 34 条阶梯的标准化中间表（表 1 雏形） |
| W2 | 参考分布（R2/R3）+ §2.3 主/次检验 + 功效蒙特卡洛；处理 GISTEMP 首次发布值 vs 修订值的差异 | 表 2 + 图 2 |
| W3 | 生物物理：标定 β̂（用集合预报回归；Carbon Cube / MOD17 作基线）；影子碳价序列与区间 | §4.1/§4.3 产出 + 图 1 |
| W4 | 蒙特卡洛传播 + 单因素楔子分解 + 三图三表定稿 + 方法章「与已有工作差异」草稿 | 图 3 + 表 3 + 方法章草稿 |

**W1 与 W2 是关键路径**：若 W2 结束发现主检验功效不足（例如因为物理参照系拿不到），**必须立刻回退到 R1+校准斜率的降级方案并在论文里明说功效限制**，而不是拖延到 W4。

---

## 6. 未验证事项与待办（论文必须诚实标注）

| # | 事项 | 状态 |
|---|---|---|
| T1 | 阶梯口径对账：本机实测 34 阶梯 / 197 腿 / $34.4M，与票据的 31 / 249 / $45.5M 不符 | **需以统一口径重数**（可能是 public-search 召回不全 + 是否计入部分阶梯） |
| T2 | GISTEMP **首次发布值 vs 最新修订值**的差异（结算用首次发布值） | **未验证**；需比对 NASA 归档的 v4 历史版本（`https://data.giss.nasa.gov/gistemp/` 下的更新日志）或使用第三方快照 |
| T3 | 1951–1980 基线相对 pre-industrial 的偏移量（本文用「约 0.7 °C」的量级判断） | **未精确核实**；需 NASA/NOAA 官方表述 |
| T4 | Tierney et al. 2021 / IPCC AR6 的**具体数值系数** | **未获取**（403）；建议改用 §4.1 的「集合预报回归标定 β」路线绕开 |
| T5 | EU ETS EUA 价格的**可下载直链** | **未找到**（EEX 路径全 404）；备选：World Bank 仪表盘数据 / Trading Economics |
| T6 | World Bank Carbon Pricing Dashboard 的底层数据文件直链 | **未获取**（页面 403） |
| T7 | InVEST 早期版本是否存在 NPP 模型 | **未查证**（仅确认 3.20.2 无） |
| T8 | `fidelity=60` 对**全部**已结算腿是否都返回数据（仅抽测 1 条成功，与票据假设矛盾） | **部分验证** |
| T9 | Wolfers & Zitzewitz (2006) JEP 版本的 AEA 链接 | **404**；需另寻 |
| T10 | `β̂` 的具体标定结果 | **待做**（W3） |

---

## 7. 「我们的方法与已有工作有何不同」草稿（供票 09 的第 5 项决策使用）

> **[P] 草稿**
> 既有工作分三条线：(i) *prediction-market price ⇒ probability* 的经济学（Manski 2006；Wolfers & Zitzewitz 2006；Snowberg & Wolfers 2010）确立了「价格是风险调整后的加权信念、且存在冷门偏误」，但其结论是**规范性的**（「把价格当概率用，但要小心」），并不针对某一具体物理量构造可用的连续分布；(ii) *bookmaker implied distribution*（Štrumbelj 2014；Shin 1991）提供了从离散报价去 vig、还原偏误的可操作方法，但其对象是**互斥的少量结果**（体育赛事），且默认「各结果的边际独立可加」；(iii) *气候/生态服务的货币估值*（InVEST 式生物物理 × 影子碳价；NCAVES 的 SEV 货币化）给出了**损害函数与价格**，但其输入是**气候模式的模拟集合**，从不来自**市场价格**。
> **本工作新增的是这三者之间的那条链**，且链上有三处具体的方法步骤：
> 1. **一个针对 neg-risk 阶梯的、可审计的隐含分布估计器**：以「最小改动约束估计」把互斥腿的报价映射为归一的桶概率，并**显式区分「overround（成本楔子）」与「分布形状」**——我们证明（§1.3）neg-risk 结构下 `Σπ=1` 是无套利必要条件，因此 overround 的偏离只标定一个乘性因子，不改变形状；这与 bookmaker  文献中「去 vig 即得概率」的隐含假设相同，但我们在多腿气候阶梯上给出了**该假设的可检验后果**。
> 2. **一个把「价格楔子」分解到量级排序的实证结果**（§3.4）：在天气类 neg-risk 阶梯上，**点差（0.007–0.060）是费用（≤0.0047）的 3–20 倍**，且费用在中部档最大（1.25 分/股）、在尾部几乎为零。这一分解给出了「价格 → 概率」修正项的**优先级**，回答了文献中 Wolfers & Zitzewitz 只给出定性建议（「用中价、扣费」）却未给出**在真实气候阶梯上谁更重要**的问题。
> 3. **一个有功效论证的校准检验协议**（§2）：我们指出 (i) 在 ~30 个月、每步 ~6 腿的样本下，**有效独立单位是月而非腿**（按腿处理会把功效虚报约 6 倍）；(ii) 在此约束下**可检出 ≥10 pp 的任何档位偏斜与 ≥5 pp 的中间档偏斜，但无法检出尾部档 5 pp 级偏斜（需约 560 个月）**；并据此给出一个**预注册的降级路径**。已有的校准文献（如体育/选举市场的 calibration 分析）几乎从不报告功效下限，因此「我们能证明什么、不能证明什么」的显式界定本身是方法贡献。
> 此外，**不确定性传播的端到端结构**（价格噪声 × 生物物理系数 × 影子碳价，单因素分解）是把这三块文献第一次串成一条**可审计的数值链**，并明确指出哪一环是价值不确定性的主导来源。

---

## 8. 本文件引用的一手来源（URL + 本机核验状态）

| 来源 | URL | 状态 [V] |
|---|---|---|
| NASA GISTEMP v4 表 | `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` | 200 |
| Polymarket Gamma（事件/腿元数据） | `https://gamma-api.polymarket.com/events/slug/november-2026-temperature-increase-c`、`.../how-hot-will-april-2024-be`、`.../april-2025-temperature-increase-c-lower-ranges` | 200 |
| Polymarket Gamma（检索） | `https://gamma-api.polymarket.com/public-search?q=temperature%20increase&limit_per_type=100` | 200 |
| Polymarket CLOB（历史价） | `https://clob.polymarket.com/prices-history?market=115290847736381749355332982308334290517859998111881282815858378535939120676136&interval=max&fidelity=1440` | 200 |
| Polymarket CLOB（订单簿） | `https://clob.polymarket.com/book?token_id=31659364332817972495630644217931481693201203842493288657844785927537800341293` | 200 |
| Polymarket 费用文档 | `https://docs.polymarket.com/trading/fees.md` | 200 |
| Polymarket neg-risk 文档 | `https://docs.polymarket.com/concepts/negative-risk.md` | 200 |
| InVEST release 3.20.2 | `https://api.github.com/repos/natcap/invest/releases/latest` | 200 |
| InVEST sample data | `https://github.com/natcap/invest/releases/download/3.20.2/InVEST_3.20.2_sample_data.zip` | 200 |
| InVEST carbon 模型源码 | `https://raw.githubusercontent.com/natcap/invest/main/src/natcap/invest/carbon/carbon.py` | 200 |
| InVEST 模型页 | `https://naturalcapitalalliance.stanford.edu/invest/models` | 200 |
| InVEST 下载页（需登录） | `https://naturalcapitalalliance.stanford.edu/invest/downloads` | 200 |
| ORNL Carbon Cube | `https://doi.org/10.3334/ORNLDAAC/1671` / `https://daac.ornl.gov/cgi-bin/dsviewer.pl?ds_id=1671` / `https://figshare.com/articles/dataset/Net_Primary_Production_and_Carbon_Sinks_1982-2016/8760729` | 200 / 200 / 202 |
| MOD17A3 | `https://lpdaac.usgs.gov/products/mod17a3v061/` | 200 |
| Copernicus C3S | `https://climate.copernicus.eu/seasonal-forecasts` | 200 |
| NOAA ERSST v5 | `https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/netcdf/` | 200 |
| World Bank 碳定价 | `https://www.worldbank.org/en/publication/state-and-trends-of-carbon-pricing` / `https://data.worldbank.org/indicator/EN.ATM.CO2E.PC` | 200 / 200 |
| Global Carbon Council | `https://globalcarboncouncil.org/` | 200 |
| NBER w12200（Wolfers & Zitzewitz 2006） | `https://www.nber.org/papers/w12200` | 200 |
| NBER w10359（Manski 2006） | `https://www.nber.org/papers/w10359` | 200 |
| Manski (2006) *Economics Letters* | `https://doi.org/10.1016/j.econlet.2006.01.004` | 200 |
| 多档池极大熵方法（PMC） | `https://pmc.ncbi.nlm.nih.gov/articles/PMC11354004/` | 200 |
| Gneiting & Raftery (2007) 评分规则 | `https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf` | 未核（文献引用） |
| IPCC AR6 WG1 | `https://www.ipcc.ch/report/ar6/wg1/` | **403** |
| Tierney et al. 2021 *Sci. Adv.* | `https://www.science.org/doi/10.1126/sciadv.abe1608` | **403** |
| EEX EUA | `https://www.eex.com/...` | **404** |
| World Bank 碳价仪表盘 | `https://carbonpricingdashboard.worldbank.org/` | **403** |
