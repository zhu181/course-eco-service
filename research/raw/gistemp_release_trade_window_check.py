"""Check whether any contract traded *after* the GISTEMP release proxy.

The release-date proxy (`first_release_snapshot`) is late, so the date-level
test "endDate < release" is generous.  The price history gives a sharper,
date-free check: if the last trade observed at or before the contract's
``endDate`` already happened *before* the release proxy, then the price the
main case reads cannot carry the settlement echo -- whatever the true
publication instant was.

For every month with a release proxy this script reports

  * ``last_trade_before_end`` -- the last trade at or before the endDate,
  * ``post_release_trade``    -- whether that trade is *after* the proxy,
  * the window in days between the last trade and the proxy.

Usage::

    uv run python research/raw/gistemp_release_trade_window_check.py \\
        --snapshot data/raw/20261113T100627Z
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from course_eco_service.pipeline.gistemp_check import month_key  # noqa: E402
from course_eco_service.pipeline.reading_convention import (  # noqa: E402
    conventional_release_date,
    load_release_proxies,
)

OUT_CSV = REPO / "research" / "raw" / "gistemp_release_trade_window.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default=REPO / "data" / "raw" / "20261113T100627Z", type=Path)
    args = parser.parse_args()

    releases = load_release_proxies()
    events = json.loads((args.snapshot / "events.json").read_text(encoding="utf-8"))
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))

    rows: list[dict[str, object]] = []
    for event in events:
        title = event.get("title", "")
        month = title.replace(" Temperature Increase (ºC)", "").strip()
        key = month_key(month)
        if key is None:
            continue
        release = releases.get(key)
        if release is None:
            continue
        end_raw = event.get("endDate")
        if not end_raw:
            continue
        end_date = datetime.fromisoformat(str(end_raw).replace("Z", "+00:00"))
        cutoff = end_date.timestamp()

        last_trade: float | None = None
        for market in event.get("markets", []):
            for point in histories.get(str(market["id"]), []) or []:
                if point["t"] <= cutoff and (last_trade is None or point["t"] > last_trade):
                    last_trade = point["t"]
        if last_trade is None:
            continue
        trade_dt = datetime.fromtimestamp(last_trade, tz=timezone.utc)
        proxy = release.first_appearance
        rule = conventional_release_date(key[0], key[1])
        rows.append(
            {
                "month": month,
                "end_date": end_date.isoformat(),
                "last_trade_before_end": trade_dt.isoformat(),
                "release_proxy": proxy.isoformat(),
                "rule_date": rule.isoformat(),
                "post_release_trade": bool(trade_dt > proxy),
                "trade_minus_proxy_days": round((trade_dt - proxy).total_seconds() / 86400.0, 2),
                "end_minus_trade_days": round((end_date - trade_dt).total_seconds() / 86400.0, 2),
                "rule_minus_trade_days": round((rule - trade_dt).total_seconds() / 86400.0, 2),
                "echo_possible_under_rule": bool(trade_dt > rule),
            }
        )

    rows.sort(key=lambda row: str(row["month"]))
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    post = [row for row in rows if row["post_release_trade"]]
    risky = [row for row in rows if row["echo_possible_under_rule"]]
    margins = sorted(float(row["rule_minus_trade_days"]) for row in rows)
    print(f"months with a release proxy and a readable ladder: {len(rows)}")
    print(f"months whose last trade before endDate is AFTER the release proxy: {len(post)}")
    for row in post:
        print("  post-release trade:", row["month"], row["last_trade_before_end"], ">", row["release_proxy"])
    print(f"months whose last trade before endDate is AFTER the nominal release date: {len(risky)}")
    for row in risky:
        print("  echo possible under the rule:", row["month"], row["last_trade_before_end"], ">", row["rule_date"])
    print(f"nominal release minus read trade (days): min {margins[0]}, median {margins[len(margins) // 2]}, max {margins[-1]}")
    print(f"{'month':>10} {'last trade before end':>26} {'release proxy':>26} {'trade-proxy':>11} {'rule-trade':>10}")
    for row in rows:
        print(
            f"{str(row['month']):>10} {str(row['last_trade_before_end']):>26} "
            f"{str(row['release_proxy']):>26} {row['trade_minus_proxy_days']:>11}"
        )


if __name__ == "__main__":
    main()
