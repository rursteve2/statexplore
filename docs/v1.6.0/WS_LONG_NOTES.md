# Workstream F (long) - within-between, growth, spline / nonlinear growth and residual covariance (L06-L08)

Branch `v16/long` from dev/v160 29ec016. Builds on workstream E's structured model (`analysis/model_builder.py`
`StructuredModel`, `analysis/mixed_struct.py`); `MixedSpec` is unchanged. Registration: `extensions/ws_long.py`.

## Contracts pinned (before the comparisons; CONTRACTS.md section 5 + choices left open there)

**Common.** Sample: listwise complete cases on every model variable (including the declared time and subject) after
the view's filters; analysed row ids stored. New kind `mixed_longitudinal` (typed schema 0.12) for every structured
model that carries a growth / residual / within-between / level-2 / nonlinear field; plain structured models keep
kind `mixed_structured` and byte-identical stored layouts (the new `StructuredModel` fields are omitted from
`to_dict()` at their defaults). Explicit contrasts L b: SE sqrt(L V L') from the full fixed-effect covariance; df by
the model's df method: Satterthwaite / Kenward-Roger via `lmerTest::contest1D` (lme4), `mmrm::df_1d` (mmrm), Wald z
(GLMMs and every nlme engine; no invented df). CI with the same df.

**L06 within / between.** Decomposition only from D04 derived variables (`center_within`, `group_mean` or
`between_grand`) with recorded eligible rows and grand-mean weighting; declaration `{x, within, between, group,
param}`. `param = "wb"`: within = b_w, between = b_b, contextual = b_b - b_w; `param = "mundlak"` (x and xbar
entered): within = b_x, contextual = b_xbar, between = b_x + b_xbar. Both components must come from the same source,
group and eligible rows and enter as main effects; the group must be a random-block grouping (or the residual
subject) - else `l06.wb.inconsistent`. A centred variable whose recorded sample differs from the current rows
(D04 `d04.center.stale_sample`, e.g. a filter added after centring) -> `l06.wb.recentered_subset` (never
recomputed). D04 semantics apply: with an eligibility window the analysed rows must be that window (view filter).
The between component and every declared level-2 predictor must be exactly constant within the group on the analysed
rows (tolerance 0): `l06.l2_not_constant`, or `l09.l2_varies_within` (E's id, reused) when the variable is in an
interaction. Components in interactions: flag `l06.wb.conditional`. The result records per declaration the
operation, weighting, eligible rows, sample digest, n eligible observations and n analysed.
`make_wb_variables(..., confirmed=True)` creates the D04 pair only after the user's confirmation.

**L07 growth.** Declared numeric time with units and origin (`l07.time.undeclared` otherwise; never row order; the
time variable may not also enter uncoded). Bases are model tokens whose code carries their constants
(`analysis/long_basis.py`): linear (t - o), quadratic (t - o), (t - o)^2 with default origin = mean analysed time to 6
significant digits (AUD19-04), continuous piecewise (t - o) + (t - k)_+ per knot (continuity by construction). Slope
per segment = derivative at the segment midpoint (= b_t + hinge coefficients passed); change at a knot = right minus
left derivative; derivative at a knot reported from both sides. Derivatives L b with L = dx(t)/dt (exact basis
derivatives, product rule for interactions). Curve values / profile differences only at declared times inside the
analysed range and declared profiles of every other predictor inside its observed values (`l07.extrapolation`);
knots strictly inside the analysed range and enough distinct times (`l07.knot_outside_range`); duplicate
(subject, time) -> `l07.duplicate_time`. The GUI pre-fills (visibly) one profile per level of the first categorical
time-varying predictor with other predictors at reference level / analysed mean.

**L08.** Splines: `splines::ns` / `splines::bs` with explicit knots and boundary knots (default boundary = analysed
range, stored in the token, never recomputed). In R every basis token is a script-defined function `sx_B_<hash>(t)`
with full-precision constants; the Python basis reproduces R's ns / bs to 2e-16 (Householder complement as
`qr.qty`).
Residual covariance (Gaussian only, `l08.resid.non_gaussian`): occasions = distinct analysed time values (sorted).
Engines (never substituted): no random effects -> `mmrm` (cs, csh, ar1, ar1h, toep, us; car1 = `sp_exp` on actual
times) with Satterthwaite (default) / Kenward-Roger (REML; adjusted covariance `beta_vcov_adj`) / z; heterogeneous
independent variances -> `nlme::gls` varIdent (z); one subject random block (intercept, optional slopes) with ar1 or
car1 residuals -> `nlme::lme` corAR1 on the occasion index (equal spacing required) / corCAR1 on the actual times (z).
Refusals: lag structures on unequal spacing `l08.resid.ar1_irregular` (alternative car1); US needs every occasion pair
in >= 5 subjects and more subjects than occasions `l08.resid.us_sparse`; per-occasion parameters (csh, ar1h, hetero,
toep) need >= 5 subjects per occasion `l08.resid.sparse_occasion`; RE + cs/csh/toep/us `l08.resid.unidentified_combo`;
other RE + residual combinations `l08.resid.combo_unverified`; duplicate times `l08.resid.duplicate_time`;
Satterthwaite / KR on nlme `l08.df.unavailable`; post-fit options of the structured workspace (predict / VPC /
influence / custom contrasts) with nlme / mmrm `l08.option.unsupported`; missing time `d03.time.row_order_inferred`.
The fitted residual matrix over the occasions and its minimum eigenvalue are reported; not PD -> check
`[l08.resid.not_pd]`, inference withheld. Residual covariance tables are separate from the random-effect table.
Nonlinear: `nlme::nlme` SSasymp (Asym, R0, lrc) / SSlogis (Asym, xmid, scal), parameters ~ 1, random effect on Asym
only, start values `stats::getInitial` on the analysed rows (recorded table), ML only, Wald z; everything else
`l08.nonlinear.generic`; REML `l08.nonlinear.reml_unverified` (OWN-160-09, evidence below). Fixed-curve values and
derivatives at declared times with delta-method SE (analytic gradients, checked against a 5-point stencil).

**Recorded deviations from package-default stopping rules** (red / green: `E:\sx_v160_work\long\redgreen\L08_convergence_controls.md`):
mmrm `mmrm_control(optimizer_control = list(factr = 1e5, pgtol = 0))` (default optimizer sequence; L-BFGS-B stopped
3.2e-6 log-lik short on PF116 us); nlme nonlinear `nlmeControl(tolerance 1e-8, pnlsTol 1e-8, msTol 1e-10, maxIter 500,
pnlsMaxIter 100, msMaxIter 500)` with an explicit, recorded refit at pnlsTol 1e-4 when PNLS step halving fails (SSlogis).
Integrator to confirm (stopping rules, not different optimizers).

**Declared tier deviation (nonlinear, before the app comparison):** nlme reports the Lindstrom-Bates approximation,
which has no optimised objective (the reported log-likelihood depends on the stopping point), so OBJ is replaced by
PAR vs an independent LB implementation plus logLik abs 1e-5. The exact marginal ML (the model is linear in the
random asymptote) differs from LB by 0.026 log-lik units on PF116 asymp: the route is labelled "Lindstrom-Bates".

## Per-requirement status

| Id / route | Status | Evidence |
|---|---|---|
| L06.wb.within_between / contextual / weighting_declared | DONE | test_v160_long_fit.py::test_L06_within_between_vs_oracle_and_native[W1..W6] (PAR + OBJ vs numpy GLS oracle, native lmerTest, CF contrast algebra) |
| L06.wb.mundlak | DONE | [W3_mundlak_reml] |
| L06.wb.glmm | DONE (CONDITIONAL; native glmer only) | ::test_L06_wb_glmm_link_scale_vs_native |
| L06.refuse.l2_not_constant / recentered_subset (+ l09.l2_varies_within check) | DONE | test_v160_long_refusals.py::test_L06_* , ::test_L09_level2_moderator_varying_in_interaction_refused |
| L07.growth.linear / quadratic.centered / piecewise.one_knot / two_knots / derivative / prediction.time_grid | DONE | ::test_L07_L08_growth_vs_oracle_and_native[G1..G7], ::test_L07_piecewise_continuity_and_slopes_identity; conditional curves = stored traces (plots) |
| L07.refuse.duplicate_time / extrapolation / knot_outside | DONE | test_v160_long_refusals.py::test_L07_* |
| L08.growth.spline.natural / bspline | DONE | [G5_ns_ri_reml] (basis-invariant REML logLik, curves, derivatives), [G6_bs_ri_ml] |
| L08.resid.cs / ar1.discrete / car1.continuous / heterogeneous / ar1h / csh / toeplitz / unstructured / lme.ri_plus_ar1 | DONE | ::test_L08_residual_covariance_vs_oracle_and_native[C1..C15] (OBJ + PAR vs numpy multivariate-normal oracle, native mmrm and nlme second engine), ::test_L08_us_kenward_roger_vs_native |
| L08.nonlinear.ssasymp / sslogis | DONE (ML); REML REFUSED-with-reason (OWN-160-09) | ::test_L08_nonlinear_vs_independent_lindstrom_bates[N1,N2]; refusal test |
| L08.refuse.* (ar1_irregular, us_sparse, unidentified_combo, nonlinear_generic, duplicate_time) | DONE | test_v160_long_refusals.py |
| L09 | E's contrasts reused; level-2 constancy check added here | - |
| T01-T04, SIM16 | DONE | see Teaching section |

Tests: see the final run at the end (132 passed across the five long test files + hooks).

## Oracles and fixtures

- `tests/fixtures/v160/PF115_within_growth` (seed 115001) and `PF116_covariance` (seed 116001), committed in
  c330fe3 before any app run: generators, CSVs, `expected_oracle.json` (numpy oracle `tests/v160_long_oracle.py`:
  GLS (RE)ML with structured V(theta), numerical Satterthwaite df, truncated-power natural spline and Cox-de Boor
  B-spline bases, Lindstrom-Bates fixed point), `reference_r.json` (native lme4/lmerTest, mmrm, nlme second engine).
  Oracle vs native agreement before the app runs: in the fixture READMEs.
- Append-only addenda (disclosed in the READMEs): PF115 `reference_addendum.R` (W7 GLMM on its own rows; the original
  reference dropped y-missing rows), PF116 `expected_addendum*.py` (nonlinear curve SEs with the LB covariance; then
  5-point stencils - the nested 2-point differences lost digits; the app's analytic gradient was confirmed).
- Not compared (declared in the README before the comparison): W6 Satterthwaite df (near-boundary random slope, df
  unstable between oracle and lmerTest), ns coefficients (basis differs; compared on curves / derivatives /
  basis-invariant REML logLik).

## GUI surfaces

New sidebar page "Longitudinal Growth & Covariance" (GUI_PAGES, after "Structured Mixed Models";
`gui/pages/long_builder.py`): growth builder (time / units / origin / form / knots / covariates / time-varying
effects / random part / residual structure), within-between builder (D04 pair created after a confirmation dialog;
wb / Mundlak), nonlinear curves; visible pre-filled estimation and inference (only the offered choices per engine);
preview (syntax, equation, requested contrasts), refusals with id / reason / alternative, result tabs with plots built
only from stored values (`viz/long_viz.py`: individual traces with conditional fitted values and the fixed curve per
profile, fixed curve at declared times with CI, between / within scatter with the model slopes). Panel types
registered via VIZ_ADAPTERS. Analysis Builder spec `mixed_longitudinal` (growth / residual structure, declared times).

## Files touched outside the new modules (merge risk)

- `analysis/model_builder.py` (E): `StructuredModel` fields `growth`, `residual`, `wb`, `level2`, `nonlinear`
  (omitted from `to_dict()` at defaults), `variables()` adds declared time / subject / level-2 groups, growth tokens in
  `Tok.text`, `_r_tok`, new `tf_values` (design values, random-slope variation check), `engine_for` branch (mmrm / gls
  / lme / nlme), `check()` allows no random block with a residual structure, accepts the four engines when forced,
  and calls `long_struct.check`.
- `analysis/mixed_struct.py` (E): `StructOptions.long`; `validate` refuses structured-workspace post-fit options with
  nlme / mmrm (`l08.option.unsupported`) and evaluates the declared contrasts before any fit; `build_script` delegates
  to `long_struct.build_script` for the four engines and adds basis functions / contrast tables / trace data for lme4
  longitudinal models; `run` uses kind `mixed_longitudinal`, engine packages and `long_struct.post`.
- E's tests run after the change: test_v160_mixed_builder.py, _lmm.py, _pred.py, _glmm.py, _compare.py, _educode.py,
  _teach.py all pass; test_v160_infra_hooks.py passes.

## Open issues / owner or integrator items

1. **Pre-existing on dev/v160 29ec016:** `extensions` refuse to start the MainWindow: GUI_PAGES "Scale Development" is
   registered by both `ws_infra` and `ws_reliability` (ExtensionError). Every MainWindow test errors
   (test_v160_mixed_gui.py, test_v160_infra2_gui_inventory.py, ...). My GUI tests host the page on its own AppState;
   the inventory / window-fit tests (`test_a6_gui.py`) must be rerun after the integrator resolves the collision.
2. New refusal / flag ids not in the roster (register in the kit): `l06.wb.inconsistent`, `l06.wb.conditional` (flag),
   `l07.time.undeclared`, `l08.resid.combo_unverified`, `l08.resid.sparse_occasion`, `l08.resid.non_gaussian`,
   `l08.resid.not_pd` (flag), `l08.df.unavailable`, `l08.nonlinear.reml_unverified`, `l08.option.unsupported`.
3. OWN-160-09 application: L08 nonlinear REML ships as a typed refusal (evidence: nlme REML fixed effects equal the
   ML ones; sigma^2 ratio 0.68243 / 0.67674 = 1.008403 = 360 / 357 = N / (N - p)).
4. Convergence-control deviations (above) - integrator to confirm.
5. L11 comparisons (E) do not cover residual-structure differences: `mixed_struct.compare` refuses them as "not nested"
   (no wrong test is run); comparing covariance structures by AIC / BIC on the same rows is available from the Model
   fit tables only.
6. Not implemented: Johnson-Neyman (L09, E), marginal predictions for GLMM growth curves (curves are on the link
   scale, labelled), RE + heterogeneous residual variances, ante-dependence structures.

## Proposed kit / ATA / PF checks

- PF115: 13 cases (OBJ / PAR / native) + refusal set; PF116: 14 covariance cases + KR + 2 nonlinear cases.
- ATA: no inherited table changed (no ATA contract references the structured / longitudinal kinds); the new kind needs
  an adapter case on the Fixed effects / contrast tables.
- Kit: route rows for the extra ids above; the GUI inventory must list "Longitudinal Growth & Covariance".

## Teaching (T01-T04)

- T02 SIM16 within / between effects with sign reversal (`teaching_library/sim_long.py`, registered at the end of
  `simulate.py`, SIM_IDS hook): closed forms (within beta_w; slope of the person means (beta_b s_b^2 + beta_w s_w^2/m) /
  (s_b^2 + s_w^2/m); pooled (beta_w s_w^2 + beta_b s_b^2)/(s_w^2 + s_b^2), contextual beta_b - beta_w) checked against
  native R for 6 settings at 1e-10 (PF127_long_teaching/sim16_reference.R); documented draw order rebuilt exactly; MC
  within and person-mean slopes within 4.5 MCSE; the pooled slope is shown as a large-sample value only (biased in
  finite samples, ~7 MCSE). Boundaries and parameter-dependent notes (sign reversal, s_b = 0, beta_w = beta_b, small m).
- T01 lessons `method.L06/L07/L08.json` (four levels), routes `long:*` (TEACHING_ROUTES hook) and
  `registry:mixed_longitudinal?*`; 14 exercises (`exercises/groupLONG.json`) with independently checked answers,
  7 references, 12 glossary terms (append-only, bytes / CRLF kept), manifest regenerated (186 files).
- T03 worked examples ex.W06 (within-between with opposite signs), ex.W07 (piecewise recovery, Analysis Builder
  `mixed_longitudinal`), ex.W08 (AR(1) residuals via mmrm, Analysis Builder) - named ex.W* because E's test selects every
  `ex.L*` example; PF127_long_teaching keeps the ex.L* keys (README). Production route vs native R, rel 1e-4.
  ex.W06 needs the D04 derivation first: `run_example` is wrapped at the end of `examples.py`.
- T04 `export/edu_code_routes/long_struct.py` (EDU_CODE_ROUTES hook): route `mixed_longitudinal` EXACT_EQUIVALENT,
  15 cases (lmer growth / spline KR / within-between, glmer Mundlak, mmrm ar1 / us KR / csh ML / toep / sp_exp, nlme gls
  varIdent, lme RI+AR1, lme RS+CAR1, nlme SSasymp / SSlogis) identical at 17 digits in a fresh --vanilla Rscript;
  curve / derivative tables and plots listed as omitted from the concise code.
- Bug found by T04 and fixed: nlme::lme with a growth-basis random slope (functions in the random formula are not
  found by nlme) - slopes now enter as prepared columns.
- Tests: `tests/test_v160_long_teach.py`, `tests/test_v160_long_educode.py`. Pre-existing failures in inherited
  teaching tests (not caused here; integrator ruling needed as for E): `test_v150_teach_examples.py::
  test_T06_dataset_generator_is_byte_pinned[...]` (looks only in the v1.5 fixture folder; the 3 new datasets fail the
  same way), `::test_T06_shipped_expected_equals_native_R_reference` (any v1.6.0 example addition),
  `::test_T06_every_registry_analysis_has_a_worked_example` (10 agreement keys).

Final run (one pytest): test_v160_long_fit / _refusals / _gui / _teach / _educode + test_v160_infra_hooks: 132 passed.
