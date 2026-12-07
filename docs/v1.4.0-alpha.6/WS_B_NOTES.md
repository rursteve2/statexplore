# Alpha.6 workstream B (Visualization Studio): notes

Branch `a6/viz`. Tests: `tests/test_a6_viz.py` (new, one test per ID); regression files listed at the end.
Statuses use the directive's vocabulary. Nothing here has had independent verification.

## EXT-A4-07 (Studio side): script fingerprint and complete sample metadata

**Status: fixed pending verification.**

- `viz/binding.py`: new `provenance_problems`, `sample_problems` and `table_sample_problems`. The Studio no longer
  relies on `core.binding.verify_result` alone; it implements the same rule itself, so it holds whatever state
  workstream A's change is in. The Studio requires:
  - the data identity recorded at fit time, with the current identity schema;
  - the script fingerprint, present and equal to SHA-256(script). A missing fingerprint is refused (unverifiable), and
    a different one is refused as a mismatch;
  - n used, as a positive integer;
  - the analysed-row fingerprint;
  - the sample-flow count, equal to n;
  - for model kinds, the fit identity: rows, response and design fingerprints, with n equal to n used.
- These checks are applied by `verify_binding` and therefore by `fitted_payloads`, Compare models (`viz/multi.py`) and
  the prediction grid (`viz/predict.py`).
- Direct table helper (`viz/tables.py`): it requires `table_sample_problems`. That means provenance plus
  `values["sample_identity"]`, which holds n, the row fingerprint and, for cross-validation and holdout results, the
  partition fingerprint. The table payload source carries the rows, partition, content/view ids and script
  fingerprint, so any change makes the drawing stale (`verify_table_payload`).
- Producer side: new `analysis/sample_identity.py` (R lines and parser). It is hooked into `analysis/validation.py`
  `_finish` and `analysis/survey.py` `run`, with three small hunks.
  - Cross-validation partition = the fold number per canonical row (the `sx_fold` of this script, or `sx_pos` for a
    temporal split).
  - Holdout partition = training rows, then test rows.
- Historical results without these records still load and show their tables and stored plot data. The Studio does not
  draw them and says so.
- Tests:
  - `test_ext_a4_07_missing_or_changed_script_fingerprint_is_refused_in_the_studio`: missing or changed fingerprint,
    missing fit identity, n mismatches, missing provenance; a valid control and the historical load both work.
  - `test_ext_a4_07_direct_table_helper_requires_complete_sample_metadata`: native survey, CV and prediction-
    uncertainty results.

## EXT-A3-03: plot estimates, intervals, covariance, exposure values, fit identity

**Status: fixed pending verification.**

- `analysis/plots.py`, new R block `_DESIGN_R`, written in the same run as the fit. For model kinds it stores the
  design structure (variables, types, levels, terms with coding, contrasts, design-column names, weighted flag), the
  analysed row names and the per-row predictor and exposure values (up to `MAX_POINTS`).
- What is verified:
  - **Rows and response:** the row fingerprint is recomputed from the row names; `observed` is checked against the
    fit's response fingerprint.
  - **Predictor and exposure values:** the fit identity's design fingerprint is recomputed exactly from the stored
    per-row values. This is SHA-256 equality, not a tolerance.
  - **Stored exposure:** must equal exp(log(exposure)) of those values.
  - **Fitted values (GLMs):** every fitted value must equal linkinv(x'b + log exposure). For lm, fitted values come
    from QR and this check is declared as not performed.
  - **Tenfold exposure:** changes the design fingerprint and every fitted value, so it is refused.
  - **Historical fits (before Alpha.6):** for a one-predictor GLM, the fitted values are checked against the stored
    predictor values, which also verifies the exposure. A multi-predictor offset fit whose exposure cannot be verified
    is refused (fail closed; it was drawn before).
- Covariance (`covariance_problems`) must be:
  - square, finite and with a positive diagonal;
  - symmetric on the correlation scale within `64 p u kappa`;
  - PSD, with smallest eigenvalue ≥ `-sqrt(u) lambda_max`;
  - equal to the "Coefficient covariance" table entry by entry, when the result has one.
- Derived variance (`derived_variance`): x'Vx below `-(2 gamma_{p^2} sum|x V x| + p sqrt(u) sum x_j^2 V_jj)` is
  refused, never clamped. The verifier previously clamped with `max(var, 0)`, which let a negative variance pass when
  the stored band had zero width. The same check is added to the longitudinal band (`_check_band`).
- Model grid (`_verify_grid_band`):
  - every row must have x, fit, lo and hi, because a model grid has no legitimate withholding;
  - lengths must be consistent and design rows finite;
  - fit, lo, hi, eta and se_link are recomputed within roundoff bounds;
  - grid x positions are checked against the design rows.
  - Before this change, a missing interval crashed the verifier and a short column raised IndexError.
- Tolerance derivation is documented in the code above `COV_TAU`. Every bound is a roundoff bound: Higham's gamma_k for
  sums, plus a few u per elementary operation.
  - The covariance tolerance is calibrated on measured HC sandwich asymmetries of ill-conditioned designs: 0.14 to
    0.44 u kappa for a predictor at 2000 ± 0.05 / 0.5 / 5.
  - `test_ext_a3_03_robust_ill_conditioned_covariance_is_not_falsely_refused` guards against false refusals.
- Preserved:
  - the legacy band withholding (EXT-A3-01 / AUD19-04: the threshold read from the executed script) is unchanged;
  - the existing `test_ext_a3_01_*` and audit-19/20/22 tests still run;
  - sample lineage comes through EXT-A4-07 above.
- Tests: `test_ext_a3_03_covariance_must_be_finite_symmetric_and_psd_up_to_roundoff`,
  `test_ext_a3_03_band_intervals_covariance_and_derived_variance_of_new_fits`,
  `test_ext_a3_03_robust_ill_conditioned_covariance_is_not_falsely_refused`,
  `test_ext_a3_03_actual_exposure_values_tenfold_mutation_is_refused`.
- Not covered: per-row values above `MAX_POINTS` (20,000 rows) are not stored, and their checks are declared as not
  performed. The per-row panels are not stored either. Longitudinal (mixed) plot data is unchanged apart from the
  covariance and variance checks.

## EXT-A4-01: exact complete coordinate roster

**Status: fixed pending verification.**

- `viz/payload.py` `check()`:
  - required columns per layer kind;
  - explicitly supported missing values only: an empty cell (y / lo / hi all missing); an absent interval (both
    bounds); a one-sided bound only on a layer declared `open_ends`; a withheld band (both bounds); a gap in a
    profile line; an undefined metric of a split;
  - unpaired interval bounds are refused, as is an interval without its estimate;
  - duplicate (panel, series, position) keys are refused in summary and model layers;
  - a missing x is refused.
- `viz/render.py` `verify_layers`:
  - complete tuples are compared as multisets, as before;
  - incomplete drawn tuples must each be a distinct payload tuple with the same missing positions and the same other
    coordinates, so an extra incomplete record is refused (previously all incomplete rows were silently dropped);
  - a drawing record with a missing field, ragged fields, or an element without panel / series / payload row is
    refused.
- Export uses the same `verify_layers`, so exported layers get the same verification.
- Tests: `test_ext_a4_01_payload_roster_rules`, and `test_ext_a4_01_extra_incomplete_duplicate_missing_field_and_ragged_records[ggplot2|base]`
  on native renders. A group with one row (a legitimately missing interval) passes.

## EXT-A5-01 + REQ-08: multi-model comparison on verified identities

**Status: fixed pending verification.** Scope extension partly done; see the owner decision below.

- `viz/multi.py`: comparison requires all of the following.
  - every result verified (EXT-A3-03 / EXT-A4-07);
  - the same data content id and view id: the same row numbers in different data are refused, as is another view;
  - the same analysed-row fingerprint and n, and the same fit row fingerprint;
  - the same response variable and response fingerprint;
  - the same estimand (fitted mean, predictor, link, exposure basis; or kind, group order, sidedness and mu; or the same
    single factor);
  - the same grid or cells, the same scale, interval level and x categories.
  - The interval method may differ; it is named per model.
- Every reason is listed. Different-data results are never overlaid: the approved D-07 contract allows only "separate
  educational panels", which open each result on its own.
- Eligible panels, extended beyond line/band per the D-07 text ("two or more explicitly chosen compatible fitted
  models"):
  - the fitted line;
  - the t-test estimate with its interval (Welch vs pooled);
  - one-factor ANOVA group means (pooled vs Welch).
  - Multi-factor cell overlays are refused.
- Payload types `fitted_compare_lines|estimates|cells`, with teaching texts. flexplot is refused for them with reasons.
- Studio: a "Panel to compare" selector; the models list shows any result with a comparable panel.
- Tests:
  - `test_ext_a5_01_same_row_numbers_of_different_data_are_never_overlaid`: one changed value, the same rows; plus a
    view change. The alpha.5 check passed this case.
  - `test_req_08_estimates_and_group_means_of_different_methods_are_compared`: native ggplot2 and base renders with
    layer verification, and incompatible refusals.

## EXT-A5-02 + REQ-10: prediction grids

**Status: fixed pending verification** for the eligible scope below. **Unsupported by approved contract** for the
refused classes.

- `viz/predict.py` rewritten; `viz/design.py` new.
- **Before R:**
  - Focal values must be finite numbers or existing levels, distinct, 1..1000, in the requested order.
  - Booleans are refused.
  - Settings must be complete and valid; unknown variables are refused.
  - The exposure must be finite and > 0, and equal to 1 for models without an offset.
  - Contrast end points must be valid and different, and their difference finite: (1e308, -1e308) is refused as
    PRED-OVERFLOW.
  - Every design row, linear predictor and mean must be finite (exp overflow is refused).
  - Standardized grids have a row budget of 200,000 rows x values.
  - The test proves that nothing reaches the worker.
- **In R:** the design rows are built natively with `model.matrix` from the stored terms, levels and treatment
  contrasts, and must reproduce the fit's column names. R then computes:
  - predictions and Wald intervals;
  - standardized means (average of the inverse link, with the delta method on the link scale, transformed; bounded);
  - slopes (derivative on the response scale, delta method; only when the focal predictor enters linearly);
  - contrasts (conditional: link scale, as difference / rate ratio / odds ratio; standardized: difference of means).
- **After R:** order and cardinality must equal the request exactly. Values must be finite. The quantile must match
  scipy within 1e-12. Every number is checked against an independent Python computation (`DesignSpec` rows, the same
  formulas) within propagated roundoff bounds:
  - design rows;
  - eta;
  - se;
  - fit, lo and hi;
  - gradients;
  - the link-scale mean;
  - slopes and contrasts.
  - Reproducing the stored band is no longer the acceptance test.
  - Fourteen malformed-output mutations per target are refused.
- Eligible (REQ-10):
  - lm, robust lm, logistic, Poisson, NB2, quasi-Poisson and Gamma (identity / log / logit link);
  - any number of numeric predictors, treatment-coded factors, raw polynomials and their interactions;
  - conditional targets at displayed settings (defaults: sample mean / reference level);
  - standardized targets over the analysed rows;
  - factor contrasts, slopes, and exposure (expected count for the stated exposure).
- Refused with capability ids:
  - PRED-MIXED and PRED-GEE (mixed and GEE);
  - PRED-CLASS-PROB (ordinal and multinomial class probabilities);
  - PRED-ANOVA-EMM;
  - PRED-SURVEY;
  - PRED-NOT-MODEL;
  - PRED-LINK (other links);
  - PRED-NO-COVARIANCE;
  - PRED-NO-DESIGN (earlier fits: only the one-linear-predictor conditional grid, PRED-LEGACY-LINEAR);
  - PRED-TERM-UNSUPPORTED (natural splines, transformed terms);
  - PRED-CONTRASTS (non-treatment);
  - PRED-NO-ROWS, PRED-WEIGHTED and PRED-BUDGET;
  - PRED-SLOPE-NONLINEAR (a note; use a contrast);
  - PRED-REQUEST, PRED-OVERFLOW, PRED-OUTPUT and PRED-UNVERIFIED.
  - No prediction intervals and no simultaneous intervals.
- Studio: focal predictor, target, other-predictor settings ("name = value; ..."), level-valued grid and contrast.
- The renderer is verified: payloads drawn by ggplot2 and base pass `verify_layers`.
- Tests:
  - `test_ext_a5_02_nonfinite_overflow_and_invalid_requests_are_refused_before_r`;
  - `test_ext_a5_02_malformed_or_edited_outputs_are_refused`;
  - `test_req_10_conditional_standardized_factor_contrasts_and_exposure_match_independent_oracles` (statsmodels OLS /
    GLM and numpy for lm, Poisson with exposure, logistic averages);
  - `test_req_10_unsupported_classes_are_refused_with_capability_ids`;
  - the GUI test `test_req_08_10_studio_compares_estimates_and_predicts_with_factor_focal_and_average_target`.
- Changed alpha.5 test: `test_req_10_prediction_grid_matches_an_independent_oracle` asserted that a two-predictor lm
  is NOT eligible. REQ-10 makes it eligible, so the assertion is inverted, with a comment.

## REQ-07: flexplot 0.27.0

**Status: raw routes are fixed pending verification (unchanged from alpha.5). Fitted routes are unsupported by
approved contract.**

- Raw scatter, histogram, box and means routes: flexplot's own layers are verified against independent computations.
  These are the existing `test_req_07_*` tests, unchanged.
- Fitted (stored-result) payloads, including the new compare and prediction types, are refused for flexplot class by
  class (`engines.FLEXPLOT_FITTED_REFUSAL`). `flexplot::visualize()` / `compare.fits()` / `added.plot()` refit, or need
  the fitted object, which is not stored. None of them can satisfy the exact-fit contract.
- Eligible exclusions and alternatives: every fitted class is drawn by ggplot2 or base R from the same verified payload
  (exact layers).
- **Owner decision requested:** confirm that fitted flexplot stays excluded. The alternative is an explicit "refit with
  flexplot" mode, labelled as a NEW fit, which D-02 / D-05 would need to approve.

## REQ-09: view-only interaction

**Status: fixed pending verification.** Mostly preserved.

- Zoom, pan, fit/reset (key 0) and tooltips transform only the view. The existing test shows that no redraw and no
  payload change happen. Stale renders are dropped by generation, and the snapshot check is unchanged.
- New: tooltips are switched off when the drawn layers fail verification (`studio._rendered`), so a tooltip never
  reports a coordinate that is not in the figure.
- flexplot previews have no tooltips (an engine-specific limitation, stated).
- No new test. The change is a one-line condition; owner visual / real-display checks remain open (coverage gap).

## REQ-11: survey and validation Studio summaries

**Status: fixed pending verification.**

- Identity is exact: see EXT-A4-07 (sample identity, partition and script fingerprint in the table payload source).
- Per-row versus metric distinction:
  - per-split and per-sample metrics are labelled "one value per split / sample, not per-row";
  - prediction tables are labelled as one prediction per grid value;
  - undefined split metrics are stated.
- No row-level data is drawn. Unverified results are refused.
- Tests: `test_req_11_metrics_and_per_row_values_are_labelled_distinctly`, plus the EXT-A4-07 table test.
- The alpha.5 fixture `_survey_result` in `tests/test_a5_viz.py` gained provenance and sample identity, which the new
  rule requires.

## Files touched outside the obvious area (merge risk)

- `analysis/validation.py` (`_finish`: two hunks) and `analysis/survey.py` (`run`: two hunks). Workstream C may also
  edit `validation.py` for EXT-A4-21. The sample identity is independent of C's fold roster; reconcile the partition
  fingerprint with C's roster if C adds one.
- `analysis/plots.py`:
  - the R plot-data block for model kinds gains `design`, `rownames`, `row_vars` and `response_levels`. These are
    additive fields; frozen ATA paths (`plot_data.grid.*`) are unchanged;
  - the verifier changed.
- `gui/pages/studio.py`:
  - grid, compare and tooltip code;
  - one small hunk in `open_saved` that restores the new grid fields. This is the favourites / saved-plot code that
    workstream E may touch.
- `tests/test_a5_viz.py`: two justified updates (see above).

## Open owner decisions

1. REQ-07: fitted flexplot remains refused (see above). Confirm, or authorise a labelled refit mode.
2. REQ-08 / D-07: different-data comparisons are never overlaid. Approve or decline a "separate panels, explicitly
   labelled different data" compare view. Today the user opens each result on its own.
3. REQ-10:
   - the following stay unsupported by contract: mixed / GEE predictions (conditional vs population-integrated), class
     probabilities, spline terms (knots not stored), survey-weighted predictions and prediction intervals. Confirm
     this scope, or schedule each one with its reference campaign;
   - standardized predictions use the stated exposure for every row. Decide whether averaging with each row's own
     exposure is wanted.
4. EXT-A3-03: historical multi-predictor offset results (before Alpha.6) are now refused in the Studio, because their
   exposure values cannot be verified. This is fail-closed; previously they were drawn with only a positivity check.
