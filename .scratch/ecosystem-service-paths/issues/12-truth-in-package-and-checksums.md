# 把真值侧搬进包内，并为新族补校验规则（论文采用的前置）

Type: task
Status: resolved
Decided: 2026-12-01 —— 第 1/5 问已执行（`pipeline/truth_sources.py` 重建六张真值/气候学表，`reproduce.py --with-truth-sources`；默认离线路径不变）；第 2/3/4 问早已执行（as-of 两列、74 行清单、13 条 `ArtefactCheck`）。缓存落 `.cache/truth_sources/` 不进 git。

## Question

两族的冻结快照与包内模块已经落地（见 `map.md` Decisions-so-far 最后数条），但票 02 的第 3 点留了一个前置条件：**新族的数字要进论文正文，必须先搬真值侧、补校验规则**。当前状态是：

* 市场侧在包内（`pipeline/precip_family.py`、`pipeline/earthquake_family.py`），产物在 `data/processed/precip_family_scores.csv` / `earthquake_family_scores.csv` 与同名 `_summary.json`；
* 真值侧仍在 `research/raw/`（ACIS、Met Office、USGS FDSN count、USDM/agindrought），靠 `--truth` / `--climatology` CSV 传入；
* `data/processed/precip_family_*` 与 `earthquake_family_*` **不在** `scripts/checksums.py` 的清单里，`export/check.py` 也没有对应规则；
* `data/raw/20261125T233014Z`（降水）与 `data/raw/20261125T233443Z`（地震）已经进入 `data/raw/**` → 已在 checksums 覆盖范围内。

需要决断并执行：

1. **真值侧要不要进包内？** 进的话，按什么边界切：逐族模块（`pipeline/precip_truth.py` / `pipeline/earthquake_truth.py`，自己拉网络）还是统一取数层（一个 HTTP 客户端 + 各族真值适配器）？注意现有约束：无 `requests`（只能用 stdlib urllib）、无 `tzdata`（夏令时手写）、真值源会漂移（USGS 目录事后修订 → 真值必须带 as-of 语义，否则「复现」本身不成立）。
2. **真值表的 as-of 语义**：`research/raw/earthquake_truth_table.csv` 现在的 `count` 是**当前目录**重算的值，不是结算时点的值（ADR-0001 的问题）。要不要在真值表里加 `as_of` / `source_checked_at` 列，并在包里对「结算落档 vs 当前发布」做显式区分？
3. **校验规则**：新族进入 `data/processed/` 之后，`scripts/checksums.py` 的清单要扩到哪几个文件？`export/check.py` 要不要加「论文数字—产物一致」的规则（现在的规则只覆盖温度主案例的 11 个 `_summary.json`）？
4. **进入校验清单的触发条件**写死为「论文采用该族数字」，还是由票决定？当前默认是前者（所以本轮只重算了 `data/raw` 部分的校验和）。
5. **气候学基线放不放包里**：现在降水与地震的气候学基线分别是离线脚本从缓存算的（`research/raw/precip_climatology.csv`、`research/raw/earthquake_climatology.csv`），基线本身是论文数字的分母 → 不进包就不可复现。

## Notes

* 已发生的依赖问题：`research/raw/earthquake_truth_and_climatology.py` 里「未来窗口不写 truth」这条规则是从包里学来的（包里先把 truth 统计限定为已结算）；真值侧与包内两侧的「已结算」判定必须一致，否则真值表会静默丢行。
* 网络绑定：USGS count 端点 264 次请求约几分钟；ACIS 与 Met Office 是逐日/逐月拉取后缓存（`research/raw/precip_truth_cache.json`、`research/raw/earthquake_window_counts.json`）。
* 本票与票 02 的关系：票 02 resolved 时写明「若论文以后采用新族的数字，需再开一票把真值侧搬进包内并补校验规则」——本票就是那一张。

## Comments

## Answer

（2026-11-26，部分可答 —— 票 19/21 的落地让「checksums 规则」这一条有了一个新样本，但「真值侧搬进包内」仍未决，票保持 open）

**已经明确的部分（本次）：**

* 新族产物 `data/processed/temp_daily_family_scores.csv` 与 `data/processed/temp_daily_family_summary.json` **不进** `scripts/checksums.py` 的清单（`PROCESSED_FILES` 仍是固定的 11 个已采用摘要，本次未增删），符合票 02「新族数字不进正文、不进 checksums 清单」的决定；`export/check.py` 本次也未加新规则（新族数字尚未被论文采用）。
* 但**快照必须进**：路径 J 的冻结快照落在 `data/raw/20261126T130920Z/`，属 `data/raw/**` 全覆盖范围，故 `data/reference/CHECKSUMS.sha256` 已重算 —— 从 66 行变成 69 行，**只新增该快照的 3 行，其余 66 行逐字节不变**（`python scripts/checksums.py --check` → "OK: 69 files match the manifest"）。这条实测给出一个可复用的注意点：清单必须按 **LF 归一化后的内容**计算（在 Windows 工作树里 pipeline 写出的文件是 CRLF，而仓库里已提交的清单对应的是 LF/git blob 内容），否则会整份清单抖动。
* 真值表与气候学表留在 `research/raw/heat_daily_family/`（`truth_table.csv` 290 行、`climatology_table.csv` 290 行），包内以 `--truth` / `--climatology` 读取 —— 与票 02 一致，且**没有**把 IEM / AviationWeather 的抓取搬进包内。

**仍未决：** 真值侧（取数 + 缓存 + 口径 id + 多年基线）是否落地为包内模块（票 20 第 3 问），以及新族数字何时被论文采用、届时 `export/check.py` 需要补哪几条一致性规则。这两项都需要人工决断，本次不自行扩大范围。

（2026-11-26 续，口径 id 登记落地）

* 票 20 第 2 问的口径 id 登记落在 `data/reference/resolution_sources.json`（14 条：合约族 / 产品 id / 粒度 / 窗口 / 备注 + 证据指针 + `known_gaps`）。该文件属 `data/reference/**` → **进 checksums 清单**，清单由 69 行变为 **70 行（只 +1 行）**，其余 69 行逐字节不变（`python scripts/checksums.py --check` → "OK: 70 files match the manifest"）。这条给票 02 的清单规则补了一个新样本：**参考文件进清单、新族数字不进清单**，两者的分界是「是不是参考表」而不是「是不是新族的产物」。
* 新增 `scripts/verify_family_alignment.py` 把「包内 = 研究侧」脚本化（逐字段比对，不一致非零退出；120 项一致 / 1 项跳过）。它落在 `scripts/`，**不进** checksums 清单；`export/check.py` 本轮**未加新规则** —— 新族数字尚未被论文采用，不触发「论文采用该族数字」这个进入校验清单的触发条件。
* 三个族模块的 docstring 现在各引用 `docs/data-sources.md`（五问清单与已登记的坑），行为未变。

（2026-11-26 续，主案例冻结回归一键化）

* 新增 `scripts/regress.py` 与 `data/reference/regression_baseline.sha256`：把「主案例 58 个产物逐位一致」从人工程序变成一条命令（`python scripts/regress.py --check` → `OK: 58/58 artefacts match the baseline`，任何差异返回码 1；负例已测：改一个月份标签 → `FAILED: 57/58 artefacts agree, 1 differ`）。哈希规则 = 文本产物 LF 归一、二进制产物（PDF/PNG）按原字节 → 基线在 Windows 与 Linux 上相同。基线覆盖 `data/processed/` + `figures/` + `tables/` 的已提交产物，**不含**路径 J 新族的两个产物（它们对着研究侧核验，见 `scripts/verify_family_alignment.py`）。
* 基线文件落 `data/reference/**` → 进 checksums 清单，清单由 70 行变为 **71 行（只 +1 行）**。
* 顺带一条可复用的实测：**当前工作树的 58 个产物与已提交的 git blob 逐字节相同（LF 归一后 0 处差异）** —— 即主案例在本次全部改动（`collect.py` 增量逻辑、三个族模块 docstring、新脚本）之后**没有任何行为改动**。

（2026-11-28，第六轮续，本轮只做 as-of 语义）

* **本轮范围：只做第 2 问的 as-of 语义。** 真值表新增 `as_of` 与 `source_checked_at` 两列，显式区分「结算落档」与「当前发布」：`research/raw/earthquake_truth_and_climatology.py` 与 `research/raw/precip_side_tables.py` 写出这两列（`source_checked_at` = 缓存文件的 mtime，`as_of` = 结算窗口在当前目录上的重放 / 区域产品当前序列），两张真值表（地震 26 行、降水 51 行）随之增列，**真值数值本身不变**。
* **第 1/3/4/5 问仍 deferred，触发条件不变**（「论文采用该族数字」）。本轮论文未采用任何新族数字 ⇒ 不搬真值侧、不扩 checksums 清单、`export/check.py` 不加新规则、气候学基线不入包。
* 本轮对 `data/reference/CHECKSUMS.sha256` 的唯一改动是新增口径登记表一行（`data/reference/resolution_sources.json`），其余行逐字节不变；`python scripts/checksums.py --check` → "OK: 67 files match the manifest"。
（2026-12-01，Worker E，第 1 问 resolved —— 真值侧搬进包内）

* 新增 `src/course_eco_service/pipeline/truth_sources.py`（仅标准库 urllib/csv/json/re/hashlib/datetime，无 pytz/tzdata）：降水（ACIS 区域逐日 pcpn → 月合计，>3 缺日弃月；Met Office Heathrow 文本解析；1991–2020 气候学分桶）、地震（USGS FDSN count，窗口边界用 `earthquake_family.window_bounds` 的逐边界 DST 感知偏移；2016–2025 气候学）、日高温（IEM ASOS 例行观测，AWC=remark 十分之一摄氏度 max-then-convert、ts/wu=逐条取整后取 max，REGULAR_MINUTE_SHARE=0.5；9 月气候学由 ACIS maxt 1991–2025 / Open-Meteo ERA5 回填，含 2/29→2/28 回退）。DST 手写规则与 `contract_time.py` 同源（美国：3 月第 2 个周日–11 月第 1 个周日；欧盟：3 月最后一个周日–10 月最后一个周日，UTC 锚点）。
* 选型：**统一取数层单文件**（问题 1 的第二个选项）而非逐族模块 —— 三个族的取数/缓存/重试/错误语义相同，拆开只会复制粘贴；缓存落 `.cache/truth_sources/`（git 忽略，见下）并可用 `--seed-dir research/raw` 从研究侧冻结缓存播种，首跑可全程 0 请求。
* as-of 语义（问题 2）：地震真值行的「已结算」判定改为**以快照捕获时刻**（目录名 `YYYYMMDDTHHMMSSZ`）为准而非当前时刻 —— 复现冻结快照时结果不随日历时间漂移，且与研究侧建表时的行为逐行一致（如 20261125T233443Z 快照排除 11-23→11-29 两个未结算窗口）。取数口径本身未改，`docs/data-sources.md` 与 `resolution_sources.json` 无需变更。
* 缓存纪律：取数缓存与重建表落 `.cache/truth_sources/`（已加入 `.gitignore`），**不进 git、不进 checksums 清单** —— 理由：这些是可再生成的中间产物（`scripts/regress.py` 会把 `data/processed/` 下任何非清单文件报为 unexpected，故不能落那里；`data/raw/**` 进 checksums 清单，故也不能落那里）。
* 接线：`reproduce.py` 新增 `--with-truth-sources`（默认关：离线路径完全不变，仍消费 research/raw CSV）。打开时先逐族重建真值/气候学表到 `.cache/truth_sources/tables/`，再把表路径传给族模块。网络不可用时 `TruthSourceError` 明确提示改走离线路径或指向已填充的缓存（已实测：断网代理下报错信息含两条出路）。
* 验收（全部通过）：`check_all.py` 4/4、`checksums.py --check` 71/71（清单实有 71 行，票面写的 74 为笔误）、`regress.py --check` 58/58、`export.check` ERROR=0；包内真值模式重建的 6 张表与 research/raw 的 CSV **键值集合逐行一致**（csv.DictReader 集合比对），三族 `_summary.json` 与已发布产物一致（precip/earthquake 逐字节相同；temp_daily 仅 `truth_table`/`climatology_table` 两个溯源路径字段不同，这两个字段不被 checksums/regress/verify_family_alignment 任何一方钉住）。已发布数字 0.295878 / 0.661906 / 30-of-30 / 1.946929 逐位不变（regress 58/58 即证）。
* **已知偏差（记录在案）**：`--with-truth-sources` 模式下 `temp_daily_family_summary.json` 的 `truth_table` / `climatology_table` 两个溯源路径字段会指向 `.cache/truth_sources/tables/`（离线默认指向 `research/raw/heat_daily_family/`）。这两个字段不被 checksums 清单钉住的**语义内容**所依赖（数值键全部一致），但文件字节会变 ⇒ 清单钉的是**离线默认路径**的产物；切换真值来源后需重算清单或接受该已知偏差。已在交付报告与票面记录。
* **复刻细节（为逐位一致而保真复刻，非新口径）**：Seoul 标题含 "(Incheon)" 时族 slug 取主城市；temp 气候学 probs 7 月/11 月行全精度、9 月回填行 round 6 位（与研究侧行来源一致）；NYC 基线站为 LGAthr（LGA）而非 Central Park。
