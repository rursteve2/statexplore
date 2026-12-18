# Acceptance addendum - tests/fixtures/v160/PF127_rel_teaching (Permanent Fixtures v0.19.0)

**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed
in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance
and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).

- Campaign: PF127 - Teaching (reliability examples); folder `tests/fixtures/v160/PF127_rel_teaching`
- Verifier: `tools/pf019/verify_campaign.py` 1.0.0; run started 2026-12-17 07:08 (UTC)
- **Campaign rerun status: REFERENCE_PASS**
- Manifest: PASS (6 files; tools/pf018/source_inputs.sha256 (PF127_rel_teaching/*): 6 listed, 0 mismatched/missing, 0 unlisted)
- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared exactly (value by value). The folder has no README; no tolerance is declared in it.

## Comparison counts

Output files compared: 1 (1 byte-identical). Values: 21; EXACT 21; WITHIN_TOLERANCE 0; DIFF 0.

| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff | max abs diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| examples_reference | `examples_reference.R` | reference | **PASS_EXACT** | 0 | 0.8 | `examples_expected.json` | yes | 21 | 21 | 0 | 0 | 0 |

Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, absolute difference, tolerance).

## Notes

- Documented run: `Rscript -e 'setwd(<folder>); .libPaths(<lib>); source("examples_reference.R")'`; here the script runs in file mode with the working directory = the sandbox folder and the pinned libraries.

## Environment

- Host: Windows 10; verifier Python 3.11.1
- Python oracle interpreter (`python -I`, application venv): python 3.11.1, implementation CPython, numpy 2.4.6, scipy 1.17.1, mpmath absent, pandas 3.1.1
- R: R version 4.6.2 (2026-10-29 ucrt) (x86_64-w64-mingw32); RNG kind at exit: Mersenne-Twister, Inversion, Rejection
- R library paths (in order): `E:/sx_v160_work/rlib_oracle`; `<APP_LIB>`; `<APP_LIB_V160>`; `C:/Program Files/R/R-4.6.2/library`
- R packages loaded by the reference steps: GPArotation 2026.8.2, base 4.6.2, compiler 4.6.2, datasets 4.6.2, grDevices 4.6.2, graphics 4.6.2, grid 4.6.2, jsonlite 2.0.0, lattice 0.23.1, methods 4.6.2, mnormt 2.1.2, mvtnorm 1.4.2, nlme 3.1.171, parallel 4.6.2, psych 2.6.9, stats 4.6.2, tools 4.6.2, utils 4.6.2
- Seeds (as written in the scripts): examples_reference: 100 + s

Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).

