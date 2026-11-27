"""Per-family settlement replication audit for the daily temperature ladder.

The family ships three contract shapes for the same city and the same day,
and each shape resolves on a different source with a different rounding
rule.  The rules themselves live in ``heat_daily_truth.py``; this script only
drives them over the frozen event list and reports, per family, how often the
reconstruction lands in the bracket the market itself resolved to.

Everything here is a research probe: it writes to ``research/raw/`` only and
never touches ``data/processed/``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import date
from pathlib import Path

TRUTH_PATH = Path("research/raw/heat_daily_truth.py")
EVENTS = Path("research/raw/heat_daily_family/events.json")
OUT_DIR = Path("research/raw/heat_daily_family_truth")


def _load_truth_module() -> object:
    """Import the shared settlement-rule implementation."""
    spec = importlib.util.spec_from_file_location("heat_truth", TRUTH_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


TRUTH = _load_truth_module()


def winner_index(event: dict) -> int | None:
    for index, leg in enumerate(event["legs"]):
        prices = leg.get("outcome_prices") or []
        if prices and str(prices[0]) in ("1", "1.0"):
            return index
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="")
    parser.add_argument("--end", default="")
    parser.add_argument(
        "--cities", default=",".join(TRUTH.FAMILY_STATION)
    )
    parser.add_argument(
        "--stride",
        type=int,
        default=0,
        help="take every Nth day of the season instead of a window",
    )
    parser.add_argument("--out", default=str(OUT_DIR))
    args = parser.parse_args()

    cities = [c for c in args.cities.split(",") if c in TRUTH.FAMILY_STATION]
    payload = json.loads(EVENTS.read_text(encoding="utf-8"))
    events = [
        event
        for event in payload["events"]
        if event["city_slug"] in cities
        and event.get("closed")
        and TRUTH.contract_family(event) in ("aw", "ts", "wu")
    ]

    start = date.fromisoformat(args.start) if args.start else None
    end = date.fromisoformat(args.end) if args.end else None
    if start and end:
        events = [
            event
            for event in events
            if start <= date.fromisoformat(event["end_date"][:10]) <= end
        ]
    elif args.stride:
        buckets: dict[tuple[str, str], list[dict]] = {}
        for event in events:
            city = event["city_slug"]
            family = TRUTH.contract_family(event)
            buckets.setdefault((city, family), []).append(event)
        keep: list[dict] = []
        for group in buckets.values():
            group.sort(key=lambda e: e["end_date"])
            keep.extend(group[:: args.stride])
        events = keep

    op = TRUTH.opener()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for event in events:
        city = event["city_slug"]
        family = TRUTH.contract_family(event)
        station = TRUTH.FAMILY_STATION[city][family]
        unit = TRUTH.LADDER_UNIT[city]
        day = date.fromisoformat(event["end_date"][:10])
        labels = [leg["group_item_title"] for leg in event["legs"]]
        bands = [TRUTH.parse_band(label) for label in labels]
        winner = winner_index(event)

        observations = TRUTH.family_observations(family, station, day, op)
        aw_value, _ = TRUTH.aw_truth(observations, unit)
        whole_value, _ = TRUTH.observed_whole_degrees(observations, unit)

        # The rule of the family decides which of the two reconstructions is
        # the settlement value: the aw shape rounds once after the
        # conversion, the ts and wu shapes round every observation.
        if family == "aw":
            truth_value = aw_value
            rule = "aw_remark_max_then_convert"
        else:
            truth_value = whole_value
            rule = f"{family}_observed_whole_degrees"

        truth_index = (
            TRUTH.band_index(truth_value, bands) if truth_value is not None else None
        )
        rows.append(
            {
                "city": city,
                "family": family,
                "station": station,
                "unit": unit,
                "slug": event["slug"],
                "observation_date": day.isoformat(),
                "volume": event.get("volume"),
                "labels": labels,
                "winner_index": winner,
                "winner_label": labels[winner] if winner is not None else None,
                "rule": rule,
                "truth_value": truth_value,
                "truth_index": truth_index,
                "truth_label": labels[truth_index] if truth_index is not None else None,
                "in_winner_bucket": (
                    None
                    if truth_index is None or winner is None
                    else bool(truth_index == winner)
                ),
                "aw_value": aw_value,
                "whole_degree_value": whole_value,
                "observations": len(observations),
            }
        )

    csv_path = out_dir / "events.csv"
    header = [
        "city", "family", "station", "unit", "slug", "observation_date", "volume",
        "winner_index", "winner_label", "rule", "truth_value", "truth_index",
        "truth_label", "in_winner_bucket", "aw_value", "whole_degree_value",
        "observations",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(",".join(header) + "\n")
        for row in rows:
            handle.write(
                ",".join(
                    str(row.get(key, "")).replace(",", ";") for key in header
                )
                + "\n"
            )

    summary: dict = {"events": len(rows), "by_family": {}}
    for family in ("aw", "ts", "wu"):
        subset = [row for row in rows if row["family"] == family]
        scored = [row for row in subset if row["in_winner_bucket"] is not None]
        hits = [row for row in scored if row["in_winner_bucket"]]
        summary["by_family"][family] = {
            "events": len(subset),
            "scored": len(scored),
            "hits": len(hits),
            "hit_rate": round(len(hits) / len(scored), 4) if scored else None,
            "no_observation": len([r for r in subset if r["observations"] == 0]),
            "volume": round(sum(float(r["volume"] or 0) for r in subset), 2),
        }
    scored = [row for row in rows if row["in_winner_bucket"] is not None]
    hits = [row for row in scored if row["in_winner_bucket"]]
    summary["overall"] = {
        "events": len(rows),
        "scored": len(scored),
        "hits": len(hits),
        "hit_rate": round(len(hits) / len(scored), 4) if scored else None,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
