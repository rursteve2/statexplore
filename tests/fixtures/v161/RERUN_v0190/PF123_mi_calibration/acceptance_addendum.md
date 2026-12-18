# Acceptance addendum - tests/fixtures/v160/PF123_mi_calibration (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF123 - MI calibration C1-C5 (native); folder `tests/fixtures/v160/PF123_mi_calibration`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:57 (UTC)
- **Campaign rerun status: REFERENCE_PASS_WITH_DEFERRALS**
- Manifest: PASS (15 files; tools/pf018/source_inputs.sha256 (PF123_mi_calibration/*): 15 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared exactly (value by value). PREDECLARED.md declares MC bands (bias / coverage vs truth), not a tolerance for re-execution; compared exactly (CONTRACTS.md 0.1 REPLAY: equality).

## Comparison counts

Output files compared: 11 (2 byte-identical). Values: 319447; EXACT 319447; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| summarize | `scripts/summarize.R` | reference (summary of the archived raw replicates) | **PASS_EXACT** | 0 | 1.3 | `summary.json` | yes | 971 | 971 | 0 | 0 | 0 |
| diagnostics | `scripts/diagnostics.R` | reference (post hoc diagnostics; reads the archived raw replicates) | **PASS_EXACT** | 0 | 1.6 | `diagnostics.json` | yes | 63 | 63 | 0 | 0 | 0 |
| c1_TAIL | `scripts/c1_pmm.R` | reference MC cell (native mice; est. 10 min) | **PASS_EXACT** | 0 | 401.6 | `raw/c1_TAIL (archived pilot + main replicates)` | no | 23024 | 23024 | 0 | 0 | 0 |
| c1_MCAR | `scripts/c1_pmm.R` | reference MC cell (native mice; est. 10 min) | **PASS_EXACT** | 0 | 403.2 | `raw/c1_MCAR (archived pilot + main replicates)` | no | 23024 | 23024 | 0 | 0 | 0 |
| c5_S | `scripts/c5_survey.R` | reference MC cell (native mice; est. 7 min) | **PASS_EXACT** | 0 | 334.8 | `raw/c5_S (archived pilot + main replicates)` | no | 23024 | 23024 | 0 | 0 | 0 |
| c3_A1 | `scripts/c3_alpha_icc.R` | reference MC cell (native mice; est. 21 min) | **PASS_EXACT** | 0 | 953.5 | `raw/c3_A1 (archived pilot + main replicates)` | no | 21022 | 21022 | 0 | 0 | 0 |
| c3_A2 | `scripts/c3_alpha_icc.R` | reference MC cell (native mice; est. 18 min) | **PASS_EXACT** | 0 | 880.3 | `raw/c3_A2 (archived pilot + main replicates)` | no | 21022 | 21022 | 0 | 0 | 0 |
| c4_F | `scripts/c4_efa.R` | reference MC cell (native mice; est. 28 min) | **PASS_EXACT** | 0 | 1552.6 | `raw/c4_F (archived pilot + main replicates)` | no | 115225 | 115225 | 0 | 0 | 0 |
| c2_A | `scripts/c2_twolevel.R` | reference MC cell (native mice; est. 29 min) | **PASS_EXACT** | 0 | 1337.7 | `raw/c2_A (archived pilot + main replicates)` | no | 23024 | 23024 | 0 | 0 | 0 |
| c2_C | `scripts/c2_twolevel.R` | reference MC cell (native mice; est. 31 min) | **PASS_EXACT** | 0 | 1608.9 | `raw/c2_C (archived pilot + main replicates)` | no | 23024 | 23024 | 0 | 0 | 0 |
| c2_B | `scripts/c2_twolevel.R` | reference MC cell (native mice; est. 38 min) | **PASS_EXACT** | 0 | 1934.4 | `raw/c2_B (archived pilot + main replicates)` | no | 46024 | 46024 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Committed values kept outside the campaign folder / excluded columns

- c1_TAIL: `raw/c1_TAIL (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c1_TAIL_main.csv` (SHA-256 ecde2a28af7c48c3e3ee43e7d0d332a706bc52ee29138f319972609d7d3381f2) + `E:/sx_v160_work/mi/calib/raw/c1_TAIL_pilot.csv` (SHA-256 9d1d9d034b37d905ef14545b47d1bf9aca1d8aa3dfc8216660fda560773555d1)
- c1_TAIL: `raw/c1_TAIL (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c1_MCAR: `raw/c1_MCAR (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c1_MCAR_main.csv` (SHA-256 fe0dcd8400fea5ac620b50d75fe99f1fc4a2b58e3cb0e79c3ac13e9c291046a2)
- c1_MCAR: `raw/c1_MCAR (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c5_S: `raw/c5_S (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c5_S_main.csv` (SHA-256 4c7ef19793fabdad43d3cd21c2ba7ed841a88aefd58a18f3012265fe4d1f0963) + `E:/sx_v160_work/mi/calib/raw/c5_S_pilot.csv` (SHA-256 5354348a65def486f7a644ddbcb6b227b368f62acf87b06563024fbcd81246cd)
- c5_S: `raw/c5_S (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c3_A1: `raw/c3_A1 (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c3_A1_main.csv` (SHA-256 ccadb667e2ce5a5a71d6f26ff335a39e92193a9d85898fc4dd34d6ecaf673727) + `E:/sx_v160_work/mi/calib/raw/c3_A1_pilot.csv` (SHA-256 c2396c18b4b47a816a9b012abbebab2d5d441b4543f29c87e556123e16c1d24c)
- c3_A1: `raw/c3_A1 (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c3_A2: `raw/c3_A2 (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c3_A2_main.csv` (SHA-256 5a0bc2464d53ea2c59b9cdbf9fd52a4c08a5d63daabcc275767178d4e2eaf340)
- c3_A2: `raw/c3_A2 (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c4_F: `raw/c4_F (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c4_F_main.csv` (SHA-256 38de22e14243917947dc4a58fc4ce194e94905dbfd29673fde33a4abf1fc515b) + `E:/sx_v160_work/mi/calib/raw/c4_F_pilot.csv` (SHA-256 65ccb725a9db7363e55a35bf18998378aa4866a8656a6f8aff9c814c63f96fe5)
- c4_F: `raw/c4_F (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c2_A: `raw/c2_A (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c2_A_main.csv` (SHA-256 48b52e7bd7f0dd386ece601cfa9f6ed6a34ece973b6a6d6aab14a6d9d23be0de) + `E:/sx_v160_work/mi/calib/raw/c2_A_pilot.csv` (SHA-256 452781235187a200a466ddd2e83cfd2230faeada81255676f013e3ac4f98e345)
- c2_A: `raw/c2_A (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c2_C: `raw/c2_C (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c2_C_main.csv` (SHA-256 311d62a585ee2042f8b0497f5b97d6ed1e3b779af8167b932af1cb39782eed59) + `E:/sx_v160_work/mi/calib/raw/c2_C_pilot.csv` (SHA-256 c4dcf9d901e6158beace9ffd2175ee3b6a5e3b20bf12c7e0aabf205267762ed8)
- c2_C: `raw/c2_C (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)
- c2_B: `raw/c2_B (archived pilot + main replicates)` = `E:/sx_v160_work/mi/calib/raw/c2_B_main.csv` (SHA-256 f16d8eb81c981817a89ae48cefa9cea73cfc6fd4558a30ef4e89658b633b288f) + `E:/sx_v160_work/mi/calib/raw/c2_B_pilot.csv` (SHA-256 1a91b8213b89adbc90cb0256c4dea0a8fd401d61f7b72d9564e64c346756cf23)
- c2_B: `raw/c2_B (archived pilot + main replicates)`: column(s) secs excluded (declared non-reference metadata, e.g. wall-clock seconds)

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `scripts/c2_twolevel.R cell D` | RERUN_DEFERRED_COST | 91.1 min (RESULTS.md) | archived raw replicates E:/sx_v160_work/mi/calib/raw/c2_D_*.csv (outside the library; SHA-256 in PF019_ALTERNATIVE_EVIDENCE_REQUEST.md), summary.json / RESULTS.md (committed), summarize step of this rerun |
| `scripts/c3_alpha_icc.R cell I1` | RERUN_DEFERRED_COST | 50.6 min (RESULTS.md) | archived raw replicates E:/sx_v160_work/mi/calib/raw/c3_I1_*.csv (outside the library; SHA-256 in PF019_ALTERNATIVE_EVIDENCE_REQUEST.md), summary.json / RESULTS.md (committed), summarize step of this rerun |
| `scripts/c3_alpha_icc.R cell I2` | RERUN_DEFERRED_COST | 51.0 min (RESULTS.md) | archived raw replicates E:/sx_v160_work/mi/calib/raw/c3_I2_*.csv (outside the library; SHA-256 in PF019_ALTERNATIVE_EVIDENCE_REQUEST.md), summary.json / RESULTS.md (committed), summarize step of this rerun |

## Notes

- The committed values of a cell rerun are the archived raw replicate CSVs of the v1.6.0 run (pilot r = 1-3 + main; outside the library, read only, SHA-256 recorded in run.json); compared keyed by (cell, method, r, estimand), first occurrence of a duplicated key kept (summarize.R's rule); the wall-clock column `secs` is not a reference value and is excluded.
- The cell reruns run r = 1..R in one process (the v1.6.0 run: pilot r = 1-3, then main); every replicate sets its own seed (BASE + r).
- summarize.R is re-executed on the archived raw replicates (read only) -> summary.json.

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: DBI 1.3.0, MASS 7.3.66, Matrix 1.7.6, R6 2.6.1, Rcpp 1.1.2, Rdpack 2.6.6, backports 1.5.1, base 4.6.2, boot 1.3.32, broom 1.0.13, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, generics 0.1.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, lifecycle 1.0.5, lme4 2.1.0, magrittr 2.0.5, methods 4.6.2, mice 3.20.0, minqa 1.2.8, mitools 2.7, nlme 3.1.171, nloptr 2.2.1, nnet 7.3.21, otel 0.3.0, pillar 1.11.1, pkgconfig 2.0.3, purrr 1.2.2, rbibutils 2.4.1, reformulas 0.4.4, rlang 1.3.0, rpart 4.1.27, splines 4.6.2, stats 4.6.2, stats4 4.6.2, survey 4.5, survival 3.8.12, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): summarize: none set in the script; diagnostics: 990000 + r; c1_TAIL: seed; c1_MCAR: seed; c5_S: 124499, seed; c3_A1: seed; c3_A2: seed; c4_F: seed; c2_A: seed; c2_C: seed; c2_B: seed

## Declared substitutions in the as-run copies (committed scripts unchanged)

- summarize: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- summarize: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- summarize: `RAW_DIR <- file.path(CALIB_DIR, "raw")` -> `RAW_DIR <- "E:/sx_v160_work/mi/calib/raw"` (1x)
- diagnostics: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- diagnostics: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- diagnostics: `RAW_DIR <- file.path(CALIB_DIR, "raw")` -> `RAW_DIR <- "E:/sx_v160_work/mi/calib/raw"` (1x)
- c1_TAIL: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c1_TAIL: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c1_MCAR: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c1_MCAR: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c5_S: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c5_S: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c3_A1: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c3_A1: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c3_A2: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c3_A2: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c4_F: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c4_F: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c2_A: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c2_A: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c2_C: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c2_C: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)
- c2_B: `source("E:/sx_v160_work/mi/calib/common.R")` -> `source("<SANDBOX>/tests/fixtures/v160/PF123_mi_calibration/scripts/common.R")` (1x)
- c2_B: `CALIB_DIR <- "E:/sx_v160_work/mi/calib"` -> `CALIB_DIR <- "<SANDBOX>/_out"` (1x)

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

