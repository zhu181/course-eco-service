"""Fetch the US GDP deflator (FRED GDPDEF) and compute the 2010 -> 2025 factor.

Used to put the NGFS shadow-price bands (quoted in US$2010/tCO2) on the same
price vintage as the observed EU ETS auction average (2025 USD).

Evidence:
    https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPDEF
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CACHE = REPO / "data" / "reference" / "fred_gdpdef_quarterly.csv"
URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPDEF"
    "&cosd=2009-01-01&coed=2026-12-31"
)


def fetch_gdpdef(force_download: bool = False, path: Path = CACHE) -> list[tuple[str, float]]:
    """Return the quarterly GDP deflator index (2005=100) as (date, value) pairs."""
    if path.exists() and not force_download:
        with path.open(encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
        return [(row[0], float(row[1])) for row in rows[1:] if row and row[1] not in ("", ".")]

    with urllib.request.urlopen(URL, timeout=60) as response:
        payload = response.read().decode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")
    rows = list(csv.reader(io.StringIO(payload)))
    return [(row[0], float(row[1])) for row in rows[1:] if row and row[1] not in ("", ".")]


def deflator_factor(series: list[tuple[str, float]], base_year: int, target_year: int) -> dict:
    """Annual-average deflator ratio target/base (a price-level ratio, e.g. 1.42)."""
    def annual(year: int) -> float:
        values = [value for date, value in series if date.startswith(str(year))]
        if not values:
            raise ValueError(f"no observations for {year}")
        return sum(values) / len(values)

    base = annual(base_year)
    target = annual(target_year)
    return {
        "base_year": base_year,
        "target_year": target_year,
        "base_index": round(base, 4),
        "target_index": round(target, 4),
        "factor": round(target / base, 4),
        "source": "FRED GDPDEF (US GDP implicit price deflator, 2005=100), annual average of quarters",
        "url": URL,
    }


if __name__ == "__main__":
    series = fetch_gdpdef()
    info = deflator_factor(series, 2010, 2025)
    print(json.dumps(info, indent=1))
    for year in (2010, 2024, 2025):
        picked = [(date, value) for date, value in series if date.startswith(str(year))]
        print(year, picked)
