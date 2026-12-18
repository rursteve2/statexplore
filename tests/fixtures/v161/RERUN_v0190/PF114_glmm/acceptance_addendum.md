# Acceptance addendum - tests/fixtures/v160/PF114_glmm (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF114 - GLMM expansion and diagnostics; folder `tests/fixtures/v160/PF114_glmm`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:21 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (19 files; tools/pf018/source_inputs.sha256 (PF114_glmm/*): 19 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): QUAD log-lik abs 1e-5; Laplace abs 1e-6 (tightest applied) - source: README.md L25-26 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 14 (14 byte-identical). Values: 14141; EXACT 14141; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `bin_cloglog.csv` | yes | 1503 | 1503 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `bin_probit.csv` | yes | 1503 | 1503 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `bin_rs.csv` | yes | 1503 | 1503 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `bin_trials.csv` | yes | 1284 | 1284 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `gamma_ri.csv` | yes | 963 | 963 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `nb2_poisson.csv` | yes | 963 | 963 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `nb2_ri.csv` | yes | 1284 | 1284 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `nb2_rs.csv` | yes | 963 | 963 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `ordinal.csv` | yes | 1203 | 1203 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `pois_ri.csv` | yes | 1284 | 1284 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `pois_rs.csv` | yes | 963 | 963 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.7 | `separation.csv` | yes | 483 | 483 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 257.9 | `expected.json` | yes | 158 | 158 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 21.0 | `reference_r.json` | yes | 84 | 84 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: GLMMadaptive 0.9.9, MASS 7.3.66, Matrix 1.7.6, RTMB 3.0, Rcpp 1.1.2, Rdpack 2.6.6, TH.data 1.1.5, TMB 1.9.27, base 4.6.2, boot 1.3.32, cli 3.6.6, codetools 0.2.20, compiler 4.6.2, datasets 4.6.2, emmeans 2.0.4, estimability 2.0.0, glmmTMB 1.1.15.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, lme4 2.1.0, matrixStats 1.5.0, methods 4.6.2, mgcv 1.9.4, minqa 1.2.8, multcomp 1.4.32, mvtnorm 1.4.2, nlme 3.1.171, nloptr 2.2.1, numDeriv 2016.8.1.1, ordinal 2026.7.26, parallel 4.6.2, rbibutils 2.4.1, reformulas 0.4.4, rlang 1.3.0, sandwich 3.1.3, splines 4.6.2, stats 4.6.2, survival 3.8.12, tools 4.6.2, ucminf 1.2.3, utils 4.6.2, zoo 1.9.1
- Seeds (as written in the scripts): generate: 114001, SEED; expected: none set in the script; reference: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

