# Matched performance comparison - SX-BENCH-FROZEN 1.0.0

Generated 2026-12-09T07:50:38; session 2026-12-09T07:43:37 .. 2026-12-09T07:50:38; rows 100000; repeats 10 (+1 warm-up per artifact, excluded); order ab; tiers K.

**LOADED runs (not acceptance evidence): beta1 rep 1, beta1 rep 10, beta1 rep 2, beta1 rep 3, beta1 rep 4, beta1 rep 5, beta1 rep 6, beta1 rep 7, beta1 rep 8, beta1 rep 9, beta2 rep 1, beta2 rep 10, beta2 rep 2, beta2 rep 3, beta2 rep 4, beta2 rep 5, beta2 rep 6, beta2 rep 7, beta2 rep 8, beta2 rep 9.** Another R / Python / StatExplore process was running or system CPU was > 25 % busy at the start or end of these runs.

## Artifacts

| Label | exe SHA-256 | version / commit | portable |
|---|---|---|---|
| beta1 | `3566a4417b3f23055db91e674333cd08c2489842a011731241de7a2c626ad9f8` | 1.4.0-beta.1  / c311f9b5bd32 | `E:\sx_b2_work\perf\beta1_portable\StatExplore` |
| beta2 | `dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd` | 1.4.0 beta.2 / 8f8621a4db7a | `E:\sx_b2_work\portable\StatExplore` |

Tiers: **E** = unmodified StatExplore.exe entry points (selftest, GUI launch, `--ata-pilot` on the pinned 40-row SX001 fixture); **K** = unmodified exe `--acceptance` kit cases (own kit fixtures); **B** = the artifact's own frozen bytecode, libraries and packaged R hosted by python.exe of the same CPython version (not the exe; the sx_bench140a3 workloads at the stated row count).

Flags: `>20% REGRESSION` = median of beta2 more than 20 % above beta1 AND at least 0.05 s / 10.0 MB more; `ABSOLUTE DELAY` = median time at least 1.0 s more. Flags require investigation; there is no automatic exception (42A-05).

## Flags

- `K.60.cancel_latency_s`: >20% REGRESSION

## Metrics (median [min - max] over repeats)

| metric | beta1 | beta2 | abs delta | rel delta | flags |
|---|---|---|---|---|---|
| `K.60.cancel_latency_s` | 0.785 [0.75 - 1.14] n=10 | 1.105 [0.73 - 1.17] n=10 | 0.32 | +40.8 % | >20% REGRESSION |
| `K.case_s.60` | 14.75 [14.4 - 15.1] n=10 | 14.8 [14.4 - 15.7] n=10 | 0.05 | +0.3 % |  |
| `K.kit.app_cpu_s` | 2.078 [1.891 - 2.328] n=10 | 2.18 [1.906 - 2.406] n=10 | 0.102 | +4.9 % |  |
| `K.kit.app_peak_ws_mb` | 119.4 [117.8 - 119.8] n=10 | 119.7 [119 - 120.6] n=10 | 0.3 | +0.3 % |  |
| `K.kit.job_cpu_s` | 20.73 [20.28 - 21.09] n=10 | 20.73 [20.28 - 22.5] n=10 | 0 | +0.0 % |  |
| `K.kit.r_cpu_s` | 18.35 [18.03 - 18.64] n=10 | 18.33 [18.03 - 19.7] n=10 | -0.0225 | -0.1 % |  |
| `K.kit.r_peak_ws_mb` | 253.2 [253.1 - 253.9] n=10 | 253.5 [253.2 - 253.6] n=10 | 0.25 | +0.1 % |  |
| `K.kit.wall_s` | 15.75 [15.45 - 16.11] n=10 | 15.8 [15.45 - 16.78] n=10 | 0.049 | +0.3 % |  |

## Numerical and identity results

Tables: compared between artifacts (IDENTICAL, or same values on every common table/column cell when a corrected candidate added columns/notes, or MISMATCH). Oracle: each base-R oracle value (session.json) must appear among the app's result cells (relative 1e-9). Stable = the same value in every repeat.

- `K.verdict`: stable {'beta1': True, 'beta2': True}; values {"beta1": {"overall": "PASS", "contract": "SX-ACC-1.4.0b1-1", "mode": "targeted", "checks": 9, "pass": 9, "fail": 0, "blocked": 0, "completed": ["60"]}, "beta2": {"overall": "PASS", "contract": "SX-ACC-1.4.0b2-1", "mode": "targeted", "checks": 9, "pass": 9, "fail": 0, "blocked": 0, "completed": ["60; equal False

## Differences from the source harness tools/sx_bench140a3.py

* sx_bench140a3 imports the SOURCE tree in the venv interpreter; tier B executes the artifact's frozen bytecode and
libraries; tier E/K execute the artifact itself. Source timings are never relabelled as frozen.
* sx_bench140a3 times all repeats inside one python process (one R worker per repeat); here every repeat is a fresh
process (A and B interleaved), so every repeat includes cold module import and R worker start, reported separately.
* Tier B host: stock python.exe (same CPython version, verified) loading the bundled python311.dll; no PyInstaller
bootloader, FrozenImporter or runtime hooks (pyi_rth_*); `sys.frozen` is not set, so the R runtime and library are
passed explicitly (STATEXPLORE_RSCRIPT / STATEXPLORE_R_LIB = <portable>\R\bin\x64\Rscript.exe and <portable>\rlib,
the same paths the frozen exe resolves); modules load from extracted .pyc files instead of the in-exe archive.
* Peak memory: sx_bench140a3 samples tasklist every 0.25 s and sums python + every Rscript on the machine; here peaks are
exact per process (process handle) and app / R scopes are reported separately (not comparable with the old sums).
* Additional phases (report, export, replay, interpreter start) and frozen-exe tiers E / K have no source counterpart.
