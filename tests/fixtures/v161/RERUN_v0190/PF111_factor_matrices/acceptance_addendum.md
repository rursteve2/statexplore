# Acceptance addendum - tests/fixtures/v160/PF111_factor_matrices (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF111 - Matrices, PCA, extraction/KMO; folder `tests/fixtures/v160/PF111_factor_matrices`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:19 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (21 files; tools/pf018/source_inputs.sha256 (PF111_factor_matrices/*): 21 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF |a-o| <= 1e-10*max(1,|o|) (tightest of CF / PAR / OBJ / ROT) - source: contract.json `tolerances` (CONTRACTS 0.1)

## Comparison counts

Output files compared: 16 (16 byte-identical). Values: 53136; EXACT 53136; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `bin6.csv` | yes | 4806 | 4806 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `const.csv` | yes | 505 | 505 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `cont12.csv` | yes | 6012 | 6012 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `cont24.csv` | yes | 19224 | 19224 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `corr12_matrix.csv` | yes | 156 | 156 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `generating_truth.json` | yes | 294 | 294 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `heywood.csv` | yes | 906 | 906 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `mixed.csv` | yes | 3006 | 3006 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `null8.csv` | yes | 2408 | 2408 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `ord8.csv` | yes | 4808 | 4808 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `pairwise_npd.csv` | yes | 273 | 273 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `rankdef.csv` | yes | 1206 | 1206 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `sparse.csv` | yes | 164 | 164 | 0 | 0 | 0 |
| generate | `generate.py` | generator | **PASS_EXACT** | 0 | 1.4 | `tiny5.csv` | yes | 205 | 205 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 3.4 | `expected.json` | yes | 7521 | 7521 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 2.2 | `reference_r.json` | yes | 1642 | 1642 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: admisc 0.42, base 4.6.2, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, methods 4.6.2, mnormt 2.1.2, mvtnorm 1.4.2, nlme 3.1.171, parallel 4.6.2, polycor 0.8.2, psych 2.6.9, stats 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): generate: SEEDS["bin6"], SEEDS["const"], SEEDS["cont12"], SEEDS["cont24"], SEEDS["heywood"], SEEDS["mixed"], SEEDS["null8"], SEEDS["ord8"], SEEDS["pairwise_npd"], SEEDS["rankdef"], SEEDS["sparse"], SEEDS["tiny5"]; expected: none set in the script; reference: none set in the script

## Declared substitutions in the as-run copies (committed scripts unchanged)

- reference: `"E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices"` -> `"<SANDBOX>/tests/fixtures/v160/PF111_factor_matrices"` (1x)

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

