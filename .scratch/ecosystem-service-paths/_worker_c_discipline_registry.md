# 任务（Worker C）：口径纪律落地 —— 五问清单、口径 id 登记表、真值表 as-of 列

仓库：`D:/sources/course-eco-service`，分支 `feature/ecosystem-service-paths`（PR #2，本轮之后冻结）。
**不要 git commit，不要 git add**（协调者统一提交）。

**权威裁决**：`.scratch/ecosystem-service-paths/round-2026-11-28-decisions.md` 的「票 20」与「票 12」小节。

## 你可以编辑的文件（仅此三类）

1. **新建** `docs/data-sources.md`
2. **新建** `data/reference/resolution_sources.json`
3. `research/raw/` 下的真值脚本与真值表（只做 as-of 语义列的改动，见下）

**不要**编辑 `paper/**`、`.scratch/**`、`src/**`、`GLOSSARY.md`、`research/ecosystem-service-contract-paths.md`、其他 `research/*.md`（有其他 worker 同时在写）。

## 背景（必须当作前提，不要重新论证）

本项目的纪律：**「真值冲突」必须先排除我方取数误差，再谈市场判错**。误差分五类：

1. **产品级** —— 用了另一个产品（如用机场站代替合约结算用的区域产品）。
2. **粒度级** —— 同一产品但观测粒度不同（例行整点观测 vs 日极值；2 °F 档宽下约四分之一样本翻档）。
3. **时间级** —— 窗口 / 时区 / 夏令时错位。
4. **族别级** —— 同一族里有多套结算口径，用错族的源重建。
5. **观测集合级** —— 源对了，但按取数方便裁剪了观测集合（例：IEM `report_type=3` 漏掉离整点例行观测，造成 5 例假冲突）。

已发生的具体损失（用于举例，不要写成项目笑话）：降水族曾把 6 例伪冲突写进文档与包内摘要（用机场站代替区域产品）；高温族首轮 8/30 翻档（用细粒度日极值代替例行整点观测）；高温族第二轮 7 月窗口 5 例假冲突（`report_type=3` 裁掉离整点例行观测）。三处都已修正并重算，文档里留有「更正」标注。

## 交付物 1：`docs/data-sources.md`

内容要求：

- 开头一句说明本文档的用途：取真值前的口径检查清单与数据源口径登记的入口。
- **「取真值前必须回答的五问」**（可勾选清单，措辞要能直接照着做）：
  1. 产品 id 对不对？（是不是合约结算指定的那个产品？）
  2. 观测粒度对不对？（例行整点 / 日极值 / 日累计；档宽多宽？）
  3. 窗口与时区对不对？（本地日界、夏令时、跨日窗口参数）
  4. 合同是哪个族的口径？（同一族内是否有多套结算口径）
  5. 观测集合与合同定义一致吗？（有没有按取数方便裁剪掉观测）
  每问给出「判据」与「踩过的坑」各一行。
- **口径 id 登记入口**：指向 `data/reference/resolution_sources.json`，说明字段含义与「新增族时必须登记」的规则。
- **缓存目录约定**：当前 `research/_cache/` 被 gitignore、`research/raw/` 下的部分缓存文件入库；写明现状与「研究侧脚本自留缓存，包内不缓存」的现状约定（票 02 边界：真值侧留 `research/`，包内以 `--truth` CSV 接受外部真值表）。
- 明确写出**本轮不做**的事：不在包内建 `pipeline/truth_sources.py`；不在论文方法学里加「五层误差」段落。

## 交付物 2：`data/reference/resolution_sources.json`

一个 JSON，字段设计（顶层 `sources` 数组，每条）：

```json
{
  "sources": [
    {
      "contract_family": "precip_city_monthly",
      "product_id": "SEWthr",
      "granularity": "…",
      "window": "…",
      "note": "…"
    }
  ]
}
```

必须覆盖以下已知口径 id（**先用 `research/raw/` 里的实际脚本与 `.scratch/ecosystem-service-paths/issues/20-*.md`、`24-*.md`、`map.md` 核对真实参数后再写，不要凭记忆填参数**）：

- ACIS 区域产品：`SEWthr`、`NYCthr`、`SEAthr` —— 只能按 id 查，不能按名称查。
- IEM ASOS：`report_type=3`（名义整点例行报文）与 `report_type=4`（离整点报文，含 specials 与离整点例行观测）；并写明**合同判 SPECI 看报文文本首部，不看 `report_type`**。
- AviationWeather METAR：跨本地日需「次日 + 30 小时」窗口（`date=<次日>T02:00Z&hours=30`），否则漏掉午后峰值；巴黎/首尔适用。
- USGS FDSN：`count` 端点的 ET 边界偏移口径。
- 城市月降水族的普通 ACIS 站点口径（若与区域产品并存，两条都要登记，并注明哪条是合约口径）。

**JSON 必须可被 `json.load` 解析**，并在文件里（作为同级 JSON 不支持注释，改用 `note` 字段）写清每个 id 的坑。若 `data/reference/` 下已有同类登记文件，先读它并保持风格一致（必要时扩展它而不是新建重复文件）。

## 交付物 3：真值表 as-of 语义（票 12 的本轮部分）

给 `research/raw/` 下的**真值表**（如 `earthquake_truth_table.csv`）增列：

- `as_of` —— 该真值取自哪个时刻的目录/发布（结算落档 vs 当前发布，要能区分）。
- `source_checked_at` —— 本次取数检查时刻（ISO 8601）。

规则：

- **不得改任何真值数字**；只增列并补元数据。若某个表的当前 `count` 是按「当前目录」重算的，那 `as_of` 必须写明「current catalog at <检查时刻>」而不是伪装成结算落档。
- 「结算落档」与「当前发布」必须**显式区分**（ADR-0001 同构：真值取结算时点，不取当前发布）。
- 脚本里若写死了真值计算，要让 as-of 语义在代码/注释中可读；不要引入新依赖（只用 stdlib）。
- 若某张表无法给出可靠的 `as_of`（例如没有落档快照），**保留空值 + note 说明**，不要猜。

## 完成的证据

- 新建/改动文件清单 + 每个文件的完整内容或 diff。
- `data/reference/resolution_sources.json` 的逐行内容与你核对过的来源脚本（指明每个参数的出处文件与行号）。
- as-of 列改动：改了哪些表、列名与语义、哪些值留空及原因。
- `python -c "import json;json.load(open('data/reference/resolution_sources.json'))"` 的通过输出。
