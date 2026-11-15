# Threshold probe notes (probe -> production module)

`research/raw/threshold_probe.py` (exploratory) has been promoted to
`src/course_eco_service/pipeline/threshold.py` (production). The probe files are
kept untouched as evidence.

## What was kept

* The two-channel monthly variance decomposition of phase 2
  (`src/course_eco_service/pipeline/carbon_chain_scenarios.py`):
  `V_phys = factor * (sink + beta * shift) * E[pi]`,
  `V_price = factor * (sink + beta * dbar) * pi`,
  `interaction = var_total - var_phys - var_price`.
* The per-pi value uses `beta_pgc = slope_mean * PPM_TO_PGC` (not `slope_mean`),
  so one USD/tCO2 moves the per-month value by 1.928e11 USD, as in phase 1.
* Monte Carlo: 4000 draws, seed 20261114, snapshot `data/raw/20261113T100627Z`
  (30 settled months).

## Reproduction check

The module reproduces `data/processed/carbon_chain_scenarios.csv`
bit-for-bit (`max_rel_diff_variance_total = 0.0`, `max_abs_diff_share_physical
= 0.0` over 30 months) and the 48 sweep rows of the probe with a maximum
absolute deviation of 0.0.

## One deviation from the brief

The brief quotes an "analytic asymptote of about 9.6e-5" for the dS-scaling
knob. The probe itself contains no analytic formula; the quoted number is
consistent with the *median* of the per-month asymptotes (9.33e-05), while the
mean over months is 1.1247e-04, which is the value that matches the empirical
grid saturation (1.11527e-04 at k = 1e6). The module reports all three:

* `knob_ds_scale.analytic_limit_share` = 1.1247e-04 (mean over months),
* `knob_ds_scale.analytic_limit_share_per_month` = {min 7.73e-06,
  median 9.33e-05, mean 1.12e-04, max 3.47e-04}.

The per-month formula is

    limit_m = Var(u)_m * E[pi]_m^2 / (E[u^2]_m * E[pi^2]_m - E[u]_m^2 * E[pi]_m^2)

with `u` the unscaled market-implied shift of month `m`. Pooling the months
would add the between-month variation of the implied shift, which does not
scale with `k` and therefore does not belong to the asymptote.
