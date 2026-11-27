"""Cache the rule text of the water-level contract family.

The resolution source only tells you where the truth lives; the contract text
tells you what is being settled (which gauge, which datum, what counts as
"normal levels", which reference value).  This script pulls the Gamma event
records for the water-level events found in the census and stores the rule
descriptions, so the truth replay uses the contract's own definition instead
of an assumed one.

Usage::

    python research/raw/water_level_contracts.py
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))

EVENT_SLUGS = [
    "lowest-great-salt-lake-elevation-in-2026",
    "how-low-will-lake-powell-drop-1786980780361",
    "when-will-the-rhine-river-return-to-normal-levels-20260906",
    "when-will-the-rhine-river-return-to-normal-levels-1786402709329",
    "when-will-the-rhine-river-return-to-normal-levels",
    "when-will-the-danube-river-return-to-normal-levels-20260807212534133",
]


def get(url: str) -> bytes:
    with OPENER.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as resp:
        return resp.read()


def clean(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"</p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&quot;", '"').replace("&#x27;", "'").replace("&amp;", "&").replace("&nbsp;", " ")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def main() -> None:
    out = {}
    for slug in EVENT_SLUGS:
        raw = get(f"https://gamma-api.polymarket.com/events?slug={urllib.parse.quote(slug)}")
        events = json.loads(raw)
        if not events:
            out[slug] = {"error": "no event"}
            print(f"{slug}: no event")
            continue
        ev = events[0]
        markets = []
        for m in ev.get("markets", []):
            prices = m.get("outcomePrices")
            if isinstance(prices, str):
                try:
                    prices = json.loads(prices)
                except Exception:  # noqa: BLE001
                    prices = [prices]
            toks = m.get("clobTokenIds")
            if isinstance(toks, str):
                try:
                    toks = json.loads(toks)
                except Exception:  # noqa: BLE001
                    toks = [toks]
            markets.append(
                {
                    "question": m.get("question"),
                    "group_item_title": m.get("groupItemTitle"),
                    "outcomes": m.get("outcomes"),
                    "outcome_prices": prices,
                    "clob_token_ids": toks,
                    "end_date": m.get("endDate"),
                    "start_date": m.get("startDate"),
                    "created_at": m.get("createdAt"),
                    "uma_end_date": m.get("umaEndDate"),
                    "uma_resolution_status": m.get("umaResolutionStatus"),
                    "closed_time": m.get("closedTime"),
                    "resolution_source": m.get("resolutionSource"),
                    "volume": m.get("volume"),
                    "liquidity": m.get("liquidity"),
                    "best_bid": m.get("bestBid"),
                    "best_ask": m.get("bestAsk"),
                    "last_trade_price": m.get("lastTradePrice"),
                    "description": clean(m.get("description") or ""),
                }
            )
        out[slug] = {
            "title": ev.get("title"),
            "end_date": ev.get("endDate"),
            "closed": ev.get("closed"),
            "description": clean(ev.get("description") or ""),
            "markets": markets,
        }
        print(f"{slug}: {len(markets)} markets, title={ev.get('title')}")

    path = "research/raw/water_level_contracts.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
