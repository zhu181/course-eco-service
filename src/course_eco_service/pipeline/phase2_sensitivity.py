"""Phase-2 sensitivity table over the shadow-price mapping variants.

The variants are the ones agreed in the design review (tickets 02 and 03):

* ``baseline`` - assumption A11-a: a high oil price indexes weaker policy
  ambition, so the high-oil scenario gets the Current Policies band;
* ``reversed_sign`` - assumption A11-b: the opposite sign, run to show that
  the mapping is not identified;
* ``elasticity_{0.03,0.10,0.58}`` - bounded oil-to-carbon elasticity
  perturbations (Lutz et al. 2013; Ma et al. 2021; Moulim et al. 2025), used
  as bounds rather than as an estimated transmission.

The table is derived from the same Monte Carlo as the main phase-2 run, so
the numbers cannot drift away from the artefacts.

Usage::

    python -m course_eco_service.pipeline.phase2_sensitivity --snapshot data/raw/<stamp>
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.carbon_chain_scenarios import compute
from course_eco_service.pipeline.scenario_map import ELASTICITY_BOUNDS, REVERSED_TIER_BY_SCENARIO

REPO = Path(__file__).resolve().parents[3]


def variant_specs() -> list[tuple[str, dict[str, str] | None, float | None, float]]:
    """The (name, tier map, elasticity, deflator multiplier) rows of the table."""
    specs: list[tuple[str, dict[str, str] | None, float | None, float]] = [
        ("baseline", None, None, 1.0),
        ("reversed_sign", REVERSED_TIER_BY_SCENARIO, None, 1.0),
    ]
    for elasticity in ELASTICITY_BOUNDS:
        specs.append((f"elasticity_{elasticity:g}", None, elasticity, 1.0))
    for multiplier in (0.8, 1.2):
        specs.append((f"deflator_{multiplier:g}", None, None, multiplier))
    return specs


def collect(snapshot: Path, draws: int) -> list[dict[str, Any]]:
    """Run every variant and collect one summary row each."""
    rows: list[dict[str, Any]] = []
    for name, tier_map, elasticity, deflator in variant_specs():
        _, summary = compute(
            snapshot=snapshot,
            draws=draws,
            tier_map=tier_map,
            elasticity=elasticity,
            deflator_multiplier=deflator,
        )
        price = summary["scenario_price_summary"]
        shares = summary["mean_variance_shares"]
        band = price["expected_pi_band_usd_per_tco2"]
        rows.append(
            {
                "variant": name,
                "expected_pi_usd_per_tco2": price["expected_pi_usd_per_tco2"],
                "pi_band_low": band[0],
                "pi_band_high": band[1],
                "mean_npv_usd": summary["mean_npv_scenario_pi_usd"],
                "ratio_over_phase1": summary["mean_npv_ratio_scenario_over_phase1"],
                "market_over_no_market": summary["mean_npv_market_over_no_market"],
                "share_physical": shares["physical_channel_market_belief"],
                "share_price": shares["price_channel_shadow_price"],
                "share_interaction": shares["interaction"],
            }
        )
    return rows


def write_table(rows: list[dict[str, Any]], tables: Path) -> None:
    """Write the sensitivity table as Markdown."""
    tables.mkdir(parents=True, exist_ok=True)
    lines = [
        "| variant | E[pi] (USD/tCO2) | pi band | mean NPV (USD) | vs phase 1 | market/no-market | physical share | price share |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            "| {variant} | {expected_pi_usd_per_tco2} | {band} | {npv} | {ratio} | {ratio_market} | "
            "{share_physical:.2e} | {share_price:.4f} |".format(
                band=f"{row['pi_band_low']:.0f}-{row['pi_band_high']:.0f}",
                npv=f"{row['mean_npv_usd']:.3e}",
                ratio=f"{row['ratio_over_phase1']:.3f}",
                ratio_market=f"{row['market_over_no_market']:.4f}",
                **row,
            )
        )
    lines.append("")
    lines.append(
        "Note: 'vs phase 1' is the ratio to the phase-1 constant-price view "
        "(30 USD/tCO2 midpoint); the market/no-market ratio is invariant because "
        "the shadow price scales both sides of the ratio."
    )
    (tables / "table5_scenario_sensitivity.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    parser.add_argument("--tables", default="tables", type=Path)
    parser.add_argument("--draws", type=int, default=4000)
    args = parser.parse_args()

    rows = collect(args.snapshot, args.draws)

    args.out.mkdir(parents=True, exist_ok=True)
    csv_path = args.out / "phase2_sensitivity.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    write_table(rows, args.tables)
    print(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
