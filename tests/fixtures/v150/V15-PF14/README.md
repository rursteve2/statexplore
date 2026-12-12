# V15-PF14 — Teaching Studio 2.0 references (provisional id per handoff 09)

Independent references for the Teaching Studio simulations (SIM01-SIM11), worked examples and numeric exercises.
Pinned BEFORE the implementation it checks.

- `sim_reference.R` / `sim_reference.json`: analytic values from native R 4.6.2 base `stats` (power.t.test strict
  two-sided and one-sided power, theoretical population moments, design effect and the normal-approximation type I
  error of a naive analysis of clustered data, unadjusted FWER under independence, TOST power by one-dimensional
  integration over the pooled-SD distribution). Regenerate with
  `Rscript -e 'source("sim_reference.R")' > sim_reference.json`.
- Tolerance rule for Monte Carlo checks: a simulated proportion p_hat from R replications is compared with its
  reference p with an exact binomial acceptance region at two-sided 1e-4 (scipy.stats.binom quantiles); a simulated
  mean with its reference within 4.5 Monte Carlo standard errors. These are fixed before any run; seeds are fixed in
  the tests and never chosen after looking at results.
