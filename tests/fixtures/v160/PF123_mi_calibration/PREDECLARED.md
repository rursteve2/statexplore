# PF121-PF123 MI calibration designs and acceptance bands (PREDECLARED, workstream I, v1.6.0)

Committed BEFORE any calibration replicate or app output for these routes was produced. Bands follow CONTRACTS.md 0.1
(MC tier) and section 8 (I05: m = 20, R = 1000, bias delta = 0.02). Nothing below is tuned after results; an isolated
check between 3 and 4 MCSE is REVIEW_REQUIRED, any check beyond 4 MCSE or two or more failing checks in one route is
FAIL (MC multiplicity rule). Failed replicates (errors, non-convergence, invalid bootstrap > 5 %) are counted and
reported, never redrawn. Seeds: replicate r of study S uses `set.seed(<S base> + r)`; no seed is ever skipped.

The calibration scripts are NATIVE R (mice 3.20.0, lme4, survey from the bundled library) written independently of
the StatExplore source; they implement the SAME procedure the app route implements (method, predictor codes, m,
estimator, within-imputation variance, pooling convention). App = native equivalence on identical completed datasets
is shown separately by the CF / REPLAY fixture tests (PF122_mixed_pool, PF124_mi_contrasts, PF123 fixtures).

MCSE: coverage sqrt(c(1 - c)/R) evaluated at c = 0.95; bias MCSE = SD(estimates)/sqrt(R).
Coverage band: |c_hat - 0.95| <= 3 sqrt(0.95 x 0.05 / R). Bias band: |mean - theta| <= 3 MCSE AND <= delta.

## C1 - I01 PMM guidance (PF121), base seed 121000
DGP: n = 200; x ~ N(0,1); y = 1 + 0.8 x + e, e ~ N(0,1). Cells: TAIL (y missing with probability 0.8 when x > its
sample 75th percentile) and MCAR (y missing with probability 0.25). Imputation: mice, method pmm (donors 5) or norm,
predictor x, m = 20, maxit = 10. Analysis: lm(y ~ x) per completed dataset, Rubin / Barnard-Rubin pooling
(mice::pool, dfcom = n - 2). Estimand: slope 0.8. R = 500 per (cell, method).
Flag metric per replicate (the app's predeclared rule, implemented independently in R): OLS of y on x in observed
rows; share of missing rows whose fitted value lies outside the observed rows' fitted range (beyond) or outside their
5 % / 95 % quantiles (outer); flag when n_missing >= 5 and (beyond >= 0.05 or outer >= 0.30).
Acceptance: (a) flag rate TAIL >= 0.90 and MCAR <= 0.05; (b) norm in TAIL and both methods in MCAR meet the bias
(delta 0.05) and coverage bands. pmm in TAIL is a CHARACTERISATION (the known limitation V150-PF17-01), reported, not
a pass criterion.

## C2 - I03 / I04 two-level imputation + pooled LMM / GLMM fixed effects (PF122), base seed 122000
DGP: J clusters x n_j rows; w ~ N(0,1) per cluster (level-2), x ~ N(0,1) (level-1), z ~ N(0,1) auxiliary;
u0 ~ N(0, tau0^2), slope deviation u1 ~ N(0, tau1^2); y = 1 + (0.5 + u1) x + 0.4 w + u0 + e, e ~ N(0, 1);
tau0^2 = ICC / (1 - ICC). Missingness: y missing with probability plogis(-1.4 + 0.8 z); x missing 10 % MCAR.
Cells: A (J = 30, n_j = 10, ICC 0.1, tau1 = 0), B (J = 60, n_j = 5, ICC 0.3, tau1 = 0),
C (J = 40, n_j = 8, ICC 0.2, tau1 = 0.3, random slope of x in imputation (code 2) and analysis),
D (GLMM: J = 40, n_j = 8, ICC 0.2 on the latent scale; b ~ Bernoulli(plogis(-0.3 + 0.7 x + 0.4 w + u0)),
b missing with probability plogis(-1.6 + 0.6 z), x missing 10 %; 2l.bin for b, 2l.lmer for x).
Imputation: mice 2l.lmer for y and x (2l.bin for b), cluster code -2, predictors w, z and the other targets (code 1),
m = 10, maxit = 5. Analysis: lmer(y ~ x + w + (1 | g), REML) [cell C: (1 + x | g)]; D: glmer(b ~ x + w + (1 | g),
binomial, nAGQ = 1). Pooling: Rubin with complete-data df = Inf (Rubin 1987 df). Estimands: x slope 0.5 (D: 0.7) and
w effect 0.4. R = 500 per cell. Bands: bias delta = 0.05, coverage band at R = 500. Comparator (characterisation
only): single-level pmm with the cluster ignored, cell B.

## C3 - I05 pooled reliability / ICC / variance components (PF123), base seed 123000
alpha: k = 5 continuous items, one factor, loadings 0.7, uniquenesses 0.51, n = 200 (cell A1) and n = 100 (A2);
items 1-3 missing with probability plogis(-1.8 + 0.7 v) (v fully observed auxiliary correlated 0.5 with the factor).
Imputation pmm (items + v), m = 20, maxit = 10. Per completed dataset: alpha (sample covariance); within variance
= van Zyl, Neudecker & Nel (2000) normal-theory asymptotic variance / n; theta = ln(1 - alpha), U = Var(alpha) /
(1 - alpha)^2; Rubin pooling with complete-data df = Inf; interval back-transformed. Estimand: population alpha
(from the true covariance). R = 1000 per cell. Bands: bias delta 0.02 (alpha scale), coverage band at R = 1000.
ICC(1) and variance components: balanced one-way design, 40 clusters x 5, ICC 0.2 (cell I1) and 0.4 (I2);
y = mu + a_j + e; y missing with probability plogis(-1.5 + 0.7 v), v auxiliary (v = 0.5 (a_j + e) + N(0, 0.75)).
Imputation 2l.lmer (cluster -2, v code 1), m = 20, maxit = 5. Per completed dataset: one-way ANOVA MSB / MSW;
ICC = (MSB - MSW) / (MSB + (k - 1) MSW); z = 0.5 ln((1 + (k - 1) ICC) / (1 - ICC)), U = k / (2 (k - 1) (J - 2));
sigma_w^2 = MSW, U(log sigma_w^2) = 2 / (N - J); sigma_b^2 = (MSB - MSW) / k, U(log sigma_b^2) =
[2 MSB^2 / (J - 1) + 2 MSW^2 / (N - J)] / (k^2 sigma_b^4). Rubin with df = Inf. Estimands: ICC, log sigma_b^2,
log sigma_w^2 (true values). R = 1000 per cell. Bands: ICC bias delta 0.02; log variance bias delta 0.05;
coverage band at R = 1000. A replicate with sigma_b^2 <= 0 in any imputation is "withheld" (counted; the
withheld rate is reported; coverage is computed over non-withheld replicates and the withheld rate must be <= 5 %).

## C4 - I06 factor inference after MI (PF123), base seed 123500
p = 6 items, 2 orthogonal factors; loadings items 1-3 on F1 = (0.75, 0.65, 0.55), items 4-6 on F2 = (0.75, 0.65,
0.55), zero cross-loadings, uniquenesses 1 - lambda^2; n = 300. Item 1 missing with probability plogis(-1.5 + 0.8
item5), item 4 with plogis(-1.5 + 0.8 item2). Imputation pmm, m = 10, maxit = 10. Per completed dataset:
factanal(2 factors, varimax). Reference: factanal on the average correlation matrix (n.obs = n), varimax. Alignment:
permutation and signs maximising the sum of Tucker congruences with the reference; minimum congruence < 0.90 =
structure mismatch (counted). Within variance: nonparametric bootstrap B = 100 within each completed dataset, each
bootstrap solution aligned to the same reference; invalid bootstrap fits counted (> 5 % in an imputation = withheld).
Rubin per loading with df = Inf. Estimand: the true loading matrix (12 entries). R = 400. Bands: bias delta 0.03 and
coverage band at R = 400 for each of the 12 entries (MC multiplicity rule applies across the 12 checks).

## C5 - I08 survey-design MI feasibility (PF122 / PF123), base seed 124500
Finite population N = 20000, 4 strata (8000, 6000, 4000, 2000 units), PSUs of 50 units; stratum effect h = 0..3;
x ~ N(0.3 h, 1); PSU effect v ~ N(0, 0.3^2); y = 1 + 0.5 x + 0.3 h + v + e, e ~ N(0, 1). Generated ONCE (seed
124499) and fixed. Sample per replicate: 10 PSUs per stratum by SRS, then units within selected PSUs by Poisson
sampling with probability pi = 0.15 plogis(-1 + 0.8 (y - mean(y)) / sd(y)) x 2 (informative); weight 1 / (pi_PSU pi).
Missingness: y missing with probability plogis(-1.5 + 0.5 x). Imputation: pmm for y with predictors x, stratum
(factor), PSU (factor) and log(weight); m = 10, maxit = 10. Analysis per completed dataset: svydesign(ids = ~psu,
strata = ~stratum, weights = ~w, nest = TRUE); svyglm(y ~ x) slope and svymean(~y); within variances from the
design (linearisation). Pooling: Rubin with Barnard-Rubin df, complete-data df = degf(design) (= PSUs - strata).
Estimands: census OLS slope of y on x and the population mean of y. R = 500. Bands: slope bias delta 0.02, mean bias
delta 0.05, coverage band at R = 500. Decision (OWN-160-08): the feasibility route ships only if every C5 check
passes; otherwise it stays refused (`mi.route.r14.refused`).

## Addendum 1 (before any C4 replicate result was seen; 2026-12-15)
C4 invalid bootstrap fit = factanal error OR any uniqueness <= 0.005 (Heywood at factanal's lower bound) OR minimum
aligned Tucker congruence < 0.90 (the CONTRACTS.md invalid-replicate rule made concrete for factanal). The same
conditions on an imputation's own fit = structure mismatch. A replicate with a mismatch or > 5 % invalid bootstrap
fits in any imputation is WITHHELD; a withheld rate above 5 % of replicates is a FAIL of the route (as in C3).
