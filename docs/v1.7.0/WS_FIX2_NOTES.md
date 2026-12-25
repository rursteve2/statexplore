# Workstream fix2 (v170/fix2) — fixes for the independent final review of v1.7.0

Branch `v170/fix2` from d5a6570c (the reviewed integrated candidate). Input: the final review (FINAL/REVIEW_FINAL.md,
private review folder; verdict HOLD: F-1, F-2, F-7, F-8, F-9 P1; F-3, F-10 P2; P3 items). README.md, tasks/todo.md and
version numbers are untouched. `src/statexplore/r/worker.R` is unchanged. Evidence (private): `evidence/fx2/`
(test logs, red / green runs, re-run review probes under `evidence/fx2/probes/`).

New tests: `tests/test_v170_integ_fx2_stats.py` (25) and `tests/test_v170_integ_fx2_gui.py` (3) — named into the
existing `v170_integ` runner stage (the F170 stage rule assigns files by workstream prefix).
Red on d5a6570c (tracked changes stashed, new test files only): **27 failed, 1 passed** (the passing one is the
interpretable-fit control of the Compare tab) — `evidence/fx2/red_d5a6570c_final.log`. Green on the fix head:
**28 passed** — `evidence/fx2/green_final.log`.

## Per finding

### F-1 (P1) unidentified model reported interpretable under unit-variance scaling + ML
- Cause: the rank test used the raw OBSERVED information (lavaan's numerically differentiated Hessian) with an absolute
  tolerance `max|ev| * n * eps * 1e3`. BFGS stops where the null directions of an unidentified model are about 1e-9
  relative, not 0, so the test passed under std.lv / ML; with marker scaling or MLR the same model failed — the verdict
  depended on scaling and estimator, not on the model. Equality constraints were handled by allowing a deficit of
  `neq`, which can hide a real deficit in constrained multigroup models.
- Fix (`analysis/sem/fit_blocks.py`, `analysis/sem/cfa.py`): the admissibility block now also returns the spectra of
  the analytic EXPECTED information (`lavInspect(fit, "information.expected")`) and of the observed information, each
  projected onto the null space of the equality-constraint Jacobian (`ceq.JAC`) and equilibrated (D^-1/2 I D^-1/2:
  free of parameter units). `information_check`: structural rank on the expected information with the oracle's B06
  criterion (eigenvalue > 1e-9 x largest; a zero diagonal = no information); near-singular observed information
  (smallest / largest < sqrt(eps) = 1.5e-8, the accuracy of a finite-difference Hessian, or a non-positive diagonal)
  -> not identified (empirical), not interpretable, with the reason. Older payloads fall back to the old rule.
  Same criterion for every scaling and estimator. The Admissibility table states rank, basis and ratio.
- Calibration (all fits of cfa_oracle, cfa_routes, integ_admissibility, path_models, integ_engine, meas_quality; 73
  fits): every identified model has an equilibrated ratio >= 5.1e-3 (expected and observed); the designed
  unidentified B06 model -1e-16. No oracle / fixture model changed its verdict.
- Tests: `test_FX2_F1_unidentified_model_flagged_under_every_scaling_and_estimator` (both probe models x
  {unit variance, marker} x {ML, MLR}), `..._identified_control_keeps_its_verdict`, `..._information_check_criteria_are_scale_free`.
- Probe `p5_unidentified_stdlv`: all four blocks now `interpretable False identified False` (was True for blocks 1 and
  4); `p3_admiss_misc` e / e2 flagged, controls a-c, f-h still interpretable.

### F-2 (P1) invariance / structural sequences presented inadmissible steps as usable
- Cause: steps were judged only on `error` / `converged`; no admissibility or identification check per step.
- Fix (`analysis/sem/invariance.py`): every step runs the same R admissibility block as an ordinary fit (inside
  `local()` on the step's fit) and gets group B's verdict (`cfa.admissibility`): `admissibility`, `interpretable`.
  `_sequence_stop`: the first step that failed, did not converge, was withheld or is NOT INTERPRETABLE ends the
  sequence's conclusion; every comparison from there on is withheld (no chi-square difference / p, reason given), a
  comparison involving an unusable step is withheld, latent means are refused for such a step or beyond the stop,
  Wald tests from an unusable measurement step are withheld. Status WARNING with a leading `NOT INTERPRETABLE:` message
  naming each step and its reasons; the step table marks each such step ("NOT INTERPRETABLE (statistics for diagnosis
  only): ...") and its note says where the sequence stops.
- Tests: `test_FX2_F2_inadmissible_steps_marked_and_no_difference_test`, `..._admissible_sequence_unchanged`,
  `..._sequence_stops_at_first_unusable_step`.
- Probe `p1_inv_inadmissible`: all three steps marked NOT INTERPRETABLE (negative x1 variance in B), both comparisons
  "not evaluated: the sequence stops at ... (configural)", no p-values, latent means not compared.

### F-3 (P2) FIML with observed predictors; withheld steps still tabulated
- Rule now followed (verified by running lavaan 0.7-4 through the engine, whose sample check compares the preflight
  rows with lavaan's `case.idx` and fails closed on any difference): `missing = "ml"`, `fixed.x = TRUE` — a row is
  ignored when EVERY model variable is missing; a row with a missing exogenous observed predictor is deleted (lavaan:
  "N cases were deleted due to missing values in exogenous variable(s), while fixed_x = TRUE"); a row whose predictors
  are observed but whose outcomes are all missing is KEPT. `analysis/sem/preflight.py` applies exactly this, states
  each count in the sample flow (excluded empty rows; excluded rows with a missing predictor; "the analysis N includes
  k rows whose endogenous variables are all missing: lavaan keeps them ...") and `fiml_disclosure` adds one result
  message "FIML sample (lavaan's row rule ...): analysis N ...; ..." (engine and invariance route). The narrative's
  "Analysis N / Sample flow" lines carry the same counts; `cfa.MISSING_TEXT["fiml"]` describes the rule.
- Withheld steps (`sample_mismatch`): the step table shows no statistics ("withheld: ..."), comparisons withheld, Wald
  tests withheld with the reason in the table note.
- Tests: `test_FX2_F3_fiml_follows_lavaan_row_rule_and_states_it` (mediation and single-outcome, ML and MLR; N 70 / 50
  = lavaan nobs), `test_FX2_F3_withheld_steps_tabulate_no_statistics_or_wald` (forced mismatch).
- Probes: `p2_fiml_rows` all four fits now fitted (N 70 / 70 / 50 / 50 = lavaan; were FAILED); `p4_inv_fiml_mismatch`
  no mismatch any more (N 800, the 10 indicator-empty rows kept and stated).
- **Owner-disclosure item (OWN-FX2-01, proposed):** the FIML sample rule changed from "rows with at least one observed
  endogenous value" to lavaan's own rule above; rows with all outcomes missing but observed predictors now count in N
  (they add no information on the outcomes). Stated in every affected result and narrative.

### F-4 (P3) cluster-role variable ignored
- `binding.cluster_notice`: a dataset with a declared cluster variable gets a specific "Design: ..." result message
  (fit and invariance) and an assumptions line (`report.assumptions`): rows analysed as independent, SEs / tests can be
  too small. Test `test_FX2_F4_declared_cluster_variable_gets_a_specific_notice`.

### F-5 (P3) other tables of a flagged fit unmarked
- `engine.mark_tables`: every result table of a NOT INTERPRETABLE fit except Admissibility gets the verdict at the
  start of its notes (titles unchanged: they are lookup keys); the GUI results panel marks its block tables the same
  way (`gui/sem/results.py`). Tests `test_FX2_F5_every_table_of_a_flagged_fit_carries_the_verdict` and the GUI test.

### F-7 (P1) Compare tab
- `gui/sem/page.py compare_html`: a current fit that is not interpretable shows "NOT INTERPRETABLE (see Admissibility;
  diagnosis only, do not compare): reasons | statistics". Test `test_FX2_F7_F8_...` (+ unmarked control).
  Probe `probe_s1`: "Compare tab html: FLAG" for all six cases (was NOFLAG).

### F-8 (P1) modification indices from an unusable fit
- `modindex.not_usable` + `apply_modification` refuse with the new typed id `sem.cfa.modification_not_interpretable`
  (not converged, no verdict, or not interpretable; fail closed). `ModificationBox` disables the list / confirmation /
  button and says why. Route roster and capability register regenerated for the new id.
- Successor edit: `tests/test_v170_integ_routes.py::test_INTEG_R_invalid_modification_rows_are_refused` — its
  stand-in contract gains `convergence` / `admissibility` (the new precondition); the invalid-row assertions unchanged.
- Probe `probe_s1`: ModificationBox apply disabled for every case; no "apply (confirmed)" line any more.

### F-9 (P1) invariance / nested panels and export guard
- `nested.stale_reasons` (both compared results must still be the current fits of their versions on unchanged data),
  `state.derived_stale_reasons`, a `sem_nested` branch in `state.export_guard`; the reports list marks invariance /
  nested results current / PREVIOUS (and a current flagged fit "(NOT INTERPRETABLE)"). `InvariancePanel` / `NestedBox`
  `refresh_status` (called on every status change and model reload) prefix a "PREVIOUS RESULT — ..." banner, removed
  again when the result is current. Checked all SEM result kinds (sem, sem_invariance, sem_nested; bootstrap and
  mediation live inside `sem`). Test `test_FX2_F9_invariance_and_nested_panels_go_stale`.
- Probe `probe_s2`: both panels "labelled previous: True" after data and model change; nested export guard
  `sem.state.stale`, `exporters.export([nested])` refused (was written).

### F-10 (P2) xlsx
- `write_xlsx`: for a flagged SEM fit every table sheet starts with the verdict line (table from row 3), the code sheet
  starts with it as a comment, the index status reads "warning (NOT INTERPRETABLE)". Test
  `test_FX2_F10_xlsx_verdict_on_every_result_sheet`. Probe `probe_s1`: every xlsx sheet FLAG.

### F-11 (P3) parts done
- "Save R code" (`report_panel.save_code_to`) writes `rviews.neutral_data_path(text)`: the session temp path becomes the
  portable export's locator for `data.csv` next to the script; the recorded SHA-256 input check is kept (the in-app view
  keeps its exact runnable path). Published `R/complete.R` / `R/visualization.R` of a flagged fit start with the
  NOT INTERPRETABLE comment. Tests `test_FX2_F11_saved_view_has_no_session_temp_path` + GUI save test.

### Privacy (H-1 / H-2)
- `r/packages_v170_additions.lock.json`: work paths replaced by "private v1.6.0 / v1.7.0 package archive"; its pin in
  `tools/fq170/f170_rules.py SOURCE_PINS_NEW` updated (bbc53b47...).
- Tests: owner-handoff and package-archive folders now come from `SX170_FIXTURES` / `SX170_RPKG_ARCHIVES`, the stress
  evidence folder from `SX170_EVIDENCE_RES` (optional development-machine checks; unset = skipped, as before when the
  folders were absent).
- `docs/v1.7.0/WS_*_NOTES.md`: host paths replaced by neutral labels (`evidence/...`, `<temp>/...`,
  `<v1.7.0 work folder>/...`, `<drive>/...`); text otherwise unchanged.
- Test `test_FX2_privacy_lock_notes_and_tests_have_no_host_work_paths`.
- Oracle tools (coordinator disposition, follow-up): `tools/oracle170/common.py` finds the delivered fixtures through
  `SX170_FIXTURES`, else the repo byte copies `tests/fixtures/v170/inputs`; `regen_fixtures.py` defaults to
  `regen170` in the system temp folder. Their hashes are recorded in the oracle provenance, so every affected
  reference (`tests/fixtures/v170/oracle/*.json`, 11 files, and `oracle_meas/d02_partial.json`) gets an APPEND-ONLY
  re-pin revision `provenance.script_sha256_revisions` (revision `v170/fix2`: previous -> current hash, reason). The
  frozen `script_sha256` and every reference value are unchanged: the fixture diff is 148 lines added, 0 deleted
  (`evidence/fx2/oracle_fixture_numstat.txt`), and the JSON without the new key compares equal to the old JSON.
  Successor edits: `test_v170_oracle.py::test_provenance_matches_committed_generators` and
  `test_v170_meas_invariance.py::test_D02_partial_reference_provenance_matches_committed_generator` apply the
  revisions in order (a revision may only replace the hash it names as `previous`). Oracle tests: test_v170_oracle 29
  passed, test_v170_cfa_oracle 31 passed 1 xfailed, D02 provenance 1 passed; `fixture_dir()` resolves with and without
  `SX170_FIXTURES`.
- Privacy grep over the whole diff 45b4b87..HEAD (added lines): no Windows user name, no e-mail, no real Windows user-profile
  path. Remaining hits are by design or historical: public release links in README / README draft; detection
  patterns and synthetic planted paths in kit / release tests and tools; inherited v1.6.x register rows and the
  frozen v1.6.3 PF130 session records (earlier work-folder paths, append-only history). No work-folder path remains in a
  shipping source or tool file added in v1.7.0.
- Inherited historical records (v1.6.3 registers / fixtures, register rows copied into the v1.7.0 registers) are
  append-only and unchanged; kit tests use short example roots by design.

## Tests run (Windows venv, R 4.6.2, lavaan 0.7-4; logs `evidence/fx2/`)
| Run | Result | Log |
|---|---|---|
| the review's 12 files (cfa_oracle, cfa_routes, meas_invariance, meas_quality, path_models, path_bootstrap, integ_admissibility, integ_engine, integ_paths, sem_infra, oracle, v164_aud163) | 31+1x, 38+3x, 37+1x, 12, 33, 16, 13, 21, 2, 86, 29, 55 — identical counts to the review, no failures | t_summary12.log, t_*.log |
| test_v170_gui_* | 56 passed | t_gui.log |
| test_v170_res_* (incl. stress) | 44 passed | t_res.log |
| test_v170_integ_* (incl. fx2) | 54 passed (after the routes successor edit; first run 1 failed = that test) | t_integ2.log |
| kit files, each in its own process | kit 10, kit_cases 6, kit_fq170 24, kit_owner_bundle 4, kit_release 12 | t_kit*.log, t_kfq.log, t_kob.log |
| records: v170_register, v170_register_records, v163/v162/v161 records, v161 privacy derivative, v150 pool records | 68 passed | t_rec.log |
| final re-run after the GUI table mark: fx2 + integ_gui + gui_fit + integ_admissibility + res_results | 63 passed | (console) |

First kit_fq170 run failed only because the new test files had no runner stage (renamed into `v170_integ`); first
kit_owner_bundle run failed only on the bundle-root length of my basetemp label (rerun with a short label passes).

## Re-review round (FINAL/REVIEW_FINAL.md "Re-review", on 1c133d76)

### F-13 (P2) singular robust (MLR) covariance accepted, or flagged as "not identified"
- Cause: `sx_vc_ok` tested only the diagonal of `lavInspect(fit, "vcov")`, and a failure was folded into the
  information check, so its only reason was non-identification.
- Fix (`fit_blocks.py`, `cfa.py`, `invariance.py`): the block also returns the spectrum of the estimates' covariance
  matrix itself (the sandwich under MLR), constraint-projected and equilibrated like the information (`vcov_eq`,
  `vcov_finite`). New separate check "standard errors" (`cfa.se_check`): non-finite, a zero / undefined variance, or
  smallest / largest eigenvalue < NEAR_TOL (1.5e-8) -> `standard_errors_usable False` with its own reason and typed id
  `sem.cfa.se_unreliable` (robust case: the sandwich middle part is rank deficient when the cases do not vary enough;
  ML or bootstrap as alternatives). Identification now rests on the information only (a full-rank information is never
  reported as non-identification). The solution is NOT INTERPRETABLE with that reason; SE, z, p and CI are withheld
  (None) in the parameters and in every block row carrying them; estimates stay. Invariance steps use the same check
  (with the step's lavaan options). Route roster and capability register regenerated for the new id.
- No fixture verdict changed: 81 fits of cfa_oracle, cfa_routes, integ_admissibility, path_models, integ_engine,
  meas_quality, path_bootstrap, integ_paths — the only SE failure is the designed under-identified B06 model (already
  flagged as not identified; SE reason not added there); smallest usable equilibrated vcov ratio 7.9e-3.
- Tests: `test_FX2_F13_singular_robust_vcov_flagged_with_its_true_reason` (the two p7 cases: paths.csv MLR listwise;
  modified paths MLR FIML), `test_FX2_F13_ml_control_has_usable_standard_errors`. Red on 1c133d76 (3 failed,
  `evidence/fx2/red_1c133d76_F13.log`), green after.
- Probe `p7_mlr_vcov` re-run: both MLR cases `identified True`, `interpretable False` (standard errors), SEs withheld;
  ML FIML control interpretable with SE 0.200.

### F-14 (P3) preflight covariance check depended on units
- `preflight.py`: positive definiteness judged on the correlation matrix (relative eigenvalue 1e-10); a zero variance
  is not PD. Raw eigenvalues still reported, plus `min_correlation_eigenvalue`. Test
  `test_FX2_F14_preflight_covariance_check_is_scale_free` (a1 x 1000, b3 / 1000 accepted; an exact dependency still
  refused). Red on 1c133d76 (`evidence/fx2/red_1c133d76_F14.log`), green after.

### F-6 / F-12 (P4) hygiene
- `test_v170_meas_invariance.py`: the DEV-170-D02 allowance (`DEV_D02_CELLS` / `_only_recorded`, 1.3e-6) removed;
  both comparisons now require no mismatch at the PLAN 1e-6 (tightening; passes).
- `report.py` fallback text no longer says "group B's"; `invariance.py` passes `scaled_shifted = TRUE, a_method =
  "delta"` explicitly for WLSMV (same statistic, as nested.py); Compare tab prints "pvalue < .001" instead of 0;
  `test_v170_res_project.py` now asserts that the slot binding follows the fit outcome exactly.
- Not changed: MLR `se` / `test` stay lavaan defaults recorded in `lavaan_options` (explicit values would break the
  bootstrap refits that pass their own); the other F-12 weak tests (res_teach, integ_gui) are data-dependent and left
  for the owner's test review; the version-name line-break item (P3, hand-edited project files only) is open.

### Tests after this round (logs `evidence/fx2/t_r2_*.log`)
fx2 32; cfa_oracle 31+1x; cfa_routes 38+3x; meas_invariance 37+1x; meas_quality 12; path_models 33; path_bootstrap
16; integ_admissibility 13; integ_engine 21; integ_paths 2; sem_infra 86; oracle 29; integ (4 files) 26; gui 56;
res (5 files, stress not re-run) 41; register 25; kit_fq170 24 — no failures.

## Re-review 2 round (verdict GO for code at d49f52d2; P3 items fixed before the build)

- F-15: for an `se_unreliable` fit the SEs, z, p and CIs are now withheld at any depth in every output block except
  the bootstrap block (percentile intervals do not use the covariance matrix): parameters, `defined_effects`
  (Defined effects table), `std_solution` and any other row carrying `se` (`cfa._withhold_se`); the xlsx and every
  other surface read these values. Test `test_FX2_F15_se_unreliable_withholds_ses_in_every_block`.
- F-16: when the analytic expected information has full rank but the numerically differentiated observed information
  is not positive definite / nearly singular (e.g. variable SDs ~1e8 apart), the model is reported identified and the
  verdict NOT INTERPRETABLE gives a numerical-conditioning reason ("Numerical problem ... Rescale the variables"),
  never "not identified". Test `test_FX2_F16_numerical_conditioning_is_not_called_non_identification`
  (a1 x 1e4, b3 / 1e4).
- Line-break names: the Sensitivity view writes result titles through `rviews._one_line` (control characters and line
  breaks become spaces) and `SemSlot.from_dict` reduces a tampered slot name to one line. Test
  `test_FX2_line_break_names_never_become_r_lines`.
- P4: PLAN.md "Predeclared reference variants" gains an appended clarification: MLR `se` / `test` are lavaan 0.7-4's
  defaults (robust.huber.white / yuan.bentler.mplus), not passed by the single-model fit, recorded per result and
  asserted by test_v170_cfa_oracle; the earlier text is unchanged.
- Red on d49f52d2: each of the three new tests fails (`evidence/fx2/red_d49f52d2_{F15,F16,line_break}.log`); green
  after: fx2 tests 35 passed (`evidence/fx2/green_rr2.log`). Suites re-run, no failures (`evidence/fx2/t_r3_*.log`): the 12
  targeted files with unchanged counts, integ 26, gui 56, res 41, register 25.

## Acceptance P1 on the built portable: matplotlib excluded from the frozen build

Branch fast-forwarded to the v170/freeze head 94b87fd2 first (no merge commit; the merge back is a fast-forward).
- Cause: `packaging/statexplore.spec` excluded `matplotlib`, while `viz/sem_diagram.py draw` imports it lazily (the only
  user), so the frozen program raised ModuleNotFoundError for every SEM diagram (GUI tab, publication export; kit
  S170.A03 / E01 FAIL). Source runs and tests could not see it.
- Fix: `matplotlib` removed from `excludes`; hidden imports `matplotlib.figure` and the agg / svg / pdf backends added
  (mpl-data and its fonts come with PyInstaller's matplotlib hook). `excludes` keeps tkinter, pytest, statsmodels.
- `--selftest --full` now renders one SEM diagram (of the self-test CFA) to SVG, PDF and PNG and checks the file
  signatures ("SEM diagram (svg / pdf / png)").
- Test `tests/test_v170_integ_fx2_spec.py`: every module imported anywhere under `src/statexplore` (module level and
  lazy imports, by AST) must not be in the spec's `excludes`; the diagram backends must be hidden imports. Red on the
  94b87fd2 spec (2 failed, `evidence/fx2/red_94b87fd2_spec.log`), green after (with test_ata_pilot, test_v150_kit,
  test_v160_kit_frozen_collect: 34 passed).
- THIRD-PARTY-NOTICES.md: rows added for matplotlib 3.11.2 (Matplotlib / PSF-based license), the fonts it bundles
  (DejaVu, STIX, Last Resort HE, BaKoMa) and its runtime dependencies (Pillow, kiwisolver, contourpy, fontTools,
  cycler, pyparsing, python-dateutil, packaging) with their licenses; the v1.7.0 lavaan row the release tool requires is
  unchanged.
- Throwaway frozen build (private build folder; `packaging/build.py` with `STATEXPLORE_BUILD_DIR` and
  `PYTHONPATH=<worktree>\src`, as the freeze build script does): `StatExplore.exe --selftest --full` OK, including
  "SEM diagram (svg / pdf / png)" (`evidence/fx2/frozen_selftest_full.txt`). Note: a first build without PYTHONPATH
  collected the statexplore submodules of the venv's installed (older) package, so the ws_sem_* registries were missing;
  the freeze build script sets PYTHONPATH, so it is not affected. Rebuilt with PYTHONPATH: `--selftest --full` OK
  (0 BAD) and `StatExplore.exe --acceptance --fixtures <kit>\fixtures --out <temp>\fx2acc --only S170`:
  **Overall PASS, 23 of 23** (A03 and E01 included; `evidence/fx2/Acceptance_Summary_*.md`).

## Kit S170.E03 in the full kit run: orphan Rscript from earlier cases (real leak)

Branch fast-forwarded to the v170/freeze head da12531a first.
- Finding: reproduced on a throwaway build of the current code (full kit run, nothing else starting R), with a process
  monitor logging every Rscript (pid, parent, creation time, command line). E03 saw two orphans, both `worker.R`
  workers of the kit exe itself (no shared kit worker exists; every case stops its own). Their creation times fall in
  B1 (`B1.replay...` step) and F1 (`F1.man04.panel_replay_16k`), and each was created in the SAME instant as a second
  worker: two threads asked `AppState.r_session()` at once (the R thread and the GUI thread, which calls it directly
  from the validation panel's Run), both saw no session, both started a worker; the one not kept was never stopped.
  The same race explains the V16.power.cancel stray R of the real-display run. A real leak, also reachable in the app.
- Fix (`gui/state.py`): `r_session()` creates the worker under a lock (one worker per session whichever thread asks
  first); `shutdown_r()` takes the worker out under the same lock before stopping it.
- E03 baseline-relative (`acceptance/cases_v170.py`): the R processes alive at E03 start (other than the case's own
  worker) are recorded (`r_before`); only processes NOT in that set may not remain after the case stops its worker.
- Kit end (`acceptance/__init__.py run`): R processes descending from the run at its start are recorded; after the last
  case every R process started by the run must be gone (20 s grace), else the run is not a PASS (coverage error naming
  the pids) and the live log says "R processes left at the end of the run: ...". The run keeps no shared worker, so the
  expected set is empty.
- Tests `tests/test_v170_integ_fx2_rleak.py` (concurrent `r_session` callers start one worker and `shutdown_r` leaves
  none; kit-end and E03 checks baseline-relative): red on da12531a (3 failed, "3 workers started for one session"),
  green after; test_v170_kit + test_v170_kit_cases 18 passed with them.
- Proof on a throwaway build of c0ddc9ac (full kit, offscreen, nothing else starting R): 523 PASS, 0 FAIL, 9 BLOCKED
  (only N1, the native-dialog case, which needs the real display); S170.E03 PASS with `r_before` empty (no orphan from
  earlier cases at all, so the leak is gone, not masked), V16.power.cancel PASS, "R processes left at the end of the
  run: none". Before the fix the same run gave E03 FAIL with two orphans (`evidence/fx2/rmon_fullkit_after.csv`,
  summaries / live logs in `evidence/fx2/`).

## Open items / owner questions
- OWN-FX2-01 (above): ratify the FIML row rule disclosure.
- MLR + FIML mediation probe (`p2`): resolved as F-13 (re-review round).
- New refusal id `sem.cfa.modification_not_interpretable` (registers regenerated; no make_registers trace row added).
- A short re-review of the fix commits (review item 6).
