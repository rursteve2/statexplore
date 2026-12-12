# v1.5.0 missing-data / MI reference cases (workstream `mi`) — PROPOSED / NOT_RUN until the app comparisons pass

Provisional ids per handoff 09 (`V15-PFxx`); permanent PF ids are assigned by the integrator after reconciling the
library. Pinned before the implementation commit. Synthetic data only.

| Case | Inputs | Independent oracle(s) | Expected file | Comparison rule |
|---|---|---|---|---|
| V15-PF01 | `pf01_states.csv` (40 rows, 20 participants x 2 waves, 4 sites); `SX009_Missingness.csv` (PF042, byte copy, SHA-256 checked) | `ref_pf01.R` (base R, hand-written state rules) ; PF042 accepted `expected.csv` (n_missing / masks) | `V15-PF01/expected.json` | exact (integers, row ids, pattern strings) |
| V15-PF02 | `pf02_mar.csv`, `pf02_mcar.csv` (n = 200, 3 continuous), adverse `pf02_singular/categorical/complete/allmissing/toofew.csv`, `pf02_known_params.json` | (1) `naniar::mcar_test` 1.1.0 (norm 1.0-11.1, default criterion; recorded only); (2) `norm::em.norm(criterion = 1e-12)` + Little d2 written in R; (3) fixed-parameter d2 with the known generator mu / Sigma (R) | `V15-PF02/expected.json` | vs (2): statistic abs 1e-7 + rel 1e-7, p rel 1e-6, mu / Sigma abs 1e-7 (EM optimizer class, both sides converged to 1e-12); vs (3): rel 1e-12 + abs 1e-12; df / pattern counts exact. Adverse: the app refuses with the capability ids in `mi_predeclared_defaults.json` (naniar returns numbers for all five, e.g. df = 0 with p = 0 — recorded to show why) |
| V15-PF03 | `SX009_Missingness.csv` (PF044 data and model: y_mar ~ x + group, PMM donors 5, m = 3, maxit = 3, seed 44004) | `ref_mice_cases.R` (native mice 3.20.0 called directly, stream protocol below) | `mi_mice_reference.json` `pf03` | imputed values bit-identical (hex), rows identical; invariants: observed unchanged, donor membership, distinct chains |
| V15-PF04 | `pf04_categorical.csv` (n = 240; logreg b, polyreg c, polr o, pmm z; m = 2, maxit = 3, seed 4404); `pf04_adverse.csv` | `ref_mice_cases.R` `pf04`, `pf04_reversed` (ordinal level order reversed) | `mi_mice_reference.json` | level codes identical; level membership; reversed order reproduces `pf04_reversed`; adverse: separation / sparse flags, stale plan after a level-order change refused |
| V15-PF05 | `pf05_passive.csv` (n = 150; passive bmi = w / h^2 and xz = x * z; structural preg when sex == 1; m = 2, maxit = 4, seed 5505); `pf05_adverse.csv` | `ref_mice_cases.R` `pf05` | `mi_mice_reference.json` | values bit-identical; passive relation rel 1e-12 + abs 1e-12; structural cells untouched; adverse: cycle, inconsistent derived value, id / cluster / weight targets, missing design key |
| V15-PF13 | `pf13_mc.csv`; `pf13_cases.json` | rule table (hand-computed); `ref_mice_cases.R` `pf13` (8 chains, seed 1313) for the extension; designed MC experiment (40 replicate sets) | `pf13_cases.json`, `mi_mice_reference.json` | exact m; extension bit-identical; MC ratio inside the predeclared chi-square bounds |
| V15-PF10a (M11 engine side) | `V15-PF13/pf13_mc.csv` (continuous y ~ x), `V15-PF04/pf04_categorical.csv` (binary b ~ x); seeds 1010 / 2020, m = 2, maxit = 3 | `ref_mnar.R`: native `mice.impute.mnar.norm` / `mnar.logreg` with `ums` deltas 0, -0.5, 1.25 (continuous) and 0, 1, -2 (binary) + `norm` / `logreg` on the same streams; independent algebra (header of ref_mnar.R) | `V15-PF10a/mnar_reference.json` | bit-identical replay; delta shift exact up to one rounding (abs 1e-12 x max(1, abs(value))); zero delta bit-identical to norm / logreg; binary monotone subset; adverse: ordinal / nominal / multilevel / nonfinite delta / bounds refused |
| V15-PF16 (storage) | archives written by the app | adverse list `mi_pf16_storage_cases.json` | — | each case fails closed with the stated capability id |
| V15-PF17 | `V15-PF17/design.json` (3 DGPs, 500 replicates, seeds predeclared) | designed MC experiment, Rubin formulas in the experiment script | run output | coverage / bias bands with MC SE (long run: integrator) |

## Engine contract pinned by the native references (V15-PF03..05, PF13)

* One mice chain per imputation k = 1..m: `mice(m = 1, maxit = K, seed = NA, printFlag = FALSE)` on RNG stream k:
  `RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)`; stream k = `parallel::nextRNGStream` applied k
  times. Extensions use the next unused stream indices (never reused).
* data.frame columns in the plan's variable order; numeric -> double (the app transfers C99 hex text, exact);
  categorical (binary / nominal / ordinal) -> UNORDERED factor with levels `L1..Lk` in the declared level order
  (treatment contrasts as predictors; polr uses the level order).
* `method`, `predictorMatrix` (0/1, rows = imputed variable, passive rows 0), `where = is.na & eligible` (structural
  cells FALSE), `visitSequence` as integer column indices (a single character name is a mice keyword), `blots` for pmm
  donors, passive method `~I(<expression in column names>)`.

## Reproduce

```
python generate_mi_fixtures.py <tests/fixtures/v150> <PF042_048/datasets/SX009_Missingness.csv>
Rscript ref_pf01.R <tests/fixtures/v150/V15-PF01>           # base R + jsonlite
Rscript ref_pf02.R <tests/fixtures/v150/V15-PF02>           # R_LIBS = reference library (norm, naniar) + app library
Rscript ref_mice_cases.R <tests/fixtures/v150>              # app library (mice 3.20.0)
Rscript ref_mnar.R <tests/fixtures/v150>                    # app library (mice 3.20.0)
```
R 4.6.2 (ucrt), mice 3.20.0, norm 1.0-11.1, naniar 1.1.0 (reference library only, never used by the app).
Inputs are hashed in each case's `INPUTS.sha256`.
