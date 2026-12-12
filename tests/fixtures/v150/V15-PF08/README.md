# V15-PF08 — conditional MI routes on actual fits: NB2 / quasi-Poisson / Gamma, robust HC, ordinal, multinomial, ANOVA terms and marginal means, Pearson correlation, one proportion, r × c chi-square (D2), equivalence / noninferiority (provisional id)

Status: PROPOSED / pinned before the application enables MI-R06 – R11. Fixed completions (no stochastic claim).

## Data (synthetic) — `gen_data.R` (seed 15008, mice 3.20.0)
n = 200: `grp` (1 A / 2 B), `arm3` (1 Control / 2 Low / 3 High), `x1`, `x2`, `time` (exposure, complete), `ynb` (NB2
counts, theta 2), `ygam` (Gamma, log-linear mean), `y` (heteroscedastic continuous), `yord` (4 ordered categories),
`ynom` (3 nominal categories). MAR missingness on x1 (20), ynb (26), ygam (23), y (35), yord (27), ynom (20); 84
complete cases. m = 5 completions (PMM continuous / counts / Gamma, polr for yord, polyreg for ynom).

## Configurations
| id | route | production key / options | pooled estimand | nu_com |
|---|---|---|---|---|
| G1 | MI-R06 | glm_nb2 ynb ~ x1 + grp, exposure time | log-rate coefficients (cov. conditional on theta); theta per imputation | ∞ |
| G2 | MI-R06 | glm_quasipoisson ynb ~ x1 + grp, exposure time | log-rate coefficients, Pearson-scaled covariance; D1 of both slopes | residual df |
| G3 | MI-R06 | glm_gamma ygam ~ x1 + grp | log-mean coefficients, Pearson-scaled covariance | residual df |
| H1 / H2 | MI-R07 | lm_robust y ~ x1 + grp + arm3, HC3 / HC1 | coefficients with the HC covariance; contrast High − Low; D1 arm3 | residual df |
| O1 | MI-R08 | ordinal_reg yord ~ x1 + grp | thresholds 1\|2, 2\|3, 3\|4 and location coefficients (clm) | ∞ |
| N1 | MI-R08 | multinom_reg ynom ~ x1 + grp, reference 1 | category-specific coefficients 2:·, 3:· | ∞ |
| A1 | MI-R09 | anova_factorial y ~ grp × arm3 (sum-to-zero) | coefficients; D1 per term (Type III Wald); equal-weight marginal means of arm3 and their pairwise differences (+ Holm over the pooled p) | residual df |
| A2 | MI-R09 | anova_oneway y ~ arm3 | as A1 | residual df |
| R1 | MI-R10 | cor_pair x1, y (Pearson) | Fisher z = atanh r, U = 1/(n − 3), tanh bounds | ∞ |
| P1 | MI-R10 | prop_one ynom, event 3, p0 = 0.3 | logit p, U = n/(k(n − k)), test of logit p = logit 0.3, inverse-logit bounds | ∞ |
| X1 | MI-R10 | assoc_table ynom × arm3 (Pearson chi-square, no Yates) | D2 of the 5 chi-square statistics, k = 4 | — |
| E1 | MI-R11 | equivalence_tost, Welch design y by grp (A − B), margins −1 / 1, alpha 0.05 | pooled difference; component log p and the 90% CI from the pooled estimate, T and BR df | min Welch df |
| E2 | MI-R11 | noninferiority, Welch y by grp, margin −1, higher better | pooled difference; one-sided log p and 95% lower bound | min Welch df |

## Oracles
1. `oracle_native.R`: plain R per completion (MASS::glm.nb, glm with Pearson dispersion, sandwich::vcovHC,
   ordinal::clm, nnet::multinom (reltol 1e-15), lm with contr.sum, emmeans marginal means / pairs, cor, chisq.test);
   pooling mice 3.20.0 `pool.scalar`, `D2.chisq`; mitml 0.4-5 `.D1`, `.D2`; MASS::polr (reltol 1e-15) as a second
   ordinal fit (agreement 8e-8 SE).
2. `oracle_python.py`: numpy / scipy only — direct NB2 likelihood maximisation, IRLS + Pearson phi, closed-form HC3 /
   HC1, sum-coded OLS, Newton multinomial MLE, Fisher z, logit proportion, Pearson X², Welch.
`build_expected.py`: agreement per configuration with derived optimizer tolerances (G1 1e-5 SE, G2 cov 1e-5, G3 1e-5,
N1 1e-5; all others 1e-12; log `logs/oracle_agreement.log`, 0 disagreements) and `expected.csv` (native values; classes
`fit` / `pool` 1e-9 × scale, `fit_opt` / `pool_opt` 1e-5 × scale for N1 because the production multinomial is fitted
by rule 2 (Newton to the MLE) while the native oracle is nnet).

## Adverse
`gen_adverse.py` → `adverse/AL_*`: exact aliasing (x2 = 2·x1) produced by the imputed values of completed dataset 1
only → the production lm refuses that fit → pooled result withheld (`fit_failed`, imputation 1). Quasi-Poisson /
Gamma records must carry the `mi.metric.lrt_quasi` refusal (no LRT / D2 / D3 for them); per-imputation theta / phi are
reported, never pooled.

Reproduce: `Rscript gen_data.R <dir> <app lib>; Rscript oracle_native.R <dir> <app lib> <ref lib>;
python oracle_python.py; python build_expected.py; python gen_adverse.py`. SHA-256: `SHA256SUMS`.
