# 把真值侧搬进包内，并为新族补校验规则（论文采用的前置）

Type: task
Status: open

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
