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
CFA / SEM page: Cancel stops this page's runs only and now also covers invariance and nested runs; it is disabled at
once, the status shows "Stopping…", then what happened and whether the previous result is still current. An invariance
or nested panel keeps its previous table below the message.

Stop cannot interrupt Python code in the middle (for example the export of a very large data file): the page shows
"Stopping…" until that step ends, and the result is discarded.

### Every `run_r` caller

Default = a cancelled run delivers nothing. `keep_on_cancel` = what the job returned is still delivered.

| Caller | Decision | Reason |
|---|---|---|
| widgets/validation_panel | keep_on_cancel + token | documented (v1.3.3 validation_methods.md): completed folds / draws are kept, status "cancelled". Stop R now also gives "cancelled" (was "failed") |
| pages/studio `start_export` | keep_on_cancel | a finished export folder is on the disk: reported as exported; an interrupted one fails and is cleaned up |
| pages/studio (versions, render, prediction grid) | default | drawings and values only; temporary folder |
| sem/controller: fit, bootstrap fit, invariance, nested | default | nothing partial is kept; bootstrap watches the same token |
| pages/amd_structured: search, validation | default | no partial record is documented for this page; v1.7.0 could record a stopped search with the interrupted candidate as "failed" and the rest fitted |
| pages/validation: CV, holdout, prediction, stability, procedure | default | one result per run |
| pages/analysis_builder: run, compare | default | nothing recorded (its Cancel tooltip says so) |
| pages/discovery `_submit` (refit, details, code) | default | single results; the search itself uses `run_io` with its own cancel and resume |
| pages/missing_data (6: pooling, contrasts, sensitivity) | default | files only in the session's temporary folder; imputation runs use `run_io` with their own cancel |
| pages/comparison, agreement, long_builder, mixed_builder, mixed (2), factor, mlmed, reliability, eda, survey, screening, scale_dev | default | single results, no files outside the session's temporary folder |
| pages/teaching (2), simple (R check), main_window (R start-up check) | default | nothing recorded; the start-up check says "R stopped by the user", not "R not available" |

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
- Exports (`viz/sem_diagram.py`): names over 24 characters are wrapped; indicators of middle-column SEM factors get room
  for their loading labels; the disturbance of a last-column factor moves to its left when a loading label would hit it.

Measured (tests): every one of the 42 node names has >= 7 px of ink at the default view and can be scrolled into view;
no node boxes overlap; in 6 export cases x 2 solutions no text or shape leaves the page, no labels overprint, smallest
text 7.5 pt; SVG text extents lie inside the viewBox; the PDF and PNG page equals the SVG page. PNGs were also inspected.

Control models: 2 x 3 in the model diagram has the v1.7.0 transform; the 2 x 3 CFA layout is identical; in the tab at
900 px it is the same drawing at the same size. In a tab too narrow for readable labels (about 740 px for this model) it
now scrolls instead of shrinking. SEM diagrams with a middle-column factor are a little wider than in v1.7.0.

Limits. The nominal page of a 6 x 6 diagram is large (CFA 44 x 15 inches): its 9 / 7.5 pt labels are legible at that
size, not after shrinking it to a letter page. With long names a structural path may pass behind indicator boxes (as in
v1.7.0). The base-R view (`analysis/sem/rviews.py`, not changed) uses the same spacing but draws long names on one line.
No report embeds the diagram (publication export writes SVG, PDF and PNG files), so there is no HTML / DOCX route.

## Tests

- `tests/test_v171_stop_lifecycle.py` (40; no R, every phase reached with events), `tests/test_v171_stop_r.py` (5, real R:
  Stop in an active bootstrap fit, an ordinary fit, the data export, R start-up and an invariance run; the rerun equals
  the uncancelled reference exactly; no R process left), `tests/test_v171_stop_diagram.py` (35).
- Red on the unfixed code: lifecycle 34 of the first 37, real R 5 of 5, diagram 16 of 35 (the others are controls or were
  already met). The late-export case was added with its fix; without the opt-in it is red.
  Some red cases fail on the missing control or argument itself (Reset view, `label_rect`, `wrap`).
- Successor edits: `run_r` stand-ins in `tests/test_pb_iso.py`, `tests/b2_iso_util.py` and `tests/test_a5_screen.py` accept
  keyword options. No assertion changed.
- Green on the final code: 40 + 5 + 35 above; related suites 462 passed, 1 failed in six runs (v1.7.0 GUI, stress, R
  leak, bootstrap, results, admissibility and engine tests; the isolation, late-result and cancel tests of v1.3.1 to
  v1.5; Studio; Visualization; `test_gui.py`), the new tests included in that count. The full suite was not run.
- Two inherited tests fail in some runs and fail in the same way on the unchanged base code (same command, same files):
  - `test_gui.py::test_analysis_builder_runs_regression`: a race in the test. It calls the page's Run while the window's
    R start-up check (a 300 ms timer) has disabled the Run button, so nothing is submitted and the test times out. It
    passed in two of the runs with the new code and failed in the later ones.
  - `test_a5_viz.py::test_ext_a4_04_copying_individual_rows_asks_first`: passes alone, fails after the GUI and isolation
    files in one process (the selected table row is lost). Cause not established.

## Open

- The two inherited tests above are outside this workstream's scope and were not changed.
- Full accessibility and DPI qualification stays on the v1.8 schedule.
- Owner question: is a poster-size page acceptable for large publication diagrams, or is a page-size layout wanted later?
