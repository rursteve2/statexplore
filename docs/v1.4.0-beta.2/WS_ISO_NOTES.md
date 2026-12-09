# Workstream ISO: v1.4.0-beta.2 (directive §3: BETA1-AUD-01/02/03/04/06 and the systemic identity audit)

Branch `b2/iso`, based on `dev/beta2` dee7c24.

The predecessor for the red runs is the beta.1 build tree at c311f9b. The red outputs are in the scratch folder `E:\sx_b2_work\iso\red\` (abbreviated `red\` below). The bat file `red_iso.bat` runs the identical new test files with `PYTHONPATH=E:\sx_pb_bld\src` and the beta.1 `conftest.py`. Each output starts with the line `statexplore from E:\sx_pb_bld\...`, which proves which code ran.

## Test technique (applies to every item)

All new tests drive a **real `MainWindow`** with its real pages and a real `AppState`.

The project switch is the **real background import**:

1. `MainWindow.import_path` hands the import to `AppState.run_io` (the real `QThreadPool`).
2. A queued `done` signal calls `MainWindow._imported`.
3. `tests/b2_iso_util.ImportGate` wraps the `import_file` that this path calls with a per-file barrier. The worker thread therefore blocks until the test releases that file.

Dialogs run their **real `exec()` loop**: `QMessageBox.question`, `QFileDialog`, `CompareDialog`, `ModelDialog`, `FilterDialog`, `ReshapeDialog` and `AcknowledgeDialog`.

`b2_iso_util.Script` runs the scripted steps from a `QTimer`. The timer keeps firing inside the nested loop. Inside the dialog it releases the import, waits until the project really is B, and then answers. This is deterministic, with no timing race.

A `Watchdog` rejects any prompt that no step handled. The route then fails instead of hanging; this matters for red runs.

What the tests assert:

- worker invocations (`run_r` is recorded, and `engine.execute` is recorded);
- result, search and model rosters;
- the identity of the open project;
- the data epoch, revision and dirty state;
- files on disk (validation manifests, saved `.sxp` reopened, export folders and stage folders).

Button state alone is never used as evidence.

## BETA1-AUD-01: Analysis Builder "Compare approaches"

**Status:** fixed pending verification.

**Changed:** `gui/pages/analysis_builder.py`.

- `_compare` captures `AppState.context()` **before** `CompareDialog.exec()`.
- `start_comparison(src, keys, mode, ctx=None)` refuses before planning or submitting unless all of these hold:
  - `is_current(ctx, data=True)`, so the project and its data/metadata revision are unchanged;
  - the source result is still the shown result.
- When it refuses, the status says "was not started" and nothing is fitted or added.
- `_compared` additionally checks `live(ctx)` of the submission.
- With no `ctx`, `start_comparison` behaves exactly as before.

**Tests:** `tests/test_b2_iso.py`

| Test | Variants |
|---|---|
| `test_beta1_aud_01_import_completing_inside_compare_dialog_never_fits_on_new_project` | `[same_schema_different_values]`, `[reimport_same_file_new_identity]` (A→B→A), `[same_name_same_values_other_folder]` |
| `test_beta1_aud_01_same_project_data_change_inside_dialog_is_refused` | |
| `test_beta1_aud_01_cancel_after_switch_and_plain_cancel_do_nothing` | |
| `test_beta1_aud_01_ordinary_comparison_positive_control_real_fit` | real R fit of every approach, recorded in A |
| `test_beta1_aud_01_delayed_completion_after_switches_is_not_recorded` | `[A_to_B]`, `[A_to_B_to_A]` |

**Red on beta.1** (`red\aud01_red.out`): 4 failed.

- In all three switch variants the "fit was submitted for the request made in project A".
- In the data-change case, a fit was submitted.
- The cancel, positive-control and delayed-completion tests pass on beta.1, as expected; they are controls.

**Green:** 8/8.

## BETA1-AUD-02: Discovery "Large search" and "New search from this one"

**Status:** fixed pending verification.

**Changed:** `gui/pages/discovery.py`.

- `_start` binds the context, dataset object and settings before the confirmation.
- `_restart` binds the context, dataset and parent run.
- Both call `_request_current(...)` after the question. It checks:
  - the project and data revision;
  - the dataset object;
  - for a restart, that the parent is still selected and in the project.
- The check runs before `create_run` / `restart_from`, before the append, the dirty mark and the launch.
- The 1,000,000 threshold is now read from `discovery.space.LARGE_SEARCH`. The value is unchanged.

These are preserved:

- the old run stays immutable (its fingerprint is checked);
- restart lineage is kept (`parent_id`);
- the isolated old-project completion is untouched (45A-04).

**Tests:** `tests/test_b2_iso_discovery.py`

| Test | Variants |
|---|---|
| `test_beta1_aud_02_large_search_confirmation_after_project_replacement` | `[yes\|no]` × `[same_schema_different_values\|A_B_A_reimport_same_file]` |
| `test_beta1_aud_02_large_search_positive_controls` | Yes launches once on A's data and records it in A; No adds nothing; a same-project data change inside the question is refused |
| `test_beta1_aud_02_new_search_from_this_one_after_project_replacement` | `[yes\|no]` |
| `test_beta1_aud_02_new_search_from_this_one_positive_control_and_repeated_switches` | A→B→A, both inside one question |

**Red on beta.1** (`red\aud02_red.out`): 5 failed.

- Every Yes branch failed: B received A's search or A's search lineage.
- The No branches pass on beta.1; they are negative controls.

**Green:** 8/8.

## BETA1-AUD-03: validation-panel export after its modal dialogs

**Status:** fixed pending verification.

**Changed:** `gui/widgets/validation_panel.py`.

- `export` captures the record, search, dataset and context **before** the dialogs.
- `_export_current` re-checks them after the folder dialog **and** after the consent question, immediately before writing.
- It exports the **captured** record, so there is no retarget.
- An `OSError`, `ExportError` or `ValueError` from an unusable destination becomes a controlled "Nothing was exported" warning.
- `export_transaction` leaves no partial folder; this is asserted on disk.

**Tests:** `tests/test_b2_iso_validation.py` (marked `r`). They use a real search plus two real holdout validations.

| Test | Variants / what it checks |
|---|---|
| `test_beta1_aud_03_valid_export_positive_control` | `[yes\|no]`. The manifest's `validation_id`, `search_id`, `data_sha256` and `reproduction.data_included` are correct; there is no `.incomplete` stage. |
| `test_beta1_aud_03_import_completing_inside_export_dialogs_exports_nothing` | `[destination_dialog\|consent_question]` × `[same_schema_different_values\|A_B_A_reimport_same_file]` |
| `test_beta1_aud_03_same_project_record_completing_inside_dialog_exports_the_chosen_record` | |
| `test_beta1_aud_03_same_project_data_change_and_cancel_and_invalid_destination` | |

**Red on beta.1** (`red\aud03_red.out`): 6 failed, plus 4 teardown errors.

- After a switch, beta.1 raises an unhandled `AttributeError` (`self.current` is `None`).
- It retargets the export to the newly shown record (manifest id `a87d…` instead of `eaa8…`).
- It writes the export after a same-project data change.

**Green:** 8/8.

## BETA1-AUD-04: background import replacing the project after intervening edits

**Status:** fixed pending verification.

**Changed:** `gui/state.py`.

- New `AppState.revision`. It is bumped by every `dirty = True`, by `mark_plot_metadata_changed` and by `set_project`. A save does not bump it.
- Every mutation of project content in the GUI marks the project dirty, so the revision covers all of them: data and metadata (through `notify_metadata_changed`), results, models, searches, validation records, drafts, Studio style and the plot list. This was verified by grep.

**Changed:** `gui/main_window.py`.

- `import_path` records `auth = (context, revision)` right after the discard answer, **before** the CSV options and worksheet dialogs. It also takes an import sequence number.
- `_imported` opens the import only in these cases:
  - the state is unchanged since `auth`;
  - the same project has no unsaved changes, because every later change was saved and so nothing can be lost.
- Otherwise it renews the authorization:
  - *dirty project:* Save / Discard / Cancel, with explicit text;
  - *another project was opened in the meantime:* Yes / No.
- After the answer it re-validates the state. If the state changed inside the question, it asks again.
- Only the newest requested import may open. Older ones are superseded and reported on the status bar; a failure of a superseded import is reported there too.
- Closing the window supersedes every pending import.
- A Discard answer given when the import starts no longer deletes the autosave recovery copy straight away. The deletion waits until the import actually replaces the project; it is passed to `_imported` and applied there. Before this, Cancel at the renewed question, a superseded import or a cancelled options dialog kept the project without its recovery copy.
- `_confirm_discard` voids an answer if the project changed inside its question.
- `open_dialog` asks again if the project changed inside the file dialog.
- `save_project_as` refuses if another project was opened inside the save dialog.
- The existing EXT-A7-03 behaviour is preserved: another project opened during the import is asked about again. That test is unchanged and passes.

**Tests:** `tests/test_b2_iso_import.py` (26 nodes)

| Test | Variants |
|---|---|
| `test_beta1_aud_04_ordinary_import_clean_start_opens_without_a_prompt` | |
| `test_beta1_aud_04_edits_during_import_are_never_silently_discarded` | `[cancel\|discard\|save]` × `[result\|metadata\|search\|plot_list\|model]`. The saved `A.sxp` is reopened and checked. |
| `test_beta1_aud_04_dirty_start_authorization_covers_only_the_state_it_was_given_for` | `[discard_once\|edits_after_discard]` |
| `test_beta1_aud_04_save_in_between` | `[nothing\|edit]` |
| `test_beta1_aud_04_import_failure_leaves_the_project_unchanged` | |
| `test_beta1_aud_04_multiple_in_flight_imports_only_the_newest_opens` | `[newer_finishes_first\|older_finishes_first]` |
| `test_beta1_aud_04_a_b_a_and_project_opened_during_import` | |
| `test_beta1_aud_04_change_during_options_stage_and_during_the_renewed_question` | |
| `test_beta1_aud_04_close_during_import_never_opens_it` | |

**Red on beta.1** (`red\aud04_red.out`, run per test function): 21 failed, plus 2 teardown errors ("unexpected prompts", both in the multiple-in-flight test). 5 tests pass on beta.1; they are controls:

- ordinary import;
- import failure;
- `discard_once`;
- `save_in_between[nothing]`;
- one multiple-in-flight order.

The new recovery-copy test was added after this red run and has no red result.

**Green:** 27/27.

## BETA1-AUD-06: model editor stale event / reference category

**Status:** fixed pending verification.

**Changed:** `gui/model_editor.py`, in `ModelEditor.set_dataset(ds, keep_coding=None)`.

- When another dataset is shown, it clears the remembered coding (event and reference) and the model origin (source, selected-from, search sample).
- The default is keyed to dataset-object identity. Teaching passes `same_project`.
- In the same project it keeps a coding only while the coded category still exists (`_coding_valid`).
- `teaching._reload` passes `keep_coding=same_project`. The coding is therefore cleared on a switch **also when no valid model could be read**, which is the audit's scenario.
- Same project, but the coded category no longer exists after a data or metadata change: `teaching._reload` drops the invalid coding from the reloaded model. It does not silently put back a category that is no longer in the data, and the editor shows a note.
- Explicit valid coding is never replaced:
  - the same project keeps it;
  - `show_model` and `set_model` set it;
  - loading a saved model restores it.

**Teaching y label.** This defect was found by checking the generated code. With an explicit event, the default y label used `sx_lv[2]`. That object exists only for the default event. On beta.1, a Teaching draw with an explicit event therefore failed with "object 'sx_lv' not found", unless an earlier draw had left `sx_lv` in the persistent R worker. In that case the axis named the wrong category. `analysis/teaching.py:_plot_code` now labels the axis with the modelled event. Only the label changed; the tables and fit are as before.

**O-3 model dialogs.**

- Model Comparison "New model" and "Edit a copy", and Validation "New model", capture the context and dataset before `ModelDialog.exec()`.
- After the dialog, `model_dialog_current(...)` refuses to add the model to another project or to changed data, and shows a visible note.

**Tests:** `tests/test_b2_iso_coding.py`

| Test | What it checks |
|---|---|
| `test_beta1_aud_06_invalid_editor_before_switch_does_not_carry_event_into_new_project` | `[same_categories\|different_categories]` |
| `test_beta1_aud_06_fitted_event_sign_and_code_after_switch` | `[same_categories\|different_categories]`, R. The Teaching fit in B records `event = None` and its code uses `sx_lv[2]`. The interaction estimate equals an independent numpy Newton–Raphson ML fit for B's second category (within 1e-5). |
| `test_beta1_aud_06_explicit_valid_coding_is_preserved_in_the_same_project` | R. Explicit "No" is used. The estimate equals the "No" oracle, which is exactly minus the "Yes" oracle, so the sign flip is shown. The coding is kept after an invalid editor plus a same-project metadata change. |
| `test_beta1_aud_06_return_to_a_and_persisted_historical_fit` | R. A→B→A gives the default coding. The historical fit in the saved `A.sxp` keeps event "No" and its identical script. Loading the saved model restores "No". |
| `test_beta1_aud_06_reference_coding_is_cleared_and_never_offered_by_the_editor` | The editor does not offer multinomial outcomes, so the editor was not expanded; a carried reference is cleared on a switch. |
| `test_beta1_aud_06_model_comparison_reference_route_class_order_and_sign` | R. This is the supported reference-category route (comparison-set models with an explicit multinomial reference). The generated `sx_code_y` relevels to the chosen reference. Evaluated in R, its class order puts the reference first. `nnet::multinom` coefficients on that coding equal the closed-form log odds ratios of the saturated one-factor model (within 1e-4), which shows the sign and orientation. |
| `test_o3_model_dialog_accepted_after_switch_adds_nothing` | `[comparison_new\|comparison_edit_copy\|validation_new]` |
| `test_o3_model_dialog_positive_control_same_project` | |

**Red on beta.1** (`red\aud06_red.out`): 10 failed. 2 pass on beta.1:

- the Model Comparison reference-route control, which covers unchanged code;
- the O-3 same-project control.

The beta.1 failures include "stale coding carried into B: 'No'" and "R error: object 'sx_lv' not found".

The test of a coded category that no longer exists was added after this red run and has no red result.

**Green:** 13/13.

## Systemic identity audit

**Status:** fixed pending verification, for every actual equivalent defect found.

The inventory is in `CONTEXT_AUDIT_INVENTORY.csv` (46 rows) and `.md`. Sites corrected:

| File | Sites |
|---|---|
| `r_console.py` | `import_dataset` |
| `discovery.py` | `_historical_view` and its callers, including the earlier question in `_visualize`; `ResultTable.save_csv`; `_export_audit` |
| `dataset_explorer.py` | `_new_derived`, `_new_filter` |
| `measurement_review.py` | `_confirm` and `_order` |
| `validation.py` | `_reserve` |
| `mixed.py` | `_reshape` and `ReshapeDialog` (keeps its own dataset); `_preset_changed` |
| `studio.py` | `copy_rows`; `generate` / `_got_versions` |
| `assistant.py` | `open_target` |
| `treatment_panel.py` | `_acknowledge`; the "Codes and labels" window is closed on another dataset (O-3) |
| `plot_view.py`, `report_view.py`, `result_actions.py` | exports from a window that was withdrawn inside the save dialog |
| `main_window.py` | `_confirm_discard`, `save_project_as`, `open_dialog` |

A shared helper was added: `isolation.still` / `confirm_still`.

**Tests:** `tests/test_b2_iso_audit.py` (15 nodes). The exact node ids are in the CSV.

**Red on beta.1** (`red\audit_red.out`): 14 of 15 fail. The candidate positive control passes, as intended.

**Green:** 15/15.

Not covered by a GUI test (reasoning is in the CSV):

- `studio.copy_rows` and `_got_versions`: they need a real Studio drawing;
- `mixed._preset_changed`;
- `assistant.open_target`;
- the derived-variable twin of the filter test;
- `open_dialog`.

**Noted, not changed:**

- `studio._project_token` is id-based (low risk).
- The Discovery Cancel button in B cancels A's running search; this is disclosed 45A-04 design.

## Functions touched outside this workstream's obvious area (merge risk)

| File | Change |
|---|---|
| `gui/state.py` | `AppState.dirty` setter, `mark_plot_metadata_changed`, `set_project`; new `revision` property. All additive. |
| `gui/main_window.py` | `import_path`, `_imported` (signature `(project, auth, seq, name)`; a bare context is still accepted), new `_import_failed`, `_import_current`, `_mark`, `open_dialog`, `save_project_as`, `_confirm_discard`, `closeEvent` |
| `gui/isolation.py` | appended `still`, `confirm_still`, `STALE_DIALOG_NOTE` |
| `gui/model_editor.py` | `set_dataset(ds, keep_coding=None)`, `_coding_valid`, `model_dialog_current`, `STALE_MODEL_NOTE` |
| `gui/pages/discovery.py` | `_start`, `_restart`, `_historical_view(action, req=None)`, `_visualize`, `_export_audit`, `ResultTable.save_csv`, new `_request_current`, `_stale_candidate_note` |
| `gui/pages/analysis_builder.py` | `_compare`, `start_comparison(..., ctx=None)`, `_compared(..., ctx=None)` |
| `gui/widgets/validation_panel.py` | `export`, `_export_current` |
| Other pages and widgets | one guarded block each: `teaching`, `comparison`, `validation`, `r_console`, `dataset_explorer`, `measurement_review`, `mixed`, `studio`, `assistant`, `treatment_panel`, `plot_view`, `report_view`, `result_actions` |

One analysis builder changed: `analysis/teaching.py:_plot_code`, the default y-axis label only (see AUD-06). No fit, table, contract, fixture, tolerance or historical schema was changed.

## Open items and notes for the integrator

- **Acceptance-kit replay.** `CONTEXT_AUDIT_INVENTORY.md` gives a deterministic scenario for each fix. The frozen kit needs a hook equivalent to `ImportGate` to hold the import; a large file is a weaker alternative.
- **New user-visible prompts.** "Import finished — unsaved changes" (Save / Discard / Cancel) and "Import finished" (Yes / No) are behaviour changes required by AUD-04. Status-bar notes report superseded imports.
- **Rendering not tested.** The offscreen platform was used throughout. Real-display rendering of the new prompts was not exercised.

## Regression run

The run was made at commit a202855 with `E:\sx_b2_work\iso\regress.sh`. The raw output is in `E:\sx_b2_work\iso\regress.out`. Each group was one `t_iso.bat` call.

| Group | Test files | Passed | Skipped | Failed |
|---|---|---|---|---|
| 1 | `test_pb_iso`, `test_pb_context`, `test_pb_teach`, `test_w1_08_compare`, `test_gui`, `test_a4_assistant`, `test_measurement` | 205 | 0 | 0 |
| 2 | `test_gui_v11`, `test_v12_gui`, `test_v132_gui`, `test_v133_gui`, `test_v136_gui`, `test_w1_02_gui`, `test_w1_03_gui` | 30 | 1 | 0 |
| 3 | `test_a4_viz`, `test_a5_viz`, `test_a7_studio`, `test_a4_predictor_order`, `test_a5_integrity`, `test_a5_screen`, `test_a6_int` | 236 | 0 | 0 |
| 4 | `test_a6_val`, `test_pb_val`, `test_pb_integ`, `test_w1_08_reporting`, `test_w1_09_interface`, `test_acceptance_workflow`, `test_v131` | 139 | 0 | 0 |
| 5 | `test_alpha3_audit1`, `test_alpha3_audit11`, `test_alpha3_audit14`, `test_alpha3_audit9`, `test_alpha3_d12_d14`, `test_r_engine`, `test_v140a2` | 231 | 234 | 0 |
| 6 | `test_v136`, `test_v136_trace`, `test_v134_gui` | 79 | 0 | 0 |
| 7 | the 6 new `test_b2_iso*` files | 79 | 0 | 0 |

The 234 skips in group 5 are environment-gated.

An earlier run had found one regression: `test_v136_gui.py::test_legacy_search_dialog_title_says_unverified` sets `page.run` to a run that is not in the project. The candidate check had required the search to be in the project's list. It now requires only the selected search, project and data, and the test passes.
