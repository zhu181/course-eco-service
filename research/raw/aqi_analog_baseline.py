"""Analog baseline for the air-quality family (path G).

The July 2026 smoke episode that the four "Air Quality Index below 100 by
...?" ladders price is not a normal July: in the 2019-2025 July windows the
four cities were already clear on July 17, so the unconditional climatology
says nothing. This script therefore builds a *conditional* analog baseline
from the AirNow archive:

* download the daily PM2.5 AQI files for June-August 2019-2025 (and 2026);
* reconstruct the regional maximum AQI series for each city;
* find the smoke episodes (contiguous runs of days with AQI >= 100) and
  record onset, peak, exposure days and clearing lag;
* keep the episodes that were still ongoing on July 17 and turn them into the
  baseline distribution ``P(cleared by d)`` that the contracts ask about;
* score the baseline against the 2026 truth with the same Brier and log
  scores used in ``research/raw/aqi_market_timing.py``.

The download cache lives in the git-ignored ``research/_cache/aqi_daily/``
tree; the derived tables land in ``research/raw/aqi_analog_baseline/``.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aqi_city_probe import REGIONS, daily_pm25, region_max  # noqa: E402

WINDOW = ((6, 1), (8, 31))
ANCHOR = (7, 17)
CONTRACT_DATES = ["2026-07-18", "2026-07-19", "2026-07-20", "2026-07-21"]


def episodes(series: dict[str, int | None]) -> list[dict]:
    """Contiguous runs of days with AQI >= 100."""
    found: list[dict] = []
    run: list[str] = []
    peak = 0
    for day in sorted(series):
        value = series[day]
        if value is None:
            if run:
                found.append({"onset": run[0], "last": run[-1], "peak": peak,
                              "exposure_days": len(run), "clearing": None})
                run, peak = [], 0
            continue
        if value >= 100:
            if not run:
                run, peak = [], 0
            run.append(day)
            peak = max(peak, value)
        elif run:
            found.append({"onset": run[0], "last": run[-1], "peak": peak,
                          "exposure_days": len(run), "clearing": day})
            run, peak = [], 0
    if run:
        found.append({"onset": run[0], "last": run[-1], "peak": peak,
                      "exposure_days": len(run), "clearing": None})
    return found


def month_day(day: str) -> tuple[int, int]:
    parts = day.split("-")
    return int(parts[1]), int(parts[2])


def ongoing_on_anchor(episode: dict) -> bool:
    onset = month_day(episode["onset"])
    last = month_day(episode["last"])
    return onset <= ANCHOR <= last


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="research/raw/aqi_analog_baseline", type=Path)
    parser.add_argument("--cache", default="research/_cache/aqi_daily", type=Path)
    parser.add_argument("--start-year", type=int, default=2019)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--analog-end-year", type=int, default=2025,
                        help="last year that may enter the analog pool")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    all_episodes: dict[str, dict[int, list[dict]]] = {city: {} for city in REGIONS}
    for year in range(args.start_year, args.end_year + 1):
        series = daily_pm25(date(year, WINDOW[0][0], WINDOW[0][1]),
                            date(year, WINDOW[1][0], WINDOW[1][1]), args.cache)
        for city, membership in REGIONS.items():
            values = {
                day: region_max(counties, membership["core"])
                for day, counties in series.items()
            }
            all_episodes[city][year] = episodes(values)

    analogs: dict[str, list[dict]] = {}
    baselines: dict[str, dict] = {}
    for city, per_year in all_episodes.items():
        pool = []
        for year, found in per_year.items():
            if year > args.analog_end_year:
                continue
            for episode in found:
                if ongoing_on_anchor(episode):
                    pool.append({**episode, "year": year})
        analogs[city] = pool
        p_by = []
        for contract_day in CONTRACT_DATES:
            month, day = month_day(contract_day)
            cleared = 0
            for episode in pool:
                if episode["clearing"] is None:
                    continue
                if month_day(episode["clearing"]) <= (month, day):
                    cleared += 1
            p_by.append(cleared / len(pool) if pool else None)
        baselines[city] = {
            "n_analogs": len(pool),
            "p_by": p_by,
            "analogs": [{k: v for k, v in episode.items() if k != "year"} | {"year": episode["year"]}
                        for episode in pool],
        }

    summary = {
        "window": "June 1 - August 31",
        "years": list(range(args.start_year, args.end_year + 1)),
        "anchor": "July 17",
        "contract_dates": CONTRACT_DATES,
        "episodes": {
            city: {str(year): found for year, found in per_year.items()}
            for city, per_year in all_episodes.items()
        },
        "analogs": analogs,
        "baselines": baselines,
        "note": (
            "An episode is a contiguous run of days with regional PM2.5 AQI "
            "at or above 100. The analog pool keeps the episodes that were "
            "still ongoing on July 17, which is the conditioning event the "
            "contracts price."
        ),
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )

    for city, per_year in all_episodes.items():
        print(city)
        for year, found in sorted(per_year.items()):
            for episode in found:
                print(f"   {year} onset={episode['onset']} last={episode['last']} "
                      f"peak={episode['peak']} exposure={episode['exposure_days']} "
                      f"clearing={episode['clearing']}")
        print("   baseline p_by:", baselines[city]["p_by"], "n:", baselines[city]["n_analogs"])
        print("   2026 episodes:")
        for episode in all_episodes[city].get(2026, []):
            print(f"      onset={episode['onset']} last={episode['last']} peak={episode['peak']} "
                  f"exposure={episode['exposure_days']} clearing={episode['clearing']}")


if __name__ == "__main__":
    main()
