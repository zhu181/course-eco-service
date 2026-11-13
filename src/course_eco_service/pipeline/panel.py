"""Turn a frozen Polymarket snapshot into an analysis-ready panel.

PROTOTYPE (ticket 04). Reads only ``data/raw/<timestamp>/`` and writes a flat
CSV plus a small JSON summary of what the panel contains.

    python -m course_eco_service.pipeline.panel --snapshot data/raw/<stamp>

The panel has one row per ladder leg and month:

    event_slug, event_title, month, leg_label, lower, upper,
    last_price, best_bid, best_ask, volume, liquidity,
    hist_points, hist_start, hist_end, resolution_source
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from course_eco_service.pipeline.buckets import parse_bucket

# Bracket labels look like "<1.35ºC", "1.35-1.40ºC", ">1.49ºC".
_NUMBER = r"(\d+(?:\.\d+)?)"
_LOWER_ONLY = re.compile(rf"<\s*{_NUMBER}")
_RANGE = re.compile(rf"{_NUMBER}\s*(?:-|to|–|—)\s*{_NUMBER}")
_UPPER_ONLY = re.compile(rf">\s*{_NUMBER}")


def parse_bracket(label: str) -> tuple[float | None, float | None]:
    """Parse a bracket label into (lower, upper) bounds; None means open.

    Delegates to the shared helper so temperature ladders ("<1.35ºC") and
    count ladders ("1-3", "7+") behave identically.
    """
    return parse_bucket(label)


def latest_price(history: list[dict[str, float]]) -> float | None:
    if not history:
        return None
    return history[-1]["p"]


def _mid(market: dict[str, Any]) -> float | None:
    """Mid price of an open leg from its CLOB quotes."""
    bid, ask = market.get("bestBid"), market.get("bestAsk")
    if bid is None or ask is None:
        return None
    return (float(bid) + float(ask)) / 2


def _spread(market: dict[str, Any]) -> float | None:
    """Bid-ask spread of an open leg; None for settled legs."""
    bid, ask = market.get("bestBid"), market.get("bestAsk")
    if bid is None or ask is None:
        return None
    return float(ask) - float(bid)


def outcome_prices(market: dict[str, Any]) -> tuple[float | None, float | None]:
    """Return (yes_price, no_price) from Gamma's outcomePrices field.

    ``outcomePrices`` is a JSON-encoded string. For settled legs this is the
    reliable price: the CLOB ``bestBid``/``bestAsk``/``lastTradePrice`` fields
    are garbage once a market settles (they read 1.00).
    """
    raw = market.get("outcomePrices")
    if isinstance(raw, str):
        try:
            values = json.loads(raw)
        except json.JSONDecodeError:
            return None, None
    elif isinstance(raw, list):
        values = raw
    else:
        return None, None
    if not values:
        return None, None
    yes = float(values[0])
    no = float(values[1]) if len(values) > 1 else None
    return yes, no


def build_rows(events: list[dict[str, Any]], histories: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for event in events:
        title = event.get("title", "")
        month = title.replace(" Temperature Increase (ºC)", "").strip()
        for market in event.get("markets", []):
            label = market.get("groupItemTitle") or ""
            lower, upper = parse_bracket(label)
            history = histories.get(str(market.get("id")), []) or []
            closed = bool(market.get("closed"))
            yes_price, no_price = outcome_prices(market)
            rows.append(
                {
                    "event_slug": event.get("slug"),
                    "event_title": title,
                    "month": month,
                    "leg_label": label,
                    "lower": lower,
                    "upper": upper,
                    "closed": closed,
                    # Quote source rules:
                    #   open leg    -> mid of best bid/ask
                    #   settled leg -> Gamma outcomePrices (CLOB quotes are stale)
                    "mid": None if closed else _mid(market),
                    "snapshot_price_yes": yes_price,
                    "snapshot_price_no": no_price,
                    "best_bid": None if closed else market.get("bestBid"),
                    "best_ask": None if closed else market.get("bestAsk"),
                    "spread": None if closed else _spread(market),
                    "last_history_price": latest_price(history),
                    "volume": market.get("volume"),
                    "liquidity": market.get("liquidity"),
                    "hist_points": len(history),
                    "hist_start": datetime.fromtimestamp(history[0]["t"], timezone.utc).isoformat() if history else None,
                    "hist_end": datetime.fromtimestamp(history[-1]["t"], timezone.utc).isoformat() if history else None,
                    "resolution_source": market.get("resolutionSource") or "",
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", default="data/processed", type=Path)
    args = parser.parse_args()

    events = json.loads((args.snapshot / "events.json").read_text(encoding="utf-8"))
    histories = json.loads((args.snapshot / "histories.json").read_text(encoding="utf-8"))
    rows = build_rows(events, histories)

    args.out.mkdir(parents=True, exist_ok=True)
    panel_path = args.out / "ladder_panel.csv"
    fieldnames = list(rows[0].keys()) if rows else []
    with panel_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "snapshot": str(args.snapshot),
        "rows": len(rows),
        "events": len(events),
        "legs_with_history": sum(1 for row in rows if row["hist_points"]),
        "months": sorted({row["month"] for row in rows}),
        "unparsed_bracket_labels": sorted(
            {row["leg_label"] for row in rows if row["lower"] is None and row["upper"] is None}
        ),
    }
    (args.out / "panel_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
