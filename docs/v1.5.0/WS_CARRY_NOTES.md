# v1.5.0 workstream carry — notes (A07 F140-OD-01, A08 F140-AUD-T01, A09 F140-QUAL-01, A10 F140-QUAL-04)

Branch `v15/carry` (base `dev/v150` 0c911c2). Scratch / raw evidence: `E:\sx_v150_work\carry\` (red runs `red_out\`,
green and regression runs `green_out\`, `a08\reg\`, A09 harness and traces `a09\`, A10 probes and real-display runs
`a10\`). Red runs use `E:\sx_v150_work\carry\red.bat` (PYTHONPATH = `E:\sx_v15_base\src`, the exact v1.4.0 build tree
fa919a9; the first output line prints the imported package path and version 1.4.0).

| Item | Status | One line |
|---|---|---|
| A07 F140-OD-01 | implemented+tested | typed coefficient effects (OLS B, OR, cumulative OR, RRR, rate / mean ratio) describe each row from the fit's verified design columns; no label heuristics; read-time notice on stored v1.4 records; numbers / layout / schema unchanged |
| A08 F140-AUD-T01 | implemented+tested (2 small tooltip-only sites known open) | visible "Unavailable: reason [UI-…]" line, keyboard reachable, accessible, cleared on switch, ids declared once in the registry |
| A09 F140-QUAL-01 | root cause NOT established; silent-loss mechanisms fixed (red/green); needs owner disposition | evidence, negative controls, fuzzed / loaded loops; every requested Studio drawing now ends visibly; redraw log in the kit's timeout diagnostics |
| A10 F140-QUAL-04 | implemented+tested; one real-display re-run open | native dialogs driven from a separate UI Automation process; red (0xC0000005) on the real display with v1.4; green: N1 native suite 9/9 and probe on the real display, kit cases offscreen; the real-display B2 / B3 kit re-run is still to be executed (permission) |

## A07 — F140-OD-01: typed coefficient wording from verified design metadata

**Defect (v1.4.0, owner-approved residual P3).** Every per-coefficient typed effect carried the library's generic text
(`coef.ols`: "OLS coefficient B (change in the mean outcome per unit / vs the reference level, other terms fixed)";
the odds-ratio / cumulative-OR / RRR / rate-ratio texts likewise): spline / polynomial basis columns, transformed
columns, interaction columns, main effects that are conditional on an interaction, and the intercept were all described
as per-unit / vs-reference effects. The v1.4 interpretation and OD-02 notice also fell back to parsing displayed labels
(':' and call-shaped names) when no structure was stored.

**Design.**
- `analysis/model_terms.py` (existing single authority for term structure) — new `design_map(result)`: the column ->
  term / role map rebuilt from the design record R writes with the fit (prediction basis first, else plot-data design:
  `term_labels`, `term_vars`, `term_coding`, `variables`, `types`, `levels`, `contrasts`, `intercept`, `X_names`) by
  R's own `model.matrix` naming rule (columns grouped by term in term order; cartesian product of the components'
  columns, first component fastest; treatment-coded factor = non-reference levels, full coding = every level; numeric
  = one column; an expression = the columns R named after it). Accepted ONLY when the rebuilt names equal R's recorded
  design-column names exactly (this is the verified `assign`); otherwise None with the reason. Roles: intercept, linear
  (per unit), factor_contrast (level vs NAMED reference), factor_indicator, transformed (one-column expression: per unit
  of the transformed column), basis (column k of K of an expression / coded column), interaction; plus `conditional_on`
  (variables of higher-order terms containing the term). `coefficient_columns(result, labels)` aligns a coefficient
  block (rows in R's coefficient order; intercept row optional; counts, intercept rows and top-level component counts
  must agree). Display names come from the row's own label by inverting the alias renaming (`alias_display`), never by
  parsing. Unverifiable -> no claim. A plain variable vs an expression is decided by the stored `variables` list, not by
  the text.
- `core/effects.py` (effect library) — `TERM_EFFECTS` (the per-coefficient effect ids) and `term_wording(effect_id,
  info)`: the role-specific estimand / orientation / denominator / scale TEXTS; unverified -> "not stated (term
  structure not verified)" with the reason. `term_note()`: the F140-OD-01 read-time notice.
- `core/typed_adapters.py` — `_describe_terms()` applied to lm / lm_hierarchical (`_coefficients`), logistic / ordinal
  / multinomial (`_ratio_rows`, multinomial per comparison block) and the GLM ratio rows; never costs the record (any
  read error -> unverified wording).
- `core/typed_result.py` `verify_stored` — a stored record whose description of a coefficient differs and is
  contradicted by the verified role (basis, transformed, interaction, conditional, intercept, indicator) or cannot be
  verified gets a note quoting the stored text (effect `notes`, shown in the effect table, typed export, report). The
  stored record is never modified (bytes and in-memory copy unchanged).
- Only description fields change: they are typed-record METADATA (`_METADATA`), so facts, effect ids, numbers, the
  record layout and the schema (0.11, `B3.c23.typed` kit check) are unchanged; v1.4 reads v1.5 records and vice versa.
- `analysis/interpret.py` — `linear_summary` / OD-02 notice / `brief` use the verified map (basis exceptions,
  interaction note); without verified structure no per-unit / interaction claim is made ("could not be verified").
  Kit F1.man02 strings kept ("the exceptions are the coefficients of splines::ns(x, df = 2)", "not an effect per unit
  of the predictor").
- `analysis/reporting.py` — a basis-column row gets no interval-vs-null direction verdict in the report Interpretation;
  the Derivation section shows the F140-OD-01 notes.

**Example (b1_d10, y ~ g + splines::ns(x, df = 2)).** `splines::ns(x, df = 2)1`: "OLS coefficient B of
splines::ns(x, df = 2)1: design column 1 of 2 of splines::ns(x, df = 2) (a basis / coded column): not an effect per unit
of the original variable and not interpretable on its own; ..." orientation "none (a basis column has no per-unit
direction of its own)"; `g=b`: "difference in the mean outcome between level b and the reference level a of g";
two-way `slot` x `x`: main effect "conditional (simple) effect when x is 0", interaction "slot (level 10:00 vs the
reference level 09:00) by x (per unit)".

**Tests** `tests/test_v150_carry_a07.py` (8): `test_A07_od01_design_map_rebuilds_R_columns_and_refuses_what_it_cannot_reproduce`,
`test_A07_od01_roles_never_come_from_the_label_text` (adverse names `height(cm)`, `splines::ns` as a numeric display
name, ':' levels, a level `log(x)`), `test_A07_od01_unverified_structure_makes_no_per_unit_or_interaction_claim`,
`test_A07_od01_typed_spline_and_polynomial_rows_real_fit_numbers_unchanged` (typed estimates = table = fresh native R
`lm` rel 1e-12 — independent oracle), `test_A07_od01_typed_interactions_conditional_effects_and_reference_levels`
(lm, logistic, multinomial), `test_A07_od01_hierarchical_regression_without_design_states_unverified`,
`test_A07_od01_genuine_v140_records_get_a_read_time_notice_and_stay_unchanged`,
`test_A07_od01_report_gives_no_direction_verdict_for_basis_rows`.
Fixtures (committed before the implementation, 739c777): `tests/fixtures/v150/A07/` — GENUINE v1.4.0 projects built
with the exact v1.4.0 tree (`build_v140_fixture.py`, PROVENANCE.txt with SHA-256).
- Red (v1.4.0): `red.bat a07 tests\test_v150_carry_a07.py` -> **8 failed** (`red_out\a07_red_v140.txt`): generic
  text on basis / interaction / conditional rows, no notice, report direction verdict on basis rows; the design-map test
  fails because the API is new.
- Green: `t_carry.bat a07g tests\test_v150_carry_a07.py` -> **8 passed** (`green_out\a07_green.txt`).
- Regression (one batch at a time, `green_out\a07_reg1..5.txt`, `a07_kitf1.txt`): test_w1_06_effects, test_w1_02_stats,
  test_w1_02_typed_more, test_alpha3_audit18 (layout fingerprints unchanged), test_alpha3_audit16, test_w1_01_contracts,
  test_w1_08_reporting, test_w1_registry: 162 passed, 6 declared skips; test_a6_int, test_b3_c23, test_w1_02_ttests,
  test_w1_03_typed, test_w1_07_assessment, test_b2_hist, test_b2_hist_partial, test_f140_faud: 220 passed (+1 fixed, see
  below); test_a5_integrity, test_a5_teach, test_a6_tch_report, test_alpha3_ata_x14_fixes, test_alpha3_audit1/10/11/12:
  279 passed after a fix (survey results store `inputs.variables` as a list -> `model_terms.result_aliases`);
  test_a7_teach, test_alpha3_audit13/14/15/22, test_b2_fix, test_b2_stat, test_b2_stat_multinom: 589 passed;
  test_research_tools, test_v13, test_b3_d03, test_w1_08_key_facts, test_v133, test_teaching: 141 passed;
  test_f140_interp + test_f140_od02: 25 passed; test_f140_kit (runs kit case F1 from source incl. F1.man02): 11 passed.
- **Existing tests changed (requirement changes the behaviour):** `tests/test_f140_interp.py` (hand-made design records
  now carry what R writes: X_names, variables, types, levels, coding, contrasts; the two "fallback_labels" cases now
  expect NO interaction / basis claim from labels), `tests/test_f140_od02.py` (labels alone give no notice; the same
  labels with R's stored terms are flagged), `tests/test_f140_faud.py` (the spline positive control carries the full R
  design record). These asserted the label heuristic A07 removes.

**Sibling paths audited.** Ratio effects of logistic / ordinal / multinomial / Poisson / NB2 / quasi-Poisson / Gamma
(fixed, same mechanism). `lm_robust` and `likert_sensitivity` emit no per-coefficient typed effects (nothing to fix).
`lm_hierarchical` stores no design record -> "not verified" wording (honest; recording the design for it would change
an inherited builder — proposed for a later release). Teaching code (`analysis/teaching.py` interaction-coefficient
notes are interaction-specific and correct), `coef.conditional_slope` (already conditional), `coef.std_beta` (its own
limitation text) unchanged. Mixed models / GEE / survey have no typed adapters (interpretation uses R's fitted term
labels).

**Known limits.** The number of columns of a basis expression is taken from R's recorded design-column names (a fact
R wrote), so an edited record that drops a whole basis column consistently from the names is only caught by the
coefficient-count alignment. Records whose stored design is missing or not reproducible get the "not verified" text.

**Matrix rows.** 07 A07: tests above; evidence red/green raw files; disposition implemented+tested (G1/G2). Proposed kit
checks: `F150.a07.basis_wording` (b1_d10 spline lm typed record: basis rows orientation "none (a basis column has no
per-unit direction of its own)", factor rows name reference level `a`); `F150.a07.historical_notice` (the genuine v1.4.0
fixture `v140_a07_d10.sxp`: notice on both basis rows, stored record bytes unchanged).

## A08 — visible refusal reasons with stable ids (defect F140-AUD-T01)

Traceability: 07 row A08 "Disabled control visible reason and stable ID across affected pages"; negative "Switch
result/project clears reason; keyboard no stale action". Spec 01 §3 F140-AUD-T01.

Status: implemented+tested (one Studio residual, see Open).

#### Design

- **One authority for the ids**: `core/registry.py` (appended at the END only): `UI_REFUSALS: Mapping[str, str]`
  (id -> what is refused) and `ui_refusal(ref_id)` (RegistryError for an undeclared id). Prefix `UI-<AREA>-<WHAT>`.
  Existing ids are untouched / reused where they exist: Studio prediction refusals keep `PRED-*` (pred_note,
  B3-MAN-03), AMD validation deferrals keep `amd.validation.*` (feas line, 42A-02); plots refusals on the builder and
  the mixed page share `UI-RESULT-PLOTS` (same capability: standard plots from stored plot data).
  Declared ids: UI-RESULT-EMPTY, UI-RESULT-TABLES, UI-RESULT-PLOTS, UI-RESULT-COMPARE, UI-CODE-VIEW, UI-CODE-BUNDLE,
  UI-CODE-BUNDLE-VIEW, UI-MIXED-COMPARE, UI-STUDIO-ROUTE, UI-STUDIO-SNAPSHOT, UI-STUDIO-NO-PROJECT, UI-SCREEN-SEND,
  UI-VAL-TARGET, UI-DISC-STRUCTURE, UI-DISC-WORKFLOW-B, UI-VIEW-OPTIONS, UI-R-START.
  A test scans `gui/**/*.py`: every `"UI-..."` literal is declared, every declared id is used (no ad-hoc / orphan ids).
- **One helper widget**: new `gui/widgets/refusal_note.py`:
  - `refusal_text(ref_id, reason, lead="Unavailable")` -> `"Unavailable: <reason> [<ID>]"` (validates the id against
    the registry). Wording follows the accepted B3-MAN-03 pattern ("...: <reason> [<ID>]"), so existing tests reading
    `startswith("Plots: ...")` / `startswith("Not available: ...")` keep passing.
  - `RefusalNote(QLabel)`: placed next to / under the refused control(s); entries keyed per control
    (`refuse(ref_id, reason, control, prefix=...)`, `allow(control, description=...)`, `reset()`); identical
    (reason, id) entries are stated once, otherwise one line per entry. Plain text, word wrap, text selectable by mouse
    and keyboard, `Qt.StrongFocus` (a Tab stop), accessible name "<subject>: why unavailable", accessible description =
    the shown text; hides itself when empty (never a stray top-level before it is laid out). On `refuse` the control
    gets an accessible name (button text when it had none) and the refusal line as accessible description; `allow` /
    `reset` restore the previous description (or the one given). Tooltips are NOT changed by the helper (kit/tests
    read several of them).
  - `place_below(control, note)`: inserts the note after the layout row holding the control (used by the Studio so the
    hunk stays inside `_update_actions` + one helper).
- `ResultActions` (Analysis Builder) now uses a `RefusalNote` as its `reasons` line; `set_state(key, enabled, reason,
  ref_id)` requires reason AND id when disabled (ValueError otherwise, the existing "never a silent grey button" test
  still passes). Line format unchanged apart from the appended `[ID]`.
- Clearing: every page resets its note on the same events that reset the control: project switch (real
  `project_changed` -> `_clear_output` / `_new_project` / `_reload` / `_invalidate`), new result (`_done`), selection /
  view change (`_mode_changed`, combo signals, `_study_changed`, `_fill_structures`), `set_run(None)`, control enabled
  again. Empty states ("fit a model first", "nothing drawn", "import a dataset first") are not refusals and show no line
  (except the Analysis Builder, which already showed "no result yet" visibly in v1.4 and now adds `[UI-RESULT-EMPTY]`).
- Keyboard: disabled QPushButtons/QActions cannot be activated (click, Space, mnemonic, QAction shortcut); the one
  shortcut that bypassed a disabled button was fixed: Analysis Builder Ctrl+Shift+C (`_copy_tables`) copied the tables
  of a result whose Copy action was disabled -> now guarded by `copy_btn.isEnabled()` (other builder shortcut handlers
  and the Studio Ctrl+Shift+E / Ctrl+Shift+S were already guarded).

#### Sites (before -> after)

| Page / widget | Control | Condition | ID | Before (v1.4.0) | After |
|---|---|---|---|---|---|
| Analysis Builder `ResultActions` | Copy tables, Tables… | result has no tables | UI-RESULT-TABLES | visible reasons line, no id, not focusable | same line + `[ID]`, focusable, a11y name/desc on buttons and line |
| Analysis Builder | Plots… | no stored plot data | UI-RESULT-PLOTS | as above | as above |
| Analysis Builder | Compare approaches… | not completed / registry refusal / already a comparison | UI-RESULT-COMPARE | as above | as above |
| Analysis Builder | all actions | no result yet (empty state) | UI-RESULT-EMPTY | as above | as above |
| Analysis Builder | Ctrl+Shift+C shortcut | Copy disabled | — | copied anyway (keyboard stale action) | refused (guard) |
| EDA `CodeDialog` | Save reproducibility bundle… | `code_refusal(kind)` (registry / comparison) | UI-CODE-BUNDLE | tooltip only | visible line under the button box |
| EDA `CodeDialog` | Save reproducibility bundle… | view other than Exact / Visualization | UI-CODE-BUNDLE-VIEW | disabled, NO reason anywhere | visible line |
| EDA `CodeDialog` | Copy, Save as .R… | selected view does not apply | UI-CODE-VIEW | `view_note` "Not available: <why>" visible, no id, not focusable | `view_note` is a RefusalNote: "Not available: <why> [UI-CODE-VIEW]" (prefix kept), focusable, a11y |
| Mixed `_sync_approaches` | Approaches: mixed vs GEE… | refusal / plan check / not a single fitted model / fit did not complete | UI-MIXED-COMPARE | tooltip only | visible line under the Compare row; reset on `_new_project` |
| Mixed `_done` | Plots… | no stored plot data | UI-RESULT-PLOTS | tooltip only | visible line (same note) |
| Survey `_done` / `_clear_output` | Open in Visualization Studio | no Studio route (`viz.tables.unavailable_reason`) | UI-STUDIO-ROUTE | tooltip only; tooltip stale after a switch | visible line; `_clear_output` resets note AND tooltip (STUDIO_TIP constant, same text as v1.4) |
| Validation page `_done` / `_clear_output` | Open in Visualization Studio | same | UI-STUDIO-ROUTE | same | same |
| Screening `show_result` / `_clear_output` | Send selected to AMD | `S.validate_record` problems; result without screened predictors | UI-SCREEN-SEND | tooltip only (second case: no reason); tooltip stale after a switch | visible line; `_clear_output` resets note and tooltip (SEND_TIP, same text) |
| `ValidationPanel.set_run` | Prediction target items | `V.allowed_targets(run)` refusals | UI-VAL-TARGET | disabled items with item tooltips; `set_run(None)` kept previous run's disabled items | visible line under "Prediction target" listing every refused target + reason; `set_run(None)` re-enables items, clears tooltips and line |
| `ValidationPanel.refresh` | Run validation / Preview split | feasibility problems (incl. `[amd.validation.*]`) | (existing ids) | reasons already visible in `feas` line (not focusable) | `feas` keyboard focusable + named; buttons get "Unavailable: <problems>" as a11y description (cleared on every refresh) |
| Discovery `_fill_structures` | Structure (A) / Structures (B) | higher-level cluster: non-Gaussian-RE structures (mmrm_*, gee_*, glmer_*, clmm_*) dropped | UI-DISC-STRUCTURE | dropped silently | visible line under "Structures (workflow B)" naming every dropped structure; cleared when the cluster is removed / family changes |
| Discovery `_study_changed` | Search strategy, main-effects models, min candidate predictors, interaction order | workflow B (fixed part locked) | UI-DISC-WORKFLOW-B | status tip (min_pred) only | visible line at the top of "Search settings"; status tip kept; cleared for workflow A / independent study |
| Studio `_update_actions` | Export…, Save plot to project | `snapshot_problem(deep=False)` (drawn plot out of date) | UI-STUDIO-SNAPSHOT | disabled, no reason | visible line under the button row (created by `_actions_note()` + `place_below`) |
| Studio `_update_actions` | Save plot to project | drawing on screen but no project | UI-STUDIO-NO-PROJECT | disabled, no reason | visible line |
| Main window `_sync_view_actions_now` | Options toggle (View menu / corner button) | page without list / options pane | UI-VIEW-OPTIONS | QAction tooltip only | visible line in the menu-bar corner next to the toggle buttons; QAction tooltip unchanged |
| Main window `_warm_up_r` | R status (status bar) | R start failure | UI-R-START | "R not available — see Settings", reason in tooltip only | "R not available: <first line> [UI-R-START] — see Settings"; full message in tooltip + a11y description; label named, Tab focus, keyboard selectable; ok() clears tooltip/description |

#### Audit of the other pages / widgets (same class: disabled with reason only in a tooltip / status tip / nowhere)

| Site | Disposition |
|---|---|
| analysis_builder `_sync_drafts` (Save / Load draft: "import a dataset first", "choose an analysis first", "no saved draft") | not a refusal (empty state); tooltip "Unavailable: …" kept; `draft_note` visible |
| analysis_builder Run / Cancel | busy state |
| comparison `compare_btn` / `code_btn` | busy / no result yet (empty state) |
| dataset_explorer `f_ref` (reference level only for categorical) | not a refusal (option applies to categorical variables only) |
| measurement_review accept / restore / order buttons | not a refusal (state-dependent actions; button texts say what each keeps / restores) |
| research_design `sides` (omnibus F / chi-square) | not a refusal (option not applicable; tooltip explains) ; code / copy: no result yet |
| reports, simple, assistant, r_console (run / stop) | busy / none found |
| teaching `code_btn` / `save_btn` (no plots) | empty state |
| **teaching flexplot backend item** (`_backend_changed`.checked: item disabled + item tooltip after a one-time QMessageBox) | **open (not changed)**: same class after the message box is dismissed; teaching.py belongs to the teaching workstream (merge risk). Proposed fix: a `RefusalNote` under the backend combo, `refuse("UI-TEACH-BACKEND", "flexplot is not installed …", self.backend)` (add the id to `UI_REFUSALS`) |
| **studio `fav_btn`** (`_fill_saved`: "recent plots cannot be favourites") | **open (not changed)**: studio.py is restricted to `_update_actions` for A08 (A09 edits studio.py). Proposed: a `RefusalNote` next to `fav_btn`, id `UI-STUDIO-FAVOURITE` |
| studio engine items (`_update_engine_state`) | already visible (`engine_note` lists each renderer's reason) |
| studio pred_note / PRED-* (B3-MAN-03) | already visible with ids (v1.4.0) |
| studio export disabled after a layer/payload mismatch (`_rendered`) | already visible (status: "A drawn layer does not match the plot data (see Audit); export is refused.") |
| discovery `_strategy_changed` (cov_mode / all2 only for the focal strategy, include_main not for "main") | not a refusal (option dependencies; row labels name the strategy) |
| discovery resume / restart | already visible (`resume_reason` label) |
| mixed option widgets (`_update_engine`, `_update_centre`, cluster random intercept) | not a refusal (option dependencies of the chosen family / estimator / time form) |
| widgets/compare_view Run (fewer than two approaches) | already visible (`note`: "Choose at least two approaches."); input requirement, not a refusal |
| widgets/treatment_panel ineligible predictors (disabled items) | already visible (short reason in the item text via `deco`, full reason in tooltip, count line) |
| widgets/plot_view, report_view, plot_preview, variable_selector, terms_editor (undo), find_bar, searchable, layout | none / empty state |
| models.py ToolTipRole | data tooltips, not refusals |

#### Files changed (functions touched — merge risk)

- `src/statexplore/core/registry.py`: APPEND at end only (`UI_REFUSALS`, `ui_refusal`).
- NEW `src/statexplore/gui/widgets/refusal_note.py`.
- `gui/widgets/result_actions.py`: `ResultActions.__init__` (reasons label), `set_state` (new `ref_id` arg), removed
  `_sync_reasons` (logic moved to RefusalNote).
- `gui/pages/analysis_builder.py`: `_update_actions` (ids), `_copy_tables` (isEnabled guard).
- `gui/pages/eda.py`: `CodeDialog.__init__` (view_note / bundle_note), `CodeDialog._mode_changed`.
- `gui/pages/mixed.py`: `__init__` (refusal_note after the Compare row), `_new_project`, `_sync_approaches`, `_done`.
- `gui/pages/survey.py`, `gui/pages/validation.py`: class constant `STUDIO_TIP`, `__init__` (studio_note), `_clear_output`,
  `_done`.
- `gui/pages/screening.py`: class constant `SEND_TIP`, `__init__` (send_note), `_clear_output`, `show_result`.
- `gui/widgets/validation_panel.py`: `__init__` (target_note row, feas focus/name), `set_run` (target loop also for None),
  `refresh` (button a11y descriptions).
- `gui/pages/discovery.py`: search-settings form block in `__init__` (wfb_note row 0), `_build_study_box` (struct_note
  row), `_fill_structures`, `_study_changed`.
- `gui/pages/studio.py`: `_update_actions` + new `_actions_note` ONLY.
- `gui/main_window.py`: `__init__` (r_label name/focus), `_build_view_menu` (options_note in the corner widget),
  `_sync_view_actions_now`, `_warm_up_r`.
- NEW `tests/test_v150_carry_a08.py`.

Kit / ATA: grepped `src/statexplore/acceptance/` and `qa/ata_adapter/reference/contracts/`: no check reads any tooltip /
text changed here. Kit F1 `_studio_state` collects visible `[PRED-…]` ids: the new Studio line uses `UI-*` ids only, so
`visible_ids` is unchanged. Kit a7/b1 wait on / click Studio `save_btn` (enabled semantics unchanged). ATA
`gui_worker.py` clicks the builder `copy_btn` on results with tables (unchanged). All tooltips kept byte-identical
(survey/validation STUDIO_TIP and screening SEND_TIP are the v1.4 texts moved into constants).

#### Tests (`tests/test_v150_carry_a08.py`, all real widgets on a shown top-level, offscreen)

- `test_A08_ids_are_declared_once_in_the_registry_and_used_from_there`
- `test_A08_builder_result_actions_show_ids_and_keyboard_runs_no_refused_action` (real run button + deferred completion
  of a FAILED result without tables; Ctrl+Shift+C / Ctrl+T inert; real project switch)
- `test_A08_code_dialog_bundle_and_view_refusals_are_visible_with_ids` (comparison result -> UI-CODE-BUNDLE; view
  combo -> UI-CODE-BUNDLE-VIEW, UI-CODE-VIEW; back to Exact clears)
- `test_A08_mixed_plots_and_approach_refusals_visible_and_cleared_on_switch` (show_in_mixed request + completion;
  disabled clicks queue nothing; real switch clears)
- `test_A08_studio_route_refusal_visible_and_cleared_after_switch[survey]`, `[validation]` (real Run / Cross-validate
  buttons, completion without a route, click/Space inert, real switch clears note and tooltip)
- `test_A08_survey_real_result_with_a_route_shows_no_refusal` (R; positive control: real survey mean)
- `test_A08_screening_send_refusal_visible_and_cleared` (R; real screening record, an inconsistent copy (counts),
  then the consistent one, then a real switch)
- `test_A08_discovery_clustered_structures_and_workflow_b_refusals` (cluster combo -> every dropped structure named;
  workflow B; switches)
- `test_A08_validation_panel_refused_targets_visible_and_cleared_by_set_run_none` (the pinned alpha.7 project
  `tests/fixtures/pb_val/a7_workflow_b_mmrm_validation.sxp` opened with `Project.open`; keyboard Down never lands on a
  refused target; switch to a project without searches = `set_run(None)`)
- `test_A08_studio_export_save_snapshot_refusal_visible_keyboard_inert_and_cleared` (R; real Generate, interval level
  changed -> stale; Ctrl+Shift+E / Ctrl+Shift+S and clicks inert; drawn settings again -> cleared; real switch)
- `test_A08_main_window_options_toggle_and_r_start_failure_are_visible` (MainWindow with a failing R start; Dashboard
  page; Ctrl+Shift+O and the corner button inert; Analysis Builder clears)

Each refusal assertion (`_assert_refusal`): label `isVisible()` on the shown window, text contains `[ID]` and the human
reason (>= 15 chars), label accessible name + description, every refused control disabled with accessible name and
`[ID]` in its accessible description, label is a Tab stop in the window's focus chain, and a real Tab key press from
the preceding tab stop moves the keyboard focus onto it.

#### Red / green

- Red (exact v1.4.0 source, PYTHONPATH=E:\sx_v15_base\src; header line "RED RUN statexplore from
  E:\sx_v15_base\src\statexplore\__init__.py 1.4.0"):
  `cmd.exe /c 'E:\sx_v150_work\carry\red.bat a08 tests\test_v150_carry_a08.py'` -> **11 failed, 1 passed**; raw
  `E:\sx_v150_work\carry\red_out\a08_red_v140.txt`. Every failure is the defect ("no visible text states [<ID>]", the
  silently dropped structures, `UI_REFUSALS` missing, R start reason not visible); the passing test is the positive
  control (real survey result with a route).
- Green: `cmd.exe /c 'E:\sx_v150_work\t_carry.bat a08g6 tests\test_v150_carry_a08.py'` -> **12 passed**; raw
  `E:\sx_v150_work\carry\green_out\a08_green.txt`.

#### Regression runs

Existing test files covering the changed modules, one file at a time (raw outputs `E:\sx_v150_work\carry\a08\reg\`, list `files.txt` / `files2.txt`): 54 files, 1464 passed, 0 failed (1 declared skip in test_v132_gui.py, unrelated: present on v1.4).

```
test_a4_assistant.py: 78 passed in 2.22s
test_a4_predictor_order.py: 12 passed in 1.44s
test_a4_screening.py: 28 passed in 4.37s
test_a4_viz.py: 27 passed in 22.95s
test_a5_integrity.py: 41 passed in 12.79s
test_a5_screen.py: 57 passed, 2 warnings in 46.10s
test_a5_viz.py: 28 passed in 45.74s
test_a6_gui.py: 22 passed in 33.57s
test_a6_int.py: 45 passed in 10.74s
test_a6_tch_mixed.py: 6 passed in 6.44s
test_a7_acceptance.py: 9 passed, 1 warning in 32.88s
test_a7_studio.py: 26 passed in 21.33s
test_acceptance_workflow.py: 1 passed in 279.62s (0:04:39)
test_alpha3_ata_x14_fixes.py: 51 passed in 23.64s
test_alpha3_audit1.py: 28 passed in 8.39s
test_alpha3_audit11.py: 15 passed in 33.09s
test_alpha3_audit13.py: 34 passed in 10.60s
test_alpha3_audit14.py: 19 passed in 13.55s
test_alpha3_audit2_3.py: 71 passed, 1 warning in 13.02s
test_alpha3_audit9.py: 18 passed in 8.51s
test_b2_fix.py: 39 passed in 35.56s
test_b2_hist.py: 80 passed in 10.95s
test_b2_hist_partial.py: 16 passed in 2.15s
test_b2_iso.py: 8 passed in 7.68s
test_b2_iso_audit.py: 15 passed in 12.39s
test_b2_iso_coding.py: 13 passed in 12.71s
test_b2_iso_discovery.py: 8 passed in 6.30s
test_b2_iso_import.py: 27 passed in 24.80s
test_b2_iso_validation.py: 8 passed in 10.64s
test_b2_val.py: 27 passed in 83.55s (0:01:23)
test_b3_fxa.py: 7 passed, 1 warning in 18.19s
test_b3_fxc.py: 7 passed in 27.49s
test_b3_iso.py: 15 passed in 17.50s
test_b3_kit.py: 10 passed in 47.06s
test_f140_audit.py: 4 passed in 0.28s
test_f140_interp.py: 19 passed in 12.40s
test_f140_iso_gui.py: 1 passed in 6.40s
test_f140_studio.py: 5 passed in 37.02s
test_f140_val.py: 25 passed in 114.76s (0:01:54)
test_gui.py: 8 passed in 15.99s
test_gui_v11.py: 8 passed in 169.63s (0:02:49)
test_pb_iso.py: 34 passed in 17.18s
test_pb_teach.py: 64 passed in 14.32s
test_pb_val.py: 23 passed, 5 warnings in 62.78s (0:01:02)
test_v12_gui.py: 5 passed in 27.00s
test_v12_results_table.py: 16 passed in 0.54s
test_v13.py: 30 passed, 5 warnings in 46.31s
test_v131.py: 28 passed in 99.58s (0:01:39)
test_v132_gui.py: 6 passed, 1 skipped in 8.39s
test_v133.py: 63 passed in 145.88s (0:02:25)
test_v133_gui.py: 5 passed in 8.70s
test_v134_gui.py: 10 passed in 27.95s
test_v135.py: 210 passed in 123.74s (0:02:03)
test_v136_gui.py: 4 passed in 7.35s
```

#### Proposed kit / ATA checks (do not change the kit contract id)

- `F150.a08.route_visible` (GUI case, offscreen, shown Survey page): run a real survey mean (route -> no visible
  `[UI-STUDIO-ROUTE]`), then a validation stability result (kind `discovery_stability`) on the Validation page: assert a
  visible QLabel contains `[UI-STUDIO-ROUTE]` and "selection frequencies", `studio_btn.isEnabled() is False`; after
  `state.set_project(other)` no visible `[UI-STUDIO-ROUTE]` and `studio_btn.toolTip()` has no "No Studio route".
- `F150.a08.val_targets` (pinned fixture a7_workflow_b_mmrm_validation.sxp): visible `[UI-VAL-TARGET]` naming every
  disabled target item; after opening a project without searches: no `[UI-VAL-TARGET]` and every target item enabled.
- `F150.a08.studio_snapshot`: draw, change the interval level: visible `[UI-STUDIO-SNAPSHOT]`, Ctrl+Shift+E opens no
  export dialog; Generate again: none visible.
- `F150.a08.ids_declared`: every `[UI-…]` id seen in any visible label during the run is a key of
  `registry.UI_REFUSALS`.
- ATA: no change proposed (no contract reads these surfaces).

#### Open issues

1. (Resolved in the A09 commit) Studio `_show_error` now calls `_update_actions()`, so a UI-STUDIO-SNAPSHOT line from
   before a failed Generate is reset (buttons stay disabled).
2. Studio `fav_btn` ("recent plots cannot be favourites") and the Teaching Studio flexplot backend item remain
   tooltip-only (see audit table; proposed ids UI-STUDIO-FAVOURITE / UI-TEACH-BACKEND) — restricted / other-workstream
   files.
3. Wording choice: "Unavailable: <reason> [<ID>]" (id last, like B3-MAN-03) rather than "Unavailable [<ID>]: …", to keep
   v1.4 tests that read the beginning of these texts unchanged.

## A09 — F140-QUAL-01: intermittent A7 reopen timeout

**Preserved original evidence (read-only, not modified).** `E:\sx_v140f_work\logs\kit_frozen3.txt` and
`E:\sx_v140f_work\kitx3\StatExplore-1.4.0-Acceptance-Kit\results\StatExplore_v1.4.0_Acceptance_Results_20261211_014357_371.zip`
(5c08d39, exe 97ce4959…): `run.log` lines 266-281 — A7 start 01:51:42, favourite PASS 01:51:46, the pre-reopen save at
01:51:47.04 (backup file name), TimeoutError "timed out waiting for the saved plot a7 fit line" at 01:56:47 (exactly the
unchanged 300 s threshold), the dependent A7.d8.metadata_prompt failed with the same exception; every later step of the
run passed. No state was recorded (that run predates the FAUD-12 diagnostic). Copies of the failed run's own saved
project / profile for replay: `E:\sx_v150_work\carry\a09\orig\` (SHA-256 a7_studio.sxp dd1be3ed…, settings.ini
652bb055…). The kit threshold (300 s) is unchanged; no kit check semantics changed.

**Instrumentation (diagnostic harness, app unchanged).** `E:\sx_v150_work\carry\a09\diag_a7.py` runs kit case A7 from a
source tree with monkeypatched tracing (JSON lines, `a09\traces\*.jsonl`) of: AppState worker scheduling (every
submit / job start / job end / callback, with the AppState it belongs to), project switches and metadata changes
(project / data generation), the Studio redraw path (generate, renderer-versions reply, render request / reply, stale
drops, failures, invalidations: page generation, `available`, status), and the kit's waits. Options: `A9_FUZZ=<seed>`
random delays of 0-1.5 s of every R job (worker thread) and of every completion callback (main thread) — deterministic
per seed; `A9_INJECT=metadata|project_same` a project / data change injected exactly while the reopened window's
renderer-version request is in flight; `A9_WAIT` caps the wait in the DIAGNOSTIC run only.

**Runs (bounded; all offscreen from source; raw traces kept).**
| Run | Tree | Condition | Result |
|---|---|---|---|
| b0 | v1.4.0 | baseline, instrumented | PASS; reopen redraw 1.6 s (trace shows versions -> render -> drawn) |
| fz_1..12 | v1.4.0 | scheduling fuzz seeds 1-12 | 12/12 PASS, 0 timeouts (`traces\fz_summary.txt`) |
| inj_meta | v1.4.0 | metadata change injected during the reopen's versions request (negative control) | TIMEOUT reproduced deterministically: reply dropped as stale, status '' (blank), generation 2, nothing drawn - the silent lost wake-up |
| replay x3 | v1.4.0 | the FAILED run's own saved project, reopened in a new window, both saved plots opened with the keyboard | 3/3 drawn with the saved payload ids (fit line 2.0 s): not content-deterministic |
| ld2_1..10 | v1.5 carry | scheduling fuzz while a CPU burner (6 spinning processes) and other agents' test runs load the machine | 10/10 PASS, 0 timeouts, each A7 run 26-31 s (`traces\ld2_summary.txt`; burner `burn.py 420 6` 03:24-03:31, runs 03:26-03:31; other agents' pytest runs also active) |
v1.4.0's own investigation (kept): 12 A7-only + 2 full kits on 5c08d39, 20/20 loaded on 3c463cc, full kits / Q1 / Q2 /
10 consecutive A7 runs on fa919a9 — once in about 75 A7 executions.

**What is established.** (1) Inside the kit flow nothing in the application emits a project / metadata change after the
reopen (all `notify_metadata_changed` / `set_project` callers were audited: user actions, imports, the R console, the
Mixed page dialog; the 300 ms R warm-up and the 1 s recovery announcement change neither generation). (2) The redraw of
a reopened window needs two R round trips (renderer versions, then render) whose replies are bound to the request's
generation / project context; a stale reply was dropped SILENTLY: blank status (versions) or "Drawing…" for ever
(render, when no previous plot existed), and an exception in a reply handler (e.g. while checking / showing the drawn
files) escaped the Qt slot and also left "Drawing…". Each of these produces exactly the observed symptom (application
responsive, nothing drawn, later steps fine). (3) An R start / versions / render FAILURE is shown ("Not drawn: …") but
also produces the same kit timeout (the kit waits for a drawing); the original run recorded no status, so these cannot
be told apart for that run.

**Root cause: NOT established.** "No recurrence" is not claimed as proof. Ranked hypotheses: (a) a stale reply dropped
after a project / data change during the reopen (demonstrated mechanism; no trigger found in the kit flow); (b) an R
worker start / reply that failed or exceeded its timeouts under load (60 s start + 120 s request < 300 s, so it would
show "Not drawn: …" — not recorded in 5c08d39); (c) an exception in a reply handler (now caught and shown); (d) a kit
harness keyboard / activation race (the Return key reached the list but did not activate the item) — not observed in
any trace.

**Fix (red / green).** `gui/pages/studio.py`: every requested drawing now ends in exactly one visible state — drawn;
refused / failed with "Not drawn: <reason>"; or, when a project / data change made the newest request stale, "The
drawing you asked for was not made: <the change> while R was preparing it … press Generate" (`DROPPED_STATUS`; a newer
request is NOT reported as dropped). Reply handlers (`_got_versions`, `_rendered`) catch errors and show them;
`_show_error` resets the A08 action line. The page keeps `redraw_log` (bounded, last 60 pipeline events) and kit case A7
adds its last 12 entries to the timeout's state diagnostic (`cases_a7.py`, diagnostics only; threshold and checks
unchanged), so a recurrence is attributable to (a)-(d).
Tests `tests/test_v150_carry_a09.py` (real StudioPage / MainWindow, real R):
`test_A09_versions_reply_after_a_data_change_is_answered_visibly`, `test_A09_render_reply_after_a_data_change_is_answered_visibly`,
`test_A09_an_error_in_the_render_reply_is_shown_not_left_drawing`, `test_A09_repeated_reopen_draw_save_and_cleanup`
(5 reopen / draw / save / close cycles: identical payload id, < 60 s each, R worker stopped, preview folder removed).
- Red (v1.4.0): `red.bat a09 tests\test_v150_carry_a09.py` -> **4 failed** (`red_out\a09_red_v140.txt`): status '' ;
  'Drawing…' left; the injected exception escaped the slot; the loop test fails only on the new `redraw_log` attribute
  (its drawing / cleanup part is a positive control).
- Green: `t_carry.bat a09g tests\test_v150_carry_a09.py` -> **4 passed** (`green_out\a09_green.txt`).

**Recommended disposition (owner decision needed).** Close F140-QUAL-01 as "silent-loss mechanisms corrected, root cause
of the single 5c08d39 occurrence not established", keep it as a residual P4 monitoring item for the v1.5 frozen kit /
Q1 / Q2 runs (any A7 timeout now records the redraw log and status; a recurrence is to be investigated with it), threshold
unchanged. Alternative: keep the P3 open until N further frozen A7 runs (e.g. 50) under load show no timeout — this
measures recurrence only, not cause.

## A10 — F140-QUAL-04: native Windows file dialogs in the acceptance kit

**Root cause.** On a real Windows display Qt's static file dialogs show the native common item dialog (COMDLG32
IFileDialog) behind a hidden QFileDialog. The kit's scripted steps (`cases_b2._accept_folder`, `cases_b3._accept_dir`
/ `_accept_name`, and the `_Script._abort` / `_Watch` rejects) called `setDirectory / selectFile / accept()` from a
QTimer running INSIDE that dialog's native modal loop, tearing the native dialog down under its own message loop:
0xC0000005 in COMDLG32.dll. Offscreen Qt uses its widget dialog, where the same calls are fine (345/345).

**Red on the real display (v1.4.0 source).** `E:\sx_v150_work\carry\a10\kitreal.bat red_b3 base B3`
(QT_QPA_PLATFORM=windows, PYTHONPATH = v1.4.0 tree, kit fixtures of the v1.4.0 kit): the process ended with exit code
-1073741819 = 0xC0000005 at the first bundle-folder dialog, after 23:27:53 B3.val.* checks
(`E:\sx_v150_work\carry\a10\kitreal_red_b3.txt`). v1.4.0's own records: 3 of 3 real-display runs crashed (Windows
Application log event 1000, COMDLG32.dll).

**Fix (kit harness only; the application is unchanged; no Python dependency added).**
- `src/statexplore/acceptance/native_dialogs.py`: when the dialog in front is native (`native_active`: Windows, a real
  display platform, no `DontUseNativeDialog`), the step starts a SEPARATE PowerShell process (`DRIVER_PS1`, written to
  the run folder at run time) and returns at once, so the dialog's modal loop keeps running. The driver finds the
  application's dialog window with Windows UI Automation (`System.Windows.Automation`, class `#32770`, this process id
  only), writes the path into the dialog's own name / folder box (WM_SETTEXT; read back and verified) and presses its
  own Open / Save / Select Folder or Cancel button (BM_CLICK posted to control id 1 / 2), then waits until the dialog is
  gone; it logs JSON lines (found / typed / pressed / closed or the failing step). No keystroke goes to the desktop, so
  nothing can reach another program even when someone uses the PC. (UIA ValuePattern.SetValue failed on the DirectUI
  edit with "Creating Event for process connection"; the Win32 messages to the dialog's own controls work for the
  folder picker (Edit 1152), the open dialog (ComboBoxEx32/Edit 1148) and the save dialog (Edit 1001).) Qt's widget
  dialog (offscreen) is still accepted in-process exactly as before.
- Every interaction is recorded in `ROUTES` with its route (`native-uia` / `qt-widget-in-process`); `_Script.done()`
  settles every driver after the route returned and turns a failed external interaction into a step error; `_abort` /
  `_Watch` cancel a native dialog through the driver. The run writes `dialog_routes.json` and the summary / run.log get
  one line "File dialogs: N native … ; M Qt widget dialog interaction(s) accepted in-process (offscreen: NOT a
  native-dialog test)" - an offscreen run is never reported as a native pass.
- New suite `src/statexplore/acceptance/native_suite.py` (`StatExplore.exe --acceptance --native-dialogs --out <dir>`;
  `Run_Acceptance.ps1 -NativeDialogs`; `-RealDisplay` runs the ordinary cases on the real display): a real MainWindow
  performs Import dataset (open), Save project as (save), Open project (open), Reports > Export to folder (folder
  picker), each also cancelled, all through the native dialogs; 9 checks `N1.native.*` (platform, import_cancel,
  import_open, save_as, open_cancel, open_project, export_cancel, export_folder, drivers). Offscreen every N1 check is
  BLOCKED (overall not PASS). Results `native_dialogs_results_*.json` / `native_dialogs_summary_*.md`.
- `packaging/acceptance_kit/Run_Acceptance.ps1` (`-RealDisplay`, `-NativeDialogs`), `README.md` (section "Real display
  and native file dialogs"). `tools/make_acceptance_kit.py` unchanged (copies these files).

**Green on the real display (v1.5 carry source; automated, not a person's session).**
- Probe `E:\sx_v150_work\carry\a10\probe.py` (p3): folder accept / cancel, open accept / cancel, save accept: returned
  exactly the requested paths, '' for cancel, all 5 native, process alive (`E:\sx_tmp\a10\p3\probe_result.json`).
- N1 suite: `native.bat n1 windows` -> **9 PASS / 0 FAIL / 0 BLOCKED**, 7 native interactions all completed, 0 in-process
  (`E:\sx_tmp\a10n\n1\native_dialogs_summary_20261211_232415.md`); offscreen `native.bat n_off offscreen` -> 9 BLOCKED,
  exit 1.
- NOT DONE (open): the green re-run of the kit cases B3 / B2 on the real display from this source (`kitreal.bat
  green_b3 carry B3`) was started once, interrupted by the session pause, and a second attempt was refused by the
  session's permission policy (it shows windows on the owner's desktop for several minutes). The offscreen kit cases
  through the changed `_Script` / helpers pass (regression below), the N1 suite and the probe pass on the real display,
  but the real-display B2 / B3 green run is still to be executed by the qualification operator:
  `Run_Acceptance.cmd "<StatExplore.exe>" -RealDisplay -Only B2,B3` (expected: no 0xC0000005, every B2 / B3 check
  PASS, summary line "… native … 0 Qt widget dialog interaction(s)").

**Tests** `tests/test_v150_carry_a10.py`: `test_A10_offscreen_widget_dialog_route_is_unchanged_and_recorded`,
`test_A10_native_suite_offscreen_is_blocked_never_a_pass`, `test_A10_driver_script_parses_and_refuses_unknown_interactions`
(PowerShell's own parser: 0 errors; a driver without a dialog fails closed at "find"),
`test_A10_real_display_native_dialogs_accept_and_cancel` (opt-in `SX_REAL_DISPLAY=1`; declared skip otherwise).
- Red (v1.4.0, offscreen): 3 failed (no `native_dialogs` / `native_suite`), 1 declared skip
  (`red_out\a10_red_v140_offscreen.txt`); the behavioural red is the real-display crash above.
- Green offscreen: **3 passed, 1 declared skip** (`green_out\a10_green_offscreen.txt`).
- The opt-in real-display test was not run inside pytest (same permission constraint); its body is the probe above,
  which passed on the real display.

**Kit contract.** The accepted SX-ACC-1.4.0-1 checks, their semantics and thresholds are unchanged (only how a native
dialog is operated). **For the integrator (contract id change not made here):** add case N1 with the 9 ids
`N1.native.platform, N1.native.import_cancel, N1.native.import_open, N1.native.save_as, N1.native.open_cancel,
N1.native.open_project, N1.native.export_cancel, N1.native.export_folder, N1.native.drivers` (definitions in
`native_suite.NATIVE_CHECKS`) as a REAL-DISPLAY-ONLY case of the next contract (e.g. SX-ACC-1.5.0-1), BLOCKED offscreen,
and require the real-display run summary line to show 0 in-process widget interactions; and record the real-display
full-kit run (`-RealDisplay`) as automated real-display evidence.

**Remaining P4 observations carried (v1.4.0 register, owner-accepted).** F140-AUD-P4-3, P4-4, P4-6, BETA3-RB-05, M-01:
not touched by this workstream; unchanged status. New observation: the real-display kit run shows the application
windows on the desktop for the duration of the run (expected; README asks the person to leave the PC alone).

## Files touched outside the obvious area (merge risk)

- `core/effects.py`: new block before `HISTORICAL` (`TERM_EFFECTS`, `term_wording`, `term_note`); library entries
  unchanged.
- `core/typed_adapters.py`: `_describe_terms` / `_term_infos` (new), calls at the end of `_coefficients`, `_ratio_rows`
  (new keyword `block`), `_multinom`, `_glm`.
- `core/typed_result.py`: end of `verify_stored` (read-time notes).
- `analysis/model_terms.py`: appended block; `Terms.verified`, `LABEL_SOURCE`.
- `analysis/interpret.py`: `brief` (interaction sentence), `linear_summary`, new `coefficient_roles`, OD-02 notice.
- `analysis/reporting.py`: `_interpretation` (role line), new `_coefficient_roles` / `term_role_line`, Derivation
  section (notes) — `prec` may migrate number formatting in this file; hunks are small.
- `core/registry.py`: appended `UI_REFUSALS` / `ui_refusal` at the END (A08).
- GUI pages / widgets (A08 list above); `gui/pages/studio.py` `_update_actions`, `_actions_note` (A08) and the redraw
  path `generate`, `_start_render`, `_generate_grid`, `_invalidate`, `_got_versions(_)`, `_rendered(_)`, `_failed`,
  `_answer_stale`, `_show_error` (A09).
- `acceptance/__init__.py` (`run`, `_package` one summary line, `main` flag), `cases_b2.py` (`_accept_folder`,
  `_dismiss`, `_Script._abort` / `done`, `_Watch._tick`), `cases_b3.py` (`_accept_dir`, `_accept_name`), `cases_a7.py`
  (timeout state dict only), new `native_dialogs.py`, `native_suite.py`; `packaging/acceptance_kit/Run_Acceptance.ps1`,
  `README.md`.
- Tests changed: `tests/test_f140_interp.py`, `tests/test_f140_od02.py`, `tests/test_f140_faud.py` (A07, reasons above).
- Not touched: worker.R, packages.lock.json, version / build metadata, README.md (root), release notes, tasks/todo.md,
  kit contract id, ATA contracts, numfmt.py.

## Proposed kit / ATA checks (integrator)

A07: `F150.a07.basis_wording`, `F150.a07.historical_notice` (above). A08: `F150.a08.route_visible`,
`F150.a08.val_targets`, `F150.a08.studio_snapshot`, `F150.a08.ids_declared` (above). A09: none new (A7 now records the
redraw log on a timeout; threshold unchanged). A10: case N1 (9 ids, real display only) and the `-RealDisplay` run of the
full kit with the "File dialogs" line showing 0 in-process widget interactions. ATA: no change.

## Open questions / owner decisions

1. A09 disposition (above): residual P4 monitoring item vs keep P3 open pending further runs.
2. A10: the real-display kit re-run of B2 / B3 (and ideally the full kit with `-RealDisplay`) on the v1.5 candidate.
3. A08: two tooltip-only sites remain (Studio favourite button on a recent plot; Teaching Studio flexplot backend item)
   — small, proposed ids UI-STUDIO-FAVOURITE / UI-TEACH-BACKEND.
4. A07: lm_hierarchical records no design structure, so its coefficients read "not verified"; recording it would change
   an inherited builder (later release unless the owner wants it now).

## Regression for A09 / A10 (after the A08 regression above)

`t_carry.bat a10reg tests\test_f140_kit.py tests\test_b3_kit.py tests\test_a7_acceptance.py tests\test_a7_studio.py
tests\test_f140_studio.py tests\test_v150_carry_a08.py` -> 72 passed, 1 failed (`green_out\a09_a10_reg.txt`): the
failure is `test_a7_studio.py::test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save`, failed by
pytest-qt's "Exceptions caught in Qt event loop" from windows that test_a7_acceptance (kit case A7) left behind
(busy_changed lambdas / the R warm-up reply reaching deleted widgets). PRE-EXISTING ordering effect: the same pair fails
identically on the exact v1.4.0 source (`red.bat pair tests\test_a7_acceptance.py tests\test_a7_studio.py` -> 1 failed,
34 passed, `red_out\pair_base.txt`; carry `green_out\pair_carry.txt` identical), and test_a7_studio.py alone passes
26/26. Not caused by this workstream; reported for the integrator (run these files in separate processes, or close the
kit's AppStates in cases_a7).
Kit-adjacent offscreen tests of the changed acceptance code (test_f140_kit incl. case F1 from source, test_b3_kit incl.
kit case B3 bundle dialogs via the in-process widget route, test_a7_acceptance) all passed in that run.
