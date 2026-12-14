# SX150-AUD-004 — covariance symmetry check (v1.5.1, mcar)

`asym_matrices.json`: 688 covariance matrices written by `oracle_asym.R` (R 4.6.2, app `r/library` read only,
seed 20261213, synthetic data) — the kinds the MI routes pool: `lm` / `glm` (binomial) / `ordinal::clm` vcov, the
HC0 / HC3 sandwich exactly as `analysis/robust.py` builds it (B %*% crossprod(X, w X) %*% B) and the multinom
covariance exactly as `analysis/multinom_rule.py` `sx_mn_vcov`, over predictor units 2^-20 .. 2^20 and collinearity
rho 0 .. 0.99999. Values have 17 significant digits (exact binary64 round trip). Per matrix R records
`rel_max` (max|A - A'| / max|A| / eps), `rel_corr` (max |A_ij - A_ji| / sqrt(A_ii A_jj) / eps) and `kappa`
(condition number of the correlation-scaled symmetric part).

    Rscript oracle_asym.R <this dir> <app r/library>

Every matrix is a valid covariance (R's own output, symmetric to rounding). v1.5.0 refused 102 of them
(`asymmetric_covariance`: HC and multinom with collinear predictors) and a purely relative 64 eps max|A| rule would
refuse 117. Measured bound: rel_corr / max(1, kappa) < 2.8 for every matrix (the candidate's declared bound is 64).
