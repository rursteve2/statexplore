# V15-PF11 — MI predictions / contrasts on the valid scale (MI-R17) (provisional id)

Status: PROPOSED / pinned before `routes.predictions`. Inputs: the V15-PF07 fixed completions (`../V15-PF07`, pinned
with their SHA-256 there) and `grid.json` — explicit, data-independent prediction grids (codes for categories, the
exposure given explicitly for the Poisson rate model).

Configurations: P1 lm y ~ x1 + x2 + grp + arm3 (identity link, nu_com 154); P2 logistic ybin ~ x1 + grp (logit,
nu_com ∞); P3 Poisson count ~ x1 + grp with offset log(time) (log, nu_com ∞; the grid's exposure enters as the offset).

Oracle `oracle_native.R` (plain R): per completion `predict(se.fit = TRUE)` on the link scale; Rubin pooling with
mice 3.20.0 `pool.scalar`; response-scale values = inverse link of the pooled link estimate and pooled bounds. It also
records the INVALID naive alternatives (mean of per-imputation response-scale predictions; mean of their lower interval
ends) which the application must NOT produce. Second oracle in the tests: x0'beta_i and x0'U_i x0 from the V15-PF07
pinned per-imputation coefficients / covariances (independent algebra). Tolerance: link estimate / bounds 1e-9 × SE;
se, df, fmi 1e-9 relative; response values 1e-9 relative.

Adverse (tests): a grid row missing a predictor (data-dependent default refused), a category that is not a level
(stale grid), a nonfinite value, a non-positive exposure, a grid for a route without a verified prediction contract
(ordinal), and the naive averaged prediction / interval, which differ from the pooled values.
