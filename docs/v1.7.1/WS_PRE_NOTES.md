# Workstream pre (group A): AUD170-001 and AUD170-002

## Confirmed on the unfixed build, with the bundled R (lavaan 0.7-4)

**AUD170-001.** a1 absent in all 600 rows of group B, FIML: the preflight page was clean and the Fit button available.
The fit never returned a wrong result: lavaan stops with `subscript out of bounds`, so the user got an opaque engine
failure after a clean preflight. It stops in the same way for a pair of items that is never observed together, although
such a model can be perfectly identified. Cause in lavaan: the crash is in the estimation of the SATURATED model
(`lav_mvn_mi_h1_est_moments_chol`), not of the user's model. A single observed value was blocked (zero variance).

**AUD170-002.** 1e200: overflow in `np.cov`, `LinAlgError` out of the page. 1e-200: underflow, "not positive definite".
Further, not reported by the owner but found here:

- The units break the real fits long before the diagnostic breaks. lavaan's observed information is differentiated
  numerically with absolute steps. Largest relative error of a z statistic against the exactly rescaled fit (ML
  listwise, FIML, MLR, CFA and path models; one variable rescaled), while the result was usually shown as interpretable:

| SD of the variable | 1e-4 to 2e-3 | 3e-3 | 5e-3 | 1e-2 to 1e3 | 1e4 | 2e4 | 3e4 to 5e4 | 1e5 |
|---|---|---|---|---|---|---|---|---|
| largest error of z | 7 % to more than 100 % | 2 % | 0.03 % | < 0.005 % | 0.11 % | 2 % | 3 to 6 % | 3 % to 50 %, or not interpretable |

  Estimates and chi-square stay right over most of that range; the STANDARD ERRORS and p values do not. From 3e5 (marker
  item) lavaan converges to a wrong solution that the application reported as "not identified". Predictors that are
  only exogenous (fixed.x) are unaffected from 1e-4 to 1e5.
- 1e-5 and 1e-6: `ZeroDivisionError` escaped from `engine.fit` (measurement-quality block).

## Change

- `analysis/sem/coverage.py` (new): identification under the observed moments. Per group, the FIML likelihood depends on
  the model only through the means of the items observed there and the covariances of the pairs observed together. The
  rank of the Jacobian of exactly these moments, compared with the rank under complete data, names the free parameters
  that lose their identification. It uses lavaan's parameter defaults, equality constraints, labels, fixed values and
  `==` constraints.
- `preflight.py`: observed values per group and item, least covered and unobserved pairs, block or warning by
  identification, low coverage (< 10 %, lavaan's level), absent item named under listwise too, duplicates inside one
  group or missing on different rows. Matrix diagnostics on rescaled copies, involved variables named. Unit check.
- Units, three levels. SD outside 0.00005 to 200,000: refused by name (lavaan stops, does not converge or converges to a
  wrong solution). Outcome or indicator with an SD outside 0.005 to 10,000: fitted, but standard errors, intervals and p
  values are withheld through the existing `sem.cfa.se_unreliable` rule, so the result is "not interpretable". SD below
  0.01 or above 1,000, or a ratio of 1,000 or more: caution only. The data are never rescaled.
- `engine.py`, `fit_blocks.py`, `quality.py`: a model with a gap that is identified is estimated without the saturated
  model (`h1 = FALSE, baseline = FALSE, test = "none", start = "simple"`; same likelihood, estimator and information). It
  has estimates, SEs, log-likelihood, AIC, BIC and the admissibility checks, but no chi-square, fit index, residuals,
  modification indices or item-statistics quality measures, and says why. lavaan would count the moments without data in
  its df. Results that have no gap run the same lavaan call as before.
- `cfa.py`, `report.py`, `preflight_panel.py`, `invariance.py`, `nested.py`: coverage in the page, messages, contract,
  "Item coverage" table, narrative, publication export and as comments in the recorded script (only when values are
  missing). The "not interpretable" explanation names the units first when they are extreme.
- `binding.py`: no overflow warning in the sequential-ID check.

## Decision table (item absent in group B)

| Model | lost in B | outcome |
|---|---|---|
| unconstrained, a1 (marker) | a1 intercept and residual variance; a2, a3 loadings; variance of A; covariance A, B | refused |
| unconstrained, a2 | loading, intercept, residual variance of a2 | refused |
| loadings equal | intercept, residual variance | refused |
| loadings + intercepts equal | residual variance | refused |
| + residuals equal | none | estimated, warning, no fit test |
| + residuals equal, one of the three released | the released one | refused |
| pair never observed together, no parameter needs it | none | estimated, warning, no fit test |
| pair never observed together, their residual covariance free | that covariance | refused |

In the identified case the item's parameters in B are assumptions carried over from A; the warning says so.
MLR, bootstrap, invariance sequences and nested comparisons need the saturated model and are refused for such data
(`sem.data.no_saturated_model`). For MLR this is a lavaan limit: its robust standard errors call the same failing code.

## New ids (all in `refusals.py`; for the registers)

Block: `sem.data.item_not_observed`, `sem.data.pair_not_observed`, `sem.data.no_saturated_model`,
`sem.data.scale_unsupported`. Warning: `sem.data.item_not_observed_constrained`, `sem.data.pair_not_observed_identified`,
`sem.data.low_item_coverage`, `sem.data.scale_se_unreliable`, `sem.data.scale_caution`.

Stored preflight: new `item_coverage`, `pair_coverage`, `identification`, `scales`. `covariance[].min_eigenvalue` and
`max_eigenvalue` (raw units, could overflow) are replaced by `min_correlation_eigenvalue` and
`max_correlation_eigenvalue`. Older results without these fields are read as before.

## Tests

Raw logs: private work folder `ev/pre/`. New tests against the unfixed source: 108 failed, 15 passed (the passing ones are
controls). With the change: all 123 pass, and the owner's unmodified `test_preflight_171.py` passes 7 of 7 (before: 4).

- `tests/test_v171_pre_preflight.py` (no R): the owner's seven cases with ids, variables and groups; identification of
  each constraint pattern, checked against the information rank of the independent engine `tools/oracle170/semcore.py`;
  filters, holdout, ordered items, duplicates in one group, singularity in any units, limits of the number range.
- `tests/test_v171_pre_fits.py` (bundled R): the parameter table equals lavaan's for 12 models; the overlap control and
  the identified gaps equal the independent FIML engine (estimates and SEs 1e-6, log-likelihood 1e-6 relative); fresh-R
  replay, publication export, refusals without an R run, units.
- `tests/test_v171_pre_gui.py`: page, refused fit, nothing stale, recovery with a good dataset.

Inherited SEM tests (sem_infra, cfa, meas, path, integ, gui, res, register files): no inherited test was edited. All pass
except three that compare the generated registers with the declared ids, until group D adds the new ids:
`test_INTEG_R_roster_is_the_generator_output`, `test_INTEG_R_every_declared_refusal_id_is_a_row_and_conditionals_name_one`,
`test_REC170_capability_register_is_generated_from_the_live_code`. A first version refused every SD outside 0.005 to
10,000 and broke two inherited tests (FX2 F-14, F-16); the three-level rule above replaced it. The full suite, the packaged
build and a visible Windows display were not run here.

## Severity

- AUD170-001: P2 kept. A clean summary preceded an engine failure; no incorrect fitted result was found.
- AUD170-002: P3 fits the renderer finding as reported. The standard errors found beside it are a larger matter: before
  this change a variable with an SD of about 0.001, or from about 20,000, gave wrong standard errors marked
  interpretable. Proposed P2 for that part; v1.7.0 is affected.

## Owner questions

1. An outcome or indicator with an SD above 10,000 (income in currency units) is now shown as "not interpretable" with
   its standard errors withheld and the advice to use thousands. v1.7.0 showed standard errors 2 to 6 % off at an SD of
   20,000 to 50,000. Accept?
2. Severity of the standard-error finding, and whether v1.7.0 needs a notice.
3. Identified gaps are estimated without any fit test. Accept, or refuse them as well?

## Open

- Inside the supported range several columns can still combine badly (for example SDs 100 and 0.01, or every column from
  about 5,000). These fits end as not interpretable; the units are named as a possible cause, the fit is not refused.
- A linear combination of items under FIML stays a warning (as in v1.7.0); the real fit does not converge and is reported
  as not interpretable.

# Correction round (independent review of b3f86edc, F1 to F7)

The text above is kept as written. These statements in it are WRONG or replaced:

- "Estimates and chi-square stay right over most of that range" and the table's "< 0.005 %" for 1e-2 to 1e3: false. They came
  from one rescaled NON-marker item in one dataset. With a marker item the estimates and the chi-square themselves were
  wrong inside that range, and shown as interpretable (F1).
- "from 1e-4 to 1e5 exogenous predictors are unaffected": true for the standard errors only. CFI and TLI of path models were
  wrong (below).
- The three unit levels, `sem.data.scale_se_unreliable` and `sem.data.scale_caution`: removed. "Results that have no gap run
  the same lavaan call as before": no longer true, the numerical method changed for every ML / MLR fit.
- "same likelihood" for a gap in a path model: false. It was fitted with fixed.x = FALSE (F4). Corrected.

## Root cause

lavaan 0.7-4 has absolute constants that assume variables of about unit scale and mean 0. Places on the application's route,
what they did in v1.7.0, and the correction: `PRE_NUMERICS_PROTOCOL.md` (method and three extensions, each committed before
the comparison it governs). Confirmed on v1.7.0's own call:

| Fault in v1.7.0 | Example | Shown as |
|---|---|---|
| wrong estimates and chi-square | a1 x 700, listwise: chi-square 458.52 instead of 21.45 | interpretable |
| wrong standard errors | SD 0.001: up to 100 %; SD 20,000 to 50,000: 2 to 9 % | interpretable |
| wrong CFI / TLI | path model, a predictor with an SD of 1,000: CFI 0.983 instead of 0.981, TLI 0.914 instead of 0.905; 8,000: CFI 0.998, TLI 0.990. FIML with a mean of 500,000 SD: baseline chi-square 13,456 instead of 2,081, CFI 1.000 instead of 0.997 | no message |
| wrong FIML chi-square | SD 0.001: 21.26 instead of 21.45 | interpretable |
| residual z values | one item with an SD of 0.02, or all with 0.1: off by up to 1.4 | no message |
| modification indices | one item with an SD of 1,000: 12 of 42 rows missing | no message |

## Method (OWN-171-14)

Convention unchanged: observed information, Hessian. `optim.parscale = "standardized"`; Hessian step proportional to each
parameter's own unit; the other constants removed in the same way. The data are never rescaled.
The recorded script defines the functions in full (`analysis/sem/numerics.py`) and puts them in place of lavaan's only while
the script's model code runs (`sx_numerics({ ... })`); lavaan is restored on exit, also after an error (tested), and the
script stops with another lavaan version. A calculation of our own beside lavaan was considered and rejected: the Hessian is
used inside lavaan by the consumers below, which would have kept the old one.

| Consumer of the Hessian or the solution | Evidence |
|---|---|
| estimates, SE, CI, z, p (ML, MLR sandwich) | grid; `test_PRE_solution_does_not_depend_on_units` |
| standard, scaled and baseline chi-square, CFI, TLI, RMSEA, SRMR | same |
| admissibility: information and covariance checks | same (strict MLR was falsely "not identified" before) |
| modification indices, residual correlations and z values, standardized solution with SEs | `test_PRE_every_block_of_the_result_is_free_of_units` |
| defined effects | `test_PRE_paths_defined_effects_and_latent_paths_in_any_units` |
| invariance steps and their difference tests, nested comparison | `test_PRE_invariance_and_nested_tests_in_any_units` |
| bootstrap draws | same optimizer settings; each draw is verified with the full-sample Hessian; inherited bootstrap tests |
| identified gaps (no saturated model) | oracle comparison; ordinary least squares for the path model |
| educational code view | plain lavaan call: offered for SD 0.01 to 1,000 only, otherwise the exact script with the reason |

lavaan's GFI still varies with units (up to 0.005); the application does not show it.

## Per-fit verification

Every ML, MLR and WLSMV fit reports its distance to the maximum in standard errors (limit 0.001). Beyond it the whole result is
not interpretable, with that reason and no statement about identification. The independence model is verified too. Plain
v1.7.0 calls with a1 x 300 and x 700 report "converged" and fail this check (tested).

## Other findings

- F4: predictors stay fixed; parameter count, estimates and conditional log-likelihood equal ordinary least squares.
- F5: `sem.data.low_pair_coverage`. F7: `sem.data.few_rows_for_items`.
- F6: `sem.data.possible_linear_dependence` when no complete row exists and the pairwise correlations are nearly singular
  (below 0.05). It is a warning: without a row that holds all items the dependence cannot be proven. The real fits of three
  such data sets did not converge or had negative variances, and all were reported as not interpretable.
- lavaan's NOTE about rescaling concerned only the independence model. That refit is not needed any more and is switched
  off, so the NOTE does not occur. It was not the cause of the wrong CFI (a ridge on the predictors' covariance was).

## Ids for the registers (replaces the earlier list)

Added: `sem.data.low_pair_coverage`, `sem.data.few_rows_for_items`, `sem.data.possible_linear_dependence`. Removed before any
release: `sem.data.scale_se_unreliable`, `sem.data.scale_caution`. Unchanged: the other seven.

## Decisions (all PROPOSED)

- OWN-171-14: numerical method of ML / MLR fits, relative to DEV-170-01. Ordinary data change by less than 1e-6.
- OWN-171-15: identified gaps are fitted without a fit test.
- OWN-171-16: notice for the published v1.7.0 (table under "Root cause").

## Qualification grid (protocol; raw CSV, summary and helper text in the private evidence)

7,968 fits: three data sets, eight models, ML and MLR, listwise and FIML, five sets of rescaled variables. Reference: the same
model in the original units, transformed exactly; ordinary-unit fits equal the independent engine within 1e-6 (inherited
tests and `test_PRE_overlap_control_matches_the_independent_fiml`, also with a1 x 0.001, 700 and 1e6).

| SD factor | fits | accepted | not converged (reported) | verified but wrong | worst estimate (SE) | worst SE (relative) | worst chi-square (relative) |
|---|---|---|---|---|---|---|---|
| 1e-5 | 468 | 468 | 0 | 0 | 4.0e-6 | 1.1e-6 | 3.6e-8 |
| 1e-4 to 1e6 (13 values) | 6,084 | 6,084 | 0 | 0 | 4.7e-6 | 1.4e-6 | 4.6e-8 |
| 1e7 | 468 | 464 | 4 | 0 | 4.2e-6 | 8.6e-7 | 4.8e-8 |
| 1e8 | 468 | 328 | 128 | 12 | outside the limits | | |

Means: 1e6 SD is accepted in every model without an observed predictor. Path models lose accuracy with the square of a
predictor's mean (accepted to 1e4). All 25 results that are verified but wrong lie outside the limits the preflight enforces: SD
1e-4 to 1e7; mean up to 1e6 SD, for an observed predictor 2,000 SD. The verification alone is therefore not a substitute
for these limits.

Six earlier attempts of the grid were stopped and are kept with their reasons. Each found a fault that the committed tests or the
per-fit check did not see: a failing FIML baseline model, wrong CFI of path models (two attempts; my first explanation was
wrong), scaling by starting values, a second local maximum at small units, and lost digits in MLR.

Red and green: the correction round's tests on the reviewed commit b3f86edc: 65 failed, 125 passed. With the change all pass.
Time per fit on a 36-item, two-group model: 5 to 12 % more.

# After the merge of v171/num

- Both conflicts (`cfa.py`, `report.py`) keep both sides.
- ML / MLR models with an inequality or a nonlinear equality use nlminb (NUM R3-1). They get the standardized parameters, the
  Hessian and the solution check too. The check decides itself which inequalities are active: lavaan lists an inequality on
  its bound as inactive when the model also has an equality. On an active bound the part of the gradient that pushes into the
  bound is not counted; a gradient that points away from the bound is. That such a solution is not interpretable remains
  `num`'s rule. Tested for six kinds of constraints, ML and MLR, with units changed by 700 and 0.001.
- Known limit: nlminb still scales by the starting values, so a constrained model with means far from 0 may not converge or may
  fail the check. It is then reported, not shown as a result.

## Read-time notice for stored results (OWN-171-14, PROPOSED)

`analysis/sem/stored_units.py`, in `num`'s mechanism (`stored_notices.py`); records are never edited. A v1.7.0 ML / MLR record
tells its units through its own parameter table (fitted SDs and means) and through the largest eigenvalue of the sample
covariance matrix in its preflight, which comes from the data and also exposes a wrong solution.

| Record | Notice |
|---|---|
| an SD outside 0.02 to 30, a ratio of 300 or more between SDs, or a mean beyond 1,000 SD | names the variable; do not report, refit |
| otherwise an SD outside 0.5 to 2 | residual z values and the list of modification indices can be wrong or incomplete; the rest is not affected |
| units not readable; nested comparison (records no units) | general, with the SD limits |
| otherwise, WLSMV, or a result of this version | none |

The limits come from 1,438 fits of the v1.7.0 call. Of the 678 with every unit inside them none was wrong (estimates within 0.01 SE, SEs
0.1 %, chi-square, CFI and TLI 1e-4). Above a ratio of 300, 18 of 112 fits with mixed units were wrong. The first notice says
"could", not "is": many such results are right, but the record cannot tell which.
The fixture `tests/fixtures/v171/pre/stored_v170_units.json` was written by the v1.7.0 SEM code.

## Merge of v171/mix (final num)

- `test_v171_num_bound.py`: the helper that imitates a v1.7.0 record also leaves out the solution check and its fields, which
  that version did not have. No assertion changed.
- NUM-7 (P4, OWN-171-18): `test_R4_3_constrained_mlr_fiml_and_groups_vs_reference` for ML and MLR, FIML, two groups, active bound:
  estimates up to 2.6e-6 from the reference (limit 1e-6). These two cases are strict xfails with the reason "open deviation,
  not a pass"; the other 23 are unchanged. These solutions are not interpretable anyway (active bound).

Every non-convergence of the grid within the limits: simulated data, FIML, configural model, a2 or b1 at an SD of 1e7, ML and MLR
(4 of 6,552). Each is reported as not converged.

# Round 2 of the review

- **Corrections of statements above.** "Accepted to 1e4" for a predictor's mean held only for listwise path models of the
  fixtures; under FIML results lost accuracy from 400 SD on or were called not interpretable. The FIML fault of v1.7.0 at a mean of
  500,000 SD was measured with all variables shifted.
- **R2-1 (P2), cause fixed.** Two causes: the optimizer moved a slope without its intercept (a valley as long as the predictor's mean in
  SD), and lavaan scaled BFGS a second time by the starting values. The optimizer now works in the coordinates of a centred
  predictor, an exact map of the same parameters; the data, the model and the likelihood are not changed. For a factor regressed
  on such a predictor the map is not linear: a first maximization of the same likelihood in those coordinates gives the start, and
  up to three Newton steps end the fit. The limit for predictors stays 2,000 SD. v1.7.0 was itself wrong for such factors: up to
  0.04 SE at 200 to 1,000 SD and 0.67 SE at 1,900 SD, called converged.
- **R2-2 (P3), cause fixed.** Same second scaling, plus the start of a higher-order loading in raw units.
- **R2-3.** The notice for residual z values appears for an SD below 0.5 only; that for modification indices only when the SDs of
  two items multiply to 100 or more (the rows then missing were residual covariances, up to MI 10.6). One SD of 10: no notice.
- **R2-4.** The numerical-method text of the result and the script say that a second, higher maximum is not detected.
- **R2-5.** `possible_linear_dependence` needs at least three items, and either no pair at .95 or more, or an eigenvalue below 0.005.
- **R2-6.** lavaan's advice about variances of different size stays in the record's `warnings`; it is no longer shown and does not
  turn the status into a warning. WLSMV is unchanged.
- **Stop during a fit:** the R process ends, the next fit starts a new one, has the same estimates, and lavaan's functions are its own.
  Tested on the worker (what the Stop button calls), not by clicking. **Certification adapter:** the session's data binding and
  script read through the counting wrapper equal the session's, before and after a fit, a refusal and a repeated fit.
- OWN-171-19 is not needed for second-order models (see the grid below).

Final results of protocol extension 6 (three full runs were stopped or repeated because the grid found faults in the new code; the
reasons are in the protocol). Every cell of the grid's own data is verified and inside the limits (corrected in round 3, R3-2: this is the
solution check in R, not the application's information test, and it does not hold for other data):

| Grid | Cells | Accepted and right | Worst estimate / SE / chi-square, CFI, TLI, RMSEA | v1.7.0 on the same cells |
|---|---|---|---|---|
| A: predictor means 0 to 1,900 SD and a year | 1,792 | 1,792 | 2.1e-6 SE / 2.6e-7 / 2.9e-8 | 1,493 inside the limits; 114 converged with an estimate more than 0.01 SE off |
| B: second-order models, SD 1e-4 to 1e6 | 1,536 | 1,536 | 3.3e-6 SE / 3.1e-6 / 6.4e-8 | no score: its fits were stopped after 4 s, so 340 of them are not a measurement of v1.7.0 |
| earlier grid, SD 1e-4 to 1e7 | 6,552 | 6,552 | 6.8e-6 SE / 7.5e-7 / 8.5e-8 | - |

No cell is worse than v1.7.0, because every one is inside the limits; for grid B this says nothing about v1.7.0. The four non-convergences reported above for an SD of 1e7 are gone. Cells of models without equality
constraints partly come from the run before the last change, which only models with such constraints execute. Not covered:
equality constraints on intercepts together with different slopes and fixed factor means, where the centred start is skipped; the
solution check then decides. Not measured: means between 1,900 and 2,000 SD.

# Round 3 of the review

## R3-1 (P1): robust CFI, TLI and RMSEA with an equality between different units

Fixture `missing.csv`, two groups, equal loadings, `t1/a^2 == 2*u2/b^2` for the residual variances of a2 (x a) and b2 (x b). Robust CFI,
in ordinary units 0.9865151 (ML):

| Coefficient ratio | v1.7.0 | parent 4056296d | 97cd91a0 | now |
|---|---|---|---|---|
| 1e10 | right, but called "not identified" | right | right | right |
| 1e12 | the application stops with an error | 4e-7 off | 0.4679 | right |
| 1e18 | not run | 0.9772 | 0.4679 | right |

MLR is the same. The cause named by the review is confirmed: the route of the unfitted model handed the raw Jacobian to
`sx_num_null`, whose cut at 1e-12 dropped a term. The parent was wrong too, only less, because lavaan sends the given values through its own
basis of the constraints and back, which mixes units. That model is only evaluated, never fitted: the values themselves are now the
origin of the constraint coordinates, so they come back unchanged and no basis is needed.

All callers of `sx_num_null`, after the change, and the Jacobian each one hands over:

| Caller | Jacobian |
|---|---|
| `sx_num_est`, start values | columns times the parameters' units |
| `sx_num_far`, start for a factor with a far predictor | columns times the parameters' units |
| `sx_num_coordinates`, coordinates of the optimizer | times the tangent map, which carries the units |
| unfitted model behind the robust indices | no longer a caller |
| lavaan's nlminb with linear equalities (refit of the nesting check, some WLSMV models) | no longer a caller: lavaan's own basis, as in v1.7.0 |

Test: `test_PRE_robust_indices_with_an_equality_between_different_units` (ratios 1e10, 1e12, 1e18; ML and MLR; every robust index).

## R3-2 (P3): factor regressed on a predictor at 1,800 to 2,000 SD

The information test and the test of the covariance matrix of the estimates now use the coordinates of the solution check, in which the
implied means stay. Both limits (1e-9 for the expected, 1.5e-8 for the observed information) are unchanged. The smallest / largest eigenvalue
no longer depends on the predictor's mean: 0.0911 at 0 and at 1,990 SD, where it was 1.2e-8. The expected information is included: with
six predictors correlated .97 its raw ratio is 9.9e-10 at 1,950 SD, which called an identified model "not identified".
A change of coordinates cannot hide a singularity. Measured with a predictor at 0, 1,000 and 1,990 SD: structurally and empirically
unidentified models have an expected ratio below 1e-15 everywhere, and a nearly unidentified one (3.4e-9) keeps its verdict.
Test: `test_PRE_far_predictor_does_not_hide_a_singularity`, including a singularity that involves the slopes of the far predictor.

## R3-3 (P3): tests that did not need their fix

Both fixes are needed; both tests were too weak and are replaced. Broken equality: the point is now the maximum of the model
`p == q + 0.05`, where the gradient along `p == q` is zero; without the fix the reported distance is 1.3e-5. Equal slopes: with
simulated data at 1,800 SD there is no solution after 10,000 iterations without the fix.

## R3-5 (P4): `l2 == 0.8`

v1.7.0 gives the same verdict (ML and MLR, one and two groups), so this is no regression and nothing is changed. The model with `0.8*a2`
instead is accepted and has the same chi-square. Smallest safe fix, not applied: leave a parameter that the linear equalities determine
completely (its row of the constraint basis is zero) out of the test "sampling variance above 0" in `admissibility_r`.

## Found on the way, not changed

A nested comparison that needs lavaan's refit (for example scalar against metric invariance) is refused as "NET check unavailable (all moment
refits failed)" when a1, a2 are multiplied by 1,000 and b2 by 0.001: lavaan perturbs each parameter by at least 0.1 in raw units. It is a
refusal, never a wrong value, and it was the same at 97cd91a0. x 100 works.

## Cells run again

- The changed evaluation of the unfitted model runs only with linear equality constraints and robust indices under FIML. Run again:
  `loadings`, `scalar` and `strict` with FIML (three data sets, 1,530 cells; 1,260 with an SD of 1e-4 to 1e7, all inside the limits, robust
  indices within 7.8e-10), `path_equal` with FIML (224 of 224) and `groups_equal` with FIML (192 of 192, without v1.7.0).
- Other cells still count: the optimizer, the Hessian and the solution check calculate the same as before. Listwise models do not
  evaluate the unfitted model; models without equality constraints do not execute the changed line.
- The grids never contained the application's information test. It was run through the application: a factor with four items on one or
  two predictors, one or both of them far from 0, three new simulated data sets, one and two groups, listwise and FIML, ML and MLR, 400 to 1,990
  SD: 288 of 288 interpretable; estimates and SEs within 3.3e-7, fit measures within 1e-6 of the same data centred.
- Not covered: other data and models between 1,900 and 2,000 SD; the one case of the review with fixed factor means at 1,990 SD that stops
  0.053 SE from the maximum is still reported as not at the maximum.
