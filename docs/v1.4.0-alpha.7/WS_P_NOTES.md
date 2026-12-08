# Alpha.7 workstream P (prediction grids, REQ-10 / D-10 under owner decision 3): notes

Branch `a7/predict`. Tests: `tests/test_a7_pred.py` (new). Nothing here has had independent verification.

## REQ-10 (D-10, decision 3): status

**Fixed pending verification** for the routes marked "implemented + verified" below. **Unsupported by approved
contract** (explicit refusal with a stable id) for the routes marked "refused". No route is silent.

### What changed

- New `analysis/pred_basis.py`: a **stored prediction basis**, written in the same R run as the fit, from the fitted
  object. It holds:
  - the fixed-effect terms with their `predvars`, deparsed with exact hexadecimal numbers. These carry the spline
    knots, polynomial coefficients and centring constants, so a basis is never refitted on a grid;
  - the factor levels, the contrasts and the design-column names;
  - the coefficients (clm: thresholds + slopes; multinom: the coefficient matrix) and the covariance the result reports;
  - the t df, sigma for lm, the classes, and the result's interval level;
  - the analysed rows' predictor values (up to 20,000 rows);
  - exact check sums of the fit's design: column sums, sums of squares and row-weighted sums.

  The record is written only if the design rebuilt from the stored terms equals the fit's own design matrix
  **exactly**. If it does not, the record says "unavailable" and the route is refused. A failure or a warning never
  costs the analysis (`tryCatch` on both).

  Producers:
  - `framework.run_analysis`: `lm` with a natural-spline term (`ordinary_r`), `ordinal_reg` (clm) and `multinom_reg`;
  - `mixed.run`: lme4, nlme, glmer and geepack (`mixed_r`);
  - `survey.run`: survey-weighted linear and logistic regression (`survey_r`).

  Each producer stores the record as `result.values["pred_basis"]`, bound to the result id and the analysed-row
  fingerprint.
- New `viz/predict_basis.py` (the route that uses the stored basis):
  - **Eligibility:** the basis is bound to this result; the rows are stored and their n equals n used; the
    coefficients match the design columns; the covariance is finite, symmetric and PSD.
  - **Request validation before R:** the same rules as alpha.6, plus the class-specific refusals listed below.
  - **R code:** fits nothing and reads no data file. It rebuilds the stored rows' design (check sums) and the grid rows
    through the stored terms.
  - **Python verification:**
    - the check sums must equal the stored ones exactly (otherwise PRED-BASIS-MISMATCH);
    - every estimate, SE and bound is recomputed with first-order roundoff bounds (the alpha.6 helpers);
    - design rows of plain terms are also rebuilt in Python (`DesignSpec`). Rows of spline / `I()` terms are declared
      "NOT rebuilt in Python" in `payload.verification`.
  - **Payload:** `fitted_prediction_grid` with a typed `table` per row: x, class, estimate, SE (and its scale), lower,
    upper, scale, interval type, df, and status. It also carries the source (result id, rows fingerprint, script
    fingerprint, basis formula / predvars) and `code` (the R prediction code).
- `viz/predict.py`:
  - dispatch to the basis route (`assess`, `validate`, `build`);
  - `GridSpec.interval` ("confidence" by default; "prediction" is opt-in). `to_dict` adds the key only when it is not
    the default, so alpha.6 request identities are unchanged;
  - the PI on the alpha.6 lm route (`_pi_check`, R code, `verify_output`, `_assemble`);
  - `source_problems`: results without plot data are checked with the EXT-A4-07 provenance / sample rules;
  - the payload checks (`_checked`);
  - helpers for the Studio: `has_prediction_basis`, `has_offset`, `observed_values`.
- `analysis/plots.py`: lm plot data gains `sigma` (an additive field). It is the PI variance source, and it is checked
  against the stored residuals (SS / df).
- `viz/payload.py`: a NEW function `prediction_problems`, which is separate from `check`. It checks that:
  - class probabilities sum to one per position, in the stored class order, inside (0, 1);
  - a PI layer is drawn if and only if one was requested, and it encloses the CI;
  - the scale and the interval are stated.

  `predict.build` applies `check` + `prediction_problems` to every grid payload.
- `gui/pages/studio.py`:
  - results with a stored basis are listed (ordinal / multinomial / mixed without a time variable / survey regression);
  - a "Population-averaged (mixed / GEE)" target;
  - a "prediction interval" checkbox (unchecked by default), restored in `open_saved`;
  - the range, defaults and labels of the focal predictor come from the basis on the basis route.

### Routes

| Route: model class x target x interval | Status | Evidence (tests/test_a7_pred.py) |
|---|---|---|
| lm with `splines::ns` x conditional x 95% CI (+ contrast) | implemented + verified: stored knots; estimates, SE, CI and contrast equal `predict(lm, se.fit)` on an independent refit (rel 1e-9); extrapolation beyond the boundary knots is noted | `test_req_10_spline_basis_predictions_and_prediction_interval_match_r_predict_on_a_refit` |
| lm with spline x conditional x **prediction interval** (opt-in) | implemented + verified against `predict(interval = "prediction")` | same |
| lm with spline x standardized | refused: PRED-BASIS-AVERAGE | same |
| lm (alpha.6 route) x conditional x **prediction interval** (opt-in; sigma^2 + se^2, t on the residual df) | implemented + verified against statsmodels `obs_ci` (rel 1e-9). Numeric and factor focal. An edited bound and an unrequested PI output are refused | `test_req_10_lm_prediction_interval_is_opt_in_matches_statsmodels_and_needs_a_variance_source` |
| lm x PI without stored sigma (pre-alpha.7) / sigma disagreeing with residuals | refused: PRED-PI-NO-VARIANCE | same |
| lm x standardized x PI; lm_robust / Poisson / logistic x PI | refused: PRED-PI-UNSUPPORTED | same |
| lmer / lme x conditional (random effects = 0) x Wald z CI, fixed-effect vcov | implemented + verified: hand-built X b / x'Vx in numpy (rel 1e-12) and `emmeans(lmer.df = "asymptotic")` / emmeans(lme) on a refit (1e-4, optimizer agreement); contrast | `test_req_10_mixed_population_level_predictions_match_hand_built_and_emmeans_refits` |
| lmer / lme x "population-averaged" target | implemented (identity link: the same numbers, labelled) | same |
| lmer, centred quadratic time (I(time - c)) | implemented + verified against an emmeans refit of the RAW polynomial; the rows of `I()` terms are declared as built from the basis, not in Python | same |
| glmer (logit) x conditional on RE = 0 x Wald z CI | implemented + verified (hand-built, emmeans on the link scale). Labelled "NOT marginal over the random effects" | same |
| glmer x population-averaged / marginal over RE | refused: PRED-MIXED-MARGINAL (no automatic RE integration) | same |
| mixed (any) x PI; mixed x standardized | refused: PRED-PI-UNSUPPORTED; PRED-BASIS-AVERAGE | same |
| geeglm x marginal mean x Wald z CI, **robust sandwich** vcov | implemented + verified against emmeans(geeglm) (vbeta); shown to differ from the naive vcov; factor contrast | `test_req_10_gee_marginal_predictions_use_the_robust_sandwich_covariance` |
| geeglm x PI | refused: PRED-PI-UNSUPPORTED | same |
| svyglm (linear, quasibinomial) x conditional x t CI on the residual design df (degf - p + 1), design-based vcov, weights unchanged | implemented + verified against `predict.svyglm` SE on a refit. The quantile equals the one in the result's own `confint` coefficients; the result's level (0.9) is honoured | `test_req_10_survey_predictions_use_the_design_covariance_and_design_df` |
| svyglm x standardized / PI | refused: PRED-SURVEY-AVERAGE / PRED-PI-UNSUPPORTED | same |
| survey rank / other survey kinds | refused: PRED-SURVEY (no basis) | same |
| clm (proportional odds) x conditional x class probabilities, delta SE on the probability scale, logit-scale bounded CI | implemented + verified: rows per class in the stored order; sums to 1 (< 1e-14); probabilities and SEs equal `emmeans(mode = "prob")` on a refit (1e-5 / 1e-3); numeric and factor focal | `test_req_10_ordinal_and_multinomial_class_probabilities_sum_to_one_and_match_emmeans` |
| multinom x conditional x class probabilities | implemented + verified (as clm; reference category first) | same |
| clm / multinom x contrast; x PI | refused: PRED-CLASS-CONTRAST; PRED-PI-UNSUPPORTED | same |
| tampered knots / unbound basis / rows not stored / invalid covariance / missing basis / edited script | refused: PRED-BASIS-MISMATCH / PRED-NO-BASIS / PRED-NO-ROWS / PRED-NO-COVARIANCE / PRED-NO-BASIS / PRED-UNVERIFIED. Invalid requests never reach R | `test_req_10_basis_route_refuses_tampered_unbound_or_missing_bases_with_capability_ids` |
| mmrm, clmm, mblogit mixed fits; mixed / ordinal / multinom / survey fits before alpha.7 | refused: PRED-MIXED / PRED-GEE / PRED-CLASS-PROB / PRED-SURVEY (no basis stored) | same; `test_a6_viz.py::test_req_10_unsupported_classes_are_refused_with_capability_ids` |
| basis route x slopes (derivatives) | not offered: PRED-SLOPE-BASIS note (use a contrast) | payload notes |
| Renderers (ggplot2 + base) for every new payload | verified: `verify_layers` == [] (CI / PI ribbons, class series, dodged factor points) | `_drawn_ok` in every R test above |
| Replay in a fresh Rscript | verified: the prediction code reproduces payloads that pass the same verification with the same payload id; the exported `draw_figure.R` draws the figure (clm and lmer) | `test_req_10_basis_prediction_code_and_figure_replay_in_a_fresh_rscript` |
| Studio (real Qt signals) | verified: an ordinal result is listed (no plot data); class-probability grid; PI checkbox `click()` gives PRED-PI-UNSUPPORTED for clm and a labelled PI for lm; the snapshot is stale after a toggle | `test_req_10_studio_predicts_class_probabilities_and_an_opt_in_prediction_interval_by_real_clicks` |
| Payload checks of the new classes | verified: sum to one, class order, unknown class, PI without request / missing / not enclosing, missing labels | `test_req_10_prediction_payload_checks_cover_class_probabilities_and_prediction_intervals` |

Red on the old code:
- alpha.6 refused every class above (PRED-MIXED, PRED-GEE, PRED-CLASS-PROB, PRED-SURVEY, PRED-TERM-UNSUPPORTED);
- it had no PI;
- the spline test asserts that the alpha.6 design route still refuses a spline.

### Concrete gaps (refused, not done)

1. Standardized (row-averaged) targets on the basis route: splines, mixed, GEE, survey, class probabilities. Python
   cannot rebuild per-row spline / `I()` rows, so the averages would not be independently verified. Survey averaging
   would also need a design-weighted averaging population and its design variance.
2. Marginal-over-random-effects predictions of GLMMs (integration over the random-effect distribution). They are
   refused as decision 3 / D-10 require.
3. Prediction intervals for anything but the unweighted Gaussian lm. This includes mixed models: no predictive
   variance for a new cluster / observation is defined.
4. Slopes / marginal effects (derivatives) on the basis route. Contrasts between two focal values are offered for the
   mean classes; class-probability contrasts are not.
5. The mixed-model df: predictions use the normal quantile (the same as the stored trajectory band) and the model-based
   fixed-effect vcov, even when the coefficient table uses Satterthwaite / Kenward-Roger. This is labelled. KR-adjusted
   covariance is not used.
6. mmrm, clmm and mblogit fits have no basis (PRED-MIXED).
7. Fits with more than 20,000 analysed rows store no rows, so the basis cannot be checked: PRED-NO-ROWS.

### Owner decisions / notes

- Whether mixed-model predictions should use Satterthwaite / Kenward-Roger df and the KR-adjusted covariance instead of
  z / model-based (gap 5). Today they are consistent with the stored trajectory band.
- The spline route is reachable only from Linear regression: it is the only analysis with the "nonlinear" slot.

## Functions touched (merge-conflict risk)

- `viz/payload.py`: **only appended** `prediction_problems` (new). `check` is unchanged.
- `viz/render.py`: **not touched**: `verify_layers`, `_expected`, `replay_script` and the historical-bound checks are
  unchanged.
- `viz/predict.py`: `GridSpec`, `Eligibility`, `assess`, `default_focal`, `default_settings`, `validate`, `r_code`
  (PI lines), `verify_output` (PI lines), `build`, `_assemble` (PI layers, table). New: `_pi_check`, `source_problems`,
  `_checked`, `has_prediction_basis`, `has_offset`, `observed_values`. The refusal texts in `REFUSED_KINDS` are
  reworded; their ids are the same.
- `analysis/plots.py`: `payload_r` (one line: `sigma`).
- `analysis/framework.py`: `run_analysis` (append the basis R; parse `pred_basis`).
- `analysis/mixed.py`: `run` (the same two hunks).
- `analysis/survey.py`: `run` (the same two hunks).
- `gui/pages/studio.py`:
  - `__init__` (target item, PI checkbox, toggled hookup);
  - `_results`, `_fill_panels`, `_focal_changed`, `grid_spec`;
  - `open_saved`: one line (restores the PI checkbox). This is the save / favourites code that WS-S may change.
- `tests/test_a6_viz.py::test_req_10_unsupported_classes_are_refused_with_capability_ids`: the spline assertion is
  inverted (an intended change, with a comment).

## Tests run (all on this branch, Windows venv, bundled R)

- `tests/test_a7_pred.py`: 10 passed.
- Viz: `test_a6_viz.py` 18 passed; `test_a5_viz.py` 28 passed; `test_a4_viz.py` 27 passed; `test_a6_gui.py` 22
  passed.
- Mixed: `test_mixed.py` 12; `test_mixed_families.py` 12; `test_a6_tch_mixed.py` 6.
- Survey and plots: `test_survey.py` 6; `test_w1_08_plots.py` 9; `test_w1_08_plots_more.py` 6.
- Other: `test_a6_ata.py` 18 passed + 1 skipped (needs the candidate portable); `test_discovery_families.py` 8;
  `test_alpha3_audit10.py` 19; `test_alpha3_audit11.py` 15.
- All passed.
