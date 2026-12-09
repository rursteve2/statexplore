# Workstream ISO: v1.4.0-beta.3 (request decision 6)

Branch `b3/iso`, based on `dev/beta3` c87f3f9.

Scope: decision 6 of the final correction request.

- Add deterministic regression controls for the four context fixes from the beta.2 systemic audit that were verified by code review only: S-08, S-11, S-12 and S-13 (inventory rows ISO-30, ISO-29, ISO-32 and ISO-31).
- Re-scan the GUI for further material findings of the same class.
- Keep every earlier isolation control green.

Scratch folder: `E:\sx_b3_work\iso\` (abbreviated `iso\` below). Raw outputs are in `iso\out\`.

## Test technique

The technique is the same as in beta.2 and uses the same harness, `tests/b2_iso_util.py`, which is unchanged.

- Every test drives a **real `MainWindow`** with its real pages and real `AppState`.
- The button or combo that opens the question is pressed through the real widget (`QAbstractButton.click()`, or the combo's own `currentIndexChanged`).
- The question is the real modal `QMessageBox.question` / `QFileDialog` `exec()` loop. It is answered by QTimer-driven steps (`Script`) running inside the nested loop.
- The project switch is the **real background import**: `MainWindow.import_path` → `run_io` → queued `_imported` → `state.set_project` / `project_changed`. `ImportGate` holds the import and releases it inside the modal loop, which makes the order deterministic.
- A same-project data change is a real `set_variable_field` + `notify_metadata_changed`.
- For S-13, `run_r` is replaced by the harness `Recorder`, which captures the worker callback. The callback is invoked after the switch(es), so the completion order is deterministic.
- Every test asserts the protected outcome **and** a positive control. The positive control is the same flow without the change, and it does perform the action.

Red runs:

| Script | Code tree | Commit | Output folder |
|---|---|---|---|
| `iso\run_b1.bat` | beta.1, `E:\sx_pb_bld` | c311f9b | `iso\red_b1` |
| `iso\run_b2.bat` | beta.2, `E:\sx_b2_bld` | 8f8621a | `iso\green_b2` |

- Both trees are read-only. Each run copies the identical test file plus that tree's `conftest.py` into the output folder shown.
- The first line of each output (`statexplore from ...`) proves which code ran.

## S-08 / ISO-30: Studio "Copy selected rows" after the drawing was withdrawn inside the question

**Status:** fixed pending verification. This was a code-review-only fix in beta.2; it is now a deterministic GUI test.

**Changed:** no source change; the beta.2 fix is `studio.py:copy_rows`.

**Test:** `tests/test_b3_iso.py::test_s08_studio_copy_rows_nothing_copied_after_drawing_withdrawn_inside_question[project_switch|same_project_data_change]`, marked `r`.

1. A real R scatter drawing is made (Generate button), so the plot-data table holds raw points that need confirmation.
2. Positive control: Copy → Yes copies `rows + 1` lines.
3. Protected case: the drawing is withdrawn inside the question, either by an import of B or by a same-project relabel plus `notify_metadata_changed`. After Yes, the clipboard is untouched and the status says "Nothing was copied".

**Red on beta.1** (`iso\out\s_red_beta1.out`, `iso\out\full_beta1.out`): 2/2 fail with "rows of the withdrawn drawing were copied to the clipboard". The full points table was copied.

**Green:** beta.2 and b3/iso.

## S-11 / ISO-29: Mixed fixed-term preset applied to a form reloaded for another project

**Status:** fixed pending verification. This was code-review only; it is now tested.

**Test:** `tests/test_b3_iso.py::test_s11_mixed_preset_not_applied_to_form_reloaded_for_another_project`

1. A's form is Y ~ TIME, GROUP, Z with Custom terms: the "time" preset minus TIME:Z.
2. Choosing the preset "None" in the combo asks the real "Fixed terms" question.
3. Positive control: Yes applies the preset, leaving TIME, GROUP and Z.
4. Protected case: B, with other variables (PID/WAVE/ARM/W/SCORE), is opened inside the question. After Yes, B's form keeps the terms it was reloaded with, no term names an A variable, and the note says "Preset not applied".

**Red on beta.1:** fails with "A's preset terms were applied to B's form: ['GROUP', 'TIME', 'Z']".

**Green:** beta.2 and b3/iso.

A same-schema B variant was not added. Its reloaded terms equal A's preset terms, so only the note text would differ. The different-schema case is the one that shows the harm.

## S-12 / ISO-32: Guided Assistant "Open in …" logged / navigated for another project

**Status:** fixed pending verification. This was code-review only; it is now tested.

**Test:** `tests/test_b3_iso.py::test_s12_assistant_open_target_no_log_or_navigation_for_another_project`

1. The real answer path leads to a t_welch recommendation, and its "Open in Analysis Builder…" button is clicked.
2. B is opened inside the confirmation, and the user answers Yes.
3. Protected outcome:
   - B has no assistant log and A has no log;
   - `open_preconfigured` was not emitted;
   - the sidebar did not move to the Analysis Builder;
   - the "Nothing was opened or recorded" note was shown.
4. Positive control, now in B with no change: Yes logs exactly one t_welch entry in B, emits one `open_preconfigured("Analysis Builder")` and navigates.

**Red on beta.1:** fails with "the recommendation chosen in A was logged into B".

**Green:** beta.2 and b3/iso.

## S-13 / ISO-31: Studio renderer-versions completion drew an unrequested drawing after a switch

**Status:** fixed pending verification. This was code-review only; it is now tested.

**Tests:**

- `tests/test_b3_iso.py::test_s13_studio_versions_completion_after_switch_draws_nothing[A_to_B|A_to_B_to_A_reimport]`
- `tests/test_b3_iso.py::test_s13_studio_versions_completion_positive_control_draws_once`

What they do:

1. Generate in A submits only the "versions" request, which the recorder captures.
2. The project is switched by real imports: A→B, or A→B→A, re-importing A's own file.
3. A precondition is asserted: B's form is still drawable (same schema, roles kept).
4. The captured completion is then delivered.
5. Protected outcome: the versions are stored, but no render job is submitted (`render_calls` and the job count are unchanged) and nothing is drawn.
6. Positive control in the new project: Generate then submits exactly one render.
7. Separate positive control: without a switch, the completion submits exactly one render.

**Red on beta.1:** 2/2 fail with "an unrequested drawing was submitted". The positive control passes on beta.1, as intended.

**Green:** beta.2 and b3/iso.

All four review-only fixes now have deterministic regression controls. None needs a waiver: each feature existed in beta.1, and each test is red there.

## Re-scan: B3-ISO-01, a new finding (fixed)

**Status:** fixed pending verification.

**Where:** `gui/pages/eda.py:CodeDialog._save` (Save reproducibility bundle) and `_save_r` (Save as .R). This is the shared modal code window opened by every page's View Code.

**The defect.**

- The code window is modal. No page closes it on `project_changed`; only Discovery's detail windows are closed.
- A background import can therefore replace the project while the window is open, or while its folder / file dialog or include-data question is open.
- The window then still wrote the previous project's script, manifest and README. After the include-data question, which was asked **after** the switch, it also wrote that project's data columns (`analysis_data.csv`).
- No project state was changed, and the written bundle is self-consistent: `resolve` checks the data SHA.
- However, it is the same class as ISO-33 (S-14, exports from a withdrawn result window), which beta.2 refused. It is also privacy-adjacent, because the data-consent question is answered while another project is open.
- Severity: LOW-MEDIUM. I fixed it because it is a guard that only refuses and is consistent with ISO-33.

**Fix (`gui/pages/eda.py`).**

- `CodeDialog.__init__` captures the context of the opening page's `AppState`. A new helper `_owner_state(parent)` walks up the parents. A dialog without an owning state, or one opened while no project is open, is not bound and behaves as before.
- A new method `_withdrawn()` checks `live(state, ctx)`. It is called before the save, after the folder / file dialog, and after the include-data question.
- After a switch, nothing is written, and a visible note is shown in the window's label and an information box (`WITHDRAWN_CODE_NOTE`).
- Copy is unchanged: it has no boundary and copies only the code shown.
- A same-project data change is not refused, because a stored result's bundle is resolved against its own data by SHA (`historical.resolve`). That follows the documented `isolation.py` policy.

**Test:** `tests/test_b3_iso.py::test_b3_iso_01_code_window_saves_nothing_after_project_switch[bundle_switch_while_window_open|bundle_switch_inside_folder_dialog|save_r_switch_inside_file_dialog]`, marked `r`.

1. A real R Welch fit is shown in the Analysis Builder.
2. The View Code button is clicked, which opens the real `CodeDialog.exec()`.
3. Positive control: Save bundle with data consent writes `analysis.R` and `analysis_data.csv`; Save .R writes `analysis.R`.
4. Protected case: after a switch, the folder is empty and the note is shown.

**Red:** fails on beta.2 (`iso\out\full_beta2.out`, 3/3) and on beta.1 (`iso\out\full_beta1.out`, 3/3) with "the previous project's code window saved its script / data after the switch".

**Green:** b3/iso.

## Re-scan inventory

`docs/v1.4.0-beta.3/CONTEXT_AUDIT_ADDENDUM.csv` has 28 rows. It covers:

- the four now-tested sites;
- the new finding;
- every other modal or async boundary in `gui/` not already in the beta.2 inventory, each with its verdict and evidence.

Method: a grep of `gui/` for `.exec(`, `QMenu.exec`, `QMessageBox.*`, `QFileDialog.get*`, `QInputDialog.get*`, `QColorDialog`/`QFontDialog`, `run_r(`/`run_io(`, `QThread`/`QThreadPool`, `singleShot`/`QTimer` and `_confirm(`. Each hit was mapped to its function and read.

No other material finding was found. The remaining sites are informational, act only on preferences or the R library, read state freshly, or are already bound by `bound(...)` or a generation counter.

## Tests run (b3/iso, final code)

Each row was one `cmd.exe /c 'E:\sx_b3_work\t_iso.bat <label> ...'` call, run one at a time.

| Files | Result | Raw output |
|---|---|---|
| `test_b3_iso.py`, `test_b2_iso.py`, `test_b2_iso_audit.py`, `test_b2_iso_coding.py`, `test_b2_iso_discovery.py`, `test_b2_iso_import.py`, `test_b2_iso_validation.py`, `test_pb_iso.py` | 123 passed, 0 failed | `iso\out\regress1b.out` |
| `test_alpha3_audit1.py`, `test_alpha3_audit9.py`, `test_gui.py`, `test_pb_teach.py`, `test_v134_gui.py`, `test_v136_gui.py`, `test_w1_08_code_views.py`, `test_w1_09_persistence.py` (every test that uses `CodeDialog` / `pages.eda`) | 156 passed, 0 failed | `iso\out\regress2b.out` |
| `test_pb_acceptance.py`, `test_v136.py`, `test_v140a1.py`, `test_w1_08_missing.py` | 148 passed, 0 failed, 3 warnings (pandas deprecation, pre-existing) | `iso\out\regress3.out` |

A first version of the B3-ISO-01 guard broke `test_v136_gui.py::test_code_dialog_refuses_unprovable_history_and_saves_provable` (`iso\out\regress2.out`). That test opens a code window while no project is open, and the guard treated the window as withdrawn. A window opened without an open project is now not bound, and the test passes.

Red / green of the new file:

| Code | Result | Raw output |
|---|---|---|
| beta.1 | 9 failed, 1 passed (the S-13 positive control) | `iso\out\full_beta1.out`; S-tests only: `iso\out\s_red_beta1.out` (6 failed, 1 passed) |
| beta.2 | 7 passed, 3 failed (B3-ISO-01 only) | `iso\out\full_beta2.out`; S-tests only: `iso\out\s_green_beta2.out` (7 passed) |
| b3/iso | 10 passed | |

The beta.1 run also has 1 teardown error. It is a consequence of the failure: the watchdog closes the code window that was left open.

The cumulative isolation, privacy, FPC, Fisher, mediation and historical controls are untouched by this workstream. Only `eda.py:CodeDialog` and a new test file changed.

## Functions touched outside the obvious area (merge risk)

| File | Change |
|---|---|
| `gui/pages/eda.py` | `CodeDialog.__init__` (a few lines added at the top), `_save_r`, `_save`; new `_withdrawn`, module-level `_owner_state` and `WITHDRAWN_CODE_NOTE` |

## For the acceptance kit (integrator)

- The S-08, S-11, S-12 and S-13 scenarios are described above and are deterministic. In the frozen app they need the import hold (ImportGate equivalent) and, for S-13, a captured `run_r` completion. A portable check could at least replay S-12, S-11 and B3-ISO-01 with a large slow import.
- B3-ISO-01: in the frozen app, open View Code, finish an import, then press Save bundle. Expect "Nothing was saved: another project was opened …" and an empty folder.

## Open items

- `ISO-41` (`studio._project_token` is id-based) and `ISO-43` (the Discovery Cancel button in B cancels A's search, disclosed 45A-04 design) remain as noted in beta.2, with no change.
- Rendering on a real display was not exercised; the offscreen platform was used.
