"""Record the decision not to use the CME or CLOB APIs.

The user decided (2026-11-15) that this project must not use CME data or the
Polymarket CLOB API. The already frozen snapshots stay untouched (they are
the evidence base for the phase-1 numbers), but every future plan, limitation
and code path has to state the choice instead of treating the missing CME
settlement files as an open item.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DRAFT = REPO / "paper" / "draft.md"
ADR2 = REPO / "docs" / "adr" / "0002-shadow-price-becomes-a-scenario-function.md"
PHASE4 = REPO / ".scratch" / "polymarket-eco-value-chain-phase4"
HANDOFF = PHASE4 / "handoff-phase4-2026-11-15.md"
MAP = PHASE4 / "map.md"

CHOICE = (
    "**本项目不使用 CME 或 Polymarket CLOB 接口**（2026-11-15 作者决定）："
    "油价腿的一手结算文件不再追取，CLOB 历史价也不再抓取；"
    "已冻结入库的第一期快照仍是数字的唯一来源。"
)


def sub(path: Path, pattern: str, repl: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(pattern, repl, text, count=count, flags=re.S)
    if n != count:
        raise SystemExit(f"{path.name}: expected {count} replacement(s), got {n} for {pattern[:50]}")
    path.write_text(new, encoding="utf-8")


def main() -> int:
    # --- paper: data table row for the leg price history -------------------
    sub(
        DRAFT,
        r"\| 腿价历史 \| `clob\.polymarket\.com/prices-history`（日频） \| 结算前隐含分布 \| 同上 \|",
        "| 腿价历史 | 第一期快照内已冻结的 `clob.polymarket.com/prices-history`（日频）；"
        "**本期起不再使用 CLOB 接口** | 结算前隐含分布 | 同上 |",
    )

    # --- paper: limitation 11 ------------------------------------------------
    sub(
        DRAFT,
        r"11\. \*\*油价情景序列的覆盖截止与代理的性质\*\*：([^\n]+?)\n",
        "11. **油价情景序列的覆盖截止与代理的性质**：\\1 "
        + CHOICE
        + "因此本文把「严格一手核对」列为**方法边界**而非待办事项：主张强度停在"
        "「规则文本确证 + 数值在公开代理序列的基差容差内可复核（16 个已结算阶梯 0 项不一致）」。\n",
    )

    # --- paper: unverified items ---------------------------------------------
    sub(
        DRAFT,
        r"\*\*CME 近月原油结算价的一手文件（2025–2026）尚未取得\*\*，因此油价腿的公开序列核对仍止于基差容差",
        "**本项目不使用 CME 接口（作者决定），因此油价腿的公开序列核对止于基差容差**",
    )
    sub(
        DRAFT,
        r"CME 原始结算文件需付费或申请，未纳入；",
        "CME 原始结算文件按作者决定不再纳入；",
    )
    sub(
        DRAFT,
        r"CME 原始结算文件与 EIA 2024-05 之后的近月结算价仍未取得。",
        "CME 原始结算文件与 EIA 2024-05 之后的近月结算价按作者决定不再追取；"
        "这构成本文的审计性边界，而不是待补数据。",
    )

    # --- ADR 0002 -------------------------------------------------------------
    text = ADR2.read_text(encoding="utf-8")
    marker = "严格的一手核对仍需付费/授权的 CME 结算文件。"
    if marker in text:
        text = text.replace(
            marker,
            marker + "**（2026-11-15 作者决定：本项目不使用 CME 或 CLOB 接口，"
            "故该核对不再追取；油价腿的「内部一致性检查」定位不变。）**",
        )
        ADR2.write_text(text, encoding="utf-8")
    else:
        raise SystemExit("ADR 0002 marker not found")

    # --- phase-4 handoff ------------------------------------------------------
    sub(
        HANDOFF,
        r"## 5\. 下一期（用户已确认顺序）\n",
        "## 5. 下一期（用户已确认顺序）\n\n"
        "> **2026-11-15 追加决定**：本项目**不使用 CME 或 Polymarket CLOB 接口**。"
        "`collect.py` 的 CLOB 历史价下载已改为默认关闭（`--with-clob-history` 需显式开启），"
        "油价腿的一手结算核对不再追取。已冻结的第一期快照不受影响。\n",
    )

    # --- phase-4 map ----------------------------------------------------------
    if MAP.exists():
        text = MAP.read_text(encoding="utf-8")
        if "不使用 CME" not in text:
            MAP.write_text(
                text
                + "\n## 2026-11-15 追加决定\n\n"
                "- 本项目不使用 CME 或 Polymarket CLOB 接口；"
                "`collect.py` 的 CLOB 历史价下载默认关闭。\n"
                "- 油价腿的一手结算核对（付费 CME 文件）不再作为后续计划，"
                "相关缺口写入论文局限与未核实项。\n",
                encoding="utf-8",
            )

    print("recorded the no-CME / no-CLOB decision")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
