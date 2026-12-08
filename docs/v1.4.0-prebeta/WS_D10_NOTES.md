# Pre-beta workstream D10 (REQ-10 / D-10 under owner decisions 42A-03 and 42A-01): notes

Branch `pb/d10` (base b30350d). Tests: `tests/test_pb_d10.py` (new, 9 tests). Nothing here has had independent
verification.

## Scope and status

| ID / item | Status | Rationale |
|---|---|---|
| 42A-03 standardized targets on the basis route (spline lm, lmer / lme / glmer fixed part, GEE, MMRM, survey, clm / multinom / clmm / mblogit class probabilities) | fixed pending verification | Implemented: average over the stored analysed rows of the inverse link / class probabilities (never the inverse link of an average), Jacobian of the averaged quantity, delta-method SE; verified against native-R refits (predict() / hand X b + numDeriv). |
| 42A-03 survey standardized target | fixed pending verification (defined estimand; one owner question) | Weighted by the fit's survey weights; variance = design-based coefficient covariance with the analysed covariate rows and weights held fixed. Equals the coefficient part of `survey::svypredmeans` (rel 1e-7). The design variance of the averaging population (svypredmeans' second part) is NOT included and the label says so (`PRED-SURVEY-MARGIN-VARIANCE`). See owner decision 1. |
| 42A-03 discrete contrasts (standardized means; class probabilities, conditional and standardized) | fixed pending verification | Difference (to minus from) with the difference of the Jacobians; class contrasts per class in the stored class order, summing to zero. |
| 42A-03 derivative contrasts (slopes) on the basis route | fixed pending verification | Every numeric focal: central difference through the stored basis, step h = 1e-5 x observed range (stated), its Jacobian and delta SE; mean classes and class probabilities, conditional and standardized. Verified against the analytic ns() derivative (rel 1e-7), numDeriv::grad on R's predict(), analytic lmer slope (rel 1e-9). Replaces the alpha.7 note PRED-SLOPE-BASIS. |
| 42A-03 MMRM | fixed pending verification | New basis producer (`mmrm::component(fit, "x_matrix")`, the result's coefficients / covariance). Marginal mean = its population mean; conditional / population / standardized; verified against an mmrm refit and emmeans(mmrm). |
| 42A-03 CLMM | fixed pending verification | New basis (thresholds + fixed slopes, their block of the reported covariance). Class probabilities with random effects = 0, labelled NOT marginal; population target refused PRED-MIXED-MARGINAL. Verified against a clmm refit (hand P + numDeriv). |
| 42A-03 mblogit | fixed pending verification | New basis (coefmat; covariance reordered class-major BY NAME, checked). RE = 0, labelled; PQL labelled. Verified against mclogit's own `predict(conditional = FALSE)` and numDeriv SEs on a refit. |
| 42A-03 > 20,000 analysed rows (PRED-NO-ROWS) | unsupported by approved contract (budget refusal, individual) | Rows are not stored above the plot-data storage limit (`plots.MAX_POINTS`), so the stored terms cannot be re-proven against the fit's design and no averaging population exists. Every target refused with PRED-NO-ROWS and the reason; standardized requests are also bounded by PRED-BUDGET (200,000 row predictions, slopes count x 3). See owner decision 2. |
| 42A-03 historical results without a basis | unsupported by approved contract (individual refusal; records immutable) | lme4 / nlme / glmer / GEE / clm / multinom / svyglm fitted before alpha.7, and mmrm / clmm / mblogit fitted before this change: refused with the alpha.7 ids (PRED-MIXED, PRED-GEE, PRED-CLASS-PROB, PRED-SURVEY), reason now per engine and saying "historical result, kept unchanged; run the analysis again (an explicit refit, a separate new result); the Studio never refits". Alpha.7 survey bases have no row weights: their standardized target is refused PRED-SURVEY-AVERAGE (conditional unchanged). |
| 42A-03 GLMM / CLMM / mblogit marginal over random effects | unsupported by approved contract | D-10 itself: "no automatic random effect integration". PRED-MIXED-MARGINAL; the row-averaged RE = 0 target is offered and labelled as not marginal. |
| 42A-01 mixed / GEE / survey interval labels | fixed pending verification | Labels already distinguished identity-link population mean, nonlinear conditional (RE = 0), robust GEE and survey design df; added to every lmer / lme / glmer / mmrm / clmm / mblogit payload: "model-based normal-quantile (z) ... large-sample approximation; no Satterthwaite / Kenward-Roger ...; not an exact small-sample interval", and for GEE the robust (sandwich) z equivalent. No mixed / MMRM / GEE / survey / class PI (PRED-PI-UNSUPPORTED, MMRM reason added). |
| Payload / renderer checks | fixed pending verification | New `viz.payload.effect_problems` (applied in `predict._checked` to every grid incl. alpha.6): class-contrast order / range / sum zero, slopes at the grid in class order and summing to zero, intervals contain estimates, standardized target labelled. Class sums and Jacobian column sums are checked at every evaluation point (`predict_basis._class_sums`). New payloads drawn by both renderers with `verify_layers == []`. |
| Studio | fixed pending verification | No new controls: the existing target combo ("Standardized", "Population-averaged") and contrast fields reach the new routes; `_effects_html` shows class-contrast and class-slope tables and the slope method. |

## Route table (model class x target x contrast / slope x interval)

Evidence = test in `tests/test_pb_d10.py` (new) or `tests/test_a7_pred.py` (alpha.7, rerun green).

| Class | Target | Contrast / slope | Interval | Status | Evidence |
|---|---|---|---|---|---|
| lm + ns() spline | conditional | link contrast; slope (central diff.) | t CI (resid. df); opt-in PI | implemented | a7 spline test; d10 spline test (slope = analytic ns' derivative 1e-7, emtrends 5e-3) |
| lm + ns() spline | standardized | contrast of standardized means; standardized slope | delta t CI; PI refused (PRED-PI-UNSUPPORTED) | implemented | `test_req_10_standardized_spline_predictions_slopes_and_contrasts_match_an_independent_r_refit` (mean(predict()) 1e-9, numDeriv SE 1e-7) |
| lm + spline, factor focal | standardized | contrast | delta t CI | implemented | same |
| lmer / lme (RE = 0) | conditional, population (identity: same, labelled) | link contrast; slope | z CI, labelled (42A-01) | implemented | a7 mixed test; d10 mixed test (lmer slope = analytic 1e-9) |
| lmer / lme | standardized | contrast; slope | delta z CI | implemented | `test_req_10_mixed_gee_and_mmrm_standardized_slopes_contrasts_match_refits_with_42a_01_labels` (lmer refit, predict(re.form = NA)) |
| glmer (RE = 0, logit) | conditional | odds-ratio contrast; slope | z CI, labelled NOT marginal | implemented | a7 mixed test; d10 mixed test |
| glmer | standardized (rows averaged, RE = 0, labelled) | difference contrast; slope | delta z CI | implemented | d10 mixed test (glmer refit, predict(re.form = NA, type = response) + numDeriv) |
| glmer / clmm / mblogit | population (marginal over RE) | - | - | refused PRED-MIXED-MARGINAL | d10 mixed / clmm tests |
| geeglm | conditional, population | link contrast; slope | robust z CI, labelled | implemented | a7 GEE test; d10 mixed test |
| geeglm | standardized | contrast; slope | robust delta z CI | implemented | d10 mixed test (vbeta, numDeriv) |
| mmrm | conditional, population | link contrast; slope | z CI, labelled | implemented (new basis) | d10 mixed test (emmeans(mmrm) est 1e-4, SE 1e-3) |
| mmrm | standardized | contrast; slope | delta z CI | implemented | d10 mixed test (refit, numDeriv) |
| svyglm (linear, quasibinomial) | conditional | link contrast; slope | t CI on residual design df | implemented | a7 survey test |
| svyglm | standardized (survey-weighted) | contrast; slope | delta t CI on design df; coefficient-part variance (labelled PRED-SURVEY-MARGIN-VARIANCE) | implemented | `test_req_10_survey_standardized_predictions_match_svypredmeans_coefficient_part_and_design_df` (svypredmeans estimate 1e-9, coefficient part 1e-7, full KG variance shown larger) |
| svyglm, alpha.7 basis (no row weights) | standardized | - | - | refused PRED-SURVEY-AVERAGE | survey test; a7 survey test |
| clm / multinom | conditional | class contrasts (joint Jacobian, sum 0); class slopes | logit-scale bounded CI per class | implemented | `test_req_10_class_probabilities_standardized_contrasts_and_slopes_match_refits_with_joint_covariance` |
| clm / multinom | standardized | class contrasts; class slopes | as above | implemented | same (predict(type = prob) averaged 1e-5; numDeriv joint covariance, rows sum < 1e-12) |
| clmm / mblogit (RE = 0) | conditional, standardized | class contrasts; class slopes | as above, z, labelled | implemented (new bases) | `test_req_10_clmm_and_mblogit_fixed_part_class_probabilities_match_refits` |
| any mixed / GEE / survey / class / standardized | - | - | prediction interval | refused PRED-PI-UNSUPPORTED | a7 + d10 tests |
| > 20,000 analysed rows | any | - | - | refused PRED-NO-ROWS (budget) | `test_42a_03_remaining_refusals_are_individual_with_stable_ids_and_no_hidden_fit` |
| standardized beyond 200,000 row predictions | standardized | - | - | refused PRED-BUDGET | same |
| historical (no basis) per engine | any | - | - | refused PRED-MIXED / PRED-GEE / PRED-CLASS-PROB / PRED-SURVEY | same |
| replay (fresh Rscript) | spline standardized + contrast + slope; clm standardized class contrast; clm conditional class contrast + slopes; svyglm standardized; mmrm population | | | verified: same payload id, same contrast / slope dicts; draw_figure.R draws | `test_req_10_standardized_contrast_and_slope_code_replays_in_a_fresh_rscript` |
| Studio (real signals) | standardized target via the existing combo, contrast by keyClicks | class contrast + slopes table | | verified | `test_req_10_studio_standardized_class_contrast_and_slopes_through_existing_controls` |

### What is and is not rebuilt in Python (declared in `payload.verification`)

- Plain terms (numeric / factor / raw polynomial: lmer, lme, glmer, GEE, MMRM, svyglm, clm, multinom, clmm, mblogit in the
  tests): every analysed row's design row is rebuilt in Python (`DesignSpec`) and the averages, Jacobians, contrasts and
  slopes are recomputed with first-order roundoff bounds. (The cumulative-logit bound uses |F_k| + |F_k-1|, the terms R
  sums before differencing; found by a 20,000-row stress run.)
- Spline / I() terms (ns() lm; centred quadratic time): rows are NOT rebuilt in Python. Conditional points are recomputed
  from R's design rows; standardized averages and their Jacobians are taken from R through the stored basis (whose exact
  reproduction of the fit's design is checked by the check sums) and only the SEs / bounds / contrasts / slopes built on
  them are recomputed. The independent check is the R-side refit oracle in the tests (predict() on the analysed rows,
  analytic ns() derivative, numDeriv).
- A slope is a central difference (truncation O(h^2)); it is not an analytic derivative and is labelled as such.

### Red on the old code

`tests/test_pb_d10.py` against a b30350d source snapshot: 9 failed / 0 passed (PRED-BASIS-AVERAGE, PRED-MIXED for mmrm /
clmm / mblogit, no `effect_problems`, generic historical text).

### Intended changes to existing tests

`tests/test_a7_pred.py` (4 assertions, each commented "pre-beta (42A-03, intended change)"): spline standardized no longer
PRED-BASIS-AVERAGE (now: standardized PI refused); mixed standardized now accepted; survey standardized refused only for a
basis without row weights; class contrasts now accepted.

### Other consequences

- Payload ids of basis-route payloads change for the same request (42A-01 label notes added; the PRED-SLOPE-BASIS note
  removed). Saved grid plots are regenerated on open (existing behaviour); no stored record is changed.
- New basis records are additive (`row_weights` for svyglm; classes "mmrm", "clmm", "mblogit"); schema id stays
  `sx-pred-basis/1`, alpha.7 records are read unchanged.

## Owner decisions / open items

1. Survey standardized variance: offered with the coefficient-part design variance (sample covariate distribution held
   fixed, labelled). The full Korn-Graubard predictive-margin variance (svypredmeans) needs the design's PSU / strata /
   FPC (or replicate weights) of ALL design rows in the stored basis; not implemented. Decide whether the labelled
   estimand is acceptable or whether the full variance is mandatory (then: store design structure, new basis version).
2. > 20,000 analysed rows: refused (budget). Possible amendment: store a deterministic probe subset of rows + the fit's
   own design rows for them so conditional predictions are re-provable; standardized would stay budget-refused.
3. Slope step 1e-5 x range is a numerical choice (documented, verified against analytic derivatives); no tolerance was
   changed.

## Functions touched (merge-conflict risk)

- `analysis/pred_basis.py`: `CLASSES`, `basis_r` (new `row_weights`, `prelude` args), `mixed_r` (mmrm / clmm / mblogit),
  `_MBLOGIT_R` (new), `survey_r` (row weights), `parse` (row_weights; mblogit matrix).
- `viz/predict_basis.py`: most of the module (constants, `validate`, `r_code`, `verify_output` split into helpers, new
  `row_weights`, `step`, `slopes_on`, `_point`, `_eval_rows`, `_class_sums`, `_verify_*`, `_prob_bounds`, `_z_note`,
  `_target_text`; `assemble` rewritten; `_clm_point` gains `magnitudes`).
- `viz/predict.py`: `REFUSED_KINDS["mixed_model"]` text, `assess` (historical per-engine reason), `_checked` (adds
  `effect_problems`), comments.
- `viz/payload.py`: appended `effect_problems` (new); nothing else.
- `gui/pages/studio.py` (localized): `__init__` (target combo item text "Population-averaged (mixed / MMRM / GEE
  models)"), `_effects_html` (class contrast / class slope tables, method). No `_reload` / `_done` / `open_saved` edits.
- `tests/test_a7_pred.py`: 4 intended assertion changes (above).

## Tests run (Windows venv, bundled R 4.6.2, this branch)

- `tests/test_pb_d10.py` 9 passed; `tests/test_a7_pred.py` 10 passed; `tests/test_a6_viz.py` 18; `tests/test_a5_viz.py`
  28; `tests/test_a4_viz.py` 27; `tests/test_a6_gui.py` 22; `tests/test_a7_studio.py` 26; `tests/test_a7_acceptance.py`
  8; `tests/test_mixed.py` 12; `tests/test_mixed_families.py` 12; `tests/test_a6_tch_mixed.py` 6;
  `tests/test_w1_07_assessment_mixed.py` 7; `tests/test_w1_08_compare_mixed.py` 4; `tests/test_survey.py` 6;
  `tests/test_a6_ata.py` 18 + 1 skipped (needs the candidate portable); `tests/test_discovery_families.py` 8. All passed.
- Stress (scratch script): clm / spline standardized at the full 200,000-row budget, n = 2,000 and n = 20,000: verified,
  13-14 s (clm, Python row recompute) / 0.3 s (spline).
