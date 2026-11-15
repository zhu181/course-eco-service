"""The shadow price as a function of a scenario (phase 2, ticket 03).

Decision (ADR 0002, tickets 01-03): the external carbon shadow price is no
longer a constant, but a function of a policy / energy-transition scenario,
``pi(scenario)``. The construction follows the mapping family agreed in the
design review:

* **policy tier + bounding only** - the price level comes from published
  policy tiers (NGFS scenarios, ICAP auction records), never from an
  estimated "oil price causes carbon price" elasticity;
* the oil price level enters as a **scenario index** that selects among the
  policy tiers and, optionally, as a bounded elasticity perturbation.

The correspondence between the oil scenario and the policy tier is an
assumption (A11 in the paper), not an identified relation: the sign of the
oil-ambition link is tested in both directions.

Nothing here changes the phase-1 result: the constant-``pi`` run stays in
``carbon_chain`` and its artefacts are untouched.

Usage::

    python -m course_eco_service.pipeline.scenario_map
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.oil_reference import fetch_cl_monthly

REPO = Path(__file__).resolve().parents[3]

# Policy tiers: published shadow carbon price bands, used as the only
# admissible price levels. Every band carries its source so that the paper
# can cite it. Price vintages differ between sources and are NOT converted
# here; the bands are indicative order-of-magnitude bounds.
POLICY_TIERS: dict[str, dict[str, Any]] = {
    "current_policies": {
        "label": "Current Policies (NGFS)",
        "pi_low_usd_per_tco2": 0.0,
        "pi_high_usd_per_tco2": 28.0,
        "vintage": "US$2010/tCO2",
        "source": "NGFS (2023) Climate Scenarios of the IPCC AR6, Chapter 3: at most 10 US$2010/tCO2 by 2030 and 28 US$2010/tCO2 by 2100.",
    },
    "observed_policy_price": {
        "label": "Observed policy price today (EU ETS auction average)",
        "pi_low_usd_per_tco2": 75.0,
        "pi_high_usd_per_tco2": 90.0,
        "vintage": "USD/tCO2 (2025 auction average, rounded to a USD band around EUR 73.43 at ~1.13 USD/EUR)",
        "source": "ICAP Allowance Price Explorer: EU ETS 2025 auction average price EUR 73.43, secondary market average EUR 74.35.",
    },
    "net_zero_2050": {
        "label": "Net Zero 2050 (NGFS)",
        "pi_low_usd_per_tco2": 100.0,
        "pi_high_usd_per_tco2": 260.0,
        "vintage": "US$2010/tCO2",
        "source": "NGFS (2023) Climate Scenarios of the IPCC AR6, Chapter 3: 100-260 US$2010/tCO2 by 2030 (500-1250 by 2050).",
    },
}

# Baseline correspondence (assumption A11-a): a high oil price raises the
# energy-security burden and weakens policy ambition, so the carbon shadow
# price is lowest in the high-oil scenario and highest in the low-oil one.
# The opposite sign (A11-b) is run as a sensitivity.
BASELINE_TIER_BY_SCENARIO = {
    "low_oil": "net_zero_2050",
    "mid_oil": "observed_policy_price",
    "high_oil": "current_policies",
}
REVERSED_TIER_BY_SCENARIO = {
    "low_oil": "current_policies",
    "mid_oil": "observed_policy_price",
    "high_oil": "net_zero_2050",
}

# Bounded elasticity perturbations (Lutz et al. 2013 oil beta 0.0946;
# Ma et al. 2021 oil->carbon 0.02879; Moulim et al. 2025 long-run 0.5834).
# Used only as bounds, never as a structural transmission.
ELASTICITY_BOUNDS = (0.03, 0.10, 0.58)

SCENARIO_LABELS = {
    "low_oil": "low oil (transition-friendly)",
    "mid_oil": "mid oil",
    "high_oil": "high oil (supply pressure)",
}


def quantile(sorted_values: list[float], q: float) -> float:
    """Linear-interpolation quantile of an already sorted list."""
    if not sorted_values:
        return float("nan")
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = q * (len(sorted_values) - 1)
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def build_oil_scenarios(series: list[tuple[str, float]]) -> dict[str, Any]:
    """Split the monthly CL settlement distribution into three scenarios.

    The scenarios are defined by the terciles of the realised monthly
    distribution, so the thresholds are reproducible from the public series
    and the weights are the empirical frequencies of the historical sample.
    """
    values = sorted(price for _, price in series)
    low_edge = quantile(values, 1 / 3)
    high_edge = quantile(values, 2 / 3)
    counts = {"low_oil": 0, "mid_oil": 0, "high_oil": 0}
    for _, price in series:
        if price <= low_edge:
            counts["low_oil"] += 1
        elif price <= high_edge:
            counts["mid_oil"] += 1
        else:
            counts["high_oil"] += 1
    total = sum(counts.values())
    weights = {name: count / total for name, count in counts.items()}
    return {
        "definition": "terciles of the realised monthly EIA RCLC1 front-month settlement distribution",
        "sample": {
            "first_month": series[0][0],
            "last_month": series[-1][0],
            "n_months": len(series),
            "mean_usd_per_bbl": round(sum(values) / len(values), 2),
            "min_usd_per_bbl": round(values[0], 2),
            "max_usd_per_bbl": round(values[-1], 2),
        },
        "thresholds_usd_per_bbl": {
            "low_oil_max": round(low_edge, 2),
            "mid_oil_max": round(high_edge, 2),
        },
        "weights": {name: round(weight, 4) for name, weight in weights.items()},
        "counts": counts,
    }


def scenario_price_map(
    oil: dict[str, Any],
    tier_by_scenario: dict[str, str] | None = None,
    elasticity: float | None = None,
) -> list[dict[str, Any]]:
    """Map oil scenarios to shadow-price bands.

    ``elasticity`` applies a bounded perturbation ``pi * (1 + beta * z)``
    where ``z`` is the standardised scenario index; it is a bound, not an
    estimated transmission.
    """
    tier_by_scenario = tier_by_scenario or BASELINE_TIER_BY_SCENARIO
    thresholds = oil["thresholds_usd_per_bbl"]
    means = {
        "low_oil": thresholds["low_oil_max"] / 2,
        "mid_oil": (thresholds["low_oil_max"] + thresholds["mid_oil_max"]) / 2,
        "high_oil": thresholds["mid_oil_max"] * 1.25,
    }
    values = [means[name] for name in ("low_oil", "mid_oil", "high_oil")]
    mean_value = sum(values) / len(values)
    sd = (sum((value - mean_value) ** 2 for value in values) / len(values)) ** 0.5 or 1.0
    rows: list[dict[str, Any]] = []
    for name in ("low_oil", "mid_oil", "high_oil"):
        tier = tier_by_scenario[name]
        band = POLICY_TIERS[tier]
        z = (means[name] - mean_value) / sd
        low = band["pi_low_usd_per_tco2"]
        high = band["pi_high_usd_per_tco2"]
        if elasticity:
            factor_low = 1 + elasticity * z
            factor_high = 1 + elasticity * z
            low = max(0.0, low * factor_low)
            high = max(0.0, high * factor_high)
        rows.append(
            {
                "scenario": name,
                "label": SCENARIO_LABELS[name],
                "weight": oil["weights"][name],
                "policy_tier": tier,
                "policy_tier_label": band["label"],
                "pi_low_usd_per_tco2": round(low, 2),
                "pi_high_usd_per_tco2": round(high, 2),
                "pi_mid_usd_per_tco2": round((low + high) / 2, 2),
                "price_vintage": band["vintage"],
                "source": band["source"],
                "scenario_index_z": round(z, 4),
            }
        )
    return rows


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Scenario-weighted price statistics."""
    weights = [row["weight"] for row in rows]
    low = sum(w * row["pi_low_usd_per_tco2"] for w, row in zip(weights, rows))
    high = sum(w * row["pi_high_usd_per_tco2"] for w, row in zip(weights, rows))
    mid = sum(w * row["pi_mid_usd_per_tco2"] for w, row in zip(weights, rows))
    variance = sum(
        w * (row["pi_mid_usd_per_tco2"] - mid) ** 2 for w, row in zip(weights, rows)
    )
    return {
        "expected_pi_usd_per_tco2": round(mid, 2),
        "expected_pi_band_usd_per_tco2": [round(low, 2), round(high, 2)],
        "scenario_dispersion_sd_usd_per_tco2": round(variance**0.5, 2),
    }


def window_stability(
    series: list[tuple[str, float]],
    windows: list[tuple[int, int]],
    tier_by_scenario: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Recompute the scenarios and E[pi] on sub-windows of the oil series.

    The free first-party series (EIA RCLC1) stops at 2024-04, so the
    scenario weights are historical frequencies rather than a forecast. This
    checks how much the cut-offs and the weights move when the sample window
    changes, which bounds how much of E[pi] is an artefact of the window.
    """
    results: list[dict[str, Any]] = []
    for start_year, end_year in windows:
        subset = [
            (month, price)
            for month, price in series
            if start_year <= int(month[:4]) <= end_year
        ]
        if len(subset) < 36:
            continue
        oil = build_oil_scenarios(subset)
        rows = scenario_price_map(oil, tier_by_scenario=tier_by_scenario)
        summary = summarise(rows)
        variants = {"baseline": summary["expected_pi_usd_per_tco2"]}
        reversed_rows = scenario_price_map(
            oil, tier_by_scenario=REVERSED_TIER_BY_SCENARIO
        )
        variants["reversed_sign"] = summarise(reversed_rows)["expected_pi_usd_per_tco2"]
        for elasticity in ELASTICITY_BOUNDS:
            elastic_rows = scenario_price_map(oil, elasticity=elasticity)
            variants[f"elasticity_{elasticity:g}"] = summarise(elastic_rows)[
                "expected_pi_usd_per_tco2"
            ]
        results.append(
            {
                "window": f"{start_year}-{end_year}",
                "n_months": len(subset),
                "thresholds_usd_per_bbl": oil["thresholds_usd_per_bbl"],
                "weights": oil["weights"],
                "expected_pi_usd_per_tco2": summary["expected_pi_usd_per_tco2"],
                "expected_pi_band_usd_per_tco2": summary["expected_pi_band_usd_per_tco2"],
                "variant_expected_pi_usd_per_tco2": variants,
            }
        )
    return results


def write_table(rows: list[dict[str, Any]], out_dir: Path) -> None:
    """Write the scenario price map as CSV and Markdown."""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "table4_scenario_price.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "scenario",
                "label",
                "weight",
                "policy_tier",
                "pi_low_usd_per_tco2",
                "pi_high_usd_per_tco2",
                "pi_mid_usd_per_tco2",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in writer.fieldnames})
    md_path = out_dir / "table4_scenario_price.md"
    lines = [
        "| scenario | weight | policy tier | pi low (USD/tCO2) | pi high (USD/tCO2) | pi mid (USD/tCO2) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            "| {scenario} | {weight:.3f} | {policy_tier} | {pi_low_usd_per_tco2:.0f} | "
            "{pi_high_usd_per_tco2:.0f} | {pi_mid_usd_per_tco2:.0f} |".format(**row)
        )
    lines.append("")
    lines.append("Note: pi bands are external policy tiers (NGFS, ICAP), not market prices;")
    lines.append("price vintages differ between sources and are not converted.")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/processed", type=Path)
    parser.add_argument("--tables", default="tables", type=Path)
    args = parser.parse_args()

    series = fetch_cl_monthly()
    oil = build_oil_scenarios(series)
    baseline = scenario_price_map(oil)
    reversed_map = scenario_price_map(oil, tier_by_scenario=REVERSED_TIER_BY_SCENARIO)
    variants = {
        "baseline": {"rows": baseline, "summary": summarise(baseline)},
        "reversed_sign": {"rows": reversed_map, "summary": summarise(reversed_map)},
    }
    for elasticity in ELASTICITY_BOUNDS:
        rows = scenario_price_map(oil, elasticity=elasticity)
        variants[f"elasticity_{elasticity:g}"] = {"rows": rows, "summary": summarise(rows)}

    payload = {
        "oil_reference": oil,
        "policy_tiers": POLICY_TIERS,
        "assumption": {
            "id": "A11",
            "statement": (
                "The oil price level indexes policy ambition: the higher the oil "
                "price scenario, the lower the shadow carbon price band. The "
                "correspondence is an assumption, not an identified relation; the "
                "opposite sign is reported as a sensitivity."
            ),
            "sign_sensitivity": "reversed_sign",
        },
        "variants": variants,
        "window_stability": window_stability(
            series,
            [(1983, 1994), (1994, 2004), (2004, 2014), (2014, 2024)],
        ),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "scenario_price_map.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    write_table(baseline, args.tables)
    print(json.dumps(variants["baseline"]["summary"], ensure_ascii=False, indent=1))
    print(json.dumps(oil["weights"], ensure_ascii=False))
    for name, variant in variants.items():
        print(f"{name}: E[pi]={variant['summary']['expected_pi_usd_per_tco2']} USD/tCO2")


if __name__ == "__main__":
    main()
