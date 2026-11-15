"""Record the exhaustive tag-crawl census (2026-11-15) in paper, ticket, glossary, ADR, admission note and handoff."""

from pathlib import Path

CENSUS = (
    "**穷举式复核（2026-11-15）**：Gamma 的 Oil(309) / crude-oil(250) / energy(404) 三个 tag 共 610 个事件被完整分页爬取，"
    "模板构成为月度结算分档 2、周度 hit 33、日度 close 142、月度 hit 11、日度结算 1、其余 421；"
    "标题含 settle/range/monthly 的事件仅 3 个（2026-03 月度、2026-04-08 日度、2026-06 月度）。"
    "与自由文本搜索合起来，**全平台的月度结算分档阶梯最多 3 个月**，因此"
    "**「市场油价分布给出情景权重」这条路线不是检索不足、而是确定关闭**（R6 不通过为终局结论）。"
)


def edit(path: str, pairs: list[tuple[str, str]]) -> None:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{path}: pattern count {text.count(old)} for {old[:60]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print(f"updated {path}")


# --- paper -----------------------------------------------------------------
edit(
    "paper/draft.md",
    [
        (
            "**2026-11-15 复核后已结算月份由 2 个增至 3 个**（2026-02、2026-03、2026-06），仍 < 6",
            "**2026-11-15 复核后已结算月份由 2 个增至 3 个**（2026-02、2026-03、2026-06），仍 < 6；"
            "穷举式 tag 爬取确认全平台月度分档阶梯最多就是这 3 个月",
        ),
        (
            "月度阶梯只有 12 个事件（复核后按已结算计 16 个）、跨年不可比。",
            "月度阶梯只有 12 个事件（复核后按已结算计 16 个）、跨年不可比。\n\n"
            + CENSUS,
        ),
        (
            "R6 的已结算分档月份只有 3 个（< 6）",
            "R6 的已结算分档月份只有 3 个（< 6，穷举爬取确认这是全平台的上限而非检索缺口）",
        ),
    ],
)

# --- ticket 01 -------------------------------------------------------------
edit(
    ".scratch/polymarket-eco-value-chain/issues/01-energy-price-leg-family.md",
    [
        (
            "## Answer",
            "## Answer\n\n"
            "> **2026-11-15 追加（穷举式复核）**：对 Gamma 的 Oil(309) / crude-oil(250) / energy(404) 三个 tag 做完整分页爬取，"
            "共 610 个事件，模板构成：月度结算分档 2、周度 hit 33、日度 close 142、月度 hit 11、日度结算 1、其余 421；"
            "标题含 settle 的事件仅 3 个。结合自由文本搜索找到的 2026-02，全平台月度结算分档阶梯最多 3 个月。"
            "**结论：R6 不通过是终局结论，「用市场油价分布作情景权重」的路线关闭**"
            "（不是检索不足，也不再是「等更多月份结算」的可执行计划）。",
        ),
    ],
)

# --- glossary --------------------------------------------------------------
edit(
    "GLOSSARY.md",
    [
        (
            "Only the first satisfies the \"Bracket ladder\" requirement; three of them have settled (2026-02, 2026-03, 2026-06), fewer than the six the admission rule requires.",
            "Only the first satisfies the \"Bracket ladder\" requirement; an exhaustive crawl of the platform's oil tags (2026-11-15) finds only three settled monthly brackets (2026-02, 2026-03, 2026-06), fewer than the six the admission rule requires, so the \"market oil distribution supplies the scenario weights\" route is closed rather than pending.",
        ),
    ],
)

# --- admission note --------------------------------------------------------
note = Path("research/energy-price-leg-admission.md")
text = note.read_text(encoding="utf-8")
section = (
    "\n\n## 8. 穷举式复核（2026-11-15，tag 爬取）\n\n"
    "自由文本搜索有每查询 100 条的上限，可能漏检。因此对 Gamma 的 Oil(309)、crude-oil(250)、energy(404) 三个 tag 做了完整分页爬取。\n\n"
    "| 项 | 结果 |\n|---|---|\n"
    "| 爬取事件数 | 610（Oil tag 604，crude-oil 2，energy 5） |\n"
    "| 模板构成 | 月度结算分档 2；周度 hit 33；日度 close 142；月度 hit 11；日度结算 1；其余 421 |\n"
    "| 标题含 settle / range / monthly 的事件 | 3（2026-03 月度、2026-04-08 日度、2026-06 月度） |\n"
    "| 与搜索结果的并集 | 月度结算分档最多 3 个月（2026-02、2026-03、2026-06） |\n"
    "| 结算核对 | 2026-03 `$90+` 一致；2026-06 `$63-$70` 在基差容差内一致（差 0.56 美元）；0 项不一致 |\n\n"
    "**结论**：R6（月度分档阶梯 ≥ 6 个已结算月份）不通过是**终局结论**，而不是「等更多月份结算」的可执行计划——"
    "平台根本没有更多月度分档阶梯。「市场油价分布给出情景权重」这条路线关闭，情景权重只能来自公开可审计的 EIA RCLC1 序列。\n\n"
    "证据：`research/raw/oil_bracket_census2.json`（分档逐条）、`research/raw/oil_family_census3.json`（模板普查）。\n"
)
note.write_text(text.rstrip("\n") + section, encoding="utf-8")
print("updated research/energy-price-leg-admission.md")

# --- ADR -------------------------------------------------------------------
adr = Path("docs/adr/0002-shadow-price-becomes-a-scenario-function.md")
text = adr.read_text(encoding="utf-8")
marker = "## 2026-11-15 复核后的口径修正"
if marker in text:
    text = text.replace(
        marker,
        marker + "\n\n穷举式 tag 爬取补充：全平台月度结算分档阶梯最多 3 个月（2026-02、2026-03、2026-06），"
        "R6 不通过为终局结论，「市场油价分布作情景权重」的路线关闭；其余口径不变。",
        1,
    )
else:
    text = text.rstrip("\n") + (
        "\n\n## 2026-11-15 穷举复核后的口径修正\n\n穷举式 tag 爬取补充：全平台月度结算分档阶梯最多 3 个月"
        "（2026-02、2026-03、2026-06），R6 不通过为终局结论，「市场油价分布作情景权重」的路线关闭；其余口径不变。\n"
    )
adr.write_text(text, encoding="utf-8")
print("updated ADR 0002")

# --- handoff ---------------------------------------------------------------
handoff = Path(".scratch/polymarket-eco-value-chain/handoff-phase2-2026-11-15.md")
text = handoff.read_text(encoding="utf-8")
old = "2. **能源腿复核**"
if old in text:
    text = text.replace(
        old,
        "2. **能源腿复核（已终局）**：2026-11-15 的穷举式 tag 爬取确认全平台月度结算分档阶梯最多 3 个月，"
        "R6 不通过是终局结论，「市场油价分布作情景权重」的路线已关闭；"
        "剩余唯一硬约束是**一手 CME 结算文件**（2025–2026，付费/授权），"
        "在此之前该腿只能作为内部一致性检查。\n"
        "2b. **能源腿复核（历史）**",
        1,
    )
    handoff.write_text(text, encoding="utf-8")
    print("updated handoff")
else:
    print("handoff: marker not found, skipped")
