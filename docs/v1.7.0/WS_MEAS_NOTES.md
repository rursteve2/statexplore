# Workstream meas (v170/meas, group D) — notes

Branch `v170/meas` from dev/v170 9d976a9d; worktree E:\sx7_meas. Scope: spec 02 section D, tracker rows D01–D04.
semTools 0.5-10 from r/library_v170 (OWN-170-05).

## Done
1. **Measurement quality** (`sem/quality.py`, output block `measurement_quality` of sx-sem-result/1, payload schema
   `sx-sem-quality/1`, semTools loaded only when the block applies). Per group and factor: omega with the
   model-implied and the observed denominator (semTools compRelSEM obs.var FALSE / TRUE), Green & Yang ordinal-composite
   omega for ordered items, AVE (implied / observed denominator and mean squared standardized loading), HTMT and HTMT2
   from the fit's own sample correlations, largest residual correlations, `=~` modification indices as exploratory
   cross-loading prompts. Every value is recomputed in Python from the same fit's matrices (`check`, 1e-8).
   Definitions, denominators, item direction, scale labels (observed / latent-response / ordinal composite) and
   limitations travel in the payload and the tables. Rules: CFA only (regressions, second-order factors and
   mixed ordered/continuous factors -> "not computed" with the reason); the simplified omega / AVE formulas only for
   simple structure with uncorrelated residuals, otherwise the general matrix formula, labelled; AVE refused for a
   factor with a cross-loading item; unit-weight omega refused for mixed loading signs (reverse-score first). No
   cut-offs and no verdict wording (tested by a forbidden-phrase scan of all texts and tables).
2. **Multigroup presentation** (`sem/multigroup.py`, table builders on every multigroup contract): reference group
   (first group of the model's group order), groups, requested equality options and partial releases, parameters
   actually equal (read from lavaan's shared labels), where latent means are estimated, sample per group, and a
   per-group estimates table (est / se per group, "equal (constrained)" / "free per group" / "fixed").
3. **Invariance and structural equality** (`sem/invariance.py`, result kind `sem_invariance`, schema
   `sx-sem-invariance/1`, spec `sx-sem-invariance-spec/1` with its own `spec_hash`). One R run fits the requested,
   explicit step list and runs lavTestLRT with an explicit method (ML `standard`, MLR `satorra.bentler.2001`, WLSMV
   `satorra.2000`); the data preparation is the engine's own (cut from `engine.build_body`, layout tested).
   * continuous: configural / metric / scalar / optional strict via lavaan group.equal; each step is an ordinary
     SemModel (own model_hash) = its model record. ML / MLR steps pass the PLAN predeclared options explicitly
     (information observed, h1.information structured, observed.information hessian; MLR test yuan.bentler.mplus)
     unless the estimator registry already passes them (no duplicate arguments after workstream cfa merges).
   * ordered: Wu & Estabrook (2016) via semTools::measEq.syntax, parameterization delta (default) or theta,
     ID.fac std.lv, ID.cat Wu.Estabrook.2016 (other schemes refused); steps configural / thresholds / loadings /
     intercepts / residuals (theta only). The generated syntax of every step is recorded (R ids and user names).
     Category counts per item; binary and three-category items get `inseparable` notes (threshold step is a
     re-parameterisation; binary intercepts not separately testable); a comparison with equal df is reported as
     "equivalent, nothing to test", one with fewer df in the restricted step as "not nested" (binary intercepts step
     under semTools re-identifies the latent-response scales — observed, refused fail-closed).
   * partial invariance: user releases (`A =~ a2`, `a2 ~ 1`, `a2 | t1`, `a1 ~~ a1`) validated (must exist, must be
     constrained by a requested step, never the marker loading, each factor keeps a loading and an intercept anchor),
     applied per step, recorded in spec, step records and step models.
   * comparisons are withheld unless compatible: same analysed rows (case-row digest), estimator / test /
     parameterization / information, group order, nested constraint sets, df ordering, both converged. ML LR and MLR
     SB2001 are recomputed in Python from the per-step statistics (agree to 1e-8 with lavaan). A difference of robust
     chi-squares is never shown.
   * latent means: only from a fitted, converged, admissible step with equal intercepts (ordered: thresholds +
     loadings + intercepts), at least two anchor items per factor, reference mean fixed 0 and the others estimated;
     otherwise `sem.invariance.latent_means_not_comparable` with the reason. Never gated on a p value; the note says
     the app does not decide that invariance holds.
   * structural family: base model with equal loadings (refused otherwise: `structural_needs_metric`) vs the same
     model with equal regressions; LR / scaled difference labelled `structural`, plus a Wald test per path in the
     measurement-constrained fit. Latent means guarded as above (D04: intercepts free -> not compared).
   * staleness: `invariance.result_current(result, model, ds)`; `state.export_guard` refuses a fitted invariance
     result unless a slot holds its base model unchanged on unchanged data.
4. **Independent reference for partial releases**: `tools/meas170/case_d02_partial.py` (frozen oracle engine
   tools/oracle170/semcore.py; no lavaan / semTools / statexplore) -> `tests/fixtures/v170/oracle_meas/d02_partial.json`
   (metric with `A =~ a2` released; scalar with `A =~ a2`, `a3 ~ 1` released). Provenance hashes are tested.
5. Refusal ids (declared in invariance.py): sem.invariance.needs_groups, base_constrained, not_measurement_model,
   mixed_indicators, bad_sequence, bad_release, structural_needs_metric, latent_means_not_comparable.

## Files
New: src/statexplore/analysis/sem/{quality,multigroup,invariance}.py, tests/test_v170_meas_quality.py (12 tests),
tests/test_v170_meas_invariance.py (35 tests), tools/meas170/case_d02_partial.py,
tests/fixtures/v170/oracle_meas/d02_partial.json, this file.
Shared files (small, delimited): engine.py (2 import lines at the end, "workstream meas" comment), state.py
(export_guard: one delimited block for kind sem_invariance), PLAN.md ("Requested deviations": DEV-170-D01/D02).

## Successor edit to an inherited test
- `tests/test_v170_sem_infra.py::test_ENG_ml_cfa_end_to_end`: the table-name list is checked as a prefix
  (`[:3] == [...]`) because the registered table builders grow (measurement quality tables follow the three core
  tables). Count-grows edit only; nothing else changed.

## Tracker mapping
| Row | Test ids | Reference | Tolerance | Result |
|---|---|---|---|---|
| D01 | test_v170_meas_quality: test_D01_ave_omega_exact_from_population_parameters, test_D01_htmt_exact_parts_and_htmt2_from_population_matrix, test_D01_negative_control_mutated_loading_changes_ave, test_D01_semtools_and_app_formulas_on_population_matrix_vs_oracle; rules: test_QUAL_* (8) | oracle b01_d01_population.json (AVE A = 149/300 = 1.49/3, omega 441/592 and 2025/2542, HTMT parts, HTMT² 7938/48983, HTMT2 .4) | exact (Fraction) / 1e-10 algebra; 1e-6 for the CFA fitted to the matrix; 1e-8 semTools vs app formulas | pass (exact; fitted 1e-6; check max diff 1.1e-16) |
| D02 | test_v170_meas_invariance: test_D02_ml_sequence_fit_vs_oracle, ..._step_estimates_intercepts_residuals_latent_means_vs_oracle, ..._constraints_are_recorded_per_step, ..._ml_lr_differences_vs_b07, ..._partial_releases_vs_independent_reference, ..._latent_means_after_scalar_vs_oracle, ..._latent_means_refused_without_scalar_step, ..._mlr_sb2001_is_lavaans_formula_and_never_a_robust_difference, ..._mlr_robust_se_vs_oracle_observed_bread, ..._recorded_script_replays_exactly, ..._staleness_and_engine_layout, ..._multigroup_overview_and_per_group_tables, ..._stale_invariance_result_is_not_exported_as_current, ..._partial_reference_provenance_matches_committed_generator; test_INV_* (6, no R); xfail(strict): ..._mlr_scaled_difference_vs_oracle_predeclared_variant (DEV-170-D01), test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6 (DEV-170-D02) | oracle b02 mg_configural/metric/scalar/strict (df 16/20/24/30), b07 LR + SB2001, oracle_meas d02_partial | est / se 1e-6 abs; fit 1e-6 rel; recompute 1e-8 rel | pass: df, npar, chisq, loglik, all 156 estimate/SE cells of the full sequence, MLR robust SEs, LR differences, partial chisq / df / LR, latent means; DEV-170-D01, DEV-170-D02 recorded |
| D03 | test_D03_configural_thresholds_vs_oracle_both_files, ..._only_a2_in_group_B_changes_between_files, ..._wu_estabrook_identification_is_documented_and_applied, ..._shift_appears_in_a2_intercept_of_group_B_not_in_other_items, ..._partial_release_of_a2_intercept_is_auditable, ..._binary_and_three_category_items_are_not_tested_like_continuous, ..._ordered_sequence_replays_exactly_in_fresh_r; negative controls (copy-only): ..._relabelled_group, ..._reversed_category_order_without_mapping, ..._single_remaining_category_is_refused; ..._reference_inputs_unchanged | oracle d03_ordinal_shift.json (per-group sample thresholds, a2 / B shift); WLSMV invariance tests: no independent reference | thresholds 1e-5 (PLAN WLSMV); unchanged items 1e-10; structural checks (no p value) | pass; invariance test statistics "R-replay verified only / no independent reference" |
| D04 | test_D04_structural_path_equality_vs_oracle, test_D04_latent_means_guard, test_D04_structural_family_refusals | oracle d04_group_structural.json (LR 14.775, df 1; Wald observed 13.726; beta A / B) | 1e-6 rel (tests), 1e-6 abs (beta) | pass (estimates of the two fits: DEV-170-D02, 1 cell 1.14e-6) |

## Deviations (also in PLAN.md)
- **DEV-170-D01** MLR scaled statistics: lavaan 0.7-4 YB-mplus scaling factors with the predeclared options
  (configural 1.003186, metric 1.005418, scalar 1.004953, strict 0.996850) match none of the oracle's variants
  (predeclared h1 structured / observed A1: 1.011819, 1.011410, 1.009839, 1.001715). Diagnosis only (no switching):
  lavaan with information expected + h1 unstructured gives 1.008535 = oracle `h1_unstructured_A1_expected`, so the
  oracle's structured-h1 computation (or lavaan's) differs; the MLR point estimates and robust SEs do match.
  Workstream cfa owns the scaled test (B02/B07) and should take this up with the oracle owner.
- **DEV-170-D02** lavaan default optimizer precision: 3 of 154 compared estimates (partial scalar `A =~ a2` 1.23e-6,
  `A ~1` in B 1.06e-6; D04 structural `X ~~ X` in A 1.14e-6) exceed 1e-6; all fit statistics agree within 1e-6
  relative. An optimizer change would alter every SEM fit (cross-group decision), so nothing was changed here.

## Findings worth knowing
- The oracle's D03 note expects a threshold-invariance test to reject for ordinal_shift. Under Wu & Estabrook
  identification it does not (8.93, df 12): with thresholds equal, a2's group-B intercept is freed and absorbs the
  uniform shift (+0.81, inside the independently computed threshold-shift range 0.72–0.88); the change appears at the
  intercepts step and disappears when `a2 ~ 1` is released. This is the reason the continuous sequence is not copied.
- Binary items: semTools' intercepts step has fewer df than the loadings step (re-identification), so the app refuses
  that comparison as not nested instead of reporting a test.

## Tests run (targeted, Windows venv, R 4.6.2, lavaan 0.7-4, semTools 0.5-10)
- `t_meas final1`: test_v170_meas_quality.py + test_v170_meas_invariance.py + test_v170_sem_infra.py +
  test_v170_oracle.py: **158 passed, 2 xfailed** (the two recorded deviations); log E:\sx_tmp\meas\final1.log.
  Replay tests added after it: `t_meas rp` 2 passed.
- Final `t_meas final2` (same four files + inherited test_v160_infra_d01.py, test_backward_compat.py): **178 passed, 2 xfailed**; log E:\sx_tmp\meas\final2.log.
- Red run on the v1.6.3 tree (E:\sx7_base, copies deleted afterwards, tree clean): both new files fail at collection
  (`No module named statexplore.analysis.sem`); log E:\sx_tmp\meas\red_base.log.
- pyflakes clean on the new modules and tests.

## Open items
- GUI (group A) wiring: call `invariance.run(session, ds, base_model, InvarianceSpec(...))`; show `tables(contract)`,
  the per-step `syntax`, `identification`, `inseparable` notes and comparison `reason`s; staleness via
  `invariance.result_current`. Results / R views / teaching (group E): the invariance script (`result.script`) is an
  exact replay; an educational route is not written here.
- FIML invariance (continuous, MLR/ML with missing = fiml) runs through the same code but has no independent
  reference for multigroup constrained models (B03 covers configural only); not separately verified.
- Strict ordinal invariance (theta) is implemented and refused under delta; not exercised against data in a test.

## Owner questions
1. Default ordinal parameterization for the sequence: delta (chosen; configural thresholds are then the marginal
   thresholds and checkable) or theta (needed for residual-variance equality)?
2. Latent-mean gate: at least two anchor items per factor (Byrne, Shavelson & Muthén 1989 convention). Confirm.
3. DEV-170-D02: accept lavaan's default nlminb precision (~1.2e-6), or pin a tighter optimizer (e.g. BFGS with a
   small reltol) app-wide via workstream cfa?

## Review round 1 (independent review E:\sx_v170_work\review170\D\REVIEW_D.md: HOLD)
Fixes on v170/meas (red = new tests run against the f5e2c53b source with this branch's tests: 6 failed; green below).
- **P1-1** endogenous factor intercepts: `invariance.latent_means()` reports latent means only for exogenous factors;
  a factor regressed on others is listed under `not_reported` ("its '~ 1' is a regression intercept, not a latent
  mean"); a model whose factors are all endogenous is refused. Units note follows the scaling for every family
  (marker -> "the marker item's scale"; std.lv / ordered -> reference-group factor SD). The note cites the actual
  comparison into the chosen step, or says the equal intercepts are imposed in the base model and not tested
  (structural family). `multigroup.summary()` separates `latent_means_estimated_in` (exogenous) from
  `factor_intercepts_estimated_in` / `endogenous_factors`; overview and per-group rows label "Y ~ 1 (regression
  intercept)". Tests: test_D04_endogenous_factor_intercept_is_never_a_latent_mean (d04 with intercepts equal),
  test_D04_all_factors_endogenous_gives_no_latent_means.
- **P2-1** binary items: latent means are refused when the comparison leading into the chosen step is unavailable
  (not nested / equivalent); the reason carries the step's `inseparable` notes. Test: assertion added to
  test_D03_binary_and_three_category_items_are_not_tested_like_continuous.
- **P3-1** the partial-release and D04 tests now assert that every estimate/SE mismatch above 1e-6 is one of the 3
  recorded DEV-170-D02 cells and below 1.3e-6 (an empty list also passes, for the BFGS pin at integration); the
  strict xfail stays.
- **P3-2** HTMT table has a `scale` column (latent-response scale (polychoric) for ordered items) and a note.
- **P3-3** cross-loadings: decision = show both. Columns renamed "composite omega (implied / observed
  denominator)"; new `omega_factor_only_implied` = (sum of the factor's loadings)^2 psi / w'Sigma w and a table column
  "omega, this factor's variance only (implied)"; a `composite_note` explains the composite value includes the other
  factor. b08_cross_loading: A 0.78622 composite / 0.71987 factor-only, B 0.79248 / 0.67027 (= the reviewer's values).
- **P4-1** always-true assertion replaced by `"inseparable" not in st["thresholds"]`.
- **P4-2** HTMT pairs record `negative_correlations`; the row note says absolute values were used and names the pairs.
- **P4-3** plain multigroup fits: overview row "latent means (exogenous factors) estimated in" and a note that this is a
  parameter listing, not a comparison (comparisons only through the invariance gate). For the GUI (group A): do not
  present those rows as mean comparisons.
- DEV-170-D01 / DEV-170-D02: unchanged (strict xfails kept; oracle fix assigned to group B; BFGS pin at integration).
  PLAN.md not touched further.
- Runs: red log E:\sx_tmp\meas\rv1_red.log (6 failed, 41 passed, 2 xfailed); `t_meas rv2` (meas + infra + oracle +
  test_v160_infra_d01 + test_backward_compat): **180 passed, 2 xfailed**, log E:\sx_tmp\meas\rv2.log. Reviewer probes
  p2_quality, p3_invariance, p4_population re-run unchanged except for the temp path (copies and logs in
  E:\sx_tmp\meas\probes): structural + intercepts now lists X only (marker units, "not tested in this analysis");
  binary latent means refused; D01 algebra unchanged; the wording scan hits are the same 7 negations as before.
