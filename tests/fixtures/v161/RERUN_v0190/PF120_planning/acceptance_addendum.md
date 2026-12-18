# Acceptance addendum - tests/fixtures/v160/PF120_planning (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF120 - Reliability/EFA/GLMM planning; folder `tests/fixtures/v160/PF120_planning`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:06 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (8 files; tools/pf018/source_inputs.sha256 (PF120_planning/*): 8 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): EXACT n; SF rel 1e-7; PAR-like abs 1e-4 (tightest applied) - source: README.md L13-17 (CONTRACTS.md 0.1 / 7)

## Comparison counts

Output files compared: 4 (4 byte-identical). Values: 4060; EXACT 4060; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p04_reference | `p04_reference.R` | reference | **PASS_EXACT** | 0 | 4.0 | `expected_p04.json` | yes | 36 | 36 | 0 | 0 | 0 |
| factor_ordinal1 | `factor_reference.R` | reference (native replicates) | **PASS_EXACT** | 0 | 17.7 | `native_factor_ordinal1.csv` | yes | 808 | 808 | 0 | 0 | 0 |
| factor_strong2 | `factor_reference.R` | reference (native replicates) | **PASS_EXACT** | 0 | 11.3 | `native_factor_strong2.csv` | yes | 1608 | 1608 | 0 | 0 | 0 |
| factor_weak2 | `factor_reference.R` | reference (native replicates) | **PASS_EXACT** | 0 | 9.7 | `native_factor_weak2.csv` | yes | 1608 | 1608 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: GPArotation 2026.8.2, base 4.6.2, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, methods 4.6.2, mnormt 2.1.2, nlme 3.1.171, parallel 4.6.2, psych 2.6.9, stats 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): p04_reference: none set in the script; factor_ordinal1: D$seed; factor_strong2: D$seed; factor_weak2: D$seed

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

