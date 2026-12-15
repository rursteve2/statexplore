# PF125 - predeclared calibration of the V02 conditional routes (GLMM / CLMM / MMRM validation)

Committed BEFORE any application run of these routes (OWN-160-09: a conditional V02 route whose predeclared
calibration fails ships as a typed refusal with the failed evidence attached). Bands follow CONTRACTS.md 0.1 (MC tier
and the MC multiplicity rule); nothing here is changed after results are seen. The harness is
`tests/v160_amd_calibrate.py`; its output goes to `E:\sx_v160_work\amd\calibration\` (resumable, one JSON per
replicate) and the summary into docs/v1.6.0/WS_AMD_NOTES.md.

## What is calibrated

The held-out prediction of each route, computed by the application route (`discovery.amd16_cv.run_validation`,
target "cluster" = new clusters / new subjects, K = 5 grouped folds, fixed candidate = the generating model's
structure, validation seed 125), on datasets simulated from a known truth. The estimand is the **marginal mean
response of a new cluster** (GLMM: E_u[logistic(x'b + u)], CLMM: E_u[P(Y <= k | x, u)], MMRM: x'b). Calibration in
the large: over held-out rows, E[y - prediction] = 0 for a correct marginal prediction.

| Route | Truth (per replicate) | Statistic per replicate r | Checks |
|---|---|---|---|
| GLMM (glmer, Laplace, binary logit) | 30 clusters x 8 rows; x ~ N(0, 1); logit p = -1 + 0.5 x + u, u ~ N(0, 1.5^2) | d_r = mean over held-out rows of (y - p_hat) | 1 check |
| CLMM (clmm, Laplace, cumulative logit) | 30 clusters x 8 rows; 4 classes; logit P(Y <= k) = theta_k - (0.7 x + u), theta = (-1, 0.3, 1.5), u ~ N(0, 1.5^2) | d_rk = mean of (1[y <= k] - P_hat(Y <= k)), k = 1, 2, 3 | 3 checks |
| MMRM (mmrm, AR(1), REML) | 30 subjects x 5 occasions (time 0..4); y = 1 + 0.3 t + 0.5 x + e, e AR(1) rho = 0.6, sigma = 1; x subject-level N(0, 1) | d_r = mean of (y - y_hat) | 1 check |

R = 200 replicates per route; data generator numpy PCG64([125900 + route offset (GLMM 0, CLMM 1, MMRM 2), r]),
r = 1..200 (documented draw order in the harness).

**Band (each check).** |mean_r d| <= 3 MCSE **and** |mean_r d| <= delta, MCSE = sd_r(d) / sqrt(R);
delta = 0.01 (probability scale) for GLMM and CLMM, delta = 0.05 (outcome units, sigma = 1) for MMRM.
**Failed / unscored parts.** A replicate with any failed part is counted; if more than 5 % of the replicates have a
failed part the route FAILS (invalid replicate rule, CONTRACTS.md 0).
**Multiplicity.** One check between 3 and 4 MCSE: REVIEW_REQUIRED (investigated, no rerun with a new seed); beyond 4
MCSE, or two or more failing checks in one route: FAIL.
**Power control (must fail).** The same replicates with the fixed-part plug-in prediction (logistic(x'b) / P(Y <= k |
u = 0)) must show |mean d| > 3 MCSE for GLMM and for at least one CLMM threshold: this shows the check detects the
conditional-at-zero error that the marginal prediction corrects. If the power control does not fail, the calibration
is INCONCLUSIVE and the route is not enabled.

## Exactness against native R (also required, PF125 data)

Held-out predictions of the application vs independent native refits on the same partitions (`reference.R`, folds
rebuilt by `tests/v160_amd_oracle.py`, an independent numpy implementation of the partition contract):
- Partitions: EXACT (row ids per part).
- Linear predictors / Gaussian predictions: PAR tier (abs <= 1e-4 max(1, |o|)).
- Marginal probabilities: abs <= 1e-4 (the native refit is an independent optimisation, PAR tier; the integral is
  computed by stats::integrate, a different rule from the application's Gauss-Hermite product rule).

## Outcome rule

PASS (every check in band, power control fails as required, exactness passes) -> `CALIBRATION[route] = passed` in
`discovery/amd16_cv.py` and the route is enabled; anything else -> the route ships as its typed refusal
(`v02.validation.<route>.uncalibrated`) and the evidence is listed in the release record.
