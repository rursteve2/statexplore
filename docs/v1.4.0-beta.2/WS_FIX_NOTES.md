# WS FIX — Beta.2 internal-audit corrections (BETA2-AUD-01..10) and B2-INT-01

Base: `dev/beta2` ee01adb (all Beta.2 workstreams merged). Branch `b2/fix`. Findings source: the internal audit
`BETA2_INTERNAL_AUDIT_REPORT.md` (fresh-context audit of c311f9b..ee01adb). Synthetic data only.

Regression tests: `tests/test_b2_fix.py` (29 nodes, every test named `test_beta2_aud_NN_*`). `B2FIX_TREE` lets the same
file run against a predecessor tree for red evidence.

Raw outputs (private scratch, `E:\sx_b2_work\fix\`):

| File | Content |
|---|---|
| `green_test_b2_fix.out` | this branch: 29 passed |
| `red_ee01adb.out` | ee01adb (`E:\sx_b2_aud`): 27 failed, 2 passed (the two positive controls) |
| `red_beta1.out` | beta.1 c311f9b (`E:\sx_pb_bld`), AUD-01 / 02 / 10 only: 10 failed, 1 passed (positive control) |
| `red_int01_ee01adb.out` | ee01adb `tests/test_alpha3_audit18.py`: 1 failed (B2-INT-01) |
| `junit_crafted_green.out` | the auditor's crafted JUnit inputs re-run against this branch's reconciler |
| `design_code_before.txt` / `design_code_after.txt` | generated Survey / Screening design R code before / after AUD-01 |
| `reg_*.out` | regression runs of the existing files (counts below) |

Red-run harness: the red folder `E:\sx_b2_work\fix\red\` holds a copy of the test file, conftest, b2_iso_util and
test_b2_val. In the test_b2_val copy, the R library path was adapted to `B2FIX_TREE` so that the predecessor tree's own
`r\library` is used.

## Per finding

### BETA2-AUD-01 (P2): Screening survey route lacks the D04 numeric-code restoration

- **Status:** fixed pending verification.
- **Change:** `analysis/survey.py` has a new `design_r_lines()`. It is the one producer of the design-building R lines: lonely-PSU option, design-complete rows, `_numeric_codes` for weight, FPC and replicate weights, the negative-weight stop, and the svydesign / svrepdesign call. Object names are parameters.
  - `survey._design_lines` and `screening._survey_lines` both call it, so the semantics cannot diverge.
  - `_numeric_codes` gained a `frame` parameter.
  - The generated Survey-page code is byte-identical (`design_code_before/after.txt`). Screening code only gains the numeric-code lines.
- **Tests:**
  - `test_beta2_aud_01_screening_survey_design_restores_numeric_codes[fpc counts|fpc fractions|coded weight|coded weight + fpc]` (R). The coded design must equal the continuous-declared design, rel 1e-12.
  - `test_beta2_aud_01_one_design_producer_for_survey_and_screening`.
- **Red:** ee01adb and beta.1 both fail with "R error: missing value where TRUE/FALSE needed". The structural test fails because the shared function does not exist there.
- **GUI note:** the Screening page only passes the design dict (unchanged). The defect and the fix are in the builder, and the evidence is the real R run through `screening.run`. There is no separate GUI reproduction.

### BETA2-AUD-02 (P2): replicate weights with a declared FPC

- **Status:** fixed pending verification.
- **Change:** `survey.check_design` refuses an FPC combined with replicate weights. The refusal uses the stable capability **`survey.design.fpc_replicate`**, a new sibling id of `survey.design.fpc_invalid`. It is not added to `RANK_CAPABILITIES`, following the fpc_invalid precedent: the register is integrator-owned.
  - No new FPC-with-replicates estimation.
  - `explain_design` now says "NOT applied … refused" instead of "Finite population correction from N".
  - `reporting._methods` marks a historical record that carries both (written by an earlier version, FPC ignored) as "fpc = N (recorded, but NOT applied: replicate-weight design)".
- **Routes:**
  - Survey page: the Run button calls `check_design`, which shows a message and makes no worker submission.
  - Screening: `plan` → `_survey_design` → `check_design` raises `ScreeningError`. The Screening page cannot declare replicate weights; the design can reach Screening only through a spec.
- **Tests:**
  - `test_beta2_aud_02_fpc_with_replicate_weights_refused_with_capability`: no R request; the Screening route; positive controls.
  - `test_beta2_aud_02_survey_page_refuses_before_any_run`: real SurveyPage widgets, a real `run_btn.click()`, the Explain button, and a positive control.
  - `test_beta2_aud_02_historical_record_report_does_not_claim_the_fpc`.
- **Red:** ee01adb and beta.1.

### BETA2-AUD-03 (P2): false "earlier version" note on typed Fisher MC 2×2

- **Status:** fixed pending verification.
- **Change:** `core/typed_adapters.py` classifies Fisher labels by exact whole-label match:
  - the historical MC label regex, `Fisher's exact test (Monte Carlo p, 100,000 tables, seed N)`, which is the only format since v1.1 (ebc1622);
  - the beta.2 2×2 exact label;
  - plain `Fisher's exact test`.

  An unknown Fisher label is refused (`TypedResultError`), never read by substring.
- **Test:** `test_beta2_aud_03_fresh_fisher_mc_2x2_typed_record_has_no_earlier_version_note` (R). It checks:
  - a fresh record has no note;
  - the historical label keeps its note;
  - an unknown label is refused;
  - r×c Monte Carlo is unchanged.
- **Red:** ee01adb (the false note is present). Not applicable to beta.1: the typed adapter is new in Beta.2.

### BETA2-AUD-04 (P2): configured ATA suite could report a full pass without frozen evidence

- **Status:** fixed pending verification. The reviewer itself is unchanged.
- **Change:** the qualification switch **`ATA_REQUIRE_FROZEN=1`**.
  - `qa/ata_adapter/tests/test_xver.py`:
    - New: `qualification_problems()` and the class `QualificationEvidence::test_qualification_run_has_frozen_evidence`. It skips in a source-only run and fails in qualification mode unless all of these are present: the frozen controller exe; current and killed archives of this adapter in mode `FROZEN_QA_PILOT_UNACCEPTED_HOST`; the QA pins; two interpreters.
    - In qualification mode, `frozen_args` / `qa_sha_for` raise for a source-mode archive of this adapter. Historical source archives keep their own contracts.
    - In qualification mode, `runtimes()` raises without `ATA_FROZEN_CONTROLLER` or a second interpreter, and the CURRENT / KILLED classes fail instead of skipping when the archives are missing.
  - `tools/ata_configured/run_configured_suite.bat`:
    - Qualification mode is pre-checked: it exits 65 and writes `run_mode.txt`, without running anything, when an input is missing.
    - Otherwise the run is labelled `SOURCE-ONLY (NON-QUALIFYING)` in `run_mode.txt`, and the reconciler output reads "ACCOUNTED (SOURCE-ONLY, NON-QUALIFYING)" with `recon.json` `evidence_mode` / `qualifying:false`.
  - `tools/ata_junit_reconcile.py --mode qualification` requires the QualificationEvidence node to have PASSED.
  - `env_template.bat` sets `ATA_REQUIRE_FROZEN=1`.
  - The `test_process_records.py` docstring no longer claims "FROZEN" unconditionally.
- **Tests:**
  - `test_beta2_aud_04_xver_qualification_mode_never_accepts_source_or_missing_frozen_evidence`: subprocesses with synthetic manifest zips; qualification, source-only and frozen positive control.
  - `test_beta2_aud_04_configured_runner_refuses_a_qualification_run_without_frozen_inputs`: runs the real .bat on a minimal adapter tree.
  - `test_beta2_aud_05_the_real_configured_run_stays_accounted` (also AUD-05): run2 as source-only is ACCOUNTED; as qualification it is REJECTED.
- **Red:** ee01adb (frozen_args returns [], no error, ACCOUNTED, exit 0).
- **Note for the integrator:** the adapter suite gains one node, `QualificationEvidence`, so the count goes from 394 to 395. In a source-only run that node skips, and the reconciler justifies the skip only in `--mode source-only`. `skips.csv` is unchanged.

### BETA2-AUD-05 (P3): JUnit reconciler strictness

- **Status:** fixed pending verification, with one residual.
- **Change:** `tools/ata_junit_reconcile.py` now rejects:
  - non-`<testsuite>` children of `<testsuites>`, such as a stray `<testcase>`;
  - unknown suite children;
  - unknown testcase children, for example `<Failure>`; their outcome is `invalid`, never "passed";
  - more than one summary line or more than one "collected" line.

  Per-node pytest `-v` lines are compared with each testcase's outcome. This handles Windows separators, a SUBFAILED subtest, and an error line after the call. With `--require-verbose` (used by the runner), every node must have a verbose line.
- **Tests:**
  - `test_beta2_aud_05_reconciler_rejects_inconsistent_junit[...]` (4 adverse cases, = audit P1, P2, P3, P8).
  - `test_beta2_aud_05_reconciler_positive_controls`.
  - The real run2 positive control (394 nodes ACCOUNTED with `--require-verbose`).
  - The auditor's 27 crafted inputs re-run (`junit_crafted_green.out`): all as expected except P4.
- **Red:** ee01adb (all four adverse cases ACCOUNTED).
- **Residual (known open, P3):** declared subtest counts for an archived non-verbose run (audit P4) remain an explicit declaration with stated evidence. They cannot be checked against a console that does not print subtests. The Beta.1 declaration is unchanged, and `test_b2_ata` still reconciles it.

### BETA2-AUD-06 (P3): runner exit code ignores the 3.13 and collect-only results

- **Status:** fixed pending verification.
- **Change:** the runner's RC now combines three results: the reconciliation, the `--collect-only` exit code and the 3.13 unittest exit code. A non-zero exit adds a named "REJECTED: …" line to `recon.txt`. A missing second interpreter is written to `py313_unittest.txt` ("NOT RUN"), and a qualification run refuses it (AUD-04).
- **Test:** `test_beta2_aud_06_runner_exit_code_includes_the_second_interpreter`. It uses the real .bat with real Python 3.13 (`E:\sx_w0c_work\py\py313`). A failing 3.13 import gives a non-zero exit; one interpreter gives the NOT RUN text; the positive control exits 0.
- **Red:** ee01adb (exit 0).
- **Coverage gap:** the collect-only exit path is covered by code reading only. A failing collect-only run is also caught by the reconciler's roster check.

### BETA2-AUD-07 (P3): kit case B2 only logged unexpected dialogs / slot exceptions

- **Status:** fixed pending verification.
- **Change:** `acceptance/cases_b2.py` has a new `_WindowChecks` holder. `_with_window` holds the window's checks until the window has closed. If the watch rejected an unexpected dialog, or an exception reached `sys.excepthook`, every check of that window is recorded as FAIL with the problem named in `actual`.
  - **Check ids and the contract `SX-ACC-1.4.0b2-1` are unchanged:** the same 31 ids, each recorded once. No new check id was needed.
  - Check rows of a window now appear in the log after the window closes.
- **Tests:** `test_beta2_aud_07_window_problems_fail_the_window_checks[none|slot exception|unexpected dialog]`, using a real `_Win` / MainWindow, a real QTimer slot exception and a real modal `exec()` rejected by the watch. `tests/test_b2_kit.py` stays green: 9 passed, including `test_acceptance_case_b2_passes_on_this_tree`.
- **Red:** ee01adb (PASS recorded).

### BETA2-AUD-08 (P3): AUD-05 export / record strictness

- **Status:** (a), (b) and (c) fixed pending verification; (d) verified no change needed.
- **(a)** In the replay script (`R_REPRO_CHECKS`), a declared not-applicable evidence file that is present in the bundle is a FAIL ("present although not applicable … not written by the app"). The app writes a file iff it is applicable. This applies to newly recorded validations: historical records keep their stored scripts, which are immutable. The changed R code runs in the real R replays of these tests and in `test_b2_val`.
- **(b)** `estimand_availability` now marks these records `invalid`, with the reason:
  - a record schema other than absent / 2 / 3 (for example 4);
  - a record labelled schema < 3 that carries schema-3 fields (`evidence_schema`, draw `coef_status`, stability `estimate_status`) without a declaration (a downgrade);
  - a schema-3 record without `evidence_schema = 2`.
- **(c)** `export` refuses a schema-3 record without the right `evidence_schema` before anything is written. The error names the field and states "nothing was written" and what to do.
- **(d)** `n_coef = 0` on failed or budget-stopped draws is pre-existing. `coef_status = not_fitted` disambiguates it. No change.
- **Tests:**
  - `test_beta2_aud_08_planted_coefficient_files_fail_the_replay` (real Rscript replay; clean positive control).
  - `test_beta2_aud_08_record_schema_is_checked_strictly`, with positive controls: the fresh record, and the genuine beta.1 fixture still read as historical.
- **Red:** ee01adb ("All 208 checks passed" with planted files; schema 4 reads "unavailable").
- **Regression:** `test_b2_val` 27 passed.

### BETA2-AUD-09 (P3): FPC over-refusal

- **Status:** fixed pending verification.
- **Change:** `_check_fpc` now checks exactly the design rows: `analysis_frame(d.variables()).dropna()`, the same as R's `complete.cases(sx_dv)`. Values in a stratum are equal when they agree to the new constant `FPC_REL_TOL = 1e-12` (relative).
- **Rationale (documented at the constant):**
  - The smallest genuine FPC difference survey supports is one population unit, a relative 1/N ≥ 1e-10 at survey's own 10-billion-population warning bound. That holds for counts and for fractions n/N.
  - Representation noise (binary rounding of decimals, a quotient computed differently, text written with 15 significant digits) is below 1e-14.
  - 1e-12 is two orders of magnitude from each.
- **What still refuses:** the refusal of genuinely inconsistent FPCs is not relaxed. A difference on a used row is still refused, as are 1e9 vs 1e9+1 and 0.3 vs 0.3000001.
- **Tests:**
  - `test_beta2_aud_09_fpc_checked_on_the_rows_the_design_uses`.
  - `test_beta2_aud_09_fpc_tolerance_is_representation_noise_only`.
  - `test_beta2_aud_09_noise_level_fpc_gives_the_exact_fpc_result` (R): the mean and SE match the exactly constant FPC, rel 1e-12.
- **Red:** ee01adb (all three refused).

### BETA2-AUD-10 (P3): Discard deleted the recovery copy before the action completed

- **Status:** fixed pending verification.
- **Change:** `gui/main_window.py` has a new `_discard_answer()`, which is `_confirm_discard(defer_clear=True)` returning `(go on, path to clear)`. `import_path` (as before), `open_dialog`, `recover_dialog` and `closeEvent` all use it. The copy is cleared only after the project was really replaced or the window really closes.
  - `open_dialog`: a cancelled file dialog keeps the project and its copy. A change inside the file dialog is asked about again.
  - `open_project` now returns a bool.
- **Tests:**
  - `test_beta2_aud_10_open_dialog_cancelled_keeps_the_recovery_copy`: real MainWindow, real `QMessageBox.question` and real `QFileDialog` modal loops driven by the b2_iso_util Script, plus a positive control that opens B.
  - `test_beta2_aud_10_recover_dialog_failing_open_keeps_the_recovery_copy`: a damaged recovery copy.
  - `test_beta2_aud_10_close_with_discard_still_removes_the_copy`: positive control, Cancel and Discard.
- **Red:** ee01adb and beta.1.

### BETA2-AUD-11: version label

- **Status:** verified no change needed. The owner decision of 2026-12-09 is recorded in `tasks/todo.md` (Beta.2 section) and in memory: the exe reports 1.4.0, and the candidate label beta.2 appears only in `__candidate__` / `_build.json`.

### B2-INT-01 (integrator): typed-kind corpus missing the Beta.2 association kinds

- **Status:** fixed pending verification.
- **Finding:** `tests/test_alpha3_audit18.py::test_aud18_01_corpus_covers_every_typed_kind` failed in the preliminary full suite at d56fc0c. `assoc_2x2` and `assoc_table` were not in the 0.10 corpus.
- **Change:** a new genuine fixture `tests/fixtures/a3/ree01adb/ee01adb_assoc_records.json`. It holds records written at fit time by ee01adb (generator `make_ee01adb_assoc_records.py`, run with PYTHONPATH = the pinned ee01adb source) and has five cases:
  - assoc_table chisq r×c;
  - assoc_table chisq_yates 2×2;
  - assoc_table fisher 2×2;
  - assoc_table fisher_mc r×c;
  - assoc_2x2.

  A fisher_mc 2×2 case was left out because ee01adb would have stored the AUD-03 false note.
- **Test changes:** `test_alpha3_audit18.py` now:
  - lists the new fixture (pinned by SHA-256) under the current schema 0.10, next to `rfde7ec8`, which is unchanged;
  - checks the corpus and the layout fingerprints over all current-schema fixtures.

  No assertion was weakened. `layout_fingerprints.json` gains five additive 0.10 entries; no existing fingerprint changed (the script asserts this). TYPED_SCHEMA is unchanged because existing layouts are unchanged.
- **Tests:** `test_alpha3_audit18.py` 10 passed. Red: `red_int01_ee01adb.out`.
- **Privacy:** the fixture contains only the neutral scratch path `E:\sx_tmp\…` in the stored script, as the existing rfde7ec8 fixture does.

## Regression runs (one file at a time, this branch)

| File | Result |
|---|---|
| test_b2_fix | 29 passed |
| test_survey | 6 passed |
| test_b2_stat_survey | 12 passed |
| test_a5_screen | 57 passed |
| test_a4_screening | 28 passed |
| test_b2_stat | 31 passed |
| test_w1_03_typed | 9 passed |
| test_w1_02_typed_more | 8 passed |
| test_association | 8 passed |
| test_w1_08_reporting | 10 passed |
| test_a6_val | 62 passed |
| test_b2_val | 27 passed |
| test_validation | 9 passed |
| test_a7_valid | 50 passed |
| test_b2_iso_validation | 8 passed |
| test_alpha3_audit18 | 10 passed |
| test_b2_hist | 80 passed |
| test_alpha3_audit22 | 33 passed |
| test_b2_ata | 23 passed |
| test_b2_iso | 8 passed |
| test_b2_iso_import | 27 passed |
| test_b2_iso_audit | 15 passed |
| test_w1_09_persistence | 17 passed |
| test_a7_studio | 26 passed |
| test_alpha3_audit2_3 | 71 passed |
| test_b2_kit | 9 passed |

ATA adapter tests (no ATA_* archives set, so archive-dependent tests skip as designed):

- `qa/ata_adapter/tests/test_xver.py`, `test_process_records.py`, `test_v090.py` under venv 3.11: 35 passed, 65 skipped.
- `test_xver` + `test_process_records` under Python 3.13 unittest: 84 run, OK (61 skipped).
- The complete configured suite (about 30 min, needs the frozen kit) was not run.

## Re-audit corrections (BETA2-RA-01..04, `audit2/BETA2_REAUDIT_REPORT.md`, subject b1898e1)

Branch fast-forwarded to dev/beta2 b1898e1 first. Tests `test_beta2_ra_NN_*` in `tests/test_b2_fix.py` (now 39 nodes,
all passed: `ra_reg_test_b2_fix.out`). Red on b1898e1 (pinned `E:\sx_b2_aud2`, run with the shared R library
`STATEXPLORE_R_LIB` because that checkout has no `r\library` junction): `red_ra_b1898e1.out` (7 failed / 3 passed - the
three passing are the RA-03 controls, see below) and `red_ra02_b1898e1.out` (the behavioural RA-02 red).

### BETA2-RA-01 (P2, regression of the AUD-03 fix): Fisher MC labels with scientific seeds refused
- **Status:** fixed pending verification.
- **Change:** `core/typed_adapters.py`: R pastes the seed as a double, so the label carries R's rendering (`7`, `10000`,
  `1e+05`, `1.5e+07`, `1e+09`). The label pattern accepts fixed or scientific notation and `_fisher_mc_label` requires the
  captured text to be EXACTLY R's `paste0()` of an integer seed 1..1e9 (`_r_seed_text`: fixed unless scientific is
  shorter, ties fixed, two-digit exponent). Labels were not changed (no owner decision needed).
- **Tests:** `test_beta2_ra_01_fisher_mc_rxc_typed_for_every_seed_rendering[7|100000|1000000000]` (R: typed, method
  monte_carlo, seed recorded, typed in the project); `test_beta2_ra_01_historical_2x2_label_with_scientific_seed_and_exact_rendering`
  (historical `seed 1e+05` label keeps its note; `100000.0`, `1e5`, `1.0e+05`, `01`, `1e+10` refused);
  `test_beta2_ra_01_seed_rendering_equals_r` (oracle: R `paste0` of a fixed spread plus 200 random seeds over 1..1e9 equals `_r_seed_text`, and each rendering is accepted).
- **Red:** b1898e1 (`seed 1e+05` / `1e+09`: "contradicts the request").

### BETA2-RA-02 (P3): noise-level FPC still produced survey's "fpc varies within strata" warning
- **Status:** fixed pending verification.
- **Change:** `analysis/survey.py`: `_fpc_noise_only()` detects an FPC that passed `_check_fpc` but is not exactly
  constant within a stratum of the design rows; only then `design_r_lines` adds one line after the numeric codes that
  gives every row of the stratum its first design row's value (`stats::ave(..., FUN = function(v) rep(v[1], length(v)))`,
  or the whole sample without strata). Ordinary designs keep byte-identical generated code (re-checked:
  `design_code_ra02.txt` equals `design_code_after.txt` for FPC counts, coded weight, plain and replicate designs).
  Screening uses the same producer.
- **Test:** `test_beta2_ra_02_noise_level_fpc_runs_without_survey_warning` (R: Survey status OK without any fpc message,
  mean / SE equal the exact FPC rel 1e-12, Screening diagnostics without the warning, the line present only for the
  noise case).
- **Red:** b1898e1 (status WARNING, "R warning: `fpc' varies within strata: stratum A at stage 1").

### BETA2-RA-03 (P3): test gap for the recovery-copy clear after a successful recover
- **Status:** coverage gap closed (the code was correct, as the re-audit found).
- **Tests:** `test_beta2_ra_03_recover_success_clears_the_discarded_copy` (Discard A, a good recovery copy of another
  session opens: A's copy is gone) and `test_beta2_ra_03_open_dialog_failing_open_keeps_the_copy` (Discard A, the chosen
  .sxp is damaged: A stays open, unsaved, with its copy). The AUD-10 fixture now uses a per-test recovery folder.
- **Red:** both pass on b1898e1 (correct code). Mutation M1 (the clear in `recover_dialog` deleted, scratch copy of
  the source) fails the first test: `red_ra03_mutation_m1.out` (1 failed / 4 passed).

### BETA2-RA-04 (P3): "two interpreters" satisfied by one interpreter listed twice
- **Status:** fixed pending verification.
- **Change:** `test_xver.interpreter_problem()` requires distinct resolved paths and distinct major.minor versions
  (each interpreter is run once); `qualification_problems()` and `runtimes()` (qualification mode) use it.
  `run_configured_suite.bat` resolves both paths (`%~f`, case-insensitive compare) and runs each interpreter for its
  version before the qualification pre-check; same path or same major.minor -> exit 65 with the reason.
- **Tests:** `test_beta2_ra_04_xver_qualification_requires_two_different_interpreters` (same interpreter twice; the
  venv's base 3.11 under another path = same major.minor; positive control 3.11 + 3.13) and
  `test_beta2_ra_04_runner_refuses_one_interpreter_listed_twice` (real .bat, exit 65; positive control passes the
  pre-check). The AUD-04 positive control now uses 3.11 + 3.13.
- **Red:** b1898e1 (QualificationEvidence passed with one interpreter twice; the .bat ran the suite).

### Regression runs after RA-01..04 (one file at a time)
| File | Result |
|---|---|
| test_b2_fix | 39 passed |
| test_survey | 6 passed |
| test_b2_stat_survey | 12 passed |
| test_a5_screen | 57 passed |
| test_a4_screening | 28 passed |
| test_b2_stat | 31 passed |
| test_w1_03_typed | 9 passed |
| test_association | 8 passed |
| test_alpha3_audit18 | 10 passed |
| test_b2_ata | 23 passed |
| test_b2_kit | 9 passed |

ATA adapter tests without archives: `test_xver` + `test_process_records` + `test_v090` (venv 3.11) 35 passed, 65 skipped;
`test_xver` + `test_process_records` under 3.13 unittest OK (61 skipped). Raw: `E:\sx_b2_work\fix\ra_reg_*.out`.

## Functions touched outside the obvious area (merge risk)

- `analysis/survey.py` (RA-02: also `_fpc_noise_only`, a conditional line in `design_r_lines`):
  - `_design_lines`: refactored onto `design_r_lines`; output byte-identical.
  - `_numeric_codes`: new `frame` parameter.
  - `check_design`, `explain_design`, `_check_fpc`.
- `analysis/screening.py` `_survey_lines`.
- `analysis/reporting.py` `_methods`: the survey design line.
- `core/typed_adapters.py` `_assoc_table` (RA-01: `_r_seed_text`, `_fisher_mc_label`).
- `gui/main_window.py`: `import_path` (now via `_discard_answer`; same behaviour), `open_dialog`, `open_project` (returns bool), `recover_dialog`, `closeEvent`.
- `discovery/validate.py`: `estimand_availability`, `export` (pre-check), `R_REPRO_CHECKS` (the replay script of new records).
- `acceptance/cases_b2.py` `_with_window`.
- `tools/ata_junit_reconcile.py`: new CLI flags `--require-verbose` and `--mode`.
- `tools/ata_configured/run_configured_suite.bat` and `env_template.bat`.
- `qa/ata_adapter/tests/test_xver.py`: one new node (RA-04: `interpreter_problem`, used by `qualification_problems` / `runtimes`); the controller digest is unaffected because tests are not in it.

## Open items for the integrator / owner

- New capability id `survey.design.fpc_replicate`, for the register and capabilities documentation.
- The adapter suite node count is now 395. Use `ATA_REQUIRE_FROZEN=1` for the final configured run.
- The AUD-05 P4 residual (declared subtest counts), above.
- Uncommitted run2 outputs under `E:\sx_b2_work\ata\configured\run2` contain the profile and machine name. Nothing from them was committed. The test that uses run2 reads it from the private path and skips when it is absent.
