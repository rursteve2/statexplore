# Workstream V / J (amd) - AMD expansion and predictive validation (V01-V04), teaching (T01-T03)

Branch `v16/amd` from dev/v160 09a7bc5. New modules: `discovery/amd16.py` (V01 search, V04 transfer),
`discovery/amd16_cv.py` (V02 partitions / validation, V03 training-only preprocessing and MI),
`gui/pages/amd_structured.py` (workspace "Structured Model Discovery", after "Automated Model Discovery"),
`extensions/ws_amd.py` (refusals, GUI page, teaching routes). The inherited AMD engine (`discovery/engine.py`,
`validate.py`, `partition.py`, `space.py`), its rosters, ordering, seeds, outputs and ATA output shapes are NOT changed;
the new routes are additive and live in their own workspace.

## Contracts pinned (before the comparisons; CONTRACTS.md section 9)

**V01 search.** Candidates are `StructuredModel`s fitted by `mixed_struct.run` (single fit authority; long_struct for
mmrm / nlme). Rosters: "growth" (Gaussian, `long_struct.build`: forms linear / quadratic / piecewise x random none /
intercept / linear / all x residual structures) and "guided" (`model_builder.guided`: families x random intercept /
correlated / uncorrelated slopes over one subject). Order = declared axis order, index from 1; no RNG (seed recorded as
none); roster digest = SHA-256 of canonical model identities (terms / blocks as sets). Ranking only within one engine
group (lme4 Gaussian; lme4 Laplace = glmer + glmer.nb so Poisson/NB2 rank together; clmm; mmrm; nlme), one
approximation, one method, identical analysed rows (rows digest) and, for BIC, identical BIC n. ML default; REML only
for Gaussian rosters with an identical fixed part. Rule AIC or BIC from the fitted objects, exact ties -> lower index.
Pre-fit refusals of single candidates (e.g. `l08.resid.unidentified_combo`) and failed fits are listed and counted,
never replaced. Record: roster (fixed term ids, random block ids, residual, engine, approximation, status, refusal,
logLik, k, AIC, BIC, n, rows digest, singular, converged, warnings), objective, rule, counts, data signature
(`engine.data_signature` = view id), limitations (post-selection, no causal claim, same-likelihood rule).
Refusals: `v01.amd.incompatible_likelihood`, `v01.amd.reml_fixed`, `v01.amd.auto_alter`.

**V02 validation.** Partitions in Python before any fit: units = text keys (integer-valued numbers without ".0") sorted
as text; K-fold = inherited `validate._assign` with PCG64([seed, repeat]); targets: `cluster` (all rows of held-out
units; marginal predictions: identity link x'b, else Gauss-Hermite Q = 30 over the new blocks, <= 2 dims), `forecast`
(origins c_k; train t < c_k, test c_k <= t < c_(k+1); subjects without training rows excluded and counted; conditional
on training modes; lme4 / clmm only), `crossed` (`new_a`: B modes used when known; `new_both`: B folds stream
1000 + repeat, mixed rows excluded). Exact leakage checks per part; < 2 test or training units -> singleton refusal.
`fixed` (one candidate) or `pipeline` (every fitted roster candidate refitted and the search rule applied inside each
training part). Fits reuse `mixed_struct.build_script` bodies renamed per candidate, run on training rows in one R
call; predictions and metrics in Python from returned parameters (hex) and the model's own Python design;
metrics = inherited `validate._metrics` / `_cat_metrics` per part and pooled (observation-weighted).
Refusals: `v02.cv.leakage`, `v02.cv.singleton_folds`, `amd.validation.survey`, `v02.forecast.unsupported_engine`,
`v02.validation.{glmm,clmm,mmrm}.uncalibrated`.

**V03 training-only.** Per part (and imputation): MI first (mice pmm / norm, `ignore` = test rows, test outcomes
masked, stream (part-1)*m+imp of set.seed(seed) with L'Ecuyer-CMRG = the v1.5.1 engine's stream rule; predictions
averaged over m on the response scale), then zscore / center (training mean / SD n-1; from the source of a derived
zscore / center variable) and one-factor ML scores (factanal on the training correlation matrix, no rotation, sign
sum(loadings) > 0, W = Sigma^-1 Lambda on training-standardized items). Artefacts returned as hex. Refusals:
`v03.mi.ignore_categorical_leak`, `mi.route.r18.refused` (MI + pipeline), `v03.preprocess.full_data_learned`.

**V04 transfer.** Record: exact model dict + digest, roster digest, data signature, rows digest, rank, rule,
objective, seed (none), limitations, `confirmed: False`. `confirm()` required; `load_into_builder` populates the
Structured Mixed Models page (guided candidates) or the Longitudinal Growth & Covariance page (growth / residual) and
verifies the page's model identity equals the transferred one, else `v04.hidden_fallback`; changed view or tampered
model -> `v04.stale_fit`; unfitted / failed candidate -> `v04.hidden_fallback`; `claim("causal"|"confirmatory")` ->
`v04.causal_claim`. The search result is never modified. D19: nothing is applied automatically.

## V02 conditional calibration (OWN-160-09)

Predeclared in `tests/fixtures/v160/PF125_amd_group_time/CALIBRATION.md`, committed in 702a3ae before any run; harness
`tests/v160_amd_calibrate.py`, run from a pinned snapshot of 09f7cc8 (R = 200 each). Evidence:
`E:\sx_v160_work\amd\calibration\<route>\` (per-replicate JSON) and `E:\sx_v160_work\amd\evidence\calibration_*.json`.

| Route | Result | Numbers |
|---|---|---|
| GLMM (binary, Laplace) | **FAILED -> typed refusal** `v02.validation.glmm.uncalibrated` | mean(y - p_hat) = 0.00224, MCSE 0.00031 = 7.2 MCSE (> 4: FAIL) although < delta 0.01; power control 35.9 MCSE |
| CLMM | PASSED (target cluster) | 2.49 / 0.50 / 2.03 MCSE, max abs 0.0011; power control 36.2 / 9.5 / 43.2 MCSE |
| MMRM | PASSED (target cluster) | mean -0.00039, 0.18 MCSE |

The GLMM predictions equal native glmer + adaptive quadrature at 1e-4 (PF125), so the failure is the Laplace
estimator's small-cluster bias (8 rows per cluster), not code. The gate is per family AND target: CLMM / MMRM are
enabled for new clusters only; their forecast / crossed targets are refused with the same id (not calibrated). The
NB2 / Poisson GLMM validation falls under the GLMM gate (refused; its exactness vs native closed form passes).

## Per-requirement status

| Route | Status | Tests |
|---|---|---|
| V01.amd.lmm.random_structure | DONE | test_v160_amd_search.py::test_V01_growth_roster_matches_native_ranking (OBJ 1e-6, AIC/BIC, order EXACT) |
| V01.amd.glmm.count | DONE | ::test_V01_count_roster_poisson_nb2_matches_native (vs addendum at declared tolPwrss) |
| V01.amd.growth.time_forms | DONE (linear / quadratic / piecewise) | growth roster test; roster order test |
| V01.amd.covariance | DONE (within one engine) | ::test_V01_covariance_roster_mmrm_matches_native |
| V01.refuse.cross_engine / reml_fixed / auto_alter | DONE | ::test_V01_refuse_* , ::test_V01_ranking_refused_on_different_rows_and_ties_by_index |
| V02.cv.grouped.new_cluster | DONE (LMM; CLMM; mmrm) | test_v160_amd_validation.py::test_V02_partitions_equal_independent_numpy_oracle, ::test_V02_heldout_predictions_vs_native_refits[gauss_cluster, ordinal_cluster, mmrm_cluster], ::test_V02_metrics_recomputed_independently |
| V02.cv.time.forward | DONE (lme4; GLMM refused; CLMM refused as uncalibrated for forecast) | [gauss_forecast] |
| V02.cv.crossed.new_level | DONE | [crossed_new_a], [crossed_new_both] |
| V02.validation.glmm | REFUSED-with-reason (failed calibration, OWN-160-09) | ::test_V02_calibration_outcome_is_the_shipped_gate; exactness [binary_cluster], [count_cluster] |
| V02.validation.clmm | DONE (new clusters) | [ordinal_cluster] + calibration |
| V02.validation.mmrm | DONE (new subjects); forecast refused `v02.forecast.unsupported_engine` | [mmrm_cluster] + calibration |
| V02.refuse.survey / row_split_clustered / singleton_folds | DONE | ::test_V02_refusals_before_any_split, ::test_V02_leakage_check_detects_a_planted_leak |
| V02 pipeline (selection inside training) | DONE | ::test_V02_whole_pipeline_selects_inside_each_training_part |
| V03.train_only.scaling / factor_scoring / mi | DONE | test_v160_amd_leakage.py::test_V03_scaling_parameters_vs_numpy (CF), ::test_V03_factor_weights_vs_independent_lavaan (PAR), ::test_V03_training_artefacts_identical_under_heldout_perturbation |
| V03.perturbation.invariance | DONE (EXACT hex) + RED control | ::test_V03_red_control_full_data_scaling_leaks |
| V03.refuse.ignore_categorical / pooled_selection | DONE | ::test_V03_refusals, ::test_V03_native_mice_ignore_evidence |
| V04.transfer.spec_seed / confirmation / limitations | DONE | test_v160_amd_search.py::test_V04_*, test_v160_amd_gui.py (both builders) |
| V04.refuse.stale_fit / causal / hidden_fallback | DONE | ::test_V04_stale_and_hidden_fallback_refused, ::test_V04_stale_after_data_view_change, ::test_V04_causal_and_confirmatory_claims_refused, GUI uncorrelated-slope refusal |
| T01.lessons.V_amd | DONE | method.V01-V03; test_v160_amd_teach.py (12) + V15-PF14 native R check in test_v150_teach_library.py |
| T03 exercises / glossary | DONE (10 exercises groupAMD, 5 glossary terms) | ::test_T03_* |
| T03 worked examples (ex.*) | NOT DONE | no registered ex.* example for this workspace (lesson numeric examples only) |
| T04 / T05 code | N/A: roster has no AMD T04 row; AMD validation code stays NOT_AVAILABLE (OWN-160-10) | lessons have `code.method_id = null` |
| Typed records (0.12) for the 2 new kinds | NOT DONE | results are ordinary untyped AnalysisResults (add_result allows it) |

## Crosswalk of previously refused AMD routes

- `amd.validation.family.glmm` (inherited engine): unchanged; structured GLMM validation also refused (failed
  calibration, `v02.validation.glmm.uncalibrated`).
- `amd.validation.family.clmm`, `amd.validation.mmrm` (inherited engine): unchanged in the inherited Validation page
  (registry.AMD_VALIDATION_DEFERRED untouched, `mi/amd_mi.deferrals_unchanged()` still true); positive routes now in
  Structured Model Discovery (CLMM / mmrm, new clusters). Integrator/owner: decide whether the inherited deferral
  texts should point to the new workspace.
- `amd.validation.survey`: retained (also declared in REFUSALS for the new workspace).
- `mi.route.r18.refused`: retained (declared in ws_amd REFUSALS so `Refused()` can raise it; same meaning).
- `mi.route.r19.refused` (inherited engine): retained; the new workspace offers training-only continuous MI for a
  fixed candidate (pmm / norm), categorical refused.

## GUI surfaces

Sidebar page "Structured Model Discovery" (GUI_PAGES): roster axes, ML/REML, AIC/BIC, Run search; validation target,
procedure, K / repeats / seed / candidate, origins, crossed factors / scenario, standardize / factor-score / impute
inside parts; Transfer with confirmation dialog -> target builder page + sidebar switch; disabled controls with visible
ids (`v01.amd.auto_alter`, `v04.causal_claim`, `amd.validation.survey`, `v02.cv.leakage`); typed refusals rendered with
reason and alternative; stale completions dropped (isolation.bound); results added to the project.

## Fixtures and oracles

`tests/fixtures/v160/PF125_amd_group_time` (seed 125001; reference.R native lme4 / ordinal / mmrm refits on oracle
folds; addendum 1 = count roster at the declared PIRLS tolerance, disclosed), `PF126_amd_leakage` (seed 126001;
native mice ignore= evidence: pmm/norm isolated, polyreg leaks). `tests/v160_amd_oracle.py` = independent numpy
partition implementation. Red/green: `E:\sx_v160_work\amd\redgreen\V03_full_data_scaling_red.json`,
`V03_perturbation_green.json`.

## Tests run (final)

test_v160_amd_search.py 13 passed; test_v160_amd_validation.py 24 passed; test_v160_amd_leakage.py 7 passed;
test_v160_amd_gui.py 3 passed; test_v160_amd_teach.py 12 passed. Existing: test_v160_infra_hooks.py,
test_v160_infra2_gui_inventory.py, test_a6_gui.py (34 passed with the new page); test_v150_teach_library.py (all
passed incl. V15-PF14 native R checks of the new numbers); test_v150_pool_refusals.py, test_v151_routes.py (43 passed).
Pre-existing failures (not caused here; other workstreams' content): test_v160_ifix_registry.py::
test_INT_every_declared_refusal_id_is_a_roster_row (l06/l07/l08 ids; my extra ids below are also missing from the
roster), ::test_INT_every_new_kind_reaches_its_lesson (mixed_longitudinal); test_v160_ifix_teach.py 3 T06 tests
(long datasets / examples).

## Integrator items

1. Roster rows for extra ids: `v02.forecast.unsupported_engine`, `v02.validation.glmm.uncalibrated`,
   `v02.validation.clmm.uncalibrated`, `v02.validation.mmrm.uncalibrated`, `v03.preprocess.full_data_learned`.
2. Files outside my area: `teaching_library/render.py` (3-line branch in `routes_for_result` for the two new kinds),
   `teaching_library/data/glossary.json` (append), `data/manifest.json` (regenerated: rerun the tool at merge).
3. MI dependency (workstream I): V03 builds its own mice call with `ignore=` following the v1.5.1 engine's stream rule
   (engine.py has no ignore API). If I adds a training-only chain API, V03 should call it instead.
4. Owner decision: GLMM validation calibration failed only on the MCSE criterion (bias 0.0022 < delta 0.01); a future
   AGHQ variant or a re-declared band with an estimation-bias allowance would need a new predeclared calibration.
5. Kit / ATA: no inherited table or engine changed; propose PF125 cases (ranking, partitions, predictions) and PF126
   perturbation identity as kit checks; GUI inventory must list "Structured Model Discovery".

## Residual limitations

Unit-weighted metrics not reported (observation-weighted pool and per part only); no typed 0.12 records for the new
kinds; one-factor scores only; MI targets continuous only; no worked example; forecasts only for lme4 Gaussian
(GLMM refused, CLMM uncalibrated for forecast).
