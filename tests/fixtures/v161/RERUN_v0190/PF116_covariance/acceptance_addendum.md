# Acceptance addendum - tests/fixtures/v160/PF116_covariance (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF116 - Covariance and comparisons; folder `tests/fixtures/v160/PF116_covariance`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:26 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (15 files; tools/pf018/source_inputs.sha256 (PF116_covariance/*): 15 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): PAR fixed abs 1e-4*max(1,|o|), SD abs 1e-3, SE rel 1e-3; logLik abs 1e-5 (tightest applied at each value) - source: README.md L21-23

## Comparison counts

Output files compared: 9 (9 byte-identical). Values: 167584; EXACT 167584; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `asymp.csv` | yes | 1083 | 1083 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `balanced.csv` | yes | 1432 | 1432 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `irregular.csv` | yes | 1276 | 1276 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `logis.csv` | yes | 1803 | 1803 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 0.7 | `sparse.csv` | yes | 612 | 612 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 83.7 | `expected_oracle.json` | yes | 160376 | 160376 | 0 | 0 | 0 |
| expected_addendum | `expected_addendum.py` | oracle | **PASS_EXACT** | 0 | 6.6 | `expected_oracle_addendum.json` | yes | 42 | 42 | 0 | 0 | 0 |
| expected_addendum2 | `expected_addendum2.py` | oracle | **PASS_EXACT** | 0 | 6.3 | `expected_oracle_addendum2.json` | yes | 42 | 42 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 3.4 | `reference_r.json` | yes | 918 | 918 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: Matrix 1.7.6, Rcpp 1.1.2, Rdpack 2.6.6, TMB 1.9.27, backports 1.5.1, base 4.6.2, checkmate 2.3.4, compiler 4.6.2, datasets 4.6.2, generics 0.1.4, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, methods 4.6.2, mmrm 0.3.19, nlme 3.1.171, rbibutils 2.4.1, stats 4.6.2, stats4 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): generate: 116001; expected: none set in the script; expected_addendum: none set in the script; expected_addendum2: none set in the script; reference: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

