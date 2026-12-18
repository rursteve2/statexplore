# Acceptance addendum - tests/fixtures/v160/PF119_refit_power (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF119 - Model-refit power; folder `tests/fixtures/v160/PF119_refit_power`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:34 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (72 files; tools/pf018/source_inputs.sha256 (PF119_refit_power/*): 72 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): dataset identity EXACT; known covariance CF |a-o| <= 1e-10*max(1,|o|) (tightest applied) - source: README.md L13-20 (CONTRACTS.md 0.1 MC tier, section 7)

## Comparison counts

Output files compared: 68 (68 byte-identical). Values: 161205; EXACT 161205; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| native_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 34.5 | `data_bin_alt_rep1.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| native_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 34.5 | `data_bin_alt_rep2.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| native_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 34.5 | `data_bin_alt_rep3.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| native_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 34.5 | `native_bin_alt.csv` | yes | 3010 | 3010 | 0 | 0 | 0 |
| native_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 184.5 | `data_bin_null_rep1.csv` | yes | 3005 | 3005 | 0 | 0 | 0 |
| native_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 184.5 | `data_bin_null_rep2.csv` | yes | 3005 | 3005 | 0 | 0 | 0 |
| native_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 184.5 | `data_bin_null_rep3.csv` | yes | 3005 | 3005 | 0 | 0 | 0 |
| native_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 184.5 | `native_bin_null.csv` | yes | 10010 | 10010 | 0 | 0 | 0 |
| native_crossed_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.3 | `data_crossed_alt_rep1.csv` | yes | 966 | 966 | 0 | 0 | 0 |
| native_crossed_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.3 | `data_crossed_alt_rep2.csv` | yes | 966 | 966 | 0 | 0 | 0 |
| native_crossed_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.3 | `data_crossed_alt_rep3.csv` | yes | 966 | 966 | 0 | 0 | 0 |
| native_crossed_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.3 | `native_crossed_alt.csv` | yes | 3010 | 3010 | 0 | 0 | 0 |
| native_gee_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 5.2 | `data_gee_bin_alt_rep1.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| native_gee_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 5.2 | `data_gee_bin_alt_rep2.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| native_gee_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 5.2 | `data_gee_bin_alt_rep3.csv` | yes | 1505 | 1505 | 0 | 0 | 0 |
| native_gee_bin_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 5.2 | `native_gee_bin_alt.csv` | yes | 3010 | 3010 | 0 | 0 | 0 |
| native_gee_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 27.8 | `data_gee_bin_null_rep1.csv` | yes | 3755 | 3755 | 0 | 0 | 0 |
| native_gee_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 27.8 | `data_gee_bin_null_rep2.csv` | yes | 3755 | 3755 | 0 | 0 | 0 |
| native_gee_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 27.8 | `data_gee_bin_null_rep3.csv` | yes | 3755 | 3755 | 0 | 0 | 0 |
| native_gee_bin_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 27.8 | `native_gee_bin_null.csv` | yes | 10010 | 10010 | 0 | 0 | 0 |
| native_nb2_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 212.1 | `data_nb2_alt_rep1.csv` | yes | 805 | 805 | 0 | 0 | 0 |
| native_nb2_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 212.1 | `data_nb2_alt_rep2.csv` | yes | 805 | 805 | 0 | 0 | 0 |
| native_nb2_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 212.1 | `data_nb2_alt_rep3.csv` | yes | 805 | 805 | 0 | 0 | 0 |
| native_nb2_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 212.1 | `native_nb2_alt.csv` | yes | 2010 | 2010 | 0 | 0 | 0 |
| native_nested3_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.0 | `data_nested3_alt_rep1.csv` | yes | 582 | 582 | 0 | 0 | 0 |
| native_nested3_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.0 | `data_nested3_alt_rep2.csv` | yes | 582 | 582 | 0 | 0 | 0 |
| native_nested3_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.0 | `data_nested3_alt_rep3.csv` | yes | 582 | 582 | 0 | 0 | 0 |
| native_nested3_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 17.0 | `native_nested3_alt.csv` | yes | 3010 | 3010 | 0 | 0 | 0 |
| native_ordinal_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 10.8 | `data_ordinal_alt_rep1.csv` | yes | 805 | 805 | 0 | 0 | 0 |
| native_ordinal_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 10.8 | `data_ordinal_alt_rep2.csv` | yes | 805 | 805 | 0 | 0 | 0 |
| native_ordinal_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 10.8 | `data_ordinal_alt_rep3.csv` | yes | 805 | 805 | 0 | 0 | 0 |
| native_ordinal_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 10.8 | `native_ordinal_alt.csv` | yes | 2010 | 2010 | 0 | 0 | 0 |
| native_pois_offset_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 22.9 | `data_pois_offset_alt_rep1.csv` | yes | 966 | 966 | 0 | 0 | 0 |
| native_pois_offset_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 22.9 | `data_pois_offset_alt_rep2.csv` | yes | 966 | 966 | 0 | 0 | 0 |
| native_pois_offset_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 22.9 | `data_pois_offset_alt_rep3.csv` | yes | 966 | 966 | 0 | 0 | 0 |
| native_pois_offset_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 22.9 | `native_pois_offset_alt.csv` | yes | 3010 | 3010 | 0 | 0 | 0 |
| native_pois_offset_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 100.1 | `data_pois_offset_null_rep1.csv` | yes | 1926 | 1926 | 0 | 0 | 0 |
| native_pois_offset_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 100.1 | `data_pois_offset_null_rep2.csv` | yes | 1926 | 1926 | 0 | 0 | 0 |
| native_pois_offset_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 100.1 | `data_pois_offset_null_rep3.csv` | yes | 1926 | 1926 | 0 | 0 | 0 |
| native_pois_offset_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 100.1 | `native_pois_offset_null.csv` | yes | 10010 | 10010 | 0 | 0 | 0 |
| native_ri_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 21.0 | `data_ri_alt_rep1.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 21.0 | `data_ri_alt_rep2.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 21.0 | `data_ri_alt_rep3.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 21.0 | `native_ri_alt.csv` | yes | 5010 | 5010 | 0 | 0 | 0 |
| native_ri_kr_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 18.1 | `data_ri_kr_alt_rep1.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_kr_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 18.1 | `data_ri_kr_alt_rep2.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_kr_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 18.1 | `data_ri_kr_alt_rep3.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_kr_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 18.1 | `native_ri_kr_alt.csv` | yes | 2010 | 2010 | 0 | 0 | 0 |
| native_ri_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 77.8 | `data_ri_null_rep1.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 77.8 | `data_ri_null_rep2.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 77.8 | `data_ri_null_rep3.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_ri_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 77.8 | `native_ri_null.csv` | yes | 20010 | 20010 | 0 | 0 | 0 |
| native_rs_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 26.6 | `data_rs_alt_rep1.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 26.6 | `data_rs_alt_rep2.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 26.6 | `data_rs_alt_rep3.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_alt | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 26.6 | `native_rs_alt.csv` | yes | 5010 | 5010 | 0 | 0 | 0 |
| native_rs_irregular_mar | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 16.7 | `data_rs_irregular_mar_rep1.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_irregular_mar | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 16.7 | `data_rs_irregular_mar_rep2.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_irregular_mar | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 16.7 | `data_rs_irregular_mar_rep3.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_irregular_mar | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 16.7 | `native_rs_irregular_mar.csv` | yes | 3010 | 3010 | 0 | 0 | 0 |
| native_rs_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 99.3 | `data_rs_null_rep1.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 99.3 | `data_rs_null_rep2.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 99.3 | `data_rs_null_rep3.csv` | yes | 405 | 405 | 0 | 0 | 0 |
| native_rs_null | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 99.3 | `native_rs_null.csv` | yes | 20010 | 20010 | 0 | 0 | 0 |
| native_tiny_failures | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 11.5 | `data_tiny_failures_rep1.csv` | yes | 95 | 95 | 0 | 0 | 0 |
| native_tiny_failures | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 11.5 | `data_tiny_failures_rep2.csv` | yes | 95 | 95 | 0 | 0 | 0 |
| native_tiny_failures | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 11.5 | `data_tiny_failures_rep3.csv` | yes | 95 | 95 | 0 | 0 | 0 |
| native_tiny_failures | `native_reference.R` | reference (native refit) | **PASS_EXACT** | 0 | 11.5 | `native_tiny_failures.csv` | yes | 2010 | 2010 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Notes

- One step per scenario (`Rscript native_reference.R designs.json <dir> <scenario>`, README table).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: L'Ecuyer-CMRG, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: MASS 7.3.66, Matrix 1.7.6, R6 2.6.1, RColorBrewer 1.1.3, ROI 1.0.2, ROI.plugin.lpsolve 1.0.2, Rcpp 1.1.2, Rdpack 2.6.6, S7 0.2.2, backports 1.5.1, base 4.6.2, boot 1.3.32, broom 1.0.13, checkmate 2.3.4, cli 3.6.6, compiler 4.6.2, datasets 4.6.2, detectseparation 0.4.0, dplyr 1.2.1, farver 2.1.2, geepack 1.3.13, generics 0.1.4, ggplot2 4.0.4, glue 1.8.1, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, gtable 0.3.6, jsonlite 2.0.0, lattice 0.23.1, lifecycle 1.0.5, lme4 2.1.0, lmerTest 3.2.1, lpSolveAPI 5.5.2.0.17.15, magrittr 2.0.5, methods 4.6.2, minqa 1.2.8, nlme 3.1.171, nloptr 2.2.1, numDeriv 2016.8.1.1, ordinal 2026.7.26, parallel 4.6.2, pbkrtest 0.5.5, pillar 1.11.1, pkgconfig 2.0.3, purrr 1.2.2, rbibutils 2.4.1, reformulas 0.4.4, registry 0.5.1, rlang 1.3.0, scales 1.4.0, slam 0.1.56, splines 4.6.2, stats 4.6.2, tibble 3.3.1, tidyr 1.3.2, tidyselect 1.2.1, tools 4.6.2, ucminf 1.2.3, utils 4.6.2, vctrs 0.7.3
- Seeds (as written in the scripts): native_bin_alt: seed; native_bin_null: seed; native_crossed_alt: seed; native_gee_bin_alt: seed; native_gee_bin_null: seed; native_nb2_alt: seed; native_nested3_alt: seed; native_ordinal_alt: seed; native_pois_offset_alt: seed; native_pois_offset_null: seed; native_ri_alt: seed; native_ri_kr_alt: seed; native_ri_null: seed; native_rs_alt: seed; native_rs_irregular_mar: seed; native_rs_null: seed; native_tiny_failures: seed

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

