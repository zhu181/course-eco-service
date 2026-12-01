"""One-command reproduction of the paper artefacts.

The paper's appendix C lists the pipeline commands. This module chains
them into a single entry point that

* resolves the frozen snapshot (the one recorded in the committed panel
  summary by default, overridable),
* replays every offline stage in order (panel -> implied -> persistence ->
  calibration -> sensitivity -> value chain -> second-phase scenario map and
  dual-channel decomposition -> third-phase market-channel threshold ->
  figures and tables),
* prints the produced artefacts and the headline numbers, read back from the
  ``data/processed/*_summary.json`` artefacts so that the console output
  cannot drift away from the numbers the paper quotes.

``--with-exports`` additionally regenerates the LaTeX manuscript and the
reveal.js slide deck; both are derived from ``paper/draft.md`` and need no
network.

Network stages are optional and off by default:

* ``--with-collect`` re-fetches the Polymarket snapshots (needs
  ``gamma-api.polymarket.com``; the CLOB price-history download is off by
  default because this project does not use the CLOB API),
* ``--with-c3s`` re-runs the Copernicus C3S arm (needs CDS credentials in
  ``~/.cdsapirc``; the derived artefacts are committed, so the replay does
  not need it),
* ``--with-storm`` replays the Atlantic hurricane season extension case.

* ``--with-truth-sources`` rebuilds the three family side tables (truth and
  climatology) inside the package from the primary sources (ACIS, Met
  Office, USGS, IEM, Open-Meteo) before the family stages run -- needs the
  network unless the truth cache (``.cache/truth_sources/``, seeded from
  ``research/raw``) already answers every request.  The default path stays
  fully offline: it consumes the frozen research CSVs as before.

The GISTEMP table is cached under ``data/reference/GLB.Ts+dSST.txt``, so a
replay needs no network at all.

Usage::

    python -m course_eco_service.reproduce
    python -m course_eco_service.reproduce --snapshot data/raw/20261113T100627Z
    python -m course_eco_service.reproduce --with-storm
    python -m course_eco_service.reproduce --with-truth-sources \
        --with-precip-family --with-earthquake-family --with-temp-daily-family
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROCESSED = REPO / "data" / "processed"
FIGURES = REPO / "figures"
TABLES = REPO / "tables"


def run_step(label: str, args: list[str]) -> None:
    """Run one pipeline stage as a subprocess and report its timing."""
    started = time.time()
    print(f"[reproduce] {label}: {' '.join(args)}", flush=True)
    result = subprocess.run(
        [sys.executable, "-m", *args],
        cwd=REPO,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"[reproduce] stage failed: {label} (exit {result.returncode})")
    print(f"[reproduce] {label} done in {time.time() - started:.1f}s", flush=True)


def resolve_snapshot(snapshot: str | None, family: str = "temperature") -> Path:
    """Resolve the snapshot directory to replay.

    With no argument the replay uses the snapshot recorded in the committed
    ``data/processed/panel_summary.json`` (the frozen analysis snapshot), not
    the newest snapshot on disk: newer refresh snapshots exist, but the
    published artefacts were produced from the frozen one and must stay
    reproducible byte for byte.
    """
    if snapshot:
        path = Path(snapshot)
        if not path.is_absolute():
            path = REPO / path
        if not path.exists():
            raise SystemExit(f"[reproduce] snapshot not found: {path}")
        return path

    summary = PROCESSED / "panel_summary.json"
    if summary.exists():
        recorded = json.loads(summary.read_text(encoding="utf-8")).get("snapshot")
        if recorded:
            candidate = Path(recorded.replace("\\", "/"))
            if not candidate.is_absolute():
                candidate = REPO / candidate
            if candidate.exists():
                return candidate

    sys.path.insert(0, str(REPO / "src"))
    from course_eco_service.analysis.datasets import latest_snapshot  # noqa: PLC0415

    return latest_snapshot(family)


def resolve_family_snapshot(family: str) -> Path:
    """The newest snapshot of a family other than the frozen temperature one.

    The temperature case replays the snapshot recorded in
    ``data/processed/panel_summary.json`` so the published numbers stay
    byte-for-byte reproducible.  The families added later have no published
    artefacts yet, so they replay their newest snapshot on disk.
    """
    sys.path.insert(0, str(REPO / "src"))
    from course_eco_service.analysis.datasets import latest_snapshot  # noqa: PLC0415

    return latest_snapshot(family)


def as_repo_path(path: Path) -> str:
    """Path relative to the repository root, so artefacts stay machine-independent."""
    try:
        return path.resolve().relative_to(REPO).as_posix()
    except ValueError:
        return str(path)


def read_json(name: str) -> dict:
    path = PROCESSED / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def print_headlines() -> None:
    """Print the headline numbers, read back from the committed artefacts."""
    calibration = read_json("calibration_tests.json")
    persistence = read_json("persistence_summary.json")
    chain = read_json("carbon_chain_summary.json")
    sensitivity = read_json("sensitivity_summary.json")
    scenarios = read_json("carbon_chain_scenarios_summary.json")
    threshold = read_json("threshold_summary.json")

    print("\n[reproduce] headline numbers")
    print(f"  months scored                : {calibration.get('months_scored')}")
    print(f"  mean Brier, market           : {calibration.get('mean_market_brier')}")
    print(f"  mean Brier, climatology      : {calibration.get('mean_climatology_brier')}")
    print(f"  mean probability on realised  : {calibration.get('mean_probability_on_realised_bucket')}")
    print(f"  top-bucket hits               : {calibration.get('top_bucket_accuracy', {}).get('hits')}")
    if persistence:
        print(f"  persistence arm, paired p     : {persistence.get('sign_flip_p')}")
    if sensitivity:
        print(f"  sensitivity configurations     : {sensitivity.get('configurations')}")
    if chain:
        shares = chain.get("mean_variance_shares", {})
        print(f"  NPV risk-neutral (mean, USD)  : {chain.get('mean_npv_risk_neutral_usd')}")
        print(f"  NPV no market (mean, USD)     : {chain.get('mean_npv_no_market_usd')}")
        print(f"  months shifted up             : {chain.get('months_where_market_shifts_median_value_up')}")
        print(f"  variance share: market belief : {shares.get('market_belief')}")
        print(f"  variance share: beta          : {shares.get('beta_regression')}")
        print(f"  variance share: carbon price  : {shares.get('carbon_price')}")
    if scenarios:
        price = scenarios.get("scenario_price_summary", {})
        dual = scenarios.get("mean_variance_shares", {})
        print("  -- second phase: scenario-dependent shadow price")
        print(f"  E[shadow price] (USD/tCO2)    : {price.get('expected_pi_usd_per_tco2')}")
        print(f"  shadow price band (USD/tCO2)  : {price.get('expected_pi_band_usd_per_tco2')}")
        print(f"  NPV, scenario price (USD)     : {scenarios.get('mean_npv_scenario_pi_usd')}")
        print(f"  NPV, phase-1 constant price   : {scenarios.get('mean_npv_phase1_constant_pi_usd')}")
        print(f"  level ratio (phase2/phase1)   : {scenarios.get('mean_npv_ratio_scenario_over_phase1')}")
        print(f"  market / no-market ratio       : {scenarios.get('mean_npv_market_over_no_market')}")
        print(f"  variance share: physical ch.  : {dual.get('physical_channel_market_belief')}")
        print(f"  variance share: price ch.     : {dual.get('price_channel_shadow_price')}")
    if threshold:
        ceiling = threshold.get("structural_ceiling", {})
        print("  -- third phase: market-channel threshold")
        print(f"  market-channel ceiling (share) : {ceiling.get('max_mean_share_physical')}")
        print(f"  ceiling at Dirichlet c         : {ceiling.get('at_dirichlet_concentration')}")
        print(f"  sigma* (mispricing, degC)      : {threshold.get('knob_mispricing_sigma', {}).get('sigma_star_mean_share')}")
        print(f"  f* (pi dispersion)             : {threshold.get('knob_pi_dispersion', {}).get('f_star_mean_share')}")
    scenario_map = read_json("scenario_price_map.json")
    stability = (scenario_map or {}).get("window_stability") or []
    if stability:
        values = [entry["expected_pi_usd_per_tco2"] for entry in stability]
        print("  oil-window stability of E[pi] : "
              f"{min(values)} - {max(values)} USD/tCO2 over {len(stability)} decade windows")
    print()


def print_artefacts() -> None:
    """List the produced artefacts."""
    print("[reproduce] artefacts")
    for label, directory, patterns in (
        ("figures", FIGURES, ("*.png",)),
        ("tables", TABLES, ("*.csv", "*.md")),
        ("processed", PROCESSED, ("*.csv", "*.json")),
    ):
        for pattern in patterns:
            for path in sorted(directory.glob(pattern)):
                print(f"  {label:>10}: {path.relative_to(REPO).as_posix()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot",
        default=None,
        help="snapshot directory to replay (default: latest temperature snapshot)",
    )
    parser.add_argument(
        "--with-collect",
        action="store_true",
        help="re-fetch the Polymarket snapshots first (network)",
    )
    parser.add_argument(
        "--with-c3s",
        action="store_true",
        help="re-run the Copernicus C3S arm (network and CDS credentials)",
    )
    parser.add_argument(
        "--with-storm",
        action="store_true",
        help="replay the Atlantic hurricane season extension case",
    )
    parser.add_argument(
        "--with-precip-family",
        action="store_true",
        help="replay the monthly city precipitation family (needs a snapshot of that family)",
    )
    parser.add_argument(
        "--with-earthquake-family",
        action="store_true",
        help="replay the weekly earthquake count family (needs a snapshot of that family)",
    )
    parser.add_argument(
        "--with-temp-daily-family",
        action="store_true",
        help="replay the city daily high-temperature family (needs a snapshot of that family; off by default)",
    )
    parser.add_argument(
        "--without-phase2",
        action="store_true",
        help="skip the second-phase stages (scenario map and dual-channel decomposition)",
    )
    parser.add_argument(
        "--without-phase3",
        action="store_true",
        help="skip the third-phase stage (market-channel threshold)",
    )
    parser.add_argument(
        "--with-truth-sources",
        action="store_true",
        help="rebuild the family truth/climatology tables in-package from the "
        "primary sources (network; cached under .cache/truth_sources)",
    )
    parser.add_argument(
        "--truth-cache-dir",
        type=Path,
        default=None,
        help="truth-source cache directory (default .cache/truth_sources)",
    )
    parser.add_argument(
        "--truth-seed-dir",
        type=Path,
        default=None,
        help="directory with research-side caches to seed from (default research/raw)",
    )
    parser.add_argument(
        "--with-exports",
        action="store_true",
        help="also regenerate the LaTeX manuscript and the reveal.js slides (offline)",
    )
    args = parser.parse_args()

    truth_tables: dict[str, tuple[str, str]] = {}
    if args.with_truth_sources:
        from course_eco_service.pipeline.truth_sources import default_cache_dir

        cache_dir = args.truth_cache_dir or default_cache_dir()
        seed_dir = args.truth_seed_dir or (REPO / "research" / "raw")
        # Under .cache (git-ignored): the tables are regenerable side
        # artefacts, and scripts/regress.py treats anything unexpected under
        # data/processed as an unpinned new artefact.
        truth_out_dir = default_cache_dir() / "tables"
        truth_jobs: list[tuple[str, str]] = []
        if args.with_precip_family:
            truth_jobs.append(("precip", "precip_city_monthly"))
        if args.with_earthquake_family:
            truth_jobs.append(("earthquake", "earthquake_weekly"))
        if args.with_temp_daily_family:
            truth_jobs.append(("temp_daily", "temp_daily_high"))
        if not truth_jobs:
            truth_jobs = [
                ("precip", "precip_city_monthly"),
                ("earthquake", "earthquake_weekly"),
                ("temp_daily", "temp_daily_high"),
            ]
        for family, family_name in truth_jobs:
            family_snapshot = resolve_family_snapshot(family_name)
            truth_out = truth_out_dir / f"{family}_truth_table.csv"
            climatology_out = truth_out_dir / f"{family}_climatology_table.csv"
            run_step(
                f"truth sources: {family}",
                [
                    "course_eco_service.pipeline.truth_sources",
                    "--family", family,
                    "--snapshot", as_repo_path(family_snapshot),
                    "--cache-dir", as_repo_path(cache_dir),
                    "--seed-dir", as_repo_path(seed_dir),
                    "--truth-out", as_repo_path(truth_out),
                    "--climatology-out", as_repo_path(climatology_out),
                ],
            )
            truth_tables[family] = (
                as_repo_path(truth_out),
                as_repo_path(climatology_out),
            )

    snapshot = resolve_snapshot(args.snapshot)
    snapshot_arg = as_repo_path(snapshot)
    print(f"[reproduce] snapshot: {snapshot_arg}")

    if args.with_collect:
        run_step("collect temperature", ["course_eco_service.pipeline.collect", "--family", "temperature"])
        run_step("collect storm_count", ["course_eco_service.pipeline.collect", "--family", "storm_count"])

    if args.with_precip_family:
        precip_snapshot = resolve_family_snapshot("precip_city_monthly")
        step_args = [
            "course_eco_service.pipeline.precip_family",
            "--snapshot", as_repo_path(precip_snapshot),
        ]
        if "precip" in truth_tables:
            step_args += ["--truth", truth_tables["precip"][0],
                          "--climatology", truth_tables["precip"][1]]
        run_step("monthly city precipitation family", step_args)

    if args.with_earthquake_family:
        earthquake_snapshot = resolve_family_snapshot("earthquake_weekly")
        step_args = [
            "course_eco_service.pipeline.earthquake_family",
            "--snapshot", as_repo_path(earthquake_snapshot),
        ]
        if "earthquake" in truth_tables:
            step_args += ["--truth", truth_tables["earthquake"][0],
                          "--climatology", truth_tables["earthquake"][1]]
        run_step("weekly earthquake count family", step_args)

    if args.with_temp_daily_family:
        temp_daily_snapshot = resolve_family_snapshot("temp_daily_high")
        if "temp_daily" in truth_tables:
            truth_csv, climatology_csv = truth_tables["temp_daily"]
        else:
            truth_csv = "research/raw/heat_daily_family/truth_table.csv"
            climatology_csv = "research/raw/heat_daily_family/climatology_table.csv"
        run_step(
            "city daily high-temperature family",
            [
                "course_eco_service.pipeline.temp_daily_family",
                "--snapshot", as_repo_path(temp_daily_snapshot),
                "--reading", "day_open", "--reading", "end_date",
                "--truth", truth_csv,
                "--climatology", climatology_csv,
            ],
        )

    run_step(
        "panel",
        [
            "course_eco_service.pipeline.panel",
            "--snapshot", snapshot_arg,
            "--out-name", "ladder_panel.csv",
        ],
    )
    run_step(
        "implied distribution",
        [
            "course_eco_service.pipeline.implied",
            "--snapshot", snapshot_arg,
        ],
    )
    run_step(
        "persistence baseline",
        [
            "course_eco_service.pipeline.persistence",
            "--snapshot", snapshot_arg,
        ],
    )
    if args.with_c3s:
        run_step(
            "C3S seasonal forecast",
            [
                "course_eco_service.pipeline.c3s_reference",
                "--snapshot", snapshot_arg,
                "--stage", "forecast",
            ],
        )
    run_step("calibration tests", ["course_eco_service.pipeline.calibration"])
    run_step(
        "sensitivity matrix",
        [
            "course_eco_service.pipeline.sensitivity",
            "--snapshot", snapshot_arg,
        ],
    )
    run_step(
        "value chain",
        [
            "course_eco_service.pipeline.carbon_chain",
            "--snapshot", snapshot_arg,
        ],
    )
    if not args.without_phase2:
        run_step("oil reference (EIA RCLC1 monthly)", ["course_eco_service.pipeline.oil_reference"])
        run_step("scenario price map", ["course_eco_service.pipeline.scenario_map"])
        run_step(
            "scenario value chain (dual channel)",
            [
                "course_eco_service.pipeline.carbon_chain_scenarios",
                "--snapshot", snapshot_arg,
            ],
        )
        run_step(
            "phase-2 sensitivity table",
            [
                "course_eco_service.pipeline.phase2_sensitivity",
                "--snapshot", snapshot_arg,
            ],
        )
    if not args.without_phase3:
        run_step(
            "phase-3 market-channel threshold",
            [
                "course_eco_service.pipeline.threshold",
                "--snapshot", snapshot_arg,
            ],
        )
    if args.with_storm:
        storm_snapshot = resolve_snapshot(None, "storm_count")
        run_step(
            "storm panel",
            [
                "course_eco_service.pipeline.panel",
                "--snapshot", as_repo_path(storm_snapshot),
                "--out-name", "storm_count_panel.csv",
            ],
        )
        run_step(
            "storm implied distribution",
            [
                "course_eco_service.pipeline.implied_counts",
                "--snapshot", as_repo_path(storm_snapshot),
            ],
        )
    run_step("figures and tables", ["course_eco_service.pipeline.exports"])
    if args.with_exports:
        run_step("LaTeX manuscript", ["course_eco_service.export.latex"])
        run_step("reveal.js slides", ["course_eco_service.export.slides"])
        run_step(
            "typesetting check",
            ["course_eco_service.export.check", "--out", "paper/submission-check.md"],
        )

    print_headlines()
    print_artefacts()
    print("[reproduce] done")


if __name__ == "__main__":
    main()
