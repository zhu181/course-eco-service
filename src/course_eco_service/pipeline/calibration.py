"""Statistical tests for the calibration study (ticket 05).

PROTOTYPE. Implements the pre-registered inference plan:

  * paired sign-flip permutation test on the per-month score difference
    (market minus climatology); the month is the independent unit;
  * block bootstrap confidence interval over months;
  * a power table for the multiclass Brier shift, so the paper can state what
    the sample can and cannot detect.

Usage::

    python -m course_eco_service.pipeline.calibration
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from pathlib import Path
from typing import Any


def sign_flip_test(differences: list[float], permutations: int = 20000, seed: int = 20261113) -> dict[str, Any]:
    """Two-sided paired sign-flip permutation test on the mean difference."""
    if not differences:
        return {"n": 0, "mean": None, "p_value": None}
    rng = random.Random(seed)
    observed = sum(differences) / len(differences)
    count = 0
    for _ in range(permutations):
        total = 0.0
        for value in differences:
            total += value if rng.random() < 0.5 else -value
        if abs(total / len(differences)) >= abs(observed) - 1e-15:
            count += 1
    return {
        "n": len(differences),
        "mean_difference": observed,
        "p_value": (count + 1) / (permutations + 1),
        "permutations": permutations,
    }


def block_bootstrap_ci(
    differences: list[float], block_size: int = 3, draws: int = 10000, seed: int = 20261113
) -> dict[str, Any]:
    """Moving-block bootstrap CI of the mean difference."""
    if len(differences) < 2:
        return {"ci_low": None, "ci_high": None}
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(draws):
        sample: list[float] = []
        while len(sample) < len(differences):
            start = rng.randrange(0, max(1, len(differences) - block_size + 1))
            sample.extend(differences[start : start + block_size])
        sample = sample[: len(differences)]
        means.append(sum(sample) / len(sample))
    means.sort()
    low = means[int(0.025 * (draws - 1))]
    high = means[int(0.975 * (draws - 1))]
    return {"ci_low": low, "ci_high": high, "block_size": block_size, "draws": draws}


def brier_shift_table(
    probabilities: list[float],
    deltas: list[float],
    sigma: float,
) -> list[dict[str, Any]]:
    """Months needed to detect a probability shift of ``delta``.

    The shift of the multiclass Brier score caused by moving a leg of
    probability ``p`` by ``delta`` is ``dBS = 2 p delta + delta^2``. The
    required sample size follows from the paired test,

        N = (z_{alpha/2} + z_{beta})^2 * sigma^2 / dBS^2,

    where ``sigma`` is the standard deviation of the per-month paired
    difference between two *informative* forecasters. It is estimated from
    the data (market against the persistence baseline), because the noise
    floor of a comparison against a weak benchmark is far larger and would
    make the table useless.
    """
    table: list[dict[str, Any]] = []
    for p in probabilities:
        for delta in deltas:
            shift = 2 * p * delta + delta**2
            if shift <= 0:
                continue
            n_required = math.ceil((1.96 + 0.84) ** 2 * sigma**2 / shift**2)
            table.append(
                {
                    "probability": p,
                    "delta": delta,
                    "brier_shift": shift,
                    "sigma": sigma,
                    "n_required": n_required,
                    "detectable_with_n30": n_required <= 30,
                }
            )
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", default="data/processed/implied_scores.csv", type=Path)
    parser.add_argument("--out", default="data/processed/calibration_tests.json", type=Path)
    args = parser.parse_args()

    rows = list(csv.DictReader(args.scores.open(encoding="utf-8")))
    scored = [row for row in rows if row.get("market_brier") not in (None, "")]

    brier_diffs = [
        float(row["market_brier"]) - float(row["climatology_brier"]) for row in scored
    ]
    log_diffs = [
        float(row["market_log_score"]) - float(row["climatology_log_score"]) for row in scored
    ]

    # Noise floor of a comparison between two informative forecasters: the
    # standard deviation of the paired per-month Brier difference between
    # the market and the persistence baseline. It is the quantity that
    # determines how many months a miscalibration test needs.
    persistence_path = args.scores.parent / "persistence_scores.csv"
    informative_differences: list[float] = []
    if persistence_path.exists():
        persistence = {
            row["month"]: row
            for row in csv.DictReader(persistence_path.open(encoding="utf-8"))
        }
        for row in scored:
            other = persistence.get(row["month"])
            if other and other.get("persistence_brier"):
                informative_differences.append(
                    float(row["market_brier"]) - float(other["persistence_brier"])
                )
    sigma_informative = (
        (sum((value - sum(informative_differences) / len(informative_differences)) ** 2
             for value in informative_differences)
         / (len(informative_differences) - 1)) ** 0.5
        if len(informative_differences) > 1
        else 1.0
    )

    results = {
        "months_scored": len(scored),
        "mean_market_brier": sum(float(row["market_brier"]) for row in scored) / len(scored),
        "mean_climatology_brier": sum(float(row["climatology_brier"]) for row in scored) / len(scored),
        "brier_market_vs_climatology": {
            **sign_flip_test(brier_diffs),
            **block_bootstrap_ci(brier_diffs),
        },
        "log_score_market_vs_climatology": {
            **sign_flip_test(log_diffs),
            **block_bootstrap_ci(log_diffs),
        },
        "top_bucket_accuracy": {
            "hits": sum(
                1
                for row in scored
                if row["implied_top_bucket"] == row["realised_bucket_settled"]
            ),
            "n": len(scored),
        },
        "mean_probability_on_realised_bucket": sum(
            float(row["implied_prob_on_realised"])
            for row in scored
            if row.get("implied_prob_on_realised")
        )
        / len(scored),
        "noise_floor": {
            "sigma_market_vs_persistence": round(sigma_informative, 4),
            "sigma_market_vs_climatology": round(
                (sum((value - sum(brier_diffs) / len(brier_diffs)) ** 2 for value in brier_diffs)
                 / (len(brier_diffs) - 1)) ** 0.5,
                4,
            ),
            "note": (
                "The power table uses the market-versus-persistence standard "
                "deviation, which is the noise floor for comparing two "
                "informative forecasters."
            ),
        },
        "vintage_conflict_months": sum(1 for row in rows if row.get("vintage_conflict") == "True"),
        "current_value_outside_ladder_months": sum(
            1 for row in rows if row.get("current_value_outside_ladder") == "True"
        ),
        "power_table": brier_shift_table(
            [0.5, 0.25, 0.1, 0.02], [0.05, 0.1], sigma_informative
        ),
        "minimum_detectable_shift_at_n30": {
            "brier_shift": round(
                (1.96 + 0.84) * sigma_informative / math.sqrt(len(scored)), 4
            )
            if scored
            else None,
            "equivalent_probability_shift_on_main_bucket": (
                round(
                    -0.5
                    + math.sqrt(
                        0.25
                        + (1.96 + 0.84) * sigma_informative / math.sqrt(max(len(scored), 1))
                    ),
                    4,
                )
                if scored
                else None
            ),
            "note": (
                "Smallest systematic probability shift on a bucket with "
                "probability 0.5 that 30 months can detect, given the "
                "observed noise between two informative forecasters."
            ),
        },
        "notes": [
            "The month is the independent unit (n = months), not the leg.",
            "Sign-flip permutation test on paired per-month differences; block bootstrap CI over months.",
            "Power table: N = (1.96+0.84)^2 sigma^2 / dBS^2 with dBS = 2 p delta + delta^2.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    print(
        json.dumps(
            {
                "months_scored": results["months_scored"],
                "brier_test": results["brier_market_vs_climatology"],
                "top_bucket_accuracy": results["top_bucket_accuracy"],
            },
            ensure_ascii=False,
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
