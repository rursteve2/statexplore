# Acceptance addendum - tests/fixtures/v160/PF117_mlmed (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF117 - Mediation/moderation; folder `tests/fixtures/v160/PF117_mlmed`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:28 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (25 files; tools/pf018/source_inputs.sha256 (PF117_mlmed/*): 25 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF |a-o| <= 1e-10*max(1,|o|) (tightest applied) - source: README.md L26-38 (CONTRACTS.md 0.1 tiers; CF named for the 2-2-1 cluster-level OLS; rel 2e-2 for Var(sigma_ab))

## Comparison counts

Output files compared: 15 (15 byte-identical). Values: 28542; EXACT 28542; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `few_clusters.csv` | yes | 400 | 400 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `med111_opp.csv` | yes | 1660 | 1660 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `med111_opp_binm.csv` | yes | 1660 | 1660 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `med111_rs.csv` | yes | 3176 | 3176 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `med211.csv` | yes | 2068 | 2068 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `med221.csv` | yes | 3080 | 3080 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `med221_ics.csv` | yes | 2916 | 2916 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `mod_cross.csv` | yes | 3126 | 3126 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `mod_glmm.csv` | yes | 2920 | 2920 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `modmed_first.csv` | yes | 3140 | 3140 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `modmed_second.csv` | yes | 3120 | 3120 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 53.6 | `expected.json` | yes | 430 | 430 | 0 | 0 | 0 |
| expected_addendum | `expected_addendum.py` | oracle | **PASS_EXACT** | 0 | 313.0 | `expected_addendum.json` | yes | 251 | 251 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 4.9 | `reference_r.json` | yes | 448 | 448 | 0 | 0 | 0 |
| reference_addendum | `reference_addendum.R` | reference | **PASS_EXACT** | 0 | 0.9 | `reference_addendum_r.json` | yes | 147 | 147 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `calibrate.py` | NOT_REFERENCE (application calibration) | per calibration_plan.json (MC of the application's ML-MED R code) | imports the application source (src/statexplore); committed calibration_plan.json (predeclared) and calibration_results.json |

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, R6 2.6.1, RColorBrewer 1.1.3, Rcpp 1.1.2, Rdpack 2.6.6, S7 0.2.2, base 4.6.2, boot 1.3.32, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, farver 2.1.2, generics 0.1.4, ggplot2 4.0.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, gtable 0.3.6, jsonlite 2.0.0, lattice 0.23.1, lavaan 0.7.4, lifecycle 1.0.5, lme4 2.1.0, lmerTest 3.2.1, magrittr 2.0.5, methods 4.6.2, minqa 1.2.8, mnormt 2.1.2, nlme 3.1.171, nloptr 2.2.1, numDeriv 2016.8.1.1, parallel 4.6.2, pbivnorm 0.6.0, pillar 1.11.1, pkgconfig 2.0.3, quadprog 1.5.8, rbibutils 2.4.1, reformulas 0.4.4, rlang 1.3.0, scales 1.4.0, splines 4.6.2, stats 4.6.2, stats4 4.6.2, tibble 3.3.1, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): generate: 117001, SEED; expected: none set in the script; expected_addendum: none set in the script; reference: none set in the script; reference_addendum: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

