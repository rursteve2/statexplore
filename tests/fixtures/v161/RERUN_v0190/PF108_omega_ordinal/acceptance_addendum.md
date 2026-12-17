# Acceptance addendum - tests/fixtures/v160/PF108_omega_ordinal (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF108 - Omega and ordinal reliability; folder `tests/fixtures/v160/PF108_omega_ordinal`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:18 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (18 files; tools/pf018/source_inputs.sha256 (PF108_omega_ordinal/*): 18 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared exactly (value by value). The folder has no README / contract; no tolerance is declared in it.

## Comparison counts

Output files compared: 14 (14 byte-identical). Values: 130564; EXACT 130564; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `bif3.csv` | yes | 12012 | 12012 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `bin5.csv` | yes | 15005 | 15005 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `expected.json` | yes | 293 | 293 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `heywood.csv` | yes | 603 | 603 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `hier3.csv` | yes | 12012 | 12012 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `hier4.csv` | yes | 12012 | 12012 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `one500.csv` | yes | 3006 | 3006 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `ord4.csv` | yes | 15005 | 15005 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `ord5.csv` | yes | 24006 | 24006 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 7.6 | `sparse.csv` | yes | 366 | 366 | 0 | 0 | 0 |
| generate_add1 | `generate_add1.py` | generator+oracle | **PASS_EXACT** | 0 | 2.4 | `ord5b.csv` | yes | 36006 | 36006 | 0 | 0 | 0 |
| generate_add1 | `generate_add1.py` | generator+oracle | **PASS_EXACT** | 0 | 2.4 | `expected_add1.json` | yes | 81 | 81 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 1.9 | `reference_r.json` | yes | 120 | 120 | 0 | 0 | 0 |
| reference_add1 | `reference_add1.R` | reference | **PASS_EXACT** | 0 | 0.7 | `reference_add1_r.json` | yes | 37 | 37 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: GPArotation 2026.8.2, admisc 0.42, base 4.6.2, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, lavaan 0.7.4, methods 4.6.2, mnormt 2.1.2, mvtnorm 1.4.2, nlme 3.1.171, parallel 4.6.2, pbivnorm 0.6.0, polycor 0.8.2, psych 2.6.9, quadprog 1.5.8, stats 4.6.2, stats4 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): generate: 108001, seed; generate_add1: none set in the script; reference: none set in the script; reference_add1: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

