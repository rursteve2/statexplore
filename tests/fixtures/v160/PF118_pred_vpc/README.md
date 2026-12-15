# PF118 - predictions, VPC and influence (v1.6.0, workstream E)

Data: PF113 (`nested.csv`, `crossed.csv`, `slopes.csv`) and PF114 (`pois_ri.csv`, `bin_probit.csv`) - no new data.
Oracle: `pred_oracle.py` (closed-form Gaussian algebra; scipy QUADPACK integration of marginal means, a different
method from the app's Gauss-Hermite rule; Nakagawa et al. 2017 Poisson observation-scale VPC). Cluster-deletion
influence is recomputed by independent native lme4 refits in the test (separate R call, not the app script).
Tiers: CF for Gaussian algebra (1e-10 relative), QUAD for marginal means (abs 1e-6), EXACT for refusal ids.
