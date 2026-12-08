# Workstream ISO — EXT-A7-03 cross-page isolation audit (pre-beta, after v1.4.0-alpha.7)

Scope: every page in `src/statexplore/gui/pages/` except `teaching.py` (workstream TEACH), `gui/main_window.py`, the
widgets/dialogs those pages use, and the clipboard / export / report / R-code paths reachable from them.
Base: `dev/prebeta` b30350d (alpha.7 + the shared `AppState.context()` / `is_current()` primitive). Branch `pb/iso`.

## Mechanism (no second mechanism; `state.py` unchanged)

New helper module `src/statexplore/gui/isolation.py` — thin wrappers around the shared token:
`capture(state)` at request time, `bound(state, ctx, fn, on_stale)` around every worker callback (done AND error),
`live(state, ctx)` to guard actions independently of button state, `close_dialogs(...)`, and one neutral `STALE_NOTE`
("A computation started in the previously open project finished after the project changed: its output was discarded
(not shown and not added to this project)."). A state without `context()` (unit-test `SimpleNamespace` stubs) is
treated as having no identity (callbacks run, as before).

Policy applied on every corrected page:
- **Project identity is the boundary** (`is_current(ctx, data=False)`): switch, new, open, replacement by the same
  object, same name / different identity, empty project. On `project_changed` the page withdraws its shown output,
  disables its result actions and closes its non-modal result windows; a completion (or failure) of a request made
  under another project context is dropped: not shown, not added to the open project (`add_result` never reaches the
  wrong project), no dialog; the neutral note is shown instead.
- **Same-project data / metadata change**: completions are still accepted and the shown result kept. These pages show
  stored results (each recorded with its own data provenance); View Code / bundles resolve the exact data a stored
  result analysed (`export.historical.resolve`, AUD135-07) and never bind to the current data. This keeps the B-09
  behaviour of the Analysis Builder. The Visualization Studio (output not a stored result) already withdraws on a data
  change and still does. Positive control: `test_ext_a7_03_same_project_data_change_keeps_a_recorded_result`.
- No saved result deleted, nothing refitted implicitly, no analytical output changed.

## Audit matrix (page × transient state × alpha.7 handling × verdict / change)

| Page | Transient state / action | Alpha.7 handling | Verdict -> change |
|---|---|---|---|
| Analysis Builder | current result, output, actions, pending run (B-09 token) | `_reload` clears current/output/pending; `_done`/`_compared` check token + project | OK (pre-existing B-09). |
| Analysis Builder | non-modal Tables / Plots / Report windows | stayed open with A's result after switch (Report export, Plots -> Studio usable) | DEFECT -> closed on switch. |
| Analysis Builder | late-result status note | showed A's result title (variable names) in B | DEFECT (minor exposure) -> neutral text. |
| Model Comparison | current, output, View Code | `_done` accepted any completion and `add_result` into the OPEN project; code button stayed enabled with A's result | DEFECT -> bound callbacks, cleared on switch, guarded View Code. |
| EDA | plot image, descriptives table, tables/tests, messages, last_result, View Code; 6 R requests | not cleared on switch; completions recorded into the open project | DEFECT -> `_submit` (bound), `_clear_output` on switch, guarded View Code. |
| Mixed | current fit, output, code/copy/plots/approaches, preflight, structure suggestions, plots window; fit / compare-specs / approaches | `_new_project` reset only the draft; fit/compare completions recorded into the open project; `_approach_pending` boolean survived switches | DEFECT -> `_submit` (bound), withdraw on switch (preflight recomputed for the new data), token-based approaches guard, guarded actions. |
| Statistical Screening | current, result table, output, View Code, **Send to Discovery** | not cleared; late completion recorded into open project; send usable with A's screening | DEFECT -> bound callbacks, clear on switch, `_send` guarded by `live`. |
| Survey | current, output (also detect/explain text), View Code, Studio, copy | not cleared; late completion recorded | DEFECT -> same pattern. |
| Validation & Uncertainty | current, output, View Code, Studio; CV / holdout / prediction / stability / procedure CV | not cleared; late completion recorded | DEFECT -> same pattern (`_reload` untouched). |
| Discovery | full analysis (Open full analysis, Visualize Model new fit, rebuilt-view mixed refit), candidate code (CodeDialog with A's script + dataset), detail windows | late completions recorded into the open project, detail window / code dialog of A opened in B, Visualize sent A's result to the Studio | DEFECT -> `_submit` (bound), detail windows closed on switch. |
| Discovery | running search (run_io): progress, finished, failed | progress text of A shown in B; finish marked B dirty | DEFECT (minor) -> `_launch_ctx`: progress ignored, finish/fail only release the controls + note. The search keeps running for A's record (not cancelled — unchanged semantics). |
| Discovery | screening hand-over note / provenance | A's note and provenance stayed | DEFECT (minor) -> cleared on switch. |
| Discovery | tables, summary, history, resume, audit export | `_reload` -> latest search of the open project | OK. |
| Validation panel (AMD) | validation run completion, history, export | late run appended to A's run, B marked dirty and A's history shown in B -> export of A's record with B's data | DEFECT -> bound callbacks; export only of a record of the selected search. |
| R Console | console output / plots / last result; script run (own thread) | output of A (computed from A's my_data) stayed in B; late run recorded into the open project | DEFECT. Decision: **console output is project-bound** (it shows values computed from the project's `my_data`) -> cleared on switch; editor text kept (user's code, holds no project data); a run finishing after a switch is discarded, not recorded. Runs without any project open keep working. |
| Visualization Studio | drawing, payload, export, saved/favourite/recent lists | generation + snapshot guard (alpha.6/7) | OK, preserved. |
| Visualization Studio | **plot-data table, explanation, replay code, audit tabs; Copy rows** | not cleared by `_invalidate`; Copy rows after a switch copied A's plot rows WITHOUT the individual-values confirmation (payload None) | DEFECT -> cleared in `_invalidate`; `copy_rows` refuses without a current payload. |
| Reports | export log (paths of A's export) | stayed visible in B | DEFECT (minor) -> cleared on switch. |
| Reports | export after modal dialogs | project could change while the folder / consent dialog was open (background import) | DEFECT (edge) -> context re-checked after the dialogs; nothing exported. |
| Dataset Explorer | variable details, missing tables, change log, derived/filter lists | with an empty project (None) A's details/missing tables/log stayed | DEFECT -> cleared. Non-empty switch already refreshed. |
| Measurement review | table / detail | refreshed by the Explorer on every switch | OK. |
| Main window | background import completion | replaced whatever project was open when it finished (the discard check was made at start) | DEFECT (stale callback) -> if the project identity changed meanwhile, the unsaved-changes check is asked again. |
| Research Design | power / sample size / MDE, R code, copy | no dataset or project input (prospective design) | Not project-bound; no change. |
| Guided Assistant | answers, recommendations, log | rule-based, does not read data; log goes to the open project at click time | Not project-bound; no change. |
| Dashboard / Settings | info, R test | refreshed on switch / not project data | OK. |
| Modal dialogs (CodeDialog, CompareDialog, ModelDialog) | | modal; result-bound; a stored result's bundle resolves its exact data by SHA-256 | OK (no switch possible except a background import, which now re-asks). |

## IDs

- **EXT-A7-03 (non-teaching pages)** — fixed pending verification. Files: `gui/isolation.py` (new),
  `pages/comparison.py, eda.py, mixed.py, screening.py, survey.py, validation.py, discovery.py, r_console.py,
  studio.py, reports.py, dataset_explorer.py, analysis_builder.py`, `widgets/validation_panel.py`, `main_window.py`.
  Tests: `tests/test_pb_iso.py` (34 tests).
- Teaching Studio: not in scope (TEACH).

## Tests (`tests/test_pb_iso.py`)

All switches are real `state.set_project` calls; actions are clicked through real buttons / signals
(`compare_btn`, `desc_btn`, `show_in_mixed`, `run_btn`, "Cross-validate", `open_btn` / `viz_btn` / `code_btn`, ...).
- `test_ext_a7_03_result_pages_withdraw_output_and_drop_late_completions[page-kind]` — 6 pages × {A->B same schema y+100
  same file name, empty project, replacement by the same object}: positive same-project control, withdrawal on switch,
  delayed A completion dropped and not recorded, late A failure not shown, View Code / Send / Studio / Copy guarded
  with the buttons force-enabled, clipboard untouched (stubbed completion timing).
- `test_ext_a7_03_real_fit_delayed_after_switch_then_explicit_b[page]` — one real R fit per page class: A's real result
  arrives after the switch (dropped, nothing in A or B), explicit B request shown and recorded in B; EDA describe and
  Survey weighted mean: B mean = A mean + 100 and equal to an independent numpy computation of the B file (1e-6);
  the B result's own code view opens.
- `test_ext_a7_03_same_project_data_change_keeps_a_recorded_result` — positive control (policy above).
- `test_ext_a7_03_discovery_late_full_analysis_code_and_search` — real tiny search + real full analysis / Visualize /
  candidate code completed after a switch (nothing recorded, no window, no code dialog, nothing to the Studio); back in
  A the full analysis is shown and recorded, its window closes on the next switch; a search ending after a switch
  does not mark B dirty and releases the controls.
- `test_ext_a7_03_screening_handover_note_is_withdrawn`, `test_ext_a7_03_validation_panel_late_run_not_shown_or_recorded`,
  `test_ext_a7_03_r_console_output_cleared_and_late_run_discarded` (real console run), 
  `test_ext_a7_03_studio_side_tabs_withdrawn_and_no_stale_copy` (real draw; saved list unchanged),
  `test_ext_a7_03_reports_log_cleared_and_no_export_after_mid_dialog_switch`,
  `test_ext_a7_03_dataset_explorer_empty_project_shows_nothing_of_a`,
  `test_ext_a7_03_analysis_builder_closes_result_windows_and_hides_closed_title`,
  `test_ext_a7_03_late_import_does_not_silently_replace_another_project`.

Red on alpha.7: the test file run against a scratch copy of b30350d `src` (with only `gui/isolation.py` added so that
`STALE_NOTE` imports): 32 of 33 failed, each on its isolation assertion (withdrawal / late completion recorded / stale
note / old title / table rows 38 != 0 / log not cleared / details not cleared / report window still visible). The
validation-panel test fails on alpha.7 with a KeyError while displaying the late record — i.e. after the late record had
already been appended to the closed run. The one passing test is the same-project positive control (as intended).
The late-import test (added afterwards) also fails on alpha.7 (no second unsaved-changes question; B silently replaced).

## Functions touched outside the obvious area (merge-conflict risk)

- `pages/studio.py` (D10 also edits): `_invalidate` (+4 lines: clear plot-data table / note / explanation / code /
  audit) and `copy_rows` (+2 lines: return when no payload). Nothing else; saved / favourite / recent code untouched.
- `pages/validation.py` (VAL also edits): import line; `__init__` (`self._ctx`, code/studio button connections, one
  `project_changed` connection); new `_clear_output` / `_shown` / `_view_code` inserted before `_reload` (unchanged);
  `_run` and `_done` (ctx). No refusal text touched.
- `widgets/validation_panel.py` (VAL also edits): `start` (bound callbacks; new `_stale`), `export` (first guard).
- `pages/analysis_builder.py`: `_reload` (close windows), `_done` (status text only).
- `pages/mixed.py`: `_new_project`, `_run_fit`, `_compare`, `_compare_approaches`, `_open_plots`, `_copy_tables`.
- `pages/discovery.py`: `__init__` connections, new `_project_switched` / `_submit` / `_launch_stale`, `_launch`,
  `_on_progress`, `_finished`, `_failed`, `_open_detail`, `_visualize`, `_detail_done`, `_to_mixed`, `_view_code`.
- `main_window.py`: `import_path` (ctx), `_imported(project, ctx=None)` (backwards compatible signature).
- `gui/state.py`: not changed.

## Regression runs (worktree, offscreen)

- g1: test_gui, test_gui_v11, test_v12_gui, test_v132_gui, test_v133_gui, test_v134_gui, test_w1_02_gui: 43 passed, 1 skipped (screenshots only with STATEXPLORE_SHOTS).
- g2: test_w1_03_gui, test_a4_screening, test_a7_studio, test_a5_viz, test_a4_viz, test_a6_tch_mixed: 116 passed.
- g3: test_alpha3_ata_x14_fixes, test_w1_08_compare, test_w1_08_compare_mixed, test_w1_09_interface, test_a6_gui, test_w1_08_code_views: 106 passed.
- g4: test_a5_screen, test_a4_assistant, test_w1_08_missing, test_w1_09_persistence, test_a5_integrity, test_v133, test_alpha3_audit14: 284 passed, 1 failed (`test_aud14_z26_compare_click_refuses_before_r` sets `MixedPage.current` directly; fixed in mixed `_shown`: a fit without a request context counts as the open project's, since every switch clears `current`); rerun test_alpha3_audit14 + test_pb_iso: 53 passed.
- Not run here (long R suites; integrator full run): test_v136_gui, test_a7_acceptance, test_v13/v131/v135, test_alpha3_audit*, test_a6_int, test_w0.

## Open / owner decisions

- Not cancelled: a Discovery search (or validation run) of the previous project keeps running to its end for that
  project's in-memory record after a switch (alpha.7 semantics); it is no longer shown or attributed to the new project.
  Cancelling it automatically on a switch would be a behaviour change: owner decision if wanted.
- Same-project data / metadata change keeps accepting completions of stored-result pages (policy above). If the owner
  wants those dropped or marked too, it is a one-line change per page (`data=True`).
- The Teaching Studio route `show_in_teaching` from Comparison / Discovery sends a model of the open project only; the
  receiving page is TEACH's scope.
