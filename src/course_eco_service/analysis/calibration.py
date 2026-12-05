"""Calibration workspace for the Polymarket climate ladders.

Run with::

    marimo edit src/course_eco_service/analysis/calibration.py

The notebook reads only the frozen snapshots and the processed panels under
``data/``; it never calls the Polymarket API, so every number below is
reproducible offline from the committed artefacts (ticket 04).

It follows the pre-registered inference plan of ticket 05: the month is the
independent unit, the primary test is a paired sign-flip permutation test on
the per-month Brier difference against a climatology benchmark, and the power
table states what the sample can and cannot detect.
"""

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import altair as alt
    import marimo as mo
    import pandas as pd

    from course_eco_service.analysis import datasets

    return alt, datasets, mo, pd


@app.cell
def _(mo):
    mo.md(
        """
        # Calibration of Polymarket climate ladders

        **Question.** Do the market-implied distributions of the monthly global
        temperature anomaly ladders match what actually happened, and do they
        beat a seasonal climatology benchmark?

        **Ground truth.** The bucket the market settled on. The settlement
        already encodes the value GISTEMP published at resolution time, so no
        historical GISTEMP vintage is needed (ticket 05).

        **Unit of observation.** The month (n ≈ 30), not the contract leg
        (n ≈ 180). Treating legs as independent overstates power roughly
        sixfold (ticket 09).
        """
    )
    return


@app.cell
def _(datasets, mo):
    snapshot = datasets.latest_snapshot("temperature")
    _manifest = datasets.manifest(snapshot)
    mo.md(
        f"""
        ## Snapshot

        - directory: `{snapshot.relative_to(datasets.REPO_ROOT)}`
        - fetched at: `{_manifest.get('fetched_at_utc')}`
        - family: `{_manifest.get('family')}` ({_manifest.get('family_label')})
        - ladders: **{_manifest.get('events')}**, legs: **{_manifest.get('legs')}**,
          legs with price history: **{_manifest.get('legs_with_history')}**
        - price series: `interval={_manifest.get('interval')}`,
          `fidelity={_manifest.get('fidelity_minutes')}` minutes
        """
    )
    return (snapshot,)


@app.cell
def _(datasets, mo):
    scores = datasets.implied_scores()
    _tests = datasets.calibration_tests()

    headline = pd.DataFrame(
        [
            {
                "months scored": _tests["months_scored"],
                "mean probability on the realised bucket": round(
                    float(scores["implied_prob_on_realised"].mean()), 3
                ),
                "top bucket equals realised": f"{_tests['top_bucket_accuracy']['hits']}"
                f" / {_tests['top_bucket_accuracy']['n']}",
                "mean market Brier": round(float(scores["market_brier"].mean()), 3),
                "mean climatology Brier": round(float(scores["climatology_brier"].mean()), 3),
                "Brier difference (95% CI)": (
                    f"{_tests['brier_market_vs_climatology']['mean_difference']:.3f} "
                    f"[{_tests['brier_market_vs_climatology']['ci_low']:.3f}, "
                    f"{_tests['brier_market_vs_climatology']['ci_high']:.3f}]"
                ),
                "sign-flip p-value": f"{_tests['brier_market_vs_climatology']['p_value']:.2e}",
                "vintage conflicts": int(scores["vintage_conflict"].sum()),
            }
        ]
    )
    mo.vstack([mo.md("## Headline"), mo.ui.table(headline, selection=None)])
    return headline, scores


@app.cell
def _(alt, scores):
    _frame = scores.dropna(subset=["market_brier", "climatology_brier"]).copy()
    _long = _frame.melt(
        id_vars=["month"],
        value_vars=["market_brier", "climatology_brier"],
        var_name="arm",
        value_name="brier",
    )
    _long["arm"] = _long["arm"].map(
        {"market_brier": "market", "climatology_brier": "climatology"}
    )
    _chart = (
        alt.Chart(_long)
        .mark_bar()
        .encode(
            x=alt.X("month:N", sort=list(_frame["month"]), title=None),
            y=alt.Y("brier:Q", title="multiclass Brier (lower is better)"),
            color=alt.Color("arm:N", title=None),
            xOffset="arm:N",
            tooltip=["month", "arm", "brier"],
        )
        .properties(width=760, height=260, title="Per-month Brier: market vs climatology")
    )
    _chart
    return


@app.cell
def _(alt, scores):
    _frame = scores.dropna(subset=["implied_prob_on_realised"]).copy()
    _frame["hit"] = _frame["implied_top_bucket"] == _frame["realised_bucket_settled"]
    _chart = (
        alt.Chart(_frame)
        .mark_bar()
        .encode(
            x=alt.X("month:N", sort=list(_frame["month"]), title=None),
            y=alt.Y(
                "implied_prob_on_realised:Q",
                title="probability on the realised bucket",
                scale=alt.Scale(domain=[0, 1]),
            ),
            color=alt.Color("hit:N", title="top bucket = realised"),
            tooltip=[
                "month",
                "implied_prob_on_realised",
                "implied_top_bucket",
                "realised_bucket_settled",
                "hit",
            ],
        )
        .properties(width=760, height=240, title="Probability mass on the realised bucket")
    )
    _chart
    return


@app.cell
def _(datasets, mo):
    _check = datasets.gistemp_check()
    _conflicts = pd.DataFrame(_check["revisions_detail"])
    mo.md(
        f"""
        ## Ground-truth vintage

        GISTEMP publishes a first value and revises it later, while the market
        settles on the value available at resolution. Comparing the *current*
        GISTEMP file with the settled bucket shows:

        - settled months compared: **{_check['settled_months_compared']}**
        - months where the current value leaves the winning bucket:
          **{_check['months_where_current_value_left_winning_bracket']}**
        - 1880–1900 mean anomaly relative to the 1951–1980 baseline:
          **{_check['pre_industrial_offset_vs_1951_1980']:.3f} °C**

        The third number is the baseline offset a commensurability protocol has
        to declare: literature and other platforms often use a pre-industrial
        baseline, which is *not* what the ladder settles against.
        """
    )
    mo.ui.table(_conflicts, selection=None) if not _conflicts.empty else mo.md("_no conflicts_")
    return


@app.cell
def _(datasets, mo, pd):
    _fr = datasets.first_release()
    _reconstructed = int((_fr["first_release_in_winning_bracket"] == True).sum())  # noqa: E712
    _current_ok = int((_fr["current_in_winning_bracket"] == True).sum())  # noqa: E712
    mo.vstack(
        [
            mo.md(
                f"""
                ## Ground-truth vintage, reconstructed

                The market settles against the value GISTEMP published at the
                time. Rebuilding the first release from Wayback Machine
                snapshots of the GISTEMP table gives a direct check of the
                settlement:

                - months with a reconstructed first release: **{len(_fr)}**
                - first release inside the settled bucket: **{_reconstructed}**
                  ({_reconstructed / len(_fr):.1%})
                - *current* GISTEMP inside the settled bucket: **{_current_ok}**
                  ({_current_ok / len(_fr):.1%})

                So the settlement is right even where the current file would
                misassign the month. The paper therefore uses the settled
                bucket as ground truth and reports the revision effect as a
                sensitivity, not as an error in the market.
                """
            ),
            mo.ui.table(
                _fr[
                    [
                        "month",
                        "first_release_anomaly",
                        "current_value",
                        "revision_hundredths",
                        "winning_bracket",
                        "first_release_in_winning_bracket",
                        "current_in_winning_bracket",
                    ]
                ],
                selection=None,
            ),
        ]
    )
    return


@app.cell
def _(datasets, mo):
    _pers = datasets.persistence_scores()
    _pers_summary = datasets.persistence_summary()
    _cal = datasets.calibration_tests()
    _arms = pd.DataFrame(
        [
            {
                "arm": "market (Polymarket ladder)",
                "mean Brier": _pers_summary.get("mean_market_brier"),
                "probability on the realised bucket": _pers_summary.get("mean_market_prob_on_winner"),
                "top bucket equals realised": f"{_pers_summary.get('market_top_bucket_hits')} / {_pers_summary.get('months_scored')}",
            },
            {
                "arm": "persistence (previous month, self-contained)",
                "mean Brier": _pers_summary.get("mean_persistence_brier"),
                "probability on the realised bucket": _pers_summary.get("mean_persistence_prob_on_winner"),
                "top bucket equals realised": f"{_pers_summary.get('persistence_top_bucket_hits')} / {_pers_summary.get('months_scored')}",
            },
            {
                "arm": "seasonal climatology (weak)",
                "mean Brier": round(float(datasets.implied_scores()["climatology_brier"].mean()), 6),
                "probability on the realised bucket": None,
                "top bucket equals realised": None,
            },
        ]
    )
    mo.vstack(
        [
            mo.md(
                f"""
                ## Three arms, not one

                The climatology benchmark is weak, so the comparison is run
                against a second, self-contained and genuinely strong baseline:
                **persistence** — the forecast for a month is the observed
                GISTEMP anomaly of the previous month, turned into a bucket
                distribution by a residual bootstrap over 1991–2025.

                Persistence is accurate in *level* (MAE 0.098 °C) yet nearly
                useless at *bin level*, because the ladder bins are only
                0.05 °C wide: bin-level skill requires probability mass on the
                right bin, not a small point error. That is precisely the
                skill a prediction market prices and a point forecast does
                not, and it is why the comparison has to be made on bins.

                The market beats persistence in **{_pers_summary.get('market_better_months')}**
                of **{_pers_summary.get('months_scored')}** months (paired
                sign-flip p = {_pers_summary.get('sign_flip_p'):.1e}).
                """
            ),
            mo.ui.table(_arms, selection=None),
        ]
    )
    return


@app.cell
def _(alt, datasets):
    _pers = datasets.persistence_scores()
    _long = _pers.melt(
        id_vars=["month"],
        value_vars=["market_brier", "persistence_brier"],
        var_name="arm",
        value_name="brier",
    )
    _long["arm"] = _long["arm"].map(
        {"market_brier": "market", "persistence_brier": "persistence"}
    )
    _chart = (
        alt.Chart(_long)
        .mark_bar()
        .encode(
            x=alt.X("month:N", sort=list(_pers["month"]), title=None),
            y=alt.Y("brier:Q", title="multiclass Brier (lower is better)"),
            color=alt.Color("arm:N", title=None),
            xOffset="arm:N",
            tooltip=["month", "arm", "brier"],
        )
        .properties(width=760, height=260, title="Market vs persistence baseline")
    )
    _chart
    return


@app.cell
def _(alt, datasets):
    _c3s = datasets.c3s_scores()
    _long = _c3s.melt(
        id_vars=["month"],
        value_vars=["market_brier", "c3s_brier"],
        var_name="arm",
        value_name="brier",
    )
    _long["arm"] = _long["arm"].map({"market_brier": "market", "c3s_brier": "C3S SEAS5"})
    _chart = (
        alt.Chart(_long)
        .mark_bar()
        .encode(
            x=alt.X("month:N", sort=list(_c3s["month"]), title=None),
            y=alt.Y("brier:Q", title="multiclass Brier (lower is better)"),
            color=alt.Color("arm:N", title=None),
            xOffset="arm:N",
            tooltip=["month", "arm", "brier"],
        )
        .properties(width=760, height=260, title="Market vs the professional seasonal forecast")
    )
    _chart
    return


@app.cell
def _(datasets, mo):
    _c3s = datasets.c3s_summary()
    _diag = _c3s.get("hindcast_diagnostic", {})
    mo.vstack(
        [
            mo.md(
                f"""
                ## The professional forecast, and why it is hard to compare

                The hard reference arm is the C3S/ECMWF SEAS5 ensemble, taken
                from the run initialised one month before the scored month
                (51 members). Converted into the ladder's buckets with the
                additive protocol, it scores **mean Brier
                {_c3s.get('mean_c3s_brier')}** against the market's
                **{_c3s.get('mean_market_brier')}**, and the market is better in
                **{_c3s.get('market_better_months')}** of
                **{_c3s.get('months_scored')}** months.

                This is *not* evidence that a market beats a forecast centre.
                It is evidence that a professional ensemble is not directly
                commensurable with an observation-based ladder:

                - the ensemble spread is wide relative to the 0.05 degrees C
                  bins, so most members land outside the ladder's range and
                  the mass piles into the open-ended buckets;
                - SEAS5's hindcasts are climate runs, so a regression-based
                  bias correction is inadmissible: the diagnostic gives a
                  maximum slope of **{_diag.get('max_slope')}** and a maximum
                  R-squared of **{_diag.get('max_r_squared')}** across calendar
                  months, i.e. the observed year-to-year signal is not
                  recoverable from the hindcast members. The conversion must
                  therefore stay additive, and a residual model bias remains
                  uncorrected.

                The honest statement for the paper is that the *market prices
                the same bins the ladder settles on*, while a model output
                has to be translated into that frame first - which is exactly
                the commensurability problem the paper is about.
                """
            ),
            mo.ui.table(
                datasets.c3s_scores()[
                    [
                        "month",
                        "members",
                        "c3s_brier",
                        "market_brier",
                        "c3s_prob_on_winner",
                        "market_prob_on_winner",
                    ]
                ],
                selection=None,
            ),
        ]
    )
    return


@app.cell
def _(alt, datasets):
    _chain = datasets.carbon_chain()
    _chart = (
        alt.Chart(_chain)
        .mark_rule()
        .encode(
            x=alt.X("month:N", sort=list(_chain["month"]), title=None),
            y=alt.Y("value_p5:Q", title="service value, USD (P5)"),
            y2="value_p95:Q",
        )
        + alt.Chart(_chain)
        .mark_point(filled=True, size=60)
        .encode(
            x=alt.X("month:N", sort=list(_chain["month"]), title=None),
            y=alt.Y("value_p50:Q", title="service value, USD (P5)"),
            tooltip=["month", "value_p5", "value_p50", "value_p95"],
        )
        .properties(width=760, height=260, title="Service value interval per month (market-implied)")
    )
    _chart
    return


@app.cell
def _(datasets, mo):
    _chain = datasets.carbon_chain_summary()
    _beta = _chain.get("beta_regression", {})
    _sink = _chain.get("carbon_sink_baseline", {})
    _proj = _chain.get("projection", {})
    _ce_ratio = (
        _chain.get("mean_npv_increment_certainty_equivalent_usd", 0.0)
        / _chain.get("mean_npv_increment_risk_neutral_usd", 1.0)
    )
    mo.vstack(
        [
            mo.md(
                f"""
                ## From the implied distribution to the present value of a service

                The chain follows the framing of ecosystem service economics:
                **policy/scenario -> future service flow -> present value**.
                Each segment has a different owner: the market supplies the
                scenario weights, an external model supplies the flow, and the
                financial layer supplies discounting and risk treatment.

                1. the **market** supplies the scenario weights (the implied
                   distribution over the ladder buckets);
                2. the **sink response** comes from a regression of the
                   observed annual CO2 growth rate on the global temperature
                   anomaly, 1980-2025 (n = {_beta.get('n')}), giving
                   {_beta.get('slope_ppm_per_degC')} ppm/yr per degree C
                   (R-squared {_beta.get('r_squared')}, bootstrap s.d.
                   {_beta.get('bootstrap_slope_sd')});
                3. the **shadow price** is an external input, not market data
                   ({_chain.get('carbon_price_range_usd_per_tco2')} USD/tCO2),
                   and it does **not** move with the market scenario: with no
                   carbon-policy contract on Polymarket, the policy-to-price
                   link has to be held outside the model.

                With a {_proj.get('years')}-year horizon and a
                {_proj.get('discount_rate')} social discount rate, the
                market-implied state lifts the risk-neutral present value to
                **{_chain.get('mean_npv_risk_neutral_usd')}** USD against
                **{_chain.get('mean_npv_no_market_usd')}** USD without market
                information. But the market contributes almost no risk
                premium: the certainty equivalent is
                {_chain.get('mean_npv_increment_certainty_equivalent_usd')}
                against a risk-neutral
                {_chain.get('mean_npv_increment_risk_neutral_usd')} USD for
                the climate-sensitive part, a ratio of about {_ce_ratio:.3f},
                and the equivalent discount rate has no finite solution. The single
                factor decomposition says the same thing: shadow price
                {_chain.get('mean_variance_shares', {}).get('carbon_price')},
                beta {_chain.get('mean_variance_shares', {}).get('beta_regression')},
                market belief
                {_chain.get('mean_variance_shares', {}).get('market_belief')}.

                So the market moves the **centre** of the service valuation and
                contributes almost nothing to its **risk**: it is a source for
                the central scenario, not a tool for narrowing the interval or
                for forming a risk premium.
                """
            ),
            mo.ui.table(
                datasets.carbon_chain()[
                    [
                        "month",
                        "implied_mean_anomaly_shift",
                        "npv_risk_neutral",
                        "npv_no_market",
                        "npv_increment_risk_neutral",
                        "npv_increment_certainty_equivalent",
                        "variance_share_market_belief",
                        "variance_share_beta",
                        "variance_share_carbon_price",
                    ]
                ],
                selection=None,
            ),
        ]
    )
    return


@app.cell
def _(datasets, mo):
    _sens = datasets.sensitivity_matrix()
    _loo = _sens[_sens["axis"] == "leave_one_out"]
    _main = _sens[_sens["axis"] != "leave_one_out"]
    _summary = datasets.sensitivity_summary()
    mo.vstack(
        [
            mo.md(
                f"""
                ## Preprocessing sensitivity

                The headline result has to survive every reasonable choice of
                preprocessing. Across **{_summary.get('configurations')}**
                configurations (liquidity filters, normalisation, fee
                treatment, exclusions, and one leave-one-out run per month):

                - only **{_summary.get('configurations_with_mean_brier_shift_gt_0.05')}**
                  configurations move the mean Brier by more than 0.05, and both
                  are explained: uniform normalisation destroys the ranking
                  information, and the strictest history filter changes the
                  sample;
                - the leave-one-out band is
                  **{_loo['mean_brier'].min():.3f} – {_loo['mean_brier'].max():.3f}**
                  around the baseline
                  **{_summary.get('baseline', {}).get('mean_brier'):.3f}**;
                - the sign-flip p-value stays at its floor
                  ({_loo['sign_flip_p'].min():.1e}) in every leave-one-out run.

                Historical bid-ask spreads are not in the snapshot and the
                quote fields of settled legs are stale, so liquidity filtering
                uses lifetime volume and price-history depth; a spread filter
                can only be applied to open ladders. That limitation is
                reported rather than hidden.
                """
            ),
            mo.ui.table(
                _main[
                    [
                        "configuration",
                        "months_scored",
                        "months_dropped",
                        "mean_brier",
                        "top_bucket_hits",
                        "mean_prob_on_winner",
                        "brier_difference_vs_climatology",
                        "sign_flip_p",
                    ]
                ],
                selection=None,
            ),
        ]
    )
    return


@app.cell
def _(datasets, mo):
    _tests = datasets.calibration_tests()
    power = pd.DataFrame(_tests["power_table"])
    power["probability"] = power["probability"].map(lambda p: f"{p:.0%} leg")
    power["delta"] = power["delta"].map(lambda d: f"{d:.0%} shift")
    power = power.rename(
        columns={
            "probability": "leg probability",
            "delta": "probability shift",
            "brier_shift": "Brier shift",
            "n_required": "months required",
            "detectable_with_n30": "detectable with 30 months",
        }
    )
    mo.vstack(
        [
            mo.md(
                """
                ## What this sample can detect

                The independent unit is the month, so the sample can rule out
                gross miscalibration but not a small shift concentrated on
                low-probability legs. The claim in the paper must stay inside
                this boundary.
                """
            ),
            mo.ui.table(power, selection=None),
        ]
    )
    return (power,)


@app.cell
def _(datasets, mo, pd):
    panel = datasets.ladder_panel()
    open_overround = datasets.overround_by_event(panel, "mid")
    settled_overround = datasets.overround_by_event(panel, "last_history_price")
    _panel_summary = datasets.panel_summary()
    mo.vstack(
        [
            mo.md(
                f"""
                ## Ladder integrity

                - ladder legs parsed: **{len(panel)}**, unparsed labels:
                  **{len(_panel_summary['unparsed_bracket_labels'])}**
                - partition failures (legs that do not cover the outcome space):
                  **{len(_panel_summary['partition_failures'])}**

                Overround is a cost wedge, not evidence of inconsistent beliefs:
                under neg-risk, no-arbitrage requires the leg probabilities to
                sum to one, and the deviation is the cost of trading the bundle.
                Settled legs report exactly 1.0 by construction, so the
                meaningful number comes from prices observed *before* settlement.
                """
            ),
            mo.md("**Open ladders (mid prices)**"),
            mo.ui.table(open_overround, selection=None),
            mo.md("**Settled ladders (last pre-settlement price)**"),
            mo.ui.table(settled_overround, selection=None),
        ]
    )
    return open_overround, panel, settled_overround

@app.cell
def _(datasets, mo):
    _sc_scores = datasets.storm_count_scores()
    _sc_summary = datasets.panel_summary("storm_count_summary.json")
    _cols = [
        "season",
        "legs",
        "is_partition",
        "winning_label",
        "implied_top_label",
        "implied_prob_on_winner",
        "raw_price_sum",
        "official_noaa_count",
        "official_count_in_winner_bucket",
        "market_brier",
        "climatology_brier",
    ]
    mo.vstack(
        [
            mo.md(
                f"""
                ## Extension: Atlantic season count ladders

                The same estimator applied to a different physical quantity.
                The official NOAA/NHC season count falls inside the bucket the
                market settled on in
                **{_sc_summary['winner_matches_noaa_count']} / {_sc_summary['events']}**
                ladders, and only **{_sc_summary['settled_ladders_scored']}** seasons
                are scorable — enough for a transferability example, far too few
                for inference. A ladder whose legs do not partition the outcome
                space (the 2023 two-leg contract) is reported but not scored.
                """
            ),
            mo.ui.table(_sc_scores[_cols], selection=None),
        ]
    )
    return


@app.cell
def _(datasets, mo):
    price_history = datasets.price_frame(datasets.latest_snapshot("storm_count"))
    mo.vstack(
        [
            mo.md(
                """
                ## Price histories

                One row per leg and observation. Daily granularity only:
                resolved legs have no sub-12-hour series, so an intraday
                analysis would silently drop exactly the settled months the
                calibration relies on (ticket 04).
                """
            ),
            mo.ui.table(price_history.head(200), selection=None),
        ]
    )
    return (price_history,)


if __name__ == "__main__":
    app.run()
