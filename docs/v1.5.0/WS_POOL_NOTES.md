# v1.5.0 workstream `pool` — pooled inference, MI routes, sensitivity, AMD + MI (M08, M09, M10, M11 comparison side, M12, M13)

Branch `v15/pool` from `dev/v150` 0c911c2. All code is new, in `src/statexplore/mi/` (pool-owned files only):
`pooling.py`, `routes.py`, `route_capabilities.py`, `sensitivity.py`, `records.py`, `amd_mi.py`, `__init__.py`
(docstring only — **merge note: the mi workstream also creates `mi/__init__.py`; keep one, contents are comments**).
No existing module, worker.R, packages.lock.json, ATA contract, typed-result inventory or registry was changed.
Fixtures were pinned and committed before each implementation commit (PF06 → pooling; PF07 → R01–R05; PF08 → R06–R11;
PF10 → sensitivity; PF11 → R17). Reference-only oracle packages live outside the app library:
`E:\sx_v150_work\pool\reflib` (mitml 0.4-5 + pan, jomo, haven, hms) and a WSL venv with mpmath 1.4.1.

## Items

### M08 Rubin pooling — implemented+tested (`mi/pooling.py`, V15-PF06)
- Scalar: qbar, ubar, b, t = ubar + (1+1/m)b, SE, riv, lambda, FMI = (riv + 2/(df+3))/(riv+1) (lambda and FMI reported
  separately). Barnard–Rubin df in mice 3.20.0's algebraic form (finite at b = 0, = nu_obs), with 1 − lambda formed as
  ubar/t (no cancellation; mice's subtraction is off by 8.9e-5 relative at lambda = 1 − 7.5e-13, disclosed PF06 S10).
  nu_com = ∞ → Rubin (1987) df, infinite at b = 0 (normal reference, explicit "Inf").
- **Small-lambda guard: mice 3.20.0 `barnard.rubin` has none** (source pinned in
  `tests/fixtures/v150/V15-PF06/logs/mice_3.20.0_pooling_source.txt`); earlier mice floored lambda at 1e-4 (PF043's
  Python oracle did too, non-binding there). Implementation is unguarded like 3.20.0; S08/S09 pin it and a mutation test
  proves a floored version fails.
- p / log p: two-sided and one-sided; body via scipy stdtr / log_ndtr, underflow via a log-scale density integral; F and
  chi-square tails likewise. Checked against a 100-digit mpmath grid (t: df 2.1e-11 … 1.8e36, |t| ≤ 5000; F: df2 ≤ 1e9):
  |Δ log p| ≤ max(1e-10|log p|, 1e-14). Quantile guard: an interval whose t quantile exceeds double range is unbounded
  ("Inf"), never scipy's spurious finite value.
- Degenerate / adverse → controlled status (`refused` m<2, shape; `invalid` NaN/Inf, negative variance, bad dfcom / null /
  level, asymmetric or non-PSD covariance; `nonestimable` zero within / total variance, singular ubar). Numeric fields of
  non-ok results are None (never fake finite values).
- Vector: full T, alignment by NAME across imputations (different sets refused), PSD tolerance 100·k·eps·‖A‖₂ (eigen-
  solver backward error), symmetry 64·eps·max|A|. Contrasts from the same Q_i/U_i (pooled t equals L'TL exactly).
- D1 (Li, Raghunathan & Rubin 1991; Reiter 2007 df for finite nu_com, Li et al. for ∞), D2 (mice D2.chisq form, F
  truncated at 0, untruncated kept). No pooled AIC/BIC, no LRT/D2/D3 for quasi or Gamma (`mi.metric.lrt_quasi`). D3 not
  implemented (D1 covers every implemented route's joint tests; D2 only for statistic-only analyses).
- Native limitations disclosed: `mice::D1(dfcom = Inf)` returns NaN df2 (mitml Reiter branch with infinite vstar);
  R's `pt` uses a normal approximation above df 4e5; R `pbeta` receives a rounded x (S08: log p 0 instead of −1.148).
- PF06 rev 2 (append-only): Reiter df at k(m−1) = 4 is its limit 4 (as mitml) — rev 1 had declared it nonestimable,
  which would have refused every 1-df term test at m = 5; k(m−1) < 4 nonestimable (VA8).

### M09 / M10 routes — implemented+tested (`mi/routes.py`)
Design: the production builder body (`analysis.builders` / `glm` / `robust` / `margin` / `categorical` specs) is built
ONCE from the original dataset (same formula, coding, reference/event levels, contrasts, covariance convention) and
evaluated per completed dataset in its own R environment (`sx_mi_body <- quote({...})`), the categorical coding taken
from the ORIGINAL dataset's levels/labels/reference. Extracted per imputation: Q, the production covariance (classical /
HC / Pearson-scaled / clm / multinomial rule-2), complete-data df, analysed row ids, factor levels, coefficient names,
convergence, separation (detectseparation), offsets, warnings/checks. Verified before pooling; any failed fit,
different sample / coding / coefficient set / df, separation, non-convergence or offset ≠ declared → pooled result
withheld with per-imputation reasons (never zero-filled, never pooled over a subset). Inputs checked first: m ≥ 2,
row ids = current view, no NA left, observed cells unchanged, imputed categories valid codes, exposure (design variable)
observed and identical. A runtime native cross-check (mice::pool.scalar in the same R run) must agree to 1e-9 or the
result fails closed (`pooling_crosscheck`).
Input interface (to reconcile with mi): `completed` = list of DataFrames, columns = dataset variable NAMES in the raw
code space (Categorical accepted), index = original row ids of the frozen view; `SetIdentity` mirrors the manifest
(set_id, plan_id, plan_hash, seed, m_planned, is_complete, completed_hashes); an incomplete set is refused.

### M11 sensitivity (comparison side) — implemented+tested (`mi/sensitivity.py`, V15-PF10)
Prespecified `SensitivityPlan` (target, scale outcome_units / log_odds, grid, reference 0, level, rationale, timestamp,
SHA-256); scenario sets must match the plan exactly (adding/dropping scenarios after results → refused, new labelled
revision). Per scenario pooled estimate / CI / p / FMI / significance; MAR reference (delta 0 reproduces it exactly in
PF10); tipping intervals outward from the reference, bracketed by analysed scenarios, null crossing linearly
interpolated and labelled (never extrapolated); sign-reversal flag; disclaimer (not mechanism evidence). Refusals:
nonfinite / duplicate delta, wrong scale for the target (ordinal / nominal / multilevel MNAR refused), target without
missing values (not applicable), observed values altered. Complete-case comparator `routes.complete_case` (same body,
the production complete-case step; labelled different sample with both n). `compare_plans` for alternative plans.
The delta imputations themselves are the mi workstream's (PF10 uses native mice mnar.norm / mnar.logreg completions).

### M12 AMD + MI — refused-with-reason (`mi/amd_mi.py`, V15-PF12)
MI-R18 selection: no verified pooled-test selection methodology; refused (`mi.route.r18.refused`), alternatives fixed-
model MI / original-data AMD. MI-R19 validation: adversarial experiment (perturb every held-out value, same seed):
mice 3.20.0 `ignore=` isolates pmm, norm, norm.nob, midastouch, cart, sample, mean, logreg but **LEAKS for polr and
polyreg** (core categorical methods) and leakage propagates through the chain → refused (`mi.route.r19.refused`).
v1.4 AMD validation deferrals unchanged (checked against the registry).

### M13 typed results — implemented+tested (`mi/records.py`)
Schema `sx-mi-pooled-result/1.0` (new; typed_result kinds untouched): pooled default + per-imputation estimates / SE /
status / warnings / auxiliary theta-dispersion (not pooled), ubar / B / T, m, df + convention, FMI, status / reason,
sample flow, metric refusals, identities (route, capability, set / plan, pooling / routes versions, data hashes), exact
R script. `seal` (canonical JSON SHA-256), `verify` (unknown schema preserved/refused, tamper detected), `display`
(core.numfmt only; log10 p shown when p underflows). GUI page / project persistence / exports are NOT done here
(integration: Pooled Analyses tab, persistence via core.persistence, export consent).

## Matrix 08 rows (filled)
| route | status | eligible configuration | estimator / pooling reference | tests | evidence | disposition |
|---|---|---|---|---|---|---|
| MI-R01 | implemented+tested | t_one_sample (mu), t_independent, t_welch | t.test Q, stderr²; nu_com n−1 / n−2 / min Welch df (declared); Rubin + BR | test_v150_pool_routes_core.py (C01–C03) | PF07 native plain R + numpy, mice pool.scalar | supported |
| MI-R02 | implemented+tested | t_paired (pair rows) | paired t.test; nu_com n−1 | routes_core (C04) | PF07 | supported |
| MI-R03 | implemented+tested | lm (no ns()/predict_at), ancova (common-slopes sx_h0, intercept excluded), contrasts, D1 joint / term tests (marginality) | coef/vcov, nu_com n−p; D1 Reiter | routes_core (C05, C06), records, routes_cond AL | PF07 + mitml .D1 | supported |
| MI-R04 | implemented+tested | logistic (event/reference as production) | glm binomial, nu_com ∞; OR = exp(bounds); separation/non-convergence withholds | routes_core (C07, AD3, AD4) | PF07; glm default epsilon ⇒ vcov ~1e-4 rel. vs converged MLE (disclosed) | supported |
| MI-R05 | implemented+tested | glm_poisson ± exposure (offset once, verified; exposure never imputed) | nu_com ∞; IRR / count ratio | routes_core (C08, C09, AD1, AD5, AD7) | PF07 | supported |
| MI-R06 | implemented+tested | glm_nb2 (cov | theta), glm_quasipoisson / glm_gamma (Pearson phi, t on resid df) | theta/phi per imputation only; D1 only | routes_cond (G1–G3) | PF08 + scipy NB2 ML / IRLS | supported |
| MI-R07 | implemented+tested | lm_robust HC0–HC5 (production sandwich) | nu_com resid df; contrasts / D1 from HC cov | routes_cond (H1, H2) | PF08 + sandwich + numpy | supported; lm_hierarchical refused |
| MI-R08 | implemented+tested | ordinal_reg (clm thresholds + betas), multinom_reg (rule 2, category-major) | nu_com ∞; absent category ⇒ withheld | routes_cond (O1, N1) | PF08 + polr + numpy Newton | supported |
| MI-R09 | partial | anova_oneway, anova_factorial (Type III / ss_type 3) | D1 per term (sum coding), emmeans equal-weight marginal means + pairs, Holm | routes_cond (A1, A2, refusals) | PF08 + emmeans + mitml | RM/mixed/Welch ANOVA, Tukey, SS I/II refused |
| MI-R10 | partial | cor_pair Pearson (Fisher z), prop_one (logit Wald), assoc_table Pearson χ² (D2) | tanh / plogis bounds; D2 truncated | routes_cond (R1, P1, X1) | PF08 + mice D2.chisq | rank / exact / partial / matrix / 2×2 refused |
| MI-R11 | implemented+tested | equivalence_tost, noninferiority (all designs; Welch min df) | TOST / NI from pooled estimate, T, BR df; 1−2α CI | routes_cond (E1, E2) | PF08 | supported |
| MI-R12 | refused | — | — | test_v150_pool_refusals.py | PF09 README | design-aware imputation contract absent |
| MI-R13 | refused | — | — | refusals | PF09 | idem; GEE vs GLMM never relabelled |
| MI-R14 | refused | — | — | refusals | PF09 | idem (weights/strata/PSU) |
| MI-R15 | refused | — | — | refusals | route record | MI+bootstrap nesting unverified |
| MI-R16 | refused | — | — | refusals | route record | no pooling contract; v1.6 scope |
| MI-R17 | partial | lm, lm_robust, logistic, glm_* at explicit data-independent grids (exposure as offset) | x0'β pooled on link with x0'U_i x0; inverse link of bounds | test_v150_pool_predictions.py | PF11 native predict + PF07 algebra | AME/standardized margins, PIs, data-dependent grids refused |
| MI-R18 | refused | — | — | refusals | amd_mi feasibility | no verified selection method |
| MI-R19 | refused | — | — | refusals | PF12 ignore experiment (polr/polyreg leak) | leakage not excludable |
| MI-R20 | refused | — | — | refusals | PF09 | no multilevel/survey imputation engine |
| MI-R21 | implemented+tested (comparison side) | continuous additive / binary log-odds delta grids on any implemented route | per-scenario pooling, tipping, CC, plan comparison | test_v150_pool_sensitivity.py | PF10 native | delta imputation = mi workstream |
| MI-R22 | refused | every other builder key (UNSUPPORTED_KEYS) | — | refusals, routes_core, routes_cond | — | `mi.route.r22.refused` + reason |

## Tests (exact commands, final run)
`cmd.exe /c 'E:\sx_v150_work\t_pool.bat all1 tests\test_v150_pool_pf06.py tests\test_v150_pool_routes_core.py
tests\test_v150_pool_routes_cond.py tests\test_v150_pool_sensitivity.py tests\test_v150_pool_predictions.py
tests\test_v150_pool_records.py tests\test_v150_pool_refusals.py'` → 288 passed, 0 failed, 0 skipped (R required).
Existing audit touching new worker calls: `test_f140_iso.py -k worker` → 1 passed (all MI worker.run calls isolate=True).
Mutation controls: logistic nu_com set finite → C07 tests fail; lambda-floored df → S08 fails; positional (unaligned)
vector pooling → differs; L'TL identity; naive averaged predictions differ.

## Merge risks / files outside area
None outside `src/statexplore/mi/` (pool files), `tests/test_v150_pool_*.py`, `tests/fixtures/v150/V15-PF06..12,17`,
this note. `mi/__init__.py` add/add with the mi workstream. Registry hook (not applied): add operation "mi_pool" fed by
`routes.mi_pool_allowed` / `routes.refusal_text`, and the ids in `route_capabilities` (see its docstring).

## Proposed kit / ATA checks
- MI route record schema `sx-mi-pooled-result/1.0`: seal digest verifies; status vocabulary; per-imputation count = m.
- Replay PF07 C05 / C07 / C08 through the candidate and compare to `V15-PF07/expected.csv` (tolerance classes there).
- Refusal checks: mann_whitney / anova_rm / mediation pooled → `mi.route.r22.refused`; AMD+MI → r18 / r19 ids.

## Open issues / owner decisions
1. Welch complete-data df convention = minimum per-imputation Welch df (declared, conservative); alternative mean —
   owner/reviewer confirmation suggested.
2. prop_one pooled on the logit Wald scale (production uses score test / Wilson) — labelled; confirm acceptable.
3. GUI (Pooled Analyses / Sensitivity pages), persistence and export of pooled records not implemented here (integrator /
   mi workstream); real-widget tests therefore not provided by this workstream.
4. D3 not implemented (not needed by any enabled route); MI-R09 Tukey, MI-R10 rank/exact, R12–R16, R18–R20 refused.
5. V15-PF17 coverage experiment designed (README) but not run: needs the mi engine and an idle-machine compute window.
6. Inherited: production logistic uses glm default control (epsilon 1e-8) → its covariance is ~1e-4 relative from the
   fully converged MLE; pooled results inherit this (disclosed, not changed: frozen inherited analysis).
