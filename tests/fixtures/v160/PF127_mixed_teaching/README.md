# PF127_mixed_teaching (v1.6.0, workstream E, T02/T03)

Synthetic teaching fixtures for the structured mixed-model lessons (method.L02, method.L04), worked examples
ex.L02 / ex.L04 and the SIM14 simulation. No real persons; all data come from seeded generators.

| File | Generator / seed | How produced |
|---|---|---|
| `data/ds.pain_wards_long.csv` | `statexplore.teaching_library.datasets_mixed._pain_wards`, seed 160501 (numpy Generator(PCG64)) | `DATASETS["ds.pain_wards_long"].csv_text()` written as UTF-8 bytes; byte-pinned by `tests/test_v160_mixed_teach.py` |
| `data/ds.falls_wards.csv` | `datasets_mixed._falls`, seed 160502 | as above |
| `examples_reference.R` -> `examples_expected.json` | the two CSVs | independent native R (plain lme4 / lmerTest calls, explicit coding and nesting, optimum driven tighter than the package defaults); run `Rscript examples_reference.R <this folder> <repo>/r/library` (R 4.6.2, pinned library) BEFORE any app comparison |
| `sim14_reference.R` -> `sim14_reference.json` | 9 predeclared SIM14 settings | closed forms Z_t G Z_t' + sigma^2 built from an explicit G matrix in R (independent of `sim_mixed.py`); `Rscript sim14_reference.R <this folder> <repo>/r/library` |

Predeclared tolerances (fixed before the app comparison):
- worked examples: the PAR tier of CONTRACTS.md section 0.1 for fixed effects (relative 1e-4; the app uses the
  package-default optimizer, the reference a tighter optimum); variances / covariances / df / log-likelihood use the
  same relative 1e-4;
- SIM14 closed forms: CF tier (1e-10 relative); Monte Carlo means within 4.5 Monte Carlo SE (V15-PF14 rule).
- Exercise answer keys are recomputed in the test by numpy / scipy (independent of the app and of the r_check).
