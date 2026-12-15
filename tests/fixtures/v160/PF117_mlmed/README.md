# PF117 - multilevel mediation and moderation (v1.6.0, workstream G)

Synthetic data only (`generate.py`, seed 117001; true parameters in `TRUTH`). Manifest DGPs: the between component of
a level-1 variable is its observed cluster mean, so the app's regression estimands are the true values.

| File | Produced by | Role |
|---|---|---|
| `med111_opp.csv` | generate.py | 1-1-1, 40 clusters (6-14), opposite-sign within (+) / between (-) indirect effects |
| `med111_rs.csv` | generate.py | 1-1-1 with random a_j, b_j (SD .3 / .3, corr .6 -> sigma_ab = .054), 80 clusters |
| `med211.csv` | generate.py | 2-1-1 (X level 2), 50 clusters |
| `med221.csv`, `med221_ics.csv` | generate.py | 2-2-1, 60 clusters (4-20); `_ics` = informative cluster size (a path .8 in clusters >= 12, .2 otherwise) |
| `modmed_first.csv` | generate.py | 1-1-1 + level-2 W moderating the within a path |
| `modmed_second.csv` | generate.py | 1-1-1 + level-1 W (W_w) moderating the within b path |
| `mod_cross.csv` | generate.py | M05: x level 1, w level 2, random x slope (y); within-level control x x w1 (y2) |
| `mod_glmm.csv` | generate.py | M05 binary outcome, logit GLMM, x x w |
| `few_clusters.csv` | generate.py | first 8 clusters of med111_opp (m03.too_few_clusters) |
| `med111_opp_binm.csv` | generate.py | binary mediator (m04.nonlinear) |
| `expected.json` | expected.py + med_oracle.py (+ PF113 lmm_oracle.py for Satterthwaite df) | independent numpy REML (cluster-wise GLS, own optimiser, multistart), stacked varIdent model, numerical-Hessian covariance of the nlme natural parameters, OLS / WLS; no statexplore import |
| `reference_r.json` | reference.R | native lme4 / lmerTest / nlme (stacked) / glmer, and lavaan two-level SEM (oracle library) for the 2-2-1 cross-check; written independently of the app's scripts |
| `calibration_plan.json` | by hand, before any run | MC calibration conditions, truths, replicate counts, bands and route mapping (predeclared) |

## Oracle vs native (before any app run)

- Separate REML equations (med111_opp, med211, modmed_first, modmed_second): beta abs <= 5.1e-9, SE rel <= 1.6e-7,
  Satterthwaite df rel <= 2.8e-6.
- Stacked fixed-path model (nlme REML, varIdent): beta abs <= 3.9e-5, SE rel <= 2.9e-6, G abs <= 2.1e-5; oracle
  logLik 7e-10 above nlme.
- Stacked random-path model: beta abs <= 1.0e-5, SE rel <= 5.0e-6, G abs <= 5.4e-6, sigma_ab abs 1.2e-6, natural
  parameters abs <= 8.3e-5; oracle logLik 3.8e-8 above nlme. Var(sigma_ab) by the delta method from nlme's apVar vs
  the oracle's numerical Hessian: rel -0.8 % (predeclared tolerance rel 2e-2; finite-difference Hessians).
- 2-2-1 cluster-level OLS / WLS: CF (<= 2.2e-16); b path REML beta abs <= 6.9e-10. lavaan 0.7.4 two-level SEM (ML)
  cross-check of the 2-2-1 estimand: a .6403049 vs cluster OLS .6403015, b .4143789 vs lme4 ML .4143776.
- M05 cross-level conditional effects (REML, random slope): estimate abs <= 5.4e-7, SE rel <= 1.5e-6, Satterthwaite
  df rel <= 1.1e-5 (an earlier draft of mod_cross had a boundary fit - slope correlation -1 - where lmerTest (160 df)
  and the unconstrained-parameter oracle (39 df) disagree; the slope SD was raised to .35 BEFORE any app run, and the
  boundary case is not used for df checks).

App comparisons use the CONTRACTS.md 0.1 tiers declared in docs/v1.6.0/WS_MED_NOTES.md 1.7.

## Addendum (append-only, 2026-12-15) - restricted stacked random part

The original oracle / native fits of the stacked model used an unstructured 4 x 4 random part (`expected.json`,
`reference_r.json`, kept unchanged). On `med111_rs.csv` that model put the between b path at -0.54 (truth 0.3; separate
equations 0.32) with a Wald SE of 0.12: with M_b in the Y equation, a free covariance of the M and Y random intercepts
is nearly collinear with b_b, so b_b lies on a likelihood ridge (the restricted model's REML logLik is only 2.2 lower).
Before any calibration run the app adopted the restricted structure (WS_MED_NOTES 1.8): random paths (a_j, b_j)
unstructured, dv-specific random intercepts independent of each other and of the paths; fixed-path stacked model with
independent intercepts.

| File | Produced by | Role |
|---|---|---|
| `expected_addendum.json` | expected_addendum.py + med_oracle.py `BlockedClusterLMM` (appended) | numpy REML of the restricted structures; numerical-Hessian covariance of the nlme natural parameters (pdBlocked order) |
| `reference_addendum_r.json` | reference_addendum.R | native nlme fits of the same structures (`lmeControl(msMaxIter = 500, msMaxEval = 2000, maxIter = 500)`) |
| `calibrate.py` | by hand | calibration driver: runs the app's own R helpers (`analysis/mlmed_r.py`) and equation specification on DGP replicates generated in R (`calibration_plan.json`); `summarize` writes `calibration_results.json` |

Oracle vs native (restricted): random-path model beta abs <= 4.0e-7, SE rel <= 2.8e-6, oracle logLik 2.8e-9 above
nlme, sigma_ab .0571515 vs .0571512, natural parameters abs <= 7.8e-5, Var(sigma_ab) (delta method, apVar vs
numerical Hessian) rel 0.43 %; fixed-path stacked models beta abs <= 4.1e-8 and equal to the separate REML equations
(abs 1.0e-9).
