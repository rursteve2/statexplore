# Workstream TEACH — Teaching Studio pre-beta corrections (after v1.4.0-alpha.7)

Branch `pb/teach` (base `b30350d`). Tests: `tests/test_pb_teach.py` (64 tests; synthetic data only, all files under
`tmp_path`). Red on alpha.7: the same file run against a copy of the `b30350d` source (`git archive b30350d src`, R
library junction) gives 55 failed / 9 passed / 1 error; every EXT-A7-03 / EXT-A7-02 GUI and finder test fails for the
defect itself (old graph still shown after `set_project`, worker started for a held value "nan", neutral messages listed
as "Assumption violation"), the rest fail because the validators / classifier did not exist. All 64 pass now.

## EXT-A7-03 (P1) — Teaching Studio cross-project state — fixed pending verification
- Files: `src/statexplore/gui/pages/teaching.py`.
- What changed:
  - The shown output (`current` = result + artifacts) is bound to `AppState.context()` captured when Draw was clicked
    (`_current_ctx`) and to a request generation `_gen`. `_invalidate()` clears graph / report, disables View Code and
    Save graph and bumps the generation; it runs on `project_changed` (switch, new, open, replacement of the same object,
    None) and on `metadata_changed` (any data / metadata / view change: conservative, every change is treated as
    incompatible), BEFORE the editor is reloaded, so stale output is never visible.
  - `_done` / error callbacks carry their (context, generation, dataset): a completion of an earlier project, data state
    or superseded request is dropped — not displayed and not recorded (`state.add_result` is not called; a closed
    project A cannot receive it and B must not).
  - Every action is guarded independently of button state: `_view_code`, `_save_graph` (re-checked after the modal file
    dialog), `_add_to_set` (needs an open project), `_draw` (needs an open project). The guard (`_valid_current`) also
    requires the result to still be in the open project's results.
  - On a project switch the editor may keep the same variable choices (no fit), but the previous project's origin
    (`source`, `sample_vars`, `selected_from`) is dropped, so B's interpretation never claims A's search provenance.
  - `show_in_teaching`: a model whose variables are not in the open dataset is refused with a message (previously the
    editor silently fell back to the first outcome).
  - The non-modal Example Finder dialog is closed on a project switch (it listed the previous project's results).
  - No implicit fit or retrieval: nothing is drawn on switch/open; saved teaching results are never deleted.
- Tests: `test_ext_a7_03_switch_a_to_b_clears_output_guards_actions_and_b_draw_is_b` (A→B real `set_project`, same
  schema, y + 100: old output gone, View Code / Save graph guarded incl. a re-injected old pair, no worker run, explicit B
  draw: script names `Synthetic_B.csv`, mean(y) +100, interaction estimate equal, predictions +100 to 1e-8, independent
  OLS intercept +100, PNG hash differs, data hashes unchanged), `..._b_to_a_replacement_empty_and_same_name_identity`,
  `..._metadata_and_view_changes_invalidate_output` (display-name change; filter view change, new n checked),
  `..._delayed_previous_generation_completions_are_dropped` (real async switch during a running draw; held A
  completion + late error delivered after the switch; superseded same-project generation), `..._save_reopen_keeps_saved_
  teaching_result_without_retrieval` (result id + artifact SHA-256 kept, no run on reopen), `..._show_in_teaching_refuses_
  model_of_other_dataset_and_examples_close`.
- Not done here (other workstream): the audit of all other pages for the same defect class is ISO's scope.

## EXT-A7-01 (P2) — Teaching Studio input validation — fixed pending verification
- Files: `src/statexplore/analysis/teaching.py` (`validate`, new `parse_number`, `held_level`, `MODERATOR_VALUES`;
  `build` writes held categories through `held_level`), `src/statexplore/gui/pages/teaching.py` (`_held_values`, held
  category combo lists the exact R levels, `_draw` refusal path).
- What changed: before any R code / worker, `validate` refuses with `TeachingInputError` (a `ValueError`, existing
  refusals kept): x missing / not a dataset variable / not in the model; group or panel unknown; duplicate axes; unknown
  or non-text backend / format; moderator values not in {"sd", "quantiles"}; confidence level not a real number strictly
  in (0, 1) (bool, str, NaN, ±Inf refused); non-bool ci / show_data; non-text titles; held values not a dict; held
  numeric values that are not real numbers (bool, str, None) or not finite; held categories that are not an existing
  level (exact R level, or an unambiguous value label). The GUI parses a typed held number with a strict decimal grammar
  (`nan`, `inf`, `1e999`, `1_0`, `1,5`, `0x10` refused). On refusal: no worker, the previous display is cleared with
  "Not drawn: <reason>" (no stale display), stored results unchanged.
- Semantics: valid settings unchanged. One correction: with duplicated value labels the held-category combo previously
  listed the same label twice and both mapped to the first R level; it now lists R's distinct levels ("Label [2]").
- Tests: `test_ext_a7_01_held_values_refused` (NaN, ±Inf, True, "1.5", None, unknown category, int category, unknown /
  plotted held variable), `..._confidence_level_refused` (0, 1, 1.5, −0.1, NaN, Inf, "0.9", True, None),
  `..._settings_refused` (mode, backend, format, unknown/None axes, duplicates, types), `..._parse_number_and_exact_
  category_levels`, `..._valid_settings_still_validate`, `..._valid_controls_generate_parsable_code_and_native_intervals`
  (three valid specs' generated R code parses in R; a native 90% fit with held c = 1.5, h = q matches statsmodels
  predictions and mean CIs to 1e-9), `..._gui_refusals_no_worker_no_stale_display_results_unchanged` (typed nan / inf /
  −inf / 1e999 / abc through the real widget + Draw button: no worker, controlled message, display cleared, results
  unchanged; conf and mode injected into the Draw route; real positives typed 1.5 and category q).
- Coverage gap: the GUI has no confidence-level or free-text mode widget, so those refusals are tested through the Draw
  route with an injected PlotSpec and directly, not by typing.

## EXT-A7-02 (P2) — Teaching Example Finder classification — fixed pending verification
- Files: `src/statexplore/analysis/teaching_finder.py`.
- What changed: substring matching removed. Per result, the structured B-01 assessment (`Project.assessment`) is used
  where available: only items with status review_recommended / serious_concern count (kind "assumption" → assumption
  problem; stability diagnostics — convergence, singular fit, separation, boundary variances / correlations, information
  matrix, events per parameter — → unstable estimates); no_detected_concern / not_assessable / unavailable /
  not_applicable never count. Messages (and native-warning items, which the assessment marks review for every "Check:")
  and discovery screening flags are classified clause by clause (`classify`): negated / neutral (incl. p ≥ .05 for a
  named test), missing ("not tested", "could not be computed"), unknown (a named test without a result) are not problems;
  intrinsically negative positives ("did not converge", "not normally distributed") are recognised; mixed messages cite
  only the positive clause. Detail text states the status and its rule ("review recommended (rule: p < .05 … not
  proof)"). Source identities ("result <id>", "search <id> #<idx>"), order and the other categories are unchanged.
- Category label changed from "Assumption violation" to "Assumption problem flagged" (a p < .05 diagnostic does not
  establish a violation). No other teaching feature added.
- Tests: `test_ext_a7_02_message_classification` (20 cases: neutral, negated, positive, mixed, missing, unknown),
  `test_ext_a7_02_finder_uses_saved_diagnostics` (real fits: equal-variance ANOVA, unequal-variance ANOVA, heteroscedastic
  lm, converged logistic, separated logistic; owner-style neutral probes appended as "Check:" messages; asserts the saved
  structured statuses, positives listed with source ids, neutral project empty, identical after save / reopen),
  `test_ext_a7_02_finder_gui_positive_and_negative_controls` (Finder button on the real page).

## Functions touched outside the obvious area
- None outside the five owned modules. `AppState` was not extended (uses `context()` / `is_current()` as provided).
- `teaching.build` now calls `held_level` for held categories (same output for unique labels).

## Observations / owner decisions
- Suspected (not changed, `gui/model_editor.py` is not in this scope): `ModelEditor.set_model` does not keep a model's
  `event` / `reference`, so a binomial model sent to the Teaching Studio with a non-default event category is redrawn
  with the default event (second category). Needs an owner of `model_editor.py`.
- Decision recorded: every `metadata_changed` clears the Teaching Studio display (no compatibility classification);
  saved results stay available on the results / report pages.
