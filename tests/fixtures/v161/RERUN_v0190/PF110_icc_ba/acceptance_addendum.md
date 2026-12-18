# Acceptance addendum - tests/fixtures/v160/PF110_icc_ba (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF110 - ICC, BA, CCC, SEM/MDC; folder `tests/fixtures/v160/PF110_icc_ba`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:19 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (33 files; tools/pf018/source_inputs.sha256 (PF110_icc_ba/*): 33 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF closed forms |a-o| <= 1e-10*max(1,|o|); SF rel 1e-7; PAR / OBJ for REML (tightest applied) - source: README.md L23-24 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 20 (20 byte-identical). Values: 6092; EXACT 6092; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_large.csv` | yes | 1803 | 1803 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_nonpositive.csv` | yes | 39 | 39 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_paired.csv` | yes | 123 | 123 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_positive.csv` | yes | 138 | 138 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_proportional.csv` | yes | 153 | 153 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_repeated_rows.csv` | yes | 63 | 63 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ba_replicates.csv` | yes | 224 | 224 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ccc_constant.csv` | yes | 33 | 33 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `ccc_pairs.csv` | yes | 108 | 108 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `expected_numpy.csv` | yes | 1056 | 1056 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `icc_balanced.csv` | yes | 155 | 155 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `icc_negative.csv` | yes | 44 | 44 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `icc_scale.csv` | yes | 155 | 155 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `icc_unbalanced_wide.csv` | yes | 155 | 155 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `icc_zero.csv` | yes | 36 | 36 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `vc_balanced.csv` | yes | 363 | 363 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `vc_crossed.csv` | yes | 420 | 420 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `vc_disconnected.csv` | yes | 123 | 123 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 5.9 | `vc_oneway.csv` | yes | 285 | 285 | 0 | 0 | 0 |
| native_reference | `native_reference.R` | reference | **PASS_EXACT** | 0 | 1.8 | `expected_native.csv` | yes | 616 | 616 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `mc/mc_closed.py, mc/mc_mover.py, mc/mc_pilot.py` | NOT_REFERENCE (application calibration) | R = 2000 per check (MC-A05 / A06 / A07 / A08) | import statexplore.analysis.agreement_r (production helper library); committed results mc/mc_closed_results.csv, mc/full_a06.csv, full_a08*.csv, logs; PROTOCOL.md |

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, Rcpp 1.1.2, Rdpack 2.6.6, base 4.6.2, boot 1.3.32, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, irr 0.85, lattice 0.23.1, lme4 2.1.0, lpSolve 5.6.23, methods 4.6.2, minqa 1.2.8, mnormt 2.1.2, nlme 3.1.171, nloptr 2.2.1, parallel 4.6.2, psych 2.6.9, rbibutils 2.4.1, reformulas 0.4.4, splines 4.6.2, stats 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): generate: 20261215, SEED, s; native_reference: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

