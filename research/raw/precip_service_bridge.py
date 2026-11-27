"""Bridge the market leg to the service leg, with lead time kept explicit.

Path A of ``research/ecosystem-service-contract-paths.md`` has two legs:

* market leg   - a monthly precipitation ladder for a city;
* service leg  - the rain-flood detention service, worth the loss it avoids.

This script joins them and, because the join is where the paper's claims live,
it keeps the *lead time* of every price explicit:

``open_median3d``            median of the prints in the first three days after
                             the ladder was created;
``at_month_start_median3d``  median of the prints in the last three days before
                             the measurement month starts (a forecast read);
``nowcast_month_end``        last print strictly before the end of the
                             measurement month (the final belief while the
                             outcome was still open);
``settle``                   last print before the settlement date, for
                             reference.

For every read the script builds an implied distribution over the ladder
buckets, maps bucket values to their climatological conditional means
(1991-2020), applies the monthly loss function estimated on Seattle's NCEI
damage leg, and reports expected loss, expected avoided loss under retention
storage, and the error against the realised value.

The climatological distribution is run through the same machinery on the same
month subset, so a difference between market and climatology is a market
channel rather than a level difference.

Inputs (same directory):

* ``disaster_family_legs_20261126.json`` - ladder structure;
* ``precip_truth_cache.json`` - monthly station totals 1991-2026;
* ``flood_month_aggregation_summary.json`` - the monthly damage function;
* ``precip_service_bridge_prices.json`` - price-history cache (written).

Outputs: ``precip_service_bridge.csv`` and ``precip_service_bridge_summary.json``.
"""

from __future__ import annotations

import calendar
import csv
import json
import math
import os
import statistics
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

RAW = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAW)

import precip_city_panel as pcp  # noqa: E402  (same-directory helper module)

GAMMA = "https://gamma-api.polymarket.com"
PAUSE = 0.3
OPEN_WINDOW_DAYS = 3
READS = ("open_median3d", "at_month_start_median3d", "nowcast_month_end", "settle")
STORAGE_SCENARIOS_IN = (0.25, 0.5, 1.0)
PRICE_CACHE = os.path.join(RAW, "precip_service_bridge_prices.json")


# ---------------------------------------------------------------------------
# price access
# ---------------------------------------------------------------------------
def load_cache() -> dict:
    path = Path(PRICE_CACHE)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    Path(PRICE_CACHE).write_text(
        json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )


def history_for(token: str, cache: dict) -> list[dict]:
    if token in cache:
        return cache[token]
    history = pcp.price_history(token)
    time.sleep(PAUSE)
    cache[token] = history
    return history


def open_price(history: list[dict], start_ts: float) -> float | None:
    """Median print in the first days of trading (robust to one stale print)."""
    if not history:
        return None
    window = [
        p for p in history if start_ts <= p["t"] < start_ts + OPEN_WINDOW_DAYS * 86400
    ]
    if not window:
        window = [p for p in history if p["t"] >= start_ts]
    if not window:
        return None
    return statistics.median([p["p"] for p in window])


def last_before(history: list[dict], cutoff_ts: float) -> float | None:
    eligible = [p for p in history if p["t"] < cutoff_ts]
    if not eligible:
        return None
    return eligible[-1]["p"]


def median_before(history: list[dict], cutoff_ts: float, window_days: int) -> float | None:
    """Median of the prints in the last ``window_days`` before the cutoff."""
    if not history:
        return None
    window = [
        p for p in history if cutoff_ts - window_days * 86400 <= p["t"] < cutoff_ts
    ]
    if not window:
        return None
    return statistics.median([p["p"] for p in window])


# ---------------------------------------------------------------------------
# distribution helpers
# ---------------------------------------------------------------------------
def bucket_representatives(
    buckets: list[tuple[float | None, float | None]], values: list[float]
) -> tuple[list[float], list[float]]:
    """Empirical bucket frequencies and climatological conditional means."""
    hits: list[list[float]] = [[] for _ in buckets]
    frequencies = [0.0] * len(buckets)
    for value in values:
        index = pcp.bucket_index(value, buckets)
        if index is None:
            continue
        hits[index].append(value)
        frequencies[index] += 1.0
    total = sum(frequencies)
    frequencies = [f / total for f in frequencies] if total else [0.0] * len(buckets)
    representatives = []
    for index, bucket in enumerate(buckets):
        lower, upper = bucket
        if hits[index]:
            representatives.append(sum(hits[index]) / len(hits[index]))
        elif lower is not None and upper is not None:
            representatives.append((lower + upper) / 2.0)
        elif lower is not None:
            representatives.append(lower + 1.0)
        else:
            representatives.append(0.0)
    return frequencies, representatives


def damage(precip_in: float, intercept: float, slope: float) -> float:
    if precip_in <= 0:
        return 0.0
    return math.exp(intercept + slope * math.log(precip_in))


def service_value(
    distribution: list[float],
    representatives: list[float],
    intercept: float,
    slope: float,
) -> dict:
    """Expected loss and expected avoided loss under retention storage."""
    out = {
        "expected_precip_in": sum(p * r for p, r in zip(distribution, representatives)),
        "expected_loss_usd": sum(
            p * damage(r, intercept, slope) for p, r in zip(distribution, representatives)
        ),
        "avoided_loss_usd": {},
    }
    for storage in STORAGE_SCENARIOS_IN:
        out["avoided_loss_usd"][f"{storage}in"] = sum(
            p * (damage(r, intercept, slope) - damage(max(r - storage, 0.0), intercept, slope))
            for p, r in zip(distribution, representatives)
        )
    return out


def normalise(prices: list[float | None]) -> tuple[list[float] | None, float | None]:
    if not prices or any(p is None for p in prices):
        return None, None
    total = sum(prices)  # type: ignore[arg-type]
    if total <= 0:
        return None, None
    return [p / total for p in prices], total  # type: ignore[operator]


def month_bounds(year: int, month: int) -> tuple[float, float]:
    start = datetime(year, month, 1, tzinfo=timezone.utc).timestamp()
    last_day = calendar.monthrange(year, month)[1]
    end = datetime(year, month, last_day, 23, 59, 59, tzinfo=timezone.utc).timestamp()
    return start, end


def main() -> None:
    city = "Seattle"
    source = pcp.CITY_SOURCES[city]
    sid = source["acis_sid"]
    legs_payload = json.loads(
        Path(os.path.join(RAW, "disaster_family_legs_20261126.json")).read_text(encoding="utf-8")
    )
    structure = legs_payload["structure"]["precipitation_cities"][city]
    cache_truth = json.loads(
        Path(os.path.join(RAW, "precip_truth_cache.json")).read_text(encoding="utf-8")
    )
    agg = json.loads(
        Path(os.path.join(RAW, "flood_month_aggregation_summary.json")).read_text(encoding="utf-8")
    )
    fit = agg["cities"][city]["variant_A_month_aggregate_loglog"]
    intercept, slope = fit["intercept"], fit["slope"]

    price_cache = load_cache()
    rows: list[dict] = []
    summary = {
        "generated_at": "2026-11-26",
        "city": city,
        "truth_kind": source["truth_kind"],
        "contract_station": source["contract_station"],
        "damage_model": {
            "form": "log(monthly reported loss USD) = intercept + slope * log(monthly precipitation inches)",
            "intercept": intercept,
            "slope": slope,
            "n_months": fit["n"],
            "r2": fit["r2"],
            "t": fit["t"],
            "caveat": (
                "fitted on months that carry a loss report (81.8% of Seattle episodes); "
                "the log-log form under-predicts large events"
            ),
        },
        "read_definitions": {
            "open_median3d": f"median print in the first {OPEN_WINDOW_DAYS} days after creation",
            "at_month_start_median3d": (
                f"median print in the last {OPEN_WINDOW_DAYS} days before the month starts"
            ),
            "nowcast_month_end": "last print strictly before the end of the measurement month",
            "settle": "last print before the settlement date",
        },
        "storage_scenarios_in": list(STORAGE_SCENARIOS_IN),
        "months": {},
    }

    for month_name, record in structure["months"].items():
        year = pcp.contract_year(month_name, record["legs"][0].get("endDate") or "")
        month = pcp.MONTHS.index(month_name) + 1
        if year != 2026 or not (3 <= month <= 10):
            continue

        ordered = sorted(
            record["legs"],
            key=lambda leg: (
                pcp.parse_precip_bucket(leg["group"])[0] is not None,
                pcp.parse_precip_bucket(leg["group"])[0] or 0.0,
            ),
        )
        buckets = [pcp.parse_precip_bucket(leg["group"]) for leg in ordered]
        labels = [leg["group"] for leg in ordered]
        end_iso = record["legs"][0].get("endDate") or ""
        start_iso = record["legs"][0].get("startDate") or ""
        start_ts = (
            datetime.fromisoformat(start_iso.replace("Z", "+00:00")).timestamp()
            if start_iso
            else None
        )
        end_ts = (
            datetime.fromisoformat(end_iso.replace("Z", "+00:00")).timestamp() if end_iso else None
        )
        month_start_ts, month_end_ts = month_bounds(year, month)

        slug = record["legs"][0].get("event_slug")
        events = pcp.get(f"{GAMMA}/events?{urllib.parse.urlencode({'slug': slug})}")
        time.sleep(PAUSE)
        markets = {m.get("slug"): m for m in (events[0].get("markets") if events else []) or []}

        reads_raw: dict[str, list[float | None]] = {
            "open_median3d": [],
            "at_month_start_median3d": [],
            "nowcast_month_end": [],
            "settle": [],
        }
        winners: list[bool] = []
        for leg in ordered:
            market = markets.get(leg["slug"]) or {}
            yes = pcp.outcome_yes(market)
            winners.append(yes is not None and yes > 0.99)
            token = pcp.yes_token(market)
            history = history_for(token, price_cache) if token else []
            reads_raw["open_median3d"].append(
                open_price(history, start_ts) if start_ts else None
            )
            reads_raw["at_month_start_median3d"].append(
                median_before(history, month_start_ts, OPEN_WINDOW_DAYS)
            )
            reads_raw["nowcast_month_end"].append(last_before(history, month_end_ts))
            reads_raw["settle"].append(last_before(history, end_ts) if end_ts else None)
        save_cache(price_cache)

        winner = next((i for i, w in enumerate(winners) if w), None)
        clim_values = []
        for clim_year in range(pcp.NORMAL_PERIOD[0], pcp.NORMAL_PERIOD[1] + 1):
            entry = cache_truth.get(f"acis:{sid}:{clim_year}")
            if not entry:
                continue
            value = entry[0].get(str(month))
            if isinstance(value, (int, float)):
                clim_values.append(float(value))
        clim_freq, representatives = bucket_representatives(buckets, clim_values)

        truth_entry = cache_truth.get(f"acis:{sid}:{year}")
        truth_value = truth_entry[0].get(str(month)) if truth_entry else None
        truth_bucket = (
            pcp.bucket_index(float(truth_value), buckets)
            if isinstance(truth_value, (int, float))
            else None
        )

        lead_days = round((month_start_ts - start_ts) / 86400.0, 2) if start_ts else None
        entry = {
            "year": year,
            "month": month,
            "labels": labels,
            "legs": len(labels),
            "created": start_iso,
            "lead_days_before_month_start": lead_days,
            "read_kind": "forecast" if (lead_days or 0) > 0 else "nowcast",
            "settlement_date": end_iso,
            "settled": winner is not None,
            "winner_label": labels[winner] if winner is not None else None,
            "truth_in": truth_value,
            "truth_bucket_label": labels[truth_bucket] if truth_bucket is not None else None,
            "climatology_mean_in": (
                round(sum(clim_values) / len(clim_values), 4) if clim_values else None
            ),
            "climatology_bucket_freq": [round(f, 6) for f in clim_freq],
            "bucket_representative_in": [round(r, 4) for r in representatives],
            "reads": {},
        }

        for read_name in READS:
            prices = reads_raw[read_name]
            distribution, raw_sum = normalise(prices)
            read = {
                "price_sum": raw_sum,
                "overround": (raw_sum - 1.0) if raw_sum is not None else None,
                "coherent": bool(raw_sum is not None and abs(raw_sum - 1.0) <= 0.15),
                "implied": [round(p, 6) for p in distribution] if distribution else None,
                "expected_loss_usd": None,
                "expected_precip_in": None,
                "avoided_loss_usd": {},
                "implied_prob_on_truth_bucket": None,
            }
            if distribution and read["coherent"]:
                values = service_value(distribution, representatives, intercept, slope)
                read["expected_loss_usd"] = round(values["expected_loss_usd"], 2)
                read["expected_precip_in"] = round(values["expected_precip_in"], 4)
                read["avoided_loss_usd"] = {
                    k: round(v, 2) for k, v in values["avoided_loss_usd"].items()
                }
                if truth_bucket is not None:
                    read["implied_prob_on_truth_bucket"] = round(distribution[truth_bucket], 6)
            entry["reads"][read_name] = read

        climatology_values = service_value(clim_freq, representatives, intercept, slope)
        entry["climatology"] = {
            "expected_loss_usd": round(climatology_values["expected_loss_usd"], 2),
            "expected_precip_in": round(climatology_values["expected_precip_in"], 4),
            "avoided_loss_usd": {
                k: round(v, 2) for k, v in climatology_values["avoided_loss_usd"].items()
            },
            "freq_on_truth_bucket": (
                round(clim_freq[truth_bucket], 6) if truth_bucket is not None else None
            ),
        }
        if truth_value is not None:
            entry["nowcast_error_in"] = {
                "truth": truth_value,
                "at_month_start": entry["reads"]["at_month_start_median3d"]["expected_precip_in"],
                "nowcast": entry["reads"]["nowcast_month_end"]["expected_precip_in"],
                "climatology": entry["climatology"]["expected_precip_in"],
            }
            # What the loss function says about the realised month: if the
            # market read is simply a nowcast of the realised month, its
            # expected loss should sit on this value rather than on the
            # climatological one.
            entry["realized_loss_usd"] = round(
                damage(float(truth_value), intercept, slope), 2
            )
        if winner is not None:
            # Contract-consistent realised value: the settlement bucket is the
            # contract's own statement about the month. Its representative
            # (climatological conditional mean inside the winning bucket) is a
            # point estimate of the contract truth, which matters because the
            # station replay for this city is a substituted series.
            entry["realized_contract_value_in"] = round(representatives[winner], 4)
            entry["realized_loss_usd_contract"] = round(
                damage(representatives[winner], intercept, slope), 2
            )

        summary["months"][f"{year}-{month:02d}"] = entry
        row = {
            "city": city,
            "year": year,
            "month": month,
            "legs": len(labels),
            "read_kind": entry["read_kind"],
            "lead_days_before_month_start": lead_days,
            "truth_in": truth_value,
            "realized_contract_value_in": entry.get("realized_contract_value_in"),
            "expected_precip_climatology_in": entry["climatology"]["expected_precip_in"],
            "expected_loss_climatology_usd": entry["climatology"]["expected_loss_usd"],
            "climatology_freq_on_truth": entry["climatology"]["freq_on_truth_bucket"],
        }
        for read_name in READS:
            read = entry["reads"][read_name]
            row[f"overround_{read_name}"] = read["overround"]
            row[f"coherent_{read_name}"] = read["coherent"]
            row[f"expected_precip_{read_name}_in"] = read["expected_precip_in"]
            row[f"expected_loss_{read_name}_usd"] = read["expected_loss_usd"]
            row[f"implied_prob_on_truth_{read_name}"] = read["implied_prob_on_truth_bucket"]
            for key in (f"{s}in" for s in STORAGE_SCENARIOS_IN):
                row[f"avoided_{read_name}_{key}"] = read["avoided_loss_usd"].get(key)
        for key in (f"{s}in" for s in STORAGE_SCENARIOS_IN):
            row[f"avoided_climatology_{key}"] = entry["climatology"]["avoided_loss_usd"].get(key)
        rows.append(row)
        print(
            f"{year}-{month:02d} {entry['read_kind']:8s} lead={lead_days:>7} d | "
            f"E[P] mstart={row['expected_precip_at_month_start_median3d_in']} "
            f"nowcast={row['expected_precip_nowcast_month_end_in']} "
            f"clim={row['expected_precip_climatology_in']} | truth={truth_value}"
        )

    summary["forecast_months"] = len(
        [m for m in summary["months"].values() if m["read_kind"] == "forecast"]
    )
    summary["nowcast_months"] = len(summary["months"]) - summary["forecast_months"]

    # Lead-time profile: for every read, aggregate over the months that are
    # coherent at that read, and compare with climatology on the same subset.
    profile = {}
    for read_name in READS:
        subset = [
            m for m in summary["months"].values()
            if m["reads"][read_name]["expected_loss_usd"] is not None
        ]
        profile[read_name] = {
            "months_with_price_set": sum(
                1 for m in summary["months"].values()
                if m["reads"][read_name]["price_sum"] is not None
            ),
            "coherent_months": len(subset),
            "expected_precip_in": (
                round(
                    sum(m["reads"][read_name]["expected_precip_in"] for m in subset)
                    / len(subset), 4
                ) if subset else None
            ),
            "expected_loss_usd": (
                round(sum(m["reads"][read_name]["expected_loss_usd"] for m in subset), 2)
                if subset else None
            ),
            "climatology_expected_loss_usd_same_subset": (
                round(sum(m["climatology"]["expected_loss_usd"] for m in subset), 2)
                if subset else None
            ),
            "avoided_loss_usd": {
                k: round(sum(m["reads"][read_name]["avoided_loss_usd"][k] for m in subset), 2)
                for k in (f"{s}in" for s in STORAGE_SCENARIOS_IN)
            } if subset else {},
            "climatology_avoided_loss_usd_same_subset": {
                k: round(sum(m["climatology"]["avoided_loss_usd"][k] for m in subset), 2)
                for k in (f"{s}in" for s in STORAGE_SCENARIOS_IN)
            } if subset else {},
        }
    summary["lead_time_profile"] = profile

    errors = [m["nowcast_error_in"] for m in summary["months"].values() if "nowcast_error_in" in m]

    def mean_abs(key: str) -> float | None:
        values = [abs(e[key] - e["truth"]) for e in errors if e.get(key) is not None]
        return round(sum(values) / len(values), 4) if values else None

    summary["nowcast_error_in"] = {
        "mean_abs_at_month_start": mean_abs("at_month_start"),
        "mean_abs_nowcast": mean_abs("nowcast"),
        "mean_abs_climatology": mean_abs("climatology"),
        "n": len(errors),
    }

    def mean_gap(read_name: str) -> float | None:
        values = []
        for month in summary["months"].values():
            read = month["reads"][read_name]
            realized = month.get("realized_loss_usd")
            if read["expected_loss_usd"] is None or realized is None:
                continue
            values.append(abs(read["expected_loss_usd"] - realized))
        return round(sum(values) / len(values), 2) if values else None

    def mean_gap_climatology() -> float | None:
        values = []
        for month in summary["months"].values():
            realized = month.get("realized_loss_usd_contract")
            if realized is None:
                continue
            values.append(abs(month["climatology"]["expected_loss_usd"] - realized))
        return round(sum(values) / len(values), 2) if values else None

    def mean_gap_contract(read_name: str) -> float | None:
        values = []
        for month in summary["months"].values():
            read = month["reads"][read_name]
            realized = month.get("realized_loss_usd_contract")
            if read["expected_loss_usd"] is None or realized is None:
                continue
            values.append(abs(read["expected_loss_usd"] - realized))
        return round(sum(values) / len(values), 2) if values else None

    summary["loss_gap_vs_realized_usd"] = {
        "market_nowcast": mean_gap_contract("nowcast_month_end"),
        "climatology": mean_gap_climatology(),
        "note": (
            "mean absolute gap between the distribution-implied expected loss and the "
            "loss the model assigns to the realised month, using the contract-consistent "
            "realised value (the winning bucket's representative); a small market gap "
            "means the market read is a nowcast of the realised month"
        ),
    }
    summary["caveats"] = [
        "Seattle only: the damage function exists for one city.",
        "Eight 2026 months only (March-October): season totals are not annual values.",
        "Damage function fitted on loss-reporting months (81.8% of episodes).",
        "Bucket representative values are climatological conditional means, not realised values.",
        "Seattle truth is a substituted series (airport station vs contract city-area aggregate).",
        "Lead-time reads use a median over a three-day window, so thin books stay thin.",
        "Avoided loss is gross: no storage cost, and only the avoided-damage channel is monetised.",
    ]

    csv_path = os.path.join(RAW, "precip_service_bridge.csv")
    if rows:
        with open(csv_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
    summary_path = os.path.join(RAW, "precip_service_bridge_summary.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=1)
    print("forecast months:", summary["forecast_months"], "nowcast:", summary["nowcast_months"])
    print("nowcast error (in):", json.dumps(summary["nowcast_error_in"], ensure_ascii=False))
    print("lead-time profile:", json.dumps(summary["lead_time_profile"], ensure_ascii=False))
    print("wrote", summary_path)


if __name__ == "__main__":
    main()
