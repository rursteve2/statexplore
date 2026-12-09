# Workstream D03: request decision 2, B2-STAT-D03 (multinomial convergence)

Branch `b3/d03`, base c87f3f9. Raw evidence is in the scratch folder `E:\sx_b3_work\d03\`. The paths below are relative to it.

## Item and status

**B2-STAT-D03 (provisional P2). Status: fixed pending verification.**

The defect: `nnet::multinom(maxit = 1000)` stops on nnet's relative-improvement rule (reltol 1e-8). The app then
reported a converged fit that was not the MLE. This happened when predictors had very different scales, and also when
one predictor sat far from zero (for example a year, or blood pressure).

The fix is multinomial fitting rule 2. Every multinomial fit now uses it:
- the ordinary fit;
- Model Comparison;
- Discovery rows and their reduced models;
- AMD validation training and bootstrap refits;
- the reproduction scripts.

Each fit is either at the maximum likelihood to within 1e-6 standard errors, or it is flagged with the stable
identifier `multinom.fit.not_at_mle` and never shown as converged. Historical results, Discovery rows and validation
records keep their original rule (rule 1) and still replay under it.

## Evidence: the four candidate rules against an independent MLE

**Reference.** `ref.py` (the same algorithm as `tests/b3_d03_ref.py`) is independent of the app:
- numpy Newton-Raphson on the exact log-likelihood;
- every design column centred and scaled;
- iterated until the Newton decrement is below 1e-13 (reached: at most 5e-14);
- coefficients and covariance then back-transformed.

It is not nnet, and it is not the app's code.

**Data.** n = 300, three categories, 20 seeds per cell. Two predictors with SDs √r and 1/√r, giving scale ratio r.
"Offset" means the first predictor's mean is 50 SDs from zero.

**Tolerance.** PF024 multinomial, atol 2e-6 + rtol 2e-4. It is unchanged.

**Raw files.** `sweep/sweep.json` (R estimates), `sweep/sweep_vs_ref.csv` (per fit) and `sweep/summary.txt`. Scripts:
`r/sweep.R`, `ref.py`.

**The four rules compared.**
- **M1** = rule 1, the Beta.2 fit.
- **M2** = nnet with a tighter control (reltol 1e-12, maxit 10000).
- **M3** = centre and scale the predictors, fit with nnet (reltol 1e-12), then back-transform.
- **M4** = rule 2, the one chosen.

The columns are scale ratios.

| Worst \|dB\|/SE (20 seeds) | 1 | 1e2 | 1e4 | 1e6 | 1e8 |
|---|---|---|---|---|---|
| M1 rule 1 (beta.2), centred | 3.2e-4 | 2.2e-3 | 0.47 | 0.49 | 5.9 (Hessian "singular": refused) |
| M1 rule 1, offset | 0.42 | 0.54 | 0.34 | 4.7 | 6.2 |
| M2 reltol 1e-12, maxit 10000, centred | 5.2e-5 | 4.5e-5 | 4.5e-2 | 1.9e-2 | 1.5 |
| M2, offset | 3.3e-3 | 3.5e-2 | 1.8e-2 | 0.69 | 3.9 (and nnet hits maxit) |
| M3 centre/scale + back-transform (nnet 1e-12) | 7.2e-6 | 7.2e-6 | 7.2e-6 | 7.2e-6 | 7.3e-6 |
| **M4 rule 2** | **6.6e-10** | **1.1e-10** | **1.5e-10** | **7.8e-11** | **1.8e-10** |

The same comparison by worst relative error, and by the number of fits outside the PF024 tolerance. Each cell is the
centred / offset value.

| Worst relative error, fits outside PF024 (of 20) | 1 | 1e2 | 1e4 | 1e6 | 1e8 |
|---|---|---|---|---|---|
| M1 | 3e-2 / 0.17; 6 / 20 | 0.13 / 0.21; 16 / 19 | 11 / 0.2; 20 / 20 | 133 / 1.0; 20 / 20 | 245 / 1.4; 20 / 20 |
| M2 | 1e-3 / 2e-3; 1 / 8 | 8e-5 / 1e-2; 0 / 17 | 0.52 / 2e-2; 20 / 19 | 1.4 / 0.28; 20 / 20 | 3.0 / 0.97; 20 / 20 |
| M3 | 8.7e-5 / 2e-6; 0 / 0 | same | same | same | same |
| **M4** | **1.9e-7 / 8e-10; 0 / 0** | **1.4e-10; 0 / 0** | **≤1.1e-10; 0 / 0** | **≤2e-10; 0 / 0** | **≤1.5e-10; 0 / 0** |

Other measurements:
- **Standard errors.** M4's relative SE error is ≤ 6e-11. M1 and M2 are up to 3e-2 and 3e-3. At ratio 1e8 every
  method's raw `solve(Hessian)` failed. Rule 2 inverts the equilibrated Hessian, so the ratio 1e8 rows have SEs (test
  rows ratio1e+08).
- **Time.** For 20 fits, M4 takes the same time as M1 (0.3 to 2.3 s). M2 takes up to 27 s at ratio 1e8.
- **Newton steps.** Rule 2 needed at most 6.
- **App-level runs.** The test node ids and the beta.2 red output are listed under Tests below. Through `run_analysis`,
  rule 2's worst |dB|/SE is between 8e-16 and 7e-11 over the ten configurations (pytest -s output). On beta.2 the same
  tests fail:
  - every configuration is outside PF024, including ratio 1 with seed 8, at 1.2e-5 against a 6.6e-6 tolerance;
  - ratio 1e6 crashed in `interpret.brief` (RRR overflow);
  - ratio 1e8 was refused as "information matrix is singular".

Further configurations (`edge_out.txt`, `r/edge.R`, and the tests):

| Configuration | Beta.2 (rule 1) | Rule 2 |
|---|---|---|
| K = 4, x (mean 5e4, SD 1e3) × 3-level factor, reference = last category | deviance 1016.790: 0.87 above the maximum | 1015.918, the maximum; every row within 1e-6 SE (test k4) |
| Beta.2 fixture search: `cost + rate + z` vs nested `cost + rate` | logLik -254.659 < -254.510 (a larger model fits worse) | full ≥ nested; every row = reference (Discovery test) |
| PF024 SX001 `Group ~ Stress + age10` (canonical) | within PF024 (4.8e-7 SE) | within PF024, unchanged tolerance; within 1e-6 SE of the reference |
| SX001 `Group ~ Stress + Age` (raw age) | 3.3e-6 SE from the MLE | ≤ 1e-6 SE |
| The Beta.2 xfail (cost SD 100, rate SD 0.01) | 6 of 6 outside PF024 (`red_beta2.out`) | 6 of 6 within, against both the independent reference and fresh-R nnet with reltol 1e-14 |
| Complete separation (Beta.2 control) | warning "possible separation" | the same warning; Newton runs to the supremum, so the SEs are huge (≈1e9) |
| Aliased predictor (x2 = 2·x1) | refused: singular information | refused: singular information (unchanged) |
| Newton stage disabled (diagnostic control) | n/a | flagged `[multinom.fit.not_at_mle]`, converged = FALSE in the table, the typed record and the stored diagnostics; status warning |

## Chosen design: multinomial fitting rule 2

The code is in `analysis/multinom_rule.py`. That module is the single source of the R text.

1. `nnet::multinom` runs with the rule-1 control. Its estimate is only the starting point.
2. Newton-Raphson runs on the exact baseline-category-logit log-likelihood:
   - the log-likelihood is concave and Newton's method is affine-invariant, so predictor scales and offsets do not
     matter;
   - each step is solved on the equilibrated information matrix by eigen-decomposition (aliased directions stay where
     nnet put them);
   - step halving never accepts a downhill step beyond the rounding of logLik;
   - at most 50 steps.
3. Stationarity check. The Newton decrement is λ = √(gᵀI⁻¹g). The fit counts as converged only when λ ≤ 1e-6.
   Otherwise:
   - nnet's estimate is kept;
   - `convergence` is set to 1;
   - a check message carries `[multinom.fit.not_at_mle]` and the reason.
4. The returned object is a genuine `nnet::multinom` fit of the original formula at the final coefficients
   (`Wts =` polished weights, `maxit = 0`). So predictions, the Hessian, deviance, AIC and edf are nnet's own. Downstream
   code is unchanged: the typed adapter, the prediction basis and the probability table.
5. Covariance = the inverse of the equilibrated Hessian (`sx_mn_vcov`). A genuinely singular Hessian is still refused.
6. Ordinary Type II term tests (`sx_mn_type2`) use car::Anova's definition: the term against the model without it and
   its higher-order relatives, on the fitted design columns. Every reduced model is fitted by rule 2. The reason:
   car's own reduced refits call `nnet::multinom` with nnet's defaults (maxit 100) and no convergence check. The table
   name and columns are unchanged; the note text now states the rule.
7. Diagnostics are stored with the result in `values["supplement"]["multinom_fit" / "multinom_null_fit"]`: rule,
   nnet_code, newton_iter, decrement, max_step_se, converged and reason. No table shape changed.

### Threshold derivation (λ ≤ 1e-6)

- **What λ bounds.** By Cauchy-Schwarz in the I-metric, to first order |cᵀ(B − B̂)| ≤ λ·SE(cᵀB) for every coefficient,
  contrast and linear predictor. Also logLik(B̂) − logLik(B) = λ²/2. So λ ≤ 1e-6 means every reported estimate is
  within 1e-6 standard errors of the maximum, and the logLik gap is 5e-13. That is invisible in every displayed
  statistic, and it is 1 to 3 orders below the PF024 tolerance in SE units for these fits.
- **Margin above.** Rule 2 reaches λ ≤ 9.4e-10 in every swept fit (its stop is 1e-9), so there is a margin of 1000.
  Floating-point λ floors are about 1e-13 to 1e-15 and do not depend on scale, because both the gradient and the SE
  scale with the column.
- **Margin below.** The fits the rule must reject sit far above the threshold. Beta.2's estimates have λ from 5.7e-4
  (ratio 1, centred) up to 8.7 (sweep column M1_dec). So the threshold separates "at the maximum" from "stopped early"
  with orders of magnitude on both sides.

**Separation** (no finite MLE). λ can still fall below the threshold while the coefficients diverge, because the
likelihood is flat. Such fits keep the approved CON-C42 behaviour: the "possible separation" warning (SE > 50), status
warning. The registry text says converged means stationary at the maximum. An open observation about this is listed
below.

### Rejected alternatives

- **A. Keep the settings and disclose.** Rejected: the owner asked for a correction. A disclosure leaves wrong numbers
  labelled converged.
- **B. Tighter reltol (1e-12) and/or maxit 10000 alone (M2).** Measured first, as instructed:
  - it is still 0.02 to 3.9 SE off from ratio 1e4, and with any offset predictor;
  - it fails PF024 in 17 to 20 of 20 fits;
  - it is up to 13× slower;
  - nnet hits maxit at 1e8.

  No reltol setting makes a BFGS stop a stationarity guarantee.
- **C. Centre/scale + back-transform (M3).** It is scale-invariant, but nnet's stop still leaves about 7e-6 SE. It also
  needs a design-level back-transform for every path: interactions, factors, the stored prediction basis, car's refits
  and generated code. It does not give an nnet object of the user's formula.

  Rule 2 obtains the benefit of C (affine invariance) through Newton's method, with no transformation of the user's
  design. It also adds the convergence proof C lacks.

## Paths changed

| Path | Change |
|---|---|
| Ordinary `multinom_reg` (`analysis/builders.py`) | `sx_multinom` for the model and the null model; flag messages; `sx_mn_vcov`; own Type II term tests; diagnostics in values |
| Model Comparison (`analysis/comparison.py`, was `:65`) | `sx_multinom` for every model; per-model flag in checks; `converged` = rule 2 |
| Discovery (`discovery/rcode.py`) | `sx_fit_model`: rule 2, or rule 1 when `sx_disc_mn_rule == 1L`; `sx_fit_stats` conv flag; `setup_script(fit_rules=)` and `candidate_script(fit_rules=)` regenerate history under its own rule; the GUI passes the run's recorded rules (`gui/pages/discovery.py`) |
| Displayed Discovery example (`rcode.py`, was `:872`) | It states it is didactic. It now relevels to the search's reference category, uses `maxit = 1000` (nnet's default is 100), and says that exact estimates come from the complete script (rule 2) |
| AMD validation, bootstrap / CV refits (`discovery/validate.py`) | Through `setup_script`: rule 2, recorded in each new record's stored `reproduce_script`. The fixed-candidate `refit_note` compares rules per family |
| Fit-rule versioning (`discovery/engine.py`) | `FIT_RULES = 5`; `FAMILY_RULE_CHANGES = {5: {"multinomial"}}`; `family_rules()`; `_engine_id(engine, family)`. Used by `compatibility`, `cache_from` and `execute`. Gaussian / binomial / … rows of rules 4 stay continuable and reusable; multinomial rules-4 rows are history |
| Audit (`export/audit.py`) | `historical_old_rules` per family |
| Registry (`core/registry.py`) | C42 `engine` text and one added limitation. Both are typed-record metadata (`_METADATA`), so stored records still verify |
| `analysis/interpret.py` | A pre-existing crash: a non-finite RRR (exp overflow at tiny predictor scales) raised TypeError in `brief()`, so the result was lost. It is reproduced on beta.2 at ratio 1e6 (`red_beta2.out`). Now it says "exp(B) (not representable)" |

## Historical identity

- **Ordinary and Model Comparison results** store the exact script they ran, so earlier results reproduce under rule 1.
  Typed records verify from the stored tables. Only metadata text in the registry changed.
- **Discovery.**
  - Rows record `fit_rules`: 4 = multinomial rule 1, 5 = rule 2.
  - A rules-4 multinomial search is refused for continuation. The reason names the multinomial fitting rule.
  - Its rows never enter a new search's cache.
  - The audit flags it as historical.
  - Its regenerated "Complete reproducible script" uses rule 1 (`sx_disc_mn_rule <- 1L`, `fit-rules-4`) and reproduces
    the stored row in fresh R.
  - Under rule 2 the same script fails its `stopifnot` on logLik for the ill-scaled row. That failure is the control:
    it shows the rule change matters and is never silently applied to history.
- **Validation records** store their scripts. The beta.2 record in the fixture exports and replays with its stored
  rule-1 script, with zero FAIL, and is not rewritten.
- **Fixture.** `tests/fixtures/b3_d03/beta2_multinomial_ill_scaled.sxp` was made by the unmodified beta.2 code (8f8621a)
  with `make_fixture.py`. It has a README, a sha256 pin and a privacy scan.
- **Pins that move.**
  - `tests/test_v134.py`: `FIT_RULES_R == FIT_RULES == 4` became `5`. This is versioned, and the same test now also
    asserts that a gaussian rules-4 row is still reused.
  - No PF024 value or tolerance changed.
  - No acceptance-kit or ATA pin changed. There is no ATA case for C42, and grep finds no `fit_rules` pin in the kit or
    qa.
  - Kit `A7.amd.multinomial_metrics` compares app probabilities against fresh `nnet::multinom(reltol 1e-14)` on
    well-scaled data, abs 1e-4. Rule 2 moves the app toward the MLE, that is, toward the oracle (see the regression runs
    below).

## Tests

New in `tests/test_b3_d03.py` (22 tests) and `tests/b3_d03_ref.py` (the reference):
- `test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios[ratio{1,100,10000,1e+06,1e+08}-{centred,offset50sd}]`.
  Checks: coefficients (PF024 tolerance and ≤ 1e-6 SE), SE, Wald CI, deviance / logLik / AIC, the LR vs null,
  McFadden, Type II LR, the probability table, converged, and the stored diagnostics.
- `test_b2_stat_d03_orientation_reference_factor_interaction_k4`
- `test_b2_stat_d03_pf024_sx001_within_unchanged_tolerance_and_at_the_mle`
- `test_b2_stat_d03_not_at_the_maximum_is_flagged_never_converged`
- `test_b2_stat_d03_separation_and_singular_information`
- `test_b2_stat_d03_model_comparison_fits_are_the_mle`
- `test_b2_stat_d03_discovery_rows_tests_and_selection_are_the_mle`
- `test_b2_stat_d03_fit_rules_are_family_scoped`
- `test_b2_stat_d03_historical_search_stays_history_and_is_not_reused`
- `test_b2_stat_d03_historical_candidate_script_replays_under_its_original_rule`
- `test_b2_stat_d03_historical_validation_record_replays_with_its_own_script`
- `test_b2_stat_d03_new_validation_refits_use_rule_2`
- `test_b2_stat_d03_generated_r_parses_and_educational_code_states_the_rule`. It also runs R `parse()` on the builder,
  comparison and setup scripts for rule 1 and rule 2.

Converted strict xfail: `tests/test_b2_stat_multinom.py::test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle`.
The node id is kept. It is now a normal passing test against the independent reference and against the fresh-R tight
nnet fit.

**Green:** `tests/test_b2_stat_multinom.py` and `tests/test_b3_d03.py` give 26 passed.

**Red on beta.2.** Run with `t_red.bat`, `PYTHONPATH=E:\sx_b2_bld\src`; output in `red_beta2.out`: 22 failed, 4
passed.
- Numerical failures: every scale-ratio case, k4, PF024 raw Age, comparison and Discovery (beta.2's 4 Discovery rows
  fail at 5.7e-4), and the converted xfail (6 of 6).
- API-absence failures, as expected: fit rules, candidate-script rules, the setup rule, and the flag control.
- The historical validation replay failed in the red copy only for an environment reason: there was no `r/library`
  next to the copied tests. That test is green on this branch.

**Regression runs** of existing files: see the section below.

## Regression runs (existing files covering the touched modules)

Command: `cmd.exe /c 'E:\sx_b3_work\t_d03.bat r_<file> tests\<file>.py'`, one file at a time. Raw output is in
`reg/*.out`.

```
test_v134: 35 passed, 10 warnings in 188.75s (0:03:08)
test_v131: 28 passed in 109.92s (0:01:49)
test_w1_02_stats: 50 passed in 15.88s
test_w1_01_contracts: 53 passed, 6 skipped in 4.22s
test_w1_08_compare: 8 passed in 8.13s
test_discovery_families: 8 passed in 19.06s
test_b2_val: 27 passed in 76.31s (0:01:16)
test_a7_valid: 50 passed, 3 warnings in 47.12s
test_v135: 210 passed in 112.09s (0:01:52)
test_v136: 64 passed, 2 warnings in 164.67s (0:02:44)
test_v140a1: 60 passed, 1 warning in 107.42s (0:01:47)
test_a4_predictor_order: 12 passed in 1.02s
test_a7_pred: 10 passed in 24.87s
test_pb_val: 23 passed, 5 warnings in 56.75s
test_b2_fix: 39 passed in 32.14s
test_b2_hist: 80 passed in 9.64s
test_alpha3_audit11: 15 passed in 24.19s
test_alpha3_audit14: 19 passed in 12.03s
test_alpha3_audit10: 19 passed in 4.82s
test_discovery: 27 passed in 22.69s
test_v12_discovery: 28 passed in 14.55s
test_v13: 30 passed, 5 warnings in 42.41s
test_w1_registry: 10 passed in 1.97s
test_w1_02_typed_more: 8 passed in 4.96s
test_a6_val: 62 passed in 25.77s
test_pb_d10: 1 failed, 8 passed in 29.53s
test_b2_iso_coding: 13 passed in 10.86s
test_mixed_families: 12 passed in 20.03s
test_v134_gui: 10 passed in 25.73s
test_a5_teach: 82 passed in 26.25s
test_pb_d10 (after its oracle fix): 9 passed
test_a7_acceptance: 9 passed (includes the A7 case run on this tree, A7.amd.multinomial_metrics)
test_b2_stat_multinom + test_b3_d03: 26 passed
```

`test_pb_d10::test_req_10_class_probabilities_standardized_contrasts_and_slopes_match_refits_with_joint_covariance`
failed once: one probability was 1.7e-6 from its oracle, against abs 1e-7 + rel 1e-5. That oracle was itself a
rule-1 fit (`nnet::multinom(maxit = 1000)` with the default reltol), which is not the MLE.

The oracle was changed to an MLE-grade fit (`maxit = 5000, reltol = 1e-14`), the same control as the Beta.2 tight
reference. The tolerances are unchanged, and the test passes. The app's value moved toward the maximum, not away from
the oracle's intent.

This is the only pre-existing test whose oracle changed. It is listed here as required: nothing was silently repinned.

## Functions touched outside the obvious area (merge risk)

- `discovery/engine.py`: `FIT_RULES`, new `FAMILY_RULE_CHANGES` and `family_rules`, `_engine_id(…, family)`,
  `DiscoveryRun.compatibility` (reason text), `cache_from`, and `execute` (two `_engine_id` calls).
- `discovery/validate.py`: the fixed-candidate provenance `refit_note`.
- `export/audit.py`: `historical_old_rules`.
- `discovery/rcode.py`: the tail of `DISCOVERY_HELPERS` (now + `MULTINOM_R_HELPERS` for every family's setup, plus a
  default `sx_disc_mn_rule`), `setup_script` and `candidate_script` signatures, and `educational_script`.
- `gui/pages/discovery.py`: the candidate-script `build()`.
- `analysis/interpret.py`: the RRR branch of `brief`.
- `core/registry.py`: C42 engine and limitations text (metadata).
- `tests/test_v134.py`: the FIT_RULES pin.
- `tests/test_pb_d10.py`: its multinomial oracle control, now an MLE-grade fit (see Regression runs).

Typed-record layout: unchanged. There is no `TYPED_SCHEMA` bump and no adapter change. The new values live in
`values["supplement"]`.

## Suggested frozen-portable kit checks (the integrator writes them)

1. **D03.ill_scaled_mle.** `multinom_reg` on synthetic cost (mean 5000, SD 100) + rate (SD 0.01), n = 300.
   - Each coefficient within PF024 atol 2e-6 + rtol 2e-4 and within 1e-6 SE of an oracle-R fit on centred and scaled
     predictors (nnet reltol 1e-14 then a Newton polish, or a hand-coded Newton in R), back-transformed.
   - `converged = TRUE`.
   - `values.supplement.multinom_fit.decrement ≤ 1e-6`.
2. **D03.ratio_1e8.** The same at scale ratio 1e8: not refused, SEs finite and within rel 1e-6 of the oracle.
3. **D03.flag_identifier.** A frozen-portable version of the flag control needs a non-maximal fit. Without monkeypatching
   the frozen build, check instead that the R text of the build contains `multinom.fit.not_at_mle` and `sx_mn_tol <-
   1e-6`, and that the C42 registry limitations mention the identifier.
4. **D03.history.** Open `beta2_multinomial_ill_scaled.sxp`:
   - search compatibility names "fit rules 4" and the multinomial fitting rule;
   - the candidate script with the recorded rules reproduces row `cost + rate` in fresh R;
   - the validation export replays with zero FAIL.
5. **D03.family_scope.** A gaussian search recorded under fit rules 4 stays continuable under rules 5.
6. **D03.type2.** K = 4 with x × factor: Type II LR of `x`, `g` and `x:g` equal to oracle deviance differences
   (relatives excluded) within 1e-6.

## Open observations (not changed; report for the owner)

- **The separation heuristic is scale-dependent.** It is the existing builder check `any(SE > 50)`. A legitimate fit
  whose predictor has a tiny SD (ratio ≥ 1e6, where the coefficient SE is > 50 per unit) gets the "possible
  separation" warning. Making it per-SD would change inherited warnings, so it is left as is (corrective scope).
- **"converged" under complete separation.** Newton reaches the likelihood's supremum, so λ ≤ 1e-6 and converged =
  TRUE, together with the separation warning. This is the same semantics as glm's "converged" with fitted 0/1. An
  explicit separation detector for multinomial (an LP, as detectseparation does for binomial) would be an addition.
  Owner decision if wanted.
- **Model Comparison cross-check against old Discovery rows.** Comparison refits of a historical rules-4 ill-scaled
  Discovery candidate will differ from the stored logLik by more than 0.01. They are then reported as "numerical
  results differ … different optimum", which is truthful.
