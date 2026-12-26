# WS num (v171/num): independent numerical comparisons, tracker V171-06 to V171-10

**Read the section "Correction round" at the end first: it supersedes the status, severities and scope given above it.**

Protocol and deviations: `NUMERICAL_PROTOCOL.md`. Order of commits: protocol and inputs (5e8642c4), oracle and expected
values (cc4e0b1e), then the first comparison. No application code was changed on this branch.

## Files
- `tools/oracle171/`: `make_inputs.py` (2 seeded files), `base.py`, `contcore.py` (ML / FIML, scaled test, robust indices),
  `ordinal.py` (Wu & Estabrook models, WLSMV, difference test, catML robust indices), `case_*.py`, `run_all.py` (23 s).
  Reused, unchanged, from the validated v1.7.0 oracle: likelihood, gradient, Hessian, scores, optimizer and RMSEA CI
  (`semcore`), thresholds, polychorics, NACOV (`ordcore`), EM (`case_b03`).
- `tests/fixtures/v171/num/`: inputs, expected values (7 JSON files).
- `tests/test_v171_num_oracle.py` (reference self-checks, no R), `test_v171_num_ml.py`, `test_v171_num_ordinal.py` (app
  against reference), `tests/v171_num_common.py` (shared helper). Every run writes `<basetemp>/v171_num_diffs.json`.

## Results (app route against the independent reference; worst difference in units of the predeclared tolerance)
| Row | Verified within tolerance | Worst | Not verified |
|---|---|---|---|
| V171-06 | missing, num_fiml; ML and MLR; 4 steps: 1,392 + 1,454 values (estimates, SE, CI, loglik, chi-square, df, indices, SRMR, AIC / BIC, LR and SB2001 differences) | 0.04 | RMSEA CI ends: NUM-3 |
| V171-07 ML / MLR | continuous and num_fiml listwise (MLR); missing and num_fiml FIML (ML = FIML-C V6, MLR = V3); single group and 4 steps: robust CFI, TLI, RMSEA, close-fit p | 0.37 | RMSEA CI ends in 2 of 6 data / estimator cases: NUM-3 |
| V171-07 WLSMV | single group (3 files): all scaled and robust values; two groups: robust RMSEA and CI | 0.57 | two groups: robust CFI and TLI: NUM-1 (defect) |
| V171-08 | scaling factor, scaled chi-square and p, scaled baseline, scaled CFI / TLI / RMSEA, SB2001 | 0.37 | RMSEA CI ends (scaled): NUM-3 |
| V171-09 | 3 files, delta and theta, 4 steps: standard and scaled-shifted chi-square, scale, shift, baseline, CFI, TLI, RMSEA, CI, SRMR, difference test per step; delta estimates, SE, CI | 0.24 | theta estimates / SE / CI: NUM-2 |
| V171-10 | theta residual step, 3 files: residual variances fixed at 1 in both groups, estimates, SE, CI, statistics, difference test (df 6); delta refuses the residual step before R (no steps, id `sem.invariance.bad_sequence`) | 0.88 | the preceding theta steps' estimates: NUM-2 |

Negative controls: 115, every one rejected by the same tolerance (smallest: 5.9 tolerances).
Reference self-checks: stationarity, analytic against numeric derivatives, Newton = EM, complete-data and one-group limits
equal to the v1.7.0 references, delta = theta for the common steps, regeneration, simulation of the NUM-1 formula.

**Same-engine replay (separate, not independent):** the recorded theta scripts were run again in a fresh Rscript and gave the
same differences from the reference as the app run (`probe_wlsmv_optimizer.log`, variant "default").

## Findings (failing tests are committed and stay failing; nothing was skipped, xfailed or relaxed)

### NUM-1 Robust CFI / TLI of multigroup WLSMV fits are wrong (engine defect; proposed P2)
- Evidence: `test_V171_07_wlsmv_multigroup_robust_cfi_tli` (3 fail). num_ordinal, configural: app CFI 0.93768, TLI 0.88315;
  reference 0.93895, 0.88554. The app equals the reference's wrong-formula control to 1e-7.
- Root cause (lavaan 0.7-4 `lav_fit_catml_dwls`): the null-model correction is computed as sum_g (N / n_g) tr(Gamma_g)
  instead of sum_g tr(Gamma_g); the model correction in the same function carries both weights. The error is a factor of
  about the number of groups in the null correction. Single-group values are right (weight 1). The formula was derived
  independently, announced in the protocol before the comparison, and confirmed by simulation.
- Effect: `engine.fit` with a grouping variable, WLSMV and unrestricted thresholds: robust CFI and TLI in the fit report, the
  fit table, the narrative sentence (which prefers robust indices) and exports. Robust RMSEA is not affected. The
  invariance table shows no robust index and is not affected.
- **Proposed restriction (owner):** for WLSMV with more than one group do not report `cfi.robust` / `tli.robust` (value
  absent; the narrative falls back to the scaled index, labelled "scaled"), and list them under `fit_report.unavailable`:
  "Robust CFI and TLI are not reported for WLSMV models with several groups: the engine's null-model correction for these two
  indices is not correct for more than one group. The scaled CFI / TLI and the robust RMSEA are reported." Alternative:
  recompute both in the app from the engine's NACOV with the reference formula.

### NUM-2 WLSMV under theta: the optimizer stops early (application setting; proposed P3)
- Evidence: `test_V171_09_10_estimates_se_and_intervals[*-theta]` (3 fail): estimates up to 6.4e-5, CI ends up to 9.8e-5
  from the reference (tolerance 1e-5); delta passes. The app's solution has gradient up to 2.2e-6 and an objective up to 1e-10
  above the minimum. Chi-squares, indices and difference tests are within tolerance. Differences are below 0.001 SE.
- Root cause: DEV-170-01 pinned BFGS / reltol 1e-14 for ML and MLR only; WLSMV uses lavaan's default nlminb.
- **Proposed fix (tested, not committed: outside this scope):** the same pin in `estimators._wlsmv_args`, i.e.
  `"optim.method": '"BFGS"', **_ml_control(m)` in place of the `iter.max` control. With it all 6 estimate tests pass (worst
  0.18 tolerance) and only the NUM-1 tests fail in the ordinal file. The probe that compared optimizers printed reference
  differences, so the choice is not blind; it is the setting already accepted for ML / MLR. Inherited WLSMV tests must be
  rerun.
- If not fixed, proposed restriction text: "Under the theta parameterization the estimates are accurate to about 4 decimals."

### NUM-3 RMSEA confidence limits: root-search tolerance (engine; proposed P3)
- Evidence: `test_V171_06_07_08_rmsea_interval_ends` (2 of 6 fail): 9 of 160 limits miss 1e-6 relative; largest 3.4e-6
  relative (0.0235383 against 0.0235384).
- Root cause: `lav_fit_rmsea_ci` uses `uniroot` at R's default tolerance. At the app's limit the noncentral chi-square
  probability is off by up to 3e-7; at the reference limit by less than 1e-15. The limits are shown with 3 decimals.
- **Options (owner):** recompute the limits in the app with a tight root search, or accept in the capability statement:
  "RMSEA confidence limits agree with the independent reference to 4e-6 relative (six decimals)". The first removes the failure.

### NUM-4 Observations (no wrong value)
- The invariance step record requests `chisq.shift.parameters`, which lavaan 0.7-4 does not return: a scaled-shifted step
  shows its scale but not its shift (`engine.fit` has it). P4: take it from `lavInspect(fit, "test")` or drop the key.
- The v1.7.0 note that the WLSMV RMSEA uses N is wrong: standard and scaled use N - G (DEV-171-N2). Values shown are right.

## Runs (targeted, Windows, R 4.6.2; raw logs in the private evidence folder)
`first_comparison` (22 failed: tolerance misses, 13 of them a helper type error) -> `first_comparison_b` (helper corrected, 20
failed: the convention N - G, the shift key, p near 1e-16, NUM-1 to NUM-3) -> `final1` (deviations N1 to N4 applied; 48 passed,
9 failed) -> `final2` (committed state: 49 passed, 8 failed = NUM-1 x3, NUM-2 x3, NUM-3 x2). `ordinal_with_trial_bfgs_pin` = NUM-2 fix trial, reverted.

## Open for the owner / integrator
1. NUM-1: restriction or in-app recomputation. 2. NUM-2: apply the pin. 3. NUM-3: recompute the limits or accept the statement.
4. Ratify DEV-171-N1 to N4. The 8 failing tests need no edit after the fixes, except NUM-1 if the restriction is chosen (the
test then has to assert the absence of both values).

# Correction round (after the independent review: GO for the workstream)

## Corrections to the text above
- **NUM-1 scope** is wider than stated: also `nnfi.robust` and `rni.robust`, and every multigroup WLSMV fit with free thresholds
  (equal loadings too, not only the configural fit). With equal thresholds lavaan returns no robust index.
- **Negative controls:** 36 of the 115 move the reference by 20 tolerances and are true by construction; 79 are convention
  controls (smallest 5.9 tolerances).
- **Order:** the protocol and references preceded the first comparison, but the comparison mapping (test code) was not frozen
  before it. For the three-group extension it was (commit 0b23e0f4).
- **NUM-2** was larger than stated: up to 1.0e-3 (0.0007 SE) in a three-group theta fit of the hard cases, and 30 tolerances on
  num_ordinal3.
- **NUM-3** is P4, not P3. The v1.7.0 RMSEA statement is corrected in `CORRECTIONS_TO_v1.7.0_NUM.md`.

## Status of the findings
| Finding | Status |
|---|---|
| NUM-1 (P2) | restricted: withheld with a reason; proposed as OWN-171-10, not ratified |
| NUM-2 (P3) | fixed with another optimizer than the one asked for: the BFGS pin was rejected with evidence, damped Gauss-Newton adopted |
| NUM-3 (P4) | open deviation, NOT a pass; owner decision OWN-171-11 |
| NUM-4 (P4) | fixed: the step record holds `chisq.shift.parameters`; compared directly |
| NUM-5 (P3 proposed, new) | fixed (section "NUM-5: fixed" at the end) |
| DEV-171-N1 to N4 | owner ratification OWN-171-12 |

### NUM-1: what the application does now (proposed restriction OWN-171-10)
WLSMV with a grouping variable: `cfi.robust`, `tli.robust`, `nnfi.robust`, `rni.robust` are removed from the measures (in the
recorded script too, so a replay agrees), and each is listed in `fit_report.unavailable`. The narrative uses the scaled CFI / TLI,
named "(scaled)". Robust RMSEA, single-group fits, ML and MLR are unchanged. Exact wording:
- Reason (table note, narrative, exports): "not reported for WLSMV models with more than one group: the engine's null-model
  correction for the robust CFI, TLI, NNFI and RNI is not correct for several groups; the scaled indices and the robust RMSEA are
  reported"
- Notice on a stored result that holds the values: "Read-time notice (StatExplore 1.7.1): the robust CFI, TLI, NNFI and RNI stored
  with this multigroup WLSMV result are not correct (the engine's null-model correction is wrong for more than one group). Do not
  report them. Use the scaled indices and the robust RMSEA, or refit the model. The stored record is unchanged."
The notice appears in the result view / PDF, Word, Excel (summary and the affected sheet), copied tables, single-table CSV, SEM
page, narrative, explanations, publication export, teaching and report texts. The narrative of a stored result quotes the scaled
values; its stored tables keep the old values under the notice. Module: `analysis/sem/robust_wls.py`.
**Alternative for the owner:** compute the four indices in the app with the correct null trace (about 8 lines of R on lavaan's own
parts; the reviewer's check agrees with the reference to 3e-8). It depends on an internal lavaan function, doubles one refit, and
would need its own qualification for three or more groups.

### NUM-2: BFGS rejected, damped Gauss-Newton adopted
**The requested pin (BFGS, reltol 1e-14) is not safe for WLSMV.** With it, cases that converged before failed: `sparse`, theta
(N = 250, extreme categories: 130 iterations before, 10,000 and not converged after) and the inherited
`test_D03_binary_and_three_category_items_are_not_tested_like_continuous` (binary items, delta: the sequence no longer completes).
**Comparison of optimizers.** 249 hard analyses (plain, small, sparse, skewed, ceiling, near-Heywood, high loadings, binary; one to three
groups; delta / theta; marker / unit variance; configural, equal loadings and every Wu & Estabrook step). 208 have reference moments
and were judged by the reference code at the reported solution: excess of T over the best known minimum, and gradient where the
reference has the model (191).

| Setting | Converged (of 208) | Largest excess T | Largest reference gradient | Lost cases with a proper optimum |
|---|---|---|---|---|
| lavaan default (nlminb), as v1.7.0 | 204 | 8.6e-7 | 1.6e-6 | none |
| BFGS, reltol 1e-14 | 202 | 1.1e-4 | 9.5e-8 | sparse theta (2), binary delta step (1) |
| `optim.parscale = "standardized"` with either | identical to the last digit (50 cases) | | | no effect: ordinal responses already have unit scale |
| Gauss-Newton, tol_x = tol_g = 1e-10 | 206 | 2.4e-13 | 2.5e-8 | none |

(The one case listed as lost for all three settings, `heywood0` theta marker, has no finite optimum.) No setting reported convergence away
from the minimum value (excess T > 1e-3): the ML failure mode (stop far from the optimum) was not found for WLSMV.
**Adopted** in `_wlsmv_args` only: `optim.method = "GN"`, `gn.args = list(tol_x = 1e-10, tol_g = 1e-10, max_iter = 1000L)`: closest to the
minimum in all cases, and the fastest. An explicit `iter_max` keeps nlminb, because Gauss-Newton accepts no limit below 100.
**Risk checked:** without a finite optimum (Heywood under theta) Gauss-Newton reports convergence at very large estimates more often
than nlminb (nlminb does so too, twice). The application's verdict does not change: 44 app fits (11 data sets, delta / theta, marker /
unit variance) had the same interpretable / NOT INTERPRETABLE verdict under both optimizers; such solutions are refused as not
identified (singular information). Tested. The 41 analyses without reference moments (a polychoric correlation at its boundary) are covered by this
verdict check only for 6 of their 7 data sets.
The choice is not blind: the comparison used the reference.
**In the application, before / after** (39 hard analyses incl. 6 x 6 items, 3 groups, invariance sequences): no change of convergence or
verdict in any of them; iterations 12 to 206 before, 8 to 22 after (solutions with a finite optimum); total time 438 s before, 432 s
after; chi-squares equal to 1e-6; estimates move by at most 1.0e-3 (a three-group theta fit, 0.0007 SE).

### NUM-3: open deviation
9 of 210 RMSEA confidence limits (7 in num_fiml listwise MLR, 2 in num_fiml FIML MLR) miss 1e-6 relative; measured agreement 4e-6
relative. The tolerance is unchanged. The 2 affected tests are strict expected failures naming OWN-171-11: they still run, and fail
if the limits start to agree. This is not a pass. Proposed statement for the owner: "RMSEA confidence limits agree with the
independent reference to 4e-6 relative."

### NUM-5 (new, v1.7.0 behaviour): one non-converged invariance step discards the whole analysis
`fitMeasures` stops for a step that did not converge, outside a guard, so the run ends FAILED without a step list instead of
recording that step as not converged and stopping the sequence there. Fail closed: no wrong value is shown. Reproduced with
ML and WLSMV (`iter_max = 2`). Fix: guard the extraction of the step (invariance.py `sx_inv_extract`).

## Coverage added (first comparison on the unchanged v1.7.0 application code)
Three groups with unequal sizes: num_fiml3 (V171-06 / -07 / -08: within tolerance, worst 0.53) and num_ordinal3 (V171-07 / -09 / -10:
statistics, indices, difference tests within tolerance; theta estimates before NUM-2 outside, now within). Equal-loadings WLSMV fits, 4 files: chi-squares,
indices, estimates, robust RMSEA within tolerance. No robust index under equal thresholds: tested.
Observation: for binary items the "loadings" step differs between delta and theta (16.90 against 16.77 in a hard case) because the
unit response scale is fixed in different metrics; both optimizers agree. It is a property of the identification, not an error.

## Tests and runs of the correction round
- New: `tests/test_v171_num_withhold.py` (NUM-1, all surfaces, stored v1.7.0 result unchanged),
  `test_NUM2_optimizer_converges_on_sparse_items_and_never_presents_an_improper_solution`, equal-loadings, equal-thresholds and
  three-group cases.
- Red on the unfixed application: `r2_red` (29 failed, 31 passed, 2 errors). Green: `r2_dnum`: 76 passed, 2 strict expected failures.
- Inherited SEM / WLSMV, GUI, report, export, kit and teaching suites on the final code: 233 + 97 + 180 + 73 passed; the 5 expected
  failures are the v1.7.0 history cases of DEV-170-03. No inherited test was edited; no stored reference value had to change.
- Open deviation (2 tests): `tests/test_v171_num_ml.py::test_V171_06_07_08_rmsea_interval_ends[num_fiml-num_fiml_listwise-listwise-MLR]`
  and `...[num_fiml-num_fiml-fiml-MLR]`.

## Open for the owner / integrator
OWN-171-10 (NUM-1 restriction or in-app correction), OWN-171-11 (NUM-3 statement), OWN-171-12 (ratify DEV-171-N1 to N4). P4: the reason shown for a theta solution without a finite optimum is "not identified (singular information)";
this wording is inherited.

## NUM-5: fixed
**Root cause.** `sx_inv_extract` called `fitMeasures` unguarded; it stops for a fit that did not converge, so the R run ended and every
completed step was lost.
**Behaviour now** (`analysis/sem/invariance.py` only):
- A step that fails or does not converge is recorded with the reason and without statistics; the R script stops the sequence there
  and later steps are not fitted (`not_run`, `stopped_by`).
- Earlier steps, their difference tests and, when the scalar / intercepts step is among them, the latent means are unchanged.
- `sequence` additionally holds `last_valid` and `not_evaluated`. The first message and the table note say: "The sequence stops at the
  metric step. The last valid step is configural; nothing is concluded beyond it. Not evaluated: scalar, strict." or, for the first
  step: "It is the first step: there is no valid step and no comparison, and nothing is concluded about invariance." The GUI, result
  view, Word, Excel and report text show these.
- A step that converges but is not admissible is judged after the R run (same path for a further solution check: set
  `interpretable` False in `_step_admissibility`). Later steps were then fitted by the script, so they are listed as "not evaluated",
  not as "not run"; their statistics are no longer tabulated and stay only in the record.
- "Valid" means a usable solution, not that invariance holds: the application still never declares invariance.
**Tests** `tests/test_v171_num_stop.py` (12): ML, MLR-FIML and WLSMV theta, failing at the first, a middle and the last step (a real
optimizer limit on that step only), an R error in a step, GUI, inadmissible step. Red: 12 failed; green: 12 passed.

# Round 2 of the independent review (HOLD on ae8f29b1): corrections
| Finding | Cause | Change |
|---|---|---|
| R2-1, R2-2 (P2) | Gauss-Newton refuses nonlinear equalities and inequalities, and gives an SE for a parameter on an active bound | models with constraint lines keep nlminb, as with `iter_max` (`estimators.optimizer_note`, `_wlsmv_args`) |
| R2-3 (P3) | `summary(fit, fit.measures = TRUE)` in the educational script prints lavaan's robust CFI / TLI | multigroup WLSMV: `summary()` without fit measures, the reason as a comment, and an explicit call for the scaled indices and robust RMSEA |
| R2-4 (P4) | the other optimizer was not stated | `optimizer_note` in the result, messages and narrative (single fits and invariance): "Optimizer: lavaan's nlminb instead of the default Gauss-Newton for WLSMV, because the model has explicit constraints. Estimates can differ from a fit with the default optimizer in the third or fourth decimal." |
| R2-5 (P4) | a runaway theta solution was reported as "not identified" | "No finite solution was found: the loadings of a1 grow without limit ..." when a standardized loading exceeds 0.99995 under theta; still NOT INTERPRETABLE |

**Ways a restriction can enter a WLSMV model** (all checked): constraint lines `==`, `<`, `>` (also on defined parameters) -> nlminb.
Labels / equal labels, fixed values, `:=`, group equality and partial releases, and every invariance step -> Gauss-Newton (linear
equalities, handled exactly). Bounds have no other input: `lower()` / `upper()` are refused by the syntax parser. The invariance
sequence refuses a base model with constraints; nested tests refit both models from the same arguments (tested with a constrained
model); applying a modification index creates a new model with the same constraints; bootstrap refuses WLSMV.
**nlminb settings with constraints:** `rel.tol = 1e-10, control.outer = list(tol = 1e-8)`. For linear equalities and bounds this is
lavaan's own setting (v1.7.0 unchanged). For general constraints lavaan uses 1e-9, which left loadings 1.3e-5 from the reference
(tolerance 1e-5); now 2.1e-6. Tighter values (1e-11, 1e-12) make lavaan report non-convergence for the linear and bound models.
This choice was made with the reference visible.
**Reference:** `NUMERICAL_PROTOCOL_CONSTRAINTS.md`, `case_constraints.py`, `wls_constraints.json`: the five models of the reviewer's probe,
committed with the tests before the comparison. Estimates and chi-square within tolerance; with an active inequality there is no SE
and the result is not interpretable.
**Scripts searched** for `fit.measures = TRUE`, `fitMeasures(` and `summary(`: the engine's basic block (selected names, no robust
index), the full block (drops the four), path summary (df, npar), admissibility (df), the invariance step (selected names) and
the educational script (corrected). The portable copies of a stored v1.7.0 script now start with the notice.
**NUM-5 and Gauss-Newton:** a step reported as converged at estimates above 1000 is not interpretable in its record and stops the
sequence (tested with a two-group file whose second group has no finite solution).

Tests: `tests/test_v171_num_constraints.py` (11; red 10 failed, 1 passed) and `tests/test_v171_num_stop.py` (12; red 12 failed).
**Runs on the final application code** (no failure; no inherited test, fixture or tolerance changed):
- v1.7.1 (100 passed, the 2 strict expected failures of OWN-171-11): test_v171_num_ml, _ordinal, _withhold, _oracle, _stop, _constraints.
- Estimation, constraints, invariance (282 passed, 5 history expected failures of DEV-170-03): test_v170_cfa_oracle, _cfa_routes,
  _meas_invariance, _meas_quality, _sem_infra, _oracle, _path_models, _path_bootstrap.
- GUI, results, projects, R views (97 passed): test_v170_gui_model, _gui_review1, _gui_fit, _res_results, _res_review1, _res_project,
  _res_rviews, _res_teach.
- Notices, exports, reports (180 passed): test_v160_infra_x01, test_v151_fix2, test_v160_infra2_x01_export, test_w1_08_reporting,
  test_v170_integ_gui, _integ_fx2_stats, _integ_admissibility, test_teaching.
- Kit and integration (73 passed): test_v170_integ_fx2_gui, _integ_fx2_spec, _integ_routes, _integ_engine, _kit_cases, _integ_teach,
  test_v160_ifix_report, test_v170_integ_paths.

# Round 3 of the independent review (GO on 8caa311e): last items
- **R3-1, active inequalities.** `cfa.active_inequalities` judges every inequality from the solution (rule and tolerance predeclared:
  slack <= 1e-4 in units of the parameters' own scale; a violated or unreadable inequality counts as active). Then: no SE,
  intervals or tests, NOT INTERPRETABLE, reason "the inequality constraint l3 > 0.95 is active: the solution lies on the boundary
  ...". It does not depend on what lavaan prints as SE. All estimator routes, also with a nonlinear equality beside it.
- **NUM-6 (new, inherited from v1.7.0, P2 proposed), found by testing R3-1 under ML / MLR.** BFGS (the DEV-170-01 pin) **silently
  ignored a simple bound**: `l2 > 1.2` returned the unconstrained solution (l2 = 0.895, chi-square 14.31 instead of 41.09) with status
  ok, interpretable. With a nonlinear equality or a general inequality it did not start ("did not converge"). Fixed: ML / MLR models with
  an inequality or a nonlinear equality use nlminb, stated in the result; all other ML / MLR models, linear equalities included, keep
  BFGS and their v1.7.0 numbers. A v1.7.0 result with a bound under ML / MLR should be refitted; stored records carry a notice (section "NUM-6").
  Settings: bounds rel.tol 1e-10; general constraints rel.tol 1e-12, x.tol 1e-5, outer tol 1e-10 (chosen with the reference visible:
  1e-10 left one model 2.1e-6 off against 1e-6; without x.tol the independence model reported no convergence on num_fiml).
  Reference: five ML models in `ml_constraints.json`, within 1e-6 absolute / 1e-6 relative.
- **R3-2.** The educational-script test looks for the text lavaan prints ("Robust Comparative Fit Index", "Robust Tucker-Lewis") and runs the
  script once more with fit.measures put back, where it must find both.
- **R3-3.** Only steps up to the stop are reported in the messages; a later step's non-convergence stays in its step record and in
  `warnings`.
- **For the merge:** if the ML control of another branch adds `optim.parscale`, it also reaches the nlminb route; run
  `tests/test_v171_num_constraints.py` after the merge.
- **Runs on the final application code:** test_v171_num_constraints, _stop, _withhold, _oracle: 90 passed; test_v171_num_ml, _ordinal: 58 passed,
  2 strict expected failures (OWN-171-11); test_v170_cfa_routes, _cfa_oracle, _sem_infra, _meas_invariance, _path_models,
  _path_bootstrap, _integ_fx2_stats, _integ_admissibility: 286 passed, 5 history expected failures; test_v170_gui_model, _gui_review1,
  _res_results, _res_rviews, _integ_fx2_spec, _integ_paths, _integ_routes: 90 passed. Red before: 42 failed (`r3_red`).

# NUM-6: registration and stored results
**NUM-6, severity P2** (accepted by the coordinator, who reproduced it on the unmodified v1.7.0 engine). Inherited from v1.7.0
(DEV-170-01); fixed in 9b2100cc.
**v1.7.0 impact:** every ML / MLR model (listwise or FIML, one or more groups) with a constraint line `<` or `>`:
- a bound on one parameter (`l2 > 1.2`), one group: silently ignored (with two groups the reviewer's probed case failed to converge
  instead: see round 4). If the unconstrained estimate violates it, the stored result is the solution of
  another model (estimates, SE, chi-square, indices), shown as ok and interpretable. If it satisfies the bound, the result is right.
- any other inequality, and nonlinear equalities: not estimated, "did not converge". Fail closed.
- nested comparisons of such models refitted them the same way.
WLSMV in v1.7.0, models without constraint lines, and linear equalities are not affected.
**Stored results** get a read-time notice on every surface of the NUM-1 test; the record is unchanged:
- estimates violate the constraint (slack below -1e-4 units, the predeclared rule): "... the version that fitted it ignored l2 > 1.2: the stored
  estimates violate it. The result is NOT INTERPRETABLE: it is not a solution of this model; do not use its estimates, fit statistics or
  tests. Refit the model in this version." Treated as not interpretable everywhere: narrative without numbers, every table and sheet marked,
  Admissibility verdict replaced, not accepted for nested tests or modifications.
- constraint satisfied: "... may have ignored such a constraint. The stored estimates satisfy it. Refit the model in this version before using
  the result." On the boundary: not interpretable (R3-1). Not converged: "could not estimate such a model. Refit it in this version."
- nested comparison: "... the chi-square difference and its p value may be wrong. Do not use them; refit both models and repeat ...".
Affected records are recognised by the recorded optimizer (BFGS together with an inequality); results of this version use nlminb there.
**Adding another reason:** `analysis/sem/stored_notices.py`: write `rule(c, result) -> Notice(text, invalid, concerns) | None` and append it to
`RULES`. All surfaces, the verdict and the tables follow (tested by `test_a_new_reason_needs_only_a_rule`). NUM-1 uses the same registry.
Tests: `tests/test_v171_num_bound.py` (8).
**Runs on the final application code:** test_v171_num_withhold, _constraints, _stop, _bound: 80 passed (_bound again after one more test: 8 passed).
Kit (missing in round 3): test_v170_kit, _kit_cases, _kit_fq170, _kit_owner_bundle, _kit_release, with _integ_fx2_gui, _integ_engine,
_integ_teach: 90 passed. test_v170_cfa_routes, _meas_invariance, _integ_fx2_stats, _integ_admissibility, _gui_review1, _res_results,
_res_rviews, _res_review1: 178 passed, 4 history expected failures. test_v160_infra_x01, test_v151_fix2, test_v160_infra2_x01_export,
test_w1_08_reporting, test_v170_res_project, _integ_gui, test_teaching, test_v170_res_teach: 146 passed.

# Round 4 of the independent review (GO on f207f67a): closing items
- **R4-1.** New stored-result rule `boundary_solution`, every estimator: a stored result with the verdict "interpretable" whose inequality is
  active by the slack rule is NOT INTERPRETABLE, with a notice on every surface (v1.7.0 WLSMV with `l2 == l3*m2` and `l3 > 0.95`).
  Not covered: a stored WLSMV nested comparison does not record its models' estimates, so a boundary solution inside it cannot be seen.
- **R4-2.** A rule that cannot be evaluated never blocks a view and is not silent: "a check for known errors of earlier versions could not be
  carried out, because the stored record is incomplete or damaged (KeyError). Refit the model in this version before using the
  result." or, when only the slack is unreadable, "... could not be checked." Neutral: it does not change the verdict.
- **R4-4, corrected impact of NUM-6.** One group: v1.7.0 ignored a simple bound silently. Two groups with the label shared by the groups: the
  probed case (`l2 > 1.2`, FIML) failed to converge (fail closed), like every general inequality. The wording of the notices fits both.
- **R4-3.** Independent references for constrained models under MLR listwise, ML and MLR with FIML, one and two groups: 25 cases, 5 models each
  (`ml_constraints_fiml.json`, protocol addition 3, committed before the comparison). 23 within tolerance: estimates, SE (standard and
  Huber-White with constraints), chi-square, scaling factor, scaled test, p.

## NUM-7 (new, P4 proposed): two misses, disclosed
Bound `l2 > 1.2`, two groups, FIML, ML and MLR (same estimates): 5 of 42 values miss 1e-6 absolute, largest 2.6e-6 (B =~ b3 in group B,
0.7615224 against 0.7615250); chi-square within 1e-6 relative. Cause: lavaan's nlminb stops at its default accuracy on this route (a
bound with equal labels). The affected solutions lie on the bound and are shown as not interpretable without SE, so no reported inference
depends on them. No tolerance or setting was changed. The tests
`test_R4_3_constrained_mlr_fiml_and_groups_vs_reference[ML-fiml-2-active_bound]` and `[MLR-fiml-2-active_bound]` FAIL and stay failing until
the owner decides: accept "constrained ML / MLR estimates agree with the reference to about 3e-6", or a tighter search for this route.

**Runs on the final application code (8a198a9e):** test_v171_num_bound, _withhold, _constraints, _stop, _oracle: 125 passed, 2 failed (= NUM-7).
test_v160_infra_x01, test_v170_res_results, _res_review1, _res_project, _integ_fx2_stats, _integ_admissibility, _cfa_routes, _integ_gui:
134 passed, 3 history expected failures. Red before R4-1 / R4-2: 3 failed.

**Later wording (after round 3 of the review of group `rec`).** The notice of R4-2 now reads "a check for known errors of earlier versions could not be evaluated for this
stored record. Refit the model in this version before using the result." The cause is written to the log only.
