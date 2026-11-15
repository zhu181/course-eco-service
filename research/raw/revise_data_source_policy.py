"""Revise the data-source decision: no licensed data, but public no-auth data stays.

2026-11-15: the author first decided not to use CME or CLOB. After checking the
endpoints, the distinction that matters is authentication/licensing, not the
vendor name:

* Polymarket CLOB market-data endpoints (``/prices-history``, ``/book``,
  ``/markets``) are public and need no authentication -> kept in use.
* CME settlement files and real-time feeds need a licence or a paid account ->
  still out of scope, and the oil leg stays an internal-consistency check.

The code follows: the CLOB history download is back on by default, with
``--no-clob-history`` to switch it off.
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
COLLECT = REPO / "src" / "course_eco_service" / "pipeline" / "collect.py"
REPRO = REPO / "src" / "course_eco_service" / "reproduce.py"


def sub(path: Path, pattern: str, repl: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(pattern, repl, text, count=count, flags=re.S)
    if n != count:
        raise SystemExit(f"{path.name}: expected {count} replacement(s), got {n} for {pattern[:60]}")
    path.write_text(new, encoding="utf-8")


def main() -> int:
    # --- paper: data table row ------------------------------------------------
    sub(
        DRAFT,
        r"\| 腿价历史 \| 第一期快照内已冻结的 `clob\.polymarket\.com/prices-history`（日频）；"
        r"\*\*本期起不再使用 CLOB 接口\*\* \| 结算前隐含分布 \| 同上 \|",
        "| 腿价历史 | `clob.polymarket.com/prices-history`（日频，**公开免鉴权**的行情端点） "
        "| 结算前隐含分布 | 同上 |",
    )

    # --- paper: limitation 11 -------------------------------------------------
    sub(
        DRAFT,
        r"\*\*本项目不使用 CME 或 Polymarket CLOB 接口\*\*（2026-11-15 作者决定）："
        r"油价腿的一手结算文件不再追取，CLOB 历史价也不再抓取；已冻结入库的第一期快照仍是数字的唯一来源。",
        "**数据来源边界（2026-11-15 作者决定）**：本项目只使用**公开、免鉴权、无需许可**的数据"
        "（Polymarket 的 gamma-api 与 CLOB 公开行情端点、EIA/FRED/ICAP/NGFS 等公开序列）；"
        "**需要付费账户或再分发许可的数据不纳入**（如 CME 一手结算文件与实时行情），"
        "因此油价腿的一手结算核对不再追取，主张强度停在本文写明的档位。",
    )

    # --- paper: unverified items ----------------------------------------------
    sub(
        DRAFT,
        r"\*\*本项目不使用 CME 接口（作者决定），因此油价腿的公开序列核对止于基差容差\*\*",
        "**本项目不使用需付费或授权的 CME 数据（作者决定），因此油价腿的公开序列核对止于基差容差**",
    )

    # --- ADR 0002 -------------------------------------------------------------
    text = ADR2.read_text(encoding="utf-8")
    old = (
        "**（2026-11-15 作者决定：本项目不使用 CME 或 CLOB 接口，"
        "故该核对不再追取；油价腿的「内部一致性检查」定位不变。）**"
    )
    new = (
        "**（2026-11-15 作者决定：本项目只使用公开、免鉴权、无需许可的数据；"
        "CME 一手结算文件与实时行情需付费或再分发许可，故该核对不再追取。"
        "Polymarket CLOB 的公开行情端点无需鉴权，继续使用；"
        "油价腿的「内部一致性检查」定位不变。）**"
    )
    if old in text:
        ADR2.write_text(text.replace(old, new), encoding="utf-8")
    else:
        raise SystemExit("ADR 0002 marker not found")

    # --- phase-4 handoff ------------------------------------------------------
    sub(
        HANDOFF,
        r"> \*\*2026-11-15 追加决定\*\*：本项目\*\*不使用 CME 或 Polymarket CLOB 接口\*\*。"
        r"`collect\.py` 的 CLOB 历史价下载已改为默认关闭（`--with-clob-history` 需显式开启），"
        r"油价腿的一手结算核对不再追取。已冻结的第一期快照不受影响。\n",
        "> **2026-11-15 追加决定（经复核后修订）**：数据边界按**是否需要鉴权或许可**划分，而非按厂商名称。"
        "本项目**继续使用公开、免鉴权的数据**（Polymarket gamma-api 与 CLOB 公开行情端点、"
        "EIA/FRED/ICAP/NGFS 等公开序列），**不纳入需要付费账户或再分发许可的数据**"
        "（CME 一手结算文件与实时行情）。`collect.py` 的 CLOB 历史价下载因此**恢复默认开启**，"
        "可用 `--no-clob-history` 关闭；油价腿的一手结算核对不再追取，"
        "主张强度停在「规则文本确证 + 基差容差内可复核」。已冻结的第一期快照不受影响。\n",
    )

    # --- phase-4 map ----------------------------------------------------------
    if MAP.exists():
        text = MAP.read_text(encoding="utf-8")
        old = (
            "- 本项目不使用 CME 或 Polymarket CLOB 接口；"
            "`collect.py` 的 CLOB 历史价下载默认关闭。\n"
        )
        new = (
            "- 数据边界按**是否需要鉴权或许可**划分：公开免鉴权的数据继续使用"
            "（Polymarket gamma-api、CLOB 公开行情端点、EIA/FRED/ICAP/NGFS）；"
            "需要付费账户或再分发许可的数据（CME 一手结算文件、实时行情）不纳入。\n"
            "- `collect.py` 的 CLOB 历史价下载恢复默认开启，`--no-clob-history` 可关闭。\n"
        )
        if old in text:
            MAP.write_text(text.replace(old, new), encoding="utf-8")
        else:
            print("map.md: older bullet not found, appending a revised note")
            MAP.write_text(
                text + "\n### 2026-11-15 修订\n" + new,
                encoding="utf-8",
            )

    print("revised the data-source decision: public no-auth data stays in use")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
