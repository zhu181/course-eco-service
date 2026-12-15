# 创新点查新：prediction markets → 生态系统服务估值

- 检索日期：2026-12-15
- 输入范围：`paper/presentation.md`（四创新点骨架，兼容 `paper/draft.md` 独有内容）
- 研究问题：`paper/presentation.md` 提出的四个创新点，在现有研究中如何体现、哪些是直接先例、哪些只是组件先例、哪些可借用
- 交付边界：只新增本笔记，不改 `paper/draft.md` 与 `paper/presentation.md`

**标注约定**（沿用 `research/method-core-evidence.md`，并明确本次用法）：

- **[V]** 本机实测/本仓库直接核对：如 `paper/presentation.md`、`paper/draft.md` 的原文行号与数字，`python scripts/check_all.py` 的结果
- **[L]** 文献/官方文档/公开网页：本次通过 OpenAlex、magpie 网页检索、下载 PDF 读取；未逐条复核全文的会单独注明“摘要级/题录级”
- **[P]** 我方提议/判断/建议措辞

**检索边界**：[L] 以英文同行评审文献为主，纳入高可信机构报告与预印本并标注等级；覆盖预测市场与校准、气候季节预报验证、生态/自然资本核算、反身性与保险金融四域；中文文献仅作补充。不做 PRISMA 系统综述，目标约 20–35 篇核心文献。部分出版商页面（Nature 跳转、ScienceDirect 403、Semantic Scholar 429）不可达，相关文献主要依据 DOI/OpenAlex 元数据与摘要；关键预印本（Brown 2026、Crosier 2026）、白皮书（d'Ath & Thomas 2026）与 Roulston & Kaivanto (2024b) 读取了全文。

---

## 0. 一页结论

| 创新点 | 你的主张（`presentation.md`） | 最接近先例 | 三层判定 | 新颖性风险 | 建议 |
|---|---|---|---|---|---|
| **P1 通约协议** | 基线/窗口/指数/分布形态四件事显式声明；价格→隐含分布（不插值）→校准（带样本量边界）→情景加权→价值区间 | Schurer 2017；Manrique-Suñén 2020；Brown 2026；d'Ath & Thomas 2026 | 四要素各有充分**组件先例**；合并为面向“预测市场→ES 估值”的协议未检到**直接先例** | **中高**（若主张“首次提出通约/可比性”）；**中**（若限定为四要素协议） | 放弃“首次发现口径影响结论”式主张，改说“把分散的口径选择合并为可审计协议” |
| **P2 功效表与噪声下限** | 独立单位是月 N=30 不是≈180 腿；实测噪声 0.492/0.408；只能排除 >20pp 系统失准；不插值 | Wilks 2010；Ferro 2007；Riley 2021；Brown 2026；Kagan & Baiocchi 2026 | 统计工具全是成熟**组件先例**；“月级+实测噪声+公开功效表”未检到直接先例 | **中**（方法不新，应用与边界主张是增量） | 明确“不提出新检验统计量”，贡献是功效边界与反过度声明 |
| **P3 接口地图与终止条件** | 十族 A–J、三道闸门；只有 J 闭合；F 族 0 命中；A/C 终止；G 仅样板 | d'Ath & Thomas 2026（概念）；Roulston & Kaivanto 2024a（气候市场）；Harrison 2018；Barton 2017 | 概念层有**直接先例**（白皮书，未同行评审）；十族三闸门+终止条件+否定证据未检到直接先例 | **高**（若说“首次提出用预测市场做自然风险/生态估值”）；**中**（限定为系统接口地图） | 必须正面引用并区分 d'Ath & Thomas 2026；把自己的新意压在“地图+闸门+真实平台否定证据” |
| **P4 两本账与反身性** | 预测/预期/反身三种读数；Δ=[V(e)−V(s)]+R(e)；P1–P4；只估计信念分量 | Roulston & Kaivanto 2024b（circularity）；MacKenzie 2006；Beckert 2016；Nechepurenko 2026；Maechler & Boisvert 2023；Kousky 2019/2024 | 理论/相邻先例强；特定“生态系统服务两本账”框架未检到直接先例 | **中**（概念综合）；若声称实证识别则**高** | 只作概念/命题贡献，明确 R(e) 未识别；不要声称“首次发现反身性” |

**总体判断 [P]**：四个点里，**没有一个是“完全新问题”**；真正可辩护的新颖性在“把现有组件装成一条可审计链，并用真实市场数据执行、报告边界和否定证据”。最需要主动引用和区分的三篇是：

1. **d'Ath & Thomas (2026)**：已直接提出用 prediction markets 做 nature-related risk 的“outcome-based validation”，并给出 Forecast Fidelity Index（Brier/CRPS、基线预声明、block bootstrap CI、horizon 加权）。这是对 P1/P3 概念层最直接的白皮书先例（非同行评审、无真实市场实证、无 ES 货币化链）。
2. **Brown (2026, EarthArXiv 15351)**：用 ForecastEx 美国 24 站日最高温阶梯重建分布并做 CRPS/可靠性/校准斜率比较；已处理“阶梯→分布→校准/显著性”，直接压到 P1/P2。
3. **Roulston & Kaivanto (2024b, PLoS ONE)**：明确讨论气候预测市场中的 circularity（预测↔减排政策），并把 joint-outcome 市场作为解法；直接相邻 P4 的“预测影响现实”机制。

**最需要收窄的三处表述 [P]**（本次不改原文）：

- `paper/draft.md:49` “而这恰是既有文献都未处理的部分”——过强；Brown 2026 已处理验证对齐/提前期，d'Ath & Thomas 2026 已处理自然风险预测市场与基线预声明。
- `research/method-core-evidence.md:72` “把多腿互斥契约转成连续隐含分布的规范做法……仍缺少成熟文献”——需更新：2026 年已有 Brown 2026（PAVA 单调化、不插值）与 Crosier 2026（档内均匀铺开）两篇预印本；可写“同行评审的成熟文献仍薄”，不能写“仍缺少”。
- 任何“首次提出用预测市场服务自然风险/生态估值”的表述——已被 d'Ath & Thomas 2026（概念）与 Roulston & Kaivanto 2024a（气候市场）覆盖；改为“首个用真实市场数据系统检验十类 ES 接口并报告终止条件与否定证据的研究”。

---

## 1. 口径对照：presentation 四创新点 vs draft 四项贡献

| `paper/presentation.md`（答辩稿，119–143 行） | `paper/draft.md` §1.2（34–43 行） | 关系 |
|---|---|---|
| 1 通约协议（四要素声明 + 五步链） | 1 通约协议（§3.3、§4.3） | 基本对应 |
| 2 功效表与噪声下限（N=30 月、σ、>20pp、不插值） | 2 档位层面校准检验及功效边界（§3.4、§4.2） | 对应；draft 更强调统计边界 |
| 3 接口地图与终止条件（十族三闸门、J/F/A/C/G） | 3 端到端服务链与十条接口可测性地图（§4.4、§4.6） | 对应；presentation 加了“终止条件”表述 |
| 4 两本账与反身性（三种读数、Δ、P1–P4） | 4 货币化层否定证据（24 检索词、400 去重事件、描述级真实命中 0；§2.2、§4.6） | **不对应**：draft 第 4 项是 F 族否定证据；两本账/反身性在 draft §5.3（434–466 行）作为讨论与命题，不在 §1.2 四项正式贡献内 |

**答辩口径建议 [P]**：

- 若评委按 `paper/draft.md` 看，正式贡献是“通约协议 / 校准功效 / 服务链+接口地图 / 货币化层否定证据”；两本账是**讨论层的概念延伸**，不是第四项实证贡献。
- 若按 `presentation.md` 讲，必须在第 4 点明确一句：“这一项是概念框架与可检验命题，不是已识别的实证结果；本文只估计了第一本账的信念分量。”（`paper/presentation.md:141-143` 已有此边界，答辩时不要丢）
- 建议统一成“3 项方法/实证贡献 + 1 项概念贡献（讨论）”，并在幻灯片上把 F 族否定证据并入第 3 项作为其“终止条件/否定证据”的输出，避免“到底四项还是五项”的追问。

---

## 2. 检索方法（可复现记录）

**工具与通道 [V]**：

- magpie-web-search：`magpie-web-search__web_search` / `web_fetch`（经 `mcp__magpie__run_code` 批量调用）
- OpenAlex API：`https://api.openalex.org/works?search=...&per_page=...&select=title,publication_year,doi,cited_by_count,primary_location`；DOI 取摘要脚本在 `C:\Users\30922\AppData\Local\Temp\oa_fetch.py`（本机临时文件）
- 下载并读取 PDF：d'Ath & Thomas 2026 白皮书；Brown 2026（EarthArXiv 15351）；Crosier 2026（arXiv:2609.23969）；Roulston & Kaivanto 2024b（PLoS ONE 网页全文）
- 失败通道：Semantic Scholar API 返回 HTTP 429；Nature 文章跳转登录；ScienceDirect 部分页面 403；ResearchGate 超时

**代表性检索式 [L/P]**：

- 预测市场 × 生态/自然资本：`prediction market "ecosystem services"`、`prediction market biodiversity`、`prediction market "natural capital"`、`prediction market "nature-related risk"`、`prediction market "environmental policy" outcomes`
- 气候预测市场与校准：`prediction market "climate risk"`、`prediction market temperature calibration`、`prediction market ENSO hurricane`、`Kalshi calibration`
- 预报验证与功效：`Brier score "serial dependence" sampling`、`"sample size" probabilistic forecast calibration`、`"minimum sample size" calibration prediction model`、`"effective sample size" forecast verification`、`"seasonal forecast verification" choices`
- 基线/窗口/指数：`"pre-industrial baseline" 1.5°C probability`、`"reference climatology" drought index`、`"verification" "S2S" climate services`
- 生态服务方法/核算：`"ecosystem service" valuation "decision tree"`、`"information gap" ecosystem service appraisal`、`flood regulation ecosystem service avoided damage`、`natural capital accounting performativity`
- 反身性/保险：`prediction market reflexivity`、`"performative predictions"`、`"self-fulfilling prophecy" prediction`、`insurance climate risk feedback`

**纳入/排除**：核心 35 篇以英文同行评审为主（2015–2026），保留领域奠基文献（MacKenzie 2006、Beckert 2016 等）；预印本/工作论文/白皮书只在其为“最接近先例”时纳入核心并标注等级；不纳入博客、新闻稿与非专业二手报道作为核心证据。

---

## 3. 创新点 1：通约协议（基线 / 窗口 / 指数 / 分布形态）

### 3.1 你的主张（原文事实）

[V] `paper/presentation.md:119-143`：

- 四件事显式声明：**基线、窗口、指数、分布形态**；“缺一数字差一个量级”，“不翻译，就没法比”。
- 五步流程：**价格 → 隐含分布（不插值）→ 校准（带样本量够不够的边界）→ 情景加权 → 价值区间**。
- [V] `paper/presentation.md:155-157`：Metaculus 12 个候选配对无一可直接比；错配正落在四项（基线：工业化前 vs 1951–1980；窗口：年/周 vs 月；指数：周 Niño3.4 海温异常/峰值 RONI/命名风暴 vs 飓风；分布形态：连续预测分布 vs 互斥档位）。
- [V] `paper/draft.md:133-146` 给出通约协议表与四类变换；`paper/draft.md:412-420` 将其作为相对既有文献的增量之一。

### 3.2 现有研究怎么体现

**直接先例**：**未检到**把“基线/窗口/指数/分布形态”四要素合并成一套面向“预测市场→生态系统服务估值”的显式协议，并用量化表（12/12 错配、六倍功效差）检验的同行评审研究。最接近的直接概念先例是 d'Ath & Thomas (2026) 的 **Forecast Fidelity Index (FFI)** [L-全文]：要求 baseline 事前声明并版本锁定（事件率→climatology；状态量→persistence/no-change；政策结果→historical enactment frequency；或当前 approved method），并用 Brier/CRPS、reliability diagram、block bootstrap CI、horizon 加权来组织验证。但它是 42 页白皮书（非同行评审），未提出四要素 ES 协议，也未做真实市场实证。

**组件先例（四要素逐项）**：

- **基线**：Schurer et al. (2017) 显示，Paris 协议未定义 pre-industrial；在 RCP2.6 下，世纪末超 1.5°C 的概率随基线定义在 **61%–88%** 之间变化，RCP4.5 也高度依赖基线 [L-摘要]。Oruç et al. (2026) 以土耳其 26 个流域为例，说明 SPI 等标准化干旱指数在气候变化下不唯一，除非明确并论证参考气候期（reference climatology）[L-摘要]。官方口径方面，WMO 气候常年值基准已更新为 1991–2020 [L-网页]。
- **窗口/提前期/验证选择**：Manrique-Suñén et al. (2020) 系统展示 S2S 预报验证中的设置选择（baseline、窗口等）会影响评分，并讨论其对气候服务含义 [L-摘要]。Brown (2026) 同时报告 absolute lead（到当地午夜）和 relative lead（到观测最高温），并对每个系统按其自身真值标准评分、按系统特定发布延迟（1.6–9.6 h）对齐 issue time [L-全文]。Weisheimer & Palmer (2014) 强调季节预报的“好”首先是概率可靠性，是预报型决策的必要条件；其“30 年”是气候尺度，**不是**你的 N=30 个月样本，引用时不要混 [L-摘要]。
- **指数/分类/术语**：Vári et al. (2022) 区分洪水调节服务的两种机制（全流域洪水预防 vs 河道内洪水减缓），指出现有主流 ES 分类对机制识别不一致 [L-摘要]。La Notte et al. (2016) 指出 ES 分类的两大问题：概念/术语/定义不一致，以及过程与终端收益、流量与资产的混淆 [L-摘要]。Wong et al. (2014) 讨论从生态特征到最终 ES 的数据缺口与 benefit transfer 的数据有效性 [L-摘要]。Potschin-Young et al. (2017) 把概念框架视为“simplify thinking / structure work / clarify issues / common reference point”的公共参照 [L-摘要]。
- **分布形态**：Brown (2026) 用 PAVA（pooling adjacent violators）把相邻 strike 独立市场价格强制单调，在最低/最高 strike 处闭合，median 取价格阶梯过 50c 的温度向上取整；**不使用插值** [L-全文]。Crosier (2026) 明确把每档 bid–ask midpoint 当作概率质量并**在档内均匀铺开**，open tails 以 τ=0.55 几何衰减覆盖后续 15 个整数度；并做流动性筛选（≥3 个报价区间、spread ≤50c、midpoint 之和在 1 的 ±30% 内，保留 86%）[L-全文]。因此“不插值”是**设计选择**，不是方法新颖性；真正的差别是你直接用离散档位概率做情景权重，而不是重建连续分布。
- **ES 方法选择与信息缺口**：Harrison et al. (2018) 的 decision tree 帮助结构化、合理化 ES 评估方法选择，并与其他 guidance 链接 [L-摘要/highlights]。Turner et al. (2010) 提出生态系统估值序贯决策支持系统与质量评估问题 [L-题录/摘要]。Barton et al. (2017) 的 information gap hypothesis 基于累计不确定性；26 个案例、80 次 ES appraisal 显示：决策情境对 accuracy/reliability 要求越高且方法不确定性越高，方法被使用的概率越低；信息成本不能解释这一缺口 [L-摘要]。
- **自然资本核算的执行落差**：Maechler & Boisvert (2023) 讨论自然资本核算的“愿景—执行”脱节及技术/概念/本体障碍，直接连接 performativity 与自然资本核算 [L-摘要]。这可以支撑你“协议不只是技术表，还涉及可比性与执行”的说法。

**邻近可借用**：Dawkins et al. (2023) 关于气候风险平台的多源选择（hazard 数据源、exposure、vulnerability）与主观性/敏感性评估 [L-摘要]；Vincent et al. (2018) 关于 co-produced climate services 的理论与实践 [L-摘要]；Plummer (2009) 关于 benefit transfer 的潜力与陷阱（地点对应性最关键）[L-摘要]。

### 3.3 判定、风险与最接近文献

- **三层判定**：组件先例充分；**协议打包本身无直接先例**，但“可比性/口径选择影响结论”这一母题已有大量研究。
- **新颖性风险**：**中高**。如果表述成“首次提出通约/口径必须一致”，审稿人会用 Schurer 2017、Manrique-Suñén 2020、Brown 2026 直接反驳；如果限定为“面向 prediction-market → ES 估值链的四要素显式协议 + 可审计实现”，风险降为**中**。
- **最接近的 3 篇**：
  1. **Schurer et al. (2017)**：证明基线选择能把同一情景的概率结论从 61% 改到 88%——你四要素中“基线”的最强证据。
  2. **Manrique-Suñén et al. (2020)**：验证设置选择对评分和气候服务解释的影响——你“窗口/验证口径”的直接方法论先例。
  3. **Brown (2026)**：阶梯价格→单调分布→CRPS/可靠性/校准斜率，并做跨系统对齐——同时压到 P1 的“分布形态/窗口”和 P2。
  4. （概念层必引）**d'Ath & Thomas (2026)**：FFI 的 baseline 预声明与版本锁定。

### 3.4 建议措辞

**中文（答辩/引言）**：

> 既有研究已经分别证明：基线选择会改变气候概率结论（Schurer et al., 2017），验证窗口与提前期会改变评分（Manrique-Suñén et al., 2020），指数定义会改变服务机制的识别（Vári et al., 2022），分布重建方式也会影响概率解释（Brown, 2026; Crosier, 2026）。本文不主张首次发现这些口径效应；我们的增量是把它们合并为四项显式声明，并嵌入从市场价格到服务价值区间的可审计链。据检索，尚无同行评审研究给出面向预测市场—生态系统服务估值接口的同类协议；d'Ath & Thomas (2026) 的 FFI 在基线预声明与版本锁定上已有相近要求，但未覆盖四项要素及 ES 服务层。

**英文（paper 句式）**：

> Prior work has shown that baseline choice, verification window, index definition, and distribution reconstruction each change probabilistic conclusions (Schurer et al., 2017; Manrique-Suñén et al., 2020; Vári et al., 2022; Brown, 2026). We do not claim these individual effects as new. Our contribution is to consolidate them into four explicit declarations and embed them in an auditable chain from market prices to ecosystem-service value intervals. To our knowledge, no peer-reviewed study provides a comparable four-element commensuration protocol at the prediction-market/ecosystem-service interface; d'Ath & Thomas's (2026) Forecast Fidelity Index also requires pre-declared and version-locked baselines, but does not address the four-element service-valuation chain.

### 3.5 答辩问答

- **“基线/窗口/指数不都是气候验证的标准操作吗？”** 是，所以本文不把单个要素当新发现；贡献在集成、跨域翻译与可审计性。引用 Schurer 2017 与 Manrique-Suñén 2020 即可显示你熟悉组件文献。
- **“为什么强调‘不插值’？”** 这是为了避免在档内凭空分配概率质量、把档间分歧抹平；Brown (2026) 同样不做插值，而 Crosier (2026) 选择档内均匀铺开。两种都是合理设计，本文选择直接以离散档位概率作情景权重，并承认这会牺牲档内分辨率。
- **“12 个 Metaculus 配对都不可比，能说明什么？”** 说明“有预测市场”不等于“能直接接到你的估值链”；四项错配是接口工作的核心成本，不是边角问题。但它是检索时点的样本，不能外推为所有平台永远不可比。

---

## 4. 创新点 2：功效表与噪声下限

### 4.1 你的主张（原文事实）

[V] `paper/presentation.md:124-132`、`paper/draft.md:148-164`：

- 独立单位是**月 N=30**，不是合约腿（≈180 腿）；按腿报显著性会虚高约 **6 倍**。
- 噪声从配对差实测：市场 vs 持续性 **0.492**；市场 vs 气候学 **0.408**。
- N=30 只能排除 **>20pp** 的系统失准，不能证明“校准良好”。
- 50% 档位上：5pp 需 N≈689，10pp 需 N≈157；10% 档位上 5pp 需 N≈1.2 万；最小可检出 Brier 0.2515，约等于主档 ≈50% 概率的 20.8pp。
- 不插值（插值会抹平档间分歧、美化校准）。
- 关键外围数字 [V] `paper/presentation.md:175-199`：四臂 Brier 市场 0.296、持续性 0.885、C3S 0.866、季节气候学 1.947；配对置换 p=5.0×10⁻⁵（vs 气候学）、1.0×10⁻⁴（vs 持续性）；26/30 优于持续性、27/30 优于 C3S；众数命中 25/30=83%；平均落档概率 0.662；40 组敏感性配置仅 2 组 Brier 偏移 >0.05。
- 回测口径 [V]：28/30 首发快照月合约截止早于真值公布（中位 12.4 天，最大 64.3 天）；GISTEMP 首发版可重建 28/30，用当前文件回测会误判约 20%。

### 4.2 现有研究怎么体现

**直接先例**：**未检到**“以月为独立单位 + 用配对差实测噪声下限 + 公开 N=30 功效表”的同类制品，尤其没有把它写成“只能排除 >20pp”这种反过度声明的形式。Brown (2026) 与 Kagan & Baiocchi (2026) 的市场校准文献都不使用“月级功效表”这一交付物。

**组件先例（统计方法全部成熟）**：

- **序列相关与抽样分布**：Wilks (2010) 指出，序列相关会改变 Brier/BSS 的抽样性质；一个“足够好”的预报自身会自相关（接近完美时预报场与观测相似），并给出解析/模拟的抽样分布与检验含义 [L-摘要]。这直接支撑你“不能把月内互斥腿当独立样本”。
- **两系统比较与显著性**：Ferro (2007) 比较二元事件概率预报的 Brier score，提出考虑集合大小影响的估计量与置信区间 [L-摘要]。DelSole & Tippett (2014) 指出，比较两个预报系统时常用显著性检验若用共同样本/观测而未计样本估计相关性会失效，检验偏向“无差异”，偏差可由少量参数刻画 [L-摘要]。Ferro & Fricker (2012) 指出标准 Brier 分解在大样本下有偏（reliability 高估、uncertainty 低估、resolution 可高/低估），提出小偏差新分解 [L-摘要]。
- **样本量与校准精度**：Riley et al. (2021) 讨论二分类预测模型外部验证的最小样本量，目标是精确估计 calibration（O/E、校准斜率）、discrimination（C-statistic）与 clinical utility（net benefit），指出现有验证研究样本普遍太小 [L-摘要]。这是“为校准指定精度反推样本量”的最直接一般统计先例。
- **预测市场校准的实证**：Page & Clemen (2012) 用大样本交易价显示，距离到期时间越长 favorite-longshot bias 越强，短期限校准较好、长期限偏差 [L-摘要]。Kagan & Baiocchi (2026) 用 Kalshi 2021–2026 年全量 2,324,833 个市场、11 类，发现聚合上临近结算时校准极好；校准随交易量、独立交易者数近单调改善；高关注类别（Economics）优于信息发现期短的类别（Mentions）；首次用“事件实际发生时间”而非 closing timestamp 重标到期时间，改善了 Sports/Elections 校准 [L-摘要/网页]。Brown (2026) 报告 market ladder 的 reliability mean abs diff 0.027、logistic calibration slope 1.23 [1.19,1.27]（favorite-longshot 方向），集合系统 slope<1、过度自信；用 7-day block bootstrap 1,000 次、Holm 校正 25 个 series [L-全文]。
- **白皮书层面的验证协议**：d'Ath & Thomas (2026) 的 FFI 用 Brier/CRPS、reliability diagram、resolved markets 的 block bootstrap 95% CI，并设最低流动性、参与人数、已结算市场数门槛；提出 horizon-weighted 汇总 [L-全文]。
- **其他可借用技术（补充）**：Arnold et al. (2023) 的序贯 e-value 校准检验；Strähl & Ziegel (2017) 的 cross-calibration；Mason (2004) 对气候学参考标准的讨论（补充题录）。

**这对你的定位意味着什么 [P]**：

- 你不能说“首次做预测市场校准”或“首次做预报验证功效分析”——Brown 2026、Kagan & Baiocchi 2026、Wilks 2010、Riley 2021 都已覆盖。
- 你的可辩护增量是：**把有效样本单位从“腿”纠正为“月”，用配对差实测噪声下限，并把“能排除/不能排除什么”写成公开表**。这是一个“审计与边界”贡献，不是统计方法贡献。
- 你与 Brown 2026 的差别：Brown 有 5,405 location-days 的日级样本，能报告 reliability/calibration slope 并以 7-day block bootstrap 做显著性；你有 30 个月度事件，样本小得多，所以只能报告 >20pp 的粗边界。**这是诚实的边界，不是缺陷**；但要主动说“我们的样本量决定了我们只能做这种级别的检验，因此我们把它写成功效表而不是校准好坏的结论”。

### 4.3 判定、风险与最接近文献

- **三层判定**：统计方法全部是组件先例；**“月级+实测噪声下限+公开功效表”未检到直接先例**。
- **新颖性风险**：**中**。风险不在“别人做过同样的功效表”（检索未见），而在审稿人认为“这只是标准 power analysis 的应用，不足以称创新”。应对：把贡献表述为“对既有预测市场文献过度声明的一次可复现纠正”，并强调功效表是**方法产出**而非附属说明。
- **最接近的 3 篇**：
  1. **Wilks (2010)**：序列相关下 Brier/BSS 的抽样性质——你“月而非腿”的理论基础。
  2. **Riley et al. (2021)**：为校准精度反推最小样本量——你的功效表在一般统计中的同构先例。
  3. **Brown (2026)**：预测市场日温度阶梯的 CRPS/可靠性/校准斜率与 block bootstrap——最接近的预测市场验证实证；也说明你的 N=30 与他的 5,405 location-days 之间的样本差距。

### 4.4 建议措辞

**中文**：

> 本文不提出新的检验统计量。已有研究已说明序列相关下的 Brier 抽样性质（Wilks, 2010）、两系统比较的显著性陷阱（Ferro, 2007; DelSole & Tippett, 2014）以及按校准精度反推样本量的原则（Riley et al., 2021）；近期市场校准研究也已在百万级市场（Kagan & Baiocchi, 2026）和日温度阶梯（Brown, 2026）上报告可靠性。本文的增量是把有效独立单位从合约腿改为月，用配对差实测噪声下限（0.492/0.408），并公开 N=30 个月样本的功效表：它只能排除约 >20pp 的系统失准，不能证明校准良好。这个“只能说什么、不能说什么”的边界本身就是我们的方法产出。

**英文**：

> We do not propose a new test statistic. Prior work establishes the sampling behavior of the Brier score under serial dependence (Wilks, 2010), the pitfalls of comparing forecast systems (Ferro, 2007; DelSole & Tippett, 2014), and sample-size requirements for precise calibration estimates (Riley et al., 2021); recent studies also report calibration for millions of markets (Kagan & Baiocchi, 2026) and daily temperature ladders (Brown, 2026). Our contribution is to treat months rather than contract legs as the independent unit, measure the noise floor from paired differences (0.492/0.408), and publish a power table showing that N=30 can only rule out miscalibration on the order of >20 percentage points. Making the limits of the claim explicit is itself the methodological contribution.

### 4.5 答辩问答

- **“这不就是标准功效分析？”** 是标准工具，但本文做的是纠偏：按腿报显著性会把功效虚高约六倍，导致“市场校准很好/打败预报中心”的过度声明。功效表是对这类声明的审计，不是新统计理论。
- **“N=30 太少，为什么还要做？”** 正因为少，才要公开功效边界；如果只报 p<0.05 而不报“只能排除 >20pp”，就是误导。样本量是数据可得性的约束，不是可以靠统计技巧掩盖的。
- **“为什么不用 180 腿增加样本量？”** 同一事件下的互斥档位不独立，腿级样本量是伪重复；月级配对差才对应独立信息单位。
- **“不插值是不是为了美化结果？”** 恰恰相反：不插值是避免在档内编造分布；Crosier (2026) 选择档内均匀铺开，Brown (2026) 不做插值，两种做法应作为设计选择比较，而不是当作新颖性主张。

---

## 5. 创新点 3：接口地图与终止条件

### 5.1 你的主张（原文事实）

[V] `paper/presentation.md:133-139`、`paper/draft.md:350-410`：

- **十族 A–J** 候选服务接口；每族最多一条主张；**三道闸门**：真值能否重放、价格有无信息、能否撑起主线。
- **只有 J 族闭合**：城市日最高温 → 高温健康损害与降温；47.59M vs 47.95M USD/城市·日（同量级）；气候学低估约 27%；用市场分布算损害误差 11.59M vs 气候学 26.62M USD/城市·日。
- **F 族 0 命中**：24 条检索词、400 个去重事件、描述级真实命中 0；阳性对照：平台鸡蛋价格阶梯单事件成交 >32 万美元，说明主题缺失不是平台能力缺失。
- **A 族雨洪**：6 个月 / 1 inch 滞蓄的毛避免损失 350,578 美元可估，但分母（服务面积、资产存量）未定义，服务流现值算不出（只能报上界）。
- **C 族坡地**：地震周计数有信息，但缺损失函数。
- **G 族空气质量**：4 城 / 95,330.54 美元，真值 4/4；但嵌套单调性 9/16 违反、无事件前读法，仅服务侧接口样板。
- **Metaculus 迁移** [V] `paper/presentation.md:155-157`：12 个候选配对无一可直接比（四类错配）；API 需账号令牌，聚合历史需 Unrestricted，条款禁止未许可引用/再分发，只写题号/标题/URL。

### 5.2 现有研究怎么体现

**直接先例（概念层）**：

- **d'Ath & Thomas (2026)** [L-全文]：直接把 prediction markets 用于 **nature-related risk / outcome-based validation**。它提出把“测什么”转向“结果是否发生”，用 FFI 做可证伪的绩效问责，并给出用例：巴西 Cerrado 农林恢复、沿海生态系统风险的贷款敞口、biodiversity credit 诚信（长期生物多样性结果合约 + θ=0.75 发行阈值）、保险创新（CFAN/Arbol 参数保险，连接到 mangrove integrity / forest cover / soil health）、IPLC 参与与 FPIC/CARE。也提到监管障碍（CFTC/MiFID II、操纵/利益冲突、开发商或发行方押自己）并明确“prediction market outcomes must be treated as informational inputs, not substitutes for democratic deliberation, policy accountability, or scientific judgement”。**它没有**：十族系统地图、三道闸门、终止条件、真实平台的 F 族零命中检索与阳性对照、J 族的 ES 损害链实证。它是**概念/项目设计层最直接先例**（非同行评审、42 页白皮书）。
- **Roulston & Kaivanto (2024a, BAMS)** [L-摘要/网页]：分析过去 5 年 **24 个气候相关预测市场**——英国月温度/降雨、ENSO 指数、大西洋飓风活动、英国小麦单产；期限 2–12 个月；专家/团队受邀、无报名费但绩效现金奖励；AMM 解决低活跃问题；论证市场聚合信息可产生概率预报、价格在条件下可解释为概率 [L]。这覆盖了你 J 族“温度阶梯”之外的多类气候市场，但它做的是**风险预测**，没有接生态系统服务估值/损害函数。
- **Roulston & Kaivanto (2024b, PLoS ONE)** [L-全文]：提出 joint-outcome 市场处理“预测↔减排政策”的 circularity；测试英国月降雨/温度市场；指出长期预报存在信息不对称（用户无法用历史记录判断提供者能力）[L]。是 P4 的直接理论相邻，也是 P3 的“市场设计”组件。
- **Hsu (2011)** [L-摘要，补充题录]：较早提出用 prediction market 组织气候科学、产生更可信的气候评估；偏政策提议，不是 ES 估值实证。
- **Brown (2026)** 与 **Crosier (2026)** [L-全文]：日最高温预测市场阶梯的概率重建与准确性比较（ForecastEx 24 美国站 / Kalshi 7 城），说明“市场阶梯→分布”在温度上是可行的；但二者没有把温度分布接到健康损害/降温服务价值。这为 J 族提供了**输入侧**的直接方法先例，也意味着 J 族的新意主要在“下游损害链闭合”，而非“温度市场可预测”。

**组件先例（闸门与各服务族）**：

- **方法选择/可测性框架**：Harrison et al. (2018) 用 decision tree 选择 ES 评估方法，强调方法目标不同、需结构化与合理化选择 [L-摘要/highlights]；Turner et al. (2010) 的序贯决策支持与质量评估 [L]；Barton et al. (2017) 的 information gap hypothesis（决策要求越高、方法不确定性越高，方法使用概率越低）[L-摘要]。这些是你“十族地图/闸门”在 ES 方法学侧的相邻框架，但它们不是用预测市场价格做接口筛选。
- **雨洪 / A 族**：Vári et al. (2022) 区分洪水预防 vs 洪水减缓两种机制，指出分类不一致 [L-摘要]；Gallay et al. (2021) 用“避免损害成本”货币化雨洪保护服务（斯洛伐克 Čierny Hron 流域），强调共同分母与权衡 [L-摘要]。这直接对应你 A 族的“毛避免损失可估、分母未定义”的边界；也说明避免损害成本法本身不是新方法。
- **热健康 / J 族**：Botzen et al. (2020) 估计荷兰未来高温死亡经济成本，区分年龄、温度死亡时滞、人口变化、城市热岛；热日 4.6%/°C、冷日 2.1%/°C；老年人更脆弱 [L-摘要]。Huber et al. (2017) 警示当前净收益损害函数对冷/热死亡的设定问题 [L，补充题录]。这为 J 族的损害函数提供直接组件先例；你的新意在把市场隐含温度分布作为情景权重并显示误差差异，而不是首次做高温健康损害货币化。
- **F 族/服务定价与合约**：Carriquiry & Osgood (2011) 建立“投入选择—概率季节预报—保险”模型，指出预报可能削弱保险，但适当设计合约可产生协同 [L-摘要]；Coughlan de Perez et al. (2015) 讨论 forecast-based financing：DRR 传统偏长期预防/灾后响应，极端天气预报到灾害之间的窗口可用于提前行动，但存在障碍 [L-摘要]。这两篇是你 F 族“服务定价/合约接口”的相邻先例，但它们不是预测市场价格，也不自己做平台事件检索。
- **气候风险平台与不确定性**：Dawkins et al. (2023) 指出气候风险平台需在 hazard 数据源、exposure、vulnerability 间做选择，选择有主观性，应评估替代方案与敏感性 [L-摘要]。可支撑“接口地图必须显式列出选择与终止条件”。

**邻近可借用**：Wong et al. (2014) 关于生态特征→最终服务的数据缺口与 benefit transfer 有效性 [L-摘要]；Dawkins et al. (2023) 的平台选择与敏感性 [L-摘要]；Plummer (2009) 的 benefit transfer 陷阱 [L-摘要]；d'Ath & Thomas (2026) 的 IPLC/FPIC、数据主权/伦理讨论 [L-全文]。

### 5.3 判定、风险与最接近文献

- **三层判定**：
  - **直接先例（概念）**：d'Ath & Thomas (2026) 的 nature-related risk prediction markets；Roulston & Kaivanto (2024a) 的 24 个气候市场（但不接 ES 估值）。
  - **组件先例**：ES 方法选择/信息缺口（Harrison 2018、Barton 2017、Turner 2010）；雨洪避免损害成本（Gallay 2021、Vári 2022）；热健康损害函数（Botzen 2020）；预报触发金融/保险（Carriquiry & Osgood 2011、Coughlan de Perez 2015）；温度市场分布（Brown 2026、Crosier 2026）。
  - **“十族接口地图 + 三道闸门 + 每族终止条件 + 真实平台否定证据（F 族 0 命中含阳性对照）”**：**未检到直接先例**。
- **新颖性风险**：
  - 若主张“首次提出用预测市场做自然风险/生态估值”——**高风险**，d'Ath & Thomas 2026（甚至 Roulston 2024a 的气候市场）已在概念层覆盖。
  - 若限定为“首个系统化、经验执行、带终止条件的预测市场—ES 接口可测性地图”——**中高/中**；风险取决于你是否把“终止条件/否定证据”写足，因为这是白皮书没有的。
- **最接近的 3 篇**：
  1. **d'Ath & Thomas (2026)**：概念上最接近；必须引用并明确差异（白皮书 vs 系统地图+实证；FFI vs 十族三闸门+终止条件）。
  2. **Roulston & Kaivanto (2024a)**：最接近的气候预测市场实证（24 个市场）；但只做风险预测，不接 ES 估值。
  3. **Harrison et al. (2018)**（或 Barton et al. 2017）：ES 方法选择/信息缺口的相邻框架；说明“选择方法”本身有先例，你的新意在“用真实价格数据把可测性变成可证伪闸门”。

### 5.4 建议措辞

**中文**：

> 预测市场已被提议用于气候结果与自然相关风险的预测和验证（Hsu, 2011; Roulston & Kaivanto, 2024a, 2024b; d'Ath & Thomas, 2026），生态系统服务评估也已有方法选择框架与信息缺口研究（Turner et al., 2010; Barton et al., 2017; Harrison et al., 2018）。本文不主张首次提出“用预测市场服务自然风险或生态估值”；我们的增量是给出十族接口的可测性地图、三条闸门与终止条件，并用真实平台检索与案例执行它，报告 F 族零命中（含阳性对照）以及 A/C/G 族的部分闭合与终止边界。据检索，未见同类系统化接口地图与终止规则；d'Ath & Thomas (2026) 的白皮书在概念上最接近，但未做真实市场执行与否定证据。

**英文**：

> Prediction markets have been proposed for forecasting and validating climate and nature-related risks (Hsu, 2011; Roulston & Kaivanto, 2024a, 2024b; d'Ath & Thomas, 2026), and ecosystem-service assessment already has method-selection and information-gap frameworks (Turner et al., 2010; Barton et al., 2017; Harrison et al., 2018). We do not claim to be first to propose prediction markets for nature-related risk. Our contribution is a systematic ten-family interface map with three gates and explicit termination conditions, executed against real platforms, reporting the zero-hit F family with a positive control and the partial closure/termination of A, C, and G. To our knowledge, no comparable systematic interface map with termination rules exists; d'Ath & Thomas's (2026) whitepaper is the closest conceptual precedent but does not provide real-market execution or negative evidence.

### 5.5 答辩问答

- **“d'Ath & Thomas 已经提出用预测市场做自然风险，你的贡献还剩什么？”** 他们提出机制与 FFI、列用例与监管挑战，但没有十族系统筛选、没有三闸门/终止条件、没有真实平台检索（F 族 0 命中+阳性对照）、没有把 J 族温度分布接到健康损害与降温服务的数值链。我们是“概念审计/可行性地图+实证否定证据”，不是“首次提出”。
- **“F 族 0 命中能证明什么？”** 不能证明永远没有；它是在明确检索边界（24 条词、400 个去重事件、平台/时间范围）下的当时证据。阳性对照（鸡蛋价格阶梯单事件 >32 万美元成交）说明不是平台不能做阶梯，而是该主题当时没有市场。这个限定必须每次都说。
- **“为什么只有 J 族闭合？”** 因为要同时过三道闸门：真值可重放、价格有信息、能撑起服务链。J 族恰好有日最高温市场 + 高温健康损害函数；A 族缺分母，C 族缺损失函数，G 族缺事件前读法且嵌套单调性 9/16 违反。其余族停在更早的闸门。
- **“要不要加第四闸门‘服务面积可定义’？”** 这是合理讨论（`paper/presentation.md:165` 已列开放问题）。A 族的分母失败正说明它可能是 gate 3 的前置条件；若加，建议作为 gate 3 的子条件（“服务量/面积可定义”）而不是另立第四闸门，并对十族重新过一遍以保持一致。

---

## 6. 创新点 4：两本账与反身性

### 6.1 你的主张（原文事实）

[V] `paper/presentation.md:140-143`、`paper/draft.md:434-466`：

- 同一价格三种读法：**预测**（客观状态概率）、**预期**（下注者觉得别人怎么想）、**反身**（预期改变现实）。
- 公式：**Δ = [V(e) − V(s)] + R(e)**（信念分量 + 反馈项）。
- **反身性生态系统服务**：服务流量部分取决于共同预期，经**保险/投资/政策**渠道反馈。
- 命题 **P1–P4**（概念/待检验，不是实证结果）：
  - P1 保险渠道主导时，悲观预期使 V^exp(e) < V(s)（客观风险不变）。
  - P2 反身楔子随保险渗透率与重新定价速度上升。
  - P3 预测市场价格可能领先保费调整作早期预警。
  - P4 V(s) 与 V^exp(e) 回答不同决策问题，不能加总成“真实价值”。
- **必须说**：本文只估计第一本账的信念分量（§4.4 的 p_k 作情景权重），反身分量是概念/命题，不是实证结果。
- 规范结论：无反馈时纠正信息，有反馈时管理反馈；适合监测/压力测试，不适合单独定价/准入门槛。
- 渠道：风险转移（悲观预期→保费升/承保收缩→恢复力降→损失扩大）、投资与适应、政策与规制 [L-摘要]。Kousky (2019) 关于保险赔付与承保范围影响恢复 [L-摘要]。

### 6.2 现有研究怎么体现

**直接先例**：**未检到**同行评审研究提出“生态系统服务两本账 + Δ=[V(e)−V(s)]+R(e) + P1–P4”的完整框架。但以下四条线已把组件铺满：

1. **金融/预测市场的反身性理论**：
   - **MacKenzie (2006)** *An Engine, Not a Camera*：金融模型/市场不是中性描述，而是塑造市场（performativity）[L-经典]。
   - **Beckert (2016)** *Imagined Futures*：fictional expectations 是资本主义经济中的因果力量 [L-经典]。
   - **Nechepurenko (2026, SSRN)** “Price as Focal Point: Prediction Markets, Conditional Reflexivity, and the Politics of Common Knowledge” [L-题录级，未读全文]：题名直指 prediction markets 的条件反身性/共同知识政治；必须在投稿前读全文核对，不能只凭题名引用。
   - **King & Mertens (2023)**：给出 self-fulfilling prophecy 的定义与四要素，讨论自动预测为何加剧该问题，并给出批评 [L-摘要]。可支撑 P4 的一般机制。
   - **Schitter & Abriola (2025, JAIIO)** “Prediction markets and performative predictions” [L-题录级，0 cites，补充]：与 P4 相邻，但质量/相关性待核。
2. **气候预测市场中的 circularity**：
   - **Roulston & Kaivanto (2024b, PLoS ONE)** [L-全文]：明确指出预测与减排政策之间的 circularity——预测必须考虑可能依赖预测的减排政策；提出用 joint-outcome 市场同时预测 GHG 浓度与温度；长期预报存在信息不对称（用户无法用历史记录判断能力）。这是**气候预测市场里“预测↔政策反馈”的最直接先例**，把你的 P4 从“泛泛的表演性”推进到可操作的市场设计问题。
   - **Roulston & Kaivanto (2024a, BAMS)** [L-摘要]：市场聚合信息、价格在条件下可解释为概率；没有展开反身性/两本账。
3. **保险反馈与气候风险**：
   - **Kousky (2019)**：自然灾害保险在恢复与风险减少中的作用，保险赔付/承保范围影响恢复 [L-摘要]。
   - **Kousky, Treuer & Mach (2024, PNAS)**：气候变化带来无先例风险，挑战财产保险等工具；美国财产保险市场动荡；用三个 bounding scenarios 给出政策教训 [L-摘要]。
   - **Carriquiry & Osgood (2011)**：预报—保险模型；预报可能削弱保险，但适当设计合约可协同 [L-摘要]——直接支持“预期→保险设计/定价→服务流量”的渠道，也说明这不是单向的“预测越好越有用”。
   - **Coughlan de Perez et al. (2015)**：forecast-based financing 用极端天气预报触发提前人道行动 [L-摘要]——支持“预测→政策/行动”渠道。
4. **自然资本核算的表演性/执行落差**：
   - **Maechler & Boisvert (2023)**：自然资本核算把自然当资产估值；支持者与批评者都 speculate 其承诺；愿景与执行持续脱节，存在技术/概念/本体障碍；直接连接 performativity 与自然资本核算 [L-摘要]。这是把“反身性”从金融/预测市场迁移到自然资本/ES 的最接近桥梁。
   - **Reyers et al. (2013)**：社会—生态共生产框架 [L-摘要]；与“反身性生态系统服务”相邻，但你的区别是把**共同预期本身**作为因果输入（经保险/投资/政策），而不仅是社会与生态的互动。
   - **d'Ath & Thomas (2026)** [L-全文]：明确预测市场结果是 informational inputs，不能替代民主审议、政策问责或科学判断——可作为规范边界的支持，但不是反身性理论。

### 6.3 判定、风险与最接近文献

- **三层判定**：理论/相邻先例强（performativity、circularity、insurance feedback）；**特定 ES 两本账/Δ/P1–P4 框架未检到直接先例**。
- **新颖性风险**：**中**（作为概念综合与可检验命题）；如果声称“识别了反身分量/证明了两本账的实证差异”，风险为**高**，因为本文没有识别 R(e)，且 Roulston & Kaivanto 2024b 已处理气候市场 circularity。
- **最接近的 3 篇**：
  1. **Roulston & Kaivanto (2024b)**：气候预测市场 circularity 与 joint-outcome 设计，直接相邻你的“预测影响现实”。
  2. **Maechler & Boisvert (2023)**：自然资本核算的 performativity 与执行落差，最接近“ES/自然资本 + 反身性”的交叉。
  3. **Nechepurenko (2026)**（题录级，需核全文）或 **Kousky (2019)/Kousky et al. (2024)**：前者是 prediction market 条件反身性的直接理论题名，后者是保险—恢复/承保反馈的经验与政策基础。
- **经典奠基**：MacKenzie (2006)、Beckert (2016)。

### 6.4 建议措辞

**中文**：

> 预测市场与金融市场的反身性已有长期理论传统（MacKenzie, 2006; Beckert, 2016），预测市场中的自我实现预言与“预测—政策—排放”循环也已被讨论（King & Mertens, 2023; Roulston & Kaivanto, 2024b），自然资本核算的表演性亦有研究（Maechler & Boisvert, 2023）。本文的增量是把这一机制具体化为生态系统服务流量的“两本账”：Δ=[V(e)−V(s)]+R(e)，并区分保险、投资与政策三条反馈渠道，提出 P1–P4 可检验命题。据检索，尚无同行评审研究给出该特定 ES 反身性框架并加以识别。必须强调：本文只估计第一本账的信念分量；R(e) 未识别，反身分量是概念与命题，不是实证结果。

**英文**：

> Reflexivity in financial and prediction markets has a long theoretical lineage (MacKenzie, 2006; Beckert, 2016), and self-fulfilling prophecies and prediction–policy–emissions loops have been discussed (King & Mertens, 2023; Roulston & Kaivanto, 2024b); performativity in natural capital accounting has also been examined (Maechler & Boisvert, 2023). Our contribution is to translate this mechanism into a two-ledger account for ecosystem-service flows, Δ = [V(e) − V(s)] + R(e), distinguishing insurance, investment, and policy channels and stating testable propositions P1–P4. To our knowledge, no peer-reviewed study provides and identifies this specific ES reflexivity framework. We emphasize that we estimate only the belief component of the first ledger; R(e) is not identified, and the reflexive component is conceptual and propositional, not an empirical result.

### 6.5 答辩问答

- **“这不就是 performativity 吗？”** 是建立在 performativity 上；增量是把机制落到 ES 服务流量，区分为“信念分量/反馈项”两本账，给出保险/投资/政策渠道与 P1–P4。不要声称发明了反身性概念。
- **“R(e) 怎么识别？”** 本文不识别；这是明确的边界，也是为什么只把第一本账的 p_k 当情景权重。若要识别，需要外生冲击/结构模型/面板数据，留作后续。
- **“价格同时包含预测/预期/反身，怎么分？”** 单一价格不能分；两本账是核算/解释框架，不是“从同一价格里分离出三个数”的估计器。P1–P4 是待检验命题，不是本文已证结论。
- **“P4 说不能加总，那两本账有什么用？”** 有用在回答不同决策问题：V(s) 用于客观风险/物理规划，V^exp(e) 用于承保、投资、压力测试；强行相加会误导。规范上：无反馈时纠偏信息，有反馈时管理反馈。

---

## 7. 总体新颖性判定与修改建议（不改原文）

### 7.1 最接近的 5 篇必读（按“对你威胁/有用程度”排序）

1. **d'Ath & Thomas (2026)**，*Prediction Markets for Nature-Related Risk: A Mechanism for Outcome-Based Validation and Forward-Looking Governance*（白皮书，42 页）
   - 为什么必读：直接提出 nature-related risk prediction markets + FFI + 自然资本用例；是你 P1/P3 最直接的概念先例。必须引用并区分。
   - 边界：非同行评审；无真实市场实证；无十族三闸门/终止条件；无 ES 货币化链；无两本账。
2. **Brown (2026)**，*Improvement of Daily Temperature Forecasts from a Prediction Market*（EarthArXiv 15351，preprint）
   - 为什么必读：ForecastEx 24 站日最高温阶梯→PAVA 单调分布→CRPS/可靠性/校准斜率/7-day block bootstrap；直接压到 P1/P2，也提供 J 族输入侧方法。
   - 边界：preprint；只做温度预报，不接健康损害/ES 估值；样本 5,405 location-days，与你的 N=30 月不同量级。
3. **Roulston & Kaivanto (2024a, BAMS)**，*Can Expert Prediction Markets Forecast Climate-Related Risks?*
   - 为什么必读：24 个气候市场（温度/降雨/ENSO/飓风/小麦）的专家市场实证；你 F 族/J 族/接口选择必须与之对话。
   - 边界：只做风险预测，不接 ES 估值；不涉及十族闸门或终止条件。
4. **Roulston & Kaivanto (2024b, PLoS ONE)**，*Joint-outcome prediction markets for climate risks*
   - 为什么必读：气候预测市场 circularity/信息不对称/joint-outcome 设计；P4 最直接的气候市场相邻先例。
   - 边界：讨论市场设计，不是 ES 两本账，不做 R(e) 的 ES 服务流识别。
5. **Kagan & Baiocchi (2026)**，Kalshi Research working paper，*[Calibration]*（URL: `https://kalshi.com/research/publications/calibration`）
   - 为什么必读：2,324,833 个 Kalshi 市场的大规模校准证据；你 P2 的“市场校准可以很好”这一背景必须承认。
   - 边界：working paper；不涉及月度 ES 阶梯的功效边界；其“临近结算校准极好”与你的“只排除 >20pp”并不矛盾（样本/结算口径不同，需在文中说明）。

### 7.2 建议修改（查新阶段的建议；后续文档校准已按用户确认范围采纳）

- `paper/draft.md:49`：“而这恰是既有文献都未处理的部分” → 建议改为“同行评审文献中尚未见把这一完整链条用于生态系统服务估值的研究；近期的相关预印本与白皮书分别处理了验证对齐、自然风险预测市场与市场校准等局部问题（Brown, 2026; d'Ath & Thomas, 2026; Kagan & Baiocchi, 2026）。”
- `research/method-core-evidence.md:72`：更新“仍缺少成熟文献”的判断；建议写“2026 年已有 Brown (2026) 与 Crosier (2026) 两篇预印本给出阶梯→分布的具体做法；同行评审的成熟文献仍薄，且尚无研究把它接到 ES 服务估值链”。
- `paper/draft.md:412-420`（§5.1）：在现有比较对象（Wolfers & Zitzewitz；预测市场气候研究；Berzaghi 等外部碳价估值；NCAVES/SEEA）之间/之后，补入 d'Ath & Thomas (2026)、Brown (2026)、Crosier (2026)、Roulston & Kaivanto (2024a,b)、Kagan & Baiocchi (2026)，并明确你的增量是“链+功效表+十族地图/终止条件+否定证据”，不是“首次连接价格与生态价值”。
- `paper/presentation.md`：若出现“首次/空白/没人做”字样，建议统一改成“据我们检索，同行评审文献中未见……；最接近的是……但未……”。（本次未逐字核对全文，仅作风险提示）
- `paper/draft.md` §2.2 / §4.6 的 F 族否定证据：建议加一句“该零命中是搜索时点与搜索边界下的证据，不能外推为不存在”，并保持阳性对照的说明。

### 7.3 哪些点可以继续做（研究空缺）[P]

- **同行评审缺口**：把 d'Ath & Thomas (2026) 的白皮书概念与 Brown/Crosier 的市场分布方法，接成**同行评审的、带真实数据的 ES 估值链**，目前未见。
- **J 族的整季/多城市扩展**：现有 J 族是单城市/城市日示例；Brown 2026 有 24 站日温度市场，但没接健康损害；把两者接起来是可发表的增量。
- **A 族的服务面积/资产存量分母**：这是明确终止条件；谁定义分母、如何审计，是 ES 核算与预测市场交叉的空白。
- **P4 的 R(e) 识别**：保险渗透率/重新定价速度/政策反馈的外生变化，可能支持 P1–P4 的首次实证检验；目前是概念命题。

---

## 8. 核心参考文献（35 篇）

> 说明：[L] 表示文献/公开网页证据；未读全文的已注明“摘要级/题录级”。此行号与文件路径均为本仓库原文，[V]。

### P1 通约协议

1. **[L]** Schurer, A. P., Mann, M. E., Hawkins, E., Hegerl, G. C., & Evans, M. N. (2017). Importance of the pre-industrial baseline for likelihood of exceeding Paris goals. *Nature Climate Change*, 7(8), 563–567. DOI: `10.1038/nclimate3345`.（摘要级；RCP2.6 超 1.5°C 概率 61%–88% 随基线变化）
2. **[L]** Oruç, et al. (2026). [SPI reference climatology and drought projections in 26 Turkish basins]. *Sustainability*, 18(13), 6647. DOI: `10.3390/su18136647`.（摘要级）
3. **[L]** Manrique-Suñén, A., González-Reviriego, N., Torralba, V., Cortesi, N., & Doblas-Reyes, F. J. (2020). Choices in the Verification of S2S Forecasts and Their Implications for Climate Services. *Monthly Weather Review*, 148(10), 3995–4008. DOI: `10.1175/mwr-d-20-0067.1`.（摘要级）
4. **[L]** Weisheimer, A., & Palmer, T. N. (2014). On the reliability of seasonal climate forecasts. *Journal of the Royal Society Interface*, 11(96), 20131162. DOI: `10.1098/rsif.2013.1162`.（摘要级）
5. **[L]** Brown, P. T. (2026). Improvement of Daily Temperature Forecasts from a Prediction Market. *EarthArXiv* preprint 15351.（preprint；读取全文；ForecastEx 24 站、PAVA 单调、CRPS/可靠性/校准斜率、block bootstrap）
6. **[L]** Crosier, A. W. (2026). Prediction Markets Beat the Weather Forecast on Tomorrow's High Temperature. *arXiv*:2609.23969.（preprint；读取全文；Kalshi 7 城、档内均匀铺开、尾部几何衰减、流动性筛选）
7. **[L]** d'Ath, J., & Thomas, G. (2026). Prediction Markets for Nature-Related Risk: A Mechanism for Outcome-Based Validation and Forward-Looking Governance. 白皮书，42 页. URL: `https://www.eticanews.it/wp-content/uploads/2026/02/Prediction-markets-nature-related-risks-1.pdf`.（非同行评审；PDF metadata 2025-10；SSRN DOI: `10.2139/ssrn.5881524`；读取全文）
8. **[L]** La Notte, A., D'Amato, D., Mäkinen, H., Paracchini, M. L., Liquete, C., Egoh, B., Geneletti, D., & Crossman, N. D. (2016). Ecosystem services classification: A systems ecology perspective of the cascade framework. *Ecological Indicators*, 74, 392–402. DOI: `10.1016/j.ecolind.2016.11.030`.（摘要级）
9. **[L]** Potschin-Young, M., Haines-Young, R., Görg, C., Heink, U., Jax, K., & Schleyer, C. (2017). Understanding the role of conceptual frameworks: Reading the ecosystem service cascade. *Ecosystem Services*, 29(Pt C), 428–440. DOI: `10.1016/j.ecoser.2017.05.015`.（摘要级）
10. **[L]** Wong, C. P., Jiang, B., Kinzig, A. P., Lee, K. N., & Ouyang, Z. (2014). Linking ecosystem characteristics to final ecosystem services for public policy. *Ecology Letters*, 18(1), 108–118. DOI: `10.1111/ele.12389`.（摘要级）
11. **[L]** Harrison, P. A., Dunford, R. W., Barton, D. N., et al. (2018). Selecting methods for ecosystem service assessment: A decision tree approach. *Ecosystem Services*, 29(Pt C), 481–498. DOI: `10.1016/j.ecoser.2017.09.016`.（摘要/highlights）
12. **[L]** Turner, R. K., Morse-Jones, S., & Fisher, B. et al. (2010). Ecosystem valuation: A sequential decision support system and quality assessment issues. *Annals of the New York Academy of Sciences*, 1185(1), 79–101. DOI: `10.1111/j.1749-6632.2009.05280.x`.（题录/摘要级）
13. **[L]** Barton, D. N., Kelemen, E., et al. (2017). (Dis)integrated valuation – Assessing the information gaps in ecosystem service appraisals for governance support. *Ecosystem Services*, 29(Pt C), 529–541. DOI: `10.1016/j.ecoser.2017.10.021`.（摘要级）
14. **[L]** Kagan, N., & Baiocchi, R. (2026). Calibration in Prediction Markets: Theory and Evidence. Kalshi Research working paper, Aug 2026 (rev. Oct/Nov 2026). URL: `https://kalshi.com/research/publications/calibration`.（working paper；摘要/网页级；2,324,833 markets）
15. **[L]** Page, J. K., & Clemen, R. T. (2012). [Favorite-longshot bias and time to expiration in prediction markets]. *The Economic Journal*. DOI: `10.1111/j.1468-0297.2012.02561.x`.（摘要级）
16. **[L]** Wilks, D. S. (2010). Sampling distributions of the Brier score and Brier skill score under serial dependence. *Quarterly Journal of the Royal Meteorological Society*, 136(653), 2109–2118. DOI: `10.1002/qj.709`.（摘要级）
17. **[L]** Ferro, C. A. T. (2007). Comparing Probabilistic Forecasting Systems with the Brier Score. *Weather and Forecasting*, 22(5), 1076–1088. DOI: `10.1175/waf1034.1`.（摘要级）
18. **[L]** Ferro, C. A. T., & Fricker, T. E. (2012). A bias-corrected decomposition of the Brier score. *Quarterly Journal of the Royal Meteorological Society*, 138(668), 1954–1960. DOI: `10.1002/qj.1924`.（摘要级）
19. **[L]** DelSole, T., & Tippett, M. K. (2014). Comparing Forecast Skill. *Monthly Weather Review*, 142(12), 4658–4678. DOI: `10.1175/mwr-d-14-00045.1`.（摘要级）
20. **[L]** Riley, R. D., Ensor, J., Snell, K. I. E., et al. (2021). Minimum sample size for external validation of a clinical prediction model with a binary outcome. *Statistics in Medicine*, 40(19), 4230–4251. DOI: `10.1002/sim.9025`.（摘要级）
21. **[L]** Gallay, et al. (2021). Monetary Valuation of Flood Protection Ecosystem Service Based on Hydrological Modelling and Avoided Damage Costs. An Example from the Čierny Hron River Basin, Slovakia. *Water*, 13(2), 198. DOI: `10.3390/w13020198`.（摘要级）
22. **[L]** Vári, Á., et al. (2022). Disentangling the ecosystem service 'flood regulation': Mechanisms and relevant ecosystem condition characteristics. *AMBIO*, 51(8), 1855–1870. DOI: `10.1007/s13280-022-01708-0`.（摘要级）
23. **[L]** Botzen, W. J. W., et al. (2020). [Economic costs of future heat and cold mortality in the Netherlands]. *Climatic Change*. DOI: `10.1007/s10584-020-02797-0`.（摘要级；热日 4.6%/°C、冷日 2.1%/°C；年龄/时滞/UHI）
24. **[L]** Roulston, M. S., & Kaivanto, K. (2024a). Can Expert Prediction Markets Forecast Climate-Related Risks? *Bulletin of the American Meteorological Society*, 105(10), E1898–E1914. DOI: `10.1175/bams-d-24-0135.1`.（摘要/网页级；24 个气候市场）
25. **[L]** Roulston, M. S., & Kaivanto, K. (2024b). Joint-outcome prediction markets for climate risks. *PLoS ONE*, 19(8), e0309164. DOI: `10.1371/journal.pone.0309164`.（读取全文；circularity、joint-outcome、UK 月温度/降雨市场）
26. **[L]** Carriquiry, M. A., & Osgood, D. E. (2011). [Forecasts, insurance, and input choice]. *Journal of Risk and Insurance*. DOI: `10.1111/j.1539-6975.2011.01422.x`.（摘要级）
27. **[L]** Coughlan de Perez, E., et al. (2015). Forecast-based financing: an approach for catalyzing humanitarian action based on extreme weather and climate forecasts. *Natural Hazards and Earth System Sciences*, 15, 895–904. DOI: `10.5194/nhess-15-895-2015`.（摘要级）
28. **[L]** Beckert, J. (2016). *Imagined Futures: Fictional Expectations and Capitalist Dynamics*. Harvard University Press.（经典专著）
29. **[L]** MacKenzie, D. (2006). *An Engine, Not a Camera: How Financial Models Shape Markets*. MIT Press.（经典专著）
30. **[L]** Kousky, C. (2019). The Role of Natural Disaster Insurance in Recovery and Risk Reduction. *Annual Review of Resource Economics*, 11, 399–418. DOI: `10.1146/annurev-resource-100518-094028`.（摘要级）
31. **[L]** Kousky, C., Treuer, G., & Mach, K. J. (2024). Insurance and climate risks: Policy lessons from three bounding scenarios. *PNAS*, 121(48), e2317875121. DOI: `10.1073/pnas.2317875121`.（摘要级）
32. **[L]** Reyers, B., et al. (2013). Getting the measure of ecosystem services: a social–ecological approach. *Frontiers in Ecology and the Environment*, 11(5), 268–273. DOI: `10.1890/120144`.（摘要级；DOI 已用 OpenAlex 核对）
33. **[L]** Maechler, S., & Boisvert, V. (2023). Performing Nature's Valuation: The art of natural capital accounting. *Valuation Studies*, 10(1), 118–147. DOI: `10.3384/vs.2001-5992.2023.10.1.118-147`.（摘要级）
34. **[L]** Nechepurenko, A. (2026). Price as Focal Point: Prediction Markets, Conditional Reflexivity, and the Politics of Common Knowledge. *SSRN Electronic Journal*. DOI: `10.2139/ssrn.6657119`.（题录级，**未读全文**；投稿前核对）
35. **[L]** King, O., & Mertens, M. (2023). Self-fulfilling Prophecy in Practical and Automated Prediction. *Ethical Theory and Moral Practice*, 26(1), 127–152. DOI: `10.1007/s10677-022-10359-9`.（摘要级）

> 注：其余 DOI 来自 OpenAlex/期刊页面。

---

## 9. 补充题录与待核文献（不计入 35）

- **Hsu, S.-L. (2011)**. A Prediction Market for Climate Outcomes. *SSRN*. DOI: `10.2139/ssrn.1770882`.（较早的政策提议；不是 ES 估值实证）
- **Risbey, J. S., et al. (2022)**. [Climate forecasts vs projections: skill and verification]. *Climate*, 10(6), 83. DOI: `10.3390/cli10060083`.（区分 forecast 与 projection 的 skill；P1 邻近）
- **Huber, V., et al. (2017)**. [Damage functions for heat/cold mortality]. *Climatic Change*. DOI: `10.1007/s10584-017-1956-6`.（J 族损害函数警示）
- **Mason, S. J. (2004)**. On Using Climatology as a Reference for Skill Scores. *Monthly Weather Review*, 132, 1891–1898. DOI: `10.1175/1520-0493(2004)132<1891:oucaar>2.0.co;2`.（气候学基准讨论；P2 补充）
- **Ferro, C. A. T., & Fricker, T. E. (2012)** 已列核心；**Arnold, et al. (2023)**. [Sequential e-value calibration tests]. *Annals of Applied Statistics*. DOI: `10.1214/22-aoas1697`；**Strähl, C., & Ziegel, J. (2017)**. [Cross-calibration]. *Electronic Journal of Statistics*. DOI: `10.1214/17-ejs1244`；**Gneiting, T., & Raftery, A. E. (2007)**. Strictly Proper Scoring Rules, Prediction, and Estimation. *JASA*. DOI: `10.1111/j.1467-9868.2007.00587.x`.
- **Dawkins, L. C., et al. (2023)**. [Climate risk platforms: choices and sensitivity]. *Climate Risk Management*, 41, 100511. DOI: `10.1016/j.crm.2023.100511`.（P3 邻近）
- **Vincent, K., et al. (2018)**. [Co-produced climate services]. *Climate Services*. DOI: `10.1016/j.cliser.2018.11.001`.（P1/P3 邻近）
- **Plummer, M. L. (2009)**. Assessing benefit transfer for the valuation of ecosystem services. *Frontiers in Ecology and the Environment*. DOI: `10.1890/080091`.（P3 邻近）
- **Bateman, I. J., et al. (2010)**. [Integrating ecosystem services into economic analysis]. *Environmental and Resource Economics*. DOI: `10.1007/s10640-010-9418-x`.（P3 邻近）
- **Schitter, C., & Abriola, M. (2025)**. Prediction markets and performative predictions. *JAIIO*.（题录级，0 cites；P4 待核）
- **Holley, C., Liska, A., & Walters, R. (2020)**. Climate Change and Market-Based Insurance Feedbacks. Lincoln/Univ. Nebraska working paper.（题录级；P4 待核）
- **Roulston, M. S. (2026)**. A market mechanism for synthesizing predictions of physical climate risks. *EGU General Assembly 2026*, EGU26-419.（会议摘要；CRUCIAL 专家团队交易气候结果合约）
- **Brown, P. T. (2025)**. The value of climate prediction markets. IBKR working paper.（Brown 2026 参考文献中出现；未读）
- **WMO (2018?)**. *Guidance on Verification of Operational Seasonal Climate Forecasts (WMO-No. 1220)*. WMO.（官方验证指南；本次仅检索到目录页，未读全文）
- **Lavorel, S., et al. (2020)**. [Adaptation services and social-ecological co-production]. *Philosophical Transactions B*. DOI: `10.1098/rstb.2019.0119`；**Berbés-Blázquez, M., et al. (2016)**. [Power relations in ES methods]. *Current Opinion in Environmental Sustainability*. DOI: `10.1016/j.cosust.2016.02.003`；**Tadaki, M., et al. (2017)**. [Four concepts of value in environmental valuation]. *Ecology and Society*. DOI: `10.5751/es-08999-220107`；**Saarikoski, H., et al. (2016)**. [MCDA vs CBA for ES valuation]. *Ecosystem Services*. DOI: `10.1016/j.ecoser.2016.10.014`.（ES 价值多元/方法比较；备用）

---

## 10. 给答辩/写作的三句话总结 [P]

1. **你的真正卖点不是“没人做过”，而是“把分散组件接成可审计链，并诚实报告它在哪里断掉”**：通约协议、功效表、十族接口地图/终止条件、F 族否定证据，四者合起来才构成贡献；单拎任何一条都会被现有文献部分覆盖。
2. **必须主动引用的三篇**：d'Ath & Thomas (2026)（概念最接近，白皮书）、Brown (2026)（方法最接近，日温度市场）、Roulston & Kaivanto (2024a,b)（气候市场与 circularity 最接近）。引用它们不会削弱你，反而让你的“差异点”（ES 服务链/终止条件/信念分量 vs 反身分量）变得清楚。
3. **把“只排除 >20pp”“R(e) 未识别”“F 族零命中有搜索边界”三句边界放在最显眼处**：这是审稿人最可能认可的方法诚信，也是你和过度声明文献的分界线。
