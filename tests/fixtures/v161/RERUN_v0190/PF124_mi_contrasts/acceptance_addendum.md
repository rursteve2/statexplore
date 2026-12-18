# Acceptance addendum - tests/fixtures/v160/PF124_mi_contrasts (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF124 - Custom MI contrasts and sensitivity; folder `tests/fixtures/v160/PF124_mi_contrasts`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:07 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (6 files; tools/pf018/source_inputs.sha256 (PF124_mi_contrasts/*): 6 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF |a-o| <= 1e-10*max(1,|o|) - source: README.md L8-9 (CONTRACTS.md 0.1)

## Comparison counts

Output files compared: 3 (3 byte-identical). Values: 12102; EXACT 12102; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| oracle | `oracle.R` | oracle | **PASS_EXACT** | 0 | 0.4 | `expected.csv` | yes | 236 | 236 | 0 | 0 | 0 |
| generate | `generate.R` | generator | **PASS_EXACT** | 0 | 1.5 | `PF124_data.csv` | yes | 1057 | 1057 | 0 | 0 | 0 |
| generate | `generate.R` | generator | **PASS_EXACT** | 0 | 1.5 | `PF124_completions.csv` | yes | 10809 | 10809 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Notes

- generate.R is a native mice replay of the FROZEN completions (seeded); oracle.R reads the committed completions (each step in its own sandbox).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: R6 2.6.1, Rcpp 1.1.2, backports 1.5.1, base 4.6.2, broom 1.0.13, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, dplyr 1.2.1, generics 0.1.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, lattice 0.23.1, lifecycle 1.0.5, magrittr 2.0.5, methods 4.6.2, mice 3.20.0, nnet 7.3.21, pillar 1.11.1, pkgconfig 2.0.3, purrr 1.2.2, rlang 1.3.0, rpart 4.1.27, stats 4.6.2, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): oracle: none set in the script; generate: 124001

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

