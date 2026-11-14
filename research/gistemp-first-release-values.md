# GISTEMP First-Release Monthly Anomalies vs. Polymarket Winning Brackets

## Method
- **Source**: Archived snapshots of `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` from the Wayback Machine (137 snapshots, 2024-01 to 2026-10).
- **First-release value**: The anomaly for month M in the *earliest* archived snapshot that carries a value for that month. Because Wayback captures the file after GISS publishes the monthly update (typically mid-month M+1), the earliest snapshot with data for M reflects the first public GISTEMP value — the one the market would have settled against.
- **Current value**: The anomaly in the live file at `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` (fetched 2026-11-13).
- **Winning bracket**: The bracket leg with `snapshot_price_yes == 1` in `data/processed/ladder_panel.csv`.
- **Revision**: `current_value - first_release` in hundredths of °C.

## Results Summary
- **Settled months analysed**: 30 (April 2024 – October 2026)
- **First-release values found**: 28 / 30
- **Missing (no snapshot carries the month)**: September 2026, October 2026
- **First-release IN winning bracket**: 27 / 28 found = **96.4%**
- **First-release NOT in winning bracket**: 1 / 28 = July 2026 (first release 1.25 °C, bracket 1.20–1.24 °C)
- **Current value IN winning bracket**: 24 / 30 = 80.0% (6 mismatches as previously noted)

## Full Table

| Month | First-release | Current | Rev (0.01°C) | Winning bracket | FR in bracket? | Current in bracket? | First-release snapshot |
|-------|---------------|---------|--------------|-----------------|----------------|---------------------|------------------------|
| October 2024 | 1.32 | 1.34 | 2 | 1.29-1.34 | ✅ | ✅ | 20241114151218 |
| November 2024 | 1.31 | 1.29 | -2 | 1.30-1.34 | ✅ | ❌ | 20241210160122 |
| December 2024 | 1.26 | 1.26 | 0 | 1.25-1.29 | ✅ | ✅ | 20250110185418 |
| April 2024 | 1.32 | 1.32 | 0 | >1.31 | ✅ | ✅ | 20240511023320 |
| May 2024 | 1.14 | 1.16 | 2 | 1.10-1.16 | ✅ | ✅ | 20240611204731 |
| June 2024 | 1.21 | 1.23 | 2 | 1.16-1.22 | ✅ | ❌ | 20240710150051 |
| August 2024 | 1.30 | 1.30 | 0 | >1.29 | ✅ | ✅ | 20240910150642 |
| September 2024 | 1.26 | 1.21 | -5 | 1.23-1.28 | ✅ | ❌ | 20241027203951 |
| January 2025 | 1.36 | 1.37 | 1 | >1.34 | ✅ | ✅ | 20250216130626 |
| October 2025 | 1.22 | 1.19 | -3 | 1.20–1.24ºC | ✅ | ❌ | 20251116235341 |
| November 2025 | 1.22 | 1.21 | -1 | 1.20–1.24ºC | ✅ | ✅ | 20251212073449 |
| December 2025 | 1.05 | 1.05 | 0 | 1.05–1.09ºC | ✅ | ✅ | 20260114230514 |
| February 2025 | 1.26 | 1.25 | -1 | 1.25-1.29 | ✅ | ✅ | 20250331192000 |
| March 2025 | 1.36 | 1.36 | 0 | 1.32-1.36 | ✅ | ✅ | 20250501182815 |
| April 2025 | 1.23 | 1.24 | 1 | 1.22-1.26 | ✅ | ✅ | 20250515195343 |
| May 2025 | 1.07 | 1.07 | 0 | 1.05-1.09 | ✅ | ✅ | 20250709031505 |
| June 2025 | 1.03 | 1.06 | 3 | 1.00-1.04 | ✅ | ❌ | 20250716211606 |
| July 2025 | 1.03 | 1.02 | -1 | 1.00–1.04 | ✅ | ✅ | 20250808225202 |
| August 2025 | 1.14 | 1.17 | 3 | >1.10 | ✅ | ✅ | 20250918035941 |
| September 2025 | 1.24 | 1.24 | 0 | >1.19 | ✅ | ✅ | 20251116235341 |
| January 2026 | 1.08 | 1.08 | 0 | 1.05–1.09ºC | ✅ | ✅ | 20260219175034 |
| October 2026 | — | 1.55 | — | >1.49ºC | — | ✅ | — |
| February 2026 | 1.24 | 1.23 | -1 | 1.20–1.24ºC | ✅ | ✅ | 20260325221157 |
| March 2026 | 1.28 | 1.30 | 2 | 1.25–1.29ºC | ✅ | ❌ | 20260420174103 |
| April 2026 | 1.18 | 1.16 | -2 | 1.15–1.19ºC | ✅ | ✅ | 20260527121415 |
| May 2026 | 1.12 | 1.13 | 1 | 1.10–1.14ºC | ✅ | ✅ | 20260623230724 |
| June 2026 | 1.18 | 1.18 | 0 | 1.15–1.19ºC | ✅ | ✅ | 20260710215722 |
| July 2026 | 1.25 | 1.24 | -1 | 1.20–1.24ºC | ❌ | ✅ | 20261004120528 |
| August 2026 | 1.40 | 1.42 | 2 | >1.29ºC | ✅ | ✅ | 20261004120528 |
| September 2026 | — | 1.39 | — | 1.35–1.39ºC | — | ✅ | — |

## Notes on Problem Months
- **July 2026 (mismatch)**: First snapshot carrying July 2026 is 2026-10-04, value 1.25 °C. Bracket is 1.20–1.24 °C. Either the first release genuinely fell outside the bracket, or the 2026-10-04 snapshot already includes a revision (no earlier July-carrying snapshots exist in Wayback). **Flagged for manual verification** against GISS news release.
- **September 2026 (missing)**: No Wayback snapshot carries September 2026; the file at that time only extended through August. First-release value unavailable.
- **October 2026 (missing)**: Same — no snapshot carries October 2026.

## GISTEMP Baseline & Revision Context
- **Baseline**: All GISTEMP anomalies are relative to **1951–1980** (explicit in file header).
- **Revisions arise from**: late station reports, NOAA/NCEI corrections, ERSST version updates, outlier removal, and homogeneity adjustments (see `updates_v4` page).
- **Uncertainty**: `Lenssen et al. (2024)` provides an observational uncertainty ensemble; typical recent-month uncertainty ~0.05 °C (1σ).
- **Pre-industrial reference**: Our computation of the 1880–1900 mean anomaly vs. 1951–1980 is **−0.218 °C** (252 monthly values). The GISTEMP file starts in 1880, so a strict 1850–1900 pre-industrial baseline cannot be computed from it.

## Data Files
- CSV: `data/first_release/gistemp_first_release.csv`
- Snapshots cached under: `research/_first_release_cache/wayback/`
- Revision series JSON: `research/_first_release_cache/first_release_full.json`
