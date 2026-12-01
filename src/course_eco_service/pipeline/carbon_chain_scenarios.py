"""Scenario-dependent shadow price and the dual-channel variance split (phase 2).

This module is the phase-2 extension of ``carbon_chain``. It keeps the
phase-1 machinery (market-implied temperature distribution, carbon-sink
response, present-value framing) and replaces the *constant* external shadow
price by a distribution over policy scenarios, ``pi(scenario)``:

    PV(month) = annuity * (sink + beta * dS) * pi(scenario)

where ``dS`` is the market-implied temperature-anomaly shift (physical
channel) and ``pi(scenario)`` is the scenario-dependent external shadow price
(price channel). The two channels are separated by a two-way decomposition of
the Monte Carlo variance:

* physical channel: variance from the market-implied ``dS`` alone;
* price channel: variance from the scenario-dependent ``pi`` alone;
* interaction: the remaining cross term.

The phase-1 constant-``pi`` run is reproduced here as a reference line so
that the comparison is explicit; the phase-1 artefacts are not modified.

Usage::

    python -m course_eco_service.pipeline.carbon_chain_scenarios --snapshot data/raw/<stamp>
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket
from course_eco_service.pipeline.carbon_chain import (
    DIRICHLET_CONCENTRATION,
    DISCOUNT_RATE,
    MONTHS_PER_YEAR,
    PGC_TO_TCO2,
    PPM_TO_PGC,
    PROJECTION_YEARS,
    annual_anomalies,
    bootstrap_slope,
    last_price_before,
    linear_regression,
    monthly_climatology,
    read_gml_annual,
)
from course_eco_service.pipeline.gistemp_check import fetch_gistemp
from course_eco_service.pipeline.scenario_map import (
    REVERSED_TIER_BY_SCENARIO,
    build_oil_scenarios,
    scenario_price_map,
    summarise,
)
from course_eco_service.pipeline.oil_reference import fetch_cl_monthly
from course_eco_service.pipeline.snapshot import read_events

# Phase-1 constant shadow price, kept as the reference line.
PHASE1_CARBON_PRICE = 30.0  # midpoint of the phase-1 range (15, 45) USD/tCO2

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def annuity(rate: float = DISCOUNT_RATE, years: int = PROJECTION_YEARS) -> float:
    """Present-value factor of a level flow over the projection horizon."""
    return sum(1 / (1 + rate) ** k for k in range(1, years + 1))


def variance(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return sum((value - mean) ** 2 for value in values) / (len(values) - 1)


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def compute(
    snapshot: Path,
    draws: int = 4000,
    tier_map: dict[str, str] | None = None,
    elasticity: float | None = None,
    deflator_multiplier: float = 1.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Compute the per-month values and the summary for one price variant.

    ``tier_map`` selects the policy tier per oil scenario (the reversed-sign
    sensitivity passes the reversed map); ``elasticity`` applies the bounded
    elasticity perturbation; ``deflator_multiplier`` scales the price-vintage
    conversion of the NGFS bands (assumption A12).
    """
    events = read_events(snapshot)
    histories = json.loads((snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp, _, _ = fetch_gistemp()

    annual = annual_anomalies(gistemp)
    climatology = monthly_climatology(gistemp)
    gml = read_gml_annual(Path("data/reference/co2_annmean_gl.txt"))
    years = [year for year in sorted(set(annual) & set(gml)) if 1980 <= year <= 2025]
    regression = linear_regression(
        [annual[year] for year in years], [gml[year][1] for year in years]
    )
    slopes = bootstrap_slope([annual[year] for year in years], [gml[year][1] for year in years])
    slope_mean = mean(slopes) if slopes else regression["slope"]
    mean_growth = mean([gml[year][1] for year in years])
    sink_pgc = mean_growth * PPM_TO_PGC
    # Sink response per degree of anomaly, in PgC per year (ppm -> PgC).
    beta_pgc = slope_mean * PPM_TO_PGC

    oil = build_oil_scenarios(fetch_cl_monthly())
    price_rows = scenario_price_map(
        oil,
        tier_by_scenario=tier_map,
        elasticity=elasticity,
        deflator_multiplier=deflator_multiplier,
    )
    price_summary = summarise(price_rows)
    factor = annuity() * PGC_TO_TCO2

    rows: list[dict[str, Any]] = []
    rng = random.Random(20261114)
    for event in events:
        markets = event.get("markets", [])
        if not markets:
            continue
        period = event.get("title", "").replace(" Temperature Increase (ºC)", "").strip()
        parts = period.split()
        if len(parts) != 2 or not parts[1].isdigit():
            continue
        month_number = MONTH_NAMES.index(parts[0]) + 1
        buckets = [
            parse_bucket(market.get("groupItemTitle") or "", "continuous") for market in markets
        ]
        winner = next(
            (
                index
                for index, market in enumerate(markets)
                if float(json.loads(market.get("outcomePrices") or '["0"]')[0]) > 0.99
            ),
            None,
        )
        if winner is None:
            continue
        cutoff = None
        if event.get("endDate"):
            try:
                cutoff = datetime.fromisoformat(str(event["endDate"]).replace("Z", "+00:00")).timestamp()
            except ValueError:
                cutoff = None
        prices = [
            last_price_before(histories.get(str(market.get("id")), []) or [], cutoff)
            for market in markets
        ]
        if any(price is None for price in prices):
            continue
        raw_sum = sum(prices)  # type: ignore[arg-type]
        probabilities = [price / raw_sum for price in prices]  # type: ignore[operator]

        midpoints = []
        for lower, upper in buckets:
            if lower is None and upper is None:
                midpoints.append(climatology.get(month_number, 0.0))
            elif lower is None:
                midpoints.append((upper or 0.0) - 0.025)
            elif upper is None:
                midpoints.append((lower or 0.0) + 0.025)
            else:
                midpoints.append((lower + upper) / 2)
        current = climatology.get(month_number, 0.0)
        deltas = [midpoint - current for midpoint in midpoints]
        implied_shift = sum(p * d for p, d in zip(probabilities, deltas))

        alpha = [max(probability * DIRICHLET_CONCENTRATION, 1e-6) for probability in probabilities]

        def draw_dirichlet() -> list[float]:
            gammas = [rng.gammavariate(shape, 1.0) for shape in alpha]
            total = sum(gammas)
            return [gamma / total for gamma in gammas] if total > 0 else probabilities

        def draw_price() -> float:
            row = rng.choices(price_rows, weights=[r["weight"] for r in price_rows])[0]
            return rng.uniform(row["pi_low_usd_per_tco2"], row["pi_high_usd_per_tco2"])

        values: list[float] = []
        physical: list[float] = []  # price channel frozen at its mean
        price_only: list[float] = []  # physical channel frozen at its mean
        phase1_values: list[float] = []
        for _ in range(draws):
            draw = draw_dirichlet()
            shift = sum(p * d for p, d in zip(draw, deltas))
            price = draw_price()
            values.append(factor * (sink_pgc + beta_pgc * shift) * price)
            physical.append(factor * (sink_pgc + beta_pgc * shift) * price_summary["expected_pi_usd_per_tco2"])
            price_only.append(factor * (sink_pgc + beta_pgc * implied_shift) * price)
            phase1_values.append(factor * (sink_pgc + beta_pgc * shift) * PHASE1_CARBON_PRICE)

        total_variance = variance(values)
        var_physical = variance(physical)
        var_price = variance(price_only)
        mean_price = price_summary["expected_pi_usd_per_tco2"]
        # Two-way decomposition: main effects plus the interaction residual.
        var_interaction = total_variance - var_physical - var_price
        share = lambda value: (value / total_variance) if total_variance else None  # noqa: E731

        risk_neutral = factor * (sink_pgc + beta_pgc * implied_shift) * mean_price
        phase1_risk_neutral = factor * (sink_pgc + beta_pgc * implied_shift) * PHASE1_CARBON_PRICE
        no_market = factor * sink_pgc * mean_price

        rows.append(
            {
                "month": period,
                "implied_mean_anomaly_shift": implied_shift,
                "expected_pi_usd_per_tco2": mean_price,
                "npv_scenario_pi_risk_neutral_usd": risk_neutral,
                "npv_phase1_constant_pi_risk_neutral_usd": phase1_risk_neutral,
                "npv_no_market_usd": no_market,
                "npv_market_over_no_market": risk_neutral / no_market if no_market else None,
                "npv_ratio_scenario_over_phase1": risk_neutral / phase1_risk_neutral if phase1_risk_neutral else None,
                "value_p5": sorted(values)[int(0.05 * (len(values) - 1))],
                "value_p50": sorted(values)[int(0.50 * (len(values) - 1))],
                "value_p95": sorted(values)[int(0.95 * (len(values) - 1))],
                "variance_total": total_variance,
                "variance_share_physical_channel": share(var_physical),
                "variance_share_price_channel": share(var_price),
                "variance_share_interaction": share(var_interaction),
            }
        )

    summary = {
        "design": {
            "shadow_price": "pi(scenario): policy-tier bands weighted by the empirical oil scenario distribution",
            "price_variants": {
                "baseline": "A11-a sign (high oil -> weaker policy ambition)",
                "reversed_sign": "A11-b sign, run with --reversed-sign",
                "elasticity": "bounded elasticity perturbation, run with --elasticity",
            },
            "decomposition": "two-way Monte Carlo split: physical channel (market-implied anomaly shift) vs price channel (scenario pi)",
            "draws": draws,
            "phase1_reference_price_usd_per_tco2": PHASE1_CARBON_PRICE,
        },
        "oil_reference": oil,
        "scenario_price_map": price_rows,
        "scenario_price_summary": price_summary,
        "beta_regression": {
            "slope_ppm_per_degC": round(regression["slope"], 4),
            "r_squared": round(regression["r_squared"], 4),
            "n": regression["n"],
        },
        "months": len(rows),
        "mean_npv_scenario_pi_usd": round(mean([r["npv_scenario_pi_risk_neutral_usd"] for r in rows]), 1) if rows else None,
        "mean_npv_phase1_constant_pi_usd": round(mean([r["npv_phase1_constant_pi_risk_neutral_usd"] for r in rows]), 1) if rows else None,
        "mean_npv_ratio_scenario_over_phase1": round(mean([r["npv_ratio_scenario_over_phase1"] for r in rows]), 4) if rows else None,
        "mean_npv_market_over_no_market": round(mean([r["npv_market_over_no_market"] for r in rows]), 4) if rows else None,
        "mean_variance_shares": {
            "physical_channel_market_belief": round(mean([r["variance_share_physical_channel"] for r in rows]), 4) if rows else None,
            "price_channel_shadow_price": round(mean([r["variance_share_price_channel"] for r in rows]), 4) if rows else None,
            "interaction": round(mean([r["variance_share_interaction"] for r in rows]), 4) if rows else None,
        },
        "mean_interval_width_p5_p95_scenario": round(mean([r["value_p95"] - r["value_p5"] for r in rows]), 1) if rows else None,
        "caveats": [
            "The scenario weights are historical frequencies of a public oil series, not market beliefs about future policy.",
            "The oil-to-policy correspondence is an assumption (A11); the opposite sign is reported as a sensitivity.",
            "Policy price bands are stated in the vintages of their sources and are not converted.",
            "The phase-1 constant-price result is unchanged; this module only adds a scenario-weighted view.",
        ],
    }
    return rows, summary


def write_outputs(rows: list[dict[str, Any]], summary: dict[str, Any], out: Path) -> None:
    """Write the per-month CSV and the summary JSON."""
    out.mkdir(parents=True, exist_ok=True)
    with (out / "carbon_chain_scenarios.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["month"])
        writer.writeheader()
        writer.writerows(rows)
    (out / "carbon_chain_scenarios_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    parser.add_argument("--draws", type=int, default=4000)
    parser.add_argument("--elasticity", type=float, default=None)
    parser.add_argument("--reversed-sign", action="store_true")
    args = parser.parse_args()

    tier_map = None
    if args.reversed_sign:
        tier_map = REVERSED_TIER_BY_SCENARIO

    rows, summary = compute(
        snapshot=args.snapshot,
        draws=args.draws,
        tier_map=tier_map,
        elasticity=args.elasticity,
    )
    write_outputs(rows, summary, args.out)
    print(json.dumps(summary["mean_variance_shares"], ensure_ascii=False, indent=1))
    print(json.dumps(summary["scenario_price_summary"], ensure_ascii=False, indent=1))
    print(json.dumps(summary["mean_npv_scenario_pi_usd"], ensure_ascii=False))


if __name__ == "__main__":
    main()
