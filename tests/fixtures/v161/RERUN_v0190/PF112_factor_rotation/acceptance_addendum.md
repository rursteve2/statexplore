# Acceptance addendum - tests/fixtures/v160/PF112_factor_rotation (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF112 - Rotation, retention, scores/stability; folder `tests/fixtures/v160/PF112_factor_rotation`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:19 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (16 files; tools/pf018/source_inputs.sha256 (PF112_factor_rotation/*): 16 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): CF |a-o| <= 1e-10*max(1,|o|) (tightest of CF / PAR / OBJ / ROT) - source: contract.json `tolerances` (CONTRACTS 0.1)

## Comparison counts

Output files compared: 4 (4 byte-identical). Values: 31519; EXACT 31519; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 4.5 | `reference_r.json` | yes | 12826 | 12826 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 4.5 | `pa_draws_tiny5_permutation.csv` | yes | 6342 | 6342 | 0 | 0 | 0 |
| reference | `reference.R` | reference | **PASS_EXACT** | 0 | 4.5 | `pa_draws_tiny5_normal.csv` | yes | 8407 | 8407 | 0 | 0 | 0 |
| expected | `expected.py` | oracle | **PASS_EXACT** | 0 | 5.0 | `expected.json` | yes | 3944 | 3944 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Not re-executed in this rerun

| script | status | estimate | existing evidence |
|---|---|---|---|
| `mc/mc_run.py + mc/mc_recovery.R` | NOT_REFERENCE (application calibration) | R = 500 replicates (minutes) | sources fa_helpers.R exported from the application (sx_fa_*); committed mc/results.json, results_attempt1_invalid.json, investigation_n2000.json, PROTOCOL.md |
| `mc/truth.py` | NOT_REFERENCE (population truth of the app calibration) | - | mc/truth.json (input of the application calibration) |

## Notes

- expected.py reads the regenerated parallel-analysis draws: in the sandbox it runs on the COMMITTED draws (its own step), independently of the reference step's regenerated copy.

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: L'Ecuyer-CMRG, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: GPArotation 2026.8.2, base 4.6.2, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, methods 4.6.2, mnormt 2.1.2, nlme 3.1.171, parallel 4.6.2, psych 2.6.9, stats 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): reference: 11, 1606, kind = "Mersenne-Twister", normal.kind = "Inversion", 5, kind = "Mersenne-Twister", normal.kind = "Inversion", s, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection"; expected: none set in the script

## Declared substitutions in the as-run copies (committed scripts unchanged)

- reference: `"E:/sx_v16_efa/tests/fixtures/v160/PF112_factor_rotation"` -> `"<SANDBOX>/tests/fixtures/v160/PF112_factor_rotation"` (1x)
- reference: `"E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices"` -> `"<SANDBOX>/tests/fixtures/v160/PF111_factor_matrices"` (1x)

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

