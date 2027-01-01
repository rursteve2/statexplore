# Survival reference values, StatExplore v1.9.0

Independent values coded from the definitions with numpy/scipy only. The R package `survival`, lifelines,
statsmodels and the application source were not used or read. Run `python make_reference.py` to regenerate
everything (seed 19101). The CSVs are the authoritative inputs if a numpy version ever changes the random stream.

| File | Content |
|---|---|
| admissions.csv, handoff_steps.csv | copies of the handoff fixture and `reference/steps.csv` |
| ties.csv | admissions with id 6 moved to group 1 |
| cohort.csv | 200 synthetic independent admissions; status 0 censored, 1 restraint, 2 discharge |
| monotone.csv | group 1 has no status 1 |
| expected.json | all values, full precision; `null` = undefined, infinite or not reached |

## Formulas and conventions
Risk sets are counted before removals (`day >= t`), so a subject censored at t is at risk at t. Intervals are 95%.

- **Kaplan-Meier.** Greenwood `V = S^2 * sum d/(n(n-d))`. Limits `S^exp(+-z*sqrt(V)/(S*|log S|))`.
  Limits are `null` while S = 1 and when S = 0; variance is `null` at S = 0. Some software prints 1 or 0 there.
- **Median.** First time the curve (or limit) is <= 0.5. If it equals 0.5 exactly and later falls, the midpoint of
  that time and the next time it falls. This does not happen in admissions or cohort, for curve or limits
  (`exact_half_interval`). It happens only in `kaplan_meier.exact_half_example` (median 2.5).
- **Log-rank.** `V = sum d(n-d)/(n-1) * (diag(p) - p p')`, `p = n_g/n`; K-1 df.
- **Cox.** Newton iteration on the Efron or Breslow partial likelihood. SE from the inverse observed information.
  The log likelihood has no added tie constant. Wald `b'Ib`, score `U(0)' I(0)^-1 U(0)`, likelihood ratio
  `2(l(b)-l(0))`. Age is uncentred; unit reference is A.
- **Cause-specific Cox.** Same code, status 2 as event, all others censored.
- **Aalen-Johansen.** Variance: multi-state Greenwood recursion `C <- A'CA + S(t-)^2 * (diag(q)-qq')/n`, with A the
  transition matrix and q the multinomial proportions. It equals the Marubini-Valsecchi delta-method formula and,
  in these data, the infinitesimal-jackknife variance. It is not the Aalen (Poisson-type) or Gray `cuminc`
  variance; those differ. Two interval sets are given, both on F itself: `loglog` = `F^exp(+-z*se/(F*|log F|))`, and
  `log` = `F*exp(+-z*se/F)` with the upper limit cut at 1. A log-log transformation of 1-F would differ.
  `one_minus_km` treats the other cause as censoring.
- **Adjusted curves.** `H(t|z) = exp(z'b) * sum_events sum_l 1/D_l`, `D_l = S0 - (l/d) S0_events` (Efron hazard);
  `S = exp(-H)`. `Var H = exp(2z'b) * sum 1/D_l^2 + q'Vq`, `q = exp(z'b) * sum (z - xbar_l)/D_l`.
  Limits `log`: `exp(-H +- z*se)`, cut at 1; `loglog`: `exp(-H*exp(+-z*se/H))`. Only event times are listed.
- **Proportional hazards.** Exact score test of theta = 0 in `b + theta*g(t)` within the Efron likelihood:
  `T = U2'(I22 - I21 I11^-1 I12)^-1 U2`, `U2 = sum g*U_t`, `I12 = sum g*I_t`, `I22 = sum g^2*I_t`. Per-term tests free
  only that term's theta (unit has 2 df). This is not the older approximation with averaged variance.
  g: identity; log; km = 1 - S(t-), pooled over strata; rank = average rank among all event times.
  Schoenfeld residual = `x - mean of the d Efron step means`; scaled = `b + events * V * residual`.
  `row` is the 1-based row in cohort.csv.
- **Monotone likelihood.** As the coefficient goes to -infinity the log partial likelihood rises strictly but is
  bounded: it approaches -5.480638923 (from -8.689464412 at 0). It does not increase "without limit"; the coefficient
  is what has no finite value. No finite estimate, SE or Wald test should be reported. The log-rank test exists.

## Self-checks
All pass; errors and tolerances are in `expected.json` under `_self_checks`.
- Handoff net_KM, CIF, logrank, cox_logHR and every steps.csv column: differences below 1e-15.
- Each Cox fit: gradient zero; information equals numerical second derivatives of a separately coded likelihood, at 0
  and at the maximum; a second optimiser from another start agrees.
- PH statistics equal a score test built from numerical derivatives of the extended likelihood.
- CIF and Greenwood variances against the infinitesimal jackknife; `dH/db` against a complex-step derivative.
- ties.csv: Efron 0.4187, Breslow 0.3825.

## Not covered
Adjusted curves from stratified or Breslow models, influence diagnostics (dfbeta, martingale or deviance residuals),
tests of crossing curves, Gray's test, Fine-Gray, start-stop data and parametric models. Only model-based SEs are
given, no robust ones. The `1/D_l^2` part of Var H is a stated formula without a second derivation here. Nothing was compared
with R.
