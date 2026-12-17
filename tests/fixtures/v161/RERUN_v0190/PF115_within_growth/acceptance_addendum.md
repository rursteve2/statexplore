# Acceptance addendum - tests/fixtures/v160/PF115_within_growth (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF115 - Within-between and growth; folder `tests/fixtures/v160/PF115_within_growth`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:25 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (11 files; tools/pf018/source_inputs.sha256 (PF115_within_growth/*): 11 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): OBJ rel 1e-9; PAR estimate abs 1e-4*max(1,|o|), SE / df rel 1e-3 (tightest applied) - source: README.md L21-23 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 6 (6 byte-identical). Values: 6469; EXACT 6469; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.8 | `growth.csv` | yes | 1436 | 1436 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.8 | `growth_dup.csv` | yes | 1440 | 1440 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.8 | `wb.csv` | yes | 2541 | 2541 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 15.9 | `expected_oracle.json` | yes | 553 | 553 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 3.5 | `reference_r.json` | yes | 485 | 485 | 0 | 0 | 0 |
| reference_addendum | `reference_addendum.R` | reference | **PASS_EXACT** | 0 | 1.4 | `reference_r_addendum.json` | yes | 14 | 14 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, R6 2.6.1, RColorBrewer 1.1.3, Rcpp 1.1.2, Rdpack 2.6.6, S7 0.2.2, base 4.6.2, boot 1.3.32, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, farver 2.1.2, generics 0.1.4, ggplot2 4.0.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, gtable 0.3.6, jsonlite 2.0.0, lattice 0.23.1, lifecycle 1.0.5, lme4 2.1.0, lmerTest 3.2.1, magrittr 2.0.5, methods 4.6.2, minqa 1.2.8, nlme 3.1.171, nloptr 2.2.1, numDeriv 2016.8.1.1, pillar 1.11.1, pkgconfig 2.0.3, rbibutils 2.4.1, reformulas 0.4.4, rlang 1.3.0, scales 1.4.0, splines 4.6.2, stats 4.6.2, tibble 3.3.1, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): generate: 115001; expected: none set in the script; reference: none set in the script; reference_addendum: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

