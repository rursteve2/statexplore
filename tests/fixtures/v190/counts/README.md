# Count model reference values, StatExplore v1.9.0

Independent values coded from the definitions with numpy/scipy only. statsmodels, scikit-learn and the application source
were not used or read. `python make_reference.py` rebuilds `expected.json` from the stored CSVs; `--regenerate` also rebuilds
the synthetic CSVs (seed 19102). The CSVs are the authoritative inputs. Set `RSCRIPT` (path of Rscript, with pscl on `R_LIBS`)
to rerun the pscl comparison; otherwise the stored block is kept.

| File | Content |
|---|---|
| nurses.csv, targets.csv | copies of the handoff fixture and its targets |
| counts2.csv | 400 synthetic independent persons: count, hours, group, x, unit (A, B, C); extra zeros and NB2 variation |
| truncated.csv | the 161 rows of counts2 with a positive count (ids kept); for testing the arithmetic, not an example of valid use |
| edge_*.csv | six small fixed data sets |

## Models
mu = exp(x'b + log(hours/100)); the offset enters the count part only. Reference levels: group 0, unit A. f = Poisson or NB2
(`var = mu + mu^2/theta`). Log-likelihoods are full (they include `-log y!`). Theta counts as a parameter in the AIC.

| Name | Zero part | P(0) | Marginal mean |
|---|---|---|---|
| poisson, nb2 | none | f(0) | mu |
| zip, zinb | logit p, p = probability of an EXTRA ZERO | p + (1-p)f(0) | (1-p)mu |
| hurdle_* | logit q, q = probability of a POSITIVE count | 1-q | q mu/(1-f(0)) |
| zt_* | none, zeros impossible | 0 | mu/(1-f(0)) |

Formulas: nurses `group` in both parts. counts2 ordinary `group + x + unit`; two-part count `group + x`, zero part `x + unit`.
truncated `group + x + unit`. Parameter order everywhere: count, zero part, log(theta).

- SE: inverse of the analytic observed information of the full likelihood, all parameters jointly. Limits: estimate +- 1.959964 SE.
  Theta limits are exp of the log(theta) limits. The z and p of log(theta) test theta = 1, which is rarely of interest.
- Marginal variance: `c(mu + mu^2(1+1/theta)) - mean^2`, c = 1-p, q/(1-f(0)) or 1/(1-f(0)) (1/theta = 0 for Poisson).
  Pearson residual = (y - marginal mean)/sqrt(variance); no leverage or degrees-of-freedom correction.
- `distribution`: P(Y=k) at each person's own hours, averaged over rows; the last entry is k > 10.
- Profiles at hours = 100: group 0 and 1 (nurses); group 0, x 0, unit A and group 1, x 1, unit B (others). Delta method on the
  log marginal mean with the full covariance; limits exp(log mean +- z SE). `se_p0` is on the probability scale.
- hours instead of hours/100: the count intercept moves by -log(100) = -4.605170186. Nothing else moves.

## Edge verdicts
`limiting_loglik` is the supremum, not a maximum. Estimates under `limiting_estimates`/`group0_only` are the finite part of that
limit: they help testing and are not results to report.

| File | Verdict |
|---|---|
| edge_zero_group | No finite group effect in any model. Hurdle: logit slope to -inf, count slope not estimable. Zero-inflated: only P(0)=1 is known in group 1; p -> 1 and mu -> 0 give the same likelihood |
| edge_no_zero_group | Hurdle: logit slope to +inf, count part regular. Zero-inflated: extra-zero slope to -inf (p = 0 in group 1), count part only as a limit |
| edge_all_positive | Zero part not estimable. Zero-inflated equals the ordinary model; hurdle equals the truncated model |
| edge_all_zero | Refuse every model; likelihood rises to 1 (log-likelihood 0) |
| edge_p_to_zero | 2 zeros, Poisson expects 2.65 and NB2 6.14: p -> 0, log-likelihood equals the ordinary model |
| edge_theta_to_infinity | ZINB and NB2 hurdle: theta -> inf, log-likelihood equals ZIP / Poisson hurdle. Ordinary NB2 has a finite theta |

An optimiser will often stop at a large finite value (for example a logit of -15) and print an SE. That is not an estimate.

## Self-checks
All pass; errors and tolerances are in `_self_checks`.
- All 24 count targets of the handoff.
- Likelihood against separate code built on scipy.stats; gradient and Hessian against complex-step derivatives, and the information
  against second differences of the separate likelihood; BFGS from 4 random starts finds the same maximum.
- Each hurdle fit equals a logistic regression plus a truncated fit on the positive rows.
- Mean, variance and total probability by summing P(Y=k) (row with the largest mean); delta gradients against differences.
- Edges: limits reached, profile likelihood monotone, boundary scores negative, a free simplex search never exceeds the limit.
- pscl 1.5.9 (`second_opinion_pscl`, not part of the values): estimates within 7e-8, SEs within 2e-7.

## Not covered or checked only once
- The profile SEs rest on the checked covariance and gradients; no other program was compared. Edge verdicts, ordinary Poisson/NB2
  and the log-likelihood of the stand-alone truncated fits were not compared with R (pscl has no stand-alone truncated model).
- Robust SEs, likelihood-ratio or Vuong tests, influence, quantile residuals, separation by a continuous predictor, theta -> 0 in
  truncated NB2, weights, repeated measures, exposure errors, large data.
