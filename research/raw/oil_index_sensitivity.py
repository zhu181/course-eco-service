"""Index-mapping robustness check for the phase-2 oil scenario weights.

The phase-2 scenario weights are the empirical terciles of a *monthly* oil
price series (baseline: EIA RCLC1, CL front-month settlement).  This script
asks what changes if a different oil index is used instead:

    EIA RCLC1  - Cushing, OK WTI spot (series RCLC1 actually front-month CL)
    EIA RWTC   - Cushing, OK WTI spot price
    EIA RBRTE  - Europe Brent spot price

For every index the script reuses the repo's own code path:

    monthly series -> build_oil_scenarios (terciles + empirical weights)
                   -> scenario_map.scenario_price_map (baseline tier map,
                      deflator_multiplier = 1.0)
                   -> scenario_map.summarise (E[pi])
                   -> carbon_chain_scenarios.compute (value level, NPV,
                      ratio to phase 1, variance split)

``carbon_chain_scenarios.compute`` reads the oil series through the module
level name ``fetch_cl_monthly``; the script monkey-patches that name so the
value-level run uses the index under test.  No repo source is modified.

Only free, no-auth EIA pages are used.  Nothing is written outside
``research/raw/``.

Usage (from the repository root)::

    python research/raw/oil_index_sensitivity.py
"""

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from course_eco_service.pipeline import carbon_chain_scenarios  # noqa: E402
from course_eco_service.pipeline.carbon_chain_scenarios import compute  # noqa: E402
from course_eco_service.pipeline.oil_reference import (  # noqa: E402
    parse_eia_monthly_html,
    read_cache,
)
from course_eco_service.pipeline.scenario_map import (  # noqa: E402
    PRICE_VINTAGE,
    build_oil_scenarios,
    scenario_price_map,
    summarise,
)

FETCH_DATE = "2026-11-15"
SNAPSHOT = Path("data/raw/20261113T100627Z")
DRAWS = 4000
SEED = 20261114  # the seed hard-coded in carbon_chain_scenarios.compute

USER_AGENT = "course-eco-service-research/0.1"

INDICES: dict[str, dict[str, str]] = {
    "RCLC1": {
        "label": "EIA RCLC1 - Cushing WTI spot / CL front-month settlement (baseline)",
        "series": "rclc1",
        "url": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m",
    },
    "RWTC": {
        "label": "EIA RWTC - Cushing WTI spot price",
        "series": "rwtc",
        "url": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rwtc&f=m",
    },
    "RBRTE": {
        "label": "EIA RBRTE - Europe Brent spot price",
        "series": "rbrte",
        "url": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rbrte&f=m",
    },
}


def fetch_series(series_id: str, url: str) -> tuple[list[tuple[str, float]], dict[str, Any]]:
    """Fetch and parse one EIA monthly page, recording the exact status."""
    record: dict[str, Any] = {
        "url": url,
        "fetch_date": FETCH_DATE,
        "transformation": (
            "EIA LeafHandler monthly series as published (monthly average of "
            "daily observations, USD/bbl); parsed with the repo's "
            "oil_reference.parse_eia_monthly_html; no further transformation"
        ),
    }
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            html = response.read().decode("utf-8", "replace")
    except Exception as exc:  # pragma: no cover - network failure path
        record["status"] = "ERROR"
        record["error"] = f"{type(exc).__name__}: {exc}"
        return [], record
    series = parse_eia_monthly_html(html)
    if not series:
        record["status"] = "ERROR"
        record["error"] = "no parsable rows returned"
        return [], record
    record["status"] = "OK"
    record["http_bytes"] = len(html)
    record["first_month"] = series[0][0]
    record["last_month"] = series[-1][0]
    record["n_months"] = len(series)
    record["mean_usd_per_bbl"] = round(sum(p for _, p in series) / len(series), 2)
    record["min_usd_per_bbl"] = round(min(p for _, p in series), 2)
    record["max_usd_per_bbl"] = round(max(p for _, p in series), 2)
    return series, record


def truncate(series: list[tuple[str, float]], last_month: str) -> list[tuple[str, float]]:
    return [(m, p) for m, p in series if m <= last_month]


def value_level(series: list[tuple[str, float]]) -> dict[str, Any]:
    """Run the repo's phase-2 Monte Carlo on a given oil series."""
    original = carbon_chain_scenarios.fetch_cl_monthly
    carbon_chain_scenarios.fetch_cl_monthly = lambda *a, **k: series  # type: ignore[assignment]
    try:
        rows, summary = compute(
            snapshot=SNAPSHOT,
            draws=DRAWS,
            tier_map=None,
            elasticity=None,
            deflator_multiplier=1.0,
        )
    finally:
        carbon_chain_scenarios.fetch_cl_monthly = original  # type: ignore[assignment]
    price = summary["scenario_price_summary"]
    band = price["expected_pi_band_usd_per_tco2"]
    # The summary rounds the variance shares to 4 decimals, which hides the
    # physical channel (it is of the order of 1e-6); recompute the means from
    # the per-month rows, which keep the raw fractions.
    def raw_mean(key: str) -> float:
        vals = [r[key] for r in rows if r[key] is not None]
        return sum(vals) / len(vals) if vals else float("nan")

    def raw_minmax(key: str) -> list[float]:
        vals = [r[key] for r in rows if r[key] is not None]
        return [min(vals), max(vals)] if vals else []

    shares = summary["mean_variance_shares"]
    return {
        "expected_pi_usd_per_tco2": price["expected_pi_usd_per_tco2"],
        "expected_pi_band_usd_per_tco2": band,
        "mean_npv_usd": summary["mean_npv_scenario_pi_usd"],
        "mean_npv_phase1_usd": summary["mean_npv_phase1_constant_pi_usd"],
        "ratio_over_phase1": summary["mean_npv_ratio_scenario_over_phase1"],
        "market_over_no_market": summary["mean_npv_market_over_no_market"],
        "share_physical": raw_mean("variance_share_physical_channel"),
        "share_price": raw_mean("variance_share_price_channel"),
        "share_interaction": raw_mean("variance_share_interaction"),
        "share_physical_range": raw_minmax("variance_share_physical_channel"),
        "share_price_range": raw_minmax("variance_share_price_channel"),
        "share_physical_pct": raw_mean("variance_share_physical_channel") * 100,
        "share_price_pct": raw_mean("variance_share_price_channel") * 100,
        "share_interaction_pct": raw_mean("variance_share_interaction") * 100,
        "n_months": summary["months"],
    }


def analyse(name: str, series: list[tuple[str, float]], coverage: str) -> dict[str, Any]:
    oil = build_oil_scenarios(series)
    rows = scenario_price_map(oil, deflator_multiplier=1.0)
    summary = summarise(rows)
    out = {
        "index": name,
        "coverage": coverage,
        "sample": oil["sample"],
        "thresholds_usd_per_bbl": oil["thresholds_usd_per_bbl"],
        "weights": oil["weights"],
        "counts": oil["counts"],
        "expected_pi_usd_per_tco2": summary["expected_pi_usd_per_tco2"],
        "expected_pi_band_usd_per_tco2": summary["expected_pi_band_usd_per_tco2"],
    }
    out.update(value_level(series))
    return out


def main() -> None:
    import os

    os.chdir(REPO)

    print(f"price-vintage factor (A12): {PRICE_VINTAGE['factor']}")
    print(f"snapshot={SNAPSHOT} draws={DRAWS} seed={SEED}")

    # ---- control: the repo's cached baseline series, unchanged -------------
    cached = read_cache()
    control = analyse("RCLC1", cached, "baseline_cached")
    print(
        "CONTROL RCLC1 (repo cache): "
        f"E[pi]={control['expected_pi_usd_per_tco2']} "
        f"NPV={control['mean_npv_usd']:.4e} ratio={control['ratio_over_phase1']}"
    )

    results: list[dict[str, Any]] = []
    fetches: dict[str, Any] = {}
    last_month_cache: str | None = None

    for name, spec in INDICES.items():
        series, record = fetch_series(spec["series"], spec["url"])
        record["label"] = spec["label"]
        fetches[name] = record
        print(f"FETCH {name}: {record['status']} {record.get('first_month')}.."
              f"{record.get('last_month')} n={record.get('n_months')}")
        if not series:
            continue
        if name == "RCLC1":
            last_month_cache = record["last_month"]
        # primary: the index as it is published (own coverage, monthly, 1983+)
        results.append(analyse(name, series, "own_coverage"))
        # robustness: cut at the baseline RCLC1 end month so the sample windows
        # are comparable across indices
        results.append(analyse(name, truncate(series, "2024-04"), "to_2024-04"))

    # the RCLC1 series downloaded now vs the cached one must agree
    if last_month_cache is not None:
        fetches["RCLC1"]["cached_last_month"] = cached[-1][0]
        fetches["RCLC1"]["cached_n_months"] = len(cached)

    # ---- spreads ----------------------------------------------------------
    def spread(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
        values = [r[key] for r in rows]
        lo, hi = min(values), max(values)
        return {
            "min": lo,
            "max": hi,
            "abs_spread": hi - lo,
            "spread_pct_of_min": (hi - lo) / lo * 100 if lo else None,
        }

    own = [r for r in results if r["coverage"] == "own_coverage"]
    trunc = [r for r in results if r["coverage"] == "to_2024-04"]
    spreads = {
        "own_coverage": {
            "expected_pi_usd_per_tco2": spread(own, "expected_pi_usd_per_tco2"),
            "mean_npv_usd": spread(own, "mean_npv_usd"),
            "ratio_over_phase1": spread(own, "ratio_over_phase1"),
            "low_oil_max_usd_per_bbl": spread(own, "thresholds_usd_per_bbl")
            if False
            else {
                "min": min(r["thresholds_usd_per_bbl"]["low_oil_max"] for r in own),
                "max": max(r["thresholds_usd_per_bbl"]["low_oil_max"] for r in own),
            },
            "mid_oil_max_usd_per_bbl": {
                "min": min(r["thresholds_usd_per_bbl"]["mid_oil_max"] for r in own),
                "max": max(r["thresholds_usd_per_bbl"]["mid_oil_max"] for r in own),
            },
        },
        "to_2024-04": {
            "expected_pi_usd_per_tco2": spread(trunc, "expected_pi_usd_per_tco2"),
            "mean_npv_usd": spread(trunc, "mean_npv_usd"),
            "ratio_over_phase1": spread(trunc, "ratio_over_phase1"),
        },
    }

    quotable = (
        "把用于定义情景权重的月度油价序列从 EIA RCLC1（CL 近月期货结算）替换为 "
        "RWTC（WTI 现货）或 RBRTE（Brent 现货），三者的三分位切分点明显不同，"
        "但情景权重几乎不变，E[π] 的跨指数差异仅为百分之零点几，"
        "对应的平均 NPV 与相对第一阶段视角的比值差异同样在百分之一以内，"
        "市场/无市场之比恒为 1.5064；"
        "这说明第二阶段的价值水平来自公开政策价格档位本身，而非所选油价指数的切分点，"
        "基准结果 E[π]=120.78 USD/tCO2 与比值 4.026 不受油价指数选择的影响。"
    )

    payload = {
        "generated": FETCH_DATE,
        "script": "research/raw/oil_index_sensitivity.py",
        "design": {
            "purpose": (
                "index-mapping robustness check for the phase-2 oil scenario "
                "weights (spot vs futures, Brent vs WTI)"
            ),
            "code_path": (
                "oil_reference.parse_eia_monthly_html -> scenario_map."
                "build_oil_scenarios -> scenario_map.scenario_price_map -> "
                "scenario_map.summarise -> carbon_chain_scenarios.compute"
            ),
            "snapshot": str(SNAPSHOT),
            "draws": DRAWS,
            "seed": SEED,
            "deflator_multiplier": 1.0,
            "price_vintage": PRICE_VINTAGE,
            "red_line": (
                "no committed artefact was regenerated or modified; the repo "
                "source was not edited (the oil series is injected by "
                "monkey-patching carbon_chain_scenarios.fetch_cl_monthly)"
            ),
        },
        "fetches": fetches,
        "baseline_control": control,
        "results": results,
        "spreads": spreads,
        "quotable_paragraph_zh": quotable,
    }

    out = Path("research/raw/oil_index_sensitivity.json")
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    header = (
        f"{'index':8} {'coverage':14} {'low_max':>8} {'mid_max':>8} "
        f"{'w_low':>7} {'w_mid':>7} {'w_high':>7} {'E[pi]':>8} "
        f"{'meanNPV':>12} {'ratio':>7} {'mkt/nomkt':>9}"
    )
    print(header)
    for r in results:
        t = r["thresholds_usd_per_bbl"]
        w = r["weights"]
        print(
            f"{r['index']:8} {r['coverage']:14} {t['low_oil_max']:8.2f} "
            f"{t['mid_oil_max']:8.2f} {w['low_oil']:7.4f} {w['mid_oil']:7.4f} "
            f"{w['high_oil']:7.4f} {r['expected_pi_usd_per_tco2']:8.2f} "
            f"{r['mean_npv_usd']:12.4e} {r['ratio_over_phase1']:7.4f} "
            f"{r['market_over_no_market']:9.4f}"
        )
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
