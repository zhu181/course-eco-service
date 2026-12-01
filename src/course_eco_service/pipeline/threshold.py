"""Phase-3 thresholds for the market (physical) channel of the value variance.

Phase 2 splits the monthly Monte Carlo variance of the climate-carbon value
into two channels: the *physical* channel (the market-implied temperature
anomaly shift ``dS``) and the *price* channel (the scenario-dependent shadow
price ``pi``).  At the baseline mapping the physical channel is a rounding
error: it explains about 1.2e-5 of the monthly value variance.

This module asks the question the paper needs answered: **how far would the
market channel have to move for it to matter?**  Four knobs are exposed, each
of them a different statement about what "the market is wrong" could mean:

* ``ds_scale`` (k): multiplies the bucket-midpoint anomaly deltas, i.e. it
  scales the market-implied shift ``dS`` (mean and posterior dispersion) by
  k.  This is the "the market under-reacts to the physical signal" knob.
* ``dirichlet_concentration`` (c): replaces the Dirichlet concentration of
  the market-belief posterior (baseline 30).  ``Var(p_i) = p_i (1 - p_i) / c``,
  so the posterior dispersion of the implied shift widens as 1/sqrt(c) while
  its mean stays put.  This is the "the market is genuinely uncertain" knob.
* ``mispricing_sigma`` (sigma, degC): an additive, state-independent error on
  the market-implied shift, ``shift_used = shift_market + N(0, sigma^2)``.
  Only the physical channel widens; the price channel stays anchored at the
  market-implied shift.  This is the "the market misprices the settled
  temperature bucket" knob.
* ``pi_disp_scale`` (f): shrinks the dispersion of the scenario shadow price
  around its mean, ``pi' = E[pi] + f * (pi - E[pi])``.  ``E[pi]`` is
  untouched; the price-channel variance scales with ``f^2``.  This is the
  "the policy response is far less uncertain than the scenario map implies"
  knob.

The module also computes the **structural ceiling** of the market channel:
the largest physical share that the ladder geometry admits for *any*
admissible market belief, together with the largest posterior dispersion of
the implied shift that geometry can express.

Method
------
The Monte Carlo is the phase-2 Monte Carlo of
``course_eco_service.pipeline.carbon_chain_scenarios.compute`` with the knobs
applied, and the baseline run reproduces the committed phase-2 artefacts
(``data/processed/carbon_chain_scenarios.csv``) exactly.  The random
primitives (Dirichlet gamma variates, scenario-row choice, uniform price
draw, optional mispricing draw) are drawn once per random-stream layout and
re-used across the knob values, so the full sweep costs one Monte Carlo per
random-stream layout rather than one per grid point.  The two random-stream
layouts are the one without the mispricing draw (all knobs except
``mispricing_sigma``) and the one with it.

Everything is deterministic (fixed seed), offline (the GISTEMP table and the
EIA oil series are cached under ``data/reference/``) and side-effect free on
import.

Usage::

    python -m course_eco_service.pipeline.threshold --snapshot data/raw/<stamp>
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
from course_eco_service.pipeline.oil_reference import fetch_cl_monthly
from course_eco_service.pipeline.scenario_map import (
    build_oil_scenarios,
    scenario_price_map,
    summarise,
)
from course_eco_service.pipeline.snapshot import read_events

REPO = Path(__file__).resolve().parents[3]

#: Frozen analysis snapshot used by the published artefacts.
DEFAULT_SNAPSHOT = REPO / "data" / "raw" / "20261113T100627Z"

#: Monte Carlo size of the published phase-2 run.
DRAWS = 4000

#: Seed of the phase-2 Monte Carlo (reused so the baseline is identical).
SEED = 20261114

#: The share of the monthly value variance the market channel would have to
#: reach to be called "material".
TARGET_SHARE = 0.05

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

#: Grid of the dS-scaling knob (k).
DS_SCALE_GRID = [1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1e3, 3e3, 1e4, 3e4, 1e5, 1e6]

#: Grid of the Dirichlet-concentration knob (c).
DIRICHLET_GRID = [30.0, 10.0, 3.0, 1.0, 0.3, 0.1, 0.03, 0.01, 0.003, 0.001, 0.0003]

#: Grid of the market-mispricing knob (sigma, degC).
MISPRICING_GRID = [0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0]

#: Grid of the shadow-price dispersion knob (f).
PI_DISPERSION_GRID = [
    1.0, 0.5, 0.3, 0.2, 0.1, 0.05, 0.03, 0.02, 0.015, 0.01, 0.005, 0.002, 0.001,
]


# --------------------------------------------------------------- helpers ---
def annuity(rate: float = DISCOUNT_RATE, years: int = PROJECTION_YEARS) -> float:
    """Present-value factor of a level flow over the projection horizon."""
    return sum(1 / (1 + rate) ** k for k in range(1, years + 1))


def variance(values: list[float]) -> float:
    """Sample variance of a list (0.0 for fewer than two values)."""
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return sum((value - mean) ** 2 for value in values) / (len(values) - 1)


def mean(values: list[float]) -> float:
    """Arithmetic mean (NaN for an empty list)."""
    return sum(values) / len(values) if values else float("nan")


def stdev(values: list[float]) -> float:
    """Sample standard deviation."""
    return variance(values) ** 0.5


def median(values: list[float]) -> float:
    """Median of a list (NaN for an empty list)."""
    if not values:
        return float("nan")
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return 0.5 * (ordered[middle - 1] + ordered[middle])


# ------------------------------------------------------------ base inputs ---
def build_base(snapshot: Path) -> dict[str, Any]:
    """Recompute the phase-2 constants and the per-month market inputs.

    The function returns the phase-2 constants (``sink_pgc``, ``beta_pgc``,
    ``factor``, the scenario price rows and their summary) plus, for every
    settled month, the market-implied shift, the bucket geometry and the
    largest posterior dispersion of the implied shift that the ladder
    geometry can express.
    """
    snapshot = Path(snapshot)
    events = read_events(snapshot)
    histories = json.loads((snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp, _, _ = fetch_gistemp()

    annual = annual_anomalies(gistemp)
    climatology = monthly_climatology(gistemp)
    gml = read_gml_annual(REPO / "data" / "reference" / "co2_annmean_gl.txt")
    years = [year for year in sorted(set(annual) & set(gml)) if 1980 <= year <= 2025]
    regression = linear_regression(
        [annual[year] for year in years], [gml[year][1] for year in years]
    )
    slopes = bootstrap_slope(
        [annual[year] for year in years], [gml[year][1] for year in years]
    )
    slope_mean = mean(slopes) if slopes else regression["slope"]
    mean_growth = mean([gml[year][1] for year in years])
    sink_pgc = mean_growth * PPM_TO_PGC
    # Sink response per degree of anomaly, in PgC per year (ppm -> PgC).
    beta_pgc = slope_mean * PPM_TO_PGC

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
        ordered = sorted(midpoints)
        months.append(
            {
                "month": period,
                "climatology_anomaly_degC": current,
                "bucket_midpoints_degC": midpoints,
                "ladder_spread_degC": ordered[-1] - ordered[0],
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


# ------------------------------------------------------- random primitives ---
def _draw_primitives(
    base: dict[str, Any],
    draws: int,
    seed: int,
    concentration: float,
    with_noise: bool,
) -> list[dict[str, Any]]:
    """Draw the random primitives of one random-stream layout.

    The layout follows the phase-2 Monte Carlo draw for draw: per draw the
    Dirichlet gamma variates (one per market bucket), then - only in the
    layout with the mispricing draw - the mispricing normal draw, then the
    scenario-row choice and finally the uniform price draw.  The primitives
    are stored per month so that any knob value can be evaluated without
    touching the random number generator again.
    """
    rng = random.Random(seed)
    price_rows = base["price_rows"]
    weights = [row["weight"] for row in price_rows]
    primitives: list[dict[str, Any]] = []
    for month in base["months"]:
        probabilities = month["probabilities"]
        alpha = [max(p * concentration, 1e-6) for p in probabilities]
        bucket_probs: list[list[float]] = []
        noises: list[float] = []
        rows: list[int] = []
        uniforms: list[float] = []
        for _ in range(draws):
            gammas = [rng.gammavariate(shape, 1.0) for shape in alpha]
            total = sum(gammas)
            bucket_probs.append(
                [gamma / total for gamma in gammas] if total > 0 else list(probabilities)
            )
            if with_noise:
                noises.append(rng.gauss(0.0, 1.0))
            chosen = rng.choices(price_rows, weights=weights)[0]
            rows.append(next(i for i, row in enumerate(price_rows) if row is chosen))
            uniforms.append(rng.uniform(0.0, 1.0))
        primitives.append(
            {
                "month": month["month"],
                "bucket_probs": bucket_probs,
                "noise": noises,
                "row": rows,
                "uniform": uniforms,
            }
        )
    return primitives



# ----------------------------------------------------------------- engine ---
class ThresholdEngine:
    """Monte Carlo engine with the four threshold knobs.

    The engine caches the random primitives per (concentration, layout) so
    that a knob grid is evaluated without re-drawing the Monte Carlo.
    """

    def __init__(self, base: dict[str, Any], draws: int = DRAWS, seed: int = SEED) -> None:
        self.base = base
        self.draws = draws
        self.seed = seed
        self._cache: dict[tuple[float, bool], list[dict[str, Any]]] = {}

    # -- primitives -------------------------------------------------------
    def primitives(
        self, concentration: float, with_noise: bool, cache: bool = True
    ) -> list[dict[str, Any]]:
        """Return (and by default cache) the random primitives of a layout.

        ``cache=False`` draws the primitives without keeping them, which is
        used for the Dirichlet grid: every concentration has its own random
        stream, and holding all of them in memory at once is wasteful.
        """
        key = (concentration, with_noise)
        if key in self._cache:
            return self._cache[key]
        prims = _draw_primitives(
            self.base, self.draws, self.seed, concentration, with_noise
        )
        if cache:
            self._cache[key] = prims
        return prims

    # -- evaluation -------------------------------------------------------
    def evaluate(
        self,
        ds_scale: float = 1.0,
        dirichlet_concentration: float = DIRICHLET_CONCENTRATION,
        mispricing_sigma: float = 0.0,
        pi_disp_scale: float = 1.0,
    ) -> dict[str, Any]:
        """Run the phase-2 Monte Carlo with the knobs applied.

        Returns the per-month rows plus the aggregated shares.  ``mean`` is
        the mean of the per-month physical shares (the metric used by the
        phase-2 summary); ``pooled`` is the ratio of the summed variances.
        """
        base = self.base
        sink_pgc = base["sink_pgc"]
        beta_pgc = base["beta_pgc"]
        factor = base["factor"]
        price_rows = base["price_rows"]
        e_pi = base["price_summary"]["expected_pi_usd_per_tco2"]

        with_noise = mispricing_sigma > 0.0
        prims = self.primitives(
            dirichlet_concentration, with_noise, cache=dirichlet_concentration == DIRICHLET_CONCENTRATION
        )

        rows: list[dict[str, Any]] = []
        for month, prim in zip(base["months"], prims):
            deltas = [d * ds_scale for d in month["deltas_degC"]]
            probabilities = month["probabilities"]
            implied_shift = sum(p * d for p, d in zip(probabilities, deltas))
            base_deltas = month["deltas_degC"]

            values: list[float] = []
            physical: list[float] = []
            price_only: list[float] = []
            shifts: list[float] = []
            prices: list[float] = []
            sum_unit_shift = 0.0
            sum_unit_shift_sq = 0.0
            sum_pi = 0.0
            sum_pi_sq = 0.0
            for index, probs in enumerate(prim["bucket_probs"]):
                shift = sum(p * d for p, d in zip(probs, deltas))
                unit_shift = sum(p * d for p, d in zip(probs, base_deltas))
                if with_noise:
                    shift += prim["noise"][index] * mispricing_sigma
                row = price_rows[prim["row"][index]]
                pi = row["pi_low_usd_per_tco2"] + prim["uniform"][index] * (
                    row["pi_high_usd_per_tco2"] - row["pi_low_usd_per_tco2"]
                )
                pi = e_pi + pi_disp_scale * (pi - e_pi)
                values.append(factor * (sink_pgc + beta_pgc * shift) * pi)
                physical.append(factor * (sink_pgc + beta_pgc * shift) * e_pi)
                price_only.append(factor * (sink_pgc + beta_pgc * implied_shift) * pi)
                shifts.append(shift)
                prices.append(pi)
                sum_unit_shift += unit_shift
                sum_unit_shift_sq += unit_shift**2
                sum_pi += pi
                sum_pi_sq += pi**2
            count = len(values)

            total_variance = variance(values)
            var_physical = variance(physical)
            var_price = variance(price_only)
            var_interaction = total_variance - var_physical - var_price
            share = lambda v: (v / total_variance) if total_variance else None  # noqa: E731
            rows.append(
                {
                    "month": month["month"],
                    "implied_shift_degC": implied_shift,
                    "posterior_sd_shift_degC": stdev(shifts),
                    "posterior_sd_pi_usd_per_tco2": stdev(prices),
                    "variance_total": total_variance,
                    "variance_physical": var_physical,
                    "variance_price": var_price,
                    "variance_interaction": var_interaction,
                    "share_physical": share(var_physical),
                    "share_price": share(var_price),
                    "share_interaction": share(var_interaction),
                    "unit_shift_mean": sum_unit_shift / count if count else float("nan"),
                    "unit_shift_second_moment": (
                        sum_unit_shift_sq / count if count else float("nan")
                    ),
                    "pi_mean": sum_pi / count if count else float("nan"),
                    "pi_second_moment": sum_pi_sq / count if count else float("nan"),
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
            "mean_posterior_sd_pi_usd_per_tco2": mean(
                [r["posterior_sd_pi_usd_per_tco2"] for r in rows]
            ),
            "unit_shift_moments": {
                "mean": sum_unit_shift / count if count else float("nan"),
                "second_moment": sum_unit_shift_sq / count if count else float("nan"),
            },
            "pi_moments": {
                "mean": sum_pi / count if count else float("nan"),
                "second_moment": sum_pi_sq / count if count else float("nan"),
            },
        }


# -------------------------------------------------------------- the knobs ---
def physical_share_grid(
    engine: ThresholdEngine,
    knob: str,
    values: list[float],
) -> list[dict[str, Any]]:
    """Evaluate one knob over a grid of values.

    ``knob`` is one of ``ds_scale``, ``dirichlet_concentration``,
    ``mispricing_sigma`` and ``pi_disp_scale``.  Each row reports the mean
    and the pooled physical share (the share of the monthly value variance
    explained by the market channel).
    """
    rows: list[dict[str, Any]] = []
    for value in values:
        if knob == "ds_scale":
            result = engine.evaluate(ds_scale=value)
        elif knob == "dirichlet_concentration":
            result = engine.evaluate(dirichlet_concentration=value)
        elif knob == "mispricing_sigma":
            result = engine.evaluate(mispricing_sigma=value)
        elif knob == "pi_disp_scale":
            result = engine.evaluate(pi_disp_scale=value)
        else:  # pragma: no cover - defensive
            raise ValueError(f"unknown knob: {knob}")
        rows.append(
            {
                "knob": knob,
                "value": value,
                "mean_share_physical": result["mean_share_physical"],
                "pooled_share_physical": result["pooled_share_physical"],
                "mean_share_price": result["mean_share_price"],
                "mean_share_interaction": result["mean_share_interaction"],
                "mean_posterior_sd_shift_degC": result["mean_posterior_sd_shift_degC"],
                "mean_posterior_sd_pi_usd_per_tco2": result[
                    "mean_posterior_sd_pi_usd_per_tco2"
                ],
            }
        )
    return rows


def bisect_threshold(
    evaluate,
    lo: float,
    hi: float,
    target: float = TARGET_SHARE,
    metric: str = "mean_share_physical",
    direction: str = "increasing",
    tol: float = 1e-4,
    iters: int = 40,
) -> tuple[float | None, list[dict[str, Any]]]:
    """Bisect a monotone knob until the metric reaches ``target``.

    ``direction='increasing'``: the metric grows with the knob.
    ``direction='decreasing'``: the metric grows as the knob shrinks.
    Returns ``(None, trace)`` when the target is not reachable inside the
    bracket, which is itself a result: the knob is structurally unable to
    deliver the target.
    """
    trace: list[dict[str, Any]] = []

    def value(x: float) -> float:
        result = evaluate(x)
        trace.append(
            {
                "knob": x,
                "metric": result[metric],
                "mean_share_physical": result["mean_share_physical"],
                "pooled_share_physical": result["pooled_share_physical"],
            }
        )
        return result[metric]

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


def structural_ceiling(
    base: dict[str, Any],
    dirichlet_rows: list[dict[str, Any]],
    observed_posterior_sd: float,
) -> dict[str, Any]:
    """The largest market-channel share the ladder geometry can express.

    The admissible market beliefs are the Dirichlet posteriors over the
    ladder buckets; the most diffuse one maximises the dispersion of the
    implied shift, hence the physical share.  The ceiling is the best value
    of the concentration grid together with the implied posterior dispersion.
    """
    best = max(dirichlet_rows, key=lambda row: row["mean_share_physical"])
    caps = [month["geometric_cap_sd_shift_degC"] for month in base["months"]]
    cap_mean = mean(caps)
    return {
        "max_mean_share_physical": best["mean_share_physical"],
        "max_pooled_share_physical": best["pooled_share_physical"],
        "at_dirichlet_concentration": best["value"],
        "posterior_sd_shift_at_ceiling_degC": best["mean_posterior_sd_shift_degC"],
        "max_expressible_posterior_sd_shift_degC": {
            "mean": cap_mean,
            "median": median(caps),
            "min": min(caps),
            "max": max(caps),
        },
        "observed_posterior_sd_shift_degC": observed_posterior_sd,
        "ratio_max_expressible_over_observed": (
            cap_mean / observed_posterior_sd if observed_posterior_sd else None
        ),
    }


def analytic_limit_share_per_month(result: dict[str, Any]) -> list[float]:
    """Per-month dS-scaling asymptote (see :func:`analytic_limit_share`)."""
    limits: list[float] = []
    for row in result["rows"]:
        u_mean = row["unit_shift_mean"]
        u_second = row["unit_shift_second_moment"]
        pi_mean = row["pi_mean"]
        pi_second = row["pi_second_moment"]
        var_u = u_second - u_mean**2
        denom = u_second * pi_second - (u_mean * pi_mean) ** 2
        if denom <= 0:
            continue
        limits.append(var_u * pi_mean**2 / denom)
    return limits


def analytic_limit_share(base: dict[str, Any], result: dict[str, Any]) -> float:
    """The dS-scaling asymptote, computed analytically and month by month.

    For ``k -> infinity`` both channels grow like ``k^2`` (the price channel
    is anchored at the same market-implied shift), so the physical share of
    a month converges to

        Var(u) * E[pi]^2 / (E[u^2] * E[pi^2] - E[u]^2 * E[pi]^2)

    with ``u`` the unscaled market-implied shift of that month.  The moments
    are within-month moments: pooling the months would add the between-month
    variation of the implied shift, which does not scale with ``k`` and
    therefore does not belong to the asymptote.
    """
    limits = analytic_limit_share_per_month(result)
    if not limits:
        return float("nan")
    return mean(limits)


def per_month_translation(
    base: dict[str, Any], result: dict[str, Any]
) -> list[dict[str, Any]]:
    """Per-month translation of the 5% target into a required mispricing.

    For every month the extra variance of the implied shift needed to lift
    the physical channel to the target is solved in closed form, assuming a
    symmetric mispricing error of size ``sigma``.
    """
    factor = base["factor"]
    beta = base["beta_pgc"]
    sink = base["sink_pgc"]
    e_pi = base["price_summary"]["expected_pi_usd_per_tco2"]
    e_pi_sq = result["pi_moments"]["second_moment"]
    rows = result["rows"]
    months = {month["month"]: month for month in base["months"]}
    out: list[dict[str, Any]] = []
    for row in rows:
        month = months[row["month"]]
        d_bar = row["implied_shift_degC"]
        coef_total = factor**2 * beta**2 * e_pi_sq
        coef_phys = factor**2 * beta**2 * e_pi**2
        need = TARGET_SHARE * row["variance_total"] - row["variance_physical"]
        denom = coef_phys - TARGET_SHARE * coef_total
        sigma_req = (need / denom) ** 0.5 if denom > 0 and need > 0 else None
        out.append(
            {
                "month": row["month"],
                "implied_shift_degC": d_bar,
                "posterior_sd_shift_degC": row["posterior_sd_shift_degC"],
                "geometric_cap_sd_shift_degC": month["geometric_cap_sd_shift_degC"],
                "ladder_spread_degC": month["ladder_spread_degC"],
                "share_physical": row["share_physical"],
                "required_mispricing_sigma_degC": sigma_req,
                "required_sd_of_implied_shift_degC": (
                    row["posterior_sd_shift_degC"] ** 2 + sigma_req**2
                )
                ** 0.5
                if sigma_req is not None
                else None,
            }
        )
    return out


def _validate_against_phase2(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare the baseline run with the committed phase-2 artefacts."""
    path = REPO / "data" / "processed" / "carbon_chain_scenarios.csv"
    if not path.exists():
        return {"available": False}
    committed: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8") as handle:
        for record in csv.DictReader(handle):
            committed[record["month"]] = record
    diffs: list[float] = []
    share_diffs: list[float] = []
    for row in rows:
        reference = committed.get(row["month"])
        if reference is None:
            continue
        expected = float(reference["variance_total"])
        diffs.append(abs(row["variance_total"] - expected) / expected)
        share_diffs.append(
            abs(row["share_physical"] - float(reference["variance_share_physical_channel"]))
        )
    return {
        "available": True,
        "months_compared": len(diffs),
        "max_rel_diff_variance_total": max(diffs) if diffs else None,
        "max_abs_diff_share_physical": max(share_diffs) if share_diffs else None,
    }


# ------------------------------------------------------------- the sweep ---
def run_thresholds(
    snapshot: Path | str = DEFAULT_SNAPSHOT,
    draws: int = DRAWS,
    seed: int = SEED,
) -> dict[str, Any]:
    """Run the full threshold sweep and return the machine-readable payload.

    The payload contains the baseline, the four knob grids with their
    thresholds (where they exist), the structural ceiling of the market
    channel and the interpretation quantities.
    """
    snapshot = Path(snapshot)
    base = build_base(snapshot)
    engine = ThresholdEngine(base, draws=draws, seed=seed)

    baseline = engine.evaluate()
    validation = _validate_against_phase2(baseline["rows"])

    # --- knob 1: dS scaling (k) ---------------------------------------
    ds_rows = physical_share_grid(engine, "ds_scale", DS_SCALE_GRID)
    k_star, k_trace = bisect_threshold(
        lambda k: engine.evaluate(ds_scale=k), 1.0, 1e9, TARGET_SHARE
    )
    limit_share = analytic_limit_share(base, baseline)
    limit_months = analytic_limit_share_per_month(baseline)

    # --- knob 2: Dirichlet concentration (c) ---------------------------
    dirichlet_rows = physical_share_grid(
        engine, "dirichlet_concentration", DIRICHLET_GRID
    )
    ceiling = structural_ceiling(
        base, dirichlet_rows, baseline["mean_posterior_sd_shift_degC"]
    )

    # --- knob 3: market mispricing (sigma) ----------------------------
    sigma_rows = physical_share_grid(engine, "mispricing_sigma", MISPRICING_GRID)
    sigma_star, sigma_trace = bisect_threshold(
        lambda s: engine.evaluate(mispricing_sigma=s), 0.0, 2.0, TARGET_SHARE
    )
    sigma_star_pooled, _ = bisect_threshold(
        lambda s: engine.evaluate(mispricing_sigma=s),
        0.0,
        2.0,
        TARGET_SHARE,
        metric="pooled_share_physical",
    )
    at_sigma = engine.evaluate(mispricing_sigma=sigma_star or 0.0)

    # --- knob 4: shadow-price dispersion (f) --------------------------
    f_rows = physical_share_grid(engine, "pi_disp_scale", PI_DISPERSION_GRID)
    f_star, f_trace = bisect_threshold(
        lambda f: engine.evaluate(pi_disp_scale=f),
        1e-6,
        1.0,
        TARGET_SHARE,
        direction="decreasing",
    )
    f_star_pooled, _ = bisect_threshold(
        lambda f: engine.evaluate(pi_disp_scale=f),
        1e-6,
        1.0,
        TARGET_SHARE,
        metric="pooled_share_physical",
        direction="decreasing",
    )
    at_f = engine.evaluate(pi_disp_scale=f_star or 1.0)

    # --- interpretation ------------------------------------------------
    translation = per_month_translation(base, baseline)
    required_sigma = [
        row["required_mispricing_sigma_degC"]
        for row in translation
        if row["required_mispricing_sigma_degC"] is not None
    ]
    ladder_spreads = [month["ladder_spread_degC"] for month in base["months"]]
    midpoints = [
        midpoint for month in base["months"] for midpoint in month["bucket_midpoints_degC"]
    ]
    climatologies = [month["climatology_anomaly_degC"] for month in base["months"]]
    e_pi = base["price_summary"]["expected_pi_usd_per_tco2"]
    pi_sd_before = baseline["mean_posterior_sd_pi_usd_per_tco2"]
    pi_sd_after = at_f["mean_posterior_sd_pi_usd_per_tco2"]

    payload: dict[str, Any] = {
        "meta": {
            "purpose": "phase-3 thresholds for the market (physical) channel",
            "snapshot": _relative(snapshot),
            "draws": draws,
            "seed": seed,
            "target_share": TARGET_SHARE,
            "offline": True,
            "expected_pi_usd_per_tco2": e_pi,
            "beta_pgc_per_year_per_degC": base["beta_pgc"],
            "sink_pgc_per_year": base["sink_pgc"],
            "factor_annuity_x_pgc_to_tco2": base["factor"],
            "months": len(base["months"]),
            "note": (
                "shares are reported both as the mean of the per-month shares "
                "(as in the phase-2 summary) and as a pooled share "
                "(sum var_physical / sum var_total)."
            ),
        },
        "baseline": {
            "mean_share_physical": baseline["mean_share_physical"],
            "mean_share_price": baseline["mean_share_price"],
            "mean_share_interaction": baseline["mean_share_interaction"],
            "pooled_share_physical": baseline["pooled_share_physical"],
            "mean_implied_shift_degC": baseline["mean_implied_shift_degC"],
            "mean_posterior_sd_shift_degC": baseline["mean_posterior_sd_shift_degC"],
            "mean_posterior_sd_pi_usd_per_tco2": pi_sd_before,
        },
        "validation_vs_phase2": validation,
        "structural_ceiling": ceiling,
        "knob_ds_scale": {
            "description": (
                "deltas (bucket midpoint minus 1991-2020 climatology) multiplied "
                "by k: the market-implied anomaly shift dS and its posterior "
                "dispersion both scale by k."
            ),
            "grid": ds_rows,
            "k_star_mean_share": k_star,
            "reaches_target": k_star is not None,
            "analytic_limit_share": limit_share,
            "analytic_limit_share_per_month": {
                "min": min(limit_months),
                "median": median(limit_months),
                "mean": mean(limit_months),
                "max": max(limit_months),
            },
            "bisect_trace": k_trace,
            "asymptote_note": (
                "the share saturates: the price channel is anchored at the same "
                "market-implied shift, so both channels grow like k^2 and the "
                "ratio stops improving."
            ),
        },
        "knob_dirichlet_concentration": {
            "description": (
                "Dirichlet concentration c of the market-belief posterior "
                "(baseline 30). Var(p_i) = p_i(1-p_i)/c, so the posterior sd of "
                "the implied shift scales as 1/sqrt(c)."
            ),
            "grid": dirichlet_rows,
            "best_mean_share_physical": ceiling["max_mean_share_physical"],
            "best_dirichlet_concentration": ceiling["at_dirichlet_concentration"],
            "reaches_target": ceiling["max_mean_share_physical"] >= TARGET_SHARE,
        },
        "knob_mispricing_sigma": {
            "description": (
                "additive market mispricing error on the implied shift: "
                "shift_used = shift_market + N(0, sigma^2). Only the physical "
                "channel widens; the price channel stays anchored at the "
                "market-implied shift."
            ),
            "grid": sigma_rows,
            "sigma_star_mean_share": sigma_star,
            "sigma_star_pooled_share": sigma_star_pooled,
            "reaches_target": sigma_star is not None,
            "at_sigma_star": {
                "mean_share_physical": at_sigma["mean_share_physical"],
                "pooled_share_physical": at_sigma["pooled_share_physical"],
                "mean_posterior_sd_shift_degC": at_sigma[
                    "mean_posterior_sd_shift_degC"
                ],
            },
            "bisect_trace": sigma_trace,
        },
        "knob_pi_dispersion": {
            "description": (
                "pi' = E[pi] + f * (pi - E[pi]); the shadow-price dispersion "
                "around E[pi] is divided by f; the price-channel variance "
                "scales with f^2."
            ),
            "grid": f_rows,
            "f_star_mean_share": f_star,
            "f_star_pooled_share": f_star_pooled,
            "reaches_target": f_star is not None,
            "at_f_star": {
                "mean_share_physical": at_f["mean_share_physical"],
                "pooled_share_physical": at_f["pooled_share_physical"],
                "mean_posterior_sd_pi_usd_per_tco2": pi_sd_after,
            },
            "pi_sd_before_usd_per_tco2": pi_sd_before,
            "pi_sd_after_usd_per_tco2": pi_sd_after,
            "pi_sd_narrowing_factor": (pi_sd_before / pi_sd_after) if pi_sd_after else None,
            "bisect_trace": f_trace,
        },
        "interpretation": {
            "ladder_spread_degC": {
                "median": median(ladder_spreads),
                "min": min(ladder_spreads),
                "max": max(ladder_spreads),
                "note": "max minus min of the bucket midpoints of a month",
            },
            "bucket_midpoints_degC": {"min": min(midpoints), "max": max(midpoints)},
            "climatology_anomaly_degC": {
                "min": min(climatologies),
                "max": max(climatologies),
            },
            "mean_implied_shift_degC": baseline["mean_implied_shift_degC"],
            "observed_posterior_sd_shift_degC": baseline["mean_posterior_sd_shift_degC"],
            "max_expressible_posterior_sd_shift_degC": ceiling[
                "max_expressible_posterior_sd_shift_degC"
            ],
            "posterior_sd_ratio_required_over_observed": (
                at_sigma["mean_posterior_sd_shift_degC"]
                / baseline["mean_posterior_sd_shift_degC"]
            ),
            "sigma_star_in_ladder_steps": (
                sigma_star / median(ladder_spreads) if sigma_star and median(ladder_spreads) else None
            ),
            "sigma_star_over_max_expressible_dispersion": (
                sigma_star / ceiling["max_expressible_posterior_sd_shift_degC"]["mean"]
                if sigma_star
                else None
            ),
            "required_mispricing_sigma_degC": {
                "min": min(required_sigma) if required_sigma else None,
                "median": median(required_sigma) if required_sigma else None,
                "mean": mean(required_sigma) if required_sigma else None,
                "max": max(required_sigma) if required_sigma else None,
            },
        },
        "per_month_translation": translation,
    }
    return payload


def _relative(path: Path) -> str:
    """Path relative to the repository root, when possible."""
    try:
        return path.resolve().relative_to(REPO).as_posix()
    except ValueError:
        return str(path)


# ----------------------------------------------------------------- output ---
def sweep_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten the knob grids into the rows of the sweep CSV."""
    units = {
        "ds_scale": "x (multiplier on the market-implied shift)",
        "dirichlet_concentration": "dimensionless (Dirichlet concentration)",
        "mispricing_sigma": "degC (sd of the market mispricing error)",
        "pi_disp_scale": "dimensionless (multiplier on the pi dispersion)",
    }
    rows: list[dict[str, Any]] = []
    for key in (
        "knob_ds_scale",
        "knob_dirichlet_concentration",
        "knob_mispricing_sigma",
        "knob_pi_dispersion",
    ):
        for entry in payload[key]["grid"]:
            rows.append(
                {
                    "knob": entry["knob"],
                    "value": entry["value"],
                    "unit": units[entry["knob"]],
                    "mean_share_physical": entry["mean_share_physical"],
                    "pooled_share_physical": entry["pooled_share_physical"],
                }
            )
    return rows


def table6_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """The publication rows of Table 6."""
    ceiling = payload["structural_ceiling"]
    interpretation = payload["interpretation"]
    base = payload["baseline"]
    rows: list[dict[str, Any]] = [
        {
            "knob": "baseline",
            "parameter": "none (phase-2 mapping)",
            "share": base["mean_share_physical"],
            "interpretation": (
                f"market channel explains {base['mean_share_physical']:.2e} of the "
                "monthly value variance"
            ),
        }
    ]
    for entry in payload["knob_ds_scale"]["grid"]:
        if entry["value"] in (1.0, 10.0, 100.0, 1e3, 1e6):
            rows.append(
                {
                    "knob": "dS scaling (k)",
                    "parameter": f"k = {entry['value']:g}",
                    "share": entry["mean_share_physical"],
                    "interpretation": (
                        "saturating: both channels scale like k^2, the share "
                        "stops at "
                        f"{payload['knob_ds_scale']['analytic_limit_share']:.2e}"
                    ),
                }
            )
    rows.append(
        {
            "knob": "dS scaling (k)",
            "parameter": "analytic limit (k -> inf)",
            "share": payload["knob_ds_scale"]["analytic_limit_share"],
            "interpretation": (
                "analytic asymptote (per-month median "
                f"{payload['knob_ds_scale']['analytic_limit_share_per_month']['median']:.2e}); "
                "the knob can never reach 5%"
            ),
        }
    )
    for entry in payload["knob_dirichlet_concentration"]["grid"]:
        if entry["value"] in (30.0, 3.0, 0.3, 0.01, 0.001):
            rows.append(
                {
                    "knob": "Dirichlet concentration (c)",
                    "parameter": f"c = {entry['value']:g}",
                    "share": entry["mean_share_physical"],
                    "interpretation": (
                        "widest admissible market belief; posterior sd of the "
                        f"implied shift {entry['mean_posterior_sd_shift_degC']:.4f} degC"
                    ),
                }
            )
    rows.append(
        {
            "knob": "structural ceiling",
            "parameter": f"c = {ceiling['at_dirichlet_concentration']:g} (best)",
            "share": ceiling["max_mean_share_physical"],
            "interpretation": (
                "max market-channel share under the ladder geometry; "
                f"{TARGET_SHARE / ceiling['max_mean_share_physical']:.0f}x below the "
                "5% target"
            ),
        }
    )
    for entry in payload["knob_mispricing_sigma"]["grid"]:
        rows.append(
            {
                "knob": "market mispricing (sigma)",
                "parameter": f"sigma = {entry['value']:g} degC",
                "share": entry["mean_share_physical"],
                "interpretation": (
                    f"{entry['mean_posterior_sd_shift_degC']:.3f} degC posterior sd "
                    "of the implied shift"
                ),
            }
        )
    rows.append(
        {
            "knob": "market mispricing (sigma)",
            "parameter": f"sigma* = {payload['knob_mispricing_sigma']['sigma_star_mean_share']:.4f} degC",
            "share": TARGET_SHARE,
            "interpretation": (
                "5% threshold; "
                f"{interpretation['sigma_star_in_ladder_steps']:.2f} ladder steps, "
                f"{interpretation['sigma_star_over_max_expressible_dispersion']:.1f}x the "
                "largest expressible dispersion"
            ),
        }
    )
    for entry in payload["knob_pi_dispersion"]["grid"]:
        if entry["value"] in (1.0, 0.1, 0.05, 0.02, 0.015, 0.01, 0.005):
            rows.append(
                {
                    "knob": "pi dispersion (f)",
                    "parameter": f"f = {entry['value']:g}",
                    "share": entry["mean_share_physical"],
                    "interpretation": (
                        f"pi sd {entry['mean_posterior_sd_pi_usd_per_tco2']:.2f} USD/tCO2 "
                        f"(E[pi] = {payload['meta']['expected_pi_usd_per_tco2']:.2f})"
                    ),
                }
            )
    rows.append(
        {
            "knob": "pi dispersion (f)",
            "parameter": f"f* = {payload['knob_pi_dispersion']['f_star_mean_share']:.5f}",
            "share": TARGET_SHARE,
            "interpretation": (
                "5% threshold; pi sd must fall from "
                f"{payload['knob_pi_dispersion']['pi_sd_before_usd_per_tco2']:.2f} to "
                f"{payload['knob_pi_dispersion']['pi_sd_after_usd_per_tco2']:.2f} USD/tCO2 "
                f"({payload['knob_pi_dispersion']['pi_sd_narrowing_factor']:.0f}x narrower)"
            ),
        }
    )
    return rows


def write_outputs(
    payload: dict[str, Any],
    out_dir: Path,
    tables_dir: Path,
) -> None:
    """Write the summary JSON, the sweep CSV and the Table 6 files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "threshold_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    rows = sweep_rows(payload)
    with (out_dir / "threshold_sweep.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

    tables_dir.mkdir(parents=True, exist_ok=True)
    table_rows = table6_rows(payload)
    with (tables_dir / "table6_market_channel_threshold.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table_rows[0].keys()), lineterminator='\n')
        writer.writeheader()
        writer.writerows(table_rows)

    lines = [
        "| knob | parameter | physical share (fraction of monthly value variance) | interpretation |",
        "| --- | --- | --- | --- |",
    ]
    for row in table_rows:
        lines.append(
            "| {knob} | {parameter} | {share:.2e} | {interpretation} |".format(**row)
        )
    lines.append("")
    lines.append(
        "Note: 'physical share' is the share of the monthly Monte Carlo value "
        "variance explained by the market (physical) channel, averaged over the "
        "30 settled months; the pooled share (sum of variances) is in "
        "data/processed/threshold_sweep.csv. Parameters: k multiplies the "
        "market-implied temperature-anomaly shift (dimensionless), c is the "
        "Dirichlet concentration of the market-belief posterior (dimensionless), "
        "sigma is the sd of the market mispricing error (degC) and f multiplies "
        "the dispersion of the shadow price pi around E[pi] (dimensionless). "
        "E[pi] = "
        f"{payload['meta']['expected_pi_usd_per_tco2']:.2f} USD/tCO2; the target "
        "share is 5%."
    )
    (tables_dir / "table6_market_channel_threshold.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default=DEFAULT_SNAPSHOT, type=Path)
    parser.add_argument("--out-dir", dest="out_dir", default=REPO / "data" / "processed", type=Path)
    parser.add_argument("--tables-dir", dest="tables_dir", default=REPO / "tables", type=Path)
    parser.add_argument("--draws", type=int, default=DRAWS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    payload = run_thresholds(args.snapshot, draws=args.draws, seed=args.seed)
    write_outputs(payload, args.out_dir, args.tables_dir)

    ceiling = payload["structural_ceiling"]
    print(
        json.dumps(
            {
                "baseline_mean_share_physical": payload["baseline"]["mean_share_physical"],
                "market_channel_ceiling": ceiling["max_mean_share_physical"],
                "max_expressible_posterior_sd_shift_degC": ceiling[
                    "max_expressible_posterior_sd_shift_degC"
                ],
                "sigma_star_degC": payload["knob_mispricing_sigma"]["sigma_star_mean_share"],
                "f_star": payload["knob_pi_dispersion"]["f_star_mean_share"],
                "pi_sd_before_usd_per_tco2": payload["knob_pi_dispersion"][
                    "pi_sd_before_usd_per_tco2"
                ],
                "pi_sd_after_usd_per_tco2": payload["knob_pi_dispersion"][
                    "pi_sd_after_usd_per_tco2"
                ],
                "validation_max_rel_diff_variance_total": payload[
                    "validation_vs_phase2"
                ].get("max_rel_diff_variance_total"),
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
