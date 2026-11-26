"""Temperature-rank family: ordinal and binary ladders on the main case's variable.

The main case prices *level* ladders (which temperature bracket will a month
land in).  Polymarket also prices the *rank* of the same physical variable,
against the same truth source (NASA GISTEMP, Global Land-Ocean Temperature
Index):

    "2025 November 1st, 2nd, 3rd hottest on record?"     4-class ordinal ladder
    "November 2026 1st, 2nd, or 3rd hottest on record?"   4-class ordinal ladder (open)
    "2024 August hottest on record?"                      binary
    "2025 August second hottest on record?"               binary at a given rank
    "Where will 2026 rank among the hottest years on record?"  6-class ordinal ladder (open)
    "Will 2025 be the hottest year on record?"            binary
    "Will any month of 2026 be the hottest on record?"     binary (any month)

Because the outcome is a rank, the estimator changes from "which bracket" to
"which rank class": the realised outcome is an ordinal class and the score is
a multi-class Brier score over the legs.

Truth rule (settlement semantics, not hindsight): a month is ranked against
the same calendar month of all *prior* years only, because the contract
settles when GISTEMP first releases that month's value -- later years did not
exist at settlement time.  Ties take the best place, matching the contracts'
own tie rule ("it will qualify for the bracket it ties with").

Truth values come from the repository's cached GISTEMP vintage
(``data/reference/GLB.Ts+dSST.txt``); where the reconstructed first-release
series covers the month (``data/first_release/gistemp_first_release.csv``) the
first-release value is used instead, so that settlement semantics are matched
rather than the revised vintage.

Usage::

    python research/raw/temp_rank_family.py --out research/raw/temp_rank_family
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
PROXY = "http://127.0.0.1:7890"
UA = "course-eco-service-research/0.1 (+course project; contact: repository owner)"

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_INDEX = {name.lower(): i + 1 for i, name in enumerate(MONTHS)}
MONTH_NUMBER = "|".join(MONTHS)

# Titles appear in two orders: "2025 November 1st, 2nd, 3rd hottest on record?"
# and "November 2026 1st, 2nd, or 3rd hottest on record?".
RE_MONTH_ORDINAL = re.compile(
    rf"^(?:(?P<month_a>{MONTH_NUMBER})\s+(?P<year_a>\d{{4}})|(?P<year_b>\d{{4}})\s+(?P<month_b>{MONTH_NUMBER}))"
    r"\s+1st,\s*2nd,?\s*(?:and|or)?\s*3rd hottest on record\?$"
)
RE_YEAR_ORDINAL = re.compile(
    r"^Where will (?P<year>\d{4}) rank among the hottest years on record\?$"
)
RE_MONTH_BINARY = re.compile(
    rf"^(?:(?P<month_a>{MONTH_NUMBER})\s+(?P<year_a>\d{{4}})|(?P<year_b>\d{{4}})\s+(?P<month_b>{MONTH_NUMBER}))"
    r" hottest on record\?$"
)
RE_MONTH_BINARY_ALT = re.compile(
    rf"^Will (?P<year>\d{{4}}) have the hottest (?P<month>{MONTH_NUMBER}) on record\?$"
)
RE_MONTH_RANK_BINARY = re.compile(
    rf"^(?:(?P<month_a>{MONTH_NUMBER})\s+(?P<year_a>\d{{4}})|(?P<year_b>\d{{4}})\s+(?P<month_b>{MONTH_NUMBER}))"
    r" (?P<which>second|third) hottest on record\?$"
)
RE_YEAR_BINARY = re.compile(
    r"^Will (?P<year>\d{4}) be the (hottest|second hottest) year on record\?$"
)
RE_YEAR_THRESHOLD = re.compile(
    r"^Will NASA record (?P<year>\d{4}) as the hottest year on record\? "
    r"\((?P<threshold>-?\d+(?:\.\d+)?)°?C or higher\)$"
)
RE_ANY_MONTH = re.compile(r"^Will any month of (?P<year>\d{4}) be the hottest on record\?$")

SEARCH_QUERIES = [
    "hottest on record",
    "hottest month on record",
    "hottest year on record",
    "warmest year on record",
    "hottest year",
    "rank among the hottest",
    "1st hottest",
    "2nd hottest",
    "3rd hottest",
    "record warm",
    "hottest month",
    "heat record",
    "global temperature record",
    "temperature record",
    "hottest ever",
    "hottest January",
    "hottest February",
    "hottest March",
    "hottest April",
    "hottest May",
    "hottest June",
    "hottest July",
    "hottest August",
    "hottest September",
    "hottest October",
    "hottest November",
    "hottest December",
    "all-time high temperature records",
]

TOLERANCE = 0.15


# --- networking -----------------------------------------------------------
def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )


def get_json(url: str, timeout: int = 60) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with _opener().open(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", errors="replace"))


def search_events(query: str, limit: int = 100) -> list[dict[str, Any]]:
    url = f"{GAMMA}/public-search?q={urllib.parse.quote(query)}&limit={limit}"
    try:
        payload = get_json(url)
    except Exception as exc:  # pragma: no cover - network flake
        print(f"  ! search failed for {query!r}: {exc}")
        return []
    if isinstance(payload, list):
        return payload
    for key in ("events", "data", "results"):
        if isinstance(payload.get(key), list):
            return payload[key]
    return []


def price_history(token_id: str) -> list[dict[str, Any]]:
    url = f"{CLOB}/prices-history?market={token_id}&interval=max&fidelity=1440"
    try:
        payload = get_json(url)
    except Exception as exc:  # pragma: no cover - network flake
        print(f"  ! history failed for {token_id}: {exc}")
        return []
    if isinstance(payload, dict):
        history = payload.get("history") or []
    elif isinstance(payload, list):
        history = payload
    else:
        history = []
    return [h for h in history if isinstance(h, dict) and h.get("p") is not None]


def last_price_before(history: list[dict[str, Any]], cutoff_ts: float) -> float | None:
    best: tuple[float, float] | None = None
    for point in history:
        try:
            stamp = float(point.get("t"))
        except (TypeError, ValueError):
            continue
        if stamp >= cutoff_ts:
            continue
        if best is None or stamp > best[0]:
            best = (stamp, float(point["p"]))
    return best[1] if best else None


# --- truth ----------------------------------------------------------------
def load_gistemp() -> tuple[dict[tuple[int, int], float], dict[int, float]]:
    path = REPO / "data" / "reference" / "GLB.Ts+dSST.txt"
    monthly: dict[tuple[int, int], float] = {}
    annual: dict[int, float] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("*") or not line.strip():
            continue
        parts = line.split()
        if not parts or not parts[0].isdigit():
            continue
        year = int(parts[0])
        values: list[float] = []
        for token in parts[1:]:
            if re.match(r"^-?\d+$", token):
                values.append(int(token) / 100.0)
            elif values:
                break
        for index, value in enumerate(values[:12]):
            monthly[(year, index + 1)] = value
        if len(values) >= 13:
            annual[year] = values[12]
    return monthly, annual


def load_first_release() -> dict[tuple[int, int], float]:
    """Reconstructed first-release GISTEMP values (settlement semantics)."""
    path = REPO / "data" / "first_release" / "gistemp_first_release.csv"
    values: dict[tuple[int, int], float] = {}
    if not path.exists():
        return values
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = row.get("month_key") or ""
            try:
                year, month = key.split("-")
                values[(int(year), int(month))] = float(row["first_release_anomaly"])
            except (KeyError, ValueError):
                continue
    return values


def rank_among(values: list[float], value: float) -> int:
    """Descending rank (1 = highest); ties share the best place."""
    return 1 + sum(1 for other in values if other > value)


def monthly_rank(
    monthly: dict[tuple[int, int], float],
    first_release: dict[tuple[int, int], float],
    year: int,
    month: int,
) -> tuple[int | None, float | None, str]:
    """Rank of (year, month) among the same calendar month of all prior years."""
    source = monthly
    truth_kind = "current_vintage"
    if (year, month) in first_release:
        source = dict(monthly)
        source[(year, month)] = first_release[(year, month)]
        truth_kind = "first_release"
    if (year, month) not in source:
        return None, None, "unavailable"
    value = source[(year, month)]
    prior = [source[(y, month)] for y in range(1880, year) if (y, month) in source]
    return rank_among(prior, value), value, truth_kind


def annual_rank(
    annual: dict[int, float],
    year: int,
) -> tuple[int | None, float | None]:
    if year not in annual:
        return None, None
    value = annual[year]
    prior = [annual[y] for y in range(1880, year) if y in annual]
    return rank_among(prior, value), value


def monthly_class_climatology(
    monthly: dict[tuple[int, int], float],
    month: int,
    year: int,
    n_classes: int,
    start: int = 1951,
) -> list[float] | None:
    counts = [0] * n_classes
    total = 0
    for y in range(start, year):
        if (y, month) not in monthly:
            continue
        prior = [monthly[(yy, month)] for yy in range(1880, y) if (yy, month) in monthly]
        counts[min(rank_among(prior, monthly[(y, month)]), n_classes) - 1] += 1
        total += 1
    if not total:
        return None
    return [c / total for c in counts]


def annual_class_climatology(
    annual: dict[int, float],
    year: int,
    n_classes: int,
    start: int = 1951,
) -> list[float] | None:
    counts = [0] * n_classes
    total = 0
    for y in range(start, year):
        if y not in annual:
            continue
        prior = [annual[yy] for yy in range(1880, y) if yy in annual]
        counts[min(rank_among(prior, annual[y]), n_classes) - 1] += 1
        total += 1
    if not total:
        return None
    return [c / total for c in counts]


def monthly_binary_base_rate(
    monthly: dict[tuple[int, int], float],
    month: int,
    year: int,
    start: int = 1951,
) -> float | None:
    """Historical frequency of 'this calendar month was the hottest on record'."""
    hits = 0
    total = 0
    for y in range(start, year):
        if (y, month) not in monthly:
            continue
        prior = [monthly[(yy, month)] for yy in range(1880, y) if (yy, month) in monthly]
        if prior and monthly[(y, month)] > max(prior):
            hits += 1
        total += 1
    return hits / total if total else None


def annual_binary_base_rate(annual: dict[int, float], year: int, start: int = 1951) -> float | None:
    hits = 0
    total = 0
    for y in range(start, year):
        if y not in annual:
            continue
        prior = [annual[yy] for yy in range(1880, y) if yy in annual]
        if prior and annual[y] > max(prior):
            hits += 1
        total += 1
    return hits / total if total else None


# --- scoring --------------------------------------------------------------
def multiclass_brier(probs: list[float], realised: int) -> float:
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probs))


# --- family parsing -------------------------------------------------------
def parse_event(event: dict[str, Any]) -> dict[str, Any] | None:
    title = (event.get("title") or "").strip()
    match = RE_MONTH_ORDINAL.match(title)
    if match:
        month_name = match.group("month_a") or match.group("month_b")
        year = int(match.group("year_a") or match.group("year_b"))
        month = MONTH_INDEX.get(month_name.lower())
        if month:
            return {"kind": "month_ordinal", "title": title, "year": year,
                    "month": month, "period": f"{month_name} {year}"}
    match = RE_YEAR_ORDINAL.match(title)
    if match:
        return {"kind": "year_ordinal", "title": title, "year": int(match.group("year")),
                "month": None, "period": str(match.group("year"))}
    match = RE_MONTH_BINARY.match(title) or RE_MONTH_BINARY_ALT.match(title)
    if match:
        month_name = match.groupdict().get("month_a") or match.groupdict().get("month_b") or match.group("month")
        year = int(match.groupdict().get("year_a") or match.groupdict().get("year_b") or match.group("year"))
        month = MONTH_INDEX.get(month_name.lower())
        if month:
            return {"kind": "month_binary", "title": title, "year": year,
                    "month": month, "period": f"{month_name} {year}"}
    match = RE_MONTH_RANK_BINARY.match(title)
    if match:
        month_name = match.group("month_a") or match.group("month_b")
        year = int(match.group("year_a") or match.group("year_b"))
        month = MONTH_INDEX.get(month_name.lower())
        if month:
            rank = {"second": 2, "third": 3}[match.group("which")]
            return {"kind": "month_rank_binary", "title": title, "year": year,
                    "month": month, "target_rank": rank,
                    "period": f"{month_name} {year}"}
    match = RE_YEAR_BINARY.match(title)
    if match:
        rank = 1 if match.group(2) == "hottest" else 2
        return {"kind": "year_rank_binary", "title": title, "year": int(match.group("year")),
                "month": None, "target_rank": rank, "period": str(match.group("year"))}
    match = RE_YEAR_THRESHOLD.match(title)
    if match:
        return {"kind": "year_threshold", "title": title, "year": int(match.group("year")),
                "month": None, "threshold": float(match.group("threshold")), "period": str(match.group("year"))}
    match = RE_ANY_MONTH.match(title)
    if match:
        return {"kind": "any_month_binary", "title": title, "year": int(match.group("year")),
                "month": None, "period": str(match.group("year"))}
    return None


def class_legs(event: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per class market of a negRisk event.

    The temperature-rank family is a negRisk *multi-binary* event: every rank
    claim ("1st hottest", "2nd hottest", ...) is its own Yes/No market.  The
    class distribution therefore lives in the Yes prices across the class
    markets, and the coherence gate is the partition check |sum - 1| <= tol.
    Single-binary events keep one entry with class None.
    """
    markets = event.get("markets") or []
    out: list[dict[str, Any]] = []
    for index, market in enumerate(markets):
        tokens = market.get("clobTokenIds")
        prices = market.get("outcomePrices")
        if isinstance(tokens, str):
            tokens = json.loads(tokens)
        if isinstance(prices, str):
            prices = json.loads(prices)
        if not tokens:
            continue
        group = market.get("groupItemTitle")
        label = str(group) if group else str(market.get("question") or "")
        settled_yes = float(prices[0]) if prices else None
        cls = class_from_label(label) if len(markets) > 1 else None
        if cls is None and len(markets) > 1:
            # Some events label the bottom class only "Lower"; the class is
            # then the last one, and the position is the fallback.
            text = f"{label} {market.get('question') or ''}".lower()
            cls = len(markets) if "lower" in text else index + 1
        out.append({
            "label": label,
            "question": market.get("question"),
            "tokens": list(tokens),
            "token": tokens[0],
            "settled_price": settled_yes,
            "class": cls,
        })
    return out


def class_from_label(label: str) -> int | None:
    """Map a ladder leg label to its ordinal class (1-based)."""
    text = label.strip().lower()
    match = re.match(r"^(\d+)", text)
    if match:
        return int(match.group(1))
    for word, value in (("first", 1), ("second", 2), ("third", 3), ("fourth", 4), ("fifth", 5), ("sixth", 6)):
        if text.startswith(word):
            return value
    return None


def resolved_class(
    legs: list[dict[str, Any]],
    ordinal: bool,
) -> tuple[int | None, str]:
    """Class the market itself resolved to, read from the settlement prices."""
    settled = [
        (leg["settled_price"], leg.get("class"), leg["label"])
        for leg in legs
        if leg.get("settled_price") is not None
    ]
    if not settled:
        return None, ""
    price, cls, label = max(settled, key=lambda item: item[0])
    if ordinal:
        if cls is None:
            return None, label
        return cls - 1, label
    return (0 if price >= 0.5 else 1), label


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="research/raw/temp_rank_family", type=Path)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    print("scanning Polymarket for temperature-rank markets ...")
    seen: dict[str, dict[str, Any]] = {}
    for query in SEARCH_QUERIES:
        for event in search_events(query):
            slug = event.get("slug") or event.get("id")
            if slug and str(slug) not in seen:
                seen[str(slug)] = event
        time.sleep(0.25)
    print(f"  {len(seen)} unique events retrieved")

    parsed = []
    for event in seen.values():
        info = parse_event(event)
        if info:
            info["event"] = event
            parsed.append(info)
    parsed.sort(key=lambda x: (x["kind"], x["period"]))
    print(f"  {len(parsed)} events match the temperature-rank family")
    for info in parsed:
        event = info["event"]
        print(f"    [{info['kind']:>18}] {info['period']:>16} | vol={float(event.get('volume') or 0):>12,.0f} | {info['title'][:64]}")

    monthly, annual = load_gistemp()
    first_release = load_first_release()

    rows: list[dict[str, Any]] = []
    for info in parsed:
        event = info["event"]
        market = (event.get("markets") or [{}])[0]
        legs = class_legs(event)
        if not legs:
            continue
        n_legs = len(legs)
        ordinal = n_legs > 1 and all(leg["class"] is not None for leg in legs)
        if ordinal:
            legs.sort(key=lambda leg: leg["class"])
        leg_classes = [leg["class"] for leg in legs]
        end_date = market.get("endDate") or event.get("endDate")
        closed = bool(market.get("closed", event.get("closed")))
        cutoff_ts = None
        if end_date:
            try:
                cutoff_ts = datetime.fromisoformat(str(end_date).replace("Z", "+00:00")).timestamp()
            except ValueError:
                cutoff_ts = None
        volume = float(event.get("volume") or 0)
        kind = info["kind"]

        # Earliest possible GISTEMP release of the target value: the monthly
        # table lands between the 8th and the 14th of the following month, so
        # the 8th is the conservative bound for an honest forecast reading.
        release_cutoff_ts: float | None = None
        if kind in ("month_ordinal", "month_binary", "month_rank_binary"):
            target_month = info["month"]
            next_year = info["year"] + (1 if target_month == 12 else 0)
            next_month = 1 if target_month == 12 else target_month + 1
            release_cutoff_ts = datetime(next_year, next_month, 8, tzinfo=timezone.utc).timestamp()
        elif kind in ("year_ordinal", "year_rank_binary", "year_threshold", "any_month_binary"):
            release_cutoff_ts = datetime(info["year"] + 1, 1, 8, tzinfo=timezone.utc).timestamp()

        histories: list[list[list[dict[str, Any]]]] = []
        for leg in legs:
            leg_histories = [price_history(leg["tokens"][0])]
            if not ordinal and len(leg["tokens"]) > 1:
                leg_histories.append(price_history(leg["tokens"][1]))
            histories.append(leg_histories)
            time.sleep(0.12)

        def price_vectors(cutoff: float | None) -> list[list[float | None]]:
            """Per leg [Yes] for class markets, [Yes, No] for binaries."""
            vectors: list[list[float | None]] = []
            for leg_histories in histories:
                vector: list[float | None] = []
                for history in leg_histories:
                    if cutoff is not None:
                        vector.append(last_price_before(history, cutoff))
                    elif history:
                        vector.append(float(history[-1]["p"]))
                    else:
                        vector.append(None)
                vectors.append(vector)
            return vectors

        # Two readings.  "settle" is the last trade strictly before the
        # contract's end date and can already contain the settlement print
        # (an optimistic reading).  "release" is the last trade strictly
        # before the earliest possible GISTEMP release of the target value,
        # i.e. an honest forecast reading.
        vectors_settle = price_vectors(cutoff_ts)
        vectors_release = price_vectors(release_cutoff_ts)
        prices_settle = [vector[0] for vector in vectors_settle]
        prices_release = [vector[0] for vector in vectors_release]
        prices = prices_settle
        price_sum = sum(
            p for vector in vectors_settle for p in vector if p is not None
        )
        coherent = all(
            p is not None for vector in vectors_settle for p in vector
        ) and abs(price_sum - 1.0) <= TOLERANCE

        # ---- truth ------------------------------------------------------
        truth_rank: int | None = None
        truth_value: float | None = None
        truth_kind = ""
        realised: int | None = None
        climatology: list[float] | None = None

        kind = info["kind"]
        if kind == "month_ordinal":
            truth_rank, truth_value, truth_kind = monthly_rank(monthly, first_release, info["year"], info["month"])
            if truth_rank is not None:
                realised = min(truth_rank, n_legs) - 1
            climatology = monthly_class_climatology(monthly, info["month"], info["year"], n_legs)
        elif kind == "year_ordinal":
            truth_rank, truth_value = annual_rank(annual, info["year"])
            truth_kind = "current_vintage"
            if truth_rank is not None:
                realised = min(truth_rank, n_legs) - 1
            climatology = annual_class_climatology(annual, info["year"], n_legs)
        elif kind == "month_binary":
            truth_rank, truth_value, truth_kind = monthly_rank(monthly, first_release, info["year"], info["month"])
            realised = 0 if truth_rank == 1 else 1
            base = monthly_binary_base_rate(monthly, info["month"], info["year"])
            climatology = [1 - base, base] if base is not None else None
        elif kind == "month_rank_binary":
            truth_rank, truth_value, truth_kind = monthly_rank(monthly, first_release, info["year"], info["month"])
            realised = 0 if truth_rank == info["target_rank"] else 1
            base = monthly_binary_base_rate(monthly, info["month"], info["year"])
            climatology = [1 - base, base] if base is not None else None
        elif kind == "year_rank_binary":
            truth_rank, truth_value = annual_rank(annual, info["year"])
            truth_kind = "current_vintage"
            realised = 0 if truth_rank == info["target_rank"] else 1
            base = annual_binary_base_rate(annual, info["year"])
            climatology = [1 - base, base] if base is not None else None
        elif kind == "year_threshold":
            truth_value = annual.get(info["year"])
            truth_kind = "current_vintage"
            realised = 0 if truth_value is not None and truth_value >= info["threshold"] else 1
            climatology = None
        elif kind == "any_month_binary":
            truth_kind = "current_vintage"
            hits = []
            for month in range(1, 13):
                rank, value, _ = monthly_rank(monthly, first_release, info["year"], month)
                if rank == 1 and value is not None:
                    hits.append(month)
            realised = 0 if hits else 1
            climatology = None

        resolved, resolved_label = resolved_class(legs, ordinal)
        truth_matches_resolution = (
            "" if (resolved is None or realised is None)
            else bool(resolved == realised)
        )

        row: dict[str, Any] = {
            "kind": kind,
            "title": info["title"],
            "period": info["period"],
            "year": info["year"],
            "month": info["month"] if info["month"] else "",
            "closed": closed,
            "end_date": end_date,
            "volume": volume,
            "n_legs": n_legs,
            "leg_labels": "|".join(leg["label"] for leg in legs),
            "leg_classes": "|".join("" if c is None else str(c) for c in leg_classes),
            "structure": "negRisk class markets" if ordinal else "binary",
            "prices": "|".join("" if p is None else f"{p:.6f}" for p in prices_settle),
            "prices_release": "|".join("" if p is None else f"{p:.6f}" for p in prices_release),
            "release_cutoff": (
                datetime.fromtimestamp(release_cutoff_ts, tz=timezone.utc).isoformat()
                if release_cutoff_ts else ""
            ),
            "price_sum": round(price_sum, 6),
            "coherent": coherent,
            "price_sum_settle": "",
            "coherent_settle": "",
            "price_sum_release": "",
            "coherent_release": "",
            "market_brier_settle": "",
            "market_brier_release": "",
            "truth_kind": truth_kind,
            "truth_rank": truth_rank if truth_rank is not None else "",
            "truth_value": truth_value if truth_value is not None else "",
            "realised_class": realised if realised is not None else "",
            "resolved_class": resolved if resolved is not None else "",
            "resolved_label": resolved_label,
            "truth_matches_resolution": truth_matches_resolution,
            "market_brier": "",
            "climatology_brier": "",
            "market_beats_climatology": "",
            "release_beats_climatology": "",
        }

        def score(vectors: list[list[float | None]]) -> tuple[float | None, bool, float | None]:
            flat = [p for vector in vectors for p in vector]
            if not all(p is not None for p in flat):
                return None, False, None
            total = sum(flat)
            if abs(total - 1.0) > TOLERANCE:
                return None, False, round(total, 6)
            if ordinal:
                probs = [float(vector[0]) for vector in vectors]
                prob_sum = sum(probs)
                probs = [p / prob_sum for p in probs]
            else:
                probs = [float(p) for p in flat]
            return round(multiclass_brier(probs, realised), 6), True, round(total, 6)

        if realised is not None:
            settle_brier, settle_coherent, settle_sum = score(vectors_settle)
            release_brier, release_coherent, release_sum = score(vectors_release)
            row["price_sum_settle"] = settle_sum if settle_sum is not None else ""
            row["coherent_settle"] = settle_coherent
            row["market_brier_settle"] = settle_brier if settle_brier is not None else ""
            row["price_sum_release"] = release_sum if release_sum is not None else ""
            row["coherent_release"] = release_coherent
            row["market_brier_release"] = release_brier if release_brier is not None else ""
            if climatology:
                clim = round(multiclass_brier(climatology, realised), 6)
                row["climatology_brier"] = clim
                if settle_brier is not None:
                    row["market_beats_climatology"] = bool(settle_brier < clim)
                if release_brier is not None:
                    row["release_beats_climatology"] = bool(release_brier < clim)
        rows.append(row)
        print(f"    {info['period']:>16} [{kind:>18}] settle_sum={row['price_sum_settle']} "
              f"brier_settle={row['market_brier_settle']} brier_release={row['market_brier_release']} "
              f"rank={truth_rank} class={realised} clim={row['climatology_brier']}")

    if rows:
        with (out_dir / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _mean(values: list[float]) -> float | None:
        return sum(values) / len(values) if values else None

    scored = [r for r in rows if r["market_brier_settle"] != ""]
    scored_release = [r for r in rows if r["market_brier_release"] != ""]
    by_kind: dict[str, dict[str, Any]] = {}
    for kind in sorted({r["kind"] for r in rows}):
        subset = [r for r in rows if r["kind"] == kind]
        scored_subset = [r for r in subset if r["market_brier_settle"] != ""]
        release_subset = [r for r in subset if r["market_brier_release"] != ""]
        by_kind[kind] = {
            "contracts": len(subset),
            "closed": sum(1 for r in subset if r["closed"]),
            "coherent": sum(1 for r in subset if r["coherent"]),
            "coherent_release": sum(1 for r in subset if r["coherent_release"]),
            "scored": len(scored_subset),
            "scored_release": len(release_subset),
            "mean_market_brier_settle": _mean([float(r["market_brier_settle"]) for r in scored_subset]),
            "mean_market_brier_release": _mean([float(r["market_brier_release"]) for r in release_subset]),
            "mean_climatology_brier": _mean([float(r["climatology_brier"]) for r in scored_subset if r["climatology_brier"] != ""]),
            "beats_climatology": sum(1 for r in scored_subset if r["market_beats_climatology"] is True),
            "release_beats_climatology": sum(1 for r in release_subset if r["release_beats_climatology"] is True),
            "volume": sum(r["volume"] for r in subset),
        }

    summary = {
        "events_scanned": len(seen),
        "family_events": len(parsed),
        "rows": len(rows),
        "closed_rows": sum(1 for r in rows if r["closed"]),
        "coherent_rows": sum(1 for r in rows if r["coherent"]),
        "coherent_rows_release": sum(1 for r in rows if r["coherent_release"]),
        "scored_rows": len(scored),
        "scored_rows_release": len(scored_release),
        "mean_market_brier_settle": _mean([float(r["market_brier_settle"]) for r in scored]),
        "mean_market_brier_release": _mean([float(r["market_brier_release"]) for r in scored_release]),
        "mean_climatology_brier": _mean([float(r["climatology_brier"]) for r in scored if r["climatology_brier"] != ""]),
        "market_beats_climatology": sum(1 for r in scored if r["market_beats_climatology"] is True),
        "release_beats_climatology": sum(1 for r in scored_release if r["release_beats_climatology"] is True),
        "resolution_checked": sum(1 for r in rows if r["truth_matches_resolution"] != ""),
        "resolution_reproduced": sum(1 for r in rows if r["truth_matches_resolution"] is True),
        "total_volume": sum(r["volume"] for r in rows),
        "by_kind": by_kind,
        "tolerance": TOLERANCE,
        "truth_source": "data/reference/GLB.Ts+dSST.txt (GISTEMP vintage) + data/first_release/gistemp_first_release.csv",
        "truth_rule": (
            "A month is ranked against the same calendar month of prior years "
            "only (settlement semantics: later years did not exist when GISTEMP "
            "released the value). Ties take the best place."
        ),
        "readings": {
            "settle": "last trade strictly before the contract end date (may contain the settlement print)",
            "release": "last trade strictly before the earliest possible GISTEMP release of the target value (8th of the following month; 8 January for annual values)",
        },
        "note": (
            "Ordinal ladders are scored with a multi-class Brier score over the "
            "legs; binaries with the two-class form. The climatology baseline "
            "is the historical rank-class distribution (or event base rate) "
            "for the same calendar month / year."
        ),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
