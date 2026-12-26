# v1.7.1 workstream stop: Stop life cycle and large SEM diagrams

Tracker rows V171-03 (R170E-P3-5) and V171-04 (R170G-7-LABELS). Base: v1.7.0 build 3d2316f9.

## Stop (R170E-P3-5)

Root cause. `AppState.cancel_r` only killed the R process and set one session-wide flag. The flag was read only when a
task FAILED. So:

| Phase when Stop was pressed | v1.7.0 | v1.7.1 |
|---|---|---|
| queued | ran and delivered its result | never starts; "had not started" |
| R starting | ignored (no worker yet) | the starting process is ended |
| preparing / exporting data | R killed, then restarted by the task's next request; result delivered | no further R request; result discarded |
| R request in flight | cancelled | cancelled (unchanged) |
| parsing after R answered | result delivered | result discarded |
| finished, completion not handled | result delivered | "had just finished; its result was discarded" |
| delivered | nothing | nothing; Stop is already disabled |

A task submitted while a cancelled one was winding down also inherited the flag (its own errors were reported as
cancellations). Found on the way and fixed by the same change: closing the window, or changing the R path in Settings,
while a job was between two R requests let that job start a new R process that nobody owned (orphan Rscript).

Change (`gui/state.py`): each task has its own cancellation token and phase. `run_r` returns the task; `cancel_r(task)`
cancels that one, `cancel_r()` (the main window's Stop R) every R task submitted so far, never a later one. The kill and
the phase change share a lock, so the kill cannot hit the next task. The application's worker (a small subclass there;
`rbridge/worker.py` and `worker.R` are untouched) refuses R work for a cancelled task or for a worker that was shut
down. `r_cancellable_changed` drives the Stop buttons. "R ready" is shown again after a restart.
The Validation panel's and the Analysis Builder's own Cancel also name their own task, so another page's queued run is
not cancelled. CFA / SEM page: Cancel stops this page's runs only and now also covers invariance and nested runs; it is disabled at
once, the status shows "Stopping…", then what happened and whether the previous result is still current. An invariance
or nested panel keeps its previous table below the message.

Stop cannot interrupt Python code in the middle (for example the export of a very large data file): the page shows
"Stopping…" until that step ends, and the result is discarded.

### Every `run_r` caller

Default = a cancelled run delivers nothing. `keep_on_cancel` = what the job returned is still delivered; a job cancelled
while it was queued never starts, with either setting.

| Caller | Decision | Reason |
|---|---|---|
| widgets/validation_panel | keep_on_cancel + token | documented (v1.3.3 validation_methods.md): completed folds / draws are kept, status "cancelled". Stop R now also gives "cancelled" (was "failed"). Cancelled while queued: no record, the panel says so |
| pages/studio `start_export` | keep_on_cancel | a finished export folder is on the disk: reported as exported; an interrupted one fails and is cleaned up |
| pages/studio (versions, render, prediction grid) | default | drawings and values only; temporary folder |
| sem/controller: fit, bootstrap fit, invariance, nested | default | nothing partial is kept; bootstrap watches the same token |
| pages/amd_structured: search, validation | default | no partial record is documented for this page; v1.7.0 could record a stopped search with the interrupted candidate as "failed" and the rest fitted |
| pages/validation: CV, holdout, prediction, stability, procedure | default | one result per run |
| pages/analysis_builder: run, compare | default | nothing recorded (its Cancel tooltip says so) |
| pages/discovery `_submit` (refit, details, code) | default | single results; the search itself uses `run_io` with its own cancel and resume |
| pages/missing_data (6: pooling, contrasts, sensitivity) | default | files only in the session's temporary folder; imputation runs use `run_io` with their own cancel |
| pages/comparison, agreement, long_builder, mixed_builder, mixed (2), factor, mlmed, reliability, eda, survey, screening, scale_dev | default | single results, no files outside the session's temporary folder |
| pages/teaching: drawing | default | single result |
| pages/teaching: flexplot check | default | a check that did not complete concludes nothing: flexplot stays available and is checked again when chosen (it was reported as "not installed" and disabled) |
| pages/simple (R check), main_window (R start-up check) | default | nothing recorded; the start-up check says "R stopped by the user", not "R not available" |

All other error callbacks show the message they receive and draw no conclusion from it.

Code that REPLACES `run_r` (acceptance kit). The first version of this table left it out, and the Validation panel's new
options broke the kit's B1 replay step (A7-P01):

| Stand-in | State |
|---|---|
| acceptance/cases_b1.py (counting wrapper, 3 restore lambdas, 3 recorders) | accept and forward / ignore the options |
| acceptance/cases_b2.py, acceptance/cases_v150.py (recorders) | accept the options |
| ata_gui.py line 810 and its byte-identical twin qa/ata_adapter/worker/gui_worker.py | NOT changed (owned by `rec`; a test requires the two to be equal). Works today: it is active only around a Teaching drawing, which passes no options |

Not affected (they do not use `run_r`): discovery search, imputation runs, power simulation, R console.

## Diagrams (R170G-7-LABELS)

Root cause. Every view scaled the whole drawing to the pane: 6 x 6 opened at 0.29 (CFA) or 0.10 (SEM), about 4 px or
1 px text. In the exports, loading labels of middle-column SEM factors touched or overprinted (also at 3 items), and
names were never wrapped (6 x 6 with long names: 162 x 42 inches, an image Qt refuses to open).

Change.
- `ZoomView` (`gui/sem/diagram.py`), used by the model diagram and the results' Diagram tab: zoom in / out, Ctrl + wheel,
  Fit view, Reset view, scroll bars. Default view: the whole diagram when its labels stay readable at that size, else a
  readable minimum scale (0.85 model diagram; 0.44 of the 200 dpi drawing in the tab) with scrolling. Default and fit
  follow a resize until the user zooms. Fit view remains an overview: its labels are small for a large model.
- Model diagram: a name that does not fit its box is broken into lines with the end of the name kept; the tooltip has the
  full name.
- Path routing: a structural path or covariance that would run over another node, a residual circle or a printed number
  takes the flattest clear arc, on either side. Paths that were clear keep their course.
- Exports (`viz/sem_diagram.py`): names over 24 characters are wrapped; indicators of middle-column SEM factors get room
  for their loading labels; the disturbance of a last-column factor moves to its left when a loading label would hit it.

Measured (tests, with DejaVu Sans and with Segoe UI, the Windows interface font, both loaded from their files because the
offscreen platform has no fonts): every one of the 42 node names has >= 7 px of ink at the default view and can be
scrolled into view; no node boxes overlap; in 6 export cases x 2 solutions no text or shape leaves the page, no labels overprint, smallest
text 7.5 pt; SVG text extents lie inside the viewBox; the PDF and PNG page equals the SVG page. In 11 structures
x short / long names no path or number lies on a box, factor or residual circle and no numbers overprint, read from the
drawn figure. PNGs were also inspected.

Control models: 2 x 3 in the model diagram has the v1.7.0 transform; the 2 x 3 CFA layout is identical; in the tab at
900 px it is the same drawing at the same size. In a tab too narrow for readable labels (about 740 px for this model) it
now scrolls instead of shrinking. SEM diagrams with a middle-column factor are a little wider than in v1.7.0.

Limits. The nominal page of a 6 x 6 diagram is large (CFA 44 x 15 inches): its 9 / 7.5 pt labels are legible at that
size, not after shrinking it to a letter page. In crowded models a path may still cross a residual's printed value or
another path. The base-R view (`analysis/sem/rviews.py`, not changed) uses the same spacing but draws long names on one line.
No report embeds the diagram (publication export writes SVG, PDF and PNG files), so there is no HTML / DOCX route.

## Tests

- `tests/test_v171_stop_lifecycle.py` (47; no R, every phase reached with events), `tests/test_v171_stop_r.py` (5, real R:
  Stop in an active bootstrap fit, an ordinary fit, the data export, R start-up and an invariance run; the rerun equals
  the uncancelled reference exactly; no R process left), `tests/test_v171_stop_diagram.py` (63).
- Red on the v1.7.0 code: lifecycle 34 of the first 37, real R 5 of 5, diagram 16 of the first 35 (the others are controls
  or were already met). Some red cases fail on the missing control or argument itself (Reset view, `label_rect`, `wrap`).
- Red on the first version of this workstream (review round): 7 lifecycle tests (own Cancel, queued validation, flexplot
  check, stand-ins) and 14 of 22 path-routing cases; the reviewer's kit probe failed 3 of 3 checks. All are green now.
- Successor edits, no assertion changed: `run_r` stand-ins in `tests/test_pb_iso.py`, `tests/b2_iso_util.py` and
  `tests/test_a5_screen.py`, and `cancel_r` stand-ins in `tests/test_a5_screen.py` and `tests/test_w1_09_interface.py`,
  accept the new arguments.
- Two inherited tests had set-up defects that also show on the unchanged base code; set-up corrected, red before / green
  after:
  - `test_w1_09_interface.py` left the application's keyboard state at Shift after a simulated Ctrl+Shift+N, so a later
    test's row selection selected nothing (`test_ext_a4_04_copying_individual_rows_asks_first`). It is released now.
  - `test_gui.py::test_analysis_builder_runs_regression` called Run while the window's R start-up check had disabled it.
    It waits for the end of that check now.
- Green on the final code: the 47 + 63 above, and 503 passed, 0 failed in six related runs (the real-R Stop tests; the
  whole B1 kit test file with A7-P01 and its GUI steps; the B2 and v1.5.0 kit case tests; v1.7.0 GUI, results, stress, R
  leak, bootstrap and engine tests; the isolation, late-result, Studio and Teaching tests; `test_gui.py`). The full suite
  and a packaged build were not run.

## Open

- Owner question (review F4): the nominal page of a 6 x 6 export is about 44 x 15 inches (CFA) or 43 x 6 (SEM), 68 x 21 with
  long names. Is that acceptable, or is a page-size layout wanted later? The page layout was not changed.
- `rec`: make the stand-in in qa/ata_adapter/worker/gui_worker.py line 810 (and src/statexplore/ata_gui.py, same bytes)
  accept `**kw`, then remove the exception in `test_STAND_INS_in_the_source_accept_the_run_r_signature`.
- Full accessibility and DPI qualification stays on the v1.8 schedule.
