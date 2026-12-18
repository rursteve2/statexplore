# Acceptance addendum - tests/fixtures/v161/PF121_mi_plans (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF121 - Questionnaire and multilevel MI plans (I01-I03); folder `tests/fixtures/v161/PF121_mi_plans`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:08 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (17 files; SHA256SUMS.txt: 16 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): REPLAY (bit-identical draws) / EXACT; CF |a-o| <= 1e-10*max(1,|o|) for the pooled mean (tightest applied) - source: contract.json `tiers` (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 11 (11 byte-identical). Values: 9893; EXACT 9893; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `data_i01.csv` | yes | 903 | 903 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `data_i02.csv` | yes | 906 | 906 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `data_i03.csv` | yes | 1806 | 1806 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `native_i01/data.csv` | yes | 903 | 903 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `native_i01/where.csv` | yes | 301 | 301 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `native_i02/data.csv` | yes | 755 | 755 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `native_i02/where.csv` | yes | 453 | 453 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `native_i03/data.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| generate | `generate_pf121.py` | generator | **PASS_EXACT** | 0 | 0.7 | `native_i03/where.csv` | yes | 903 | 903 | 0 | 0 | 0 |
| replay | `replay_pf121.R` | reference (native mice replay) | **PASS_EXACT** | 0 | 3.5 | `expected_native.json` | yes | 1398 | 1398 | 0 | 0 | 0 |
| oracle | `oracle_pf121.py` | oracle | **PASS_EXACT** | 0 | 0.2 | `expected_oracle.json` | yes | 60 | 60 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: L'Ecuyer-CMRG, Inversion, Rejection
- R library paths (in order): `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, R6 2.6.1, Rcpp 1.1.2, Rdpack 2.6.6, backports 1.5.1, base 4.6.2, boot 1.3.32, broom 1.0.13, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, generics 0.1.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, lifecycle 1.0.5, lme4 2.1.0, magrittr 2.0.5, methods 4.6.2, mice 3.20.0, minqa 1.2.8, nlme 3.1.171, nloptr 2.2.1, nnet 7.3.21, parallel 4.6.2, pillar 1.11.1, pkgconfig 2.0.3, purrr 1.2.2, rbibutils 2.4.1, reformulas 0.4.4, rlang 1.3.0, rpart 4.1.27, splines 4.6.2, stats 4.6.2, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): generate: seed; replay: seed; oracle: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

