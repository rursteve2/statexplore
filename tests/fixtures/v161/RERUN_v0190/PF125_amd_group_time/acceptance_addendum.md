# Acceptance addendum - tests/fixtures/v160/PF125_amd_group_time (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF125 - Group/time AMD; folder `tests/fixtures/v160/PF125_amd_group_time`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:07 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (20 files; tools/pf018/source_inputs.sha256 (PF125_amd_group_time/*): 20 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF (AIC / BIC) |a-o| <= 1e-10*max(1,|o|); OBJ abs 1e-6; PAR abs 1e-4*max(1,|o|) (tightest applied) - source: README.md L24-29 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 15 (15 byte-identical). Values: 38495; EXACT 38495; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `long_gauss.csv` | yes | 1205 | 1205 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `long_count.csv` | yes | 964 | 964 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `clustered_binary.csv` | yes | 1203 | 1203 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `clustered_ordinal.csv` | yes | 1203 | 1203 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `crossed.csv` | yes | 964 | 964 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_binary_cluster.csv` | yes | 6003 | 6003 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_count_cluster.csv` | yes | 2883 | 2883 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_crossed_new_a.csv` | yes | 2883 | 2883 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_crossed_new_both.csv` | yes | 1203 | 1203 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_gauss_cluster.csv` | yes | 3603 | 3603 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_gauss_forecast.csv` | yes | 1203 | 1203 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_mmrm_cluster.csv` | yes | 3603 | 3603 | 0 | 0 | 0 |
| folds_oracle | `tests/v160_amd_oracle.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `folds_ordinal_cluster.csv` | yes | 6003 | 6003 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 15.3 | `reference_r.json` | yes | 5556 | 5556 | 0 | 0 | 0 |
| reference_addendum | `reference_addendum.R` | reference | **PASS_EXACT** | 0 | 9.5 | `reference_addendum_r.json` | yes | 16 | 16 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `tests/v160_amd_calibrate.py (CALIBRATION.md)` | NOT_REFERENCE (application calibration) | - | MC of the application's conditional routes; CALIBRATION.md (committed) |

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, Rcpp 1.1.2, Rdpack 2.6.6, TMB 1.9.27, backports 1.5.1, base 4.6.2, boot 1.3.32, checkmate 2.3.4, compiler 4.6.2, datasets 4.6.2, generics 0.1.4, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, lme4 2.1.0, methods 4.6.2, minqa 1.2.8, mmrm 0.3.19, nlme 3.1.171, nloptr 2.2.1, numDeriv 2016.8.1.1, ordinal 2026.7.26, rbibutils 2.4.1, reformulas 0.4.4, splines 4.6.2, stats 4.6.2, stats4 4.6.2, tools 4.6.2, ucminf 1.2.3, utils 4.6.2
- Seeds (as written in the scripts): generate: 125001; folds_oracle: none set in the script; reference: none set in the script; reference_addendum: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

