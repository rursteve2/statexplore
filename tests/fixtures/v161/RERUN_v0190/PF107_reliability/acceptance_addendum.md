# Acceptance addendum - tests/fixtures/v160/PF107_reliability (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF107 - Alpha, KR, split/item, intervals; folder `tests/fixtures/v160/PF107_reliability`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:18 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (12 files; tools/pf018/source_inputs.sha256 (PF107_reliability/*): 12 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared exactly (value by value). The folder has no README / contract; no tolerance is declared in it.

## Comparison counts

Output files compared: 9 (9 byte-identical). Values: 7127; EXACT 7127; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `cong50.csv` | yes | 306 | 306 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `const.csv` | yes | 164 | 164 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `expected.json` | yes | 233 | 233 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `negcov.csv` | yes | 303 | 303 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `rasch300.csv` | yes | 2408 | 2408 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `rasch_eq.csv` | yes | 1806 | 1806 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `tau300.csv` | yes | 1806 | 1806 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.3 | `zerotot.csv` | yes | 42 | 42 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 0.6 | `reference_r.json` | yes | 59 | 59 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `mc_calibration.R` | NOT_REFERENCE (application calibration) | alpha R = 2000 x B = 2000 BCa + omega R = 500 x B = 1000 (~4 s per dataset) + cluster R = 1000 x B = 1000: several hours | runs the application's own helper code (analysis/reliability_r.py REL_R); results in docs/v1.6.0/WS_REL_NOTES.md (calibration section); not a reference script |

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: L'Ecuyer-CMRG, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: base 4.6.2, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, methods 4.6.2, mnormt 2.1.2, nlme 3.1.171, parallel 4.6.2, psych 2.6.9, stats 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): generate: 107005, 107006, 107007, seed; reference: seed

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

