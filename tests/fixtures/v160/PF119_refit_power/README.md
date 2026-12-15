# PF119 - model-refit power (v1.6.0, workstream H; P01-P03, P06)

Synthetic designs only. Frozen BEFORE any StatExplore simulation output existed (commit order is the evidence).

| File | Produced by | Role |
|---|---|---|
| `designs.json` | written by hand (generator snippet in the commit) | frozen DGPs + planned analyses + replicate counts + seeds (17 scenarios), the rare-outcome refusal design and the PF054 known-covariance grid |
| `native_reference.R` | hand-written, independent of StatExplore code | pinned draw order (WS_POWER_NOTES.md 1.1) re-implemented from the text; direct lmerTest / lme4 / ordinal / geepack fits; pinned classification (1.3) |
| `native_<scenario>.csv` | `Rscript native_reference.R designs.json <dir> <scenario>` (R 4.6.2, the app's pinned library) | per replicate: dataset identity (h1, h2, n_obs at 17 digits), status, singular, estimate, p, decision |
| `data_<scenario>_rep<i>.csv` | same | the first replicate datasets written to disk (inspection) |
| `pf054_actual_R.csv` | copied unchanged from PF v0.17.0 public-1 `PF049_054/evidence/R_results/PF054/actual_R.csv` | known-covariance GLS z closed form (SE, power) - CF tier oracle for `P01.control.known_cov` |

Predeclared acceptance (CONTRACTS.md 0.1 MC tier, section 7):
- dataset identity EXACT for every replicate;
- decisions identical except optimiser ties (|p - alpha| < 1e-6 or a fit failing on one side only by an optimiser
  difference) <= 0.5 % of replicates, each listed;
- Type I (scenarios with `gate = type1`): app rejection rate <= alpha + 3 sqrt(alpha (1 - alpha) / R)
  (R = 2000 Gaussian: 0.0646; R = 1000 GLMM / GEE: 0.0707); 3-4 MCSE = REVIEW_REQUIRED, > 4 MCSE = FAIL;
- known covariance: SE and power CF (|a - o| <= 1e-10 max(1, |o|)) against `pf054_actual_R.csv`; the app's
  known-covariance MC replay rejection rate within 3 MCSE of the closed-form power (generator check).

Replicate counts: Type I gates R = 2000 (Gaussian; MCSE 0.0049) or 1000 (GLMM / GEE, cost; MCSE 0.0069); identity-only
scenarios 200-500 (they test identical decisions, not a rate).

## Amendment A1 (before any app run on the PF119 seeds; before the native outputs were committed)
A development smoke on different seeds (777) showed that `ordinal::clmm`'s Hessian check depends on the ORDER of the
grouping-factor levels (numeric 1, 2, ..., 20 vs the text order "1", "10", "11", ...). The structured-model route builds
its grouping factors from the ID labels as text (WS_MIXED_NOTES, pinned convention), so the native reference now builds
each grouping factor the same documented way (`factor(as.character(id))`, nested paths joined by " / ") instead of
`factor(numeric id)`. The model, data and test are unchanged; all native outputs were regenerated after the amendment.
