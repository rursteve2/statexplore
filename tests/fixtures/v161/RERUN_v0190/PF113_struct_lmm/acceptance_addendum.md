# Acceptance addendum - tests/fixtures/v160/PF113_struct_lmm (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF113 - Crossed and multi-slope LMM; folder `tests/fixtures/v160/PF113_struct_lmm`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:19 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (18 files; tools/pf018/source_inputs.sha256 (PF113_struct_lmm/*): 18 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): OBJ rel 1e-9; PAR fixed abs 1e-4*max(1,|o|); EXACT counts / ids (tightest applied at each value) - source: README.md L19-21 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 11 (11 byte-identical). Values: 8858; EXACT 8858; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `crossed.csv` | yes | 1792 | 1792 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `disconnected.csv` | yes | 483 | 483 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `nested.csv` | yes | 3265 | 3265 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `rankdef.csv` | yes | 605 | 605 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `singular.csv` | yes | 243 | 243 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `slopes.csv` | yes | 1605 | 1605 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 12.4 | `expected.json` | yes | 225 | 225 | 0 | 0 | 0 |
| addendum_boundary | `addendum_boundary.py` | oracle | **PASS_EXACT** | 0 | 1.4 | `boundary.csv` | yes | 243 | 243 | 0 | 0 | 0 |
| addendum_boundary | `addendum_boundary.py` | oracle | **PASS_EXACT** | 0 | 1.4 | `expected_boundary.json` | yes | 7 | 7 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 9.6 | `reference_r.json` | yes | 381 | 381 | 0 | 0 | 0 |
| calibration_chibar | `calibration_chibar.R` | reference MC (native lme4) | **PASS_EXACT** | 0 | 70.6 | `calibration_chibar.json` | yes | 9 | 9 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, R6 2.6.1, RColorBrewer 1.1.3, Rcpp 1.1.2, Rdpack 2.6.6, S7 0.2.2, backports 1.5.1, base 4.6.2, boot 1.3.32, broom 1.0.13, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, farver 2.1.2, generics 0.1.4, ggplot2 4.0.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, gtable 0.3.6, jsonlite 2.0.0, lattice 0.23.1, lifecycle 1.0.5, lme4 2.1.0, lmerTest 3.2.1, magrittr 2.0.5, methods 4.6.2, minqa 1.2.8, nlme 3.1.171, nloptr 2.2.1, numDeriv 2016.8.1.1, parallel 4.6.2, pbkrtest 0.5.5, pillar 1.11.1, pkgconfig 2.0.3, purrr 1.2.2, rbibutils 2.4.1, reformulas 0.4.4, rlang 1.3.0, scales 1.4.0, splines 4.6.2, stats 4.6.2, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): generate: 113001, SEED; expected: none set in the script; addendum_boundary: 113002; reference: none set in the script; calibration_chibar: 113003

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

