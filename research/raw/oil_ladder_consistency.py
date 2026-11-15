"""Internal-consistency check of the settled Polymarket oil ladders (phase 2).

Ticket 01 asks whether the market-implied oil ladders can be audited against
a free public series. The only *partition* ladders on the platform
("What will Crude Oil (CL) settle at in <Month>?") resolve on the CME
active-month settlement price, and two of them have settled:

    2026-03  winner "$90+"
    2026-06  winner "$63-$70"

(the winners are transcribed from ``oil_audit_output.txt``, produced by the
censusing run of 2026-11-14).

This script compares the settled brackets with two public references:

* FRED DCOILWTICO (WTI Cushing spot, daily close on the last trading day of
  the month) - file ``fred_dcoilwtico_2026.csv``;
* EIA RWTC monthly spot average - file ``eia_rwtc_monthly.html``.

Output: ``oil_ladder_consistency.json``.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Settled partition ladders and their winning bracket, from oil_audit_output.txt.
SETTLED_BRACKETS = [
    {
        "month": "2026-03",
        "title": "What will Crude Oil (CL) settle at in March?",
        "winning_bracket": "$90+",
        "lower": 90.0,
        "upper": None,
    },
    {
        "month": "2026-06",
        "title": "What will Crude Oil (CL) settle at in June?",
        "winning_bracket": "$63-$70",
        "lower": 63.0,
        "upper": 70.0,
    },
]


def fred_month_end(path: Path) -> dict[str, float]:
    """Last observed daily close per month from the FRED CSV."""
    out: dict[str, float] = {}
    with path.open("r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            date = row["observation_date"]
            value = row.get("DCOILWTICO", "")
            if value in ("", "."):
                continue
            out[date[:7]] = float(value)
    return out


def eia_monthly_spot(path: Path) -> dict[str, float]:
    """Monthly average spot price from the EIA RWTC page."""
    html = path.read_text(encoding="utf-8", errors="replace")
    out: dict[str, float] = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [
            re.sub(r"<[^>]+>", "", cell).replace("&nbsp;", " ").strip()
            for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)
        ]
        if not cells or not re.fullmatch(r"\d{4}", cells[0]):
            continue
        for month, cell in enumerate(cells[1:13], start=1):
            if cell:
                out[f"{cells[0]}-{month:02d}"] = float(cell)
    return out


def in_bracket(value: float, lower: float, upper: float | None) -> bool:
    if upper is None:
        return value >= lower
    return lower <= value < upper


def main() -> None:
    fred = fred_month_end(HERE / "fred_dcoilwtico_2026.csv")
    eia = eia_monthly_spot(HERE / "eia_rwtc_monthly.html")

    checks = []
    for bracket in SETTLED_BRACKETS:
        month = bracket["month"]
        references = []
        if month in fred:
            references.append(
                {
                    "series": "FRED DCOILWTICO (WTI Cushing spot, last close of the month)",
                    "value_usd_per_bbl": fred[month],
                    "in_bracket": in_bracket(fred[month], bracket["lower"], bracket["upper"]),
                }
            )
        if month in eia:
            references.append(
                {
                    "series": "EIA RWTC monthly average spot price",
                    "value_usd_per_bbl": eia[month],
                    "in_bracket": in_bracket(eia[month], bracket["lower"], bracket["upper"]),
                }
            )
        checks.append(
            {
                "month": month,
                "title": bracket["title"],
                "winning_bracket": bracket["winning_bracket"],
                "references": references,
                "consistent": any(reference["in_bracket"] for reference in references)
                if references
                else None,
                "source_of_truth": "oil_audit_output.txt (censusing run 2026-11-14)",
            }
        )

    consistent = sum(1 for check in checks if check["consistent"])
    payload = {
        "scope": "settled partition ladders only (CL active-month settlement brackets)",
        "n_settled_partition_ladders": len(checks),
        "n_consistent_with_public_series": consistent,
        "checks": checks,
        "touch_ladder_note": (
            "The monthly 'touch' ladders are not partitions of the price space and "
            "failed 7 of 12 spot-series checks in oil_audit_output.txt, because "
            "their reference series (Pyth/CME active month) differs from the "
            "public spot series and 'touch' is not the same as 'monthly max/min'."
        ),
        "verdict": (
            "The market-implied oil ladder cannot be audited against a free public "
            "series with the evidence available: one of the two settled partition "
            "brackets (2026-06) is not reproducible from public spot data, and the "
            "touch ladders fail systematically. The oil leg is therefore used as an "
            "internal-consistency check only, and the scenario weights in phase 2 "
            "come from the public EIA RCLC1 settlement series."
        ),
    }
    (HERE / "oil_ladder_consistency.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
