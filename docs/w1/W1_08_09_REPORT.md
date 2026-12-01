# W1.08 (B-03, B-05, B-06, B-07) and W1.09 (B-09): implementation report

Branch `a3/ui` (worktree `E:\sx_a3_dev_ui`), base `7d4353e`. Commits, in order:

| Commit | Scope |
|---|---|
| `e212959` | B-09 builder: favourites, recents, drafts, consistent result actions, keyboard, no stale runs |
| `3417037` | B-06 five code views with reasons, research-design curve script, no-install check |
| `f64a2eb` | B-05 teaching / reporting text; B-03 approach registry (`comparison` operation) |
| `abffe93` | B-03 compare approaches by explicit refits; Model Comparison needs identical rows |
| `b4cda3e` | B-07 standard plots from the native fit's stored plot data |
| `a7eb040` | this report (audited: ALPHA3-AUD9) |
| `abdb72c` | gap 1: B-03 mixed vs GEE approaches as explicit refits; REML never compared by likelihood |
| `01697d0` | gap 2: B-07 ANOVA cell means / interaction, mixed trajectories, GEE marginal predictions |
| `e900ccf` | gap 3: B-05 result-specific key facts for every analysis |
| `6d7e184` | ALPHA3-AUD9 corrections (section "AUD9 corrections") |
| `17a3148` | report (audited: ALPHA3-AUD11) |
| `c66b1d9` | ALPHA3-AUD11 corrections (section "AUD11 corrections") |
| `ddf099b` | report (audited: ALPHA3-AUD14, HOLD) |
| `b30b1be`, `189187c`, `934d6b2`, `5cf0a58` | ALPHA3-AUD14 corrections (section "AUD14 corrections") |
| `77602ab` | report (audited: ALPHA3-AUD17, HOLD) |
| `08a9917` | ALPHA3-AUD17 corrections (section "AUD17 corrections") |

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

## Gap work after the first hand-back (coordinator request)

### Gap 1: B-03 repeated measures, mixed vs GEE (`analysis/compare_mixed.py`, `approaches.REPEATED_MEASURES`, Mixed page)

- **Registered approaches.** The approaches for a Gaussian or binary Mixed & Longitudinal result are registered as
  `approaches.REPEATED_MEASURES` and planned by `compare_mixed.approaches()`:
  - for a Gaussian REML source: the REML fit as fitted, an **explicit ML refit** of the same model, and GEE with
    exchangeable and with independence working correlation;
  - for a binary (glmer) source: the ML fit and the two GEEs;
  - for a GEE source: the GEE fit, a random-intercept mixed model (ML) and the other working correlation.
- **Refused with a reason:** ordinal / multinomial, mmrm (unstructured), three-level (cluster) and AR(1) / CAR(1)
  residual models. The Mixed page button "Approaches: mixed vs GEE…" is disabled with that reason.
- **Every approach is a new result**, and the original is unchanged.
- **Rows are verified identical** from each fit's row identity, never assumed.
- **REML rows are never compared by likelihood.** They carry the stated reason. AIC / BIC are compared only between ML
  fits on identical rows. GEE rows carry no likelihood; QIC differences are shown only between GEE working
  correlations of the same mean model.
- **The conditional vs marginal caution** appears in the side-by-side table and the notes. There is no likelihood test
  between a mixed model and a GEE, and no approach is chosen.
- Evidence, `tests/test_w1_08_compare_mixed.py` (4, real R):
  - The ML log-likelihood and fixed effects match statsmodels MixedLM (ML).
  - GEE-independence coefficients and robust SE match statsmodels GEE (rel 1e-9 / 1e-6).
  - Unbalanced data, the binary family, the refusals and the page reasons are covered.
- The Mixed page's own time / random / residual comparisons were already correct: fixed-effect time-form comparisons
  refit with ML; covariance comparisons use REML with the same fixed part. They are unchanged.

### Gap 2: B-07 ANOVA, mixed trajectories, GEE marginal predictions

- **ANOVA.** For `anova_oneway` and `anova_factorial`, the payload stores model-based cell means from `emmeans` on the
  afex fit (pooled error, df_error) with the raw cell n and mean. For `anova_welch` it stores per-group t intervals
  (no pooled variance). These are drawn as an interaction plot: first factor on x, the other factors as series.
- **Mixed & Longitudinal results** (lme4, nlme, glmer, geepack; Gaussian / binary). The payload is appended in
  `mixed.run`, in the same R run, with no refit. It stores per-row participant, time, observed value and population /
  participant-specific fitted values. It also stores the population-level grid over time with a Wald band from the
  fit's own covariance:
  - mixed: random effects = 0 (labelled conditional, not marginal);
  - GEE: marginal, with the robust covariance and the probability scale for binary outcomes.
  These are drawn as raw trajectories plus the model lines with their bands. mmrm, clmm and mblogit state that they
  are unavailable.
- **Verification.** The trajectory grid is the same grid as the result's own "Population-level trajectory" table and
  is verified against it value by value.
- Evidence, `tests/test_w1_08_plots_more.py` (6, real R), against oracles:
  - factorial cell means and pooled intervals vs statsmodels OLS (unbalanced);
  - Welch per-group intervals vs SciPy;
  - lme4 trajectory and band vs an independent GLS computation from statsmodels MixedLM variance components; per-row
    population / participant fitted values vs statsmodels (Xb, Xb + BLUP);
  - GEE (Gaussian and binary) marginal predictions and robust bands vs statsmodels GEE;
  - drawn marks equal the stored data; styling and opening issue no R call; tamper detection; unsupported engines
    state the reason.
- Hook: `mixed.py` gains two additive lines (append the payload, store the bound plot data).

### Gap 3: B-05 key facts (`reporting.key_facts`)

- Every report now has a "Key facts (from this result)" section at all levels, read from the result's own tables:
  - coding and direction, quoted verbatim from the table notes;
  - sample and group sizes, events / participants;
  - the first test (never the intercept, never a "context only" test), with its estimate and interval(s);
  - effect sizes (named columns or measure rows);
  - fit criteria;
  - multiplicity (count and adjustment);
  - recorded settings: method, seed and draws, margins, TOST p-values and decision.
- A line exists only when the table holds the value. Removing a table removes its lines.
- Evidence, `tests/test_w1_08_key_facts.py` (7, real R):
  - one-way ANOVA F / eta² vs SciPy / numpy;
  - chi-square and Cramér's V vs SciPy;
  - logistic modelled event, event counts, OR and AIC vs statsmodels;
  - Kruskal-Wallis H and ε² vs SciPy;
  - Mann-Whitney sizes and orientation;
  - bootstrap draws and seed;
  - TOST margins, one-sided p-values (SciPy) and decision;
  - GEE facts;
  - the no-padding rule.
- Red: 7 failed on `01697d0` (`E:\sx_a3_work\ui\red_keyfacts.txt`).

## AUD9 corrections (ALPHA3-AUD9 of `a7eb040`, report `E:\sx_a3_work\audit9\ALPHA3_AUDIT9_REPORT.md`)

All tests are in `tests/test_alpha3_audit9.py` (18). **Red on `a7eb040`: 16 failed, 2 passed**
(`E:\sx_a3_work\ui\red_aud9_on_a7eb040.txt`). The 2 tests that passed are mutant-killers for behaviour that was
already correct: the M11 quasi band and the M18 guard. Green on `6d7e184`: 18 passed.

| Finding | Sev. | Correction | Test (oracle) |
|---|---|---|---|
| AUD9-01 | P1 | The interpretation judges each row on ONE scale (`reporting.scaled`): a ratio against 1 with the **ratio** interval; a log-scale coefficient against 0 with its own interval; effect measures by name (risk / odds ratios 1; differences, standardized differences and correlations 0; probability of superiority 0.5). An unknown measure, a level mean or an intercept is never judged (fail closed). Comparison tables keep the approach label on every row and use each row's `estimate_column`. "the the" is fixed. A row with two intervals keeps each next to its own quantity. | `test_aud9_01_*`: Poisson ratio CI vs statsmodels, positive direction, no intercept; prop_two RR Katz interval includes 1; 2×2 OR Woolf interval includes 1; comparison labels and the Welch difference vs 0; unknown measure not judged |
| AUD9-02 | P2 | The source's two groups and their order are carried: `group1` / `group2`, or the source's group table mapped back to codes. A 2-of-k source restricts EVERY approach to the same subset with an explicit "is one of" filter. Each approach's orientation is read back from its fit (roster column), and differing orientations raise a Check. Every two-group approach is refused **before R** when the rows do not hold exactly two groups. | `test_aud9_02_*`: reversed MW source keeps b vs a, t orientation stated, Check raised; 2-of-3 subset, every fit OK with n and Welch t vs SciPy; unknown subset refused before R |
| AUD9-03 | P2 | The infinite bound of a one-sided interval is marked open and is never "not available". The interpretation uses ±∞. | `test_aud9_03_*` |
| AUD9-04 | P2 | `verify_report` returns problems AND the checks actually performed. The window lists exactly those checks (no blanket "were checked"). The plot data is bound at fit time to the result ID and the analysed-row identity. The checks are: group means / sizes vs "Group descriptives"; cell means and intervals vs the emmeans table; the fitted line recomputed from the coefficients through the link; fitted values vs observed values and residuals (Gaussian, Poisson, quasi-Poisson, binomial, Gamma Pearson residuals; NB2 not re-derived and not claimed); coefficient values and the exact key set; trajectory vs table. | `test_aud9_04_*`: +5 group mean, n, foreign binding, copied result, shifted line, sign-flipped fitted values and renamed keys are all flagged (lm and Poisson); window wording |
| AUD9-05 | P3 | A comparison's Exact / Educational / Visualization views state "runs no R code of its own"; its Sensitivity view lists the fits. `code_refusal` gives the true reason, so the export writes REPRODUCTION_UNAVAILABLE with it (no "1.3.5" text, no recorded_code_not_runnable.R). The Report is correct through AUD9-01. | `test_aud9_05_*` |
| AUD9-06 | P3 | Criteria rows are in roster order. The Sensitivity view lists every comparison of a result. AIC deltas across different rows are tested with synthetic fits (kills M02). | `test_aud9_06_*` |
| AUD9-07 | P3 | (a) estimate-panel CSV writes its scalar row; (b) a 0 / negative bound on a log axis is clipped, never `log(0)`; (c) `has_offset` keeps "per ONE unit of exposure" when exposure is omitted (n > 20 000); (d) logistic gets its odds-ratio forest from the profile OR intervals, and a missing coefficient panel states why; (e) the offset column comment is corrected (the column is needed by `model.frame`; its value does not matter). | `test_aud9_07_*` |
| AUD9-08 | P3 | Copy reads the STORED cells (3 stays "3"; 2**60+1 is exact). The formula-injection escaping of a leading "=" is left as an owner design question: escaping would change stored text in Copy / Export. | `test_aud9_08_*` |
| AUD9-09 | P3 | "Save reproducibility bundle" also works on the Visualization view and writes a self-contained bundle. | `test_aud9_09_*`: the saved bundle runs in a fresh Rscript |

**Mutants** (auditor runner re-pointed at a pinned copy of `6d7e184`; `E:\sx_a3_work\ui\mutants9_recheck.out`):

- Killed:
  - M02 (`test_aud9_06`);
  - M11 (`test_aud9_11`, quasi-Poisson band vs statsmodels with Pearson scale and t);
  - M18 (`test_aud9_m18`);
  - M20 and a new M20b for measure ratios (`test_aud9_01`);
  - M21 (`test_aud9_04`).
- **M16 still survives, and it is an equivalent mutant**, as the audit itself notes ("the mode difference is labelling
  only"). Every member of every registered group takes exactly the same role variables, and `check_registry` enforces
  that. So the common eligible sample equals each approach's own complete cases, and computing the planned rows with
  or without the not-missing filters gives the same row set; no test can tell them apart. The original-sample mode
  differs only in being recorded without the explicit filters. If a group with differing variables is ever
  registered, the mode becomes observable and needs its own test. M03 and M13 remain equivalent, as in the audit.

## AUD17 corrections (ALPHA3-AUD17 of `77602ab`, report `E:\sx_a3_work\audit17\ALPHA3_AUDIT17_REPORT.md`)

Commit `08a9917`; all tests are in `tests/test_alpha3_audit17.py` (18).
- **Red on `77602ab`:** 15 failed, 3 passed (`E:\sx_a3_work\ui\red_aud17_on_77602ab.txt`). The 3 that pass there are the Z16 / Y11 / Y21 / Y23 mutant-killers of behaviour that was already correct.
- **Green:** 18 passed.
- **Unchanged:** the alphabetical order of text time levels is left as it is (owner design question).

| Finding | Sev. | Correction | Test (oracle) |
|---|---|---|---|
| AUD17-03 | P2 | **The bands are recomputed from the fit's covariance.** The longitudinal plot data stores the fit's coefficient covariance `V` (the matrix the band was computed from, in coefficient order). The verifier recomputes lo / hi = linkinv(η ∓ z·√(x V xᵀ)) at every grid row (rel 1e-8) for every engine (lme4, glmer, GEE). "NOT checked: the interval band" remains only for results fitted before `V` was stored. | `test_aud17_03` (glmer, GEE): a **fresh Rscript refit** (`lme4::glmer` / `geepack::geeglm`, X V Xᵀ at the stored grid rows) reproduces the stored band (rel 1e-6); narrowing lo[3] by 1e-6 and shifting the band +0.02 are flagged |
| AUD17-01 | P2 | **Every x is checked or declared.** (1) Categorical time: the plot data stores the time levels and their time values, and each row's level is read from its design dummies (none = the reference, the first level). x must equal that level's value, so the reference and text levels are covered and the mapping is exact. (2) Quadratic (raw polynomial) time: x is checked against the polynomial's first column. (3) Clustered models: the grey participants are checked against R's grouping fingerprint over (participant, cluster). (4) Wherever x, series labels or held-at values cannot be checked, the window says "NOT checked: …" and never claims them. | `test_aud17_01_*`: reference-level x +10 / +0.5 (lme4, glmer, GEE); a consistent exchange of text levels (reference included); quadratic x +1 / x[0] +0.5; a reassigned participant in a clustered model; Y05 (an older result without levels: x declared, not claimed) |
| AUD17-02 | P3 | **Labels.** Series labels are checked against the stored factor levels: the reference label (all dummies 0) must be the first level. A held level must exist and match the dummies (reference = first level). A held number must equal the design value at the shown 4 significant digits. A held check that cannot run is declared. Factor order is declared unchecked for results without `factor_names`. | `test_aud17_02_*`: reference series renamed `placebo`; held level `zz` and another real level (Y07); held number +1 in the last shown digit; held text: declared and not claimed (Y08); factor order declared; panel title uses `factor_names` (Y34) |
| AUD17-04 | P3 | **ASCII numbers only.** The plain-number exemption is an ASCII decimal pattern plus a finiteness check, so `-inf`, `+inf`, `-nan`, `-Infinity`, `-1_000`, `+1_0`, `-1e309` and `-١` are prefixed, while `-1`, `+2`, `-1.5e3`, `-.5` and `+3.` are not. | `test_aud17_04` |
| AUD17-05 | P3 | **Killing tests and cosmetics.** Killing tests for Z16 (a fit change inside the band), Y11 (the row-fingerprint message), Y21 / Y23 (Plots CSV series and forest labels) and the rest above. Comparisons record the confidence level (mixed vs GEE: the source specification's; builder: the source's options), so the text says "90% interval". A binary side-by-side row no longer prints "CI not available" next to its odds-ratio interval or "the estimated estimate". | `test_aud17_y11`, `_y21_y23`, `_z16`, `_05_*` |

**Mutants** (the auditor's runner re-pointed at a pinned copy of `08a9917`; Y04 / Y08 re-anchored on the rewritten lines):
Z16, Y04, Y05, Y07, Y08, Y11, Y21, Y23 and Y34 are all **KILLED** (`E:\sx_a3_work\ui\mut17_run.log`;
runner `mutants17_recheck.py`).

**Regression: NOT completed on `08a9917` (open).**
- The new and directly affected suites pass. That set is test_alpha3_audit9 / 11 / 14 / 17, test_w1_08_plots / plots_more / compare / compare_mixed / reporting / key_facts and test_w1_09_interface: 110 + 18 passed.
- The cumulative run (`E:\sx_a3_work\ui\logs\final6.txt`) was aborted at about 85 %. Up to that point it had one failure. Then the run hit "Windows fatal exception: stack overflow" while pytest-timeout started its timer thread, and the dump shows many R worker reader threads alive.
- Right after that, Windows interop from WSL stopped working (`UtilAcceptVsock: accept4 failed 110` for every `cmd.exe`, retried for 5 minutes). No Windows process, R or pytest could be started again.
- The failing test is therefore **not identified**: the summary is printed only at the end. By position (test ~669 of ~748, files in alphabetical order) it lies in the `test_w1_*` block.
- **The cumulative run must be repeated on `08a9917`** (or its successor) before this correction is accepted.

## AUD14 corrections (ALPHA3-AUD14 of `ddf099b`, report `E:\sx_a3_work\audit14\ALPHA3_AUDIT14_REPORT.md`)

All tests are in `tests/test_alpha3_audit14.py` (19).
- **Red on `ddf099b`:** 12 failed, 7 passed (`E:\sx_a3_work\ui\red_aud14_on_ddf099b.txt`). The 7 that pass there are
  mutant-killers for behaviour that was already correct: Z01, Z02, Z03, Z08, Z23 and the two Z26 tests.
- **Green on the tip:** 19 passed.

| Finding | Sev. | Correction | Test |
|---|---|---|---|
| AUD14-01 | P2 | **Participant grouping is part of the identity.** The compare-mixed identity is now rows + outcome values + design + participant grouping (the fit's `groups` fingerprint), between the source and its "as fitted" refit and between the members. A difference names "participant grouping", the row is relabelled "refitted on the current data / coding", and `same_rows_as_fits` is False. | `test_aud14_01`: participant 2 merged into participant 1 (real R, same rows / outcome / design) is flagged |
| AUD14-02 | P2 | **The verifier checks every drawn value, or declares it; it never claims more.** Details below the table. | `test_aud14_02a..d`: x +0.5 at one point, x +1 everywhere, band no longer containing the fit, a reassigned participant, a changed row, a held-at value and a reversed factor order are all flagged; "x positions" / "held-at values" are claimed only when checked; the NOT-checked lines appear exactly where they apply |
| AUD14-03 | P3 | **Spreadsheet neutralisation covers headers and the Plots CSV, and leaves plain numbers alone.** It now covers column headers (Tables… CSV / Copy, Copy tables) and the Plots-window CSV labels. Text that parses as a plain number (`-1`, `+2`, `-1.5e3`) is left alone. `=`, `@`, tab and CR are always prefixed; `+` / `-` only when the text is not a number. Numbers are never touched. The history / changes CSVs handle pandas string dtypes, so pandas 3 is covered. | `test_aud14_03_*` (Z18: negative numbers and numeric labels untouched; Z27: history CSV) |
| AUD14-05 | P3 | **A ratio interval cannot have a negative bound or a non-positive ratio**, so such a table is never judged on the ratio scale. | `test_aud14_05` (judged path: the row is reported, never judged) |
| AUD14-06 | P3 | **Cosmetic.** Gaussian rows of the mixed-vs-GEE side-by-side no longer print "ratio = not available". The plain style no longer says "no interval is available" next to an odds-ratio interval. mblogit rows name the reference category from the table note ("x [B vs A]"). Mixed results use the specification's confidence level ("90% interval"). Rows with only a ratio interval count as inferential. | `test_aud14_06` |
| AUD14-04 | P3 | **Killing tests.** Z01 (coefficient-scale interval beside a ratio column), Z02 (every row brackets both), Z03 (a row brackets neither), Z05 (multinomial intercepts), Z08 (impossible plan refused before R), Z18, Z23 (orientation from group1 / group2 options) and Z27, plus Z26 (the Mixed page click path refuses before R). | the auditor's runner re-pointed at a pinned copy of the tip: **all 9 KILLED** (`E:\sx_a3_work\ui\mutants14_recheck.py`; Z18 / Z27 re-anchored on the changed lines) |

**Cumulative run on `5cf0a58`: 730 passed, 6 skipped, 0 failed** (605 s; `E:\sx_a3_work\ui\logs\final5.txt`, junit
`final5.xml`; the AUD11 file set plus `test_alpha3_audit14`). **ATA:** passed on `ddf099b` (integrator); re-run on the
tip, because the mixed plot data gained `X_names_raw` and the cells plot data gained `factor_names`. No result tables
changed.

AUD14-02 details. The verifier now does the following, and the window states exactly the checks performed:
- **(a) Time x positions.**
  - Continuous time: x equals the design's `sx_time` column.
  - Categorical time: each x sits at exactly one time level of its design row, read from R's own column names (`sx_time<level>`), and at that level's value for numeric labels. The mapping must be one-to-one.
- **(b) glmer / GEE bands.** These cannot be recomputed, because the coefficient covariance is not stored with the result. The band must contain the fit, and the window declares "NOT checked: the interval band beyond containing the fit".
- **(c) Grey observed trajectories.**
  - Their rows are checked against the fit's row fingerprint (`sx_put_txt` SHA-256, re-derived in Python).
  - Their participants are checked against the fit's grouping fingerprint.
  - Their time values have no fingerprint and are declared "NOT checked".
- **(d) Labels.**
  - Held-at values are checked against the prediction's design rows, numeric (4 significant digits) or level.
  - The factorial factor order (`factor_names`) is checked against the "all cells" table's column order.
- **Scoping.** The "NOT checked: the fitted values" line is shown only when the observed-vs-fitted panel is drawn (Gaussian).

## AUD11 corrections (ALPHA3-AUD11 of `17a3148`, report `E:\sx_a3_work\audit11\ALPHA3_AUDIT11_REPORT.md`)

All tests are in `tests/test_alpha3_audit11.py` (15). **Red on `17a3148`: 15 of 15 failed**
(`E:\sx_a3_work\ui\red_aud11_on_17a3148.txt`). AUD11-02 fails there with an AttributeError, because its
refuse-before-R API is new. **Green on `c66b1d9`: 15 passed.** `builders.py` is **not** touched: the multinomial
tables keep their columns, and the scale is decided where the columns are read.

| Finding | Sev. | Correction | Test (oracle) |
|---|---|---|---|
| AUD11-01 | P1 | **How the scale is decided.** `reporting.table_facts` decides what the generic interval columns hold (`_interval_scale`). A ratio column with no ratio-interval columns, as in multinomial C42 / mblogit (`ci_* = exp(B ± zSE)`), is read as follows: the interval must bracket the ratio and not the coefficient on every row, and it is then the RATIO interval. If it brackets the coefficient on every row, it is the coefficient interval. Anything else is "unknown" and is never judged. **Other fixes:** a multinomial row names its block ("x [B vs A]"); B is never paired with the RRR interval in Results or Key facts; log-named measures ("log odds ratio", "difference in log odds") are judged against 0 on their scale. | `test_aud11_01_*`: the C42 and mixed mblogit RRR intervals vs exp(statsmodels MNLogit CI) (rel 3 %); the null category includes 1; the associated category excludes 1 and is positive; no "null value 0"; all four styles; the latent log-measure case; the superiority null 0.5 (N11) |
| AUD11-02 | P2 | **Kenward-Roger.** The ML refit of a KR source declares Satterthwaite df, and its label says so. GEE specs declare their inference too. `compare_mixed.check_plan(ds, base)` validates every planned spec **before R**; the run and the Mixed page button use it, so an impossible plan is refused with its reason. | `test_aud11_02_*`: a KR source runs: 4 fits plus the comparison, all OK |
| AUD11-03 | P2 | **Identity is rows + response + design.** The source is compared with the "as fitted" refit on all three. On any difference: a Check naming what differs (rows / outcome values / design); the row is relabelled "refitted on the current data / coding"; `same_rows_as_fits` = False. The fits are compared with each other on rows + outcome values, never positions alone. | `test_aud11_03_*`: the measurement change of d is flagged as design; the control is not flagged; synthetic fits with other outcome values get no criterion deltas (N03); the caution is on the side-by-side table (N04) |
| AUD11-04 | P2 | **Plot verifier.** It now checks every drawn value or states that it does not: (1) factorial: every cell's mean / interval / labels vs "Estimated marginal means: all cells"; (2) one-way: vs its EMM table; (3) Welch: every drawn mean and interval recomputed (SciPy t) from "Group descriptives"; (4) trajectories (lme4 / glmer / GEE): the fit recomputed from the stored grid design rows and the result's coefficient table, x positions against the time column of that design, series labels against its group dummies, and Gaussian fit / lo / hi / series against "Population-level trajectory"; (5) observed values: against the fit's response fingerprint (R's `sx_put_num` SHA-256 reproduced in Python, canonical row order); (6) the fitted values of the observed-vs-fitted panel are listed as "NOT checked" in the window. | `test_aud11_04_*`: factorial mean / lo / labels (N17); Welch mean / hi (N21); binding rows (N15); lme4 / glmer / GEE fit, x, series and observed tampering all flagged; window wording |
| AUD11-05 | P2 / P3 | **Spreadsheet safety.** `.xlsx`: every formula-typed cell is written as text with the same string (`safe_text.as_text_cells`), so no formula is created. CSV / TSV / clipboard: a TEXT cell starting with = + - @ (tab, CR) gets a leading apostrophe in the exported / copied text only; numbers are never touched. This applies to Tables… Copy / CSV, Copy tables and the history / changes CSVs. The data CSV for R is untouched. Stored values are unchanged. The rule is stated on the Reports page and in the export manifest notes. | `test_aud11_05_*`: openpyxl `data_type == "s"` and no `f` cells anywhere; `'=1+1` in CSV / TSV / clipboard; stored label unchanged |
| AUD11-06 | P3 | **Orientation from structured fields.** It comes from each fit's two-row group table (or its group1 / group2 options), never parsed from note text. | `test_aud11_06_*`: decimal labels 0.5 / 1.5 give no false Check |
| AUD11-07 | P3 | **Comparison tables.** Binary mixed rows keep their odds-ratio interval (`ratio`, `ratio_ci_*` columns) and state the "log-odds" scale. The statistic keeps its name (Wald_chi2). Key facts never take "approach: (Intercept)" as the first test. REML values move to their own "REML_values_not_comparable" column (blank AIC / BIC). The roster carries each fit's diagnostics (status and flags). | `test_aud11_07_*` |
| AUD11-08 | P3 | **Trajectory labels.** Held predictors are named by display name (no aliases) and rounded to 4 significant digits. "Not marginal" is stated only for the logit model (with an identity link the conditional and marginal means coincide). The Educational view no longer shows the plot-payload block. | `test_aud11_07_08_*` |
| AUD11-09 | P3 | **Key facts.** Every effect row is a key fact (no cap). Log-named measures and the superiority null are covered in AUD11-01. | `test_aud11_09_*` (N19) |

**Mutants.** The auditor's runner was re-pointed at a pinned copy of `c66b1d9` (`E:\sx_a3_work\ui\mutants11_recheck.out`).
N03, N04, N11, N15, N17, N19 and N21 are all **KILLED**. Four of them were moved to the new code: the N03 / N17 / N19 / N21
patterns now point at the same logic in its new place (`same = len(keys) …`, the EMM early return, the Welch early return,
the effect-row loop).

**Cumulative run on `c66b1d9`: 711 passed, 6 skipped, 0 failed** (477 s; `E:\sx_a3_work\ui\logs\final4.txt`,
junit `final4.xml`; same file set as below plus `test_alpha3_audit11`).

**Note for the ATA re-run.** Copy tables now prefixes text cells starting with = + - @ with an apostrophe. A
contract that compares the ATA clipboard of a table with such a label would see it. No ATA dataset is known to have
one. Results / tables are unchanged.

## Cumulative run on `6d7e184`

**696 passed, 6 skipped, 0 failed** (466 s; `E:\sx_a3_work\ui\logs\final3.txt`, junit `final3.xml`). It covered
`test_backward_compat`, all `test_alpha3_*` (including `audit9`) and `test_w1_*` (including the gap and AUD9 files),
`test_gui`, `test_teaching`, `test_v134_gui`, `test_v136_gui`, `test_gui_v11`, `test_acceptance_workflow`,
`test_export`, `test_project`, `test_mixed`, `test_mixed_families`, `test_v12_longitudinal`, `test_v133_gui`,
`test_codegen` and `test_analyses`. Before the corrections, `e900ccf` gave 642 passed, 6 skipped (`final2.txt`).

## Not done / open

- **ATA candidate pilot.** Passed on `17a3148` (integrator: 8 / 8 plus R01). **Re-run on `c66b1d9`** (mixed payload: X /
  row names; xlsx / clipboard safety). Earlier: re-run on `a7eb040` by the integrator: 8 / 8 plus R01. Since then, the payload has also been
  appended for one-way / factorial / Welch ANOVA (ATA-003 is one-way ANOVA) and Mixed results, the plot data is bound
  to the result, and GLM coefficient names in it are renamed. No tables or columns changed, but `executed.R` /
  `result.json` change again: **re-run `candg.bat` on `6d7e184`.**
- B-07 does not draw interaction lines for covariate-adjusted ANCOVA, repeated / mixed ANOVA, mmrm, clmm or mblogit
  results; a reason is shown. Model fitted lines are drawn only for a single numeric predictor; otherwise a reason is
  shown.
- B-03 for repeated measures covers Gaussian / binary, two-level, independent-residual models (the rest is refused
  with a reason). There is no likelihood test between a mixed model and a GEE, by design.
- Spreadsheet-formula neutralisation (AUD11-05) is ON by default for CSV / TSV / clipboard text; an owner may prefer
  an opt-in. The `.xlsx` text typing is not a design choice (it keeps the stored text).
- M16 is equivalent (see above).
- The B-09 drafts are stored per project; favourites, recents and the report level / style are in QSettings.
- Known risk: Esc on the builder page is captured by its shortcut (it cancels only while a run is pending).
- The full 59-file suite (including the 100k-row bootstrap timing test) was not run.
