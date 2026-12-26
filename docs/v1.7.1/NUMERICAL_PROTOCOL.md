# v1.7.1 numerical protocol (tracker V171-06 to V171-10): predeclaration

Committed BEFORE any reference value of this round was computed and before any comparison with the application. Changes
after this commit are append-only entries in "Deviations" (dated, original result kept). No tolerance is widened.

Categories, never mixed: **independent** = NumPy / SciPy code (`tools/oracle171`) from the published formulas and the
model definition, no lavaan / semTools / statexplore import and no value taken from their output; **app** = the
application's own route (`sem.engine.fit`, `sem.invariance.run`, bundled R 4.6.2, lavaan 0.7-4, semTools 0.5-10);
**same-engine replay** = the recorded R script run again. A replay is not evidence of independent verification.

## 1. Inputs (SHA-256)
| File | SHA-256 | Use |
|---|---|---|
| v170/inputs/continuous.csv (approved) | 277f2f290067938a78c2eeef5480f0f313f6e04951e6d40032efec66d1495e1f | robust indices, complete data |
| v170/inputs/missing.csv (approved) | a646e6a35ffabf32d750d8b157652f996bb6e80a4766d3ab08334b12b1edec90 | FIML |
| v170/inputs/ordinal.csv (approved) | bddc25719976574991615de8c7a6f6ae70cd82133b2f54822924a11944da0d82 | ordinal |
| v170/inputs/ordinal_shift.csv (approved) | 3a9eca59343a4fec2a8a06121d6b703f5ea574d684a6253def6f2a678385ccfb | ordinal |
| v171/num/inputs/num_fiml.csv (synthetic, seed 1710601) | 5432081a7a300af1e3f3680b424a6137bd8343c2da83659cb73aa9a179734c21 | FIML; its complete rows = listwise robust |
| v171/num/inputs/num_ordinal.csv (synthetic, seed 1710902) | a6659a996857aece799565aa6a4e50d534bb4e239e5160329d79127bba5207b7 | ordinal |

Paths are below `tests/fixtures/`. The approved copies are byte-identical to the owner's handoff files. Why two synthetic
files: the approved files have equal groups, one missing pattern and near-perfect fit, so a wrong group weight, pattern
weight or robust correction would stay invisible (CFI = 1, RMSEA = 0 whatever the correction). `num_*` have unequal
groups (350 / 520; 400 / 650), many missing patterns, skewness and omitted parameters (`tools/oracle171/make_inputs.py`).

Model everywhere: `A =~ a1 + a2 + a3; B =~ b1 + b2 + b3`, grouping `group` (A, B), reference group A.

## 2. Conventions (each fixed now)
**C1 FIML.** Casewise normal loglik of the observed variables, divisor N; chi-square = 2 (l_sat - l_model); l_sat = the
unrestricted FIML solution per group; baseline = free means and variances per group; ML SE = inverse of minus the Hessian
(observed information); MLR SE = Huber-White sandwich H^-1 (sum s s') H^-1. Steps: configural; metric (loadings);
scalar (+ intercepts, latent means free in B); strict (+ residual variances); marker scaling. Arbuckle (1996); Yuan &
Bentler (2000). RMSEA uses N and sqrt(G) (Steiger 1998); 90% CI by inversion of the noncentral chi-square. SRMR: Bentler
form with means, sample moments = the unrestricted FIML moments, group values weighted by n_g / N.
**C2 scaled test with FIML (DEV-170-01 / DEV-170-03).** T / c, c = [sum_g tr(A1_g^-1 B1_g) - tr((-H)^-1 sum s s')] / df:
A1_g = OBSERVED information and B1_g = cross-product of casewise scores of the saturated model over the missing patterns,
per observation, both at the UNRESTRICTED (h1 unstructured) FIML moments; H and s = Hessian and casewise scores of the
fitted model at its estimates (Yuan & Bentler 2000, the Mplus MLR form of Asparouhov & Muthen 2005). With complete data
A1 observed = expected and this is the v1.7.0 variant `lavaan_yb_mplus`. Same formula for the baseline. Scaled CFI / TLI:
standard formulas on scaled statistics; scaled RMSEA: sqrt(G (T / c / df - 1) / N), CI by inversion with chi-square T and
c df degrees of freedom (Satterthwaite-type reading, lavaan 0.7-4). Difference test: Satorra & Bentler (2001),
cd = (df0 c0 - df1 c1) / (df0 - df1).
**C3 robust indices, complete data MLR** (Brosseau-Liard, Savalei & Li 2012; Brosseau-Liard & Savalei 2014):
CFI = 1 - max(T - c df, 0) / max(T - c df, T_b - c_b df_b, 0); TLI = 1 - (T - c df) df_b / ((T_b - c_b df_b) df);
RMSEA = sqrt(G max(T / (N df) - c / N, 0)); CI: lambda bounds from T / c on df, RMSEA bound = sqrt(G c lambda / (N df))
(Li & Bentler 2006).
**C4 robust indices with FIML** (Zhang & Savalei 2023, FIML-C): T replaced by T_C = the complete-data normal discrepancy
(times N) between the unrestricted FIML moments and the moments implied at the FIML estimates; c_C = tr(W_c Q Gamma Q') /
df, Q = I - D (D' W_m D)^-1 D' W_m, W_m = saturated observed FIML information, W_c = complete-data normal-theory weight,
both at the unrestricted FIML moments, weighted by n_g / N. MLR (their V3): Gamma = W_m^-1 J W_m^-1 with J the first-order
information. ML (V6): Gamma = W_m^-1. Derivation: the residual moments are Q(s - sigma0) to first order, so the
expectation of T_C is tr(W_c Q Gamma Q'). Same for the baseline; then the C3 formulas.
**C5 WLSMV** (DEV-170-B02 conventions, multigroup): thresholds and polychorics per group; NACOV per group with the outer-
product A matrix (Muthen 1984); W_g = diag(NACOV_g)^-1; T = sum_g (n_g - 1) e_g' W_g e_g over thresholds and correlations;
U-Gamma with weights n_g / N, expected information; scaled-shifted a = sqrt(df / tr((U Gamma)^2)), b = df - a tr(U Gamma)
(Asparouhov & Muthen 2010); SE: observed (Hessian) bread with weights (n_g - 1) / N, meat sum (n_g / N) D' W Gamma W D,
divisor N - G. Baseline: thresholds free, correlations 0. RMSEA (standard and scaled-shifted) sqrt(G max(T / (N df) - 1 / N,
0)). SRMR: off-diagonal correlation residuals, divisor p (p + 1) / 2 (lavaan's categorical "srmr"), weighted n_g / N.
**C6 identification: Wu & Estabrook (2016)**, unit-variance factors. Group A: intercepts 0, factor means 0, variances 1,
scale 1 in every step. Group B: configural - as A; thresholds equal (Prop. 4) - intercepts and response scales free;
+ loadings (Prop. 7) - factor variances free; + intercepts (Prop. 11) - intercepts 0, factor means free; + residuals
(Prop. 15; theta only) - residual variances 1. delta: scale = diagonal scaling factor, 1 / SD(y*); theta: residual
variance, scale 1 / sqrt(diag(L P L') + theta). Expected npar 62 / 50 / 46 / 42 / 36 with five categories.
**C7 WLSMV difference test** (Satorra 2000; scaled-shifted as Asparouhov & Muthen 2010, "delta" restriction matrix):
A = orthogonal complement of pinv(D1) D0, D = moment Jacobians of the less / more restricted model at their own estimates;
P = sum f_g D1' W D1; M = P^-1 A' (A P^-1 A')^-1 A P^-1; K = sum f_g D1' W Gamma W D1; tr1 = tr(M K), tr2 = tr((M K)^2);
a = sqrt(m / tr2), b = m - a tr1, T_d = a (T0 - T1) + b on m df.
**C8 robust indices, WLSMV** (Savalei 2021; "catML-DWLS"): T = N-weighted normal-theory discrepancy of the polychoric
matrix and the model correlation matrix at the DWLS estimates; c = tr(V Q Gamma Q') / df with V = normal-theory weight of
the correlations at the model-implied matrix, Q as in C4 with the DWLS weight; null model: identity matrix,
c_b = sum_g tr(Gamma_g) / df_b. Defined only for unrestricted thresholds and unit scales: single-group and configural fits.
The app shows no robust index in the invariance table; other steps are expected to be "not available".

How conventions were chosen: from the literature, with the installed lavaan / semTools SOURCE read to see which published
variant is used; no fit output was looked at. Two observations of that reading are disclosed now:
(i) lavaan's null-model trace for C8 with several groups appears to scale Gamma_g by N / n_g without the matching weight
n_g / N, i.e. sum_g (N / n_g) tr(Gamma_g). That does not follow from the derivation (the expectation of
sum_g n_g r_g' r_g is sum_g tr(Gamma_g)). The reference keeps the derived formula, so a mismatch of the MULTIGROUP robust
CFI / TLI under WLSMV is expected and would be reported as a defect, not absorbed.
(ii) lavaan finds the RMSEA CI bounds with `uniroot` at R's default tolerance and the unrestricted FIML moments with an EM
stopping rule of 1e-5. If a tolerance below fails for that reason it is recorded as a failure with evidence.

## 3. Quantities and tolerances (v1.7.0 PLAN.md classes, unchanged)
| Class | Tolerance |
|---|---|
| E1 ML / MLR estimates, SE, CI ends | 1e-6 absolute |
| E2 ML / MLR fit: loglik, chi-square, scaled chi-square, scaling factors, baseline, p, AIC, BIC, CFI, TLI, RMSEA, CI, SRMR, robust indices | 1e-6 relative (1e-10 absolute when the reference is 0) |
| E3 difference tests ML / MLR: statistic, p; cd | 1e-6 relative to max(1, reference) |
| E4 WLSMV thresholds, estimates, SE, CI ends, scaling, shift, p, fit indices (scaled, robust, SRMR) | 1e-5 absolute |
| E5 WLSMV fit chi-squares: standard, scaled-shifted, baseline | 1e-6 relative |
| E6 WLSMV difference test: statistic, scale, shift, p | 1e-5 relative to max(1, reference) |
| df, npar, availability | exact |

## 4. Cases
| Row | Inputs | App route |
|---|---|---|
| V171-06 | missing, num_fiml | invariance.run configural / metric / scalar / strict, missing = fiml, ML and MLR |
| V171-07 | continuous, num_fiml (listwise); missing, num_fiml (fiml); ordinal, num_ordinal | engine.fit: MLR single group and four group_equal steps; ML + FIML and MLR + FIML the same; WLSMV single group and configural two-group |
| V171-08 | missing, num_fiml | engine.fit MLR + FIML single group and every step; the invariance.run comparisons |
| V171-09 | ordinal, ordinal_shift, num_ordinal | invariance.run configural / thresholds / loadings / intercepts, delta and theta |
| V171-10 | the same | the same plus residuals under theta; delta with residuals must be refused before R |

## 5. Negative controls (each must FAIL the same tolerance on at least one num_* quantity)
FIML: listwise instead of FIML estimates; expected-type (h1) instead of Hessian information for the SE; group chi-squares
weighted equally. C2: A1 expected instead of observed; h1 structured; group terms unweighted. LR: difference of scaled
chi-squares. C3 / C4: naive scaled indices; V6 instead of V3; T instead of T_C. C5: N instead of N - 1; Hessian NACOV;
expected bread. C7: difference of scaled-shifted statistics; C8: null trace as in (i). V171-10: residual step with delta
scales 1 instead of residual variances 1. Every class: the reference moved by 20 times its tolerance.

## 6. Internal validation of the reference (tested without R)
Gradient at the optimum (max |g| / N < 1e-9) and positive definite information; analytic against numerical derivatives;
unrestricted FIML by Newton = by EM; with complete data C2 = the v1.7.0 `lavaan_yb_mplus` values, C4 = C3-type quantities
(T_C = T); single-group C5 = v1.7.0 `lavaan_wlsmv_observed_bread`; delta and theta give the same T, df and difference
tests for the four common steps; scalar RMSEA / CFI formulas recomputed from the stored parts.

## 7. Not verifiable to tolerance
The failing evidence stays, and a specific restriction (route, evidence, exact UI / API effect, wording) goes to the owner in
WS_NUM_NOTES.md. Nothing is removed or relaxed by this workstream.

## Deviations (append-only)
None at predeclaration (commit 5e8642c4). Reference code and values were committed next (cc4e0b1e), then compared.
All entries below were made on 25 December 2026 AFTER the first comparison (raw logs and per-value differences kept in the
private evidence, `first_comparison*`); they are not blind.

- **DEV-171-N1 (tolerance rule transcription).** Section 3 wrote the v1.7.0 rule for fit statistics as "1e-10 absolute when
  the reference is 0". The v1.7.0 test (`tests/test_v170_cfa_oracle.py::_cmp_fit`) accepts 1e-6 relative OR 1e-10 absolute
  for every fit statistic; that rule is now used for E2. It matters only for p-values near machine precision (num_fiml strict:
  p 1.11e-16 against 1.20e-16; scaled 3.997e-15 against 3.963e-15: `1 - pchisq` cancels in lavaan). With the rule as first
  written these 2 values miss; the first result is kept in the log.
- **DEV-171-N2 (WLSMV RMSEA sample size).** C5 predeclared N in the standard and scaled-shifted RMSEA (taken over from the
  v1.7.0 note on `lav_fit_rmsea`). The first comparison missed by the factor sqrt(N / (N - G)) in every WLSMV RMSEA quantity.
  lavaan's `lav_inspect_ntotal` returns N - G for DWLS, which is the divisor consistent with T = sum (n_g - 1) e'W e
  (F = T / (N - G)). The reference now uses N - G; the predeclared variant stays in every JSON
  (`rmsea_as_predeclared_with_N`) and is a negative control. v1.7.0 could not see it: its B04 case (N = 1200, G = 1) differed
  by less than 1e-5. The robust (catML) RMSEA keeps N, as predeclared. No other reference value changed.
- **DEV-171-N3 (how the shift is compared).** The app's invariance step record has no shift value (lavaan 0.7-4 has no fit
  measure of the requested name `chisq.shift.parameters`). The shift is compared through the identity b = T_ss - T a from the
  app's own step values, and directly from the test list of `engine.fit` for single-group fits.
- **DEV-171-N4 (split tests, nothing removed).** Quantities that miss their tolerance (RMSEA CI ends under ML / MLR, multigroup
  WLSMV robust CFI / TLI, WLSMV theta estimates) are compared in tests of their own with the predeclared tolerance, so the
  verified quantities stay visible. Those tests fail and stay failing until the application changes or the owner decides.

## 8. Protocol extension 1 (correction round; committed before its references are computed)
Reason: the independent review found no case with more than two groups and no equal-loadings WLSMV fit.
- Inputs: `v171/num/inputs/num_fiml3.csv` (seed 1710603; groups 220 / 300 / 410)
  be4d820a36f9077ebd9574e6adeb79113f918cea42b9bbe951940dcaa79d63eb; `num_ordinal3.csv` (seed 1710903; 300 / 450 / 600, four
  categories) aeb47291623407ba0d257541b6e75bde4d6b10dffe4ddb215affc884afdad5b1.
- Conventions C1 to C8 with the deviations N1 to N3 unchanged; the constraints of group B in C6 apply to every group after A.
- New model "equal loadings, free thresholds" (WLSMV, delta, `engine.fit` with group_equal = loadings, unit-variance scaling):
  loadings equal, factor variances 1 in A and free in the others, thresholds free, response scales 1, intercepts and factor
  means 0. References for all ordinal files; statistics, estimates, robust RMSEA and its CI under C5 and C8.
- Same quantities, tolerances and tests as sections 3 to 5, with num_fiml3 added to V171-06 / -07 / -08 and num_ordinal3 to
  V171-07 / -09 / -10. The comparison code (mapping of app fields to reference fields) is committed together with the
  references, before the first comparison.
- Availability, exact: with thresholds equal (WLSMV) no robust index is available. Robust CFI / TLI / NNFI / RNI of WLSMV fits
  with more than one group are withheld by the application (proposed restriction OWN-171-10), so their references are kept as
  evidence and the application is tested for their absence with the reason.
- The scaled-shifted shift is compared directly once the application records it (replaces N3 for the invariance steps).

## 9. Entries of the correction round (append-only)
- **Comparison mapping.** The code that maps application fields to reference fields was NOT frozen before the first comparison of
  the original round: it was committed with the final tests (31 tests at the first comparison, 57 at the end; the additions are
  the splits of DEV-171-N4 and controls). For extension 1 it was committed with the references (0b23e0f4) before the comparison.
- **"Before any reference value was computed"** (line 3) rests on the commit order; the repository cannot show more than that.
- **Controls.** Of the 115 negative controls, 36 move the reference by 20 tolerances and are true by construction: they show only
  that the comparison is live. The other 79 are wrong conventions and carry the evidence.
- **Extension 1, first comparison** (application unchanged since v1.7.0): num_fiml3 and all equal-loadings fits within tolerance;
  num_ordinal3 theta estimates outside (NUM-2); four indices not yet withheld and the shift not yet recorded, as expected.
- DEV-171-N1 to N4 are open for ratification by the owner (OWN-171-12). N3 is superseded for the invariance steps: the shift is recorded and
  compared directly.
- Section 7 / DEV-171-N4: the two RMSEA-limit cases of NUM-3 are strict expected failures that name the owner decision
  OWN-171-11. The tolerance is unchanged. They are an open deviation, not a pass.
- Decision ids: section 8 was first committed with the id OWN-171-01 for NUM-1; it collided with the decision register and is now
  OWN-171-10 (NUM-3: OWN-171-11; ratification of N1 to N4: OWN-171-12). Nothing else in the committed text changed.
- NUM-2 is closed by an application change (WLSMV optimizer); references, tolerances and comparison code are unchanged.
