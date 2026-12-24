# Workstream path (group C, v170/path) — notes

Branch `v170/path` from dev/v170 9d976a9d; worktree E:\sx7_path. Spec 02 section C; tracker rows C05–C08.

## Done
1. **Path analysis / latent SEM** (`sem/paths.py`). Recursive models with observed and latent predictors, endogenous
   constructs, covariates, covariances and multiple outcomes are fitted by the ordinary engine. Structure checks are
   appended to `model.STRUCTURE_CHECKS`, so they also guard builder and imported models:
   - cycles: the foundation's `sem.model.nonrecursive` (unchanged);
   - NEW `sem.paths.disturbance_on_path`: a `~~` between two variables on one directed path (`y ~ m` + `y ~~ m`, or
     `x ~~ y` with x -> m -> y). That is the strict sense of "non-recursive" and the path is in general not identified.
     Covariances between variables that are not on one directed path stay allowed (exogenous covariates, residuals of
     parallel mediators, residuals of indicators);
   - a latent interaction that bypasses the parser (a stored, imported or builder parameter named `A:B`, `A*B` or
     `A XWITH B` that involves a factor) raises `sem.model.latent_interaction`, the same deferral text as the parser.
     A product name with no factor in it is left to binding (variable lookup), so it is never mislabelled.
   - `roles(model)` is the auditable route definition (predictors, mediators, outcomes, endogenous constructs,
     measurement, covariances). Output block `path_summary` covers df, npar, saturation, the scale statement and two
     notes: the causal caveat (always) and the saturated caveat (df = 0, worded "cannot demonstrate theoretical
     validity"). Table "Path model".
2. **Mediation** (`sem/mediation.py`). `MediationSpec(x, mediators, y, serial, covariates, mediator_covariances,
   measurement)` and `build()` produce a model with fixed labels (`med_a<j>`, `med_b<j>`, `med_d<i>_<j>`, `med_c`).
   They also produce named defined effects: one per indirect path (`ind_1`, `ind_1_2`, ...), `ind_total`, `direct`
   and `total`. Serial = a chain in the listed order with every forward path. Output block `defined_effects` (any
   model with `:=`) gives each effect's kind, est, delta-method SE/CI/p, std_all and the scale statement. It
   re-evaluates the definition in Python from the fitted component parameters. The expression evaluator uses the
   model allowlist with R precedence. The check must agree with lavaan to 1e-10, relative when |value| > 1. For
   MediationSpec models the total is also checked against the reduced-form total [(I − B)⁻¹]_{y,x}. Table "Defined
   effects".
3. **Bootstrap** (`sem/bootstrap.py`). New options `bootstrap` (0 = off, else 20–20000) and `boot_ci` ("percentile"
   only). They are non-base fields, so old hashes are unchanged (tested). The route is validated only for ML +
   listwise + one group + no ordered indicators. MLR, WLSMV, FIML, multigroup and ordered are refused before R runs
   (`sem.bootstrap.unsupported_route`). Also refused: a bootstrap without a seed (`seed_required`), a bad count
   (`bad_count`) and a non-percentile interval (`bad_interval`).
   Block `bootstrap`:
   - RNG and resamples: Mersenne-Twister / Inversion / Rejection with `set.seed(seed)`. All n×B indices are drawn up
     front, so a failure never shifts a later resample.
   - Refits use the exact full-sample lavaan arguments with default starts, `se="none"` and `test="none"`.
   - Failures: error or non-convergence counts as failed. Failed resamples are listed with reason and message and are
     never redrawn. Inadmissible and warning counts among the retained resamples are reported.
   - Output: the bootstrap SE is the sd of the retained draws; the percentile limits use `quantile(type = 7)`. The
     retained draws are returned for audit.
   - The session's RNG kind and `.Random.seed` are restored afterwards (lesson A5-D01).
   - The R time limit is 300 s + 5 s per resample (`engine.RUN_TIMEOUTS`).
   - BCa is not offered. lavaan's only bias-corrected type ("bca.simple") lacks the acceleration constant.
   **Cancellation**: `bootstrap.fit(session, ds, model, cancel=event)` kills the worker process tree while the
   event is set (repeatedly, so a restarted worker is ended too). This is the pattern used by design.simulate and
   discovery. The result is CANCELLED with nothing recorded, and the worker restarts with a fresh data load on next
   use.
4. Shared-file edits (small, delimited with `v170/path` comments):
   - `model.py`: the two option fields.
   - `engine.py`: the `RUN_TIMEOUTS` hook and `timeout=` passed to `session.run`.
   - `estimators.py`: ML extra_args, see the decision below.
   - `__init__.py`: imports the three modules so they register.

## Decision for review (estimation settings; affects every ML fit, incl. group B)
- **Information variant pinned** as PLAN.md predeclares: `information="observed"`, `h1.information="structured"`,
  `observed.information="hessian"` (ML only; MLR left to group B).
- **Optimizer pinned to BFGS with `control = list(reltol = 1e-14)`**. With lavaan's default nlminb the C06 serial
  fit stops at |gradient| ≈ 7e-7. The estimates are then off the oracle by up to 3.2e-6, which exceeds the
  predeclared 1e-6 tolerance. A smaller nlminb rel.tol / x.tol only gives "not converged".
  - BFGS + reltol 1e-14 reaches |gradient| 8e-9, and the maximum estimate difference becomes 4.9e-9.
  - Disclosure: the probe also printed the oracle differences, so this was not chosen blind. The selection criterion
    was lavaan's own gradient. The tolerance was not changed.
  - Probe log: E:\sx_tmp\7path\optimizer_probe.log (script E:\sx_tmp\7path\p5.R).
  - Owner/reviewer: accept as an estimation setting, or record it as a PLAN.md deviation at merge. Group B may prefer
    a different, equivalent pin; resolve it once in `estimators.py` at merge.

## Tracker mapping
| Row | Test ids (tests/test_v170_path_*.py) | Reference | Tolerance | Result |
|---|---|---|---|---|
| C05 | models::test_C05_algebra_products_and_sums_exact | exact rationals (oracle c05) + app defined = a·b, c+a·b | 1e-10 | pass |
| C05 | models::test_C05_fitted_values_and_ml_se_vs_oracle (a, b, c, ind, tot, residual variances; SE = √(1/80), √(1/64); Sobel² = 41/8000; delta SE ind/tot) | oracle c05 `se_observed`, exact fractions | 1e-6 | pass |
| C05 | models::test_C05_saturated_caveat_scale_and_language; negative control ..._overidentified_model_has_no_saturation_caveat (df 1) | spec text | exact | pass |
| C05 | models::test_MED_verification_detects_a_wrong_defined_value (negative control, 1e-8 error flagged) | constructed | 1e-10 | pass |
| C06 | models::test_C06_latent_mediation_vs_oracle[parallel_lavaan_default / parallel_with_M1_M2_residual_cov / serial_lavaan_default]: all 29–30 covariance-structure parameters (est + SE), chisq, df, indirect / total / serial effects (est + delta SE), algebra, reduced-form total, latent roles | oracle c06 (`se_observed`, predeclared) | est/SE 1e-6; algebra 1e-10; chisq 1e-6 rel | pass |
| C06 | models::test_C06_negative_control_expected_information_variant_differs | oracle `se_expected` | > 100× tol | pass |
| C06/C05 | models::test_MED_parallel_and_serial_definitions, _bad_specs_are_refused, _expression_evaluation_and_kinds; test_PATH_* (roles, recursive accepted, non-recursive refused, slot kept, no R) | hand-written | exact | pass |
| C07 | bootstrap::test_C07_seed_replay_is_identical_and_counts_recorded (same seed bit-identical; other seed differs; per-draw a·b identity) | replay | exact / 1e-10 | pass |
| C07 | bootstrap::test_C07_recorded_script_replays_exactly_in_fresh_r | fresh `Rscript --vanilla` | bit-identical | pass |
| C07 | bootstrap::test_C07_percentile_limits_and_se_recomputed | NumPy linear quantile = R type 7, sd | 1e-12 | pass |
| C07 | bootstrap::test_C07_failed_resamples_are_counted_not_redrawn (n = 30, x = 0 in 28 rows, B = 60) | independent fresh-R recomputation of the resamples with var(x) = 0 | exact list | pass |
| C07 | bootstrap::test_C07_unsupported_routes_are_refused_before_r[8], _multigroup_and_ordered_bootstrap_refused, _option_fields_keep_old_model_hashes | refusal ids | exact | pass |
| C07 | bootstrap::test_C07_cancel_stops_r_work_and_records_nothing (B = 20000 cancelled after 6 s: returns < 30 s, process gone, slot not bound, next fit OK), _cancel_before_start_runs_nothing | process state | — | pass |
| C08 | models::test_C08_imported_latent_interaction_is_refused_and_source_preserved[A:B, A*B, A XWITH B, B : A] (model dict and project payload unchanged, project refused whole, engine INVALID without R, refused result carries the source params) | refusal id + text | exact | pass |
| C08 | models::test_C08_syntax_interaction_keeps_previous_model_and_text; negative control ..._product_name_without_factor_is_not_called_latent | — | exact | pass |
| C08 | models::test_C08_latent_mediation_and_group_comparison_remain_available (kept latent-mediation model fits and binds; two-group metric model on d04_groups: chisq vs oracle d04 beta_free) | oracle d04 | 1e-6 rel | pass |

Bootstrap intervals have no independent oracle value: they are "R-replay verified only". Their procedure is checked
by replay, by independent recomputation of the failures, and by NumPy recomputation of the limits.

## Tests run (targeted, Windows venv, R 4.6.2, lavaan 0.7-4)
- `t_path final`: test_v170_path_models.py (33) + test_v170_path_bootstrap.py (16) + inherited test_v170_sem_infra.py
  + test_v170_oracle.py: **163 passed**, 0 failed / skipped. Log: E:\sx_tmp\7path\final_tests.log.
- Red run: the new tests against the dev/v170 9d976a9d source (git archive, E:\sx_tmp\7path\red) fail at collection
  because the modules are missing (log E:\sx_tmp\7path\red_run.log). The optimizer red evidence is the probe log
  above.
- Inherited tests: no edits.

## Open items
- Identification beyond the structural checks is left to lavaan and group B's admissibility work: negative df,
  rank-deficient information. Only recursive structure is guaranteed here.
- Multigroup mediation: `defined_effects` works with per-group labels. The reduced-form check runs for single-group
  MediationSpec models only. Multigroup bootstrap is refused (not validated).
- Standardized defined effects are point estimates (std_all) without SEs. Inference is on the unstandardized scale.
- SEM_API.md is not updated (owned by infra). Integration should add these items:
  - the `paths` / `defined_effects` / `bootstrap` blocks;
  - `engine.RUN_TIMEOUTS`;
  - `bootstrap.fit(cancel=)`;
  - the new refusal ids `sem.paths.disturbance_on_path`, `sem.mediation.bad_spec` and `sem.bootstrap.*`.
- GUI (group A) should call `bootstrap.fit` with a cancel event for long runs. Results (group E) should show the
  block notes / caveats.

## Owner questions
1. Accept the ML optimizer pin (BFGS, reltol 1e-14) as an estimation setting, or record it as a PLAN deviation?
2. Is percentile-only (no BCa) acceptable for v1.7.0?
