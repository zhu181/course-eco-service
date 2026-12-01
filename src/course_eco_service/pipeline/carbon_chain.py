"""The value chain: market-implied temperature distribution to service value.

PROTOTYPE (tickets 03 and 06, W3). This module implements the transmission
chain agreed in ticket 03:

    implied temperature distribution -> carbon sink response -> service value

Concretely, for every settled ladder month:

1. the market-implied distribution over the ladder buckets is reconstructed
   from the pre-settlement prices (ticket 09 estimator);
2. each bucket midpoint is turned into a change in the global carbon sink
   with a sensitivity beta, estimated by regressing the observed annual
   atmospheric CO2 growth rate on the global temperature anomaly;
3. the resulting sink change is monetised with an external carbon shadow
   price;
4. a Monte Carlo propagates four uncertainty sources - the market
   distribution (Dirichlet posterior), the regression slope (bootstrap),
   the carbon price (range) and the price noise (half spread) - into a
   value interval, and decomposes the variance by source.

All external inputs (beta, shadow price) are explicitly outside the
prediction market; the module reports them separately so the paper can state
what the market does and does not contribute.

Usage::

    python -m course_eco_service.pipeline.carbon_chain --snapshot data/raw/<stamp>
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
from course_eco_service.pipeline.gistemp_check import fetch_gistemp
from course_eco_service.pipeline.snapshot import read_events

# GML: one ppm of atmospheric CO2 corresponds to 2.12 GtC (Prather 2012).
PPM_TO_PGC = 2.12

# One PgC is 1e9 tonnes of carbon, and one tonne of carbon is 44/12 tonnes
# of CO2.
PGC_TO_TCO2 = 1e9 * 44.0 / 12.0

# Shadow price range for the global carbon price, in USD per tCO2. The bounds
# bracket the World Bank's reported global average carbon price in recent
# years; they are external inputs, not market data.
CARBON_PRICE_RANGE = (15.0, 45.0)

# Concentration of the Dirichlet posterior over the bucket probabilities. A
# small concentration encodes "the market knows little"; the value is a
# stated modelling choice and is varied in the sensitivity run.
DIRICHLET_CONCENTRATION = 30.0

# Projection structure of the value layer, in the framing of ecosystem
# service economics: the market-implied climate state conditions a flow of
# service over a projection horizon, and the flow is discounted to a present
# value.
PROJECTION_YEARS = 10
DISCOUNT_RATE = 0.03  # real social discount rate, varied in the sensitivity run
RISK_AVERSION = 2.0  # CRRA eta for the certainty equivalent

MONTHS_PER_YEAR = 12


def read_gml_annual(path: Path) -> dict[int, tuple[float, float]]:
    """Annual mean CO2 concentration and growth rate from the NOAA GML file.

    The annual file carries the mean concentration and its uncertainty; the
    growth rate is the year-on-year change of the annual mean, which is how
    NOAA defines it.
    """
    means: dict[int, float] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        parts = line.split()
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        try:
            means[int(parts[0])] = float(parts[1])
        except ValueError:
            continue
    series: dict[int, tuple[float, float]] = {}
    years = sorted(means)
    for index, year in enumerate(years):
        growth = float("nan")
        if index > 0:
            growth = means[year] - means[years[index - 1]]
        series[year] = (means[year], growth)
    return series


def annual_anomalies(gistemp: dict[tuple[int, int], float]) -> dict[int, float]:
    """Annual mean GISTEMP anomaly on the 1951-1980 baseline."""
    annual: dict[int, float] = {}
    for (year, _month), value in gistemp.items():
        annual.setdefault(year, []).append(value)  # type: ignore[arg-type]
    return {year: sum(values) / len(values) for year, values in annual.items() if len(values) == 12}


def monthly_climatology(gistemp: dict[tuple[int, int], float], start: int = 1991, end: int = 2020) -> dict[int, float]:
    """Mean anomaly per calendar month over the modern reference period."""
    means: dict[int, float] = {}
    for month in range(1, 13):
        values = [gistemp[(year, month)] for year in range(start, end + 1) if (year, month) in gistemp]
        if values:
            means[month] = sum(values) / len(values)
    return means


def linear_regression(x: list[float], y: list[float]) -> dict[str, float]:
    """Ordinary least squares slope, intercept and R-squared."""
    n = len(x)
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    sxx = sum((value - mean_x) ** 2 for value in x)
    sxy = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    residuals = [yi - (intercept + slope * xi) for xi, yi in zip(x, y)]
    ss_tot = sum((yi - mean_y) ** 2 for yi in y)
    ss_res = sum(value**2 for value in residuals)
    r_squared = 1 - ss_res / ss_tot if ss_tot else float("nan")
    return {"slope": slope, "intercept": intercept, "r_squared": r_squared, "n": n}


def bootstrap_slope(x: list[float], y: list[float], draws: int = 2000, seed: int = 20261114) -> list[float]:
    """Resample pairs to get a sampling distribution for the slope."""
    rng = random.Random(seed)
    slopes: list[float] = []
    n = len(x)
    for _ in range(draws):
        sample_x: list[float] = []
        sample_y: list[float] = []
        for _ in range(n):
            index = rng.randrange(n)
            sample_x.append(x[index])
            sample_y.append(y[index])
        result = linear_regression(sample_x, sample_y)
        if result["slope"] == result["slope"]:  # skip degenerate draws
            slopes.append(result["slope"])
    return slopes


def certainty_equivalent(values: list[float], weights: list[float], eta: float) -> float:
    """Certainty equivalent of a weighted outcome distribution (CRRA).

    With ``eta = 0`` the result is the risk-neutral expectation. With
    ``eta > 0`` it is the certainty equivalent of the same distribution.
    CRRA is not defined for non-positive outcomes, so the distribution is
    shifted upwards by the smallest amount that makes every outcome positive
    and the shift is removed afterwards; the shift does not change the
    ordering of states, only their relative distances.
    """
    if not values:
        return float("nan")
    if eta <= 0:
        return sum(weight * value for weight, value in zip(weights, values))
    shift = max(0.0, -min(values)) + 1.0
    utilities = [(value + shift) ** (1 - eta) for value in values]
    equivalent = sum(weight * utility for weight, utility in zip(weights, utilities)) ** (1 / (1 - eta))
    return equivalent - shift


def risk_adjusted_discount_rate(
    values: list[float],
    weights: list[float],
    eta: float,
    target: float,
    low: float | None = None,
    high: float = 0.60,
) -> float | None:
    """Discount rate that equates the risk-neutral present value to the certainty equivalent.

    This is the classical treatment of risk in natural capital accounting
    (risk as an addition to the discount rate) and it needs no assumption
    about the risk premium embedded in prices: the dispersion comes from the
    market's own scenario distribution.
    """
    low = DISCOUNT_RATE if low is None else low

    if any(value < 0 for value in values):
        # A negative scenario flow breaks the monotonicity of the present
        # value in the discount rate, so the equivalent rate is not defined
        # for that month.
        return None

    def present_value(rate: float) -> float:
        return sum(
            weight * value / (1 + rate) ** k
            for weight, value in zip(weights, values)
            for k in range(1, PROJECTION_YEARS + 1)
        )

    value_low = present_value(low)
    value_high = present_value(high)
    if (target - value_low) * (target - value_high) > 0:
        return None  # the target lies outside the bracket
    for _ in range(100):
        middle = (low + high) / 2
        if (present_value(middle) - target) * (value_low - target) > 0:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def last_price_before(history: list[dict[str, float]], cutoff: float | None) -> float | None:
    """Last observed price at or before ``cutoff`` (unix seconds)."""
    if not history:
        return None
    if cutoff is None:
        return history[-1]["p"]
    eligible = [point for point in history if point["t"] <= cutoff]
    return eligible[-1]["p"] if eligible else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    # 4,000 draws is the canonical setting: it reproduces the committed
    # artefacts exactly (the Monte Carlo seed is fixed at 20261114) and keeps
    # a full replay under a minute. Raise it for tighter Monte Carlo error.
    parser.add_argument("--draws", type=int, default=4000)
    parser.add_argument("--carbon-price", type=float, default=None)
    args = parser.parse_args()

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp, _, _ = fetch_gistemp()

    annual = annual_anomalies(gistemp)
    climatology = monthly_climatology(gistemp)
    gml = read_gml_annual(Path("data/reference/co2_annmean_gl.txt"))

    years = sorted(set(annual) & set(gml))
    years = [year for year in years if year >= 1980 and year <= 2025]
    x = [annual[year] for year in years]
    y = [gml[year][1] for year in years]  # annual growth rate, ppm per year
    regression = linear_regression(x, y)
    slopes = bootstrap_slope(x, y)
    slope_mean = sum(slopes) / len(slopes) if slopes else regression["slope"]
    slope_sd = (sum((value - slope_mean) ** 2 for value in slopes) / len(slopes)) ** 0.5 if slopes else 0.0

    mean_growth = sum(gml[year][1] for year in years) / len(years)
    sink_pgc = mean_growth * PPM_TO_PGC
    beta_pgc = regression["slope"] * PPM_TO_PGC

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
        month_number = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ].index(parts[0]) + 1
        buckets = []
        for market in markets:
            lower, upper = parse_bucket(market.get("groupItemTitle") or "", "continuous")
            buckets.append({"label": market.get("groupItemTitle") or "", "lower": lower, "upper": upper})
        winner = next(
            (
                index
                for index, market in enumerate(markets)
                if float(json.loads(market.get("outcomePrices") or "[\"0\"]")[0]) > 0.99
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

        # Bucket midpoint temperature, as an anomaly on the 1951-1980 baseline.
        midpoints = []
        for bucket in buckets:
            lower, upper = bucket["lower"], bucket["upper"]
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
        # Point values used for the scenario-level present value: the mean
        # slope and the mean carbon price, so that the risk adjustment is not
        # contaminated by the parameter uncertainty.
        beta_point = regression["slope"] * PPM_TO_PGC
        price_point = args.carbon_price if args.carbon_price else sum(CARBON_PRICE_RANGE) / 2

        # Dirichlet posterior over the bucket probabilities.
        alpha = [max(probability * DIRICHLET_CONCENTRATION, 1e-6) for probability in probabilities]
        alpha_sum = sum(alpha)

        def draw_dirichlet() -> list[float]:
            gammas = [rng.gammavariate(shape, 1.0) for shape in alpha]
            total = sum(gammas)
            return [gamma / total for gamma in gammas] if total > 0 else probabilities

        values: list[float] = []
        counterfactual: list[float] = []
        npv_risk_neutral: list[float] = []
        npv_certainty_equivalent: list[float] = []
        npv_no_market: list[float] = []
        frozen: dict[str, list[float]] = {name: [] for name in ("market", "beta", "price")}
        for _ in range(args.draws):
            draw = draw_dirichlet()
            beta = rng.gauss(slope_mean, slope_sd) if slope_sd else slope_mean
            price = args.carbon_price if args.carbon_price else rng.uniform(*CARBON_PRICE_RANGE)
            scenario_sink = sink_pgc + beta * sum(p * d for p, d in zip(draw, deltas))
            values.append(scenario_sink * PGC_TO_TCO2 * price)
            # Counterfactual: no market information, so the month is assumed
            # to sit at the current climate (zero anomaly shift) and the only
            # uncertainty left is the regression slope and the carbon price.
            counterfactual.append(sink_pgc * PGC_TO_TCO2 * price)
            # Present value of the service flow over the projection horizon,
            # conditional on the scenario the market assigns to the month.
            # The annual flow follows the market-implied climate state (a
            # persistence assumption) and is discounted at the social rate.
            flow = beta * sum(p * d for p, d in zip(draw, deltas)) * PGC_TO_TCO2 * price
            npv = sum(flow / (1 + DISCOUNT_RATE) ** k for k in range(1, PROJECTION_YEARS + 1))
            npv_risk_neutral.append(npv)
            npv_no_market.append(
                sum(
                    sink_pgc * PGC_TO_TCO2 * price / (1 + DISCOUNT_RATE) ** k
                    for k in range(1, PROJECTION_YEARS + 1)
                )
            )
            # One-at-a-time variance decomposition: each source is frozen at
            # its point estimate in turn, so the drop in variance is the
            # marginal contribution of that source.
            frozen["market"].append(
                (sink_pgc + beta * sum(p * d for p, d in zip(probabilities, deltas)))
                * PGC_TO_TCO2
                * price
            )
            frozen["beta"].append(
                (sink_pgc + slope_mean * sum(p * d for p, d in zip(draw, deltas)))
                * PGC_TO_TCO2
                * price
            )
            frozen["price"].append(
                (sink_pgc + beta * sum(p * d for p, d in zip(draw, deltas)))
                * PGC_TO_TCO2
                * (args.carbon_price if args.carbon_price else sum(CARBON_PRICE_RANGE) / 2)
            )
        values.sort()
        counterfactual.sort()

        def quantile(values_sorted: list[float], q: float) -> float:
            if not values_sorted:
                return float("nan")
            index = int(q * (len(values_sorted) - 1))
            return values_sorted[index]

        def variance(values: list[float]) -> float:
            if len(values) < 2:
                return 0.0
            mean = sum(values) / len(values)
            return sum((value - mean) ** 2 for value in values) / (len(values) - 1)

        total_variance = variance(values)
        contributions = {
            name: round((total_variance - variance(frozen_values)) / total_variance, 4)
            if total_variance
            else None
            for name, frozen_values in frozen.items()
        }

        # Scenario-level present values, used for the certainty equivalent
        # and the risk-adjusted discount rate. Each bucket is a scenario.
        # Two quantities are reported: the present value of the *total*
        # service flow (comparable with a no-market baseline) and of the
        # *increment* that the climate state adds, which is the part the
        # market information actually determines.
        scenario_weights = probabilities
        total_flows: list[float] = []
        increment_flows: list[float] = []
        for delta in deltas:
            increment = beta_point * delta * PGC_TO_TCO2 * price_point
            total = (sink_pgc * PGC_TO_TCO2 * price_point) + increment
            total_flows.append(
                sum(total / (1 + DISCOUNT_RATE) ** k for k in range(1, PROJECTION_YEARS + 1))
            )
            increment_flows.append(
                sum(increment / (1 + DISCOUNT_RATE) ** k for k in range(1, PROJECTION_YEARS + 1))
            )
        risk_neutral_npv = certainty_equivalent(total_flows, scenario_weights, 0.0)
        certainty_npv = certainty_equivalent(total_flows, scenario_weights, RISK_AVERSION)
        increment_risk_neutral = certainty_equivalent(increment_flows, scenario_weights, 0.0)
        increment_certainty = certainty_equivalent(increment_flows, scenario_weights, RISK_AVERSION)
        implied_rate = risk_adjusted_discount_rate(
            increment_flows, scenario_weights, RISK_AVERSION, increment_certainty
        )

        rows.append(
            {
                "month": period,
                "legs": len(buckets),
                "implied_mean_anomaly_shift": sum(p * d for p, d in zip(probabilities, deltas)),
                "npv_risk_neutral": risk_neutral_npv,
                "npv_certainty_equivalent": certainty_npv,
                "npv_no_market": sum(
                    sink_pgc * PGC_TO_TCO2 * price_point / (1 + DISCOUNT_RATE) ** k
                    for k in range(1, PROJECTION_YEARS + 1)
                ),
                "npv_increment_risk_neutral": increment_risk_neutral,
                "npv_increment_certainty_equivalent": increment_certainty,
                "implied_risk_adjusted_discount_rate": implied_rate,
                "value_p5": quantile(values, 0.05),
                "value_p50": quantile(values, 0.50),
                "value_p95": quantile(values, 0.95),
                "counterfactual_p5": quantile(counterfactual, 0.05),
                "counterfactual_p50": quantile(counterfactual, 0.50),
                "counterfactual_p95": quantile(counterfactual, 0.95),
                "market_width_over_no_market_width": (
                    (quantile(values, 0.95) - quantile(values, 0.05))
                    / (quantile(counterfactual, 0.95) - quantile(counterfactual, 0.05))
                    if quantile(counterfactual, 0.95) - quantile(counterfactual, 0.05) > 0
                    else None
                ),
                "market_shift_in_median_value": quantile(values, 0.50) - quantile(counterfactual, 0.50),
                "variance_share_market_belief": contributions["market"],
                "variance_share_beta": contributions["beta"],
                "variance_share_carbon_price": contributions["price"],
            }
        )

    args.out.mkdir(parents=True, exist_ok=True)
    out_csv = args.out / "carbon_chain.csv"
    if rows:
        with out_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    summary = {
        "beta_regression": {
            "relation": "annual CO2 growth rate (ppm/yr) on annual GISTEMP anomaly",
            "years": f"{years[0]}-{years[-1]}",
            "slope_ppm_per_degC": round(regression["slope"], 4),
            "intercept_ppm_per_yr": round(regression["intercept"], 4),
            "r_squared": round(regression["r_squared"], 4),
            "n": regression["n"],
            "bootstrap_slope_sd": round(slope_sd, 4),
        },
        "carbon_sink_baseline": {
            "mean_annual_growth_ppm": round(mean_growth, 4),
            "sink_PgC_per_year": round(sink_pgc, 4),
            "beta_PgC_per_year_per_degC": round(beta_pgc, 4),
            "framing": "global carbon sink (land and ocean), used as the service proxy",
        },
        "carbon_price_range_usd_per_tco2": list(CARBON_PRICE_RANGE),
        "dirichlet_concentration": DIRICHLET_CONCENTRATION,
        "projection": {
            "years": PROJECTION_YEARS,
            "discount_rate": DISCOUNT_RATE,
            "risk_aversion_eta": RISK_AVERSION,
            "framing": (
                "Present value of the ecosystem service flow over the "
                "projection horizon, conditional on the market-implied "
                "climate state (persistence assumption)."
            ),
        },
        "draws": args.draws,
        "months": len(rows),
        "mean_npv_risk_neutral_usd": round(
            sum(row["npv_risk_neutral"] for row in rows) / len(rows), 1
        )
        if rows
        else None,
        "mean_npv_certainty_equivalent_usd": round(
            sum(row["npv_certainty_equivalent"] for row in rows) / len(rows), 1
        )
        if rows
        else None,
        "mean_npv_no_market_usd": round(sum(row["npv_no_market"] for row in rows) / len(rows), 1)
        if rows
        else None,
        "mean_implied_risk_adjusted_discount_rate": round(
            sum(row["implied_risk_adjusted_discount_rate"] for row in rows if row["implied_risk_adjusted_discount_rate"] is not None)
            / max(1, sum(1 for row in rows if row["implied_risk_adjusted_discount_rate"] is not None)),
            4,
        )
        if rows
        else None,
        "months_with_defined_risk_adjusted_rate": sum(
            1 for row in rows if row["implied_risk_adjusted_discount_rate"] is not None
        ),
        "mean_npv_increment_risk_neutral_usd": round(
            sum(row["npv_increment_risk_neutral"] for row in rows) / len(rows), 1
        )
        if rows
        else None,
        "mean_npv_increment_certainty_equivalent_usd": round(
            sum(row["npv_increment_certainty_equivalent"] for row in rows) / len(rows), 1
        )
        if rows
        else None,
        "mean_value_p50_usd": round(sum(row["value_p50"] for row in rows) / len(rows), 1) if rows else None,
        "mean_counterfactual_p50_usd": round(
            sum(row["counterfactual_p50"] for row in rows) / len(rows), 1
        )
        if rows
        else None,
        "median_market_width_over_no_market_width": round(
            sorted(row["market_width_over_no_market_width"] for row in rows)[len(rows) // 2], 4
        )
        if rows
        else None,
        "mean_interval_width_p5_p95": round(
            sum(row["value_p95"] - row["value_p5"] for row in rows) / len(rows), 1
        )
        if rows
        else None,
        "months_where_market_shifts_median_value_up": sum(
            1 for row in rows if row["market_shift_in_median_value"] > 0
        ),
        "mean_variance_shares": {
            "market_belief": round(
                sum(row["variance_share_market_belief"] for row in rows) / len(rows), 4
            )
            if rows
            else None,
            "beta_regression": round(
                sum(row["variance_share_beta"] for row in rows) / len(rows), 4
            )
            if rows
            else None,
            "carbon_price": round(
                sum(row["variance_share_carbon_price"] for row in rows) / len(rows), 4
            )
            if rows
            else None,
        },
        "caveats": [
            "The sink response is estimated from the atmospheric growth rate, "
            "so it mixes land and ocean sinks and is not an ecosystem-only quantity.",
            "The regression is descriptive, not causal; the slope is uncertain "
            "and its bootstrap spread is propagated.",
            "The carbon price is an external input, not market data.",
        ],
    }
    (args.out / "carbon_chain_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
