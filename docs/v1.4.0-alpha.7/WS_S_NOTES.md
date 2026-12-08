# Alpha.7 workstream S (Visualization Studio): notes

Branch `a7/studio`. Tests: `tests/test_a7_studio.py` (26 tests). Statuses use the directive's vocabulary. Nothing here
has had independent verification.

## EXT-A6-01 (P2): Save plot to project did nothing when clicked

**Status: fixed pending verification.**

- Cause confirmed with a real click (`qtbot.mouseClick`) on the old code: Qt's `clicked(bool)` delivered
  `checked=False` into `save_plot(name)`. The dialog was skipped and `name.strip()` raised
  `AttributeError: 'bool' object has no attribute 'strip'` inside the Qt event loop. Nothing was saved and nothing was
  shown.
- `gui/pages/studio.py`:
  - new `_save_clicked(*_signal_args)` adapter. Both the button and Ctrl+Shift+S use it, and it always opens the name
    dialog;
  - `save_plot(name=None)` keeps the programmatic named save. It raises `TypeError` for a non-`str` name, so a stray
    signal argument fails loudly instead of being treated as a name;
  - every outcome is visible. With no drawing, there is a status message and a message box. A stale drawing gives the
    existing warning. Cancel gives a status message. A blank name gives a warning. A failed `_record` / append gives a
    warning with the error. Success gives a status message naming the plot;
  - the Saved list and dirty state change only after a successful save. The list switches to "Saved plots" and selects
    the new entry.
- The same bug class was found and fixed elsewhere (`clicked` connected to a method whose first parameter is
  optional). These three behaved correctly by coincidence, because `False` is falsy, and now use explicit adapters:
  - `analysis_builder.py` fav_btn → `_toggle_favourite(key=None)`;
  - `discovery.py` audit_btn → `_export_audit(folder=None)`;
  - `widgets/report_view.py` "Copy section" → `copy(whole=False)`.
- Tests:
  - `test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save`: real click and Ctrl+Shift+S through
    the shortcut map, cancel, blank name, programmatic save, `TypeError`, and a failed save leaving lists and dirty
    state unchanged. Red on the old code with the AttributeError above.
  - `test_ext_a6_01_no_clicked_signal_reaches_an_optional_parameter`: static AST audit of all GUI connections. It was
    red with the 4 hits above.
  - `test_ext_a6_01_favourites_keyboard_recent_and_restart_restore_the_saved_plot`, on a real MainWindow. It covers:
    - saving a fitted panel (stored result) and a raw plot by button;
    - favourite by button and Ctrl+D (on, then off); the Favourites filter;
    - Delete removes; Enter opens a recent plot;
    - privacy of the saved records: no tmp or user paths, user name or computer name, no row values, only known keys;
    - project save, then a fresh MainWindow ("restart") opens the project and restores the names, the favourite flag
      and both plots with the identical `payload_id`, with no stale-data notice;
    - no implicit refit: `run_analysis` and `predict.build` are patched to fail, and the result list is unchanged.

## Owner decision 8: Studio dirty flag (plot metadata only)

**Status: fixed pending verification.** Minimal; no architecture change.

- `gui/state.py`: `AppState.dirty` is now a property over two flags.
  - `_dirty` is any analytical / project change. Every existing `state.dirty = True` keeps its meaning.
  - `_plot_meta_dirty` is set only by the new `mark_plot_metadata_changed()`.
  - `plot_metadata_only` is True only when nothing else is unsaved.
  - `dirty = False` (save, discard, new project) clears both.
- `gui/pages/studio.py`: recent (drawing), save, favourite and remove now call `_mark_plot_metadata()` instead of
  `state.dirty = True`, and the window title updates.
  - "Save as project default" style still marks the project changed (a project setting, not the plot list).
- `gui/main_window.py` `_confirm_discard` (close, open, import, recover): when only the plot list changed, the prompt is
  `PLOT_METADATA_ONLY_PROMPT`, with Save / Discard / Cancel. The text is: "Only the Visualization Studio's plot list of
  this project changed (recent, favourite or saved plots). No data, model fit, sample or result changed." It explains
  each button. Otherwise the old prompt is unchanged.
  - Discard drops only that metadata, because the project file is not written.
- Test: `test_d8_plot_metadata_only_changes_prompt_transparently_and_stay_per_project` checks:
  - Cancel keeps everything;
  - Discard leaves the file with its result and without the recents;
  - project isolation: B shows none of A's plots, and A's reopened list has none of B's;
  - Save writes the recents, and the result record and data content id are unchanged;
  - no refit (patched);
  - an analytical change still gets the generic prompt.

## EXT-A3-03 (P2): edited bounds of a historical band passed Studio verification

**Status: fixed pending verification.**

- Reproduced with the genuine alpha.3 ATA-108 result (lm_robust HC3, Score ~ Stress) from the committed accepted pilot
  archive `docs/v1.4.0-alpha.3/evidence/ata/ATA_Pilot_20261202_191209_bdf75a9c.zip` (`cases/ATA-108/raw/result.json`,
  SHA-256 pinned in the test).
  - Its plot data has the grid (x, fit, lo, hi, eta, se_link, quantile) but no `vcov`, and its script predates the
    stored covariance.
  - Setting `lo[0]` to 1048.38621272 (estimate 48.38621272) gave `verify_result` problems `[]` and the payload was
    drawn.
- `analysis/plots.py` (functions touched, for the integrator):
  - new `legacy_band_problems(pd_, g)`. It applies only when there is no covariance and the script never stored one;
    a lost required covariance is still refused by `_cov_required`. It requires:
    - one value per grid point;
    - finite x / fit;
    - bounds both present or both absent (paired);
    - numeric, non-bool, finite bounds;
    - lower ≤ fitted ≤ upper (4u slack);
    - bounds inside the link's range (log > 0, logit in (0, 1));
    - symmetry about the fitted value on the link scale (identity / log / logit), as a Wald band requires;
    - when stored: fit = linkinv(eta), se_link ≥ 0, half-width on the link scale = quantile × se_link, and the
      quantile ≥ the normal quantile of the level.
    - All tolerances are roundoff bounds (16u per operand). No covariance is invented.
  - `_verify_model_cov`: the `V is None` branch calls it. Problems refuse the result. A consistent band is declared
    "NOT verified: the band's width … WITHHELD, not drawn".
  - new `band_withheld(result)` + `BAND_UNVERIFIED = "BAND-UNVERIFIED-NO-COVARIANCE"` (stable capability id and reason).
    It covers model grids without a stored or required covariance, and longitudinal trajectories without V and without
    a "Population-level trajectory" table.
  - `panels()` / `_longitudinal_panels()`: a withheld band has `lo` / `hi` = None and `band_withheld` = the reason, and
    the interval text says "none drawn (…)". The fitted line / trajectory and the coefficient panel stay drawn, and the
    result tables are untouched. `unavailable()` lists the reason. `drawing_code()` / `_panel_code()` draw the line
    without the band.
  - `_verify_longitudinal`: the "no covariance, no table" branch now also refuses unpaired or non-finite bounds. Its
    "NOT checked" line keeps its old prefix (test_alpha3_audit19) and adds "WITHHELD".
- `viz/payload.py` `fitted_payloads()`: three lines. A withheld band's ribbon layer is removed (no NA ribbon, so no
  ggplot2 "Removed rows" warning) and a note "Interval band withheld: …" is added.
  - WS-P (prediction payloads) should merge around this hunk; `_fit_line_band` and the adapters are unchanged.
- `viz/multi.py` `compare()`: a model whose band is withheld contributes its line only, with a note; an all-withheld
  comparison has no band layer.
- `gui/pages/studio.py` `_rendered()`: the withheld-band note is appended to the Studio status (visible reason).
- Not added: a refit mode. No existing explicitly authorised Studio refit exists, and the user is told to "run the
  analysis again for a verified band".
- Tests:
  - `test_ext_a3_03_genuine_historical_ata108_stays_readable_with_its_band_withheld_unverified`;
  - `test_ext_a3_03_impossible_changed_and_missing_bounds_are_refused` (14 mutations, including the reviewer's 1048
    edit, NaN / ±inf / bool / string, a one-sided missing bound, widened band, eta / se / quantile edits, a short
    column; each must be refused AND raise PayloadError);
  - `test_ext_a3_03_consistent_or_absent_bounds_without_covariance_are_never_drawn` (the honest limit: a fully
    consistent forgery cannot be detected without covariance, so it is withheld, never drawn);
  - `test_ext_a3_03_unverified_longitudinal_band_must_be_paired_and_is_withheld`;
  - `test_ext_a3_03_current_robust_logit_log_and_exposure_bands_still_verify_and_are_drawn` (fresh lm_robust HC3,
    logistic, Poisson with exposure: verified and drawn, the genuine R bands also satisfy the possibility checks on the
    identity / logit / log scales, and an edit of a current fit is refused);
  - `test_ext_a3_03_withheld_band_draws_the_estimate_line_only_and_verifies[ggplot2|base]` (native renders, layer
    verification, no R warnings, a forged extra ribbon is detected).
  - All 20 were red on the alpha.6 code.
- "Exact fresh replay where eligible": fresh fits store the covariance and are verified by the unchanged recomputation
  path (`_verify_grid_band`). This is covered by the current-fits test and the unchanged alpha.6 tests.

## REQ-06 / REQ-08 / REQ-09 regressions; decisions 4 and 5 (verify only)

**Status: fixed pending verification (REQ-06 keyboard / persistence via the tests above). Verified, unchanged
(REQ-08 / REQ-09 / decisions 4 and 5).**

- REQ-06 keyboard: Enter opens, Delete removes and Ctrl+D toggles a favourite, all through the shortcut map in the
  EXT-A6-01 MainWindow test.
  - Physical display, DPI and screen-reader checks remain with the reviewer (coverage gap here: offscreen only).
- `test_req_08_09_same_payload_comparison_and_view_only_zoom_pan`:
  - compare mode draws ONE payload with ggplot2 and base, and both pass layer verification;
  - the Zoom button, the wheel, arrow-key pan, key 0 (fit) and hover change no render count, generation, payload id,
    project plot list or dirty state, and the snapshot stays valid.
- `test_req_07_decision_4_fitted_flexplot_refusal_is_class_specific_and_raw_flexplot_is_offered`: every fitted class
  is refused for flexplot with its own explanation, and ggplot2 is offered for each. The raw flexplot route is still
  offered. No refit mode was added.
- Decision 5: different-data overlays stay refused. These are verified by the unchanged
  `test_a6_viz.py::test_ext_a5_01_same_row_numbers_of_different_data_are_never_overlaid` and
  `test_req_08_estimates_and_group_means_of_different_methods_are_compared` (both pass); no new code.

## Files touched outside the Studio page (merge risk)

- `analysis/plots.py`: see EXT-A3-03 for the functions.
- `viz/payload.py`: `fitted_payloads` only (+3 lines).
- `viz/multi.py`: `compare` band loop.
- `gui/state.py`: the `dirty` property and new methods.
- `gui/main_window.py`: `PLOT_METADATA_ONLY_PROMPT` and `_confirm_discard`.
- One line each in `gui/pages/analysis_builder.py`, `gui/pages/discovery.py` and `gui/widgets/report_view.py`.

## Open points / owner decisions

- Historical (pre-covariance) fitted-line and trajectory bands are now withheld in the Studio and the Plots window,
  where alpha.6 drew them unverified. This is a visible behaviour change for old projects: the line is still drawn,
  with the reason.
- The real-display (non-offscreen) click route of the frozen build is for the integrator / reviewer.
