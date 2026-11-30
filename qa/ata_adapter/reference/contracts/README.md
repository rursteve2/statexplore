# ATA-CONTRACT-1.2 — frozen statistical contracts of the eight pilot cases (W0.02)

Frozen before scoring. Built by `build_contract.py` → `ATA_Contract_v1.csv` (634 mandatory checks; identity = its SHA-256, recorded in every run manifest) and
`out_of_scope.csv`. Evaluated by `controller/contract.py`; nothing is computed from the application output.

## Oracles

| Source | Keys | Independence |
|---|---|---|
| 25 frozen anchors (`../Pilot_Reference_Keys.csv`) | unchanged from v0.2.1 | archived Permanent Fixtures v0.16.0 |
| `PF:` archived keys newly bound to application fields | 9 (PF026 d_z, d_z CI, partial η²; PF024 SEs, AIC, BIC) | archived PF v0.16.0, read from the pinned archive at run time |
| `SUP1:` ATA-SUP-1 (`../sup1/`) | 542 checks on 539 of the 573 reference keys (the other 34 are R1) | leg 1 direct native R (`generate_sup1.R`, pinned runtime, own script), leg 2 NumPy/SciPy (`verify_sup1.py`); every key agrees within its class before any scoring |
| `R1:` PF034C-R1 (`../pf034c_r1/`) | 34 | same two legs; **proposed, not adopted** |
| `EXACT:` configuration facts | 24 | group/contrast order, ML, grids, diagnostics strings |

## Scope per case (W0.02 "must review")

| Case | Contracted surfaces |
|---|---|
| ATA-001 Welch | difference (Control − Simulation), t, Welch df, p, CI; group order, n/mean/SD, Shapiro W/p; Cohen's d and Hedges' g with CIs (unpooled RMS SD, effectsize noncentral-t convention — C03 marks this an unresolved approved contract: bound to the native convention, reproduced independently); Levene (median) |
| ATA-002 paired | n pairs, mean/SD of Post − Pre, t, df, p, CI; d_z; **d_z CI: decision W0-Q01**; Shapiro on differences |
| ATA-003 ANOVA | df, MSE, F, p, partial/generalized η² (one factor: Type I = II = III); EMMs (mean, SE, df, CI); Tukey pairs (orientation earlier − later, estimate, SE, df, adjusted CI and p, t); Levene |
| ATA-004 Pearson | n, r, t, df, p, Fisher-z CI |
| ATA-005 logistic | B, SE, z, p, OR and profile-likelihood CI per term; **native covariance (3×3)**; deviances, LR test, AIC/BIC, Tjur/McFadden R², events/EPP, separation = false, converged = true; LR term tests; 6 displayed rows of the 100-point probability grid with logit-scale CIs |
| ATA-006 nlme RI ML | fixed effects (estimate, SE, df, t, p via log10, CI); **native covariance (3×3)**; marginal F tests (F, df, log10 p and p); variance components; fit (n, groups, logLik, k, AIC, BIC, BIC_n, R²m/c, method = ML, singular = false, diagnostics strings); grouping levels; availability; 50-point population trajectory (prediction, CI, basis) |
| ATA-007 survey | n, mean, SE, normal CI, design effect; design (rows, Σw, PSUs, strata, df = 9) |
| ATA-008 GEE | PF034C-R1 (34) + Wald χ², p (log10), CI per coefficient, robust Wald term tests, n, clusters, working correlation, availability |

Out of scope (with reason): `out_of_scope.csv` (ATA-006 residual autocorrelation diagnostic only).

## Policies

`numeric` |a − e| ≤ abs + rel·|e| · `exact` · `boolean` · `probability` (p in (0, 1], relative, no literal 0) ·
`probability_log10` (app p against the reference log10 p on the log10 scale; p = 0 passes only as
UNDERFLOW_CONSISTENT when the reference log10 p is below the smallest double) · `decision` (scored, reported,
case stays REVIEW until the owner decides) · `exact_list` / `exact_value` / `row_count`.
Missing surface or value = MISSING (case INCOMPLETE), never a pass and never substituted.

Case status: FAIL (any anchor or check fails) > INCOMPLETE (anything missing) > REVIEW (warning / message / R output
outside the per-case allowlist) > BLOCKED (ATA-008 while PF034C-R1 is not adopted) > REVIEW (decision pending) >
CONTRACT_PASS.

## Tolerance classes (`../sup1/classes.py`, frozen from oracle-vs-oracle calibration)

CLOSED 1e-12 + 1e-9·|e| · PROB rel 1e-9 · SHAPIRO 1e-9 + 1e-7 · NCT_ES 1e-9 + 1e-7 · TUKEY_CL 1e-8 + 1e-8 ·
TUKEY_P 1e-11 + 1e-6 · GLM 2e-9 + 2e-6 (PF024 convention) · GLM_COV 2.5e-8 + 2e-6 · PROFILE 1e-6 + 5e-5 ·
LME_EST 1e-10 + 2e-8 · LME 1e-10 + 1e-6 (calibrated, revision 1.2) · GEE_COEF / GEE_COV / GEE_QIC (PF034C-R1 provisional) · EXACT.

## Revision history

- **1** (2026-11-29): 591 checks. First source run `src_c1_1` (kept): ATA-005 native vcov off-diagonal 3.26e-9 > GLM
  allowance 2.72e-9.
- **1.1**: class GLM_COV for the ATA-005 native covariance only. Rationale from the ORACLE side, not from the
  application value: the declared application configuration (glm defaults, ε = 1e-8, 4 IRLS iterations) deviates
  from the strict fit by ≤ 8.46e-9 abs / 9.1e-6 rel in vcov (`logs/glm_convergence_analysis.txt`); 3× margin.
  Added exact checks for every remaining stored field except the documented out-of-scope diagnostic (609 checks).
  Requires Fable review as a contract revision.

- **1.2** (after Fable audit FABLE-W0-02/03): unique identity per revision (1.1 had been used for the 591-row and the
  609-row CSV); LME split into LME_EST / LME from the oracle side (`../sup1/calibration/lme_convergence_*`: nlme at the
  application control equals the strict fit to 1.5e-12) — the PF025 coefficient convention could not detect adjustSigma
  omitted, a zero covariance element or REML estimates; per-case table inventory; `values.fit_check` / `n_excluded`;
  `estimand_status` column (APPROVED / NATIVE_CONVENTION / DECISION, NATIVE_CONVENTION passes are reported separately);
  accepted PF025 GEE-independence coefficient and robust-covariance keys bound to ATA-008 (PF025's QIC is Pan's scaled
  convention and is not bound). 634 checks.

## Decisions and design questions for the owner

- **W0-Q01** paired d_z CI: the application calls `effectsize::repeated_measures_d(method = "z")` (normal
  approximation, [0.5385, 0.9424]); the accepted PF026/PF037 reference and the approved crosswalk (C04 "nct") use
  the exact noncentral-t interval ([0.5371, 0.9413]). Options: (a) adopt noncentral t (change one builder line in
  W1, regression test); (b) keep the normal approximation and label it in the result. Until decided ATA-002 stays
  REVIEW.
- **W0-Q02** (observation, no change made) nlme reports ML fixed-effect SEs with `adjustSigma` (×√(N/(N−p))), while
  `vcov()` — used for the trajectory CIs — is unadjusted: the two tables differ by 0.1 %. Native behaviour of both
  calls; recorded for the A-06 effect/inference review.
- **W0-Q03** (native convention, reported separately) ATA-007 `design_effect` = `survey::svymean(deff = TRUE)`, which
  scales the SRS variance by (Σw − n)/Σw (Σw = 182.6 for n = 96): 3.03, versus 1.44 with `deff = "replace"`. Native
  survey behaviour; whether the application should label or change it is an owner decision.
- **W0-Q04** PF034C's `scale.fix = TRUE` holds the initialised Pearson scale (= Σe²/N here), so its configuration and
  the application's coincide on this dataset (`../pf034c_r1/pf034c_configuration_probe_output.txt`). Options: evaluate
  PF034C's dynamic checks directly on the application fit, or adopt PF034C-R1 (frozen values). The earlier wording
  "fixed scale = 1" was wrong (FABLE-W0-03-01).
