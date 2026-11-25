"""Event-level pairing of storm episodes with precipitation and reported damage.

Question: can the loss side of an ecosystem-service chain be estimated from
public data?  For each NCEI flood episode in the two US cities we have
municipal weather stations for, this script

1. reads the episode table built by ``flood_event_dedup.py``;
2. fetches daily precipitation for the municipal station over the episode window
   (ACIS ``StnData``, cached on disk);
3. attaches the reported property/crop damage;
4. fits a log-log damage-excess model on the episodes that report damage, and
   reports the damage-reporting rate so the censoring problem stays visible.

The point of the exercise is not to produce a headline elasticity.  It is to
measure whether the public loss data are dense enough to estimate a damage
function at all, and to record what the answer is with the same rigour as the
market side.

Usage::

    python research/raw/flood_event_damage_model.py
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
EPISODES = ROOT / "flood_events_episode.csv"
CACHE = ROOT / "acis_daily_cache.json"
OUT = ROOT / "flood_event_damage_model.csv"
OUT_SUMMARY = ROOT / "flood_event_damage_model_summary.json"

STATIONS = {
    "New York": "USW00094728",
    "Seattle": "USW00024233",
}

ACIS = (
    "https://data.rcc-acis.org/StnData?sid={sid}&sdate={sdate}&edate={edate}"
    "&elems=pcpn&output=json"
)

_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
_opener.addheaders = [("User-Agent", UA)]


def get(url: str) -> bytes:
    return _opener.open(urllib.request.Request(url), timeout=180).read()


def load_cache() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    CACHE.write_text(json.dumps(cache), encoding="utf-8")


def acis_daily(sid: str, start: date, end: date, cache: dict) -> dict[str, float]:
    """Return {ISO date -> precipitation in inches} for the station.

    ACIS returns one full range cheaply, so the cache holds the whole station
    series under the station id and the window is sliced locally.  Values come
    back as strings: ``'T'`` is a trace (counted as a reported day, zero
    depth), ``'M'`` means missing and is left out of the series.
    """
    if sid not in cache:
        url = ACIS.format(sid=sid, sdate="1996-01-01", edate="2026-12-31")
        payload = json.loads(get(url).decode("utf-8"))
        rows = payload.get("data") if isinstance(payload, dict) else payload
        series: dict[str, float] = {}
        for row in rows or []:
            try:
                day = str(row[0])
                raw = row[1]
            except (TypeError, IndexError):
                continue
            if not isinstance(raw, str):
                raw = str(raw)
            raw = raw.strip()
            if raw in {"M", "m"}:
                continue
            if raw in {"T", "t"}:
                series[day] = 0.0
                continue
            try:
                series[day] = float(raw)
            except ValueError:
                continue
        cache[sid] = series
        save_cache(cache)
    full = cache[sid]
    return {
        day: value
        for day, value in full.items()
        if start.isoformat() <= day <= end.isoformat()
    }


def parse_begin(text: str) -> date:
    stamp = text.strip()
    for fmt in (
        "%d-%b-%y %H:%M:%S",
        "%d-%b-%y %H:%M",
        "%d-%b-%Y %H:%M:%S",
        "%d-%b-%Y %H:%M",
        "%d-%b-%y",
        "%d-%b-%Y",
    ):
        try:
            return datetime.strptime(stamp, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unparsed date: {text!r}")


def ols(xs: list[float], ys: list[float]) -> dict:
    n = len(xs)
    if n < 3:
        return {"n": n}
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0:
        return {"n": n}
    slope = sxy / sxx
    intercept = my - slope * mx
    fitted = [intercept + slope * x for x in xs]
    ss_res = sum((y - f) ** 2 for y, f in zip(ys, fitted))
    r2 = 1 - ss_res / syy if syy else float("nan")
    se = math.sqrt(ss_res / (n - 2) / sxx) if n > 2 else float("nan")
    return {
        "n": n,
        "slope": slope,
        "intercept": intercept,
        "r2": r2,
        "slope_se": se,
        "slope_t": slope / se if se and not math.isnan(se) else float("nan"),
    }


def fit_excess(rows: list[dict]) -> dict:
    """Damage above a precipitation threshold, the usual DDF shape.

    For each candidate threshold the excess model is fitted on the episodes
    whose window precipitation exceeds it, and the threshold with the best
    fit statistic is reported together with the sensitivity of the slope to
    the choice.
    """
    usable = [
        r
        for r in rows
        if r["precip_window_in"] != ""
        and float(r["property_damage_usd"]) > 0
        and float(r["precip_window_in"]) > 0
    ]
    best = None
    curve = []
    for threshold in [round(0.1 * i, 1) for i in range(1, 21)]:
        subset = [
            r for r in usable if float(r["precip_window_in"]) > threshold
        ]
        if len(subset) < 5:
            continue
        xs = [float(r["precip_window_in"]) - threshold for r in subset]
        ys = [math.log(float(r["property_damage_usd"])) for r in subset]
        fit = ols(xs, ys)
        fit["threshold_in"] = threshold
        fit["n"] = len(subset)
        curve.append(
            {
                "threshold_in": threshold,
                "n": len(subset),
                "slope": round(fit.get("slope", float("nan")), 4),
                "r2": round(fit.get("r2", float("nan")), 4),
            }
        )
        if fit.get("r2") is not None and not math.isnan(fit["r2"]):
            if best is None or fit["r2"] > best["r2"]:
                best = fit
    return {"best": best, "curve": curve}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", default=str(EPISODES))
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args()

    episodes = list(csv.DictReader(Path(args.episodes).open(encoding="utf-8")))
    cache = load_cache()
    rows = []

    for episode in episodes:
        city = episode["city"]
        sid = STATIONS.get(city)
        if not sid:
            continue
        begin = parse_begin(episode["begin"])
        # Episode window: the storm event plus a three-day tail, because the
        # damage is booked at the end of the flooding.
        end = begin + timedelta(days=3)
        series = acis_daily(sid, begin - timedelta(days=3), end, cache)
        window = {
            day: value
            for day, value in series.items()
            if begin - timedelta(days=1) <= date.fromisoformat(day) <= end
        }
        total = sum(window.values()) if window else float("nan")
        peak = max(window.values()) if window else float("nan")
        days = len(window)
        missing = 0
        if days:
            missing = sum(
                1
                for day in (
                    (begin - timedelta(days=1) + timedelta(days=i)).isoformat()
                    for i in range((end - (begin - timedelta(days=1))).days + 1)
                )
                if day not in series
            )
        rows.append(
            {
                "city": city,
                "episode_id": episode["episode_id"],
                "begin": episode["begin"],
                "event_types": episode["event_types"],
                "counties": episode["counties"],
                "records": episode["records"],
                "damage_records": episode["damage_records"],
                "precip_window_in": round(total, 3) if total == total else "",
                "precip_peak_in": round(peak, 3) if peak == peak else "",
                "precip_days": days,
                "precip_missing_days": missing,
                "property_damage_usd": episode["property_damage_usd"],
                "crop_damage_usd": episode["crop_damage_usd"],
            }
        )

    out = Path(args.out)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "NCEI Storm Events details (episode level) + RCC-ACIS daily pcpn",
        "cities": {},
    }
    for city in sorted({r["city"] for r in rows}):
        subset = [r for r in rows if r["city"] == city]
        damaged = [r for r in subset if float(r["property_damage_usd"]) > 0]
        usable = [
            r
            for r in damaged
            if r["precip_window_in"] != "" and float(r["precip_window_in"]) > 0
        ]
        xs = [math.log(float(r["precip_window_in"])) for r in usable]
        ys = [math.log(float(r["property_damage_usd"])) for r in usable]
        fit = ols(xs, ys)
        # Sensitivity: drop the single largest damage episode, because one
        # hurricane-driven event can carry the whole city total.
        trimmed = sorted(usable, key=lambda r: float(r["property_damage_usd"]))[:-1]
        fit_trimmed = ols(
            [math.log(float(r["precip_window_in"])) for r in trimmed],
            [math.log(float(r["property_damage_usd"])) for r in trimmed],
        )
        excess = fit_excess(subset)
        summary["cities"][city] = {
            "episodes": len(subset),
            "episodes_reporting_damage": len(damaged),
            "damage_reporting_rate": round(len(damaged) / len(subset), 4) if subset else None,
            "total_property_damage_usd": sum(
                float(r["property_damage_usd"]) for r in subset
            ),
            "median_damage_usd": (
                sorted(float(r["property_damage_usd"]) for r in damaged)[len(damaged) // 2]
                if damaged
                else None
            ),
            "loglog_fit_log_damage_on_log_precip": fit,
            "loglog_fit_without_largest_episode": fit_trimmed,
            "excess_over_threshold_fit": excess,
            "episodes_with_precip": len(usable),
        }
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
