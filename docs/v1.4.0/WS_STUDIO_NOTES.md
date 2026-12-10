# v1.4.0 final corrections — workstream `studio` (Visualization Studio prediction grid)

Branch `f/studio` from `b2ddb94`. Scope: B3-MAN-03 (directive §2) and the §3 endpoint-extrapolation observation.
Only `src/statexplore/gui/pages/studio.py` changed (plus the new test file and these notes). `worker.R`,
`viz/predict.py`, `viz/predict_basis.py`, contracts, limits and the acceptance kit are unchanged.

## B3-MAN-03 — large-data prediction refusal reason not visible

**Root cause.** `StudioPage._fill_panels` wrote the refusal (`Not available: … [PRED-NO-ROWS]`) only into
`grid_note`, a label inside `grid_box`. `_panel_changed` / `_mode_changed` show `grid_box` only when the GRID panel is
selected, and GRID is added to the panel combo only when `viz.predict.assess(result).ok`. So the reason was written
exactly when it could never be shown. Also `grid_note` was not cleared when no result was selected (stale after a
project switch), and a basis-only result (ordinal / multinomial / mixed / survey with a stored basis but no plot
panels) that is refused said "its prediction grid is computed from the prediction basis" with an empty panel list.

**Reproduced.** On the exact Beta.3 tree (`E:\sx_b3_fin`, 0eaad5b), b1_big.csv (20,001 rows, kit generator) with
`y ~ g + ns(x)`: no visible QLabel on the shown Studio contains `[PRED-NO-ROWS]` (raw red output below). The fit and
its eligibility are correct (`PRED-NO-ROWS`, "storage limit"). No refit happened in Beta.3 either: the ledger shows no
fitting script.

**Severity.** P2 kept (the directive's provisional P2: required disclosure of an approved budget refusal failed; no
wrong numbers).

**Correction (studio.py).**
- New result-level label `pred_note` (in the always-shown "Analysis result" box, accessible name "Prediction grid
  availability", selectable). Whenever `assess()` refuses the selected result it shows
  `Editable prediction grid not available for this result: <reason> [<CAPABILITY-ID>]`, also when the result has no
  panel at all (then `res_note` also says the grid is not available instead of the misleading basis text).
- `_fill_panels` clears `pred_note`, `grid_note` and the grid-default state first, on every selection change, project
  change (`project_changed` → `_invalidate` → `refresh` → `_fill_results` → `_fill_panels`) and when nothing is
  selected.
- Eligible results are unchanged (GRID panel offered, `grid_note` shows the PRED-OK reason in the grid box). Stored
  plots of refused results are still listed and drawn. Limits unchanged: 20,000 stored analysed rows
  (`plots.MAX_POINTS`), 200,000 row predictions (`predict.ROW_BUDGET`); no truncation, no refit, no new route.

**Sibling audit (same hidden-reason class).** Prediction-route IDs: every `assess()` refusal of a listed result goes
through `_fill_panels` (PRED-NO-ROWS, PRED-NO-BASIS, PRED-LINK, PRED-VARIABLE-TYPE, PRED-NO-COVARIANCE,
PRED-TERM-UNSUPPORTED, PRED-NO-DESIGN, PRED-ANOVA-EMM, PRED-NOT-MODEL, PRED-MIXED/GEE/CLASS-PROB/SURVEY for listed
results) and is now shown at result level. Request-time IDs (PRED-BUDGET, PRED-REQUEST, PRED-PI-*, PRED-OVERFLOW,
PRED-OUTPUT, PRED-UNVERIFIED, PRED-SURVEY-AVERAGE, PRED-MIXED-MARGINAL, PRED-BASIS-MISMATCH) are raised at Generate and
shown in the Studio status line. That status line lives in the "Preview" tab and nothing brought the tab forward: a
refusal raised while the R code / Plot data / Teaching / Audit tab was selected was not visible (same class).
Corrected: a new `_refusal()` sets the status and selects the Preview tab; used by `_show_error` (all drawing /
grid / payload refusals), `open_result` ("no Studio route"), export refused / failed, copy refused and save refusals.
Results without panels or basis are not listed in the Studio; `open_result` states their reason (now visibly).

A read-only GUI-wide audit found the same class outside this workstream's area (not changed here, see "Open"):
- `pages/studio.py` `_update_actions`: Export / Save are disabled on a `snapshot_problem` without showing that
  reason anywhere (the plot on screen is merely out of date; Generate redraws). P3 candidate.
- `pages/eda.py` CodeDialog: the `code_refusal(kind)` reason only in the disabled bundle button's tooltip.
- `pages/mixed.py` `_sync_approaches` / `_done`: approach-comparison and plots refusals only as disabled-button
  tooltips (no visible reasons line, unlike Analysis Builder's `ResultActions.reasons`).
- `pages/survey.py` / `pages/validation.py` `studio_btn`: "No Studio route: …" only as tooltip; tooltip not reset in
  `_clear_output` (stale after a project switch).
- `pages/screening.py` `show_result`: `S.validate_record` problems only in the disabled send button's tooltip; stale
  tooltip after `_clear_output`.
- `widgets/validation_panel.py` `set_run`: refused targets are disabled combo items with item tooltips; `set_run(None)`
  leaves the previous run's disabled items / reasons.
- `pages/discovery.py` `_fill_structures` (refused clustered structures dropped silently) and `_study_changed`
  (workflow B disabled controls, reason only as a status tip).
- Minor: `main_window.py` QMenu action tooltip (never shown) and R start failure only in `r_label` tooltip.

**Tests** (`tests/test_f140_studio.py`, all real widgets on a shown top-level `StudioPage`, offscreen):
- `test_b3_man_03_exact_20001_row_refusal_is_visible_with_id_and_no_refit` — kit-generated b1_big.csv (20,001 rows),
  real spline lm and an eligible plain lm on the same data; selecting the spline fit shows `[PRED-NO-ROWS]` + the
  storage-limit reason (`isVisible()` on the shown page; the reason is the result-level label); no GRID panel, grid box
  hidden; the stored coefficient panel still draws; switch to the eligible result (no reason, GRID offered, grid box
  shown) and back; real `state.set_project` to another project (cleared), back to A (shown), to None (cleared).
  Worker ledger (class-level wrap of `RWorker.request`, the single path of `run()`, + `viz.predict.build`): 0 requests
  and 0 builds for every selection / project switch; drawing the stored panel = 1 `run` request with no fitting call
  (`lm(` / `glm(` / `clm(` / `update(` …) and no prediction build. Screenshot saved.
- `test_b3_man_03_boundary_20000_rows_is_eligible_within_the_row_prediction_budget` — first 20,000 rows of the same
  file: eligible (no refusal), GRID offered; standardized grid of 3 values (20,000 × 3 × 3 with slopes = 180,000 ≤
  200,000) computed from the stored basis (1 build, no fitting script); 4 values (240,000) refused `PRED-BUDGET` before
  R (no worker request) with the reason visible while the R code tab was selected (Preview brought forward).
- `test_b3_man_03_contract_refusals_are_visible_including_without_any_panel` — real b1_d10 fits; existing IDs
  unchanged and each visible at result level in its own project: basis-only ordinal clm with rows not stored
  (`PRED-NO-ROWS`, NO panel at all), spline lm without a basis (historical, `PRED-TERM-UNSUPPORTED`), unavailable basis
  and malformed basis (`PRED-NO-BASIS`), unsupported link (`PRED-LINK`), historical lm without covariance
  (`PRED-NO-COVARIANCE`), one-way ANOVA (`PRED-ANOVA-EMM`); after each, an eligible result in a new project shows no
  reason. 0 worker requests.

**Red / green.** Red on Beta.3: `E:\sx_v140f_work\studio\red\red_raw.txt` (all 5 tests fail semantically: "no visible
text states the refusal [PRED-NO-ROWS]" ×2; boundary: the PRED-BUDGET status label not visible after switching tab;
§3 below). Green: `E:\sx_v140f_work\studio\green_raw.txt` (5 passed). Screenshots:
`E:\sx_v140f_work\studio\shots\green\b3_man_03_20001_refusal.png`, `…\b3_man_03_no_panel_refusal.png`.

**Status:** fixed pending verification.

## §3 observation — false extrapolation note on the default grid (spline and ordinal standardized)

**Root cause (reproduced).** Two independent causes in `StudioPage.grid_spec` / `_focal_changed`:
1. The default grid was `[a + (b - a) * i / (n - 1)]`; for i = n − 1 this is `a + (b - a)`, which is not `b` in
   binary floating point. b1_d10.csv: observed x = −3.0948 … 2.7104 (exact), last grid value `2.710400000000001` >
   2.7104, so `predict._assemble` / `predict_basis.assemble` (`x > hi_x`) correctly reported "Part of the grid lies
   outside the observed range of x (-3.0948 to 2.7104)". This is the owner's observation (same text on Beta.3, both
   the spline lm and the ordinal clm). Independent check: plain Python `-3.0948 + (2.7104 - -3.0948)` =
   2.710400000000001.
2. The grid ends were read back from the 6-decimal `QDoubleSpinBox`es: data with more decimals were rounded, e.g.
   min −3.0948126 → −3.094813 (outside) and max 2.7104006 → 2.710401 (outside), so the default request itself was
   outside the observed range (a second false note; or, rounded inward, a default that silently did not reach the end).

The extrapolation calculation itself (`min/max` of the stored analysed values, strict comparison) is correct and was
not changed; no threshold changed.

**Correction (studio.py).** `_focal_changed` records `(result id, focal, shown from, exact min, shown to, exact max)`;
`grid_spec` uses the exact observed end when the spin box still shows the default value (an edited end is used exactly
as typed, never clamped), and sets the last grid value to the requested end exactly. Interior values are unchanged;
the last value moves by at most a few ulps (2.710400000000001 → 2.7104). Saved plots keep their stored explicit values.

**Tests.**
- `test_b3_s3_default_grid_spans_exactly_the_observed_range_spline_and_ordinal` — b1_d10.csv, spline lm and ordinal
  clm, standardized default grid via the GUI (Generate): no extrapolation note, first/last value = observed min/max
  exactly. Positive controls: `grid_to` = 3.5 → exactly one note "(-3.0948 to 2.7104)", last value 3.5 (not clamped);
  edited `grid_from` = −2.5 used as typed.
- `test_b3_s3_spinbox_rounding_never_moves_the_default_grid_outside_the_observed_range` — 7-decimal x (design route,
  conditional lm): spin boxes show −3.094813 / 2.710401, the request uses −3.0948126 / 2.7104006, no note; a far end
  −4.0 is honoured with the note.
- Red on Beta.3: the note text `(-3.0948 to 2.7104)` and `(-3.09481 to 2.7104)` (raw output above).

**Status:** fixed pending verification. Classification: P3 presentation defect (false warning, correct numbers);
corrected in this delivery.

## Existing tests run (targeted, one file at a time, `t_studio.bat`)

Command form: `cmd.exe /c 'E:\sx_v140f_work\t_studio.bat <label> tests\<file>.py'` (raw output
`E:\sx_v140f_work\studio\reg_<file>.txt`).

| file | result |
|---|---|
| tests/test_f140_studio.py (new) | 5 passed (green_raw.txt); 5 failed on Beta.3 (red/red_raw.txt) |
| tests/test_a7_studio.py | 26 passed |
| tests/test_a6_gui.py | 22 passed |
| tests/test_b3_iso.py | 15 passed |
| tests/test_pb_iso.py | 34 passed |
| tests/test_a5_viz.py | NOT COMPLETED: stopped by the integrator's time box at ~22 tests, all passing so far (no failure printed) |
| tests/test_a4_viz.py, test_a6_viz.py, test_a7_pred.py, test_pb_d10.py | NOT RUN (time box) |

Note: the last edit to `studio.py` (re-indenting one continuation line in `open_result`, whitespace only) was made
while test_a7_studio was running; the later files ran on the final code.

**Next steps to resume:** run, one at a time, test_a5_viz, test_a4_viz, test_a6_viz, test_a7_pred, test_pb_d10 (and
optionally test_a6_gui / test_a7_studio again on the final commit); `viz/predict*.py` did not change, so the last two
cover only the unchanged prediction modules plus the Studio GUI tests inside them.

## Functions touched outside the obvious area (merge risk)

Only `gui/pages/studio.py`: `__init__` (new label, new attribute), `_fill_panels`, `_focal_changed`, `grid_spec`,
`open_result`, `_show_error`, new `_refusal`, `copy_rows`, `start_export`, `_export_failed`, `save_plot` (status lines
routed through `_refusal`). Any other workstream editing these Studio functions must merge by hand.

## Proposed kit (frozen) checks (integrator)

- `F140.studio.no_rows_visible`: b1_big.csv spline lm in a shown StudioPage: `pred_note.isVisible()` and text contains
  `[PRED-NO-ROWS]` and "storage limit"; no GRID item; 0 worker requests / 0 `predict.build` calls for the selection.
- `F140.studio.boundary_20000`: first 20,000 rows eligible, 3-value standardized grid computed (no fitting script),
  4 values `PRED-BUDGET` before R.
- `F140.studio.default_grid_ends`: b1_d10 spline / ordinal default standardized grid: values[0] == −3.0948,
  values[-1] == 2.7104, no "outside the observed range" note; grid_to 3.5 → note present.

## Open / owner decisions

- The GUI-wide tooltip-only refusal sites listed above (mixed, eda, survey/validation studio button, screening send,
  validation targets, discovery structures, main-window menu) are the same disclosure class but outside this
  workstream; recommended as P3 with owner approval or a follow-up correction by their owners. Studio Export / Save
  disabled-without-reason is the Studio-local member of that list (not changed: not an eligibility refusal;
  Generate redraws the current settings).
