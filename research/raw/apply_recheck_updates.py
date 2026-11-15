"""Apply the 2026-11-15 oil-leg re-check findings to the docs.

All edits are literal replacements; every old string must exist exactly once.
"""

from pathlib import Path

EDITS: list[tuple[str, str, str]] = []


def edit(path: str, old: str, new: str) -> None:
    EDITS.append((path, old, new))


# ---------------------------------------------------------------- paper ----
paper = "paper/draft.md"

edit(
    paper,
    "| R6 存在价格空间分档阶梯 | **不通过**：仅 `CL_settle_bracket`（\"What will Crude Oil (CL) settle at in <Month>?\"，8 档互斥完备，按 CME 近月结算价结算）成立，且只有 **2 个**已结算月份 | 模板级结构普查 |",
    "| R6 存在价格空间分档阶梯 | **不通过**：仅 `CL_settle_bracket`（\"What will Crude Oil (CL) settle at in <Month>?\"，8 档互斥完备，按 CME 近月结算价结算）成立；**2026-11-15 复核后已结算月份由 2 个增至 3 个**（2026-02、2026-03、2026-06），仍 < 6 | 模板级结构普查 + 复核 |",
)

edit(
    paper,
    "| R7 可审计性（免费公开序列可核对结算基准） | **不通过**（见下） | EIA / FRED / CME / Yahoo 逐一尝试 |",
    "| R7 可审计性（免费公开序列可核对结算基准） | **部分通过（2026-11-15 复核）**：16 个已结算月度阶梯逐条对照 FRED DCOILWTICO，**12 项一致、1 项在基差容差内一致、0 项不一致**；但公开序列是 WTI 现货、平台按 CME 近月结算价结算，存在系统基差（见下） | EIA / FRED / CME / Yahoo 逐一尝试 + 复核 |",
)

edit(
    paper,
    "- 成交额最大的月度「touch」阶梯**不是划分**（各腿是独立的触及事件），且与免费公开序列（FRED DCOILWTICO / EIA RWTC）**20 项子检查中 9 项不一致**——原因是平台结算基准（Pyth/CME 近月）与公开序列（WTI 现货）不同轴，且「touch」≠「月内最高/最低」；**按 creation batch 对齐后复现率为 91.5%**，残差集中在边界档（≤ $7.25，多为 ≤ $2）；",
    "- 成交额最大的月度「touch」阶梯**不是划分**（各腿是独立的触及事件）。早期审计把它读成「月内最高/最低」再与公开序列比，**20 项子检查中 9 项不一致**；**2026-11-15 复核改用阶梯自己的结算规则**（月末最后交易日的触及/收盘）后，12 项**全部一致**（如 2026-03 触及 ↑$100 ↔ FRED 月内最高 104.69；2026-08 触及 ↓$80 ↔ 月内最低 76.78）。两种口径的差别不是矛盾，而是**比较对象不同**：前一种问「公开序列能否重建阶梯的月度极值」，后一种问「平台按自己的规则判定得对不对」；",
)

edit(
    paper,
    "- 2026-06 的分档阶梯**无法由公开数据复现**：FRED 月末收盘 70.56、EIA 月均 84.81，都落在胜出档 `$63-$70` 之外；",
    "- 2026-06 的分档阶梯胜出档 `$63-$70`：**在基差容差内一致**（FRED 月末收盘 70.56，仅高出上界 0.56；EIA 的 84.81 是当月均价而非结算价，不能用来判分档）。基准差来自公开序列是 WTI 库欣现货、平台按 CME CL 近月结算价结算；2026-02（`$65-$70` ↔ FRED 66.96）与 2026-03（`$90+` ↔ 102.86）则完全落在档内；",
)

edit(
    paper,
    "- **关键的核查边界**：唯一免费的一手近月结算价序列 EIA RCLC1 的覆盖**止于 2024-04-05**（周频末行 \"2024 Apr- 1 to Apr- 5\"，月频 2024 年仅 1–4 月），因此 **2025–2026 年的近月结算基准在免费公开数据上根本没有对应数值**——不是\"核对失败\"，而是\"无从核对\"。",
    "- **关键的核查边界（仍然存在）**：唯一免费的一手近月结算价序列 EIA RCLC1 的覆盖**止于 2024-04-05**（周频末行 \"2024 Apr- 1 to Apr- 5\"，月频 2024 年仅 1–4 月），因此 **2025–2026 年的近月结算价本身在免费公开数据上没有对应数值**。复核之所以还能做，是因为**日频代理** FRED DCOILWTICO 覆盖到 2026-11-11，能核对「月末最后交易日的收盘/触及」这一层；但它不是结算源本身，**只能给出基差容差内的核对，不能给出严格的一手核对**。",
)

edit(
    paper,
    "**判定：市场油价腿不满足可审计性条件，按设计审查的 Q4 降级为内部一致性检查**，不进入 π 的数值链路（详见 `research/energy-price-leg-admission.md`）。相应地，**主张强度也随之下调**：结算基准只写到「规则文本确证、数值不可复核」，2026-06 的数值不可断言。",
    "**判定（2026-11-15 复核后：结论不变，理由改变）**：平台油价腿在「按自己的结算规则复核」这一层是**自洽且几乎全部可复核**的（16 个已结算月度阶梯，0 项不一致，1 项仅差 0.56 美元），因此它作为**内部一致性检查**是有用的；但它**仍不满足准入规则**——R3/R4/R5 不通过、R6 的已结算分档月份只有 3 个（< 6）、公开序列只是基差代理而非 CME 一手结算文件。**降级结论不变**：按设计审查的 Q4，它不进入 π 的数值链路，情景权重仍取自公开可审计的 EIA RCLC1 序列。**主张强度上调一档**：结算基准可写到「规则文本确证 + 数值在公开代理序列的基差容差内可复核（0 项不一致）」，但仍不可写成「由公开序列完全核实」（详见 `research/energy-price-leg-admission.md`）。",
)

edit(
    paper,
    "8. **情景权重的性质（第二期）**：π(scenario) 的权重是公开油价序列的**历史频率**，不是前瞻概率，也不是市场信念；平台上的市场油价腿因不可审计而未进入链路（§4.6）。",
    "8. **情景权重的性质（第二期）**：π(scenario) 的权重是公开油价序列的**历史频率**，不是前瞻概率，也不是市场信念；平台上的市场油价腿按票 01/03 判定降级为内部一致性检查，未进入链路（§4.6）。",
)

edit(
    paper,
    "11. **油价情景序列的覆盖截止**：免费的一手近月结算价序列 EIA RCLC1 **止于 2024-04-05**，因此 (a) 情景权重反映的是 1983–2024 的历史频率，不是近两年的分布；(b) 2025–2026 的结算基准在公开数据上**无从核对**（不是核对失败），平台能源腿的审计性因此无法在本环境判定为通过或失败，只能记为不可审计。",
    "11. **油价情景序列的覆盖截止与代理的性质**：免费的一手近月结算价序列 EIA RCLC1 **止于 2024-04-05**，因此 (a) 情景权重反映的是 1983–2024 的历史频率，不是近两年的分布；(b) 2025–2026 只能用日频代理 FRED DCOILWTICO（覆盖到 2026-11-11）做**基差容差内**的核对（16 个已结算阶梯 0 项不一致、1 项差 0.56 美元），**不是**对 CME 近月结算价的一手核对——严格核对仍需付费/授权的 CME 结算文件。",
)

edit(
    paper,
    "6. **第二期（§4.6）**尝试用平台上的能源价格腿补这一环，结果是一个**否定证据加一个有价值的替代**：平台油价腿中只有互斥完备的分档阶梯符合第一期的方法学前提，却只有 2 个已结算月份，且其中 1 个无法由公开序列复现，因此它**不能充当可审计的政策代理**；替代做法是把 π 锚到**公开政策档位**（NGFS/ICAP）上，用**公开可审计的油价序列**给出情景权重，得到 E[π] = 120.78 USD/tCO₂、均值现值 2.33×10¹³ USD（第一期常数 π 视图的 4.03 倍，差额来自外部档位抬升与价格年份换算，A12）。",
    "6. **第二期（§4.6）**尝试用平台上的能源价格腿补这一环，结果是一个**否定证据加一个有价值的替代**：平台油价腿中只有互斥完备的分档阶梯符合第一期的方法学前提，已结算分档月份复核后为 3 个（< 6），且公开序列只是基差代理而非 CME 一手结算文件，因此它**不能充当可审计的政策代理**；替代做法是把 π 锚到**公开政策档位**（NGFS/ICAP）上，用**公开可审计的油价序列**给出情景权重，得到 E[π] = 120.78 USD/tCO₂、均值现值 2.33×10¹³ USD（第一期常数 π 视图的 4.03 倍，差额来自外部档位抬升与价格年份换算，A12）。",
)

# ------------------------------------------------------------- glossary ----
glossary = "GLOSSARY.md"

GLOSSARY_NEW_LEG = """A ladder whose underlying quantity is a traded commodity price rather than a physical climate variable. The platform's oil family contains two structurally different things: **settlement-price bracket ladders** (mutually exclusive partitions of the price space, resolved on the CME active-month settlement) and **"touch" ladders** (independent strike events, not a partition). Only the first satisfies the "Bracket ladder" requirement; three of them have settled (2026-02, 2026-03, 2026-06), fewer than the six the admission rule requires. Two auditability facts frame the verdict: the family's headline median spread of 0.001 is an artefact of settled legs' residual bookkeeping (on live/open legs the median is 0.040, with 42 of 74 above 0.03), and the only free first-party front-month settlement series (EIA RCLC1) **stops at 2024-04-05**, so the 2025-2026 settlement prices have no free first-party counterpart - the daily proxy FRED DCOILWTICO (to 2026-11-11) can only check them within a basis tolerance. The 2026-11-15 re-check against that proxy found **0 inconsistencies across 16 settled monthly ladders** (one bracket differs by 0.56 USD, i.e. within basis), so the leg's own verdicts are largely reproducible; the leg is nevertheless used in this project as an **internal-consistency check only**, never as an audited truth source or as a market weight."""

GLOSSARY_NEW_TWO_CHANNEL = """The separation of market belief's two possible routes into a service valuation: the **physical channel** (the implied distribution weights the service flow) and the **price channel** (a scenario-dependent shadow price). Computed by freezing one channel at a time inside the Monte Carlo and reporting each channel's variance share plus the interaction term. In the second phase the physical channel contributes 0.0001%-0.005% of the value variance and the price channel more than 99.95%: making the price assumption scenario-dependent makes the **external** price assumption even more dominant, it does not make the market more influential."""

SPANS: list[tuple[str, str, str, str]] = [
    (
        glossary,
        "## Energy-price leg",
        "## Two-channel decomposition",
        "## Energy-price leg\n\n" + GLOSSARY_NEW_LEG + "\n\n",
    ),
    (
        glossary,
        "## Two-channel decomposition",
        "\n",
        "## Two-channel decomposition\n\n" + GLOSSARY_NEW_TWO_CHANNEL + "\n",
    ),
]

# ----------------------------------------------------------- ticket 01 ----
ticket = ".scratch/polymarket-eco-value-chain/issues/01-energy-price-leg-family.md"

edit(
    ticket,
    "**留待网络/数据恢复后的复核项**：CME 原始结算文件复核 2026-06 分档；gamma-api 抓取全部已结算 `CL_settle_bracket`（若 ≥6 个已结算月份通过公开序列复核，则可按 Q1 恢复「市场油价分布给出情景权重」的版本）；取得平台结算基准原文。",
    """**2026-11-15 复核（VPN 可用，已执行）**：用 gamma-api 重新普查油价月度阶梯（查询词 8 组、事件 133 个），得到 **16 个已结算月度阶梯**：3 个分档（2026-02 `$65-$70`、2026-03 `$90+`、2026-06 `$63-$70`）、8 个「月内触及最高/最低」、2 个「月末触及」、3 个「月末收于上方」。逐条对照 FRED DCOILWTICO：**12 项一致、1 项在基差容差内一致（2026-06，70.56 vs 档上界 70）、0 项不一致**。证据：`research/raw/oil_settled_recheck.json`（脚本 `oil_settled_recheck.py`、`probe_settle_titles.py`）。

**复核后的口径修正（结论不变，理由与主张强度改变）**：
- 早期审计的「20 项子检查 9 项不一致」是把 touch 阶梯读成「月内极值」再与公开序列比；按阶梯**自己的结算规则**（月末最后交易日的触及/收盘）复核，**不一致为 0**。两种口径回答不同问题：前者问「公开序列能否重建阶梯」，后者问「平台判定是否正确」。
- 已结算分档月份由 2 个增至 **3 个**（仍 < 6，R6 依旧不通过）。
- 公开序列的性质要说准：FRED DCOILWTICO 是 **WTI 库欣现货日频**，平台按 **CME CL 近月结算价**结算，两者有系统基差；因此 R7 由「不通过」上调为「**部分通过（基差容差内可核对）**」，但**严格核对仍需付费/授权的 CME 结算文件**（EIA RCLC1 覆盖止于 2024-04-05）。

**留待网络/数据恢复后的复核项**：取得 CME 原始结算文件（2025–2026 近月结算价），把基差容差核对升级为一手核对；若已结算分档月份 ≥6 且一手可核，则可按 Q1 恢复「市场油价分布给出情景权重」的版本。""",
)

# ----------------------------------------------------------------- map ----
mapfile = ".scratch/polymarket-eco-value-chain/map.md"

edit(
    mapfile,
    "- **能源腿的可审计性复核**：需要 gamma-api 恢复可达 + CME 原始结算文件，复核全部已结算 `CL_settle_bracket`（若 ≥6 个已结算月份能由公开序列复现，则恢复「市场油价分布给出情景权重」的版本）。**已知硬约束（2026-11-15 核查）**：唯一免费的一手近月结算价序列 EIA RCLC1 **覆盖止于 2024-04-05**，故 2025–2026 的结算基准在免费公开数据上**无从核对**——复核需要付费/授权的 CME 原始结算文件，或 2024-04 之后的其他近月结算价来源。详见 `research/energy-price-leg-admission.md` 的复核清单与 `research/raw/eia_rclc1_coverage.json`。",
    "- **能源腿的可审计性复核**：**已执行一轮（2026-11-15，VPN 可用）**：gamma-api 重新普查得 16 个已结算月度阶梯（其中分档 3 个），逐条对照 FRED DCOILWTICO **0 项不一致、1 项基差容差内一致**；结论（降级为内部一致性检查）不变，但主张强度上调一档。**剩余缺口**：严格的一手核对需要付费/授权的 CME 原始结算文件（EIA RCLC1 覆盖止于 2024-04-05，日频代理 FRED DCOILWTICO 只能给出基差容差）；若已结算分档月份 ≥6 且一手可核，才恢复「市场油价分布给出情景权重」的版本。证据：`research/raw/oil_settled_recheck.json`。",
)

edit(
    mapfile,
    "- **π 档位的价格年份统一**（NGFS 用 US$2010/tCO₂，ICAP 用 2025 年美元）：第二期按各自口径引用、不做换算；若要把三档放进同一张价格轴，需引入换算假设（另开一票）。",
    "- ~~**π 档位的价格年份统一**~~：**已解决（2026-11-15，假设 A12）**：用美国 GDP 隐含平减指数（FRED GDPDEF，2005=100，年度均值）把 NGFS 的 US$2010 档位折到 2025 年美元，**因子 1.4380**，并做 ±20% 敏感性（E[π] 102.11 / 120.78 / 139.45 USD/tCO₂）。换算本身是显式假设（§5.3 局限 10）。",
)

edit(
    mapfile,
    "- [能源价格腿族](issues/01-energy-price-leg-family.md)（research，2026-11-15 定案）：平台油价腿**不可审计**——touch 阶梯不是划分（20 项子检查 9 项与 FRED/EIA 不一致），唯一的分档阶梯已结算仅 2 个月且 1 个无法复现；按票 03 第 4 问**降级为内部一致性检查**，情景权重改由公开 EIA RCLC1 月度序列给出。论证：`research/energy-price-leg-admission.md`。",
    "- [能源价格腿族](issues/01-energy-price-leg-family.md)（research，2026-11-15 定案 + 当日复核）：平台油价腿**不满足准入规则**——touch 阶梯不是划分，已结算分档阶梯复核后为 3 个（< 6），公开序列只是基差代理而非 CME 一手结算文件；按票 03 第 4 问**降级为内部一致性检查**，情景权重改由公开 EIA RCLC1 月度序列给出。复核口径：按阶梯自身结算规则对照 FRED DCOILWTICO，16 个已结算月度阶梯**0 项不一致**。论证：`research/energy-price-leg-admission.md`。",
)

# ----------------------------------------------------------------- ADR ----
adr = "docs/adr/0002-shadow-price-becomes-a-scenario-function.md"

edit(
    adr,
    "## 定案（2026-11-15）",
    """## 2026-11-15 复核后的口径修正

同日用 gamma-api 重新普查油价月度阶梯：16 个已结算月度阶梯（其中分档 3 个），按阶梯**自身结算规则**对照 FRED DCOILWTICO，**0 项不一致、1 项基差容差内一致**。因此本 ADR 的**结论不变**（降级为内部一致性检查，情景权重取自公开 EIA RCLC1 序列），但**理由与主张强度改变**：审计性由「不可核对」上调为「可在基差容差内核对」，严格的一手核对仍需付费/授权的 CME 结算文件。

## 定案（2026-11-15）""",
)

# ------------------------------------------------------------- handoff ----
handoff = ".scratch/polymarket-eco-value-chain/handoff-phase2-2026-11-15.md"

edit(
    handoff,
    "- **否定证据**：`oil_price_level` 族 2,688 腿 / 3.27 亿美元成交额 / 中位价差 0.001 / 353 事件；touch 阶梯**不是划分**，与公开序列 20 项子检查中 **9 项不一致**；唯一分档阶梯已结算仅 **2 个月**，其中 2026-06（`$63-$70`）无法由 FRED 月末 70.56 / EIA 月均 84.81 复现 → **不可审计，降级**。",
    "- **否定证据（含 2026-11-15 复核）**：`oil_price_level` 族 2,688 腿 / 3.27 亿美元成交额 / 中位价差 0.001 / 353 事件；touch 阶梯**不是划分**；已结算分档阶梯 **3 个**（< 6）；按阶梯自身结算规则对照 FRED DCOILWTICO：**16 个已结算月度阶梯 0 项不一致、1 项基差容差内一致（2026-06，70.56 vs 档上界 70）** → 结论「降级为内部一致性检查」不变，但主张强度上调一档（证据：`research/raw/oil_settled_recheck.json`）。",
)

edit(
    handoff,
    "2. **能源腿复核**（下一张票）：需要 gamma-api 恢复 + CME 原始结算文件，复核全部已结算 `CL_settle_bracket`。若 ≥6 个已结算月份能由公开序列复现，可恢复「市场油价分布给出情景权重」的版本。",
    "2. **能源腿复核**：已用 gamma-api 做过一轮（16 个已结算月度阶梯，0 项不一致），**剩余缺口**是 CME 原始结算文件（2025–2026 近月结算价），把基差容差核对升级为一手核对；若已结算分档月份 ≥6 且一手可核，可恢复「市场油价分布给出情景权重」的版本。",
)

edit(
    handoff,
    "3. **π 档位的价格年份统一**：NGFS 为 US$2010/tCO₂、ICAP 为 2025 USD，本期按各自口径引用、**未换算**；若要放进同一价格轴需另开一票（引入换算假设）。",
    "3. ~~**π 档位的价格年份统一**~~：**已解决（假设 A12）**：NGFS US$2010/tCO₂ 用美国 GDP 隐含平减指数折到 2025 年美元，**因子 1.4380**，±20% 敏感性（E[π] 102.11 / 120.78 / 139.45）。",
)

edit(
    handoff,
    "1. **数据刷新**：2026-11-14 的刷新失败（gamma-api 不可达，WinError 10060），样本仍 N=30，详见 `data/processed/refresh_log.md`。需要 Warp VPN 才能重试；刷新只纳入已结算月份。",
    "1. **数据刷新**：**2026-11-15 已成功一次**（新快照 `data/raw/20261115T025554Z`）：已结算样本没有增加（N 仍 30），全链路关键数字逐位不变；唯一差异是未结算的 2026-11 阶梯实时报价，已回滚以保持已发布产物冻结。`reproduce.py` 的默认快照改为读取 `panel_summary.json` 里记录的快照。详见 `data/processed/refresh_log.md`。",
)

# ---------------------------------------------------------------- apply ----
for path, old, new in EDITS:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{path}: expected 1 occurrence, found {count} for:\n{old[:120]}")
    p.write_text(text.replace(old, new), encoding="utf-8")
    print(f"edited {path}")

for path, start, end, new in SPANS:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    i = text.index(start)
    j = text.index(end, i + len(start))
    p.write_text(text[:i] + new + text[j:], encoding="utf-8")
    print(f"spanned {path}: {start!r}")
