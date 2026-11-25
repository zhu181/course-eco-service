"""Sensitivity of the price-coherence gate across every family we measured.

The gate is only useful if its tolerance is not doing hidden work.  This
script applies one definition (``research/raw/price_coherence.py``) to all
five families whose leg prices we have stored, at the three tolerances the
ticket asks for (0.05 / 0.15 / 0.30), and checks the main case explicitly
rather than assuming it.

Outputs
    research/raw/price_coherence_sensitivity.csv   one row per contract
    research/raw/price_coherence_sensitivity_summary.json

Usage
    python research/raw/price_coherence_sensitivity.py
"""

from __future__ import annotations

import csv
import json
import os
import sys
from statistics import median

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from price_coherence import (  # noqa: E402
    DEFAULT_TOLERANCE,
    SENSITIVITY_THRESHOLDS,
    Coherence,
    coherence_from_sum,
    family_summary,
)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "research", "raw")


def _read_csv(name: str) -> list[dict]:
    with open(os.path.join(RAW, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _num(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def temperature_family() -> tuple[list[Coherence], list[dict]]:
    """The published main case: 31 monthly temperature ladders."""
    path = os.path.join(ROOT, "data", "processed", "implied_scores.csv")
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    verdicts = []
    out = []
    for r in rows:
        v = coherence_from_sum(
            float(r["raw_price_sum"]),
            n_legs=int(r["legs"]),
            note=f"temperature main case, month {r['month']}",
        )
        verdicts.append(v)
        out.append(
            {
                "family": "temperature_main_case",
                "event": r["month"],
                "source_file": "data/processed/implied_scores.csv",
                **v.as_row(),
            }
        )
    return verdicts, out


def precip_family() -> tuple[list[Coherence], list[dict]]:
    rows = [r for r in _read_csv("precip_city_panel_scores.csv") if r["settled"] in ("True", "true", "1")]
    verdicts, out = [], []
    for r in rows:
        month = r["month"]
        label = f"{r['city']} {r['year']}-{month}"
        v = coherence_from_sum(
            float(r["raw_price_sum"]),
            n_legs=int(r["legs"]),
            volume=_num(r["volume"]),
            note=label,
        )
        verdicts.append(v)
        out.append(
            {
                "family": "precip_city_monthly",
                "event": label,
                "source_file": "research/raw/precip_city_panel_scores.csv",
                **v.as_row(),
            }
        )
    return verdicts, out


def drought_family() -> tuple[list[Coherence], list[dict]]:
    rows = _read_csv("drought_market_diagnostics.csv")
    verdicts, out = [], []
    for r in rows:
        v = coherence_from_sum(
            float(r["price_sum"]),
            n_legs=int(r["legs"]),
            legs_with_book=int(r["legs_with_book"]),
            legs_with_volume=int(r["legs_with_volume"]),
            volume=_num(r["event_volume"]),
            note=r["event_title"][:80],
        )
        verdicts.append(v)
        out.append(
            {
                "family": f"drought_{r['family']}",
                "event": r["event_title"][:80],
                "source_file": "research/raw/drought_market_diagnostics.csv",
                **v.as_row(),
            }
        )
    return verdicts, out


def _gamma_event(slug: str) -> dict | None:
    """Fetch one event from the public Gamma API (no key needed)."""
    import urllib.request

    url = f"https://gamma-api.polymarket.com/events?slug={slug}"
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"})
    )
    try:
        with opener.open(
            urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=45
        ) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None
    return data[0] if isinstance(data, list) and data else None


def earthquake_book_depth(slugs: list[str]) -> dict[str, dict]:
    """Current quoted legs and volume per event, cached on disk.

    The book depth is a *live* snapshot, the same convention the drought
    diagnostics used: it says how quotable the ladder is, not what the book
    looked like at settlement.
    """
    cache_path = os.path.join(RAW, "earthquake_book_snapshot.json")
    cache: dict[str, dict] = {}
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as fh:
            cache = json.load(fh)
    for slug in slugs:
        if slug in cache:
            continue
        event = _gamma_event(slug)
        if not event:
            continue
        markets = event.get("markets", [])
        cache[slug] = {
            "legs_with_book": sum(
                1 for m in markets if _num(m.get("bestBid")) and _num(m.get("bestAsk"))
            ),
            "legs": len(markets),
            "volume": _num(event.get("volume")),
        }
    with open(cache_path, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, ensure_ascii=False, indent=1)
    return cache


def earthquake_family() -> tuple[list[Coherence], list[dict]]:
    rows = [r for r in _read_csv("earthquake_weekly_replay.csv") if r["raw_price_sum"]]
    book = earthquake_book_depth([r["event_slug"] for r in rows if r.get("event_slug")])
    verdicts, out = [], []
    for r in rows:
        key = f"M{r['threshold']}|{r['window']}"
        snap = book.get(r.get("event_slug", ""), {})
        v = coherence_from_sum(
            float(r["raw_price_sum"]),
            n_legs=int(r["legs"]),
            legs_with_book=snap.get("legs_with_book"),
            volume=_num(r["event_volume"]) or snap.get("volume"),
            note=key,
        )
        verdicts.append(v)
        out.append(
            {
                "family": "earthquake_weekly_count",
                "event": key,
                "source_file": "research/raw/earthquake_weekly_replay.csv",
                **v.as_row(),
            }
        )
    return verdicts, out


def water_level_family() -> tuple[list[Coherence], list[dict]]:
    rows = _read_csv("water_level_truth_replay.csv")
    events: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        events.setdefault((r["family"], r["event_id"]), []).append(r)
    verdicts, out = [], []
    for (family, event_id), legs in events.items():
        prices = [float(l["price_yes"]) for l in legs if l["price_yes"] not in ("", None)]
        if not prices:
            continue
        v = coherence_from_sum(
            sum(prices),
            n_legs=len(prices),
            note=family,
        )
        verdicts.append(v)
        out.append(
            {
                "family": family,
                "event": event_id[:70],
                "source_file": "research/raw/water_level_truth_replay.csv",
                **v.as_row(),
            }
        )
    return verdicts, out


def main() -> None:
    families = {
        "temperature_main_case": temperature_family,
        "precip_city_monthly": precip_family,
        "drought": drought_family,
        "earthquake_weekly_count": earthquake_family,
        "water_level": water_level_family,
    }

    rows: list[dict] = []
    summary: dict = {
        "generated_at": "2026-11-26",
        "tolerances": list(SENSITIVITY_THRESHOLDS),
        "working_tolerance": DEFAULT_TOLERANCE,
        "families": {},
    }
    for name, loader in families.items():
        verdicts, out = loader()
        rows.extend(out)
        summary["families"][name] = family_summary(verdicts)

    temp = summary["families"]["temperature_main_case"]
    summary["main_case_check"] = {
        "source": "data/processed/implied_scores.csv",
        "contracts": temp["contracts"],
        "max_deviation": temp["max_deviation"],
        "coherent_at_0.15": temp["coherent_0.15"],
        "verdict": (
            "the published main case is unaffected by the gate"
            if temp["coherent_0.15"] == temp["contracts"]
            else "the main case is affected by the gate and needs a re-read"
        ),
    }

    out_csv = os.path.join(RAW, "price_coherence_sensitivity.csv")
    fields = list(rows[0].keys())
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    with open(os.path.join(RAW, "price_coherence_sensitivity_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)

    print(f"wrote {out_csv} ({len(rows)} contracts)")
    for name, s in summary["families"].items():
        print(
            f"  {name:26s} n={s['contracts']:3d} "
            f"coherent@0.05={s.get('coherent_0.05', 0):3d} "
            f"@0.15={s.get('coherent_0.15', 0):3d} "
            f"@0.3={s.get('coherent_0.3', 0):3d} "
            f"median|dev|={s['median_deviation']:.4f} max={s['max_deviation']:.4f}"
        )
    print(json.dumps(summary["main_case_check"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
