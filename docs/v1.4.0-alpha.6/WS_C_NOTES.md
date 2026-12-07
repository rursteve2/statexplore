# Alpha.6 workstream C (validation, AMD families, screening, survey rank)

Branch `a6/valid`. Tests: `tests/test_a6_val.py` (every test name starts with its ID). Statuses use the directive's
vocabulary. Nothing here is a formal closure: the reviewer's independent qualification decides.

## EXT-A4-21 (P2): exact partition / fold rosters — fixed pending verification

What changed:

- New module `src/statexplore/discovery/partition.py`: an independent verifier with stable check identifiers
  (`partition.CHECKS`). It checks the PLANNED roster (AMD manifests and bootstrap draws), the ACTUAL roster R used
  (training rows, test rows, the selected model's fit rows, the predicted rows, whether the selection ran on exactly the
  training rows), and failed-part accounting. Checks:
  `split.roster`, `id.unexpected`, `id.duplicate`, `id.missing`, `id.unit_mismatch`, `fold.illegal`, `fold.empty_test`,
  `fold.empty_train`, `unit.overlap`, `cluster.no_training`, `time.chronology`, `draw.roster`, `draw.position`,
  `draw.unexpected_id`, `draw.unit_integrity`, `draw.size`, `roster.part`, `roster.unexpected_id`,
  `roster.duplicate_id`, `roster.overlap`, `roster.train_mismatch`, `roster.test_mismatch`,
  `roster.fit_outside_train`, `roster.prediction_outside_test`, `roster.selection`, `roster.draw_mismatch`,
  `accounting.part`, `accounting.status`, `accounting.reason`, `accounting.predictions`, `accounting.totals`,
  `identity.partition`.
- AMD validation (`discovery/validate.py`): the R code (`sx_val_split`, `sx_val_boot`) returns the actual roster of
  every part / draw; `ValidationRunner._call` verifies it BEFORE a chunk is committed (a mismatch leaves the chunk
  uncommitted and the run failed). The planned manifest and draws are verified at construction. Failed-part accounting
  is verified after assembly (a finding sets status `failed`). `partition.verify_record(v)` re-verifies a stored record.
- Two defects found by the verifier and fixed: (1) a forecast split with rows without a time value planned a part
  `time:fold-1` that R never runs (the run then failed on "returned parts"); (2) in R, a row without a planned fold
  (NA) was silently in every training part of an unordered split (now in no part).
- Validation workspace (`analysis/validation.py`): k-fold, grouped k-fold, temporal, holdout, full-procedure CV
  (single-level and longitudinal: cluster / participant / temporal) and stability subsamples return their actual R
  roster; `_verify` checks exact membership against the complete rows computed in Python, legality, unit overlap,
  temporal composition, n_train / n_test in the reported tables, skipped folds with reasons. A finding sets the result
  to FAILED with the reason (never drawn or exported as verified).
- Bootstrap multiplicities: a unit drawn m times contributes m whole copies (new drawn IDs); the R roster is compared
  as a multiset of (source row, drawn unit) pairs (R reorders rows within a draw by participant and time).
- Training-only transformation: standardized / centred derived variables remain refused (unchanged); the occasion
  index and factor levels are rebuilt from each part's own rows (unchanged). No fitted leakage was found.

Tests: `test_ext_a4_21_*`, including `..._workspace_cv_rosters_are_verified_and_mutations_refused[kfold|grouped|
temporal]`, `..._workspace_holdout_roster_is_the_reserved_split`, `..._workspace_stability_and_procedure_cv_rosters`,
`..._workspace_longitudinal_procedure_rosters[cluster|participant|temporal]` (native R; tampered rosters refused) and
pure-Python ones (valid controls for rows / participant / cluster / participants-within-clusters plans; each
manifest mutation fails on exactly its own check; unit overlap; cluster without training; empty parts; forecast
chronology and the fold -1 defect; draw mutations; multiplicity; actual-roster mutations; bootstrap roster; failed-part
accounting). Native R runs: `test_req_05_*` in `tests/test_a5_screen.py`, `tests/test_v135.py`, `tests/test_v136.py`.
The test mock `_ChunkSession` in `tests/test_v136.py` now returns the (additive) roster, one prediction per reported
test row, `train_mean` and a reason for budget-stopped parts, as the R contract does (the old mock's inconsistent
responses are now refused by the accounting check). Red on the old code: the forecast fold -1 plan
(`test_ext_a4_21_forecast_chronology_and_missing_time_rows`); the verifier itself is new.

## REQ-05 — fixed pending verification (split verification, accounting); unsupported by approved contract (rest)

- Split verification and failed-fold accounting: above.
- Fit budget (A5-D01 cleanup `tryCatch(..., finally = sx_budget_reset())`) unchanged.
- Eligible family metrics (Gaussian, binary, count incl. exposure, Gamma), training-only full procedure, group / time
  splits and native forecasts: preserved (alpha.5), now with verified partitions.
- Refused configurations carry stable capability identifiers (`validate.VALIDATION_CAPABILITIES`,
  `validate.refusals(run, cfg)`, `feasibility(...)["refusals"]`, `ValidationError.capabilities`):
  `amd.validation.family.ordinal`, `.multinomial`, `.glmm`, `.clmm`, `amd.validation.mmrm`, `amd.validation.survey`,
  `amd.validation.rule.aic_quasi`, `.aic_gee`, `.aic_per_model`, `.p_structure`.
- Ordinal / multinomial held-out metrics and survey-aware / GLMM validation are NOT implemented (see owner decisions).

Tests: `test_req_05_refused_configurations_have_stable_capability_ids`.

## REQ-01 — fixed pending verification (exposure offsets)

- `SearchSettings.exposure` (count families Poisson / NB2 / quasi-Poisson, single-level only): `offset(log(exposure))`
  in every candidate, reduced, null and validation model (`sx_offf` in `sx_fit_model`, NB2 boundary Poisson fit,
  identity fingerprint); positive finite values on every row with an outcome, missing exposure refused, never imputed;
  Gamma / Gaussian / longitudinal searches refuse an exposure. Fit identity gains `exposure` only when set (earlier
  identities unchanged). Coding records the exposure; the educational script shows the offset.
- Transfer: the Full Analysis receives the same exposure (`glm_*` builder `exposure` slot) and verifies against the
  candidate's fingerprint (the design fingerprint includes the exposure variable on both sides).
- Quasi restrictions and F-04 (IRLS epsilon 1e-11 / maxit 200) unchanged; no likelihood comparison for quasi families.
- GUI: "Exposure (count models)" selector on the AMD page (enabled for count families only; saved in the form state).

Tests: `test_req_01_exposure_offset_matches_statsmodels[poisson|quasipoisson]`, `test_req_01_nb2_exposure_*`,
`test_req_01_exposure_transfers_to_the_full_analysis`, `test_req_01_exposure_validation_predicts_with_the_offset`,
`test_req_01_exposure_refusals`.

## REQ-02 / REQ-03 — preserved (no change); verification by the existing suites

Count and design-adjusted survey screening, BY / Bonferroni with recorded families, missing p and ties, resume and
history: no code change in this workstream; `tests/test_a4_screening.py` and `tests/test_a5_screen.py` rerun.

## REQ-04 — fixed pending verification (typed rank record); teaching text is workstream D

- `survey.run(..., "rank")` now stores `result.values["rank_test"]` (schema 1) from survey::svyranktest itself:
  `capability` ("survey.rank.eligible"), `engine`, `method`, `scores`, `scores_label`, `k`, `levels`, `group_n`
  {level: n}, `domain` {rows_analysed, rows_in_design, definition}, `design` {type taylor|replicate, replicate_type,
  replicates, weight, psu, strata, fpc, nest, lonely_psu}, `degf_design`, `p`, `log10_p`, `alternative`
  ("two-sided"), `interval` (None) + `interval_reason`. Two groups: `reference`, `comparison`, `direction`
  ("comparison minus reference"), `estimate`, `estimand`, `statistic` "t", `t`, `df` (= degf(design) - 1), `df_rule`.
  k >= 3: `statistic` "F", `chisq`, `F` (= Chisq / (k - 1)), `df1` (= k - 1), `df2` (= degf(design) - k + 1),
  `F_rule`, `df_rule`. The table "Design-based rank test" is unchanged.
- Refusals carry `SurveyInputError.capability` (`survey.RANK_CAPABILITIES`): `survey.rank.scores`,
  `.outcome_missing`, `.groups_count`, `.continuous_group`, `.group_levels`, `.unordered_outcome`,
  `survey.design.replicate_jkn`, `survey.design.replicate_fay` (paired / one-sided / calibrated-PPS identifiers are
  registered for the assistant and register; those routes are not offered by the Survey page).

Tests: `test_req_04_rank_record_matches_native_svyranktest` (Taylor and bootstrap-replicate designs, 2 and 3 groups,
three score types, against a separate fresh-Rscript survey::svyranktest oracle), `test_req_04_rank_refusals_carry_*`.

## REQ-11 (partition / metric side) — fixed pending verification (fields exposed; rendering is workstream B)

- AMD validation record: `partition` {schema, identity (SHA-256 of units, manifests, draws, time values and partition
  settings), parts [{part, split, mode, fold, train_rows, test_rows, train_sha256, test_sha256}], times, time_var,
  roster_verified, roster_parts_verified, checks}; `result_scope` {per_row, per_part, metric} naming which blocks are
  per-row values and which are metrics.
- Validation workspace results: `values["partition"]` {schema, scheme, k, seed, rows, rows_sha256, identity, parts
  [{part, fold, train_rows, test_rows, predicted_rows, train_sha256, test_sha256}], verified, findings, checks} and
  `values["result_scope"]` {metric, per_row, per_part, note}. A Studio route should refuse a result whose
  `partition.verified` is not True.

### Partition identity for binding (integration with workstreams A and B)

`values["partition_identity"]` (Validation workspace results) and the top-level `partition_identity` of an AMD
validation record are set ONLY from a verified actual roster (the `identity` of the partition block), else None.
`core.binding.sample_metadata` (workstream A) reads exactly this key. Workstream B's `values["sample_identity"]
["partition"]` is a second, R-side fingerprint of the same assignment (different byte layout); it is not used as the
partition identity: a refused roster leaves `partition_identity` None even when B's fingerprint exists.

## Owner decisions / scope resolution requested

1. Ordinal and multinomial AMD validation metrics (multiclass log loss / Brier / RPS on class-probability predictions):
   not implemented; refused as `amd.validation.family.ordinal` / `.multinomial`. Implementing needs a new validation
   evidence schema (per-class predictions) and reproduction checks. Confirm whether this is a required configuration.
2. Survey-aware validation and GLMM / CLMM validation: refused (`amd.validation.survey`, `.glmm`, `.clmm`); AMD has no
   survey design and marginal mixed-model predictions need integration over random effects. Confirm the refusal scope.
3. Exposure for Gamma or for longitudinal (mixed / GEE) count searches: refused (no approved longitudinal GLM AMD
   route). Confirm.
4. Ordinary row k-fold with a participant-ID variable present keeps its documented leakage warning (declared row
   split, overlap reported) instead of a refusal; grouped and AMD participant targets refuse overlap.
