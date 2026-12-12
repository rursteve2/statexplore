# V15-PF07 — core MI routes on actual fits: mean, independent / Welch / paired difference, OLS, ANCOVA, logistic, Poisson with / without exposure (provisional id)

Status: PROPOSED / pinned before the application route implementation (`statexplore.mi.routes`). Fixed completed
datasets: route extraction + pooling are deterministic replays; no stochastic MI validity claim (see V15-PF17).

## Data (synthetic only)
`gen_data.R` (seed 15007, Mersenne-Twister / Inversion / Rejection; mice 3.20.0): n = 160, `id`; `grp` (1 = A,
2 = B); `arm3` (1 = Control, 2 = Low, 3 = High); `x1`, `x2` continuous; `y` continuous outcome; `pre` / `post` paired
measurements; `ybin` (0 = No, 1 = Yes); `time` exposure (never missing); `count`. MAR missingness depending on
always-observed variables: x1 17, x2 13, y 27, post 21, ybin 24, count 27 missing; 74 complete cases.
`PF07_data.csv` (incomplete data as given to the application), `PF07_full_truth.csv` (withheld truth, never given to
the app), `PF07_completions.csv` (m = 5 completions, long form `.imp`, `.id`; PMM for continuous / counts, logreg for
ybin; observed cells verified unchanged in the generator). The CSV text is the input (15 significant digits).

## Configurations (route, production analysis, estimand, complete-data df convention)
| id | route | production key | estimand | nu_com |
|---|---|---|---|---|
| C01 | MI-R01 | t_one_sample (y) | mean of y | n − 1 |
| C02 | MI-R01 | t_independent (y by grp) | mean(A) − mean(B) (t.test level order) | n1 + n2 − 2 |
| C03 | MI-R01 | t_welch (y by grp) | mean(A) − mean(B), U = v1/n1 + v2/n2 | min over imputations of the Welch df (declared, conservative) |
| C04 | MI-R02 | t_paired (first post, second pre) | mean(post − pre), pair rows | n − 1 |
| C05 | MI-R03 | lm (y ~ x1 + x2 + grp + arm3) | coefficients, contrast arm3 High − Low, D1 arm3 / all slopes | n − p |
| C06 | MI-R03 | ancova (y; factor arm3; covariate x1 mean-centred per completed set) | the production model's common-slopes lm (`sx_h0`): adjusted level differences, slope, D1 arm3 | n − p |
| C07 | MI-R04 | logistic (ybin ~ x1 + grp; event Yes) | log-odds coefficients, OR = exp(pooled bounds) | ∞ (z inference) |
| C08 | MI-R05 | glm_poisson (count ~ x1 + grp, exposure time) | log-rate coefficients, offset log(time) once, IRR | ∞ |
| C09 | MI-R05 | glm_poisson (count ~ x1 + grp, no exposure) | log-mean coefficients, count ratio | ∞ |

## Oracles
1. `oracle_native.R`: plain R (`t.test`, `lm`, `glm` written independently of StatExplore) per completion; pooling by
   mice 3.20.0 `pool.scalar` and `pool(as.mira(fits), dfcom = declared)` (cross-route identity checked); joint tests
   by mitml 0.4-5 `.D1` (Reiter df for finite nu_com). Writes `expected_native.csv`.
2. `oracle_python.py`: closed forms (t tests), numpy QR least squares, fully converged Newton IRLS (numpy / pandas
   only). Writes `expected_python.csv`.
`build_expected.py` checks agreement (log `logs/oracle_agreement.log`, 0 disagreements) and writes `expected.csv` (the
native values) with tolerance classes `fit` (per-imputation est / cov / df / n: 1e-9 × scale) and `pool` (1e-9 ×
scale; log p max(1e-9|log p|, 1e-12)). Disclosed: the inherited production logistic uses `stats::glm` default control
(epsilon 1e-8), so R's covariance carries ~1e-4 relative error against the fully converged MLE (measured 1.7e-4);
Poisson (epsilon 1e-11) ~2e-8. The application must reproduce the production R values.

## Adverse controls (`gen_adverse.py` → `adverse/`, `adverse.json`; expected outcomes predeclared)
AD1 invalid count in one imputation → that fit fails, pooled result withheld (`fit_failed`, imputation 3);
AD2 one completed set still incomplete → different sample (`incomplete_completed_data`);
AD3 imputed category outside the variable's codes (`invalid_category`);
AD4 complete separation in one imputation (separate 20-row data) → pooled logistic withheld (`separation`);
AD5 offset given twice (`offset_twice`); AD6 an observed value altered (`observed_changed`);
AD7 exposure altered in one completion (`observed_changed`: exposure is a design variable, never imputed);
AD8 m = 1 (`m_lt_2`).

Reproduce: `Rscript gen_data.R <dir> <app lib>; Rscript oracle_native.R <dir> <app lib> <ref lib>;
python oracle_python.py; python build_expected.py; python gen_adverse.py`. SHA-256: `SHA256SUMS`.
