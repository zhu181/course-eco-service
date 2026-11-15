| knob | parameter | physical share (fraction of monthly value variance) | interpretation |
| --- | --- | --- | --- |
| baseline | none (phase-2 mapping) | 1.22e-05 | market channel explains 1.22e-05 of the monthly value variance |
| dS scaling (k) | k = 1 | 1.22e-05 | saturating: both channels scale like k^2, the share stops at 1.12e-04 |
| dS scaling (k) | k = 10 | 7.66e-05 | saturating: both channels scale like k^2, the share stops at 1.12e-04 |
| dS scaling (k) | k = 100 | 1.07e-04 | saturating: both channels scale like k^2, the share stops at 1.12e-04 |
| dS scaling (k) | k = 1000 | 1.11e-04 | saturating: both channels scale like k^2, the share stops at 1.12e-04 |
| dS scaling (k) | k = 1e+06 | 1.12e-04 | saturating: both channels scale like k^2, the share stops at 1.12e-04 |
| dS scaling (k) | analytic limit (k -> inf) | 1.12e-04 | analytic asymptote (per-month median 9.33e-05); the knob can never reach 5% |
| Dirichlet concentration (c) | c = 30 | 1.22e-05 | widest admissible market belief; posterior sd of the implied shift 0.0054 degC |
| Dirichlet concentration (c) | c = 3 | 9.53e-05 | widest admissible market belief; posterior sd of the implied shift 0.0151 degC |
| Dirichlet concentration (c) | c = 0.3 | 2.89e-04 | widest admissible market belief; posterior sd of the implied shift 0.0265 degC |
| Dirichlet concentration (c) | c = 0.01 | 3.77e-04 | widest admissible market belief; posterior sd of the implied shift 0.0301 degC |
| Dirichlet concentration (c) | c = 0.001 | 2.02e-04 | widest admissible market belief; posterior sd of the implied shift 0.0220 degC |
| structural ceiling | c = 0.01 (best) | 3.77e-04 | max market-channel share under the ladder geometry; 133x below the 5% target |
| market mispricing (sigma) | sigma = 0 degC | 1.22e-05 | 0.005 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.005 degC | 2.15e-05 | 0.008 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.01 degC | 4.93e-05 | 0.012 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.02 degC | 1.61e-04 | 0.021 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.05 degC | 9.38e-04 | 0.050 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.1 degC | 3.70e-03 | 0.100 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.15 degC | 8.23e-03 | 0.150 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.2 degC | 1.45e-02 | 0.200 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.3 degC | 3.15e-02 | 0.301 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 0.5 degC | 7.95e-02 | 0.501 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 1 degC | 2.23e-01 | 1.002 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma = 2 degC | 4.04e-01 | 2.004 degC posterior sd of the implied shift |
| market mispricing (sigma) | sigma* = 0.3847 degC | 5.00e-02 | 5% threshold; 1.60 ladder steps, 12.7x the largest expressible dispersion |
| pi dispersion (f) | f = 1 | 1.22e-05 | pi sd 108.79 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f = 0.1 | 1.22e-03 | pi sd 10.88 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f = 0.05 | 4.85e-03 | pi sd 5.44 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f = 0.02 | 2.92e-02 | pi sd 2.18 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f = 0.015 | 5.02e-02 | pi sd 1.63 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f = 0.01 | 1.04e-01 | pi sd 1.09 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f = 0.005 | 2.95e-01 | pi sd 0.54 USD/tCO2 (E[pi] = 120.78) |
| pi dispersion (f) | f* = 0.01505 | 5.00e-02 | 5% threshold; pi sd must fall from 108.79 to 1.64 USD/tCO2 (66x narrower) |

Note: 'physical share' is the share of the monthly Monte Carlo value variance explained by the market (physical) channel, averaged over the 30 settled months; the pooled share (sum of variances) is in data/processed/threshold_sweep.csv. Parameters: k multiplies the market-implied temperature-anomaly shift (dimensionless), c is the Dirichlet concentration of the market-belief posterior (dimensionless), sigma is the sd of the market mispricing error (degC) and f multiplies the dispersion of the shadow price pi around E[pi] (dimensionless). E[pi] = 120.78 USD/tCO2; the target share is 5%.
