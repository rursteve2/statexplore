# PF125 - group / time AMD (v1.6.0 workstream V / J: V01, V02, V04)

Synthetic data (`generate.py`, seed 125001, numpy PCG64, documented draw order; LF line endings):

| File | Design | Truth |
|---|---|---|
| long_gauss.csv | 40 subjects x 6 occasions (time 0..5) | y = 1 + 0.5 t - 0.05 t^2 + 0.8 trt + 0.3 w + u0 + u1 t + e; SD u0 1, u1 0.3, e 0.7 |
| long_count.csv | 40 subjects x 6 occasions | NB2 counts, theta 3, log mu = 0.3 + 0.1 t + 0.4 trt + u0 (SD 0.6) |
| clustered_binary.csv | 50 clinics x 8 rows | logit p = -0.8 + 0.6 x + u (SD 1.2) |
| clustered_ordinal.csv | 50 clinics x 8 rows, 4 classes | cumulative logit, thresholds (-1, 0.3, 1.5), slope 0.7, u SD 1 |
| crossed.csv | 12 raters x 20 items, fully crossed | y = 2 + 0.5 x + a_rater (SD 0.8) + b_item (SD 1) + e (SD 0.6) |

Oracles (independent of the application code):
- `tests/v160_amd_oracle.py`: the partition contract re-implemented in numpy from the contract text (units = text keys
  sorted as text, PCG64([seed, stream]) permutation, position r -> fold r % K + 1; forecast origins; crossed
  scenarios). It writes `folds_<case>.csv` (declared cases in its CASES table).
- `reference.R` -> `reference_r.json` (R 4.6.2, lme4 / ordinal / mmrm of the application library; versions in the
  JSON): V01 native ranking (logLik / df / AIC / BIC of the growth roster and of the Poisson / NB2 roster), and V02
  held-out predictions refitted natively on the oracle folds: Gaussian new-subject x'b (`re.form = NA`) and forecast
  conditional predictions (`re.form = NULL`), binary GLMM and ordinal CLMM marginal means by `stats::integrate`,
  NB2 marginal mean in closed form exp(eta + s^2 / 2), crossed new-rater (`re.form = ~ (1 | item)`,
  `allow.new.levels`) and new-both (`re.form = NA`), mmrm AR(1) new-subject x'b.

Tolerance tiers (CONTRACTS.md 0.1), declared before any comparison with the application:
- partitions, row ids, candidate order, refusal ids: EXACT;
- V01 ranking: logLik OBJ (app within 1e-6 abs of the native optimum), AIC / BIC CF on the same logLik and df,
  ranking order EXACT;
- V02 predictions: Gaussian / linear predictors PAR (abs <= 1e-4 max(1, |o|)); marginal probabilities and means
  abs <= 1e-4 (independent optimisation + different quadrature);
- V02 conditional routes (GLMM / CLMM / MMRM): `CALIBRATION.md` (MC tier) in addition.

Disclosure: before this folder was committed, a pipeline smoke run of the application (growth search and
new-subject / forecast validation on long_gauss.csv) was made to check that the route runs; no reference existed
yet and nothing was compared or tuned.

Addendum 1 (append-only): `reference_addendum.R` -> `reference_addendum_r.json`. The first V01 count-roster
comparison found the application's NB2 log-likelihoods 7.5e-6 / 9.9e-6 ABOVE the native values of `reference.R`
(lme4's default PIRLS tolerance 1e-7 stops short of the Laplace optimum; the structured route declares 1e-12,
mixed_struct.GLMER_CONTROL). The addendum refits the same four count models natively with that declared tolerance;
the OBJ comparison (abs 1e-6) uses it; the default-tolerance values stay in reference_r.json, unchanged.
