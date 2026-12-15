# PF111 — matrices, PCA, extraction, KMO / Bartlett (workstream D, F01–F04)

Synthetic data only. Produced BEFORE any application run; the oracle never reads application output.

## Files
| File | What |
|---|---|
| `generate.py` | writes every CSV and `generating_truth.json` (seeds, true Lambda / Phi, design notes) |
| `*.csv` | datasets (header of item names, 1-based row order = row id, 6 decimals or integer codes, "" = missing, `\n`) |
| `corr12_matrix.csv` | 12 x 12 Pearson listwise correlation matrix of cont12 (17 significant digits); n_obs = 490 |
| `expected.py` -> `expected.json` | expected values from the numpy / scipy oracle `tests/v160_efa_oracle.py` only |
| `reference.R` -> `reference_r.json` | separate native R reference (psych, GPArotation, polycor, factanal), versions recorded |
| `contract.json` | route ids, tiers / tolerances (WS_EFA_NOTES.md section 2), packages, warning policy |

## Datasets (seeds in generate.py `SEEDS`, numpy `default_rng`)
- `cont12` n = 500 (listwise 490; 10 cells missing), p = 12, 3 correlated factors (Phi .30/.20/.25), simple structure
  .50–.80 + cross-loadings i04 (F2 .25) and i08 (F3 .20); item means 10..32, SDs 1..3.75.
- `cont24` n = 800, p = 24, 4 orthogonal factors x 6 items.
- `rankdef` n = 200, p = 6, i06 = i01 + i02 (3-decimal values): rank 5.
- `const` n = 100, p = 5, i05 constant (3).
- `ord8` n = 600, p = 8, 2 factors, 5 categories (1..5); asserted: every category observed, no empty bivariate cell.
- `bin6` n = 800, p = 6, one factor, 0/1 at thresholds -1..1.
- `mixed` n = 500, c1..c3 continuous, o1..o3 ordinal (4 categories).
- `sparse` n = 40, 4 items with 4 categories and strong correlation: empty bivariate cells by design.
- `pairwise_npd` n = 90, 3 items observed in disjoint pair blocks (r .9, .9, -.9): pairwise matrix not PD,
  listwise n = 0.
- `heywood` n = 150, p = 6, i01 a near-perfect indicator of factor 2: ML with m = 2 puts i01's uniqueness at the
  0.005 bound (verified with the numpy ML, factanal and psych::fa).
- `null8` n = 300, p = 8 independent normals (MAP minimum at m = 0).
- `tiny5` n = 40, p = 5, one factor (draw-level parallel-analysis checks, PF112).

## Commands (repository root, Windows python of the project venv / Rscript x64)
```
python tests/fixtures/v160/PF111_factor_matrices/generate.py
python tests/fixtures/v160/PF111_factor_matrices/expected.py
Rscript.exe E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices/reference.R
```

## Oracle vs native agreement (checked 2026-12-14, before any app run)
- eigen (R and S), PCA |V|, KMO / MSA, Bartlett chi2, SMC, pairwise R and per-pair n, rankdef eigenvalues: <= 5e-14.
- ML: F vs psych::fa and factanal <= 1.1e-10 (relative); uniquenesses vs factanal <= 7.7e-6; chi2 (Bartlett-corrected)
  vs factanal STATISTIC <= 5e-10; df exact. psych's / factanal's own optima lie 5e-9 / 4e-8 (log-likelihood units
  (n - 1) F / 2) above the scipy optimum, i.e. inside the OBJ tier (1e-6).
- PAF (min.err 1e-6, max.iter 1000): communalities <= 4e-15 and identical iteration counts (cont12 25).
- MINRES: communalities <= 9e-6 (PAR 1e-4); the oracle objective evaluated at psych's solution is 2e-11 above the
  oracle minimum. psych's `criteria["objective"]` for minres is NOT the residual sum of squares (not comparable).
- RMSEA 90 % CI: oracle (scipy ncx2) = an independent R uniroot / pchisq(ncp) inversion to 8 digits.
- Polychoric / tetrachoric: thresholds <= 4e-16; rho vs psych and polycor <= 2e-5. Cause: both native packages
  maximise with R's `optimize` default tolerance (~1e-4 in rho); the oracle's rho has a LOWER negative log-likelihood
  (by ~1e-11) on every checked pair. Within PAR (1e-4).
- Mixed: psych::mixedCor and polycor::hetcor(ML = FALSE) both use the Olsson et al. (1982) ad hoc polyserial
  estimator (r_xy sd_ML(y) / sum phi(tau)); the oracle's `R_adhoc_polyserial` matches them to 1.4e-5 (the polychoric
  block, see above). The two-step ML polyserial (`R_ml_two_step`) differs from them by up to 5e-3: a different
  estimator, not an error. An app using psych::mixedCor must be compared with `R_adhoc_polyserial`.
