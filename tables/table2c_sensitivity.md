# Table 2c: preprocessing sensitivity

| configuration | months scored | mean Brier | top-bucket hits | Brier difference vs climatology | sign-flip p-value |
| --- | --- | --- | --- | --- | --- |
| baseline | 30 | 0.295878 | 25 | -1.65105 | 5e-05 |
| min_volume=1000 | 28 | 0.309292 | 23 | -1.637207 | 5e-05 |
| min_volume=10000 | 25 | 0.323092 | 21 | -1.620778 | 5e-05 |
| min_volume=100000 | 13 | 0.255799 | 12 | -1.676769 | 0.00025 |
| min_history=20 | 29 | 0.292212 | 24 | -1.655226 | 5e-05 |
| min_history=30 | 21 | 0.284462 | 18 | -1.660918 | 5e-05 |
| min_history=40 | 10 | 0.114291 | 10 | -1.832988 | 0.0023 |
| additive_normalisation | 30 | 0.827778 | 0 | -1.119151 | 5e-05 |
| taker_fee_inverse | 30 | 0.296925 | 25 | -1.650004 | 5e-05 |
| drop_vintage_conflict_months | 24 | 0.290369 | 20 | -1.655039 | 5e-05 |
| leave_one_out:April 2024 | 29 | 0.268088 | 25 | -1.678418 | 5e-05 |
| leave_one_out:April 2025 | 29 | 0.25298 | 25 | -1.693527 | 5e-05 |
| leave_one_out:April 2026 | 29 | 0.305969 | 24 | -1.640527 | 5e-05 |
| leave_one_out:August 2024 | 29 | 0.301513 | 24 | -1.645452 | 5e-05 |
| leave_one_out:August 2025 | 29 | 0.274952 | 25 | -1.67432 | 5e-05 |
| leave_one_out:August 2026 | 29 | 0.306073 | 24 | -1.640893 | 5e-05 |
| leave_one_out:December 2024 | 29 | 0.294773 | 24 | -1.651733 | 5e-05 |
| leave_one_out:December 2025 | 29 | 0.300288 | 24 | -1.647593 | 5e-05 |
| leave_one_out:February 2025 | 29 | 0.30502 | 24 | -1.642408 | 5e-05 |
| leave_one_out:February 2026 | 29 | 0.29962 | 24 | -1.648254 | 5e-05 |
| leave_one_out:January 2025 | 29 | 0.301795 | 24 | -1.644711 | 5e-05 |
| leave_one_out:January 2026 | 29 | 0.304915 | 24 | -1.64294 | 5e-05 |
| leave_one_out:July 2025 | 29 | 0.304212 | 24 | -1.644112 | 5e-05 |
| leave_one_out:July 2026 | 29 | 0.299538 | 24 | -1.646968 | 5e-05 |
| leave_one_out:June 2024 | 29 | 0.286491 | 25 | -1.659077 | 5e-05 |
| leave_one_out:June 2025 | 29 | 0.288487 | 24 | -1.658006 | 5e-05 |
| leave_one_out:June 2026 | 29 | 0.305369 | 24 | -1.640199 | 5e-05 |
| leave_one_out:March 2025 | 29 | 0.29956 | 24 | -1.648337 | 5e-05 |
| leave_one_out:March 2026 | 29 | 0.304551 | 24 | -1.643744 | 5e-05 |
| leave_one_out:May 2024 | 29 | 0.261365 | 25 | -1.685141 | 5e-05 |
| leave_one_out:May 2025 | 29 | 0.299237 | 24 | -1.64727 | 5e-05 |
| leave_one_out:May 2026 | 29 | 0.306047 | 24 | -1.639521 | 5e-05 |
| leave_one_out:November 2024 | 29 | 0.297683 | 24 | -1.648814 | 5e-05 |
| leave_one_out:November 2025 | 29 | 0.305531 | 24 | -1.641437 | 5e-05 |
| leave_one_out:October 2024 | 29 | 0.292212 | 24 | -1.655226 | 5e-05 |
| leave_one_out:October 2025 | 29 | 0.303581 | 24 | -1.642912 | 5e-05 |
| leave_one_out:October 2026 | 29 | 0.305769 | 24 | -1.640261 | 5e-05 |
| leave_one_out:September 2024 | 29 | 0.289918 | 24 | -1.657051 | 5e-05 |
| leave_one_out:September 2025 | 29 | 0.305723 | 24 | -1.642181 | 5e-05 |
| leave_one_out:September 2026 | 29 | 0.305088 | 24 | -1.64048 | 5e-05 |
