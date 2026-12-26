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
| ata_gui.py line 810 and its byte-identical twin qa/ata_adapter/worker/gui_worker.py | not changed here (owned by `rec`, corrected there in 919440cb) |

Not affected (they do not use `run_r`): discovery search, imputation runs, power simulation, R console.

## Diagrams (R170G-7-LABELS)

Root cause. Every view scaled the whole drawing to the pane: 6 x 6 opened at 0.29 (CFA) or 0.10 (SEM), about 4 px or
1 px text. In the exports, loading labels of middle-column SEM factors touched or overprinted (also at 3 items), and
names were never wrapped (6 x 6 with long names: 162 x 42 inches, an image Qt refuses to open).

Change.
- `ZoomView` (`gui/sem/diagram.py`), used by the model diagram and the results' Diagram tab: zoom in / out, Ctrl + wheel,
  Fit view, Reset view, scroll bars. One rule for the default view: the whole diagram whenever its text is then still at
  least 7 px high, else the smallest scale at which it is, with scrolling. Because the second scale is the limit of the
  first, the scale never jumps on a resize. Limits, measured with Segoe UI: 0.75 in the model diagram, 0.38 of the
  200 dpi drawing in the tab. Default and fit follow a resize until the user zooms; the user's own zoom is kept. Fit view
  remains an overview: its labels are small for a large model.
- Model diagram: factors below each other stand closer together (250 instead of 380 units; 130 instead of 170 from a
  factor to its indicators). REC-S1 needed this: at 1536 x 864 the pane is about 400 to 500 px wide and 500 px high, where
  v1.7.0 showed a 2 x 3 model whole at 0.68 to 0.69 with 6 px names in Segoe UI. It is now whole at 0.94 with 8 px.
- Results tab: the view buttons have their own row at the left. The results panel can be wider than its pane, and at
  1366 x 768 and 1536 x 864 the buttons at its right end were cut off or outside (review R3-1).
- Model diagram: a name that does not fit its box is broken into lines with the end of the name kept; the tooltip has the
  full name.
- Path routing: a structural path or covariance that would run over another node, a residual circle or a printed number
  takes the flattest clear arc, on either side; clear paths keep their course. A number that would stand among those of
  other paths, or on another line, moves along its own path if there is a clearer place. A residual covariance that cannot leave its residual circle without running
  behind a box (long names, different factors) is drawn between the two indicators, and the footer says what it means.
- Exports (`viz/sem_diagram.py`): names over 24 characters are wrapped; indicators of middle-column SEM factors get room
  for their loading labels; factors below each other in a middle column stand further apart (the lower one's disturbance
  circle covered a residual value of the upper one); the disturbance of a last-column factor moves to its left when a loading label would hit it.

Measured by the tests:
- Model diagram, with DejaVu Sans and with Segoe UI (loaded from their files, because the offscreen platform has no
  fonts): each of the 42 node names of a 6 x 6 model has >= 7 px of ink at the default view and can be scrolled into view;
  no node boxes overlap.
- Default view for models 1x3, 2x3, 2x6, 3x3, 4x4 and 6x6 at pane widths 400 to 1200 px: whole whenever legible, never below
  the limit, no jump; three heights in the model diagram, one in the tab. In the real main window 1x3 and 2x3 open whole
  with >= 7 px names at 1366 x 768, 1440 x 900, 1536 x 864, 1600 x 900 and 1920 x 1080.
- Exports: in 6 cases x 2 solutions no text or shape leaves the page and no labels overprint; smallest text 7.5 pt; SVG
  text extents lie inside the viewBox; the PDF and PNG page equals the SVG page.
- Paths, read from the drawn figure, for the 17 structures of the test (the reviewer's included) with short and long
  names: no path, path number or residual value lies on an indicator box, factor or residual circle, and no numbers overprint.
  This covers these structures, not every possible model. Paths crossing each other are not counted.
PNGs were also inspected.

**OWN-171-17 (PROPOSED, for the owner).** In crowded models a line can still run through a number that is not its own. The
test pins the count per structure; 29 of the 34 drawings have none. What remains (name length in brackets):

| Structure | Line through number |
|---|---|
| mediation, 3 items (long) | loading F2 - x22 through the number of F1 - F3 |
| all earlier factors (long) | path F2 - F4 through the residual value of F4 |
| residual covariances (short) | the residual arrow of x12 runs under the number of x11 - x13 |
| residual covariances across factors (short) | the residual arrow of x22 runs under the number of x21 - x23; the arc x13 - x22 touches the residual value of x22 |
| residual covariances across factors (long) | the arc x13 - x22 runs through the residual value of x21 |

Render: `OWN-171-17_crowded_paths.png` (residual covariances across factors, short names). Proposal: accept; a full routing engine would be new
scope.

Control models: the 2 x 3 CFA export is identical to v1.7.0. In the model diagram the 2 x 3 model opens whole and larger than
in v1.7.0; its factors stand closer together. In the results tab it is the same drawing at the same size from about 620 px
tab width. At ordinary window sizes that tab is only about 380 to 590 px wide: v1.7.0 showed the page whole there with
names of about 4 to 6 px, now it opens at 7 px and scrolls sideways; Fit view shows it whole. SEM exports with a
middle-column factor are a little wider than in v1.7.0.

Limits. The nominal page of a 6 x 6 diagram is large (CFA 44 x 15 inches): its 9 / 7.5 pt labels are legible at that
size, not after shrinking it to a letter page. At 1280 x 720 a 2 x 3 model needs scrolling in the model diagram. The base-R view (`analysis/sem/rviews.py`, not changed) uses the same spacing but draws long names on one line.
No report embeds the diagram (publication export writes SVG, PDF and PNG files), so there is no HTML / DOCX route.

## Tests

- `tests/test_v171_stop_lifecycle.py` (48; no R, every phase reached with events), `tests/test_v171_stop_r.py` (5, real R:
  Stop in an active bootstrap fit, an ordinary fit, the data export, R start-up and an invariance run; the rerun equals
  the uncancelled reference exactly; no R process left), `tests/test_v171_stop_diagram.py` (95).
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
- REC-S1: the kit's window case X171 was run on a patched copy of the `rec` branch (919440cb) with this branch's sources:
  the 8 Stop and 4 diagram checks pass, small_control included (scale 0.95, 9 px names in a 516 x 504 px view). The
  3 checks that fail there (AUD170-001 / -002) need the corrections of group `pre`, which that copy does not have.
- Third round, red before the change: the crowded-path structures of the reviewer, and 4 of 34 drawings in which a
  disturbance circle covered a residual value.
- Fourth round: the view-button test is red on the previous layout at both window sizes and green now.
- Green on the final code: 95 diagram and 48 life cycle tests, and the v1.7.0 SEM GUI, results and R view tests. Run before
  the last small changes of the exports and the tab, and not repeated: the real-R Stop tests, the isolation tests, the B1
  kit test file with A7-P01 and the X171 window case (all passed), and 503 related tests of the second round (0 failed).
  The full suite and a packaged build were not run.

## Open

- Owner question (review F4): the nominal page of a 6 x 6 export is about 44 x 15 inches (CFA) or 43 x 6 (SEM), 68 x 21 with
  long names. Is that acceptable, or is a page-size layout wanted later? The page layout was not changed.
- OWN-171-17 (PROPOSED): numbers crossed by a line in crowded models, see above.
- After the merge with `rec`: remove the exception for `ata_gui.py` in
  `test_STAND_INS_in_the_source_accept_the_run_r_signature` (no longer needed).
- Full accessibility and DPI qualification stays on the v1.8 schedule.

## Added after round 4 of the review (nothing above is changed)

**The five drawings of OWN-171-17, as the reviewer describes them.** No number overprints another and no path is hidden.

| Drawing | What a reader sees |
|---|---|
| mediation, 3 items, long names | the number of F1 - F3 sits on the loading line F2 - x22, directly above that loading's own number |
| all earlier factors, long names | the arc F2 - F4 runs through the end of the disturbance value of F4 |
| residual covariances, short names | the number of x11 - x13 covers the residual arrow of x12 |
| residual covariances across factors, short names | the number of x21 - x23 covers the residual arrow of x22; the arrowhead of x13 - x22 overlaps the first digits of the residual value of x22 |
| residual covariances across factors, long names | the arc x13 - x22 runs through the residual value of x21 |

**R4-1 (P4, description).** An arc between two residuals also crosses the residual values of its own two ends. Example: residual covariances, short names,
x12 - x24 runs through "(0.04)" of x12 and "0.51" of x24. The count of 5 of 34 leaves the own ends of an arc out by design, so it understates what a
reader sees. The values stay readable.

The reviewer recommends accepting OWN-171-17. The decision stays PROPOSED.
