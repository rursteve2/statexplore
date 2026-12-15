# PF116 - residual covariance structures and nonlinear growth (v1.6.0, workstream F)

Synthetic data only (`generate.py`, seed 116001).

| File | Role |
|---|---|
| `balanced.csv` | 80 subjects x weeks 0, 2, 4, 6, 8 (10 % visits missing), heterogeneous AR-type residuals |
| `irregular.csv` | 60 subjects, continuous times in [0, 12], random intercept + continuous-time AR(1) |
| `sparse.csv` | occasions 1 and 6 jointly observed in 3 subjects (adverse: us_sparse, sparse_occasion) |
| `asymp.csv`, `logis.csv` | SSasymp / SSlogis growth with a random asymptote |
| `expected_oracle.json` | expected.py + tests/v160_long_oracle.py: numpy multivariate-normal (RE)ML with the structure's V(theta), numerical Satterthwaite df; nonlinear: independent Lindstrom-Bates fixed-point implementation (and the exact marginal ML for the record) |
| `reference_r.json` | reference.R: mmrm (cs/ar1/ar1h/csh/toep/us/sp_exp) and nlme as second engine (gls corCompSymm / corAR1 / + varIdent / corARMA(p = T-1) / corSymm + varIdent / varIdent / corCAR1; lme RI + corAR1 / corCAR1); nlme nonlinear (default and the app's control) |

Oracle vs native before any application run (max over cases): logLik abs <= 3.2e-6 (mmrm US; nlme 4.5e-9), fixed
effects abs <= 6.2e-6, SE rel <= 7.9e-5, Satterthwaite df rel <= 2.4e-4 (mmrm). C10 (RI + AR1, REML): the random-intercept
variance is at its boundary; nlme's logLik is 5.7e-7 above the oracle's.

Nonlinear: nlme reports the Lindstrom-Bates approximation, not the exact marginal ML (exact ML -515.662 vs LB -515.687 for
asymp). With nlme's default control the fit stopped 5e-4 log-lik units from the LB fixed point; with the application's
control (tolerance 1e-8, pnlsTol 1e-8, recorded fallback pnlsTol 1e-4 on PNLS step-halving failure) native vs the
independent LB: logLik 3.1e-8 / 8.8e-7, fixed effects <= 6.7e-7. Declared app comparison for the nonlinear route (no
optimised objective exists for LB): PAR vs the LB oracle (fixed abs 1e-4 max(1,|o|), SD abs 1e-3, SE rel 1e-3) and
logLik abs 1e-5. nlme nonlinear REML (N3) returns the ML fixed effects with sigma^2 x N/(N-p): refused
(l08.nonlinear.reml_unverified, OWN-160-09).

## Addendum (append-only)
`expected_addendum.py` -> `expected_oracle_addendum.json`: nonlinear curve / derivative SEs with the Lindstrom-Bates covariance
(LME-step Jacobian at the random-effect modes, as nlme reports). expected.py had used the Jacobian at the population curve
(found at the first app run: at t = 0 the curve is R0 exactly, and the app SE equals nlme's R0 SE while the original
oracle SE did not); the original entries are kept unchanged and not used for these SEs.
`expected_addendum2.py` -> `expected_oracle_addendum2.json`: the same with 5-point stencils (addendum 1 nested 2-point
differences lost ~3 digits for the SSlogis derivative at t = 12: SE 0.014585 vs 0.014615); addendum 1 is kept, not used.
