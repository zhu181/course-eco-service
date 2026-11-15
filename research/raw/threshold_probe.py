"""Threshold probe for the phase-2 two-channel variance split.

Question
--------
Under the phase-2 baseline mapping (E[pi] = 120.78 USD/tCO2), how large would
the market ("physical") channel have to be for it to reach 5% of the monthly
value variance?  And how narrow would the pi scenario distribution have to be
for the same 5% to be reached?

Method
------
The probe re-implements the Monte Carlo of
``course_eco_service.pipeline.carbon_chain_scenarios.compute`` exactly
(same event filter, same Dirichlet construction, same RNG stream, same
variance formulas); the run with all knobs at their baseline values
reproduces the committed artefacts (``data/processed/carbon_chain_scenarios.csv``)
bit for bit (verified: max relative difference of variance_total = 0.0).

Four knobs are exposed:

* ``ds_scale`` (k): multiplies the bucket-midpoint anomaly deltas, i.e. it
  scales the market-implied temperature-anomaly shift ``dS`` (both its mean
  and its posterior dispersion) by k.
* ``dirichlet_concentration`` (c): replaces DIRICHLET_CONCENTRATION (30).
  For a Dirichlet(c * p) posterior Var(p_i) = p_i (1 - p_i) / c, so the
  posterior dispersion of the implied shift scales as 1/sqrt(c): the market
  belief is made *more uncertain* without moving its mean.
* ``mispricing_sigma_degC`` (sigma): an additive, state-independent
  mispricing error on the market-implied shift,
  ``shift_used = shift_market + N(0, sigma^2)``.  This is the "the market
  misprices the settled temperature bucket by X degC" knob: it widens the
  physical channel only (the price channel is anchored at the market-implied
  shift and is unaffected).
* ``pi_disp_scale`` (f): shrinks the dispersion of the scenario shadow price
  around its mean: pi' = E[pi] + f * (pi - E[pi]).  E[pi] is untouched and
  the price-channel variance is divided by f^2.

The script is deterministic (fixed seed, cached reference data) and offline.

Outputs: research/raw/threshold_probe.json
"""

from __future__ import annotations

import csv
import json
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from course_eco_service.pipeline.buckets import parse_bucket  # noqa: E402
from course_eco_service.pipeline.carbon_chain import (  # noqa: E402
    DIRICHLET_CONCENTRATION,
    DISCOUNT_RATE,
    PPM_TO_PGC,
    PGC_TO_TCO2,
    PROJECTION_YEARS,
    annual_anomalies,
    bootstrap_slope,
    last_price_before,
    linear_regression,
    monthly_climatology,
    read_gml_annual,
)
from course_eco_service.pipeline.gistemp_check import fetch_gistemp  # noqa: E402
from course_eco_service.pipeline.oil_reference import fetch_cl_monthly  # noqa: E402
from course_eco_service.pipeline.scenario_map import (  # noqa: E402
    build_oil_scenarios,
    scenario_price_map,
    summarise,
)

SNAPSHOT = REPO / "data" / "raw" / "20261113T100627Z"
DRAWS = 4000
SEED = 20261114
TARGET_SHARE = 0.05
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


# ---------------------------------------------------------------- helpers ---
def annuity(rate: float = DISCOUNT_RATE, years: int = PROJECTION_YEARS) -> float:
    return sum(1 / (1 + rate) ** k for k in range(1, years + 1))


def variance(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return sum((value - mean) ** 2 for value in values) / (len(values) - 1)


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def stdev(values: list[float]) -> float:
    return variance(values) ** 0.5


# ------------------------------------------------------------ base inputs ---
def build_base() -> dict[str, Any]:
    """Recompute the phase-2 constants and the per-month market inputs."""
    events = json.loads((SNAPSHOT / "events.json").read_text(encoding="utf-8"))
    histories = json.loads((SNAPSHOT / "histories.json").read_text(encoding="utf-8"))
    gistemp, _, _ = fetch_gistemp()

    annual = annual_anomalies(gistemp)
    climatology = monthly_climatology(gistemp)
    gml = read_gml_annual(REPO / "data" / "reference" / "co2_annmean_gl.txt")
    years = [y for y in sorted(set(annual) & set(gml)) if 1980 <= y <= 2025]
    regression = linear_regression(
        [annual[y] for y in years], [gml[y][1] for y in years]
    )
    slopes = bootstrap_slope([annual[y] for y in years], [gml[y][1] for y in years])
    slope_mean = mean(slopes) if slopes else regression["slope"]
    mean_growth = mean([gml[y][1] for y in years])
    sink_pgc = mean_growth * PPM_TO_PGC
    beta_pgc = slope_mean * PPM_TO_PGC  # phase-2 fix (not slope_mean directly)

    oil = build_oil_scenarios(fetch_cl_monthly())
    price_rows = scenario_price_map(oil)
    price_summary = summarise(price_rows)
    factor = annuity() * PGC_TO_TCO2

    months: list[dict[str, Any]] = []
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
            parse_bucket(market.get("groupItemTitle") or "", "continuous")
            for market in markets
        ]
        winner = next(
            (
                i
                for i, market in enumerate(markets)
                if float(json.loads(market.get("outcomePrices") or '["0"]')[0]) > 0.99
            ),
            None,
        )
        if winner is None:
            continue
        cutoff = None
        if event.get("endDate"):
            try:
                cutoff = datetime.fromisoformat(
                    str(event["endDate"]).replace("Z", "+00:00")
                ).timestamp()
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
        # Largest dispersion of the implied shift the ladder geometry allows:
        # a maximally diffuse posterior puts all the mass on a single bucket,
        # so the shift takes the value delta_i with probability p_i.
        cap_variance = sum(
            p * (d - implied_shift) ** 2 for p, d in zip(probabilities, deltas)
        )
        months.append(
            {
                "month": period,
                "climatology_anomaly_degC": current,
                "bucket_midpoints_degC": midpoints,
                "deltas_degC": deltas,
                "probabilities": probabilities,
                "implied_shift_degC": implied_shift,
                "geometric_cap_sd_shift_degC": cap_variance**0.5,
            }
        )
    return {
        "sink_pgc": sink_pgc,
        "beta_pgc": beta_pgc,
        "slope_mean_ppm_per_degC": slope_mean,
        "regression": regression,
        "factor": factor,
        "price_rows": price_rows,
        "price_summary": price_summary,
        "months": months,
    }


# ------------------------------------------------------------- the engine ---
def run(
    base: dict[str, Any],
    ds_scale: float = 1.0,
    dirichlet_concentration: float = DIRICHLET_CONCENTRATION,
    mispricing_sigma_degC: float = 0.0,
    pi_disp_scale: float = 1.0,
    draws: int = DRAWS,
) -> dict[str, Any]:
    """Re-run the phase-2 Monte Carlo with the knobs applied.

    The RNG stream is consumed in exactly the same order as in
    ``carbon_chain_scenarios.compute`` (per draw: the Dirichlet gamma
    variates, then the scenario row choice, then the uniform price), so the
    baseline run reproduces the committed phase-2 artefacts bit for bit.
    The mispricing noise is drawn only when sigma > 0, so the baseline RNG
    stream is untouched.
    """
    sink_pgc = base["sink_pgc"]
    beta_pgc = base["beta_pgc"]
    factor = base["factor"]
    price_rows = base["price_rows"]
    e_pi = base["price_summary"]["expected_pi_usd_per_tco2"]

    rows: list[dict[str, Any]] = []
    rng = random.Random(SEED)
    for month in base["months"]:
        deltas = [d * ds_scale for d in month["deltas_degC"]]
        probabilities = month["probabilities"]
        implied_shift = sum(p * d for p, d in zip(probabilities, deltas))
        alpha = [max(p * dirichlet_concentration, 1e-6) for p in probabilities]

        values: list[float] = []
        physical: list[float] = []
        price_only: list[float] = []
        shifts: list[float] = []
        prices: list[float] = []
        for _ in range(draws):
            gammas = [rng.gammavariate(shape, 1.0) for shape in alpha]
            total = sum(gammas)
            draw = [g / total for g in gammas] if total > 0 else probabilities
            shift = sum(p * d for p, d in zip(draw, deltas))
            if mispricing_sigma_degC:
                shift = shift + rng.gauss(0.0, mispricing_sigma_degC)
            row = rng.choices(price_rows, weights=[r["weight"] for r in price_rows])[0]
            pi = rng.uniform(row["pi_low_usd_per_tco2"], row["pi_high_usd_per_tco2"])
            pi = e_pi + pi_disp_scale * (pi - e_pi)
            shifts.append(shift)
            prices.append(pi)
            values.append(factor * (sink_pgc + beta_pgc * shift) * pi)
            physical.append(factor * (sink_pgc + beta_pgc * shift) * e_pi)
            price_only.append(factor * (sink_pgc + beta_pgc * implied_shift) * pi)

        var_total = variance(values)
        var_phys = variance(physical)
        var_price = variance(price_only)
        var_inter = var_total - var_phys - var_price
        share = lambda v: (v / var_total) if var_total else None  # noqa: E731
        rows.append(
            {
                "month": month["month"],
                "implied_shift_degC": implied_shift,
                "posterior_sd_shift_degC": stdev(shifts),
                "posterior_sd_pi_usd_per_tco2": stdev(prices),
                "variance_total": var_total,
                "variance_physical": var_phys,
                "variance_price": var_price,
                "variance_interaction": var_inter,
                "share_physical": share(var_phys),
                "share_price": share(var_price),
                "share_interaction": share(var_inter),
            }
        )

    return {
        "rows": rows,
        "mean_share_physical": mean([r["share_physical"] for r in rows]),
        "mean_share_price": mean([r["share_price"] for r in rows]),
        "mean_share_interaction": mean([r["share_interaction"] for r in rows]),
        "pooled_share_physical": sum(r["variance_physical"] for r in rows)
        / sum(r["variance_total"] for r in rows),
        "mean_implied_shift_degC": mean([r["implied_shift_degC"] for r in rows]),
        "mean_posterior_sd_shift_degC": mean(
            [r["posterior_sd_shift_degC"] for r in rows]
        ),
        "mean_posterior_sd_pi": mean(
            [r["posterior_sd_pi_usd_per_tco2"] for r in rows]
        ),
    }


def bisect(
    fn,
    lo: float,
    hi: float,
    target: float,
    metric: str,
    direction: str = "increasing",
    tol: float = 1e-4,
    iters: int = 40,
) -> tuple[float | None, list[dict[str, Any]]]:
    """Bisect a monotone knob until the metric reaches ``target``.

    ``direction='increasing'``: the metric grows with the knob.
    ``direction='decreasing'``: the metric grows as the knob shrinks.
    Returns (None, trace) if the target is not reachable in the bracket.
    """
    trace = []

    def value(x: float) -> float:
        res = fn(x)
        trace.append(
            {
                "knob": x,
                "metric": res[metric],
                "mean_share_physical": res["mean_share_physical"],
                "mean_share_price": res["mean_share_price"],
                "mean_share_interaction": res["mean_share_interaction"],
                "pooled_share_physical": res["pooled_share_physical"],
            }
        )
        return res[metric]

    v_lo, v_hi = value(lo), value(hi)
    if direction == "increasing":
        if v_hi < target:
            return None, trace
    else:
        if v_lo < target:
            return None, trace
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        v_mid = value(mid)
        hit = v_mid >= target
        if direction == "increasing":
            if hit:
                hi = mid
            else:
                lo = mid
        else:
            if hit:
                lo = mid
            else:
                hi = mid
        if (hi - lo < tol) or (lo > 0 and hi / lo - 1 < tol):
            break
    return 0.5 * (lo + hi), trace


def main() -> None:
    base = build_base()
    e_pi = base["price_summary"]["expected_pi_usd_per_tco2"]

    # ---------------------------------------------------------- baseline ---
    baseline = run(base)
    committed = {}
    with (REPO / "data" / "processed" / "carbon_chain_scenarios.csv").open(
        encoding="utf-8"
    ) as handle:
        for row in csv.DictReader(handle):
            committed[row["month"]] = row
    validation = []
    for row in baseline["rows"]:
        ref = committed.get(row["month"])
        if ref is None:
            continue
        validation.append(
            {
                "month": row["month"],
                "variance_total_repro": row["variance_total"],
                "variance_total_committed": float(ref["variance_total"]),
                "rel_diff": abs(
                    row["variance_total"] - float(ref["variance_total"])
                )
                / float(ref["variance_total"]),
                "share_physical_repro": row["share_physical"],
                "share_physical_committed": float(
                    ref["variance_share_physical_channel"]
                ),
            }
        )

    # -------------------------------------------- knob 1: dS scaling (k) ---
    k_grid = [1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1e3, 3e3, 1e4, 3e4, 1e5, 1e6]
    k_rows = []
    for k in k_grid:
        res = run(base, ds_scale=k)
        k_rows.append(
            {
                "k": k,
                "mean_share_physical": res["mean_share_physical"],
                "mean_share_price": res["mean_share_price"],
                "mean_share_interaction": res["mean_share_interaction"],
                "pooled_share_physical": res["pooled_share_physical"],
                "mean_implied_shift_degC": res["mean_implied_shift_degC"],
                "mean_posterior_sd_shift_degC": res["mean_posterior_sd_shift_degC"],
            }
        )
    k_star, _ = bisect(
        lambda k: run(base, ds_scale=k), 1.0, 1e9, TARGET_SHARE, "mean_share_physical"
    )

    # ------------------------------------- knob 1b: Dirichlet concentration ---
    c_grid = [30.0, 10.0, 3.0, 1.0, 0.3, 0.1, 0.03, 0.01, 0.003, 0.001, 0.0003]
    c_rows = []
    for c in c_grid:
        res = run(base, dirichlet_concentration=c)
        c_rows.append(
            {
                "dirichlet_concentration": c,
                "mean_share_physical": res["mean_share_physical"],
                "pooled_share_physical": res["pooled_share_physical"],
                "mean_posterior_sd_shift_degC": res["mean_posterior_sd_shift_degC"],
            }
        )
    best_c = max(c_rows, key=lambda r: r["mean_share_physical"])

    # -------------------------------- knob 1c: market mispricing (sigma) ---
    sigma_grid = [
        0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0,
    ]
    sigma_rows = []
    for sigma in sigma_grid:
        res = run(base, mispricing_sigma_degC=sigma)
        sigma_rows.append(
            {
                "mispricing_sigma_degC": sigma,
                "mean_share_physical": res["mean_share_physical"],
                "mean_share_price": res["mean_share_price"],
                "mean_share_interaction": res["mean_share_interaction"],
                "pooled_share_physical": res["pooled_share_physical"],
                "mean_posterior_sd_shift_degC": res["mean_posterior_sd_shift_degC"],
            }
        )
    sigma_star, sigma_trace = bisect(
        lambda s: run(base, mispricing_sigma_degC=s),
        0.0,
        2.0,
        TARGET_SHARE,
        "mean_share_physical",
    )
    sigma_star_pooled, _ = bisect(
        lambda s: run(base, mispricing_sigma_degC=s),
        0.0,
        2.0,
        TARGET_SHARE,
        "pooled_share_physical",
    )
    at_sigma = run(base, mispricing_sigma_degC=sigma_star or 0.0)

    # ------------------------------------- knob 2: pi dispersion shrink (f) ---
    f_grid = [
        1.0, 0.5, 0.3, 0.2, 0.1, 0.05, 0.03, 0.02, 0.015, 0.01, 0.005,
        0.002, 0.001,
    ]
    f_rows = []
    for f in f_grid:
        res = run(base, pi_disp_scale=f)
        f_rows.append(
            {
                "pi_disp_scale": f,
                "mean_share_physical": res["mean_share_physical"],
                "mean_share_price": res["mean_share_price"],
                "mean_share_interaction": res["mean_share_interaction"],
                "pooled_share_physical": res["pooled_share_physical"],
                "mean_posterior_sd_pi_usd_per_tco2": res["mean_posterior_sd_pi"],
            }
        )
    f_star, f_trace = bisect(
        lambda f: run(base, pi_disp_scale=f),
        1e-6,
        1.0,
        TARGET_SHARE,
        "mean_share_physical",
        direction="decreasing",
    )
    f_star_pooled, _ = bisect(
        lambda f: run(base, pi_disp_scale=f),
        1e-6,
        1.0,
        TARGET_SHARE,
        "pooled_share_physical",
        direction="decreasing",
    )
    at_f = run(base, pi_disp_scale=f_star or 1.0)

    # ------------------------------------------------ translation to degC ---
    # Per month, the share of the physical channel needed for 5% and the
    # implied posterior sd of the market-implied shift that delivers it.
    # Physical channel variance: (factor * beta * E[pi])^2 * Var(shift);
    # price channel variance: (factor * (sink + beta * dbar))^2 * Var(pi).
    factor = base["factor"]
    beta = base["beta_pgc"]
    sink = base["sink_pgc"]
    base_rows = {r["month"]: r for r in baseline["rows"]}
    per_month = []
    for month in base["months"]:
        key = month["month"]
        b = base_rows[key]
        d_bar = b["implied_shift_degC"]
        price_var = b["variance_price"]
        total_var = b["variance_total"]
        phys_var = b["variance_physical"]
        # Required extra variance in the implied shift so that the physical
        # channel is 5% of the (recomputed) total.  With a symmetric
        # mispricing error of size sigma the extra total variance is
        # factor^2 * beta^2 * sigma^2 * E[pi^2] and the extra physical
        # variance is factor^2 * beta^2 * sigma^2 * E[pi]^2; E[pi^2] is
        # estimated from the MC of the baseline run.
        e_pi2 = mean(
            [
                (r["variance_price"] / (factor * (sink + beta * d_bar)) ** 2)
                + (e_pi**2)
                for r in baseline["rows"]
                if r["month"] == key
            ]
        )
        coef_total = factor**2 * beta**2 * e_pi2
        coef_phys = factor**2 * beta**2 * e_pi**2
        # share = (phys + coef_phys * s^2) / (total + coef_total * s^2) = 0.05
        need = TARGET_SHARE * total_var - phys_var
        denom = coef_phys - TARGET_SHARE * coef_total
        sigma_req = (need / denom) ** 0.5 if denom > 0 and need > 0 else None
        per_month.append(
            {
                "month": key,
                "implied_shift_degC": d_bar,
                "posterior_sd_shift_degC": b["posterior_sd_shift_degC"],
                "geometric_cap_sd_shift_degC": month["geometric_cap_sd_shift_degC"],
                "variance_physical": phys_var,
                "variance_price": price_var,
                "variance_total": total_var,
                "share_physical": b["share_physical"],
                "required_mispricing_sigma_degC": sigma_req,
                "required_sd_of_implied_shift_degC": (
                    b["posterior_sd_shift_degC"] ** 2 + sigma_req**2
                ) ** 0.5
                if sigma_req is not None
                else None,
            }
        )

    payload = {
        "meta": {
            "purpose": "threshold probe for the phase-2 two-channel variance split",
            "snapshot": str(SNAPSHOT.relative_to(REPO)).replace("\\", "/"),
            "draws": DRAWS,
            "seed": SEED,
            "baseline_expected_pi_usd_per_tco2": e_pi,
            "beta_pgc_per_year_per_degC": base["beta_pgc"],
            "slope_mean_ppm_per_degC": base["slope_mean_ppm_per_degC"],
            "sink_pgc_per_year": base["sink_pgc"],
            "factor_annuity_x_pgc_to_tco2": base["factor"],
            "target_share": TARGET_SHARE,
            "offline": True,
            "note": (
                "shares are reported both as the mean of the 30 per-month "
                "shares (as in the phase-2 summary) and as a pooled "
                "(sum var_physical / sum var_total) share."
            ),
        },
        "baseline": {
            "mean_share_physical": baseline["mean_share_physical"],
            "mean_share_price": baseline["mean_share_price"],
            "mean_share_interaction": baseline["mean_share_interaction"],
            "pooled_share_physical": baseline["pooled_share_physical"],
            "mean_implied_shift_degC": baseline["mean_implied_shift_degC"],
            "mean_posterior_sd_shift_degC": baseline["mean_posterior_sd_shift_degC"],
            "mean_posterior_sd_pi_usd_per_tco2": baseline["mean_posterior_sd_pi"],
            "per_month": baseline["rows"],
        },
        "validation_vs_committed": {
            "max_rel_diff_variance_total": max(
                (v["rel_diff"] for v in validation), default=None
            ),
            "max_abs_diff_share_physical": max(
                (
                    abs(
                        v["share_physical_repro"] - v["share_physical_committed"]
                    )
                    for v in validation
                ),
                default=None,
            ),
            "months_compared": len(validation),
        },
        "knob_ds_scale": {
            "description": (
                "deltas (bucket midpoint minus 1991-2020 climatology) multiplied "
                "by k: the market-implied anomaly shift dS and its posterior "
                "dispersion both scale by k, so Var(physical) scales by k^2."
            ),
            "grid": k_rows,
            "k_star_mean_share": k_star,
            "asymptote_note": (
                "the share saturates: Var(price) is anchored at the same "
                "market-implied shift (sink + beta * k * dbar), so both "
                "channels grow like k^2 and the ratio stops improving."
            ),
        },
        "knob_dirichlet_concentration": {
            "description": (
                "Dirichlet concentration c (baseline 30). Var(p_i) = "
                "p_i(1-p_i)/c, so the posterior sd of the implied shift scales "
                "as 1/sqrt(c); dispersion widens without moving the mean."
            ),
            "grid": c_rows,
            "best_mean_share_physical": best_c["mean_share_physical"],
            "best_dirichlet_concentration": best_c["dirichlet_concentration"],
            "best_posterior_sd_shift_degC": best_c["mean_posterior_sd_shift_degC"],
            "reaches_target": best_c["mean_share_physical"] >= TARGET_SHARE,
        },
        "knob_mispricing_sigma": {
            "description": (
                "additive market mispricing error on the implied shift: "
                "shift_used = shift_market + N(0, sigma^2). Only the physical "
                "channel widens; the price channel is anchored at the "
                "market-implied shift."
            ),
            "grid": sigma_rows,
            "sigma_star_mean_share": sigma_star,
            "sigma_star_pooled_share": sigma_star_pooled,
            "bisect_trace": sigma_trace,
            "at_sigma_star": {
                "mean_share_physical": at_sigma["mean_share_physical"],
                "mean_share_price": at_sigma["mean_share_price"],
                "mean_share_interaction": at_sigma["mean_share_interaction"],
                "pooled_share_physical": at_sigma["pooled_share_physical"],
                "mean_posterior_sd_shift_degC": at_sigma[
                    "mean_posterior_sd_shift_degC"
                ],
            },
        },
        "knob_pi_dispersion": {
            "description": (
                "pi' = E[pi] + f * (pi - E[pi]); the shadow-price dispersion "
                "around E[pi] is divided by f; Var(price channel) scales by f^2."
            ),
            "grid": f_rows,
            "f_star_mean_share": f_star,
            "f_star_pooled_share": f_star_pooled,
            "bisect_trace": f_trace,
            "at_f_star": {
                "mean_share_physical": at_f["mean_share_physical"],
                "mean_share_price": at_f["mean_share_price"],
                "mean_share_interaction": at_f["mean_share_interaction"],
                "pooled_share_physical": at_f["pooled_share_physical"],
                "mean_posterior_sd_pi_usd_per_tco2": at_f["mean_posterior_sd_pi"],
            },
        },
        "per_month_translation": per_month,
    }

    out = REPO / "research" / "raw" / "threshold_probe.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        json.dumps(
            {
                "baseline_mean_share_physical": baseline["mean_share_physical"],
                "baseline_mean_share_price": baseline["mean_share_price"],
                "baseline_mean_share_interaction": baseline["mean_share_interaction"],
                "validation_max_rel_diff": payload["validation_vs_committed"][
                    "max_rel_diff_variance_total"
                ],
                "k_star": k_star,
                "best_c_share": best_c["mean_share_physical"],
                "best_c": best_c["dirichlet_concentration"],
                "sigma_star": sigma_star,
                "sigma_star_pooled": sigma_star_pooled,
                "f_star": f_star,
                "f_star_pooled": f_star_pooled,
                "pi_sd_baseline": baseline["mean_posterior_sd_pi"],
                "pi_sd_at_f": at_f["mean_posterior_sd_pi"],
                "mean_sd_shift_baseline": baseline["mean_posterior_sd_shift_degC"],
                "mean_sd_shift_at_sigma": at_sigma["mean_posterior_sd_shift_degC"],
                "mean_implied_shift_degC": baseline["mean_implied_shift_degC"],
                "geometric_cap_sd_shift_mean": mean(
                    [m["geometric_cap_sd_shift_degC"] for m in base["months"]]
                ),
                "required_sigma_mean": mean(
                    [
                        p["required_mispricing_sigma_degC"]
                        for p in per_month
                        if p["required_mispricing_sigma_degC"] is not None
                    ]
                ),
                "required_sd_shift_mean": mean(
                    [
                        p["required_sd_of_implied_shift_degC"]
                        for p in per_month
                        if p["required_sd_of_implied_shift_degC"] is not None
                    ]
                ),
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
