# Workstream cfa (v170/cfa, group B) — notes

Branch `v170/cfa` from dev/v170 9d976a9d; worktree E:\sx7_cfa.

## 0. Predeclarations (written and committed BEFORE the first app-vs-oracle comparison)

### 0.1 WLSMV NACOV: reading of the lavaan 0.7-4 source
Source read: the installed lavaan 0.7-4 namespace (r/library_v170, the archived binary of OWN-170-05), functions
deparsed with `deparse(get(f, asNamespace("lavaan")))` — `lav_samp_from_data`, `muthen1984`, `lav_m84_a11`,
`lav_m84_a21`, `lav_m84_a22` (no output of any fit was looked at for this reading).
- `lav_samp_from_data` sets `m84_numeric_bread <- "observed"` (or `"identity"` under `mimic = "Mplus"`) and calls
  `muthen1984(..., numeric_bread = m84_numeric_bread)` per group.
- In `muthen1984`, `inner = crossprod(SC)` (SC = casewise scores of thresholds [, slopes, variances], correlations),
  `a11 = lav_m84_a11(inner2, ...)`, `a21 = lav_m84_a21(...)$a21`, `a22 = lav_m84_a22(...)`,
  `WLS.W = B_inv %*% inner %*% t(B_inv)` with `B_inv` the inverse of the block-triangular A.
- The `"observed"` numeric bread is used ONLY for variables of type "numeric": `lav_m84_a11` takes
  `lav_m84_a11_numeric(fit[[i]])` only when `ov_types[i] == "numeric"`, otherwise the `inner2` block (outer products);
  `lav_m84_a21` uses `lav_m84_pair_obs_deriv` only when one of the pair is numeric (`num_i || num_j`), otherwise
  `crossprod(sc_cor, dx_th)` (outer products); `lav_m84_a22` uses `sum(sc_cor^2)` unless an observed diagonal was set
  (numeric pairs only).
- `NACOV = WLS.W * nobs`; DWLS weights `WLS.V = diag(1 / diag(NACOV))`.
**Conclusion:** for all-ordinal indicators (B04) lavaan builds the A matrix from information-identity outer products
of the casewise scores = oracle variant **`outer`** (`b04_ordinal.json` `wlsmv_variants.outer`). The app is compared
with `outer` only; `hessian` is not used. A mismatch would be a deviation recorded in PLAN.md.

### 0.2 lavaan options passed explicitly (PLAN.md "Predeclared reference variants")
- ML: `estimator="ML"`, `likelihood="normal"`, `information="observed"`, `h1.information="structured"`,
  `observed.information="hessian"`, `se="standard"`, `test="standard"`, `meanstructure=TRUE`.
- MLR: as ML with `se="robust.huber.white"`, `test="yuan.bentler.mplus"` (oracle variant
  `h1_structured_A1_observed`; robust SE vs `se_robust_huber_white_observed_bread`).
- Later changes (after the first comparison, recorded here): (a) ML and MLR adopt the integrator-accepted optimizer
  pin DEV-170-01 (`optim.method="BFGS"`, `control=list(reltol=1e-14)`; coordinator instruction). Before it (nlminb) B02
  ML estimates were 5.9e-8 from the oracle, after it 8.0e-9; both within 1e-6. (b) `se` / `test` are no longer passed
  for ML / MLR (they equal lavaan's estimator defaults, recorded in `lavaan_options`): repeating them broke group C's
  bootstrap refits that pass their own `se = "none"`. No numbers changed.
- WLSMV: `estimator="WLSMV"` (lavaan: DWLS, `se="robust.sem"`, `test="scaled.shifted"`), `parameterization` explicit
  (`"delta"` default; `"theta"` on request), `meanstructure=TRUE`; compared with the `outer` variant.
- `meanstructure=TRUE` for every route (decided before comparing): the specification asks for means / intercepts to
  be reported, and the oracle's reference models carry saturated intercepts (npar 19 single group). lavaan 0.7-4's own
  defaults (checked with `lavInspect(fit, "options")`, no estimates looked at) are meanstructure FALSE for
  single-group complete-data ML and MLR, information expected (ML) / observed (MLR), test
  "standard" + "browne.residual.nt.model" (ML) — hence every option is pinned.
- Comparison targets: ML SE = oracle `se_observed`; CI = `ci95_observed`; MLR SE = `se_robust_huber_white_observed_bread`;
  MLR scaled chisq / CFI / TLI / RMSEA = `mlr.scaling_variants.h1_structured_A1_observed`; AIC/BIC = `*_all_params`.

### 0.3 MLR Yuan-Bentler (mplus) scaling = DEV-170-03 (oracle correction; resolves meas DEV-170-D01)
Read after the mismatch was seen (so not a predeclaration; the app options were not changed). Source: lavaan 0.7-4
from r/library_v170, deparsed (`deparse(get(f, asNamespace("lavaan")))`; deparsed line numbers):
- `lav_test_yb` l.25 `lavoptions <- lav_test_change_options(lavoptions)` (no change here: information,
  h1.information and observed.information have one entry each); l.35-39 `e_inv <- lav_model_info(..., lavoptions =
  lavoptions, augmented = TRUE, inverted = TRUE)` = inverse of the h0 information under the user options
  (information = "observed", observed.information = "hessian": the h0 Hessian per unit); l.59-62
  `h1_options <- lavoptions; if (test == "yuan.bentler.mplus") h1_options$h1.information <- "unstructured"`;
  l.63-64 A1 / B1 from `lav_model_h1_info` / `lav_model_h1_info_firstorder` with `h1_options` (sample moments);
  l.66-70 `b0 <- lav_model_info_firstorder(..., lavoptions = lavoptions)`, `b0_group <- attr(b0, "B0.group")`.
- `lav_model_info_firstorder` l.32-37: `b0_group[[g]] <- t(delta[[g]]) %*% b1[[g]] %*% delta[[g]]` with b1 from
  `lav_model_h1_info_firstorder` under the user options; there (l.84-108) h1.information "structured" ->
  `implied <- lavimplied` (model-implied moments).
- `lav_test_yb_mplus_trace`: fg = n_g / N; trace_h1[g] = sum(b1 * t(solve(a1))); trace_h0[g] = fg * sum(b0_group[[g]] *
  t(e_inv)); trace_ugamma = sum(trace_h1 - trace_h0); c = trace_ugamma / df.
Derivation (first principles, Yuan & Bentler 2000 / Mplus MLR): c = tr(U Gamma) / df with Gamma estimated by the
first-order (B) information and U = W - W Delta (Delta' W Delta)^-1 Delta' W. lavaan splits tr(U Gamma) =
tr(A1^-1 B1) - tr(Delta' B1 Delta (Delta' A1 Delta)^-1) but substitutes, for the second inverse, the inverse of the
h0 information E under the user's information options (here the observed Hessian, which equals Delta' A1 Delta only
up to second-derivative terms of Sigma(theta)), evaluates the first term at the sample (unstructured) moments and the
B in the second term at the model-implied (structured) moments. The oracle's earlier variants used one h1 point and
(D'A1D)^-1 in both terms, so none of them is lavaan's statistic. Implemented in the oracle as
`semcore.yb_scaling_lavaan` (variant `lavaan_yb_mplus`, also for the scaled baseline and the B07 SB2001
differences); old variants kept and labelled. Check against lavaan: single 1.0073243162 (lavaan 1.0073243180),
configural 1.0031861951 (group D's reviewer: 1.003186195 from the same primitives; lavaan 1.003186153), all within the
1e-6 rel tolerance (section 3). Oracle self-test: the variant's h1 trace equals the unstructured variant's to 1e-12,
its h0 trace differs from every old variant, old variants are labelled.

## 1. What was done
- **Estimator options** (`sem/estimators.py`, delimited block): predeclared options pinned explicitly for ML / MLR
  (incl. DEV-170-01 optimizer pin, supersedes v170/path's ML lambda — merge resolved) and WLSMV
  (`parameterization`, `meanstructure`, `se="robust.sem"`, `test="scaled.shifted"`); WLSMV requires ordered
  indicators (`requires_ordered`). New options (non-base, hash-neutral at default): `parameterization`
  ("delta" | "theta"), `iter_max` (optimizer limit, used for the designed non-convergence).
- **Engine extension points** (`sem/engine.py`, small): `build_body(ctx, blocks=...)` (nested refits without
  blocks), `POST_FIT` hooks, "NOT INTERPRETABLE" title on the parameter table, one import line registering group B.
- **Output blocks** (`sem/fit_blocks.py`): `fit_full` (all fitMeasures + lavaan test list), `admissibility` (df,
  information eigenvalues, vcov, theta, cov.lv, cor.lv), `rsquare`, `residuals` (Bentler / cor residual correlations +
  z residuals), `implied`, `std_solution` (std.lv / std.all with SE and CI). `sem/modindex.py`: `modindices`
  (MI, EPC, sEPC; exploratory note; equality-constraint warning disclosed instead of raised).
- **Contract fields** (additive, schema stays `sx-sem-result/1`): `specification` (form one-factor / correlated /
  second-order / structural, markers or unit variance, cross-loadings, residual covariances, fixed / freed /
  equality-labelled parameters, constraints, means rule), `assumptions` (distribution + missingness text, excluded
  cases from the preflight), `fit_report` (standard / scaled / robust variants named, baseline, likelihood validity,
  unavailable metrics with reasons, zero-df -> no judgment), `admissibility` (convergence, df, information rank, vcov,
  negative residual / latent variances = Heywood with explanation, |r| >= 1, PD checks, lavaan post-check ->
  `interpretable`; failure lowers status to WARNING, message "NOT INTERPRETABLE ...", fail closed when the block
  errors), `ordinal` (probit, delta/theta, threshold order and category boundaries, binary items: one threshold,
  tetrachoric, never recoded; listwise disclosure, no pairwise, no FIML), `exploration` (EFA overlap). Tables:
  Admissibility (first), Fit statistics, R-squared, Thresholds, Modification indices (exploratory).
- **Refusals**: `sem.cfa.mixed_indicators`, `sem.cfa.bad_parameterization`, `sem.cfa.modification_*`,
  `sem.cfa.efa_*`, `sem.nested.*`; existing ids reused for ordinal FIML, design settings (cluster / weights /
  imputation never dropped), nominal.
- **Modifications** (`modindex.apply_modification`): only with `confirmed=True`, only from the slot's CURRENT fit and
  a row of its list; creates a new model version via `SemSlot.set_model` (undo keeps the old one; old result becomes
  previous), records MI / EPC and "data-driven" note in meta `modifications`.
- **Nested tests** (`sem/nested.py`): compatibility (same data content + view, same analysed rows SHA-256, grouping /
  group order, estimator, missing rule, scaling, parameterization, ordered / continuous treatment, observed variables,
  lavaan se / test / information, both interpretable, positive df difference), then one R run refitting both models:
  lavaan's NET check (`lavaan:::lav_test_net_pair`, internal, pinned 0.7-4) must confirm nesting (Python
  parameter-restriction check as fallback); `lavTestLRT` with method passed explicitly: ML "standard", MLR
  "satorra.bentler.2001", WLSMV "satorra.2000" + scaled_shifted (DIFFTEST-type). Python recomputation of LR / SB2001
  stored alongside; robust chi-squares never subtracted.
- **EFA -> CFA** (`sem/cfa_copy.py`): stored EFA pattern + suggestion (shown only), explicit assignment, every item
  assigned or explicitly excluded, cross-loadings explicit, no recoding; meta `efa_source` records EFA result id,
  data identity, items, pattern, case rows (stored score rows, else reconstructed in the same view) and the CFA data
  identity; after a fit `exploration` reports the overlap and warns when the same cases were used.

## 2. Files
src/statexplore/analysis/sem/{cfa.py, cfa_copy.py, fit_blocks.py, modindex.py, nested.py} (new);
sem/{engine.py, estimators.py, model.py} (delimited additive edits);
tools/oracle170/semcore.py (new variant `yb_scaling_lavaan`, DEV-170-03),
tests/fixtures/v170/oracle/*.json (regenerated, append-only), tests/test_v170_oracle.py (self-test);
tests/test_v170_cfa_oracle.py, tests/test_v170_cfa_routes.py (new); docs/v1.7.0/PLAN.md (DEV-170-03, DEV-170-B02);
docs/v1.7.0/WS_ORACLE_NOTES.md (DEV-170-03 note);
tests/test_v170_sem_infra.py (successor edits, see 5).

## 3. Tracker mapping (max abs diff unless "rel")
| Row | Tests | Reference | Tolerance | Result |
|---|---|---|---|---|
| A01 | routes::test_A01_* (3) | owner README / own data identity; copy-only filter split | exact | PASS: explicit copy, 1200 overlap warned; disjoint split 0 overlap, no warning; incomplete copy refused |
| B01 | oracle::test_B01_implied_matrix_all_entries | b01 entries (CSV + hand fractions) | 1e-10 | PASS 1.1e-16 (all 21 incl .56, .272; negative control .34) |
| B02 | oracle::test_B02_ml_* , _mlr_robust_*, _two_group_* | b02 (se_observed, robust observed bread) | est/SE/CI 1e-6, fit 1e-6 rel | PASS: est <= 1.4e-8, SE <= 1.8e-9, CI <= 1.8e-8, std.all/R2 <= 8.3e-9, fit <= 4.0e-7 rel; MLR SE 1.3e-9 |
| B02 | oracle::test_B02_mlr_scaled_test_vs_corrected_oracle_variant (5) | b02 `lavaan_yb_mplus` (DEV-170-03) | 1e-6 rel | PASS: single 1.8e-8, configural 1.4e-8, metric 3.9e-9, scalar 1.7e-11, strict 1.6e-7 (scaling, scaled chisq / p, scaled CFI / TLI / RMSEA, baseline) |
| B02 | oracle::test_B02_mlr_scaled_test_vs_predeclared_variant | h1_structured_A1_observed (not lavaan's) | 1e-6 rel | strict xfail as history (0.083 on scaled chisq) |
| B03 | oracle::test_B03_* (5) | b03 | as B02 | PASS: N 1080 (540/540) listwise, 1200 (600/600) FIML; est <= 1.2e-8, SE <= 1.4e-9, fit <= 6.3e-8 rel; MLR-FIML SE 9.6e-12; scaled FIML test: R-replay only |
| B04 | oracle::test_B04_ordinal_*, _scaled_shifted_*, _lavaan_nacov_* | b04 `outer` | 1e-5 | PASS: thresholds 4.4e-16, DWLS est 1.2e-7, NACOV/weights 9.1e-8 (hessian variant > 1e-4: neg. control), a/shift/trUG 8.3e-8 |
| B04 | oracle::test_B04_wlsmv_se_and_test_statistics_vs_outer | b04 `outer` | 1e-5 | DEVIATION DEV-170-B02 (strict xfail): SE 3.2e-4, chisq 5e-3, baseline 3.1 |
| B04 | routes::test_B04_theta_* | delta = theta equivalence; fresh-R replay | 1e-6 rel / exact | PASS (R-replay verified) |
| B05 | routes::test_B05_* (13) | refusal ids | exact | PASS: ordinal FIML refused (parse + engine, no R), mixed refused, empty declared level blocks (neg. control), binary undeclared refused, binary ordered = 1 threshold, codes kept |
| B06 | oracle::test_B06_* (4), routes::test_B06_factor_correlation_* | b06 (theta_x1 -0.28, df -1, rank-3 S) | 1e-6 | PASS: Heywood theta 1.2e-10 flagged not interpretable, df 0 no judgment; under-identified flagged; non-PD refused (no ridge / drop); iter_max 2 non-convergence flagged (no oracle value); |r| = 1.2 flagged |
| B07 | routes::test_B07_ml_lr_difference_vs_oracle | b07 lr_chisq | 1e-6 rel | PASS 1.4e-11 / 5.3e-12 / 7.3e-12 |
| B07 | routes::test_B07_mlr_sb2001_vs_corrected_oracle_variant | b07 sb2001 `lavaan_yb_mplus` | 1e-6 rel | PASS 1.6e-8 / 4.5e-9 / 2.6e-9 |
| B07 | routes::test_B07_mlr_scaled_difference_*, _wlsmv_difftest_route | Python recompute / R-replay | 1e-8 | PASS SB2001 = Python recompute, != naive subtraction; old-variant comparison strict xfail (history); WLSMV DIFFTEST: R-replay verified only |
| B07 | routes::test_B07_incompatible_*, _inadmissible_* | refusal ids | exact | PASS: other data / rows, listwise vs FIML, other estimator, wrong direction, NET-not-nested, inadmissible -> refused, no statistic |
| B08 | oracle::test_B08_* (5) | b08 | as B02 | PASS: second order est 2.9e-9, cross-loading 3.1e-9, residual cov 4.2e-9 (std.all of the residual covariance compared on the oracle's total-variance definition; lavaan's residual-correlation definition checked 1e-10), fit <= 8.0e-7 rel, LR without the parameter 2.8e-14 rel, second order = correlated first order (chisq, df 24) |

Every comparison writes its max diff to `<basetemp>/cfa_maxdiff.json` (last run: E:\sx_tmp\cfa\cfa_maxdiff.json).
Mutations: information "expected" -> 3 B02 tests fail; Heywood detection disabled -> B06 test fails (restored).

## 4. Tests run (targeted, Windows venv, R 4.6.2, lavaan 0.7-4)
- Before merging dev/v170: cfa_oracle + cfa_routes + sem_infra + test_v170_oracle: 171 passed, 5 xfailed
  (E:\sx_tmp\cfa\final_tests.log).
- Final (after merging dev/v170 0472d264 + 4c88f85d): SEM suites (cfa, infra, oracle, path, meas) 276 passed +
  6 strict xfails (DEV-170-03 history x4 incl. D01, DEV-170-B02 x1, plus D's own) with the one D01 failure of that
  run fixed afterwards (quality guard accepted only floats; rerun meas_quality + res_project: 19 passed); res 44
  passed; gui + register 71 passed. Logs E:\sx_tmp\cfa\final8_*tests.log.
- Earlier, after merging dev/v170 ef44e36e (v170/path) and the DEV-170-03 oracle correction: cfa_oracle + cfa_routes +
  sem_infra + test_v170_oracle + test_v170_path_models + _path_bootstrap + _register: 241 passed, 5 xfailed (the
  strict xfails: DEV-170-03 history x4, DEV-170-B02 x1), **2 failed in group C's test_v170_path_bootstrap.py**
  (E:\sx_tmp\cfa\final3_tests.log), see 6. Max diffs: E:\sx_tmp\cfa\cfa_maxdiff.json. Oracle regeneration log:
  E:\sx_tmp\cfa\regen.log (append-only check: no existing value changed in any of the 11 JSONs).
- `python -m statexplore --selftest --full`: OK incl. "CFA (lavaan 0.7.4, semTools 0.5.10): ok"
  (E:\sx_tmp\cfa\selftest.log).

## 5. Successor edits to inherited tests
- Group C (integrator decision 1): tests/test_v170_path_bootstrap.py::test_C07_unsupported_routes_are_refused_before_r
  accepts `sem.bootstrap.unsupported_route` or `sem.options.unsupported` for WLSMV on continuous paths (still refused
  before R: the `NoR` session raises if R is called); ::test_C07_seed_replay_is_identical_and_counts_recorded expects
  the meanstructure intercepts `m ~1`, `y ~1` in the bootstrapped parameter list (count grows).
- Group D (integrator decision 2): tests/test_v170_meas_invariance.py: strict xfail of
  test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6 removed (DEV-170-D02 resolved by DEV-170-01; tolerance
  unchanged); the DEV-170-D01 old-variant xfail reason updated to "history"; new
  test_D02_mlr_scaled_difference_vs_corrected_oracle_variant (lavaan_yb_mplus, 1e-6 rel).
- Merge integration fixes in other groups' code (minimal, marked "v170/cfa merge"): sem/invariance.py ordered steps
  drop the `parameterization` argument from `E.lavaan_args` because the invariance spec sets it itself (otherwise
  lavaan stops: duplicated argument); sem/quality.py muffles only lavaan's "modindices ignores equality constraints"
  warning in its cross-loading check (it turned every equality-constrained CFA into a WARNING; the note is disclosed
  by the modindices block). Group C's bootstrap draw indices moved by the two intercepts (0, 1, 2, 7, 8).
  tests/fixtures/v170/oracle_meas/d02_partial.json regenerated with tools/meas170/case_d02_partial.py because
  semcore.py changed (DEV-170-03): only its provenance hashes changed (checked field by field).
- After merging dev/v170 0472d264 (gui) and 4c88f85d (res): successor edits
  tests/test_v170_gui_review1.py::test_R1_G2_estimator_switch_never_changes_fiml_silently (WLSMV on continuous items
  is now refused, previous model kept) and tests/test_v170_res_review1.py::test_RV1_P2_robust_fit_sentence_names_every_variant
  (with the fit_full block present the robust variants are named "(robust)"; fallback only without a robust value).
  sem/quality.py `ave_standardized` returns None when a standardized loading is NA (a negative latent variance in the
  old-project fixture of test_RES_E02 crashed the parser and so the whole fit; the fit is flagged inadmissible).
- tests/test_v170_sem_infra.py::test_ENG_ml_cfa_end_to_end: npar 13 -> 19 and free-parameter count 13 -> 19 (count
  grows: meanstructure pinned TRUE adds the 6 intercepts); table list compared as the ordered subsequence of the
  three infra tables (table list grows). Nothing else changed.

## 6. Open items / for the integrator and other groups
- Integrator decisions applied (2026-12-24, before the independent review): pin kept (meanstructure = TRUE, early
  WLSMV refusal); successor edits in group C's tests (see 5); dev/v170 a2178d28 (v170/meas) merged; DEV-170-D02
  resolved by DEV-170-01 (xfail removed), DEV-170-D01 pointed at DEV-170-03 (old-variant xfail kept as history, new
  comparison with `lavaan_yb_mplus`).
- DEV-170-B02 (PLAN.md): owner / oracle decision on the WLSMV SE / N-1 convention (the same kind of source reading as
  DEV-170-03 would settle it).
- `nested.py` uses lavaan's internal `lav_test_net_pair` (pinned 0.7-4; a lavaan upgrade must re-check it).
- Holdout-based confirmation (CFA on the holdout part) is not offered by the SEM preflight (uses the train view); the
  exploration warning recommends new or held-out cases.
- Not done: GUI surfaces (group A), report texts / teaching (group E) for these blocks.

## 7. Owner questions
1. DEV-170-03 was applied as an oracle correction on integrator instruction (new variant, old ones kept): please
   ratify.
2. WLSMV: the oracle's SE / test-statistic convention (N vs N-1, sandwich) differs from lavaan's; ask the oracle
   workstream to add lavaan's convention from a source reading, or keep "R-replay verified only"?

## Review round 1 (independent review B: HOLD; E:\sx_v170_work\review170\B\REVIEW_B.md)
| Finding | Fix | Test (red before / green after) |
|---|---|---|
| P2-1 inherited assertions swallowed by a comment (test_v170_sem_infra.py:521) | comment moved to its own line; `chisq > 0`, `0 <= cfi <= 1`, `rmsea >= 0` live again | test_ENG_ml_cfa_end_to_end |
| P2-2 / DEV-170-B02 WLSMV convention undisclosed, no reference | `information.bread = "observed"` pinned in the emitted WLSMV call; `lavaan_options` now also records information.bread, h1.information, observed.information; oracle variant `lavaan_wlsmv_observed_bread` + oracle self-test; old xfail replaced | test_B04_wlsmv_se_and_test_statistics_vs_lavaan_convention_variant (SE/CI/indices 6.4e-6 abs, chisq 2.4e-7 rel), test_v170_oracle::test_b04_lavaan_convention_variant_self_consistent |
| P3-1 non-convergence explained only by lavaan's wording; "descriptive" judgment for not-interpretable fits | the fail-closed branch keeps B's convergence check and `NONCONV_TEXT`; `fit_report.judgment = None` with a "Not interpretable" note whenever `interpretable` is False | test_B06_designed_nonconvergence_flagged (asserts B's text), test_B06_factor_correlation_out_of_range_flagged (df > 0) |
| P3-2 non-positive SB2001 cd shown silently | refusal `sem.nested.negative_scaling` (no statistic shown) | test_B07_non_positive_sb2001_scaling_is_refused |
| P4 nested wording | rows differ vs same rows split differently are named separately | test_B07_grouping_difference_is_named |
| P4 equality caveat hidden from D's cross-loading prompts | D's block records the muffled warning; the "Cross-loading prompts" note says the indices ignore equality constraints | test_B02_one_factor_fixed_free_and_equality_constraints |
| P4 EFA overlap needed identical content | cases matched by row of the imported data when the imported row count is unchanged (values edited); conservative: a different file with the same row count is also warned | test_A01_overlap_still_warned_after_a_value_edit |
| P4 self-adjusting successor edit | res test now requires "(robust)" and that lavaan's robust values exist | test_RV1_P2_robust_fit_sentence_names_every_variant |
| P1-1 / P2-3 | assigned to integ; `admissibility.interpretable` + `admissibility.reasons` documented in SEM_API.md section 10 | - |

WLSMV source reading (lavaan 0.7-4, deparsed): `lav_model_objective` DWLS/WLS group fx = 0.5 (n_g - 1)/n_g * sum
w (s - sigma)^2 (lines with `0.5 * (lavsamplestats@nobs[[g]] - 1)/lavsamplestats@nobs[[g]]`), `lav_model_test`
chisq = fx * 2 N; `lav_model_grad` DWLS group_dx = -Delta' W_d (s - sigma) weighted by group_w = (n_g - 1)/N;
`lav_model_info_observed` -> `lav_model_hessian` = numerical Jacobian of that gradient (bread when
information.bread = "observed"); `lav_model_vcov`: n = ntotal - ngroups for non-ML estimators; `lav_fit_rmsea`:
sqrt(max((X2/N)/df - c/N, 0)) sqrt(G), scaled-shifted with X2 = T_ss. Hence E = (N-1)/N [Delta'W Delta - sum w e
d2 rho], V = E^-1 Delta'W Gamma W Delta E^-1 / (N - 1) (single group), implemented in `wlsmv_lavaan`.

Round 1 runs: red - each new / changed round-1 test failed on the previous source (src stashed; E:\sx_tmp\cfa\red_r1.log
and the per-test runs); green - all 18 tests/test_v170_*.py: 397 passed, 5 xfailed (all strict, all DEV-170-03
history: 4 cfa + 1 meas), 0 failed (E:\sx_tmp\cfa\round1_all.log).
