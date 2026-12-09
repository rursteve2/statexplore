# v1.4.0-beta.2 — context audit inventory (directive §3, systemic identity audit)

`CONTEXT_AUDIT_INVENTORY.csv` has one row per reviewed path (46 rows). Each row gives:

- the trigger;
- what is captured before the modal or async boundary;
- the safety invariant;
- the evidence (test node ids, or reasoning where a GUI test is not practical);
- the finding and its disposition.

## Scope

The audit covered every page and widget in `src/statexplore/gui` that has any of the following:

- a nested modal loop (`exec()`, `QMessageBox`, `QFileDialog`, `QInputDialog`);
- a queued signal;
- an import, fit, search or validation completion (`run_r` / `run_io`);
- an export, clipboard or code dialog;
- save, recovery or autosave.

The defect class is a callback that captures state before a user confirmation and reads the active state afterwards.

The existing EXT-A7-03, PB-D01 and PB-D03 paths are listed with their original tests and were left unchanged.

## Mechanism

All checks use the shared beta.1 primitive: `AppState.context()` together with `is_current(ctx, data=...)`. Beta.2 extends it backwards-compatibly in two ways:

- **`AppState.revision`** counts every change to the complete project state, plus every project switch. It does not change on a save. It is the authorization token for AUD-04.
- **`isolation.still(state, ctx, ds)` / `confirm_still(...)`** checks the exact project, its data/metadata revision and, optionally, the dataset object. When the check fails, the user sees a controlled refusal.

The rule applied at every corrected site is:

1. Bind the request (context, plus the object it is about) **before** the modal.
2. Check the binding again **after each** modal, immediately before acting.
3. If the check fails, refuse visibly. Never retarget the request and never act on the new state.

Four approved behaviours are unchanged:

- Old-project background completion stays isolated (45A-04).
- Data-bound historical results stay immutable (45A-05).
- Same-project behaviour is unchanged.
- Historical exports that the user explicitly requests still work.

## Findings beyond AUD-01..06

These came from an independent read-only sweep and were then checked by hand. All are fixed, and the tests named in the CSV cover them.

| Sev. | Path | Defect before the fix |
|---|---|---|
| HIGH | `r_console.import_dataset` | A's console data replaced the project opened inside the confirmation. |
| HIGH | `discovery._historical_view` and the candidate actions | A's candidate was refit, added, sent or coded in B after the question. |
| MED | `main_window._confirm_discard` / `save_project_as` / `open_dialog` | An answer given for one state was applied to another. A could be saved under B's name. |
| MED | `dataset_explorer` filter / derived variable | Written into the orphaned A while B was marked changed. |
| MED | `measurement_review` level and order | Same pattern as the filter / derived variable row. |
| MED | `validation._reserve` (holdout) | Same pattern as the filter / derived variable row. |
| MED | `mixed._reshape` | B was reshaped with columns chosen in A and then replaced. |
| MED | `treatment_panel._acknowledge` | The treat-as-continuous acknowledgement was bound to B's coding. |
| LOW | `discovery` table CSV / audit export | Under the name or folder chosen for A, B's table or audit was written. |
| LOW | `studio.copy_rows` | Copied after the drawing was withdrawn. |
| LOW | `studio._got_versions` | An unrequested drawing was made after a switch. |
| LOW | `mixed._preset_changed` | Form only. |
| LOW | `assistant.open_target` | Log only. |
| LOW | withdrawn result-window exports | Inconsistent with Reports, which already refuses. |

Two items are noted without a change:

- `studio._project_token` is id-based. It is low risk: identical content gives an identical drawing.
- The Discovery Cancel button in B cancels A's search. This is disclosed design (45A-04).

## Deterministic replay for the frozen acceptance kit

These scenarios need no timing race. The kit can hold a background import with a file large enough to stay pending, or better with a test hook in the kit runner equivalent to `ImportGate`. It then performs the injection from a `QTimer` while the dialog is open. The helper `tests/b2_iso_util.py` (`ImportGate`, `Script`, `Watchdog`) shows the pattern.

1. **AUD-01.** Open A (saved, clean) with a Welch result in Analysis Builder. Start `import_path(B.xlsx)` with the import held. Click Compare approaches. Inside the dialog, release the import and wait until the project is B. Click "Fit and compare". Expected:
   - `run_r` is never called;
   - B has no results and A has only its source result;
   - the status says "was not started".
2. **AUD-02.**
   - *Start.* Use the same set-up with the Discovery form filled, and an estimate of at least 1,000,000 so that "Large search" asks. Release the import inside the question and answer Yes. Expected: `engine.execute` is not called, both A and B have no searches, and the progress label says "Not started".
   - *Restart.* Use a partial, incompatible search: "New search from this one" with Yes. Expected: B has no searches, and A's parent is byte-identical.
3. **AUD-03.** Open A.sxp with a validated search and click Validation Export.
   - Release the import inside the folder dialog (or inside the consent question) and answer Yes. Expected: the destination folder stays empty and "Nothing was exported" is shown.
   - Variant: a same-project record completes inside the dialog. Expected: the manifest's `validation_id` is still the chosen record.
4. **AUD-04.** Open A (clean) and hold `import_path(B)`. Add a result, metadata, a search, a plot-list entry or a model, then release the import. Expected:
   - an "Import finished — unsaved changes" prompt appears;
   - Cancel keeps A with the edit;
   - Save writes the edit to A.sxp and then opens B;
   - with two imports in flight, only the newest opens.
5. **AUD-06.** In the Teaching Studio for A, show a binary model with event "No", then set the outcome to "— choose —". Import B with the same column names. Choose the outcome, x, g and x×g, then Draw. Expected:
   - recorded `event` is null;
   - the script uses `sx_lv[2]`;
   - the interaction estimate equals the independent ML fit for B's second category.
   - Control: in A with explicit "No", the estimate equals minus the "Yes" fit.
6. **Systemic.** Each `test_b2_iso_audit.py` node is a replay recipe, with the same pattern for the dialog, the release and the answer.
