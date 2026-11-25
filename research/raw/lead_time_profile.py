"""Lead-time profile for the disaster count families.

Question (``.scratch/ecosystem-service-paths/issues/11-service-side-bridge-gaps.md``,
point 2): does any disaster family produce a coherent price distribution
*before* the measurement window opens?

The city precipitation family does not: the month-start read was coherent in
0 of 8 ladders, and 7 of the 8 ladders were only created a few days before the
month started.  If the earthquake weekly count family fails the same test, then
"no forecast read" is a property of the market rather than a defect of one
family, and any service-valuation claim that needs a prior forecast is
structurally capped.

Reads (all prices are the CLOB print history, ``fidelity=1440``):

``open_median3d``
    median print in the first three days after the event was created;
``at_window_start_median3d``
    median print in the three days before the measurement window opens
    (this is the *forecast* read);
``at_window_start_last``
    last print strictly before the window opens;
``mid_window_median3d``
    median print in the three days after the window midpoint;
``at_window_end_last``
    last print strictly before the window closes;
``settle``
    last print strictly before the settlement date.

A read is coherent when the leg prices sum to one within the tolerance used
elsewhere in this project (``research/raw/price_coherence.py``: 0.15).

Outputs: ``research/raw/lead_time_profile.csv`` and
``research/raw/lead_time_profile_summary.json``.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import earthquake_weekly_replay as eq  # noqa: E402

ROOT = Path(__file__).resolve().parent
LEGS_FILE = ROOT / "disaster_family_legs_20261126.json"
PRECIP_SUMMARY = ROOT / "precip_service_bridge_summary.json"
OUT_CSV = ROOT / "lead_time_profile.csv"
OUT_SUMMARY = ROOT / "lead_time_profile_summary.json"
CACHE = ROOT / "earthquake_truth_cache.json"
TOLERANCE = 0.15

READS = (
    "open_median3d",
    "at_window_start_median3d",
    "at_window_start_last",
    "mid_window_median3d",
    "at_window_end_last",
    "settle",
)


def median_before(history: list[dict], cutoff: float, window_days: int) -> float | None:
    """Median print in the ``window_days`` before ``cutoff``."""
    floor = cutoff - window_days * 86400
    eligible = [
        float(point["p"])
        for point in history
        if floor <= float(point["t"]) < cutoff
    ]
    if not eligible:
        return None
    return statistics.median(eligible)


def last_before(history: list[dict], cutoff: float) -> float | None:
    eligible = [point for point in history if float(point["t"]) < cutoff]
    return float(eligible[-1]["p"]) if eligible else None


def read_for(history: list[dict], kind: str, bounds: dict[str, float]) -> float | None:
    if kind == "open_median3d":
        return median_before(history, bounds["created"] + 3 * 86400, 3)
    if kind == "at_window_start_median3d":
        return median_before(history, bounds["window_start"], 3)
    if kind == "at_window_start_last":
        return last_before(history, bounds["window_start"])
    if kind == "mid_window_median3d":
        return median_before(history, bounds["window_mid"] + 3 * 86400, 3)
    if kind == "at_window_end_last":
        return last_before(history, bounds["window_end"])
    if kind == "settle":
        return last_before(history, bounds["settle"])
    raise ValueError(kind)


def main() -> None:
    payload = json.loads(LEGS_FILE.read_text(encoding="utf-8"))
    weekly = payload["structure"]["earthquake_weekly"]

    cache: dict = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if not isinstance(cache, dict):
        cache = {}

    rows: list[dict] = []
    for key in sorted(weekly):
        entry = weekly[key]
        legs = entry["legs"]
        if not all(leg.get("closed") for leg in legs):
            continue
        threshold = float(entry["threshold"])
        start, end = eq.parse_window(entry["window"], 2026)
        start_utc = start + timedelta(hours=-eq.eastern_offset(start.date()))
        end_utc = (
            end
            + timedelta(days=1)
            + timedelta(hours=-eq.eastern_offset(end.date()))
            - timedelta(seconds=1)
        )
        mid_utc = start_utc + (end_utc - start_utc) / 2

        event = eq.gamma_event(legs[0]["event_slug"], cache)
        if not event:
            continue
        markets = event.get("markets", [])
        groups = [str(market.get("groupItemTitle") or "") for market in markets]
        bounds = [eq.bucket_bounds(label) for label in groups]

        # truth and ten-year same-calendar-window climatology (re-used across reads)
        start_iso, end_iso = eq.window_bounds(start, end)
        truth = eq.usgs_count(start_iso, end_iso, threshold, cache)
        truth_bucket = eq.bucket_index(truth, bounds) if truth is not None else None
        climatology: list[float] | None = None
        masses = [0.0] * len(bounds)
        for year in eq.CLIMATOLOGY_YEARS:
            c_start, c_end = eq.window_bounds(
                start.replace(year=year), end.replace(year=year)
            )
            value = eq.usgs_count(c_start, c_end, threshold, cache)
            if value is None:
                continue
            index = eq.bucket_index(value, bounds)
            if index is None:
                index = 0 if value < (bounds[0][0] or -math.inf) else len(bounds) - 1
            masses[index] += 1.0
        total = sum(masses)
        if total:
            climatology = [mass / total for mass in masses]

        created_raw = event.get("createdDate") or event.get("startDate")
        created_ts = (
            datetime.fromisoformat(str(created_raw).replace("Z", "+00:00")).timestamp()
            if created_raw
            else start_utc.timestamp()
        )
        settle_ts = end_utc.timestamp()
        if event.get("endDate"):
            settle_ts = datetime.fromisoformat(
                str(event["endDate"]).replace("Z", "+00:00")
            ).timestamp()

        bounds = {
            "created": created_ts,
            "window_start": start_utc.timestamp(),
            "window_mid": mid_utc.timestamp(),
            "window_end": end_utc.timestamp(),
            "settle": settle_ts,
        }

        histories: list[list[dict]] = []
        for market in markets:
            tokens = market.get("clobTokenIds")
            if isinstance(tokens, str):
                try:
                    tokens = json.loads(tokens)
                except json.JSONDecodeError:
                    tokens = []
            token = tokens[0] if tokens else None
            histories.append(eq.price_history(token, cache) if token else [])

        for kind in READS:
            prices = [read_for(h, kind, bounds) for h in histories]
            complete = all(p is not None for p in prices)
            raw_sum = sum(prices) if complete else None  # type: ignore[arg-type]
            overround = (raw_sum - 1.0) if raw_sum is not None else None
            coherent = bool(
                overround is not None and abs(overround) <= TOLERANCE
            )
            implied: list[float] = []
            if complete and coherent:
                implied = [price / raw_sum for price in prices]  # type: ignore[operator]
            market_brier = (
                eq.multiclass_brier(implied, truth_bucket)
                if implied and truth_bucket is not None
                else None
            )
            market_log = (
                eq.log_score(implied, truth_bucket)
                if implied and truth_bucket is not None
                else None
            )
            climatology_brier = (
                eq.multiclass_brier(climatology, truth_bucket)
                if climatology and truth_bucket is not None
                else None
            )
            rows.append(
                {
                    "family": "earthquake_weekly",
                    "window": entry["window"],
                    "threshold": threshold,
                    "legs": len(markets),
                    "read": kind,
                    "complete": complete,
                    "price_sum": raw_sum,
                    "overround": overround,
                    "coherent": coherent,
                    "usgs_count": truth,
                    "truth_bucket": truth_bucket,
                    "market_brier": market_brier,
                    "market_log_score": market_log,
                    "climatology_brier": climatology_brier,
                    "prob_on_truth_bucket": (
                        implied[truth_bucket]
                        if implied and truth_bucket is not None
                        else None
                    ),
                    "top_label": (
                        groups[max(range(len(implied)), key=lambda i: implied[i])]
                        if implied
                        else None
                    ),
                }
            )

    # ---- precipitation family (re-use the bridge summary, no refetch) ----
    precip_profile: dict = {}
    if PRECIP_SUMMARY.exists():
        precip = json.loads(PRECIP_SUMMARY.read_text(encoding="utf-8"))["lead_time_profile"]
        for kind, entry in precip.items():
            precip_profile[kind] = {
                "months_with_price_set": entry.get("months_with_price_set"),
                "coherent_months": entry.get("coherent_months"),
            }

    # ---- aggregate ----
    summary: dict = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tolerance": TOLERANCE,
        "families": {},
        "precipitation_family_reference": precip_profile,
    }

    for family in {row["family"] for row in rows}:
        per_read: dict = {}
        for kind in READS:
            subset = [row for row in rows if row["family"] == family and row["read"] == kind]
            complete = [row for row in subset if row["complete"]]
            coherent = [row for row in complete if row["coherent"]]
            deviations = [abs(row["overround"]) for row in complete]
            scored = [row for row in complete if row["market_brier"] is not None]
            market_scores = [row["market_brier"] for row in scored]
            climate_scores = [row["climatology_brier"] for row in scored]
            log_scores = [row["market_log_score"] for row in scored]
            truth_probs = [row["prob_on_truth_bucket"] for row in scored]
            beats = sum(
                1
                for m, c in zip(market_scores, climate_scores)
                if m < c
            )
            per_read[kind] = {
                "windows": len(subset),
                "with_price_set": len(complete),
                "coherent": len(coherent),
                "coherence_rate": round(len(coherent) / len(complete), 4) if complete else None,
                "median_abs_overround": round(statistics.median(deviations), 4) if deviations else None,
                "max_abs_overround": round(max(deviations), 4) if deviations else None,
                "scored": len(scored),
                "mean_market_brier": round(statistics.mean(market_scores), 4) if market_scores else None,
                "mean_climatology_brier": round(statistics.mean(climate_scores), 4) if climate_scores else None,
                "mean_market_log_score": round(statistics.mean(log_scores), 4) if log_scores else None,
                "market_beats_climatology": beats,
                "mean_prob_on_truth_bucket": round(statistics.mean(truth_probs), 4) if truth_probs else None,
            }
        summary["families"][family] = per_read

    if precip_profile:
        summary["families"]["city_precipitation_monthly"] = precip_profile

    summary["truth_source"] = (
        "USGS FDSN event count endpoint, contract window 12:00 AM - 11:59 PM ET; "
        "climatology is the 2016-2025 distribution over the same calendar window"
    )
    summary["caveats"] = [
        "coherence is a necessary, not sufficient, condition for a distribution reading",
        "prints are daily-resolution (fidelity=1440) and can be stale single fills",
        "the earthquake ladder is settled on the window end; the settlement read is the same as the window-end read for most windows",
    ]

    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        import csv

        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
