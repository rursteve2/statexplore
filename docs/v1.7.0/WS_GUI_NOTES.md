# Workstream gui (v170/gui) — group A interface notes

Branch `v170/gui` from dev/v170 9d976a9d; worktree E:\sx7_gui. Scope: OWN-170-02 (guided builder + editable diagram +
synchronized validated syntax), spec 02 section A interface paragraphs, tracker A02 / A03 (GUI side).

## Done
- `src/statexplore/gui/sem/` (new package), page "CFA / SEM" registered by `extensions/ws_sem_gui.py` (GUI_PAGES
  only, after "Factor Analysis"; no REFUSALS hook use — SEM ids stay in analysis/sem/refusals.py).
  - `controller.py` SemController: the single owner of edits. Every view proposes a whole SemModel; it is validated by
    the foundation (`model.validate`, then `binding.bind` with the open dataset: names resolved, dataset checks) and
    only then `SemSlot.set_model`. A refusal emits the typed SemRefused and changes nothing. Undo = `SemSlot.undo`;
    redo is a GUI-side stack per slot (cleared by any new edit; re-applied through `set_model`). Compare copy =
    `SemSlot.copy` (no fit of its own). Fit: `AppState.run_r(engine.fit)` with `isolation.bound`; the result is added to
    the project and bound with `SemSlot.record_fit` only when it is exactly the current model (a model edited while the
    fit ran, or changed data, leaves it a previous result). Cancel = `AppState.cancel_r` (records nothing). Selected
    slot kept in `project.settings["sem_page"]` (saved with the project).
  - `builder.py`: dataset variable table (name, original label / display name, measure, raw / reverse-scored mapping,
    eligibility — ID-like / excluded / text / date columns are listed but not selectable), factors with indicators
    (marker shown), per-item treatment (continuous / ordered / explicit continuous / not declared — ordinal, binary
    and nominal items default to "not declared", so the foundation refuses them until the user chooses), regressions,
    covariances, group variable (categorical only) + group.equal, estimator, missing (choices limited to the
    estimator's registered combinations), scaling. Draft <-> model merge keeps parameters the builder does not show
    (variances, intercepts, labels, fixed values, starts, :=, constraints) and their positions (lossless round trip).
  - `diagram.py`: QGraphicsScene; latent ellipses, observed rectangles, single-headed paths (=~ factor->indicator,
    ~ predictor->outcome), double-headed covariance arcs, explicit residual circles for every endogenous variable,
    modifier text on paths; add factor, place variable (dashed, joins the model when connected), loading /
    regression / covariance between two selected nodes (selection order = direction), delete paths / variables
    (also strips their ordered / treat_continuous / group_partial mentions), auto layout, zoom, fit view. Redrawn from
    the controller's model after every change (no second model).
  - `syntax_panel.py`: shows `syntax.emit(model)`; edits are applied explicitly (button / Ctrl+Return) through
    `syntax.edit`; a refusal shows id, reason, detail, line / column and alternative, keeps the typed text and the
    previous model; "Revert to model". Never executes anything.
  - `preflight_panel.py`: `engine.prepare` (no R): analysis N vs imported N with reasons, per-group counts, variables
    (treatment, missing), missing patterns, empty categories, duplicates, zero variance, covariance eigenvalue /
    non-PD, blockers and warnings with ids, reverse-scored mapping, sample-size-heuristic caveat.
  - `results.py`: results shell. Banner from `state.result_current` ("Current result" / "Previous results — model
    changed / data changed" with the reasons); header (model hash, estimator, N, case-row digest, convergence,
    warnings); a table widget per contract block. Hooks: `BLOCK_RENDERERS[name] = fn(payload, contract) -> list[Table]
    | html` (groups B/C/D; default compact view registered for `parameters`), `RESULT_SECTIONS.append(fn(contract,
    status) -> html | QWidget)` (res: publication diagrams / narrative). Export goes through `exporters.export`
    (export_guard refuses stale: `sem.state.stale`).
  - `page.py`: model-version bar (select, new, compare copy, rename, undo, redo, fit, cancel), builder / syntax tabs,
    diagram, preflight / results / compare tabs (compare: hashes, fit state, fit values of current fits only, unified
    syntax diff). `current` / `_ctx` follow the integration.ResultLinks pattern (the J result-link bar attaches).
- Tests: `tests/test_v170_gui_model.py` (27, no R), `tests/test_v170_gui_fit.py` (2, R).
- Offscreen screenshots (with `QT_QPA_FONTDIR`): E:\sx_v170_work\ev\gui\01_page_builder.png, 02_syntax_refused.png,
  03_results_current.png, 04_results_previous.png (generator gen_screens.py next to them). Checked: text, tables,
  banners and refusal messages legible at 1600x980; the parameter table needed per-block table widgets instead of
  HTML tables (fixed); diagram labels are small at "fit view" for wide models (zoom buttons).

## Tracker mapping (GUI side)
| Tracker row | Test ids | Reference | Tolerance | Result |
|---|---|---|---|---|
| A02 invalid syntax / cycles / ambiguous names / unsupported settings refuse safely | test_GUI_A02_syntax_refusal_keeps_previous_model[9 cases: free_form, parse_error, operator_not_allowed (threshold), nonrecursive, ambiguous_name, unknown_name, id_as_indicator, nominal_indicator (group column), latent_interaction]; test_GUI_A02_diagram_and_builder_refusals_keep_previous_model; test_GUI_A02_unsupported_settings_refused_or_not_offered; test_GUI_A02_ordinal_items_need_an_explicit_treatment | refusal ids of analysis/sem/refusals.py; previous model hash + undo depth unchanged | exact | pass |
| A03 round trip across views | test_GUI_A03_builder_to_model_syntax_and_diagram; test_GUI_A03_diagram_to_model; test_GUI_A03_syntax_to_model_builder_keeps_modifiers; test_GUI_A03_original_labels_preserved_and_unusual_names_escaped; test_GUI_A03_reverse_scored_mapping_shown; test_GUI_project_save_reopen_page_state | hand-written models parsed by the foundation; model_hash identity | exact | pass |
| A03 stale output cannot export as current | test_GUI_A03_stale_result_labelled_and_never_exported_as_current (stand-in engine output through the real completion path); test_GUI_A03_fit_current_export_then_stale_refused (real lavaan fit, real export); test_GUI_failed_fit_changes_nothing | state.py rules, exporters.export_guard (`sem.state.stale`) | exact | pass |
| (A interface) undo / compare copies / cancel / registration / preflight | test_GUI_undo_redo; test_GUI_compare_copy; test_GUI_cancelled_fit_records_nothing; test_GUI_mainwindow_registers_cfa_sem_page; test_GUI_preflight_panel_counts_groups_patterns (owner README: missing.csv listwise 1,080, 540 per group); test_GUI_preflight_blockers_listed; test_GUI_results_shell_renders_blocks_generically_and_hooks | owner fixture README; foundation preflight ids | exact | pass |

No app-vs-oracle numbers are claimed here: the GUI only displays the contract (estimates are verified by oracle / B).

## Tests run (Windows venv, R 4.6.2, QT offscreen)
- `t_gui m4`: test_v170_gui_model.py + test_v170_gui_fit.py: **28 passed** (after removing an in-test screenshot
  that had no font directory) — log E:\sx_tmp\7gui\gui_tests.log.
- Inherited (no edits): test_v160_infra2_gui_inventory, test_v160_infra_hooks, test_v160_ifix_registry, test_gui,
  test_v160_efa_gui, test_v160_integ2_entry, test_a6_gui, test_v160_integ2_teaching: **79 passed** — log
  E:\sx_tmp\7gui\inherited_final.log. test_a6_gui `every_page_fits` first failed at 1093x614 (page minimum width
  forced the window to 1152 px); fixed by wrapping the model bar / diagram tool row (FlowLayout) and a 300 px builder
  column, then passed.
- No successor edits to inherited tests.

## Open items
- Guided Assistant: the v1.6.0 rule set (`assistant_v160`, ruleset v160-1) is versioned; no SEM recommendation was
  added (would be a new rule-set version — integration's decision). The page is reachable from the sidebar / Go menu
  and `open_preconfigured("CFA / SEM", {})` (shows the page).
- No teaching route / "Learn about this" surface route for the page (`integration.SURFACE_ROUTES`): workstream res
  owns SEM teaching entries.
- Diagram node positions dragged by the user are kept per model version for the session only (not saved); layout
  is deterministic. Diagram does not edit modifiers (fixed values / labels): use the syntax view.
- Builder: the per-item treatment selector exists for factor indicators; a regression-only observed variable gets its
  treatment from its measure (ordinal / binary undeclared -> refused) or via syntax options; a selector for those is a
  small follow-up.
- EFA -> CFA copy (A01) is group B's; the controller's `apply(model, source)` is the entry point for it.
- Results: `RESULT_SECTIONS` / `BLOCK_RENDERERS` are the hooks for res and B/C/D; exports use the inherited
  exporters (no SEM-specific export format here).

## Owner questions
- None blocking. Confirm that ordinal / binary items should stay "not declared" (refused until the user picks ordered
  or explicit continuous) rather than default to "ordered".

## Review round 1 (independent review G, review170/G/REVIEW_G.md: HOLD on 51035ee7)
Numbering as in the integrator's request (review numbering in brackets where it differs). Red = the new tests run on
the pre-fix code (tracked changes stashed): 17 failed / 10 passed (the 10 are G-3 negatives / already-matching names),
log E:\sx_tmp\7gui\review1_red.log. Green: all pass (below).

| Finding | Fix | Tests (tests/test_v170_gui_review1.py) |
|---|---|---|
| G-1 (P2) fit of another version shown as current | `fit_finished` carries the fitted slot; the page shows a result only under its own version (status line notes "the fit of 'X' finished; shown when that version is selected"); `SemController.result_status` judges a shown result against the SELECTED version (a result bound to another version is "a result of the model version 'X'"); version combo / New / Compare copy / Rename disabled while a fit runs | test_R1_G1_fit_of_another_version_is_not_shown_as_current, test_R1_G1_version_switching_locked_while_a_fit_runs |
| G-2 (P2) ML->WLSMV silently changed FIML to listwise | the missing-data combo lists every treatment, the estimator's unsupported ones disabled; a current choice is KEPT with a note ("... not available with WLSMV: kept, Apply is refused; the analysis N may change") and Apply is refused by the foundation (`sem.options.unsupported` "WLSMV with missing = 'fiml'"; with ordered items `sem.options.ordinal_fiml`) | test_R1_G2_estimator_switch_never_changes_fiml_silently, test_R1_G2_ordered_with_fiml_gives_the_foundation_reason |
| G-3 (P2, foundation, authorized) ID detection | `binding._looks_like_id`: inherited pattern OR name / label tokens (split on separators and camelCase) containing `id` / `ids` / `identif*` (patient_id, subject_id, ID_number, subjectID); new `binding.sequential_id` (numeric, >= 10 rows, distinct consecutive integers) refuses with the new id `sem.model.sequential_id` unless the user confirms it via the new option `SemOptions.not_identifiers` (non-base field: omitted from the canonical JSON while empty, so every earlier model hash is unchanged; validated in `_check_options`; mapped by resolve_names; stripped on diagram delete). Builder: such columns show "check: distinct 1..n values (ID?)" and a "Confirm: not an ID" button | test_R1_G3_token_based_id_names[13 cases incl. negatives idea, valid, acid, ideal_score, video], test_R1_G3_id_label_and_names_refused_as_indicators, test_R1_G3_sequential_integer_column_needs_explicit_confirmation (Likert 1..5 and distinct non-consecutive negatives) |
| G-4 (P3) backtick column | `ineligible_reason` lists names with a backtick / control character as not usable; `SemBuilder.request_apply` routes a SemRefused raised while building the proposal to the typed refusal line; foundation `sem.syntax.bad_name` alternative corrected (back-quoting does not cover a backtick) | test_R1_G4_backtick_column_not_eligible_and_builder_refusal_typed |
| G-5 (P3) unapplied edits discarded | builder: unapplied draft (draft != model as loaded) is rebased onto a model changed in another view (`rebase_draft`: the user's additions / removals / treatments / options only; nothing the other view did is reverted) and labelled; a draft whose Apply was refused is discarded on the next other-view change with a note; opening another version discards with a note. Syntax: typed, unapplied text is kept and labelled (Apply replaces the model with it, Revert shows the model) | test_R1_G5_unapplied_builder_draft_kept_and_merged, test_R1_G5_unapplied_syntax_kept_after_other_view_edit, test_R1_G5_switching_version_discards_with_a_note |
| G-6 (P3) wrong stale reason | banner classified from the typed `compare_identity` reasons ("the model changed" / "the data ... changed"); unbound results get their concrete reasons; the fit records the data identity at request time and a fit whose data changed while it ran is never bound ("the data changed while the fit ran") whatever the worker read (made the probe g2 race deterministic) | test_R1_G6_data_change_during_fit_labelled_data_changed, test_R1_G6_fit_whose_data_changed_while_running_is_never_bound |
| G-7 (P3) diagram keyboard | nodes focusable (Tab), Space / Return toggles selection (selection order = direction), arrows move, Delete / Backspace deletes the selection; tool buttons have accessible names; the view re-fits on resize until the user zooms | test_R1_G7_diagram_keyboard_route |
| G-8 (P3) large-model labels at fit view | known limitation (documented): text scales with the view; zoom + re-fit on resize; a denser layout for > 4 factors is not done | — |
| G-9 [review G-8] builder column clipping | builder column 360 px; shorter button texts ("Add factor (selected rows)", "Assign rows to factor", "Remove", "Confirm: not an ID"); Use column "yes" / "no: <reason>" / "check: ..." | test_R1_G9_builder_buttons_fit_the_column; test_a6_gui every_page_fits (6 sizes) still passes |
| G-10 [review G-9/G-10] Reports marks; copy meta | `gui/pages/reports.py` (inherited page, small additive edit as requested): fitted SEM results are listed with "— current SEM fit" / "— PREVIOUS result (model or data changed; not exportable as current)", reloaded on show and on data changes; compare copy deep-copies the model meta (done in the controller; `SemSlot.copy` in state.py left unchanged) | test_R1_G10_reports_page_marks_sem_results_and_copy_meta_is_own |

Not changed: p-values below 1e-16 display as "0" in the compact table (exact value in the tooltip; inherited
formatter `fmt_cell`). Note: `engine.fit` reads the dataset object in the R thread; a data edit made during a fit can
race with that read — the GUI no longer binds such a fit (G-6), the engine itself is unchanged.

Runs after the fixes (Windows venv, R 4.6.2):
- test_v170_gui_model + test_v170_gui_fit + test_v170_gui_review1 + test_v170_sem_infra (foundation changed) +
  test_pb_iso (Reports page): **176 passed** — E:\sx_tmp\7gui\review1_green.log.
- Inherited GUI files (same 8 as before): **79 passed** — E:\sx_tmp\7gui\inherited_r1.log.
- Reviewer probes (copies with output paths redirected to E:\sx_tmp\7gui\probes, fixtures from this worktree; the
  review folder is untouched): probe_g1 74 PASS, 0 FINDING; probe_g2 14 PASS, 0 FINDING. Compared with the review
  results only finding lines changed (FINDING -> PASS), plus: the G-4 traceback (ERROR) is now a typed refusal, which
  the probe records as `[FAIL] unusual names via builder refused: sem.syntax.bad_name` (expected: the probe assumed
  acceptance), and the unicode-factor INFO line now runs (it followed the exception). The probe's own error
  (`missing_values` not editable) is unchanged.
- Successor edit to my own earlier test: test_GUI_A02_unsupported_settings_refused_or_not_offered now checks the
  offered (enabled) missing-data choices (`offered_missing()`), since an unavailable current choice is kept.
