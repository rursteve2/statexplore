# Workstream PERF — A7-P01 exported-replay performance (pre-beta, after v1.4.0-alpha.7)

Branch `pb/perf` (base `b30350d`). Directive §4 / 42A-05.

## Status

| ID | Status | Summary |
|---|---|---|
| A7-P01 | **fixed pending verification** | Root cause reproduced and measured: R's file-mode REPL re-parses an incomplete top-level expression after every input line, so the 31,424-line bootstrap draw-manifest literal costs O(lines²). Every portable exported script now begins with a 10-line base-R launcher: a direct `Rscript file.R` run evaluates the same file through `source()` (one parse) and exits. Direct replay of the matched 100k bundle: **~2,100 s → ~11 s**. Check roster, reproduced files and stdout are byte-identical. |

## 1. Matched benchmark

**Bundle** (generated once, kept): `E:\sx_pb_work\perf\bundle\master_a7` was made by `tools/bench_a7_p01.py gen` (its first
version was `E:\sx_pb_work\perf\gen_bundle.py`). It repeats the test's exact steps: `default_rng(11)`, n = 100,000,
seed search → seed 1 (draw contains row 100000), B = 1, rows target, max_fits 1000, `include_data=True`.
`validation_reproduce.R` is 3,731,575 bytes and 44,597 lines. One top-level expression (`sx_vdraws <- data.frame(...)`,
100,000 drawn rows) spans **31,424 lines** after the exporter's 100-column wrapping. A second expression is over 500 lines.
- `master_fix` = `master_a7` with the launcher prepended. Regenerating the bundle with the corrected code
  (`bundle_new`) gives a `validation_reproduce.R` that is **byte-identical** to `master_fix`, and every CSV, including
  the data file, is identical. The comparison is exactly matched.
- `master_a6` = the same generator run on `git archive v1.4.0-alpha.6` source. Its script has the same 31,424-line
  literal; only helper code differs (156 diff lines).

**Bundle generation phases** (alpha.7 code, shared machine): data 1.2 s; search fit 1.8 s; validation fit (the
100,000-row bootstrap refit) 14.3 s; export 1.8 s. Corrected code: 1.9 / 2.3 / 20.2 / 2.5 s (heavier concurrent load).
alpha.6: 1.8 / 2.3 / 19.2 / 2.6 s. The fix does not touch generation.

**Parse only** (`parse(file=)`, R 4.6.2, `tools/bench_a7_p01.py parse`): keep.source = FALSE 0.70–0.74 s;
keep.source = TRUE 2.2 s, for each of a6, a7 and fix. Parsing the file in one pass is cheap, so neither srcref keeping nor
the parser is the cause.

**Runtime**: the system R 4.6.2 used by the app (`C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe`, `--vanilla`,
`R_LIBS` = `r\library`, `OPENBLAS_NUM_THREADS=1`). The working directory is the bundle copy, the same way the test runs it. Every run
uses a fresh copy of the master bundle. Rscript.exe (x64) hosts R in its own process: CPU and peak working set are those
of that process. Method A: PowerShell polling every 0.5 s (`E:\sx_pb_work\perf\bench.ps1`). Method B: exact values from
the process handle (`GetProcessTimes` / `GetProcessMemoryInfo`, `tools/bench_a7_p01.py run`).

All runs: exit 0, **123 checks, 0 FAIL** (118 PASS, 5 NOT APPLICABLE). Every run produced the same check roster
(`validation_check_results.csv` SHA-256 prefix `c3fc9e7918de412f`) and the same reproduced files (`reproduced_bootstrap.csv`
`ca12eb9c…`, `reproduced_coefficients.csv` `74c94aca…`). Stdout is byte-identical across the old direct, new direct and
alpha.6 direct runs, and stderr is empty for each. The bootstrap draw holds all 100,000 rows, row 100000 included.

| Path | Code / bundle | Run | Wall s | CPU s | Peak WS MB | Exit | Method | R procs start/end (others) |
|---|---|---|---|---|---|---|---|---|
| direct `Rscript --vanilla validation_reproduce.R` | alpha.7 (`master_a7`) | 1 | **2,118.2** | 2,074.2 | 584.7 | 0 | A | 0 / 6 (my pytest groups e1–e3 also ran) |
| direct | alpha.7 | 2 | **1,869.4** | 1,849.6 | 586.3 | 0 | B | 6 / 1 (concurrent with the a6 run below) |
| direct | alpha.6 (`master_a6`) | 1 | **1,875.3** | 1,854.6 | 558.2 | 0 | B | 6 / 0 (concurrent with a7 run 2) |
| `Rscript -e "source('validation_reproduce.R')"` | alpha.7 | 1 / 2 / 3 | 8.44 / 7.52 / 7.47 | 8.36 / 7.42 / 7.31 | 497 / 496 / 496 | 0 | B | 0 / 0 |
| `-e "source(..., print.eval = TRUE)"` | alpha.7 | 1 | 7.74 | 7.61 | 496 | 0 | B | 0 / 0 |
| `-e "source(...)"` | alpha.6 | 1 | 7.79 | 7.75 | 509 | 0 | B | 0 / 0 |
| **direct `Rscript --vanilla validation_reproduce.R`** | **corrected (`master_fix`)** | 1 / 2 / 3 | **7.81 / 7.77 / 7.89** | 7.72 / 7.64 / 7.77 | 495 / 497 / 495 | 0 | B | 0 / 0 |
| `-e "source(...)"` | corrected | 1 | 7.70 | 7.59 | 496 | 0 | B | 0 / 0 |

Summary:
- Old direct path: range 1,869–2,118 s, median of the two alpha.7 runs 1,994 s.
- alpha.6 direct: 1,875 s.
- Corrected direct path: range 7.77–7.89 s, median 7.81 s, about **240× faster**.
- `source()` path: alpha.7 median 7.52 s.
- The launcher's own overhead is within noise (≈ 0.3 s, the extra parse).
- Earlier exploratory runs, excluded from the table but kept in `E:\sx_pb_work\perf\runs`, agree: source 12.8 s, and
  an earlier launcher draft direct 10.7 s, both under load.
- No run failed or timed out.

Old CPU ≈ wall in every run: the cost is CPU-bound parsing, and concurrent load inflates it only slightly. The
1,869–2,118 s spread here (and alpha.7's reported 1,553 s alone) is load and run-to-run variation. Under the full-suite
load this test exceeded its 1,800 s inner `run_r` timeout, which is the reported failure mode.

**Load**: the machine is shared with four other agents running R tests. `r_procs` = Rscript/Rterm processes other than
the measured one when the run started and ended. All warm-cache runs (bundle on E:, R and its library already in the OS
file cache). No cold-cache run was attempted: the slow path is CPU-bound parsing, so cache state is irrelevant to it.

## 2. Root cause (profiled, not assumed)

- `parse(file=)` on the whole script takes 0.7 s. The direct run uses ~2,000 s of **CPU** (CPU ≈ wall: compute-bound,
  not I/O), and the identical evaluation through `source()` takes ~10 s. The evaluation is the same, so the difference
  is entirely how the file is read.
- Scaling probe (`E:\sx_pb_work\perf\prof`): `x <- c(...)` integer literals wrapped 10 per line, run directly. 1,000
  lines took 1.5 s, 2,000 lines 5.6 s, 4,000 lines 22 s: ×4 per doubling, quadratic in the number of lines of ONE
  expression. The same 40,000 elements on 40 long lines take 0.67 s, and via `source()` 0.19 s.
- One 3.5 MB single-line literal still took 55 s. Splitting the same 400k elements into 50-line top-level statements
  took 3.9 s.
- Mechanism: Rscript runs R's console REPL on the file. The REPL reads a line (or a 4,096-byte console-buffer chunk),
  appends it to the pending buffer and re-parses the whole pending expression from the start. While the expression is
  incomplete it resets and repeats on the next line. 31,424 lines × an average of ~1.6 MB re-parsed per line is the ~2,000 s.
- An Rprof of the REPL's internal parser is not possible from R code. The scaling probes isolate the cause instead.
- Pre-existing: the alpha.6 script has the same 31,424-line expression and the same direct-run cost (table). This is
  not an alpha.7 regression. The reported ~3.5 % alpha.6 → alpha.7 difference in the whole test is within the
  load-dependent run-to-run spread measured here.

## 3. Fix

`src/statexplore/export/exporters.py`: `DIRECT_RUN_MARKER` / `DIRECT_RUN_LAUNCHER`, prepended by `portable_into` as the
first lines of every exported portable script. That covers validation `validation_reproduce.R` and all analysis bundles,
including the Python launcher's target. The launcher is a marker comment plus two short statements:
1. If the code is evaluated at top level (`sys.nframe() == 0`), R runs without input echo (`--no-echo`/`--slave`, which
   Rscript always passes), exactly one `--file=` argument names a file, and that file's first line is the marker, then:
   set `.sx_direct_run <- TRUE` and run `source(<that file>, echo = FALSE, print.eval = TRUE)`.
2. If at top level and `.sx_direct_run` is set: `quit(save = "no", status = 0L)`. The REPL reads this next small line
   only after statement 1 has finished and printed any deferred warnings. It never reads the rest of the file.

Semantics kept:
- Same file and same bytes, evaluated once in the global environment.
- Visible values are printed as in the REPL (`print.eval = TRUE`). Stdout is byte-identical to the old direct run on the 100k bundle.
- Same working directory.
- Errors halt with exit 1, and the script's own `quit(status = 1)` on a FAIL still exits 1.
- Data SHA-256 check, consent and locator unchanged.
- No new files, no package, no network.

The direct self-contained contract `Rscript validation_reproduce.R` is unchanged, so **no owner approval is needed**.
Bundle layout and inventory are unchanged, and no seed, row multiplicity, tolerance, precision, test data or trust
anchor was touched. No timeout was changed (the test keeps `timeout(3600)` and the inner `run_r` 1,800 s).

The launcher does nothing (plain file mode, as before) when:
- the file is `source()`d (`sys.nframe() > 0`), so a wrapper's later lines still run;
- the code is pasted into a console (no `--file`);
- input echo is on (`R CMD BATCH`, `Rterm --file` without `--no-echo`), so the transcript keeps its echo;
- the first line was edited away from the marker.

## 4. Tradeoffs and behaviour differences (all on the direct-run path)

- **Syntax errors**: the whole file is parsed before anything runs. A script with a syntax error now evaluates nothing
  and exits nonzero. Before, file mode ran every statement before the error, then exited nonzero. The acceptance
  control `55.L.control.syntax_error` expects "nonzero exit, not credited as a rejection", and it still holds: there is
  no check table, so it is a crash, not a rejection.
- **Warnings**: warnings from the script are collected over the whole `source()` call and printed once at the end
  ("Warning message: In eval(ei, envir) : …", or "There were N warnings" when there are more than 10). Before, they
  were printed after each top-level statement. This affects diagnostics only. Pass/fail never depends on warnings, and
  the generated fitting code captures its own warnings.
- **Another working directory**: `Rscript C:\path\to\analysis.R` started from a different directory now finds its
  data next to the script, because the existing DATA_LOCATOR works under `source()`. Before, it stopped with "Data
  file not found". Outputs still go to the working directory. A validation replay started elsewhere reports FAILs for
  the missing evidence files. That is a failure, not a silent success.
- `R -f file` (short form) and `R < file` still use the slow file mode. They are correct but slow; neither the app nor
  the tests use them.
- Scripts exported by alpha.7 and earlier have no launcher. Re-export them, or keep the documented workaround
  `Rscript -e "source('validation_reproduce.R')"`. Historical records are not rewritten.

## 5. Tests

`tests/test_pb_perf.py` (8 tests, ~10 s; small synthetic bundles; the 40k literal test exercises the scaling):
- `test_a7_p01_direct_rscript_runs_through_source_exactly_once`: evaluated once, global env, visible values printed,
  warning printed, Unicode output, stdout = `source(print.eval = TRUE)` run.
- `test_a7_p01_large_literal_direct_run_cost_does_not_scale_with_lines`: ~4,000-line literal, value checked, < 12 s.
- `test_a7_p01_paths_with_spaces_and_unicode_and_other_working_directory`: absolute `--file` with spaces + ü€; run
  from another directory (é).
- `test_a7_p01_missing_or_tampered_data_and_errors_fail_nonzero`: `stop()` → nonzero, later lines not run; tampered
  data → SHA-256 refusal; missing data → "Data file not found"; nothing evaluated twice.
- `test_a7_p01_quit_status_and_syntax_error_propagate`: `quit(status = 3)` → 3; syntax error → nonzero, nothing run.
- `test_a7_p01_launcher_inert_when_sourced_wrapped_or_edited`: wrapper `source()` keeps running after; edited first
  line → plain file mode; `Rterm --file` with echo → no relaunch, echo transcript kept.
- `test_a7_p01_launcher_has_no_dependencies_or_network`: base R only, no `::`, network, shell, `setwd` or `options`.
- `test_a7_p01_interrupted_direct_run_leaves_no_r_process`: killed mid-run → no surviving R process, no completion
  output.

Red on alpha.7 code (`E:\sx_pb_work\perf\oldsrc` = alpha.7 `exporters.py` with empty stub constants): **4 failed, 4 passed**.
The four failures:
- `exactly_once`: NESTED FALSE (file mode).
- `large_literal`: 29.0 s.
- `paths…other_working_directory`: "Data file not found".
- `syntax_error`: the prefix ran.

The 4 that pass on old code are semantics that must not change.

Existing tests run on the branch (the exported scripts now all go through the launcher):
- `test_v133, test_a5_integrity, test_alpha3_audit1, test_v13`: 162 passed.
- `test_v134, test_a7_valid, test_v131, test_v132`: 158 passed.
- `test_v140a1` without the 100k test: 59 passed.
- `test_v135, test_v136, test_a5_screen`: 331 passed.
- Acceptance kit, targeted run of cases D and 55 (`statexplore.acceptance.run`, kit fixtures): **PASS**, D 39/39, 55
  33/33, including the script-R tamper rejections and `55.L.control.syntax_error`.
- `test_v140a1 -k 100k` alone: **1 passed in 27.2 s** (call 26.8 s, no other R processes at start or end), against 1,553 s alone on alpha.7 (evidence) and a 1,800 s timeout under full-suite load. The test, its seed and its timeouts are unchanged.

## 6. Other exported reproduction scripts (same pattern?)

Large per-row literals are generated only in `discovery/validate.py`: bootstrap `sx_vdraws` (the 100k case), split
`sx_vfold` / `names(sx_vfold)` / `sx_vtime` (holdout/CV: one ~100k-element vector per split), the fit-time unit map,
and the replay declarations. These reach users only in `validation_reproduce.R`, including screening/search validation
exports (`test_a5_screen`). A large CV export had the same quadratic cost per split statement.
- Analysis bundles (bootstrap / screening / ordinary analyses) read their data from the CSV and embed no per-row
  literals.
- Visualization `draw_figure.R` reads `plot_data.csv`.
- `validation_code.R` is a historical record, documented as not a runnable reproduction, and gets no launcher.

All runnable exported scripts are written by `portable_into`, so all of them get the launcher.

## 7. Remaining severity and owner items

- A7-P01: proposed **closed after independent verification**. The 100k replay is now ~1 % of its former cost.
  Remaining severity: none for the app's launch path. P3 residue: `R -f` / `R < file` / alpha.7-and-earlier bundles
  remain slow (documented workaround).
- No exception requested. No contract change: `Rscript validation_reproduce.R` stays the self-contained entry point.
- The reviewer should re-time on the packaged build (bundled R `rlib`). These measurements used the system R 4.6.2 with
  `r\library`, i.e. the same R version and packages as the candidate inventory. The integrator builds; no PyInstaller
  build was made here.

## Functions touched outside the obvious area

- `export/exporters.py::portable_into`: one line, the script text is prefixed with `DIRECT_RUN_LAUNCHER`.
  `DIRECT_RUN_MARKER` and `DIRECT_RUN_LAUNCHER` are new module constants. Merge risk: any other workstream that edits
  the `tx.write_text(pre + f"{name}.R", …)` line.
- New: `tests/test_pb_perf.py`, `tools/bench_a7_p01.py`, this note.
