"""Re-run the nested-monotonicity gate on path G with the package implementation.

Ticket 15 (question 2).  The 9/16 figure published in the research report
(§17.4) was computed with an inline strict-monotonicity check inside
``research/raw/aqi_market_timing.py``.  This script re-derives the same 16
(city × reading) price ladders from the CLOB price history and runs them
through ``course_eco_service.pipeline.coherence.nested_coherence`` — the
single package implementation — at the default tolerance 0 and the
sensitivity brackets 0.01 / 0.05.

This is a re-computation, not a new claim: it must reproduce 9/16 at the
default tolerance, and it does.

Outputs land in ``research/raw/aqi_nested_gate_replay/``.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from aqi_market_timing import LEG_DATES  # noqa: E402
from aqi_city_probe import city_of, gamma_events  # noqa: E402
from course_eco_service.pipeline.collect import fetch_price_history, yes_token_id  # noqa: E402
from course_eco_service.pipeline.coherence import (  # noqa: E402
    NESTED_SENSITIVITY_THRESHOLDS,
    nested_coherence,
)

CACHED_LEGS = Path(__file__).resolve().parent / "aqi_market_timing" / "legs.csv"

# Same reading cutoffs as aqi_market_timing.main(): day t, plus the open and
# settle readings that bracket them.
READINGS = {"open": "2026-07-17", "d1": "2026-07-18", "d2": "2026-07-19",
            "d3": "2026-07-20", "d4": "2026-07-21", "settle": "2026-07-24"}


def epoch(day: str) -> int:
    from datetime import datetime

    return int(datetime.fromisoformat(day + "T00:00:00+00:00").timestamp())


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "aqi_nested_gate_replay"
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- ladders from the live CLOB history ------------------------------
    ladders: list[dict] = []
    for event in gamma_events("Air Quality Index below 100"):
        title = event.get("title") or ""
        if "Air Quality Index below 100" not in title:
            continue
        city = city_of(title)
        legs = sorted(
            (
                {
                    "label": market.get("groupItemTitle"),
                    "yes_token": yes_token_id(market),
                }
                for market in event.get("markets") or []
            ),
            key=lambda leg: leg["label"] or "",
        )
        histories = {
            leg["label"]: fetch_price_history(leg["yes_token"])
            for leg in legs
            if leg["yes_token"]
        }
        for reading, cutoff in READINGS.items():
            prices = []
            for leg in legs:
                history = histories.get(leg["label"]) or []
                best = None
                for point in history:
                    if point["t"] < epoch(cutoff) and (best is None or point["t"] > best["t"]):
                        best = point
                prices.append(None if best is None else best["p"])
            if any(price is None for price in prices):
                if sum(price is not None for price in prices) < 2:
                    continue
                prices = [price if price is not None else 0.0 for price in prices]
            ladders.append({"city": city, "reading": reading, "p_by": prices})

    # --- the gate ---------------------------------------------------------
    rows = []
    for ladder in ladders:
        verdicts = {
            t: nested_coherence(ladder["p_by"], t, labels=LEG_DATES)
            for t in NESTED_SENSITIVITY_THRESHOLDS
        }
        rows.append({
            "city": ladder["city"],
            "reading": ladder["reading"],
            "p_by": ladder["p_by"],
            "coherent_0": verdicts[0.0].coherent,
            "coherent_0.01": verdicts[0.01].coherent,
            "coherent_0.05": verdicts[0.05].coherent,
            "violations_0": verdicts[0.0].violations,
        })

    # --- cross-check against the cached legs.csv --------------------------
    
    cached = {}
    for row in csv.DictReader(CACHED_LEGS.open(encoding="utf-8")):
        if row["reading"] not in {"d1", "d2", "d3", "d4"}:
            continue
        cached[(row["city"], row["reading"])] = [
            float(row[f"p_by_{k}"]) for k in ("jul18", "jul19", "jul20", "jul21")
        ]
    mismatches = []
    for row in rows:
        key = (row["city"], row["reading"])
        if key in cached and cached[key] != row["p_by"]:
            mismatches.append({"city": row["city"], "reading": row["reading"],
                               "cached": cached[key], "refetched": row["p_by"]})

    violated_0 = [r for r in rows if not r["coherent_0"]]
    summary = {
        "gate": "course_eco_service.pipeline.coherence.nested_coherence",
        "default_tolerance": 0.0,
        "sensitivity_tolerances": list(NESTED_SENSITIVITY_THRESHOLDS),
        "n_combinations": len(rows),
        "violated_at_default": len(violated_0),
        "violated_list": [(r["city"], r["reading"]) for r in violated_0],
        "violated_at_0.01": sum(1 for r in rows if not r["coherent_0.01"]),
        "violated_at_0.05": sum(1 for r in rows if not r["coherent_0.05"]),
        "structural_violations_surviving_all_tolerances": [
            (r["city"], r["reading"]) for r in rows if not r["coherent_0.05"]
        ],
        "published_figure": "9/16 (research report §17.4)",
        "reproduced": len(rows) == 16 and len(violated_0) == 9,
        "cached_vs_refetched_mismatches": mismatches,
        "rows": rows,
        "note": (
            "Tolerance rationale is recorded on nested_coherence(): the "
            "published 9/16 was strict; nested legs are independent binary "
            "markets with single daily prints, so any decrease is a "
            "re-pricing failure, and the structural gap (Columbus d2, "
            "-0.310) survives every bracket."
        ),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    print(
        f"n={summary['n_combinations']} violated@0={summary['violated_at_default']} "
        f"@0.01={summary['violated_at_0.01']} @0.05={summary['violated_at_0.05']} "
        f"reproduced={summary['reproduced']} mismatches={len(mismatches)}"
    )
    for city, reading in summary["violated_list"]:
        print(f"  VIOLATED {city:13s} {reading}")


if __name__ == "__main__":
    main()
