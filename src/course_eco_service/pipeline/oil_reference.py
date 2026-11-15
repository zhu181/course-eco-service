"""Public reference series for the energy-price leg (phase 2, ticket 01).

The second phase replaces the constant external carbon shadow price by a
function of a policy/energy-transition scenario. The scenario weights come
from an auditable public oil series, because the Polymarket oil ladders
could not be audited against a free public series (see
``research/energy-price-leg-admission.md``).

The series used here is the EIA monthly front-month crude oil futures
settlement (Cushing, OK Crude Oil Future Contract 1, ``RCLC1``), the closest
free public proxy to the CME CL settlement that the Polymarket ladders
resolve against::

    https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m

The file is cached under ``data/reference/eia_rclc1_monthly.csv`` so that the
pipeline replays offline.

Usage::

    python -m course_eco_service.pipeline.oil_reference [--force-download]
"""

from __future__ import annotations

import argparse
import csv
import re
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CACHE = REPO / "data" / "reference" / "eia_rclc1_monthly.csv"
EIA_URL = "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rclc1&f=m"
USER_AGENT = "course-eco-service-research/0.1"


def fetch_eia_monthly_html() -> str:
    """Download the EIA monthly RCLC1 page."""
    request = urllib.request.Request(EIA_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", "replace")


def parse_eia_monthly_html(html: str) -> list[tuple[str, float]]:
    """Parse the year-by-month table into ``(YYYY-MM, price)`` pairs."""
    series: list[tuple[str, float]] = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [
            re.sub(r"<[^>]+>", "", cell).replace("&nbsp;", " ").strip()
            for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)
        ]
        if not cells or not re.fullmatch(r"\d{4}", cells[0]):
            continue
        year = cells[0]
        for month, cell in enumerate(cells[1:13], start=1):
            value = cell.strip()
            if not value:
                continue
            try:
                price = float(value)
            except ValueError:
                continue
            series.append((f"{year}-{month:02d}", price))
    return series


def write_cache(series: list[tuple[str, float]], path: Path = CACHE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["month", "cl_settlement_usd_per_bbl", "source", "series"])
        for month, price in series:
            writer.writerow([month, f"{price:.2f}", EIA_URL, "EIA RCLC1 monthly front-month settlement"])


def read_cache(path: Path = CACHE) -> list[tuple[str, float]]:
    """Read the cached series; raises ``FileNotFoundError`` if it is absent."""
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return [(row["month"], float(row["cl_settlement_usd_per_bbl"])) for row in reader]


def fetch_cl_monthly(force_download: bool = False, path: Path = CACHE) -> list[tuple[str, float]]:
    """Return the monthly CL settlement series, downloading it only if needed."""
    if path.exists() and not force_download:
        return read_cache(path)
    series = parse_eia_monthly_html(fetch_eia_monthly_html())
    if not series:
        raise RuntimeError("EIA monthly page returned no parsable rows: " + EIA_URL)
    write_cache(series, path)
    return series


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force-download", action="store_true")
    args = parser.parse_args()
    series = fetch_cl_monthly(force_download=args.force_download)
    values = [price for _, price in series]
    print(f"months={len(series)} first={series[0][0]} last={series[-1][0]}")
    print(f"min={min(values):.2f} max={max(values):.2f} mean={sum(values)/len(values):.2f}")
    print(f"cache={CACHE}")


if __name__ == "__main__":
    main()
