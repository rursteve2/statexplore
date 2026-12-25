# WS num (v171/num): independent numerical comparisons, tracker V171-06 to V171-10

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
