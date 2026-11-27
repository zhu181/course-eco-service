"""Storage scenarios: turn the damage function into a service flow (ticket 05, point 5).

Path A needs one thing the repository does not have yet: a *service-side
number* that can be compared with the market leg. The chain is

    precipitation  ->  (rainfall detention / storage)  ->  avoided damage

The damage function is already estimated at event level for Seattle
(`flood_event_damage_model_summary.json`):

    log(damage) = 10.5297 + 0.9553 * log(precip_inches - 0.1)
    n = 27, r^2 = 0.337, t = 3.56

This script pushes a storage depth ``S`` through that function:

* no-storage scenario: excess precipitation ``P - 0.1`` reaches the catchment;
* with-storage scenario: the storage retains ``min(S, P - 0.1)`` inches, so
  only ``max(P - 0.1 - S, 0)`` becomes runoff and damage.

The difference is the *avoided damage* per event; aggregated by calendar
month it becomes a service flow (USD per month) that can be set next to the
market's monthly precipitation ladder.

Every assumption is stated in the output so that the number can be attacked:
linear capture, no overflow, storage does not change timing, avoided damage
is the only monetised channel, storage cost is not subtracted, and the loss
reporting rate is not 100% (Seattle: 81.8% of episodes carry a loss report).

Output: ``research/raw/flood_storage_scenario.csv`` and
``research/raw/flood_storage_scenario_summary.json``.
"""

from __future__ import annotations

import csv
import json
import math
import os
from collections import defaultdict

RAW = os.path.dirname(os.path.abspath(__file__))

MODEL = {
    "Seattle": {
        "intercept": 10.529661077150035,
        "slope": 0.9552551601351206,
        "threshold_in": 0.1,
        "n": 27,
        "r2": 0.3369011034247542,
        "t": 3.563953823250878,
    }
}
STORAGE_SCENARIOS_IN = (0.0, 0.1, 0.25, 0.5, 1.0)
# 1 inch of depth over 1 km^2 = 25,400 m^3 (1 inch = 0.0254 m).
M3_PER_INCH_PER_KM2 = 25400.0


def load_events(city: str) -> list[dict]:
    path = os.path.join(RAW, "flood_event_damage_model.csv")
    out = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("city") != city:
                continue
            loss = float(row.get("property_damage_usd") or 0.0) + float(
                row.get("crop_damage_usd") or 0.0
            )
            precip = float(row.get("precip_window_in") or 0.0)
            if loss <= 0 or precip <= 0:
                continue
            begin = row.get("begin") or ""
            month = ""
            if len(begin) >= 9:
                months = {
                    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05",
                    "JUN": "06", "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10",
                    "NOV": "11", "DEC": "12",
                }
                mon = begin[3:6].upper()
                if mon in months:
                    yy = int(begin[7:9])
                    year = 1900 + yy if yy > 25 else 2000 + yy
                    month = f"{year}-{months[mon]}"
            out.append(
                {
                    "episode_id": row.get("episode_id", ""),
                    "month": month,
                    "precip_in": precip,
                    "damage_usd": loss,
                }
            )
    return out


def damage(precip_in: float, storage_in: float, spec: dict) -> float:
    threshold = spec["threshold_in"]
    excess = precip_in - threshold - storage_in
    if excess <= 0:
        return 0.0
    return math.exp(spec["intercept"] + spec["slope"] * math.log(excess))


def main() -> None:
    city = "Seattle"
    spec = MODEL[city]
    events = load_events(city)
    years = sorted({int(e["month"][:4]) for e in events if e["month"]})
    window_years = (years[-1] - years[0] + 1) if years else 0

    rows = []
    monthly = defaultdict(lambda: defaultdict(float))
    for event in events:
        base = damage(event["precip_in"], 0.0, spec)
        for storage in STORAGE_SCENARIOS_IN:
            with_storage = damage(event["precip_in"], storage, spec)
            avoided = base - with_storage
            rows.append(
                {
                    "city": city,
                    "episode_id": event["episode_id"],
                    "month": event["month"],
                    "precip_in": round(event["precip_in"], 4),
                    "storage_in": storage,
                    "damage_no_storage_usd": round(base, 2),
                    "damage_with_storage_usd": round(with_storage, 2),
                    "avoided_damage_usd": round(avoided, 2),
                }
            )
            monthly[storage][event["month"]] += avoided

    summary = {
        "generated_at": "2026-11-26",
        "city": city,
        "damage_model": spec,
        "events_with_damage": len(events),
        "event_years": [years[0], years[-1]] if years else [],
        "window_years": window_years,
        "storage_scenarios_in": list(STORAGE_SCENARIOS_IN),
        "assumptions": [
            "linear capture: storage retains min(S, P - threshold) inches of excess",
            "no overflow and no change in timing or peak attenuation",
            "avoided damage is the only monetised channel",
            "storage construction and maintenance cost is NOT subtracted (gross value)",
            "loss reporting rate is 81.8% for Seattle, so unreported events are absent",
        ],
        "scenarios": {},
        "monthly_flow": {},
    }

    for storage in STORAGE_SCENARIOS_IN:
        subset = [r for r in rows if r["storage_in"] == storage]
        avoided = [r["avoided_damage_usd"] for r in subset]
        base_total = sum(r["damage_no_storage_usd"] for r in subset)
        with_total = sum(r["damage_with_storage_usd"] for r in subset)
        avoided_total = sum(avoided)
        n_years = window_years or 1
        summary["scenarios"][f"{storage}in"] = {
            "total_avoided_damage_usd": round(avoided_total, 2),
            "mean_avoided_per_event_usd": round(avoided_total / len(subset), 2) if subset else None,
            "max_avoided_per_event_usd": round(max(avoided), 2) if avoided else None,
            "total_damage_no_storage_usd": round(base_total, 2),
            "total_damage_with_storage_usd": round(with_total, 2),
            "share_of_damage_avoided": (
                round(avoided_total / base_total, 4) if base_total > 0 else None
            ),
            "annualised_avoided_damage_usd": round(avoided_total / n_years, 2),
            "m3_per_inch_per_km2": M3_PER_INCH_PER_KM2,
        }
        if storage > 0:
            flow = {
                month: round(value, 2)
                for month, value in sorted(monthly[storage].items())
                if value > 0
            }
            summary["monthly_flow"][f"{storage}in"] = flow
            summary["scenarios"][f"{storage}in"]["months_with_flow"] = len(flow)

    csv_path = os.path.join(RAW, "flood_storage_scenario.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    summary_path = os.path.join(RAW, "flood_storage_scenario_summary.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=1)

    print(f"{city}: {len(events)} damage events, years {summary['event_years']}")
    for storage in STORAGE_SCENARIOS_IN:
        item = summary["scenarios"][f"{storage}in"]
        print(
            f"  storage {storage:>4} in: avoided/event "
            f"{item['mean_avoided_per_event_usd']:>12,.0f} USD | "
            f"share of damage {item['share_of_damage_avoided']} | "
            f"annualised {item['annualised_avoided_damage_usd']:>12,.0f} USD"
        )
    print("wrote", csv_path)
    print("wrote", summary_path)


if __name__ == "__main__":
    main()
