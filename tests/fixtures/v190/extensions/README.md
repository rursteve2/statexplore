# Survival extensions reference values, StatExplore v1.9.0

Independent values coded from the definitions with numpy/scipy. The application source, the R package `survival`,
lifelines and statsmodels were not read or used as a source of values. The one outside program is R `cmprsk::crr`, in its own block
(`cmprsk` loads `survival` internally). `make_reference.py` imports helpers from `../survival/make_reference.py`.

Run `python make_reference.py` (about 30 s, seed 19102). To refresh the cmprsk block set `RSCRIPT` (path of Rscript)
and `R_LIBS`; otherwise the stored block is kept. The CSVs are the authoritative inputs.

| File | Content |
|---|---|
| ../survival/cohort.csv, admissions.csv | Fine-Gray inputs, and the second Weibull example |
| startstop.csv | 150 persons, 315 rows `(start, stop]`, `treated` switches 0 to 1 at most once, `age`, `site` (strata) |
| lateentry.csv | 120 persons, one row each, `entry`, `exit`, `event`, `group` |
| tiny_lateentry.csv | two hand cases: `early_zero`, `gap` |
| aft.csv | 150 persons, continuous times, `group`, `age`, 30% censored |
| expected.json | all values, full precision; `null` = undefined, infinite or not reached |

Intervals are 95% with z = 1.959964; tests of one coefficient are two-sided normal. Predictors are not centred.

## Fine-Gray
- **Weights.** Event 1 or censored: 1 while `T_i >= t`, then 0. Competing event: 1 while `T_i >= t`, then
  `G(t-)/G(T_i-)`.
- **Which limit.** An event at time t comes before a censoring at t, so a person censored at t is still at risk at t.
  The chance of being uncensored when the events at t happen is `P(C >= t) = G(t-)`, the left limit, in both places.
  For the same reason the censoring Kaplan-Meier removes events first: `G(t) = prod_{u<=t} (1 - c_u/(n_u - d_u))`,
  with `d_u` counting both event types. With this rule `1 - prod(1 - d1/sum of weights)` equals the Aalen-Johansen
  cumulative incidence exactly. With factors `1 - c_u/n_u` it does not (error 0.002 in cohort.csv).
  admissions.csv **cannot** tell these two rules apart; cohort.csv can.
- **Censoring by group.** G is estimated within each group; a person's weights use their own group's G.
- **Ties.** With `S0 = sum w e^{xb}` and `S0_D` the sum over the d events (their weight is 1), step l = 0..d-1 uses
  `D_l = S0 - (l/d) S0_D` (Efron) or `D_l = S0` (Breslow); `m_l` is the matching weighted mean of x.
- **Score residual** of person i:
  `L_i = [event 1](x_i - mean_l m_l) - sum_t sum_l a_il w_i(t) e^{x_i b}(x_i - m_l)/D_l`,
  where `a_il = 1 - l/d` if i is one of the d Efron events at t, otherwise 1.
- **Standard error.** `V = I^-1 (sum_i L_i L_i') I^-1`, I the observed information. No small-sample factor; the weights
  count as known. `se_from_information_not_for_inference` is the unadjusted one. `robust_wald` is `b' V^-1 b`.
  The pseudo log likelihoods have no valid likelihood-ratio test, so none is given.
- **cmprsk.** `crr` uses Breslow ties and factors `1 - c_u/n_u`, hence small coefficient differences on cohort.csv
  (up to 0.0018). Its standard error adds a term psi_i for the estimation of G, so it differs from the sandwich above
  (by less than 0.4%). `same_rules_*` are this script's values under crr's rules. With pooled censoring they reproduce
  coefficients and standard errors. The tie rule inside psi was found by trying 16 variants, not derived.
  **With censoring by group, crr's coefficients are reproduced but its standard errors are not** (relative difference
  0.0006): this is the one failed self-check, and its cause is unknown.

## Start-stop Cox
At risk at t: `start < t <= stop`, within the stratum. A row starting at t is not at risk at t. Partial likelihood,
observed information and the three overall tests as in `../survival`; no tie constant in the log likelihood.
Model-based standard errors only.

**Proportional hazards:** exact score test of theta = 0 in `b + theta*g(t)` inside the same tie method, with
`g(t) = 1 - KM(t-)`. The Kaplan-Meier uses the same delayed-entry risk sets and is pooled over strata. Per-term tests
free only that term's theta.

## Delayed entry
At risk at t: `entry < t <= exit`. Greenwood, log-log limits, median rule and log-rank variance as in `../survival`,
with these risk sets. Limits are `null` at S = 1 and S = 0, variance is `null` at S = 0. Rows are all distinct exit
times. `entered_since_previous_row` counts `previous time <= entry < t`, so the number at risk can rise.
- **Early zero.** If everyone at risk has the event, S = 0 from then on, whoever enters later; the median is at most
  that time and describes very few people. Software should warn. `conditional_on_event_free_at_2` restarts after it.
- **Gap.** If the risk set empties by censoring, S stays level until new people enter; nothing is known in the gap.
- `late_entry_WRONG_entry_ignored` holds deliberately **wrong** values: everybody at risk from 0.

## Accelerated failure time
`log T = x'B + sigma W`. W is the log of a unit exponential (Weibull; exponential has sigma = 1 fixed) or standard
normal (log-normal). Event: `log f_W(z) - log sigma - log t`; censored: `log S_W(z)`; `z = (log t - x'B)/sigma`.
- `loglik` is for T and **includes the Jacobian** `-sum log t` over events; `loglik_of_log_time` leaves it out.
- Standard errors from the observed information in (B, log sigma). AIC = -2 loglik + 2 (number of B, plus 1 if sigma
  is estimated). Likelihood-ratio test against the intercept-only model, sigma estimated again.
- Time ratio `exp(B)`. Weibull shape `1/sigma`, limits from the log scale. Hazard form `-B/sigma`, delta-method SE
  with the full covariance of (B, log sigma).
- Quantile p is the time by which a proportion p has had the event: `exp(x'B + sigma w_p)`, limits
  `exp(log t_p +- z se)`.
- Cox-Snell residual `-log S(t_i|x_i)`, no adjustment for censored rows.
- On cohort.csv other statuses count as censored: a cause-specific model, not a model of the cumulative incidence.

## Self-checks
Results and tolerances are in `expected.json` under `_self_checks`; all pass except the cmprsk item above.
- Every fit: zero gradient, information against numerical second derivatives of a separately coded likelihood, and a
  second optimiser from another start.
- Fine-Gray: weights by a second formula (`S(t-)G(t-) = Y(t)/n`) in an expanded start-stop table, the
  cumulative-incidence identity, equality with an ordinary Cox model without censoring, score residuals against
  derivatives in each case weight (every fifth person of the cohort), the 12-row case from exact fractions.
- Start-stop: splitting or joining rows with unchanged predictors leaves fits and PH tests unchanged; PH tests
  against the extended likelihood. With all entries 0 the earlier cohort.csv values are reproduced.
- Delayed entry: exact fractions, hand values, log-rank from Cox score pieces.
- AFT: density of T coded separately, closed-form exponential, one-equation Weibull shape, least squares for an
  uncensored log-normal, refit in hazard form for the SE of `-B/sigma`.

## No second derivation
The sandwich formula itself (only its pieces are checked; its coverage was not simulated), Greenwood with delayed entry
(second coding of the same formula), the log-log limits, the delta-method limits of quantiles (only the gradient is
checked), and the choice to pool the Kaplan-Meier over strata in g(t). No start-stop, delayed-entry or AFT value was
compared with other software.

## Not covered
Robust standard errors for start-stop data, Fine-Gray with strata, delayed entry or time-dependent predictors,
cumulative incidence predicted from Fine-Gray, adjusted curves with delayed entry, left- or interval-censored AFT,
other AFT distributions, and groups whose G reaches 0 before a later event.
