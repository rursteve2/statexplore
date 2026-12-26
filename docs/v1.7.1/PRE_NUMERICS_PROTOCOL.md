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
