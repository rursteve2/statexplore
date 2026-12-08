# Alpha.7 workstream V (validation, partitions, AMD validation metrics, exposure)

Branch `a7/valid`. Tests: `tests/test_a7_valid.py` (every test name starts with its ID or owner decision). Statuses use
the directive's vocabulary; nothing here is a formal closure (independent qualification decides).

## EXT-A4-21 (P2): legacy split helper and partition verifier — fixed pending verification

What changed:

- `discovery/partition.py`: identities are validated BEFORE any coercion. New `strict_int` accepts only a Python /
  numpy integer that is not a Boolean, an integral finite float (JSON / pandas may carry `3.0`) or canonical decimal
  text; it never truncates (`int(0.9) == 0`, `int(False) == 0`, `int(1.9) == 1` are never legal identities). New stable
  check ids: `schema.fields` (record not a mapping, missing / undeclared field, text field not text), `id.malformed`
  (row ID missing, Boolean, fractional, non-finite), `fold.malformed` (fold / repeat / draw / position identity
  missing, Boolean, fractional). Declared exact layouts: `UNIT_FIELDS`, `MANIFEST_FIELDS`, `DRAW_FIELDS`. A malformed
  record is reported and EXCLUDED from every later check (so its row also fails `id.missing`), never repaired.
  Applied in `verify_manifest`, `verify_draws`, `verify_roster` (R roster part identity), `verify_boot_roster`,
  `verify_parts`, `verify_accounting`, `manifest_parts`, `verify_record` (a malformed stored record gets no identity:
  `identity` None, not verified).
- `verify_manifest`'s per-split logic moved into `_verify_split_records`, shared with the new `verify_split`.
- Inherited helper `discovery/validate.check_split` (v1.3.3) now delegates to `partition.verify_split`: exact schema
  and integer identities, no extra rows (`id.unexpected`), no missing rows (`id.missing`), legal folds for the mode
  (`fold.illegal`; holdout 0/1, K-fold 1..K (+0 for participants-in-clusters), time -1..origins; with `k` / `cuts`
  when given, otherwise any positive / >= -1 fold), non-empty training and test parts (`fold.empty_train` /
  `fold.empty_test`), unit overlap, cluster coverage and chronology. Returns `"[check id] part: detail"` strings.
  Callers pass `k` / `cuts`: `ValidationRunner.__init__`, `gui/widgets/validation_panel.py` (Preview).
- Validation workspace verifier (`analysis/validation._verify`): analysed / part row IDs parsed strictly before use
  (`id.malformed` refuses the result).
- Bootstrap multiplicities, group / cluster / participants-in-clusters rules and time chronology are unchanged.

Adverse controls (each red on the alpha.6 code, demonstrated by running them against a copy of the base `src`:
extra / missing / empty / illegal returned `[]`; fold 0.9 / False and row 1.9 returned `[]`; missing row ID raised
`KeyError`):

| Control | Test |
|---|---|
| inherited helper: extra rows | `test_ext_a4_21_inherited_helper_extra_partition_rows_refused` |
| inherited helper: missing rows | `test_ext_a4_21_inherited_helper_missing_partition_rows_refused` |
| inherited helper: empty parts | `test_ext_a4_21_inherited_helper_empty_partitions_refused` |
| inherited helper: illegal folds | `test_ext_a4_21_inherited_helper_illegal_partitions_refused[...]` |
| new verifier: fold 0.9 | `test_ext_a4_21_new_verifier_fractional_fold_refused[rows/participant/cluster/pic]` |
| new verifier: fold False | `test_ext_a4_21_new_verifier_boolean_fold_refused[...]` |
| new verifier: row ID 1.9 | `test_ext_a4_21_new_verifier_fractional_row_id_refused[...]` |
| new verifier: missing row ID | `test_ext_a4_21_new_verifier_missing_row_id_refused[...]` (absent / None / NaN) |

Also: `..._inherited_helper_malformed_identities_refused`, `..._new_verifier_schema_is_exact`,
`..._malformed_identities_refused_by_draw_roster_and_accounting_verifiers`,
`..._stored_record_with_malformed_identity_is_not_verified`, `..._workspace_verifier_refuses_fractional_row_ids`,
`..._strict_int_never_coerces`. Valid controls: `..._valid_ordinary_grouped_and_bootstrap_plans_pass[rows/participant/
cluster/pic]` (with multiplicity check), `..._valid_temporal_plan_passes`, `..._valid_grouped_rule_participant_overlap_
still_refused`. Native training-only fitting and replay evidence: the alpha.6 native suites (`tests/test_a6_val.py`
workspace tests, `tests/test_a5_screen.py`, `tests/test_v13x.py`) rerun green, and every new native validation test
below replays its export in a fresh `Rscript` (training-only selection is checked by the actual-roster verifier
`roster.selection` / `roster.fit_outside_train` before each chunk is committed).

## Owner decision 1 / REQ-05: AMD validation metrics — fixed pending verification (ordinal, multinomial); gaps below

What changed (`discovery/validate.py`):

- Single-level ordinal (`ordinal::clm`, logit) and multinomial (`nnet::multinom`) searches are validated:
  `SUPPORTED_FAMILIES` + `CATEGORICAL_KINDS`; `refusals()` no longer returns `amd.validation.family.ordinal /
  .multinomial` (ids kept in `VALIDATION_CAPABILITIES`, text says lifted in alpha.7).
- R (`R_VALIDATE`): the held-out prediction is the n x K class-probability matrix (`sx_val_probs`; the response is
  dropped from newdata because `predict.clm` with it returns only the observed class' probability), columns in the
  DECLARED category order (`sx_val_classes`, from the variable's categories; multinomial is not reordered
  reference-first). A part whose training rows (or the selected model's complete training rows) lack an analysed
  class fails explicitly ("outcome class(es) X absent from the training part (class absence ...)"). A row without a
  complete valid probability vector is counted in `excluded_unpredicted`, never dropped silently; incomplete rows and
  unseen predictor levels keep their existing counters. `predictions`: observed = class index, predicted = most
  probable class (ties: lowest index). New per-row block `class_probs` (split, fold, row_id, class_index, class,
  probability). `train_mean` is NA for these kinds (the reproduction script relaxes that column's `need=scored`
  only for them).
- Python: `_class_check` verifies the returned probabilities before a chunk is committed (class order, one complete
  vector per predicted row, observed / predicted indices). Metrics (`METRIC_KINDS`, documented in the code and in the
  performance table note): `log_loss` (p clipped to [1e-12, 1 - 1e-12] as for binary), `Brier_multiclass` (sum over
  classes, 0..2), `ranked_probability_score` (ordinal only; cumulative, divided by K - 1, 0..1), `accuracy`; per class
  (`class_performance`): n, n_observed, n_predicted, recall, precision (missing when the denominator is 0),
  mean_probability. Aggregation: per fold and pooled per split mode (observation-weighted; K-fold repeats pooled), as
  for the other families.
- Evidence / export / reproduction: new typed evidence `class_probabilities.csv` and `class_performance.csv` (only for
  these kinds), performance columns per kind, `classes` in the record and manifest. The reproduction script replays the
  class probabilities and recomputes every metric with an independent R implementation (`sx_perf_cat`).

Tests (native R): `test_owner_decision_1_ordinal_validation_metrics_match_independent_refits` (holdout + 3-fold CV;
class probabilities vs statsmodels `OrderedModel` refits on each training part, atol 2e-5; metrics vs loop-based
hand computation (1e-10) and vs the statsmodels probabilities (1e-4); pooled aggregation; class order; fresh-R replay
passes; a tampered probability fails "class probabilities: probability"),
`test_owner_decision_1_multinomial_validation_preserves_class_order` (reference category 3: classes stay 1, 2, 3;
vs statsmodels `MNLogit`; per-class counts / recall / mean probability; replay),
`test_owner_decision_1_ordinal_pipeline_and_class_absence` (whole pipeline, class 5 observed once: its fold fails
with the class-absence reason, run partial, no predictions / probabilities for it; bootstrap; replay),
`test_owner_decision_1_categorical_forecast_and_bootstrap[ordinal|multinomial]` (time-ordered splits with the AIC
rule in the pipeline; bootstrap selection stability; replays). Pure Python: `..._refusal_scope_after_lifting`,
`..._metric_definitions_by_hand`. Changed alpha.6 test (intended): `tests/test_a6_val.py::
test_req_05_refused_configurations_have_stable_capability_ids` now asserts ordinal / multinomial are NOT refused.

### Validation configurations (AMD validation)

Targets: rows = new observations; participant / cluster / participant-in-cluster = grouped; forecast = time-ordered.
"verified" = covered by native tests with independent references and fresh-R replay (alpha.5 / alpha.6 / alpha.7).

| Family (engine) | Design | Split types | Status |
|---|---|---|---|
| Gaussian (lm) | single-level | holdout, K-fold (repeated), bootstrap, forecast | supported, verified (alpha.5/6) |
| Binary logistic (glm) | single-level | holdout, K-fold, bootstrap, forecast | supported, verified (alpha.5/6) |
| Poisson / NB2 / quasi-Poisson, with or without exposure | single-level | holdout, K-fold, bootstrap, forecast | supported, verified (alpha.5/6; exposure alpha.6/7) |
| Gamma (log) | single-level | holdout, K-fold, bootstrap, forecast | supported, verified (alpha.5) |
| Ordinal (clm, logit) | single-level | holdout, K-fold, forecast; bootstrap selection stability | supported, verified (alpha.7) |
| Multinomial (multinom) | single-level | holdout, K-fold, forecast; bootstrap selection frequency only | supported, verified (alpha.7); per-coefficient bootstrap estimands unavailable (n_coef 0: one coefficient per class contrast, not summarized) |
| Gaussian LMM (lme4 / nlme, non-mmrm) | longitudinal / clustered | participant, cluster, participant-in-cluster holdout / K-fold / bootstrap; forecast (continuous time) | supported, verified (alpha.5/6) |
| GEE (Gaussian / binary) | longitudinal | participant / cluster splits, bootstrap, forecast (population-average); p rule only | supported, verified (alpha.5/6) |
| Binary GLMM (glmer) | longitudinal | all | REFUSED `amd.validation.family.glmm`: a marginal prediction for a new participant needs integration over the random effects (not implemented) |
| Ordinal CLMM (clmm) | longitudinal | all | REFUSED `amd.validation.family.clmm`: marginal class probabilities need integration over the random effects (not implemented) |
| mmrm (marginal) | longitudinal | all (structure workflow B excepted) | REFUSED `amd.validation.mmrm`: no prediction for new participants implemented |
| any | survey design | all | REFUSED `amd.validation.survey`: AMD searches take no survey design, so there is no design-aware sampling, weighting or design-based metric to verify |
| quasi-Poisson / Gamma | single-level | AIC rule | REFUSED `amd.validation.rule.aic_quasi` (no likelihood comparison) |
| GEE | longitudinal | AIC rule | REFUSED `amd.validation.rule.aic_gee` (no likelihood; QIC selection not implemented) |
| any, per-model complete cases | any | AIC rule in pipeline | REFUSED `amd.validation.rule.aic_per_model` |
| workflow B (structures) | longitudinal | p rule | REFUSED `amd.validation.rule.p_structure` |

Concrete remaining gaps (no blanket waiver; each needs an owner decision or a future verified contract):

1. GLMM validation (`amd.validation.family.glmm`) — required marginal / conditional prediction estimand not defined.
2. CLMM validation (`amd.validation.family.clmm`) — same, for class probabilities.
3. mmrm validation (`amd.validation.mmrm`).
4. Survey-design-aware validation (`amd.validation.survey`) — AMD has no survey searches; C-08 permits none without
   verified design-aware sampling / metrics.
5. Multinomial bootstrap per-coefficient estimand summaries (selection frequency is reported).

## Owner decision 2 / REQ-01: exposure — fixed pending verification

- `discovery/rcode.py` `sx_offf`: still adds `offset(log(exposure))` through `sx_add` (which de-duplicates an
  identical repeated term); now stops ("must enter the model exactly once") when the resulting formula has any other
  number of offsets than one (fail closed instead of a summed / missing exposure).
- `discovery/space.py`: `SearchSpaceError.capability` and `EXPOSURE_CAPABILITIES`: `amd.exposure.gamma`,
  `amd.exposure.longitudinal` (now refused before family resolution, so a longitudinal count search with exposure is
  refused by its exposure id), `amd.exposure.family`; an exposure with an inferred (unset) family no longer raises an
  uncontrolled `AttributeError` (it is refused with `amd.exposure.family`).
- No family substitution: NB2 boundary remains "not estimable as NB2" (never Poisson); Gamma stays Gamma.

Tests: `test_owner_decision_2_offset_helper_adds_the_exposure_exactly_once` (fresh R, the shipped helper text),
`..._offset_exactly_once_in_fit[poisson|quasipoisson]` (vs statsmodels with the offset once; a doubled offset differs
by > 1 AIC), `..._offset_exactly_once_in_transfer_and_native_replay[poisson|nb2]` (Full Analysis script: one offset
per formula; portable bundle replayed in fresh R: one offset in the fitted formula, coefficients / logLik equal the
single-offset reference), `..._offset_exactly_once_in_validation_and_its_replay` (held-out predictions vs statsmodels
single offset; exported reproduction passes in fresh R), `..._gamma_and_longitudinal_exposure_refused_with_capability`.

## REQ-01..REQ-05, REQ-11 (validation / partition side) — preserved

No change to screening, BY / Bonferroni families, resume, count / survey screening identity or survey rank tests. Reruns
listed in the final report. REQ-11: `partition_identity` is still set only from a verified actual roster; malformed
identities now also refuse (no identity). Studio rendering is unchanged (other workstream).

## Files touched

`src/statexplore/discovery/partition.py`, `src/statexplore/discovery/validate.py`, `src/statexplore/discovery/rcode.py`
(`sx_offf` only), `src/statexplore/discovery/space.py` (`SearchSpaceError`, exposure refusals),
`src/statexplore/analysis/validation.py` (`_verify` strict IDs), `src/statexplore/gui/widgets/validation_panel.py`
(one call passes `k` / `cuts`), `tests/test_a7_valid.py` (new), `tests/test_a6_val.py` (one intended assertion change).

## Owner decisions / scope notes

- The gaps 1-5 above remain explicit refusals; none is claimed complete.
- Output shapes: AMD validation of the previously eligible families is unchanged (no new columns or files for them;
  the reproduction script's embedded evidence schema lists two more table layouts, used only by ordinal / multinomial).
