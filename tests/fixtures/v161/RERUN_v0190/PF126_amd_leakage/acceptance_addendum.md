# Acceptance addendum - tests/fixtures/v160/PF126_amd_leakage (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF126 - MI/AMD leakage adverse; folder `tests/fixtures/v160/PF126_amd_leakage`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:07 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (8 files; tools/pf018/source_inputs.sha256 (PF126_amd_leakage/*): 8 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): EXACT (training-artefact identity); PAR abs 1e-4 (tightest applied) - source: README.md L16-19

## Comparison counts

Output files compared: 5 (5 byte-identical). Values: 4542; EXACT 4542; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `base.csv` | yes | 1510 | 1510 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `perturbed_x.csv` | yes | 1510 | 1510 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `perturbed_y.csv` | yes | 1510 | 1510 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `perturb_subjects.txt` | yes | 1 | 1 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 1.3 | `reference_r.json` | yes | 11 | 11 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: R6 2.6.1, Rcpp 1.1.2, backports 1.5.1, base 4.6.2, broom 1.0.13, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, generics 0.1.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, lifecycle 1.0.5, magrittr 2.0.5, methods 4.6.2, mice 3.20.0, nnet 7.3.21, pillar 1.11.1, pkgconfig 2.0.3, purrr 1.2.2, rlang 1.3.0, rpart 4.1.27, stats 4.6.2, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): generate: 126001; reference: 126

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

