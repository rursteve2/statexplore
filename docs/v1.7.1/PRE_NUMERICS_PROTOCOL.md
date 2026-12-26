# Numerical method for ML / MLR SEM fits in any units: protocol (written before the qualification grid)

Reason: review finding F1 to F3 of workstream `pre`. lavaan 0.7-4 uses absolute constants that assume variables of about
unit scale. Three places matter for the application's route:

| Place | Absolute constant | Effect |
|---|---|---|
| optimizer (BFGS) | parameters unscaled | stops at a point that is not the maximum: wrong estimates and chi-square |
| `lav_model_hessian` | step 1e-6 for every parameter | wrong standard errors, MLR sandwich and scaled tests |
| `lav_mvn_mi_h1_est_moments` (EM, FIML) | tolerance on raw moments, ridge below eigenvalue 1e-6 | wrong saturated log-likelihood, so wrong chi-square, for small units |

## Method

Convention unchanged: observed information, Hessian of the log-likelihood. The data and the fitted units are not changed.

1. `optim.parscale = "standardized"` (public lavaan option) with the BFGS pin of DEV-170-01.
2. Hessian: same five-point formula on lavaan's analytic gradient. Step for parameter j: d * u_j, u_j = 1 / sqrt(|H_jj|),
   the parameter's own unit in the likelihood (its standard error times sqrt(N) when the others are fixed), from a
   first pass of central differences. d = 1e-3, rounded to a power of two so that x + h is exact in floating point.
   Derivation of d: truncation error of the formula is of order d^4 = 1e-12 times the fifth derivative in these units;
   rounding is of order 1e-16 / d = 1e-13 times the condition of the gradient. Both stay far below 1e-6. lavaan's 1e-6
   has a rounding error of 1e-10 in the best units, and fails for a mean of 1e9 standard deviations.
3. EM of the saturated model on standardized copies of the columns (an affine transformation: the ML moments map back
   exactly), lavaan's own function and tolerances otherwise.

2 and 3 have no public option. The recorded script defines them in full and puts them in place of lavaan's two functions
only while the script's own model code runs; the originals are restored on exit, also after an error. Every consumer in
lavaan (standard errors, sandwich, scaled tests, modification indices, information) then uses the same Hessian. The
script stops with another lavaan version.

## Verification of every fit

At the reported solution x: gradient g, Hessian H, active constraints, n = the divisor lavaan uses. In units u_j and on the
tangent space of the constraints, the Newton step is s = H^-1 g and

    distance = sqrt(n g' H^-1 g)

This is the distance to the maximum in standard errors: no linear combination of the parameters is further than `distance`
standard errors from its value at the maximum, and chi-square exceeds its minimum by distance^2.

| Check | Limit | Derivation |
|---|---|---|
| distance | <= 1e-3 | an estimate moves by at most 0.001 SE, a z statistic by about 0.001, chi-square by 1e-6; below anything reported |
| H positive definite on the tangent space | smallest / largest eigenvalue > 0 | otherwise the point is not a maximum |
| asymmetry of H in units u_j | <= 1e-5 | lavaan's own limit, applied in scale-free units: accuracy of the derivative |

If the first or second fails, the whole result is not interpretable: estimates, chi-square and standard errors. No statement
about identification is made from such a point. If only the third fails, the standard errors are withheld.
The check applies to ML, MLR and WLSMV fits, every invariance step, both nested refits, and each bootstrap draw (with the
Hessian of the full-sample fit). It cannot detect a second local maximum.

## Qualification grid

Reference: the same model fitted with every variable in its original units (SD about 1), transformed exactly. For a subset
the reference is `tools/oracle170/semcore.py`.

- Data: `continuous.csv`, `missing.csv`, and a simulated set with skewed errors and unequal loadings (seed 1714).
- SD factors 1e-5, 1e-4, 1e-3, 1e-2, 1e2, 300, 700, 1e3, 4e3, 8e3, 1e4, 3e4, 1e5, 1e6, 1e7, 1e8.
- Scaled variables: marker a1; non-marker a2; marker b1; a1 and b2 in opposite directions; all.
- Means: a2, then all, shifted by 1e6 and 1e9 at SD 1.
- Models: CFA configural, equal loadings, scalar, strict (two groups); one group; unit factor variances; path; latent path.
- ML and MLR, listwise and FIML.

Accepted per cell: estimates within 1e-3 SE; standard errors within 1e-4 relative; standard, scaled and baseline chi-square
within 1e-6 relative (absolute below 1); CFI, TLI, RMSEA, SRMR within 1e-6.
The qualified range is the largest contiguous SD range in which every cell is accepted or is reported as not
interpretable. A cell that is outside these limits and passes the verification is a failure of the method, not of the cell.

## Extension 1 (before the qualification grid)

Reading lavaan's source for further absolute constants on the application's route gave these. They are treated in the same
scoped way; limits and grid are unchanged.

| Place | Absolute constant | Replacement |
|---|---|---|
| equality constraints in the optimizer | orthogonal basis that mixes parameters of different units | for equalities between two parameters, the basis of the same space with one column per estimated parameter |
| BFGS `abstol` | stops when the objective is below 2e-15; without the saturated constant it can be negative | `abstol = -Inf` (public control option) |
| starting values, parameter scale | variance of an item without observed values | unit taken from the groups that observed it; predictors keep their sample moments, so fixed.x stays TRUE (review F4) |
| `lav_model_info_augment_invert` | preconditions only when units differ by 1e6 | always preconditions |
| `lav_model_h1_acov` | drops information below 1.5e-8 of the largest | drops only zero information |
| `lavParameterEstimates` | standard errors below 1.5e-8 set to 0 | only 0 is 0 |
| `lav_residuals`, `lav_residuals_rescale` | residuals below 1e-4 / 1e-5 not standardized | the same limits relative to the variables' standard deviations; exact zeros only |
| `modindices` | rows dropped below 6e-6 information | the same limit relative to the candidate's own information |

The last four affect residual z values, SRMR and modification indices. The grid therefore also compares, through the
application, every block of the result.

## Extension 2 (after a comparison of every result block through the application; limits unchanged)

The first grid attempt was stopped and is kept in the private evidence: every FIML baseline model failed (an error in the
new starting-value function), and the comparison skipped measures that were missing in the reference. It now counts them.

| Place | Unit dependence | Replacement |
|---|---|---|
| standardized solution, delta method | forward differences with an absolute step: SEs up to 1.3 % off | five-point differences in each parameter's own unit |
| `check.vcov` | lavaan tests the raw covariance matrix: false "may not be identified" for small units | switched off; the application's own check is free of units |
| the application's information check | projected on the constraints before the units were removed: false "not identified" for strict models | units removed first |
| the application's covariance check | each variance scaled by itself, so a robust variance that is zero up to rounding looked regular | scaled by the model-based standard errors |
| the application's positive-definiteness check | eigenvalues of raw matrices | eigenvalues after removing the units |

Verification rule, stated more precisely: directions of the tangent space without curvature (eigenvalue below 1e-8 of the
largest) enter `distance` with their gradient. A point with zero gradient and a singular Hessian is a maximum of a model
that is not identified; the existing identification check reports it. A point that fails `distance` gets no statement about
identification.

The two functions named in "Method" have become twelve. They are replaced for the duration of the model code, not
re-implemented as separate calculations, because standard errors, sandwich, scaled tests, modification indices, residual
z values and the standardized solution call them inside lavaan: separate calculations would leave these on the old Hessian.

## Extension 3 (after the second and third stopped grid attempts; limits unchanged)

The second attempt (1,609 rows) had 104 results whose model solution was right and verified, but whose baseline chi-square,
CFI and TLI were wrong. They come from the independence model, which lavaan fits separately:

| Place | Fault | Replacement |
|---|---|---|
| `lav_mat_sym_force_pd` | adds a ridge, judged and sized in raw units, to the sample covariance: with different units the fixed variances of the predictors are wrong in the independence model of a path model | the same rule on the correlation matrix |
| `rescale.data = "auto"` | with widely different units lavaan refits the independence model on rescaled data (its NOTE) | switched off (public option): not needed any more, and no model is fitted on rescaled data |
| optimizer of the independence model | always `nlminb` scaled by the starting values: stops early for large means (FIML) | the model's own optimizer |
| BFGS `parscale` | second scaling by the size of the starting values: a mean far from 0 dominates | 1 for every (already standardized) parameter |
| starting value of a latent variance | constant 0.05 in raw units: at SD 0.01 one fit went to a second, genuine local maximum, which no stationarity check can see | 0.05 in the factor's unit, so that the whole search is the same in any units |

The independence model is now verified in every fit: its distance d makes its chi-square d^2 too large; allowed is 1e-6 of
that chi-square (the accepted relative error above). Otherwise CFI, TLI and the baseline chi-square are withheld. This does not see an error in fixed moments (the first row
of the table; I first blamed the rescaling, and a direct calculation of the baseline chi-square showed the real cause), so the
tests compare the baseline chi-square of a path model with that calculation.

## Extension 4 (after the sixth grid attempt; limits unchanged)

| Place | Unit dependence | Replacement |
|---|---|---|
| `lav_mat_sym_inverse` (FIML likelihood, sandwich, scaled tests) | inverts by eigenvalues in raw units and preconditions only when standard deviations differ by 1e6: up to that point digits are lost in proportion to the squared ratio (MLR: scaled chi-square 1.3e-3, SE 2.7e-4 off at an SD of 1e6) | always preconditions |

Correction of the grid's reference: shifting a predictor changes the intercept of its outcome (and that intercept's SE) by
definition, so `mean_all` in path models compares every parameter except intercepts.

## Extension 5 (additional cells; no change of method or limits)

The grid's means of 1e6 SD are not accepted in path models: there an observed predictor that far from 0 is numerically
collinear with the intercept (SE up to 6e-3 off, or no convergence). Added cells: means of 1e3, 1e4, 1e5 and 1e6 SD for a2, a3 and
all variables in the path, latent path, configural and strict models. The qualified mean is stated separately for observed
predictors of a regression and for all other variables.

## Extension 6 (round 2 of the review; written before its grid)

Findings: R2-1, FIML path models lose accuracy when a predictor's mean is 400 SD or more away from 0; R2-2, second-order
models are not free of units.

| Place | Cause | Change |
|---|---|---|
| optimizer, regressions with an intercept | intercept and slope are correlated by 1 - 1/(2 M^2) for a predictor mean of M SD, so BFGS works in a valley that is M times longer than wide | the slope is optimized while the outcome's mean at the predictor's mean is held (the coordinates of a centred predictor): x = x0 + T D Z z, T exact and linear, D the parameters' units, Z an orthonormal basis of all linear equality constraints in these coordinates. Data, model, likelihood and reported parameters are the same |
| equality basis (extension 1) | special case for simple equalities | the general basis above, for every linear equality |
| starting values, higher-order factors | lavaan starts a loading without data at 1 in raw units | 1 in the units of the two variables |

Limits: those of this protocol, plus: no accepted cell may be worse than v1.7.0's call on the same data (estimates, SEs, chi-square,
CFI, TLI, RMSEA, SRMR), unless both are inside the limits.

Grid A (means): 0, 10, 100, 200, 400, 700, 1000, 1500, 1900 SD, on one predictor, on two, and on predictors and outcomes together;
additionally a year (mean 2000, SD 5). Models: path (three outcomes), path with two groups, path with equal regressions, latent
path with observed predictors. ML and MLR, listwise and FIML. Four data sets: `continuous.csv` and `missing.csv` (renamed), and two
simulated ones (seeds 1761, 1762; n 300 and 600). Reference: the shifted column as stored, minus the constant, fitted; intercepts and
their SEs transformed exactly with the covariance matrix of the estimates.

Grid B (second-order models): G =~ A + B + C (marker, and unit variances), one and two groups, equal first-order loadings;
ML and MLR, listwise and FIML; three simulated data sets (seeds 1771 to 1773; n 400, 400, 800). SD factors 1e-4, 1e-3, 1e-2, 100, 1e4, 1e6
on a1, a2, c1, all, a1 and c1 in opposite directions, and random factors between 1e-3 and 1e3 for every item (two draws).

Because the optimizer's coordinates change for every ML / MLR fit, the whole earlier grid is repeated on the final text.

Additions after trial cells and before the full grid (limits and cells unchanged):

- The second-order failure was not caused by the starting values alone: lavaan divides the optimizer's coordinates a second time by
  the size of the starting values. It is switched off for these coordinates, which already carry the units.
- A factor that is regressed on an observed predictor with a mean beyond 10 SD: the map to centred coordinates contains products
  of loading and slope, so it is not linear. The likelihood of the same data is first maximized in the centred coordinates to get
  a starting point; lavaan's optimizer starts there; up to three Newton steps then shorten the distance.
- The Hessian is differentiated along directions that keep the implied means, and transformed back exactly.
- Trial runs: the first version failed for latent paths (43 of 67 trial cells accepted at most); kept in the private evidence.

First full run stopped (its files are kept): the repeated unit grid showed verified but wrong solutions for the `strict` model
with one SD of 1e6 or 1e7 (0.03 SE). The start had broken an equality between small parameters by the rounding of a parameter 1e12
times larger, and the solution check did not look at equalities. Changes: the start satisfies the constraints in the parameters' units;
the check counts a linear equality that does not hold, in standard errors; its curvature test uses the centred coordinates. All cells
are run again on the changed text. Because v1.7.0's call needs up to minutes for second-order models it never solves, the comparison
call is stopped after 4 seconds in grid B and counted as "no solution"; our own fits have no time limit.

Second full run: grid A's path model with equal slopes across groups did not converge for all variables at 1,900 SD in one data set
(v1.7.0 did; other cells needed up to 6,600 iterations). The start averaged the groups' slopes without their intercepts. It now
satisfies the constraints in the centred coordinates first. This code runs only for models with equality constraints; those cells
(`path_equal`, `groups_equal`, `loadings`, `scalar`, `strict`) count only as run on the final text.

Third full run: the robust CFI and RMSEA of the `strict` model under FIML differed by 3e-5 (SD 1e6) and 3e-3 (SD 1e7), which the summary
script had printed but not counted. The orthonormal basis of the constraints mixed unrelated parameters, and lavaan's unfitted model
behind these indices still used its own basis. The basis is now computed per group of connected parameters and used on every
route; tied parameters are identical to the last bit. The summary script counts the robust indices. Again only models with equality
constraints execute the changed lines. Results of models without such constraints may therefore come from the third run.
