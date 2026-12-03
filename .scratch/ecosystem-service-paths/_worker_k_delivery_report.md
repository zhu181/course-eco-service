# Worker K delivery report — ts (2026-09-15..09-21) price-level replay

Worktree: `D:/worktrees/course-eco-service/ts-price-replay`, HEAD 1321608 (origin/main per coordinator instruction). No commit/push; no changes to `data/processed/`, `paper/*`, or the two existing window products (md5 before/after identical).

## Changed / added files

* `scripts/verify_family_alignment.py` — `SAMPLE_REPLAYS` now contains `("ts", "heat_daily_sample/window_0915_0921/summary.json")` between wu and aw; header comment updated to "all three settlement windows now have a price-level counterpart"; the stale "September has no price replay" skip block removed. No criteria changed.
* `research/raw/heat_daily_sample/window_0915_0921/` — NEW products: `summary.json`, `events.csv` (70 event rows), `probs.csv` (140 rows = 70 events x 2 readings), `truth_table.csv`, `climatology_table.csv`; produced by the **unmodified** `research/raw/heat_daily_sample_replay.py`.
* `research/raw/heat_daily_sample/window_0915_0921.log` — run log.
* `.scratch/ecosystem-service-paths/issues/23-temp-daily-three-family-granularity.md`, `issues/21-temp-daily-snapshot-and-family-module.md` — closure notes appended. Note: neither file contained a literal "ts 无价格级重放" entry, so the closure is recorded as dated follow-up notes with the actual numbers.
* `src/course_eco_service/pipeline/snapshot.py` — repair only: PR #15 (f603c08) had accidentally dropped the Gamma/CLOB event-snapshot API (EVENTS_GZ/events_path/read_events/read_histories/events_text/write_events) that 12+ modules import via `pipeline/collect.py` (ImportError at origin/main); restored the exact b1c54df implementation alongside the intact AirNow readers. This was necessary to run anything; verify it against b1c54df if desired.

## Fetch scale and timing

* Command: `HTTPS_PROXY=http://127.0.0.1:7890 HTTP_PROXY=http://127.0.0.1:7890 python research/raw/heat_daily_sample_replay.py --start 2026-09-15 --end 2026-09-21 --out research/raw/heat_daily_sample/window_0915_0921` (proxy env needed because `pipeline/collect.py`'s urlopen respects env proxies; the script's own ACIS/IEM opener has its hardcoded proxy).
* Events: 70 (10 cities x 7 days). Legs: 770; **770/770 legs had available price rows, 0 failed legs, 0 empty histories**; every event 11/11 legs priced. Truth available 70/70, all in the winner bucket.
* Price fetch concurrency: 8 (ThreadPoolExecutor, same as script default). No 429s; no retries needed.
* Total wall time: ~27 minutes (first IEM cache write 08:39 -> log 09:06); dominated by IEM METAR truth fetches (cached under `research/_cache/iem_family_rt34/`) and the 1991–2025 ACIS/ERA5 climatology baselines (10 cities), not by the 770 price GETs.
* Existing windows `window_0720_0726/*` and `window_1110_1124/*`: md5 identical before and after the run (UNCHANGED_OK).

## Verify table (full)

`uv run python scripts/verify_family_alignment.py` — all ts market/truth/price fields match the package bit-for-bit; exactly 2 rows MISMATCH (both climatology, see next section).

```
CHECK                                                                                EXPECTED                  ACTUAL  STATUS    NOTE
summary.contracts                                                                         290                     290  OK        
summary.settled                                                                           290                     290  OK        
summary.partition_ok                                                                      290                     290  OK        
summary.truth_available                                                                   290                     290  OK        
summary.truth_in_winner_bucket                                                            290                     290  OK        
summary.truth_conflicts                                                                     0                       0  OK        
summary.family_counts.wu                                                                   70                      70  OK        
summary.family_counts.aw                                                                  150                     150  OK        
summary.family_counts.ts                                                                   70                      70  OK        
summary.family_truth.wu.contracts                                                          70                      70  OK        
summary.family_truth.wu.truth_available                                                    70                      70  OK        
summary.family_truth.wu.truth_hits                                                         70                      70  OK        
summary.family_truth.wu.truth_conflicts                                                     0                       0  OK        
summary.family_truth.aw.contracts                                                         150                     150  OK        
summary.family_truth.aw.truth_available                                                   150                     150  OK        
summary.family_truth.aw.truth_hits                                                        150                     150  OK        
summary.family_truth.aw.truth_conflicts                                                     0                       0  OK        
summary.family_truth.ts.contracts                                                          70                      70  OK        
summary.family_truth.ts.truth_available                                                    70                      70  OK        
summary.family_truth.ts.truth_hits                                                         70                      70  OK        
summary.family_truth.ts.truth_conflicts                                                     0                       0  OK        
summary.family_readings.aw.day_open.complete                                              148                     148  OK        
summary.family_readings.aw.day_open.coherent                                              146                     146  OK        
summary.family_readings.aw.day_open.scored                                                146                     146  OK        
summary.family_readings.aw.day_open.mean_price_sum                         1.0283287671232877      1.0283287671232877  OK        
summary.family_readings.aw.day_open.mean_market_brier                      0.5910487525430259      0.5910487525430259  OK        
summary.family_readings.aw.day_open.mean_truth_brier                       0.5910487525430259      0.5910487525430259  OK        
summary.family_readings.aw.day_open.mean_climatology_brier                 1.1663752732367267      1.1663752732367267  OK        
summary.family_readings.aw.day_open.mean_climatology_truth_brier           1.1663752732367267      1.1663752732367267  OK        
summary.family_readings.aw.day_open.beats_climatology                                     132                     132  OK        
summary.family_readings.aw.day_open.beats_climatology_market_estimate                     132                     132  OK        
summary.family_readings.aw.end_date.complete                                              150                     150  OK        
summary.family_readings.aw.end_date.coherent                                              147                     147  OK        
summary.family_readings.aw.end_date.scored                                                147                     147  OK        
summary.family_readings.aw.end_date.mean_price_sum                         1.0261938775510204      1.0261938775510204  OK        
summary.family_readings.aw.end_date.mean_market_brier                      0.5741838063349481      0.5741838063349481  OK        
summary.family_readings.aw.end_date.mean_truth_brier                       0.5741838063349481      0.5741838063349481  OK        
summary.family_readings.aw.end_date.mean_climatology_brier                 1.1682878963044874      1.1682878963044874  OK        
summary.family_readings.aw.end_date.mean_climatology_truth_brier           1.1682878963044874      1.1682878963044874  OK        
summary.family_readings.aw.end_date.beats_climatology                                     133                     133  OK        
summary.family_readings.aw.end_date.beats_climatology_market_estimate                     133                     133  OK        
summary.family_readings.ts.day_open.complete                                               70                      70  OK        
summary.family_readings.ts.day_open.coherent                                               70                      70  OK        
summary.family_readings.ts.day_open.scored                                                 70                      70  OK        
summary.family_readings.ts.day_open.mean_price_sum                         1.0368857142857142      1.0368857142857142  OK        
summary.family_readings.ts.day_open.mean_market_brier                      0.6493028529804891      0.6493028529804891  OK        
summary.family_readings.ts.day_open.mean_truth_brier                       0.6493028529804891      0.6493028529804891  OK        
summary.family_readings.ts.day_open.mean_climatology_brier                 1.0981340511002715      1.0981340511002715  OK        
summary.family_readings.ts.day_open.mean_climatology_truth_brier           1.0981340511002715      1.0981340511002715  OK        
summary.family_readings.ts.day_open.beats_climatology                                      59                      59  OK        
summary.family_readings.ts.day_open.beats_climatology_market_estimate                      59                      59  OK        
summary.family_readings.ts.end_date.complete                                               70                      70  OK        
summary.family_readings.ts.end_date.coherent                                               70                      70  OK        
summary.family_readings.ts.end_date.scored                                                 70                      70  OK        
summary.family_readings.ts.end_date.mean_price_sum                                      1.034                   1.034  OK        
summary.family_readings.ts.end_date.mean_market_brier                      0.6455995121831101      0.6455995121831101  OK        
summary.family_readings.ts.end_date.mean_truth_brier                       0.6455995121831101      0.6455995121831101  OK        
summary.family_readings.ts.end_date.mean_climatology_brier                 1.0981340511002715      1.0981340511002715  OK        
summary.family_readings.ts.end_date.mean_climatology_truth_brier           1.0981340511002715      1.0981340511002715  OK        
summary.family_readings.ts.end_date.beats_climatology                                      59                      59  OK        
summary.family_readings.ts.end_date.beats_climatology_market_estimate                      59                      59  OK        
summary.family_readings.wu.day_open.complete                                               70                      70  OK        
summary.family_readings.wu.day_open.coherent                                               70                      70  OK        
summary.family_readings.wu.day_open.scored                                                 70                      70  OK        
summary.family_readings.wu.day_open.mean_price_sum                         1.0384357142857144      1.0384357142857144  OK        
summary.family_readings.wu.day_open.mean_market_brier                      0.6941050628998201      0.6941050628998201  OK        
summary.family_readings.wu.day_open.mean_truth_brier                       0.6941050628998201      0.6941050628998201  OK        
summary.family_readings.wu.day_open.mean_climatology_brier                 1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.day_open.mean_climatology_truth_brier           1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.day_open.beats_climatology                                      58                      58  OK        
summary.family_readings.wu.day_open.beats_climatology_market_estimate                      58                      58  OK        
summary.family_readings.wu.end_date.complete                                               70                      70  OK        
summary.family_readings.wu.end_date.coherent                                               70                      70  OK        
summary.family_readings.wu.end_date.scored                                                 70                      70  OK        
summary.family_readings.wu.end_date.mean_price_sum                         1.0300714285714285      1.0300714285714285  OK        
summary.family_readings.wu.end_date.mean_market_brier                       0.670176376085791       0.670176376085791  OK        
summary.family_readings.wu.end_date.mean_truth_brier                        0.670176376085791       0.670176376085791  OK        
summary.family_readings.wu.end_date.mean_climatology_brier                 1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.end_date.mean_climatology_truth_brier           1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.end_date.beats_climatology                                      57                      57  OK        
summary.family_readings.wu.end_date.beats_climatology_market_estimate                      57                      57  OK        
research.sample.wu.events                                                                  70                      70  OK        2026-07-20..2026-07-26
research.sample.wu.truth_available                                                         70                      70  OK        
research.sample.wu.truth_in_winner_bucket                                                  70                      70  OK        
research.sample.wu.coherent_day_open                                                       70                      70  OK        
research.sample.wu.mean_market_brier_day_open                              0.6941050628998201      0.6941050628998201  OK        
research.sample.wu.mean_truth_brier_day_open                               0.6941050628998201      0.6941050628998201  OK        
research.sample.wu.mean_climatology_brier_day_open                         1.0277662856538412      1.0277662856538412  OK        research scores climatology against the truth band
research.sample.wu.beats_climatology_day_open                                              58                      58  OK        
research.sample.wu.mean_price_sum_day_open                                 1.0384357142857144      1.0384357142857144  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.wu.day_open                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.wu.coherent_end_date                                                       70                      70  OK        
research.sample.wu.mean_market_brier_end_date                               0.670176376085791       0.670176376085791  OK        
research.sample.wu.mean_truth_brier_end_date                                0.670176376085791       0.670176376085791  OK        
research.sample.wu.mean_climatology_brier_end_date                         1.0277662856538412      1.0277662856538412  OK        research scores climatology against the truth band
research.sample.wu.beats_climatology_end_date                                              57                      57  OK        
research.sample.wu.mean_price_sum_end_date                                 1.0300714285714285      1.0300714285714285  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.wu.end_date                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.ts.events                                                                  70                      70  OK        2026-09-15..2026-09-21
research.sample.ts.truth_available                                                         70                      70  OK        
research.sample.ts.truth_in_winner_bucket                                                  70                      70  OK        
research.sample.ts.coherent_day_open                                                       70                      70  OK        
research.sample.ts.mean_market_brier_day_open                              0.6493028529804891      0.6493028529804891  OK        
research.sample.ts.mean_truth_brier_day_open                               0.6493028529804891      0.6493028529804891  OK        
research.sample.ts.mean_climatology_brier_day_open                         1.0981339365015048      1.0981340511002715  MISMATCH  research scores climatology against the truth band
research.sample.ts.beats_climatology_day_open                                              59                      59  OK        
research.sample.ts.mean_price_sum_day_open                                 1.0368857142857142      1.0368857142857142  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.ts.day_open                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.ts.coherent_end_date                                                       70                      70  OK        
research.sample.ts.mean_market_brier_end_date                              0.6455995121831101      0.6455995121831101  OK        
research.sample.ts.mean_truth_brier_end_date                               0.6455995121831101      0.6455995121831101  OK        
research.sample.ts.mean_climatology_brier_end_date                         1.0981339365015048      1.0981340511002715  MISMATCH  research scores climatology against the truth band
research.sample.ts.beats_climatology_end_date                                              59                      59  OK        
research.sample.ts.mean_price_sum_end_date                                              1.034                   1.034  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.ts.end_date                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.aw.events                                                                 150                     150  OK        2026-11-10..2026-11-24
research.sample.aw.truth_available                                                        150                     150  OK        
research.sample.aw.truth_in_winner_bucket                                                 150                     150  OK        
research.sample.aw.coherent_day_open                                                      146                     146  OK        
research.sample.aw.mean_market_brier_day_open                              0.5910487525430259      0.5910487525430259  OK        
research.sample.aw.mean_truth_brier_day_open                               0.5910487525430259      0.5910487525430259  OK        
research.sample.aw.mean_climatology_brier_day_open                         1.1663752732367267      1.1663752732367267  OK        research scores climatology against the truth band
research.sample.aw.beats_climatology_day_open                                             132                     132  OK        
research.sample.aw.mean_price_sum_day_open                                 1.0322635135135136      1.0322635135135136  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.aw.day_open                                                          -                       -  INFO      package denominator: coherent rows only (146 rows; research denominator 148 rows)
research.sample.aw.coherent_end_date                                                      147                     147  OK        
research.sample.aw.mean_market_brier_end_date                              0.5741838063349481      0.5741838063349481  OK        
research.sample.aw.mean_truth_brier_end_date                               0.5741838063349481      0.5741838063349481  OK        
research.sample.aw.mean_climatology_brier_end_date                         1.1682878963044874      1.1682878963044874  OK        research scores climatology against the truth band
research.sample.aw.beats_climatology_end_date                                             133                     133  OK        
research.sample.aw.mean_price_sum_end_date                                            1.03134                 1.03134  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.aw.end_date                                                          -                       -  INFO      package denominator: coherent rows only (147 rows; research denominator 150 rows)
research.settlement.wu.events                                                              70                      70  OK        2026-07-20..2026-07-26
research.settlement.wu.scored                                                              70                      70  OK        
research.settlement.wu.hits                                                                70                      70  OK        
research.settlement.ts.events                                                              70                      70  OK        2026-09-15..2026-09-21
research.settlement.ts.scored                                                              70                      70  OK        
research.settlement.ts.hits                                                                70                      70  OK        
research.settlement.aw.events                                                              70                      70  OK        2026-11-10..2026-11-16
research.settlement.aw.scored                                                              70                      70  OK        
research.settlement.aw.hits                                                                70                      70  OK        

FAILED: 2 comparison(s) differ

FAILED: 2 comparison(s) differ
```

## The 2 MISMATCH rows and my judgement

* research.sample.ts.mean_climatology_brier_day_open: research 1.0981339365015048 vs package 1.0981340511002715 (diff ~1.1e-7). Same pair for end_date.
* Root cause: `research/raw/heat_daily_family/climatology_table.csv` — the table the package module reads — has its September rows back-filled by `research/raw/heat_daily_family_tables.py` (~line 190) with `round(p, 6)` on the probabilities, while the replay computes full precision. 62 of 70 ts rows differ only at the 1e-6 rounding level (e.g. atlanta 09-15 first bucket: frozen 0.371429 vs replay 13/35 = 0.37142857142857144); the underlying ACIS/ERA5 baselines are unchanged. wu/aw rows came from the replay windows themselves at full precision, which is why those families verify exactly.
* Judgement: a research-side artifact of the September back-fill, NOT a market-data or package-module problem. Every other ts field (market Brier, truth Brier, price_sum, beats, coherence, truth availability) matches the package bit-for-bit.
* Not fixed, per the red lines: removing the `round(p, 6)` would change the package-input table and hence `data/processed/temp_daily_family_summary.json` (frozen), and tolerating the difference in verify would change the criteria. Both are yours to arbitrate. Recommended fix if approved: drop the rounding in tables.py, regenerate `climatology_table.csv` September rows and the derived `data/processed` artefacts in one change.
* Per instruction (5) I did NOT touch `data/processed/`.

## Other verification outputs (tails)

* `uv run python scripts/check_all.py` — all checks OK except the family-alignment step, which fails on exactly the 2 climatology MISMATCH rows above: `FAILED: 1 check(s) failed: family alignment`.
* `uv run python scripts/checksums.py --check` — `[checksums] OK: 93 files match the manifest`.
* `uv run python scripts/regress.py --check` — `[regress] OK: 58/58 artefacts match the baseline`.
* `uv run python -m course_eco_service.export.check` — `ERROR=0 WARN=0 INFO=13 -> paper/submission-check.md`.

## Published-number guard

aw numbers unchanged and re-verified bit-for-bit: mean_market_brier 0.5910487525430259 / 0.5741838063349481, climatology 1.1663752732367267 / 1.1682878963044874, wins 132/150 & 133/150, self-consistency 146/150 & 147/150 (146 & 147 coherent of 150). No new third-party dependency; no commits.


---

# APPENDIX (2026-12-03 second dispatch, task_4c30e5a7e1de) — arbitration (a) executed

The two 1.1e-7 climatology MISMATCHes were arbitrated as a research-side September-back-fill precision artifact. Fix: make both representations identical (remove `round(p, 6)`), no tolerance in verify.

## Steps and evidence

1. **Worktree realigned**: `git fetch origin` (c30ae4e -> f7641b9, includes PR #16 with my snapshot.py restore), `git stash -u`, `git reset --hard origin/main` (HEAD f7641b9 "Merge PR #19"), then restored `verify_family_alignment.py`, the two issue notes, `window_0915_0921/` products + log, and this report. snapshot.py not restored (already on main via PR #16).
2. **`research/raw/heat_daily_family_tables.py`**: the September back-fill now writes full-precision probabilities:
   ```diff
   -            "probs": json.dumps([round(p, 6) for p in probs], ensure_ascii=False),
   +            # Keep full precision: the replay windows (wu/aw) store unrounded
   +            # probabilities, and the package verify requires bit-exact agreement.
   +            "probs": json.dumps(probs, ensure_ascii=False),
   ```
   Only this one spot touched; wu/aw rows untouched.
3. **Table regenerated** (`uv run python research/raw/heat_daily_family_tables.py --start 2026-09-15 --end 2026-09-21`):
   ```
   .../raw/heat_daily_family/climatology_table.csv    | 124 ++++++++++-----------
 1 file changed, 62 insertions(+), 62 deletions(-)
   ```
   Field check: exactly 62 rows changed, all ts (2026-09-15..21); max per-probability delta 4.545e-07; zero non-ts rows changed; labels column unchanged.
4. **data/processed regenerated** (`uv run python -m course_eco_service.pipeline.temp_daily_family --snapshot data/raw/20261126T130920Z --reading day_open --reading end_date --truth research/raw/heat_daily_family/truth_table.csv --climatology research/raw/heat_daily_family/climatology_table.csv`):
   ```
   data/processed/temp_daily_family_scores.csv   | 124 +++++++++++++-------------
 data/processed/temp_daily_family_summary.json |  16 ++--
 2 files changed, 70 insertions(+), 70 deletions(-)
   ```
   summary.json diff (complete walk, only 8 leaf changes):
   * family_readings/ts/{day_open,end_date}/mean_climatology_brier and mean_climatology_truth_brier: 1.0981340511002715 -> **1.0981339365015048** (4 keys, matches the research replay exactly).
   * readings/day_open/mean_climatology_brier & mean_climatology_truth_brier: 1.1157475995291959 -> 1.1157475714805467; readings/end_date pair: 1.1169036387789113 -> 1.1169036108279924. Note: the coordinator predicted only the ts family keys would move; the overall-reading keys necessarily move too because they average over all 290 rows including ts. Every other key bit-identical.
   * scores.csv: 291 rows, exactly 62 rows differ, all family==ts, only the 4 climatology columns (day_open/end_date x climatology_brier/climatology_truth_brier) differ.
5. **CHECKSUMS**: no `--update` subcommand exists; the script writes the manifest by default. `python scripts/checksums.py` rewrote `data/reference/CHECKSUMS.sha256` (93 files), then `--check`: `OK: 93 files match the manifest`.
   ```
   data/reference/CHECKSUMS.sha256 | 34 +++++++++++++++++-----------------
 1 file changed, 17 insertions(+), 17 deletions(-)
   ```
   (the airnow .dat lines only moved position in the sorted manifest; their hashes are unchanged; the real hash change is temp_daily_family_summary.json)
6. **verify_family_alignment.py**: `OK: 135 comparisons agree, 0 skipped` — full table below.
7. **check_all.py**: `OK: 5 checks passed`. **regress --check**: `OK: 58/58 artefacts match the baseline`. **export.check**: `ERROR=0 WARN=0 INFO=13`.
8. **Old value grep**: `1.0981340511002715` now appears only in historical scratch records (my two issue notes' pre-fix paragraphs, `_worker_h_delivery_report.md` quoting the mixed-aggregate number, and the pre-fix section of this report). Not referenced in `paper/`, `docs/`, or GLOSSARY.md; issue 23/21 notes appended with final value 1.0981339365015048 and the arbitration reason.

## Full verify table after the fix

```
CHECK                                                                                EXPECTED                  ACTUAL  STATUS    NOTE
summary.contracts                                                                         290                     290  OK        
summary.settled                                                                           290                     290  OK        
summary.partition_ok                                                                      290                     290  OK        
summary.truth_available                                                                   290                     290  OK        
summary.truth_in_winner_bucket                                                            290                     290  OK        
summary.truth_conflicts                                                                     0                       0  OK        
summary.family_counts.wu                                                                   70                      70  OK        
summary.family_counts.aw                                                                  150                     150  OK        
summary.family_counts.ts                                                                   70                      70  OK        
summary.family_truth.wu.contracts                                                          70                      70  OK        
summary.family_truth.wu.truth_available                                                    70                      70  OK        
summary.family_truth.wu.truth_hits                                                         70                      70  OK        
summary.family_truth.wu.truth_conflicts                                                     0                       0  OK        
summary.family_truth.aw.contracts                                                         150                     150  OK        
summary.family_truth.aw.truth_available                                                   150                     150  OK        
summary.family_truth.aw.truth_hits                                                        150                     150  OK        
summary.family_truth.aw.truth_conflicts                                                     0                       0  OK        
summary.family_truth.ts.contracts                                                          70                      70  OK        
summary.family_truth.ts.truth_available                                                    70                      70  OK        
summary.family_truth.ts.truth_hits                                                         70                      70  OK        
summary.family_truth.ts.truth_conflicts                                                     0                       0  OK        
summary.family_readings.aw.day_open.complete                                              148                     148  OK        
summary.family_readings.aw.day_open.coherent                                              146                     146  OK        
summary.family_readings.aw.day_open.scored                                                146                     146  OK        
summary.family_readings.aw.day_open.mean_price_sum                         1.0283287671232877      1.0283287671232877  OK        
summary.family_readings.aw.day_open.mean_market_brier                      0.5910487525430259      0.5910487525430259  OK        
summary.family_readings.aw.day_open.mean_truth_brier                       0.5910487525430259      0.5910487525430259  OK        
summary.family_readings.aw.day_open.mean_climatology_brier                 1.1663752732367267      1.1663752732367267  OK        
summary.family_readings.aw.day_open.mean_climatology_truth_brier           1.1663752732367267      1.1663752732367267  OK        
summary.family_readings.aw.day_open.beats_climatology                                     132                     132  OK        
summary.family_readings.aw.day_open.beats_climatology_market_estimate                     132                     132  OK        
summary.family_readings.aw.end_date.complete                                              150                     150  OK        
summary.family_readings.aw.end_date.coherent                                              147                     147  OK        
summary.family_readings.aw.end_date.scored                                                147                     147  OK        
summary.family_readings.aw.end_date.mean_price_sum                         1.0261938775510204      1.0261938775510204  OK        
summary.family_readings.aw.end_date.mean_market_brier                      0.5741838063349481      0.5741838063349481  OK        
summary.family_readings.aw.end_date.mean_truth_brier                       0.5741838063349481      0.5741838063349481  OK        
summary.family_readings.aw.end_date.mean_climatology_brier                 1.1682878963044874      1.1682878963044874  OK        
summary.family_readings.aw.end_date.mean_climatology_truth_brier           1.1682878963044874      1.1682878963044874  OK        
summary.family_readings.aw.end_date.beats_climatology                                     133                     133  OK        
summary.family_readings.aw.end_date.beats_climatology_market_estimate                     133                     133  OK        
summary.family_readings.ts.day_open.complete                                               70                      70  OK        
summary.family_readings.ts.day_open.coherent                                               70                      70  OK        
summary.family_readings.ts.day_open.scored                                                 70                      70  OK        
summary.family_readings.ts.day_open.mean_price_sum                         1.0368857142857142      1.0368857142857142  OK        
summary.family_readings.ts.day_open.mean_market_brier                      0.6493028529804891      0.6493028529804891  OK        
summary.family_readings.ts.day_open.mean_truth_brier                       0.6493028529804891      0.6493028529804891  OK        
summary.family_readings.ts.day_open.mean_climatology_brier                 1.0981339365015048      1.0981339365015048  OK        
summary.family_readings.ts.day_open.mean_climatology_truth_brier           1.0981339365015048      1.0981339365015048  OK        
summary.family_readings.ts.day_open.beats_climatology                                      59                      59  OK        
summary.family_readings.ts.day_open.beats_climatology_market_estimate                      59                      59  OK        
summary.family_readings.ts.end_date.complete                                               70                      70  OK        
summary.family_readings.ts.end_date.coherent                                               70                      70  OK        
summary.family_readings.ts.end_date.scored                                                 70                      70  OK        
summary.family_readings.ts.end_date.mean_price_sum                                      1.034                   1.034  OK        
summary.family_readings.ts.end_date.mean_market_brier                      0.6455995121831101      0.6455995121831101  OK        
summary.family_readings.ts.end_date.mean_truth_brier                       0.6455995121831101      0.6455995121831101  OK        
summary.family_readings.ts.end_date.mean_climatology_brier                 1.0981339365015048      1.0981339365015048  OK        
summary.family_readings.ts.end_date.mean_climatology_truth_brier           1.0981339365015048      1.0981339365015048  OK        
summary.family_readings.ts.end_date.beats_climatology                                      59                      59  OK        
summary.family_readings.ts.end_date.beats_climatology_market_estimate                      59                      59  OK        
summary.family_readings.wu.day_open.complete                                               70                      70  OK        
summary.family_readings.wu.day_open.coherent                                               70                      70  OK        
summary.family_readings.wu.day_open.scored                                                 70                      70  OK        
summary.family_readings.wu.day_open.mean_price_sum                         1.0384357142857144      1.0384357142857144  OK        
summary.family_readings.wu.day_open.mean_market_brier                      0.6941050628998201      0.6941050628998201  OK        
summary.family_readings.wu.day_open.mean_truth_brier                       0.6941050628998201      0.6941050628998201  OK        
summary.family_readings.wu.day_open.mean_climatology_brier                 1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.day_open.mean_climatology_truth_brier           1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.day_open.beats_climatology                                      58                      58  OK        
summary.family_readings.wu.day_open.beats_climatology_market_estimate                      58                      58  OK        
summary.family_readings.wu.end_date.complete                                               70                      70  OK        
summary.family_readings.wu.end_date.coherent                                               70                      70  OK        
summary.family_readings.wu.end_date.scored                                                 70                      70  OK        
summary.family_readings.wu.end_date.mean_price_sum                         1.0300714285714285      1.0300714285714285  OK        
summary.family_readings.wu.end_date.mean_market_brier                       0.670176376085791       0.670176376085791  OK        
summary.family_readings.wu.end_date.mean_truth_brier                        0.670176376085791       0.670176376085791  OK        
summary.family_readings.wu.end_date.mean_climatology_brier                 1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.end_date.mean_climatology_truth_brier           1.0277662856538412      1.0277662856538412  OK        
summary.family_readings.wu.end_date.beats_climatology                                      57                      57  OK        
summary.family_readings.wu.end_date.beats_climatology_market_estimate                      57                      57  OK        
research.sample.wu.events                                                                  70                      70  OK        2026-07-20..2026-07-26
research.sample.wu.truth_available                                                         70                      70  OK        
research.sample.wu.truth_in_winner_bucket                                                  70                      70  OK        
research.sample.wu.coherent_day_open                                                       70                      70  OK        
research.sample.wu.mean_market_brier_day_open                              0.6941050628998201      0.6941050628998201  OK        
research.sample.wu.mean_truth_brier_day_open                               0.6941050628998201      0.6941050628998201  OK        
research.sample.wu.mean_climatology_brier_day_open                         1.0277662856538412      1.0277662856538412  OK        research scores climatology against the truth band
research.sample.wu.beats_climatology_day_open                                              58                      58  OK        
research.sample.wu.mean_price_sum_day_open                                 1.0384357142857144      1.0384357142857144  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.wu.day_open                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.wu.coherent_end_date                                                       70                      70  OK        
research.sample.wu.mean_market_brier_end_date                               0.670176376085791       0.670176376085791  OK        
research.sample.wu.mean_truth_brier_end_date                                0.670176376085791       0.670176376085791  OK        
research.sample.wu.mean_climatology_brier_end_date                         1.0277662856538412      1.0277662856538412  OK        research scores climatology against the truth band
research.sample.wu.beats_climatology_end_date                                              57                      57  OK        
research.sample.wu.mean_price_sum_end_date                                 1.0300714285714285      1.0300714285714285  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.wu.end_date                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.ts.events                                                                  70                      70  OK        2026-09-15..2026-09-21
research.sample.ts.truth_available                                                         70                      70  OK        
research.sample.ts.truth_in_winner_bucket                                                  70                      70  OK        
research.sample.ts.coherent_day_open                                                       70                      70  OK        
research.sample.ts.mean_market_brier_day_open                              0.6493028529804891      0.6493028529804891  OK        
research.sample.ts.mean_truth_brier_day_open                               0.6493028529804891      0.6493028529804891  OK        
research.sample.ts.mean_climatology_brier_day_open                         1.0981339365015048      1.0981339365015048  OK        research scores climatology against the truth band
research.sample.ts.beats_climatology_day_open                                              59                      59  OK        
research.sample.ts.mean_price_sum_day_open                                 1.0368857142857142      1.0368857142857142  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.ts.day_open                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.ts.coherent_end_date                                                       70                      70  OK        
research.sample.ts.mean_market_brier_end_date                              0.6455995121831101      0.6455995121831101  OK        
research.sample.ts.mean_truth_brier_end_date                               0.6455995121831101      0.6455995121831101  OK        
research.sample.ts.mean_climatology_brier_end_date                         1.0981339365015048      1.0981339365015048  OK        research scores climatology against the truth band
research.sample.ts.beats_climatology_end_date                                              59                      59  OK        
research.sample.ts.mean_price_sum_end_date                                              1.034                   1.034  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.ts.end_date                                                          -                       -  INFO      package denominator: coherent rows only (70 rows; research denominator 70 rows)
research.sample.aw.events                                                                 150                     150  OK        2026-11-10..2026-11-24
research.sample.aw.truth_available                                                        150                     150  OK        
research.sample.aw.truth_in_winner_bucket                                                 150                     150  OK        
research.sample.aw.coherent_day_open                                                      146                     146  OK        
research.sample.aw.mean_market_brier_day_open                              0.5910487525430259      0.5910487525430259  OK        
research.sample.aw.mean_truth_brier_day_open                               0.5910487525430259      0.5910487525430259  OK        
research.sample.aw.mean_climatology_brier_day_open                         1.1663752732367267      1.1663752732367267  OK        research scores climatology against the truth band
research.sample.aw.beats_climatology_day_open                                             132                     132  OK        
research.sample.aw.mean_price_sum_day_open                                 1.0322635135135136      1.0322635135135136  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.aw.day_open                                                          -                       -  INFO      package denominator: coherent rows only (146 rows; research denominator 148 rows)
research.sample.aw.coherent_end_date                                                      147                     147  OK        
research.sample.aw.mean_market_brier_end_date                              0.5741838063349481      0.5741838063349481  OK        
research.sample.aw.mean_truth_brier_end_date                               0.5741838063349481      0.5741838063349481  OK        
research.sample.aw.mean_climatology_brier_end_date                         1.1682878963044874      1.1682878963044874  OK        research scores climatology against the truth band
research.sample.aw.beats_climatology_end_date                                             133                     133  OK        
research.sample.aw.mean_price_sum_end_date                                            1.03134                 1.03134  OK        research denominator: rows with at least one priced leg
package.mean_price_sum.aw.end_date                                                          -                       -  INFO      package denominator: coherent rows only (147 rows; research denominator 150 rows)
research.settlement.wu.events                                                              70                      70  OK        2026-07-20..2026-07-26
research.settlement.wu.scored                                                              70                      70  OK        
research.settlement.wu.hits                                                                70                      70  OK        
research.settlement.ts.events                                                              70                      70  OK        2026-09-15..2026-09-21
research.settlement.ts.scored                                                              70                      70  OK        
research.settlement.ts.hits                                                                70                      70  OK        
research.settlement.aw.events                                                              70                      70  OK        2026-11-10..2026-11-16
research.settlement.aw.scored                                                              70                      70  OK        
research.settlement.aw.hits                                                                70                      70  OK        

OK: 135 comparisons agree, 0 skipped
OK: 135 comparisons agree, 0 skipped
```

## Full git status of the worktree (uncommitted)

```
 M .scratch/ecosystem-service-paths/issues/21-temp-daily-snapshot-and-family-module.md
 M .scratch/ecosystem-service-paths/issues/23-temp-daily-three-family-granularity.md
 M data/processed/temp_daily_family_scores.csv
 M data/processed/temp_daily_family_summary.json
 M data/reference/CHECKSUMS.sha256
 M paper/submission-check.md
 M research/raw/heat_daily_family/climatology_table.csv
 M research/raw/heat_daily_family/truth_table.csv
 M research/raw/heat_daily_family_tables.py
 M scripts/verify_family_alignment.py
?? .scratch/ecosystem-service-paths/_worker_k_delivery_report.md
?? research/raw/heat_daily_sample/window_0915_0921.log
?? research/raw/heat_daily_sample/window_0915_0921/

```
