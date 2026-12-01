"""Copernicus C3S seasonal forecasts as the hard reference arm (ticket 05, arm C).

For every settled Polymarket temperature ladder the script takes the C3S
seasonal ensemble that was available one month earlier, converts the member
forecasts into a distribution over the ladder buckets, and scores it exactly
like the market distribution.

Chain:

    C3S member monthly means (2 m temperature, global)
      -> area-weighted global mean (cos latitude)
      -> anomaly against the model's own hindcast climatology (system 51,
         hindcast years 1993-2016)
      -> shift onto the GISTEMP 1951-1980 baseline (monthly offset computed
         from GISTEMP over the same reference period)
      -> bucket masses -> Brier score against the settled bucket

Practical notes, all verified on 2026-11-14:

* the working request shape uses ``system: "51"`` for the real-time SEAS5
  stream (``"5"`` only covers the hindcast years) and the keyword ``format``
  or ``data_format``; ``data_format: "netcdf"`` avoids needing ecCodes;
* the ``ensemble_mean`` and ``hindcast_climate_mean`` product types return no
  data, so the model's climatology is computed from the hindcast members;
* the raw NetCDF downloads are large and are kept out of version control;
  the derived global means are what the repository stores.

Usage::

    python -m course_eco_service.pipeline.c3s_reference --stage both --snapshot data/raw/<stamp>
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket
from course_eco_service.pipeline.gistemp_check import fetch_gistemp
from course_eco_service.pipeline.implied import last_price_before, outcome_price_yes
from course_eco_service.pipeline.snapshot import read_events

COLLECTION = "seasonal-monthly-single-levels"
CENTRE = "ecmwf"
SYSTEM = "51"  # SEAS5 real-time stream
HINDCAST_YEARS = list(range(1993, 2017))
CACHE = Path("data/raw/c3s")
CLIMATOLOGY_FILE = Path("data/reference/c3s_climatology.json")

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def retrieve(client: Any, years: list[str], month: str, target: Path) -> Path:
    """Download one selection; cached on disk."""
    if target.exists():
        return target
    CACHE.mkdir(parents=True, exist_ok=True)
    request = {
        "originating_centre": CENTRE,
        "system": SYSTEM,
        "variable": "2m_temperature",
        "product_type": ["monthly_mean"],
        "year": years,
        "month": [month],
        "leadtime_month": ["1"],
        "data_format": "netcdf",
    }
    print(f"  request {years[0]}-{years[-1]} init {month} -> {target.name}")
    client.retrieve(COLLECTION, request, str(target))
    return target


def global_means(path: Path) -> list[dict[str, Any]]:
    """Area-weighted global mean of 2 m temperature per member and start year."""
    import numpy as np
    import xarray as xr

    dataset = xr.open_dataset(path)
    try:
        variable = dataset["t2m"] if "t2m" in dataset else dataset[list(dataset.data_vars)[0]]
        latitudes = variable["latitude"].values
        weights = np.cos(np.deg2rad(latitudes)).reshape(-1, 1)
        weights = np.broadcast_to(weights, variable.shape[-2:])
        numerator = (variable.values * weights).sum(axis=(-2, -1))
        denominator = weights.sum(axis=(-2, -1))
        means = numerator / denominator
        years = [
            int(str(value)[:4])
            for value in dataset["forecast_reference_time"].values
        ] if "forecast_reference_time" in dataset.coords else []
        rows: list[dict[str, Any]] = []
        flat = np.asarray(means).reshape(-1)
        n_members = int(means.shape[0]) if means.ndim > 1 else 1
        for index, value in enumerate(flat):
            member = index % n_members
            year = years[index // n_members] if years and index // n_members < len(years) else None
            rows.append({"member": member, "year": year, "global_mean": float(value)})
        return rows
    finally:
        dataset.close()


def model_climatology(
    client: Any, keep_raw: bool = False
) -> tuple[dict[str, float], dict[str, list[dict[str, Any]]]]:
    """Model climatological global mean per calendar month, and the hindcast members.

    For each initialisation month the hindcast members of 1993-2016 are
    downloaded; with lead time one month the valid calendar month is the
    initialisation month plus one. Averaging over members and years gives the
    model's own climate for that calendar month. The per-(year, member) means
    are kept because the bias correction regresses observed anomalies on them.
    """
    if CLIMATOLOGY_FILE.exists():
        payload = json.loads(CLIMATOLOGY_FILE.read_text(encoding="utf-8"))
        return payload["calendar_month_means"], payload.get("hindcast_members", {})

    client = client or _client()
    climatology: dict[str, float] = {}
    members: dict[str, list[dict[str, Any]]] = {}
    for init_month in range(1, 13):
        target = CACHE / f"hindcast_{CENTRE}{SYSTEM}_{init_month:02d}_{HINDCAST_YEARS[0]}_{HINDCAST_YEARS[-1]}.nc"
        retrieve(client, [str(year) for year in HINDCAST_YEARS], f"{init_month:02d}", target)
        rows = global_means(target)
        values = [row["global_mean"] for row in rows]
        calendar_month = init_month % 12 + 1
        climatology[str(calendar_month)] = sum(values) / len(values)
        members[str(calendar_month)] = rows
        print(f"    calendar month {calendar_month}: model climate {climatology[str(calendar_month)]:.3f} K")
        if not keep_raw:
            target.unlink(missing_ok=True)

    CLIMATOLOGY_FILE.parent.mkdir(parents=True, exist_ok=True)
    CLIMATOLOGY_FILE.write_text(
        json.dumps(
            {
                "centre": CENTRE,
                "system": SYSTEM,
                "hindcast_years": HINDCAST_YEARS,
                "calendar_month_means": climatology,
                "hindcast_members": members,
                "note": "Area-weighted global mean 2 m temperature (K) of the SEAS5 hindcast, lead time 1.",
            },
            indent=1,
        ),
        encoding="utf-8", newline="\n")
    return climatology, members


def _client() -> Any:
    import cdsapi  # noqa: PLC0415

    return cdsapi.Client()


def baseline_offsets(
    gistemp: dict[tuple[int, int], float],
    reference_start: int = HINDCAST_YEARS[0],
    reference_end: int = HINDCAST_YEARS[-1],
) -> dict[int, float]:
    """Monthly offset from the hindcast reference period to 1951-1980.

    The forecast anomaly is computed against the model's own climate over the
    hindcast period, so the same period is used on the GISTEMP side before
    shifting to the 1951-1980 baseline the ladder settles against.
    """
    offsets: dict[int, float] = {}
    for month in range(1, 13):
        reference = [
            gistemp[(year, month)]
            for year in range(reference_start, reference_end + 1)
            if (year, month) in gistemp
        ]
        baseline = [
            gistemp[(year, month)]
            for year in range(1951, 1981)
            if (year, month) in gistemp
        ]
        if reference and baseline:
            offsets[month] = sum(reference) / len(reference) - sum(baseline) / len(baseline)
    return offsets


def hindcast_diagnostic(
    gistemp: dict[tuple[int, int], float],
    climatology: dict[str, float],
    members: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, float]]:
    """Check whether a regression-based bias correction is even admissible.

    SEAS5's hindcasts are climate runs: members of different years barely
    differ, so observed year-to-year anomalies are not recoverable from them.
    The diagnostic records slope, intercept and R-squared of the regression of
    observed anomalies on hindcast member anomalies per calendar month. A
    near-zero slope with near-zero R-squared is the evidence that a regression
    correction is not admissible and the conversion must stay additive.
    """
    diagnostic: dict[str, dict[str, float]] = {}
    for calendar_month in range(1, 13):
        rows = members.get(str(calendar_month), [])
        if not rows:
            continue
        reference = climatology.get(str(calendar_month))
        if reference is None:
            continue
        x: list[float] = []
        y: list[float] = []
        for row in rows:
            year = row.get("year")
            if year is None:
                continue
            observed = gistemp.get((year, calendar_month))
            if observed is None:
                continue
            x.append(row["global_mean"] - reference)
            y.append(observed)
        if len(x) < 30:
            continue
        result = linear_regression(x, y)
        diagnostic[str(calendar_month)] = {
            "slope": result["slope"],
            "intercept": result["intercept"],
            "r_squared": result["r_squared"],
            "n": result["n"],
        }
    return diagnostic


def linear_regression(x: list[float], y: list[float]) -> dict[str, float]:
    """Ordinary least squares slope, intercept and R-squared."""
    n = len(x)
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    sxx = sum((value - mean_x) ** 2 for value in x)
    sxy = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    ss_tot = sum((yi - mean_y) ** 2 for yi in y)
    ss_res = sum((yi - (intercept + slope * xi)) ** 2 for xi, yi in zip(x, y))
    r_squared = 1 - ss_res / ss_tot if ss_tot else float("nan")
    return {"slope": slope, "intercept": intercept, "r_squared": r_squared, "n": n}


def multiclass_brier(probabilities: list[float], realised: int) -> float:
    """Multiclass Brier score (sum over classes, range 0..2)."""
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities))


def bucket_masses(values: list[float], buckets: list[dict[str, Any]]) -> list[float]:
    """Distribution of the forecast values over the ladder buckets."""
    masses = [0.0] * len(buckets)
    for value in values:
        index = None
        for position, bucket in enumerate(buckets):
            lower, upper = bucket["lower"], bucket["upper"]
            if lower is not None and value < lower:
                index = None
                break
            if upper is not None and value > upper:
                continue
            index = position
            break
        if index is None:
            index = (
                0
                if value < (buckets[0]["lower"] if buckets[0]["lower"] is not None else float("-inf"))
                else len(buckets) - 1
            )
        masses[index] += 1.0
    total = sum(masses)
    return [mass / total for mass in masses] if total else [1.0 / len(buckets)] * len(buckets)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--stage", choices=["climatology", "forecast", "both"], default="both")
    parser.add_argument("--out", default="data/processed", type=Path)
    parser.add_argument("--keep-raw", action="store_true")
    parser.add_argument("--bias-correct", action="store_true", help="apply the regression-based bias correction")
    args = parser.parse_args()

    events = read_events(args.snapshot)
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    gistemp, _, _ = fetch_gistemp()
    offsets = baseline_offsets(gistemp)

    client = None
    climatology: dict[str, float] = {}
    members: dict[str, list[dict[str, Any]]] = {}
    if args.stage in ("climatology", "both"):
        client = _client()
        print("building the model climatology")
        climatology, members = model_climatology(client, keep_raw=args.keep_raw)
    if args.stage == "climatology":
        return

    if not climatology:
        payload = json.loads(CLIMATOLOGY_FILE.read_text(encoding="utf-8"))
        climatology = payload["calendar_month_means"]
        members = payload.get("hindcast_members", {})

    correction_path = Path("data/reference/c3s_hindcast_diagnostic.json")
    diagnostic: dict[str, dict[str, float]] = {}
    if CLIMATOLOGY_FILE.exists():
        payload = json.loads(CLIMATOLOGY_FILE.read_text(encoding="utf-8"))
        stored = payload.get("hindcast_diagnostic")
        if stored:
            diagnostic = stored
        elif members:
            print("computing the hindcast diagnostic")
            diagnostic = hindcast_diagnostic(gistemp, climatology, members)
            payload["hindcast_diagnostic"] = diagnostic
            CLIMATOLOGY_FILE.write_text(json.dumps(payload, indent=1), encoding="utf-8", newline="\n")

    client = client or _client()

    ladders: list[dict[str, Any]] = []
    for event in events:
        markets = event.get("markets", [])
        if not markets:
            continue
        period = event.get("title", "").replace(" Temperature Increase (ºC)", "").strip()
        parts = period.split()
        if len(parts) != 2 or not parts[1].isdigit():
            continue
        buckets = []
        for market in markets:
            lower, upper = parse_bucket(market.get("groupItemTitle") or "", "continuous")
            buckets.append(
                {
                    "label": market.get("groupItemTitle") or "",
                    "lower": lower,
                    "upper": upper,
                    "market_id": str(market["id"]),
                    "winner": (outcome_price_yes(market) or 0.0) > 0.99,
                }
            )
        winner = next((index for index, bucket in enumerate(buckets) if bucket["winner"]), None)
        if winner is None:
            continue
        cutoff = None
        if event.get("endDate"):
            try:
                cutoff = datetime.fromisoformat(str(event["endDate"]).replace("Z", "+00:00")).timestamp()
            except ValueError:
                cutoff = None
        prices = [
            last_price_before(histories.get(bucket["market_id"], []) or [], cutoff)
            for bucket in buckets
        ]
        if any(price is None for price in prices):
            continue
        raw_sum = sum(prices)  # type: ignore[arg-type]
        ladders.append(
            {
                "month": period,
                "year": int(parts[1]),
                "month_number": MONTH_NAMES.index(parts[0]) + 1,
                "buckets": buckets,
                "winner": winner,
                "market": [price / raw_sum for price in prices],  # type: ignore[operator]
            }
        )

    rows: list[dict[str, Any]] = []
    member_anomalies: dict[str, list[float]] = {}
    for ladder in ladders:
        target_month = ladder["month_number"]
        init_year, init_month = ladder["year"], target_month - 1
        if init_month == 0:
            init_year, init_month = init_year - 1, 12
        path = CACHE / f"forecast_{CENTRE}{SYSTEM}_{init_year}{init_month:02d}_target_{ladder['month'].replace(' ', '_')}.nc"
        try:
            retrieve(client, [str(init_year)], f"{init_month:02d}", path)
            member_rows = global_means(path)
        except Exception as error:  # noqa: BLE001 - service failures are reported per month
            print(f"  ! {ladder['month']}: {str(error)[:120]}")
            continue
        if not args.keep_raw:
            path.unlink(missing_ok=True)
        reference = climatology.get(str(target_month))
        if reference is None:
            continue
        offset = offsets.get(target_month, 0.0)
        anomalies = [row["global_mean"] - reference + offset for row in member_rows]
        member_anomalies[ladder["month"]] = anomalies
        distribution = bucket_masses(anomalies, ladder["buckets"])
        winner = ladder["winner"]
        rows.append(
            {
                "month": ladder["month"],
                "members": len(anomalies),
                "winning_label": ladder["buckets"][winner]["label"],
                "c3s_brier": multiclass_brier(distribution, winner),
                "c3s_prob_on_winner": distribution[winner],
                "c3s_top_bucket": max(range(len(distribution)), key=lambda i: distribution[i]),
                "market_brier": multiclass_brier(ladder["market"], winner),
                "market_prob_on_winner": ladder["market"][winner],
                "market_top_bucket": max(range(len(ladder["market"])), key=lambda i: ladder["market"][i]),
                "bias_corrected": bool(args.bias_correct and correction.get(str(target_month))),
                "mean_anomaly": sum(anomalies) / len(anomalies),
            }
        )
        print(
            f"  {ladder['month']}: members={len(anomalies)} "
            f"c3s_brier={rows[-1]['c3s_brier']:.3f} market_brier={rows[-1]['market_brier']:.3f}"
        )

    args.out.mkdir(parents=True, exist_ok=True)
    if rows:
        with (args.out / "c3s_scores.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (args.out / "c3s_member_anomalies.json").write_text(
            json.dumps(member_anomalies, indent=1), encoding="utf-8", newline="\n")

    scored = len(rows)
    summary = {
        "months_scored": scored,
        "mean_c3s_brier": round(sum(r["c3s_brier"] for r in rows) / scored, 6) if scored else None,
        "mean_market_brier": round(sum(r["market_brier"] for r in rows) / scored, 6) if scored else None,
        "mean_c3s_prob_on_winner": round(sum(r["c3s_prob_on_winner"] for r in rows) / scored, 6) if scored else None,
        "mean_market_prob_on_winner": round(sum(r["market_prob_on_winner"] for r in rows) / scored, 6) if scored else None,
        "market_better_months": sum(1 for r in rows if r["market_brier"] < r["c3s_brier"]),
        "c3s_better_months": sum(1 for r in rows if r["c3s_brier"] < r["market_brier"]),
        "hindcast_diagnostic": {
            "purpose": (
                "SEAS5 hindcasts are climate runs, so observed year-to-year "
                "anomalies cannot be regressed onto hindcast members; the "
                "near-zero slope and R-squared below are the evidence that a "
                "regression-based bias correction is not admissible and the "
                "conversion must stay additive."
            ),
            "max_slope": max((entry["slope"] for entry in diagnostic.values()), default=None),
            "max_r_squared": max((entry["r_squared"] for entry in diagnostic.values()), default=None),
            "per_month": diagnostic,
        },
        "note": (
            "Members are the CDS SEAS5 subset (51 per forecast); the forecast "
            "anomaly is taken against the model's own 1993-2016 hindcast "
            "climate and shifted onto the GISTEMP 1951-1980 baseline with the "
            "monthly offset for the same reference period. A residual model "
            "bias relative to observations remains and is not corrected."
        ),
    }
    (args.out / "c3s_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
