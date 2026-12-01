# W1.08 (B-03, B-05, B-06, B-07) and W1.09 (B-09): implementation report

Branch `a3/ui` (worktree `E:\sx_a3_dev_ui`), base `7d4353e`. Commits, in order:

| Commit | Scope |
|---|---|
| `e212959` | B-09 builder: favourites, recents, drafts, consistent result actions, keyboard, no stale runs |
| `3417037` | B-06 five code views with reasons, research-design curve script, no-install check |
| `f64a2eb` | B-05 teaching / reporting text; B-03 approach registry (`comparison` operation) |
| `abffe93` | B-03 compare approaches by explicit refits; Model Comparison needs identical rows |
| `b4cda3e` | B-07 standard plots from the native fit's stored plot data |

Note: `e212959` already passes `project=` to `CodeDialog`, which only accepts it from `3417037` on; and
`f64a2eb` holds the approach registry that the B-05 text uses. The branch is consistent from `3417037` / `f64a2eb` on.
Use the tip, not single intermediate commits.

## Files outside the scope I was given

- `analysis/framework.py` (shared with the statistics agent). There are two small additive hooks in `run_analysis`.
  The first appends `plots.payload_r(spec.key, ctx)` to the body. The second stores `values["plot_data"]`. `builders.py`
  and the statistics modules are not edited.
- `analysis/comparison.py`, Model Comparison. This is the existing B-03 surface. The defect fix is described below.
- `core/registry.py`. `_surfaces` now sets `comparison = True` for registered approach members. There is a new
  `compatible_approaches()`. The two parity tests that said "no comparison operation" are updated to the new rule
  (`tests/test_w1_registry.py`, `tests/test_w1_01_contracts.py`).

## What was built, requirement to evidence

### B-09 interface (`gui/pages/analysis_builder.py`, `gui/preferences.py`, `gui/widgets/result_actions.py`)

| Requirement | Implementation | Evidence (`tests/test_w1_09_interface.py`) |
|---|---|---|
| Favourites / recents as user preferences | QSettings JSON `sx-builder-prefs/1`. Ctrl+D, ★ button and a context menu toggle favourites. A quick-access combo lists favourites and recents (recents most recent first, max 10). Keys this version does not know are kept but not offered. Damaged values are ignored. | `test_favourites_and_recents_are_preferences_not_results` (also checks that the content / view identity is unchanged and that nothing is in results or the project), `test_damaged_preference_is_ignored`, `test_recents_are_most_recent_first_and_bounded` |
| Drafts | `project.settings["builder_drafts"]`, `sx-builder-draft/1`. Holds roles, options and treatments. Loaded only on explicit request (the ATA form-equality seam is unaffected). Variables or options that no longer fit are named and left unset. Nothing runs. | `test_draft_roundtrip_through_a_saved_project`, `test_draft_with_a_variable_that_no_longer_fits_names_it` |
| Consistent result actions and disabled reasons | One `ResultActions` row: View Code, Copy tables, Tables…, Report…, Plots…, Compare approaches…. A disabled action always has a reason: in the tooltip, in the accessible description and on a visible line. Disabling without a reason raises an error. `code_btn` / `copy_btn` keep their names for the ATA seam. | `test_disabled_actions_state_their_reason`, `test_plots_action_reason_for_results_without_plot_data`, `test_report_action_opens_offline_text_without_r` |
| Result sorting / copy / export | `ResultTablesDialog`: sorts by stored value (missing last). Copy (Ctrl+C) copies the selection or the whole table as full-precision TSV. Export writes CSV of the stored cells. The results history can be sorted (newest, oldest, analysis, status). | `test_tables_dialog_sorts_copies_and_exports_stored_values` (repr precision, missing values empty, stored order), `test_history_can_be_sorted` |
| Keyboard | One `KEYS` table drives both the shortcuts and the F1 help: Ctrl+K search (Enter opens the first match, Down enters the list), Ctrl+Return run, Esc cancel, Ctrl+D, draft keys, Ctrl+T, Ctrl+Shift+C/R/P/A/N, Ctrl+R. Navigation can be collapsed and resized (splitter plus button). | `test_keyboard_navigation_and_help` |
| No stale late updates / repeated signals / cancel | A per-run token. A late answer for a closed or replaced project is neither shown nor recorded. A repeated Run, shortcut or Compare request while a run is pending is ignored. Cancel calls `state.cancel_r`, shows no modal dialog and records nothing. | `test_late_result_of_a_closed_project_is_not_recorded_in_the_new_one`, `test_repeated_run_requests_start_one_fit`, `test_cancel_is_reported_without_a_modal_and_releases_the_page`, `test_builder_compare_action_reasons_and_late_results` |
| Lazy loading | Tables, Report, Plots and Code dialogs are built only when opened. Plot availability uses a cheap `has_panels` check; no panel is built until the Plots window opens. | covered by the action tests (no R submission when opening) |

### B-06 code views (`export/code_views.py`, `CodeDialog` in `gui/pages/eda.py`)

The five views are exact, educational, visualization, sensitivity and research design. Each is either real code or a
stated reason. An unavailable view shows no code, and Copy and Save .R are disabled with the reason (nothing is
written or copied). Ctrl+F, highlighting, copy and .R export are reused as they were. The view contents:

- Visualization is one of two things. For a result with B-07 plot data, it is the exact script (which computes the
  plot data from its own fit) plus base-R drawing of that data. For a result with legacy ggsave plots, it is the
  labelled exact script.
- Sensitivity holds recorded explicit alternative fits: the scripts of a Compare-approaches run in roster order, or
  the Likert sensitivity analysis.
- Research design: the Research Design page now opens the five-view dialog on the design view. Its visualization is
  the power curve from the same `power_at()` function.

The historical bundle refusal (`historical.resolve`) and the registry refusal are unchanged. The legacy
`single_view` mode is kept.

Evidence is in `tests/test_w1_08_code_views.py` (7):

- The five views with reasons.
- Copy and save are refused for unavailable views.
- The sensitivity roster order, including deleted fits.
- The design dialog opens on the design view.
- **The design-curve script run in a fresh Rscript.** R's `pt()` reproduces the page's SciPy curve within 1e-6, and
  minimal n 64 / recruit 152 equal PF007 two_t.
- **R's parser finds no call** to `install.packages`, `download.file` or similar in any view.
- **A seeded bootstrap's exported exact script replays the recorded intervals bit for bit** in a fresh Rscript.

### B-05 teaching / reporting (`analysis/reporting.py`, `analysis/teaching_cards.py`, `gui/widgets/report_view.py`)

- The cards are the approved Teaching and Reporting Library rev1 section 3, **generated verbatim** from the document.
  All 68 cards are included, and the SHA-256 of the document is recorded in the module.
- The renderer reads only the stored result and its typed record. The three levels use the library section 1
  structure. The Methods, Results, Interpretation and Limitations sections are separate and use the APA, biomedical,
  technical or plain-language style. Every style states the same values.
- Numbers use the display's own rounding (`fmt_number` equals `fmt_cell`, `fmt_p_text` equals `fmt_p`). A p below
  1e-300 keeps its log10 tail and is never "p = 0".
- Diagnostics are labelled "screening only" and are never interpreted.
- A failed fit is refused, not interpreted. An unavailable interval is named, never shown as 0.
- Adjusted p-values are labelled with their family. A model selected by the search is marked exploratory. The text
  states "association, not cause". The method's feature status is stated.
- No network and no model are involved; the output is deterministic. The level and style are saved as user
  preferences.

Evidence is in `tests/test_w1_08_reporting.py` (10):

- **The Welch text is checked against SciPy at every level × style.** It contains the difference, CI, t, Welch df,
  p and n, and repeated renders are identical with `socket.socket` blocked.
- Other checks: no unresolved placeholders; word counts beginner < intermediate < advanced; the advanced math
  section equals the card verbatim.
- Reversed coding flips the sign. The OLS and Poisson text values match statsmodels (estimate, CI, t/z, rate ratio
  and its CI).
- The log-tail p, the failed-fit refusal and the unavailable CI are covered.
- The dialog saves the level and style and copies and exports a section.

### B-03 compare approaches (`analysis/approaches.py`, `analysis/compare_approaches.py`, `gui/widgets/compare_view.py`)

- **Registry.** A closed list of approach groups, each with members' estimands, relation text and likelihood class:
  - two independent groups;
  - paired;
  - one sample;
  - k groups;
  - OLS vs HC3;
  - Poisson / NB2 / quasi-Poisson;
  - Pearson / Spearman / Kendall;
  - score vs exact proportion.

  The registry exposes this as `compatible_approaches()` and the `comparison` operation. `check_registry()` checks
  that slots and fixed options exist.
- **The plan is made in Python and refused before R when impossible.** Refusals cover:
  - a failed source;
  - a source that uses a role the others cannot carry (for example the lm nonlinear term);
  - fewer than two approaches;
  - a group with ≠ 2 categories for rank tests.
- **Default: the common eligible sample**, made explicit as "is not missing" filters, so each fit's script, provenance
  and sample flow show it. The original-sample mode is offered.
- **Every approach is a new result.** The original is unchanged byte for byte.
- **The comparison result contains:**
  - the exact roster (the original as recorded, then each fit's result ID, analysis, options, n, row SHA-256 and
    status, and refused approaches with their reason);
  - sample overlap and exclusions against the common sample and the original result (when the original's rows cannot
    be re-derived from the current data, the overlap is "not computed", not guessed);
  - every estimate, interval and test side by side;
  - fit criteria only between ordinary likelihoods on identical rows (quasi: refused with reason; HC3 vs classical:
    "same fitted model"; tests: none; Poisson/NB2 boundary caution, no LRT);
  - an estimand table.

  No "best", "rank" or "winner" field exists.
- **Defect fixed in Model Comparison.** Nested F / LRT and the AIC / BIC differences were gated on equal **n** only,
  so two fits with equal n but different rows were tested and compared. They now require identical row sets
  (`rownames`). Otherwise the differences are NA with the reason, and no plot is drawn.

Evidence is in `tests/test_w1_08_compare.py` (8), all with real R:

- The common sample's SHA equals an independent pandas mask after a filter change.
- Student and Welch t match SciPy, with equal estimates. The Mann–Whitney exact p matches SciPy.
- Poisson and NB2 AIC match statsmodels, and the delta is checked.
- OLS and HC3 have identical coefficients, the HC3 t matches statsmodels, and the criteria reasons are present.
- The refusals are covered, and so is the builder action (reason, pending guard, late result not recorded).
- `test_model_comparison_needs_the_same_rows_not_the_same_n` is **red on the base code**.

### B-07 standard plots (`analysis/plots.py`, `gui/widgets/plot_view.py`)

- **The plot data is computed in the same R run as the fit, from `sx_fit` / `sx_tt` / `sx_d`.** It is stored as
  `values["plot_data"]` (`sx-plot-data/1`). The computation is wrapped in `tryCatch`, so it is never fatal.
- **Analyses covered:** t-tests (one-sample, Student, Welch, paired), lm, lm_robust, logistic, and Poisson, NB2,
  quasi-Poisson and Gamma.
- **What is stored and drawn:**
  - raw vs fitted and residuals (Pearson for GLMs);
  - rates per unit exposure when there is an offset;
  - group means with per-group t intervals;
  - the test estimate with its own interval (a one-sided infinite bound is stored open);
  - a fitted line with a Wald band using the result's own covariance (HC3 for lm_robust, dispersion-scaled for quasi
    and Gamma), only for a single numeric predictor, otherwise the reason;
  - coefficient or ratio forest plots from the coefficient table.

  Every panel states its scale and interval type. Per-row points are not stored above 20,000 rows, and that is stated.
- **The Plots window draws stored data only.** Styling only repaints, and PNG and CSV export are available. `verify()`
  checks n, the estimate / CI and the coefficients against the result's tables. A mismatch is shown as CHECK FAILED.
  Results from before Alpha.3 are never refitted.

Evidence is in `tests/test_w1_08_plots.py` (9), with real R:

- **The coordinates and intervals match independent oracles:**
  - group means and t intervals vs SciPy;
  - Welch CI;
  - OLS fitted values, residuals and confidence band vs statsmodels `get_prediction`;
  - HC3 band vs a statsmodels HC3 covariance computed by hand;
  - Poisson-with-offset rates and band vs statsmodels GLM;
  - logistic probabilities and band.
- **The drawn marks equal the stored data**, with monotone pixel mapping.
- Opening, styling and switching panels issue **no R call** (the worker is instrumented).
- Tampering is flagged. A legacy result is not refitted.
- The **visualization view replays in a fresh Rscript** and prints the stored group means.

## Red / green

- B-09 on base `7d4353e` (source snapshot `E:\sx_tmp\ui\base`), logs in `E:\sx_a3_work\ui\red_b09.txt`:
  - `test_late_result_of_a_closed_project_is_not_recorded_in_the_new_one` failed: the old project's result was added
    to the newly opened project.
  - `test_repeated_run_requests_start_one_fit` failed: 2 R submissions instead of 1.
- B-03 on base, log `E:\sx_a3_work\ui\red_b03.txt`: `test_model_comparison_needs_the_same_rows_not_the_same_n` failed
  because a nested test was computed for fits to different rows.
- B-05, B-06 and B-07 are new surfaces. Their tests fail on base at import because the modules are absent. Their
  safety rules (unavailable view writes nothing, no refit or R on plot styling, tamper detection, failed-fit
  refusal, no install calls) are each pinned by the tests named above.
- Green: all new tests pass. Counts are in the next section.

## Test runs (on the committed tip `b4cda3e`)

New tests: 14 (interface) + 7 (code views) + 10 (reporting) + 8 (compare) + 9 (plots) = **48 passed**.
Earlier targeted regression run after B-07: `test_w1_02_ttests`, `test_w1_05_glm`, `test_w1_04_robust_boot`,
`test_backward_compat`, `test_export`, `test_codegen`, `test_analyses` and `test_alpha3_d12_d14 / audit1 / audit2_3`
gave **242 passed** (`E:\sx_a3_work\ui\logs\reg_b07.txt`). Code-dialog callers (`test_v134_gui`, `test_v136_gui`,
`test_alpha3_audit1`, `test_w1_07_design`, `test_w1_08_missing`) gave 90 passed. GUI suites (`test_gui`,
`test_w1_03_gui`, `test_gui_v11`, `test_w1_08_missing`) gave 39 passed. Final cumulative run: see below.

**Final cumulative run on `b4cda3e`:** **582 passed, 6 skipped, 0 failed** (392 s). Junit:
`E:\sx_a3_work\ui\logs\final.xml`; log: `E:\sx_a3_work\ui\logs\final.txt`. Suites: `test_backward_compat`,
`test_alpha3_*`, `test_w1_*` (all, including the new ones), `test_gui`, `test_teaching`, `test_v134_gui`,
`test_v136_gui`, `test_gui_v11`, `test_acceptance_workflow`, `test_export`, `test_project`. The 6 skips are the
documented W1 design skips. The full 59-file suite (including the 100k-row bootstrap timing test) was not run.

## Not done / open

- **ATA candidate pilot not re-run.** B-07 appends plot-data code to the recorded script of t-tests, lm, logistic,
  the GLMs and lm_robust, and adds `values["plot_data"]`. No tables or columns changed, so the frozen inventories
  (ATA-001..008) should hold. However, `executed.R` and `result.json` of those cases change. The integrator should run
  `candg.bat` on a pinned checkout. I did not create a pinned worktree in the main repo (brief: do not touch it).
- B-03 "mixed fixed effects REML invalid; mixed vs GEE conditional / marginal caution" is not implemented. Mixed and
  GEE models are not in the approach registry, and the mixed page's own comparisons were not changed.
- B-07 plots cover the 11 analyses above. ANOVA means / interaction, mixed trajectories, GEE marginal predictions and
  power curves in the result view are not added (power curves exist on the Research Design page). Fitted lines are
  drawn only for a single numeric predictor; otherwise a reason is shown. The Teaching Studio draws conditional lines.
- B-05 covers every analysis through the generic table reader plus cards. Results text is richest for typed C01–C04,
  where direction comes from the typed contrast. For other analyses the direction is in the table notes (advanced
  level). Section lengths are below the library's flexible word targets for the advanced level (~900 words for a
  Welch test); they are not padded.
- The B-09 "drafts" are stored per project (variable names are project-specific) rather than in QSettings. Favourites,
  recents and the report level / style are in QSettings.
- Known risk: `ResultActions` shortcuts use `WidgetWithChildrenShortcut`, and Esc on the builder page is captured
  (it cancels only while a run is pending).
