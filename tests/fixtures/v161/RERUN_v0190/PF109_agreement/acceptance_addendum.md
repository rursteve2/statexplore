# Acceptance addendum - tests/fixtures/v160/PF109_agreement (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF109 - Rater agreement; folder `tests/fixtures/v160/PF109_agreement`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:18 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (18 files; tools/pf018/source_inputs.sha256 (PF109_agreement/*): 18 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF (closed forms) |a-o| <= 1e-10*max(1,|o|); EXACT for counts - source: README.md L22 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 15 (15 byte-identical). Values: 2604; EXACT 2604; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `expected_numpy.csv` | yes | 660 | 660 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `k2_degenerate.csv` | yes | 63 | 63 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `k2_nominal.csv` | yes | 243 | 243 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `k2_one_constant.csv` | yes | 78 | 78 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `k2_ordinal.csv` | yes | 213 | 213 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `k2_skew.csv` | yes | 303 | 303 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `kendall_alltied.csv` | yes | 28 | 28 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `kendall_incomplete.csv` | yes | 45 | 45 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `kendall_noties.csv` | yes | 45 | 45 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `kendall_ties.csv` | yes | 45 | 45 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `kripp2011.csv` | yes | 65 | 65 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `kripp_single.csv` | yes | 36 | 36 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `m_missing.csv` | yes | 230 | 230 | 0 | 0 | 0 |
| generate | `generate.py` | generator+oracle | **PASS_EXACT** | 0 | 1.2 | `m_nominal.csv` | yes | 306 | 306 | 0 | 0 | 0 |
| native_reference | `native_reference.R` | reference | **PASS_EXACT** | 0 | 1.0 | `expected_native.csv` | yes | 244 | 244 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: R6 2.6.1, base 4.6.2, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, generics 0.1.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, irr 0.85, irrCAC 1.4, lattice 0.23.1, lifecycle 1.0.5, lpSolve 5.6.23, magrittr 2.0.5, methods 4.6.2, mnormt 2.1.2, nlme 3.1.171, parallel 4.6.2, pillar 1.11.1, pkgconfig 2.0.3, psych 2.6.9, purrr 1.2.2, rlang 1.3.0, stats 4.6.2, stringi 1.8.9, stringr 1.6.0, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3, withr 3.0.3
- Seeds (as written in the scripts): generate: 20261214, SEED, s; native_reference: none set in the script

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

