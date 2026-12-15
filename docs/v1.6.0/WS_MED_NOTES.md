# Workstream G (med) - multilevel mediation and moderation (M01-M05), v1.6.0

Branch `v16/med` from `dev/v160` 29ec016. Binding inputs: handoff 04 section M, CONTRACTS.md section 6, ROUTE_ROSTER.csv
workstream G rows, OWNER_DECISIONS_CHAT.md (D18 = explicit assumptions / level-specific estimands / causal warnings;
OWN-160-09 = a VERIFY route that fails its predeclared calibration ships as a typed refusal with the evidence).

## 1. Pinned contract (written before the production code and before any app run)

### 1.1 Sample, levels and decomposition
- Sample: listwise complete cases on outcome Y, predictor X, mediator M, cluster id and (if any) moderator W, after the
  view's filters; excluded n reported. Cluster = the declared grouping variable (one level of nesting; the highest
  independent unit).
- Levels are checked on the analysed rows, never assumed: a variable is *level 2* when it is constant within every
  cluster (exact equality), otherwise *level 1*.
  - 1-1-1: X, M, Y level 1 (X and M must vary within clusters; otherwise `m01.no_within_variance`).
  - 2-1-1: X level 2 (varies within -> `l09.l2_varies_within`, declared by E and reused), M and Y level 1.
  - 2-2-1: X and M level 2 (`l09.l2_varies_within`), Y level 1.
- Decomposition (D04 definitions, recomputed inside the script on the analysed rows, so the decomposition always belongs
  to the fitted sample): within component `v_w = v - mean_j(v)` (D04 `center_within`), between component
  `v_b = mean_j(v) - mean over clusters of mean_j(v)` (D04 `between_grand`, weight `person` = every cluster counts once).
  Grand-mean centring of the between component only moves intercepts. Tests compare these columns with
  `core.derive.compute` (pandas twin) on the same rows.
- Clusters: < 10 refused (`m03.too_few_clusters`, all designs); 10-29 flagged (`m03.few_clusters`).

### 1.2 Estimands (regression-based, manifest cluster means; latent-mean MSEM deferred to v1.8)
- 1-1-1 (separate equations, random intercepts, REML, lmerTest):
  M: `M ~ X_w + X_b + (1|cluster)`; Y: `Y ~ M_w + M_b + X_w + X_b + (1|cluster)`.
  Within indirect `a_w * b_w`; between indirect `a_b * b_b`. A product mixing levels (e.g. a single conflated
  coefficient of raw X or raw M) is refused (`m01.conflated_levels`); the route never forms it.
- 1-1-1 random a/b paths: joint stacked model (Bauer, Preacher & Gil 2006): rows of M and Y stacked, dv-specific
  intercepts and slopes, residual `varIdent(~1 | dv)`, `nlme::lme` REML. Random part (revised 2026-12-15 before any
  calibration run, see 1.8): `pdBlocked(pdSymm(~0 + I_M:X_w + I_Y:M_w), pdDiag(~0 + I_M + I_Y))` - the random paths
  covary (sigma_ab), the dv-specific intercepts are independent of each other and of the paths. Within indirect `E[a_j b_j] = a_w b_w + sigma_ab`; between indirect
  `a_b b_b` (fixed). Random paths from separate models are refused (`m01.random_slopes.separate_models`).
- 2-1-1: M: `M ~ X + (1|cluster)`; Y: `Y ~ M_w + M_b + X + (1|cluster)`; indirect `a * b_b` (between level only;
  there is no within indirect effect because X has no within variance).
- 2-2-1: a from the cluster-level regression `M_j ~ X_j` (one row per cluster), explicit weighting: `cluster` (OLS,
  every cluster once, default) or `observation` (WLS with weight n_j); b from `Y ~ M + X + (1|cluster)` (REML);
  indirect `a * b`.
- Joint ("stacked") estimation for fixed paths (interval `mc_joint`): the same equations stacked, dv-specific random
  intercepts independent (`pdDiag(~0 + I_M + I_Y)`, revised before any calibration run, 1.8), `varIdent(~1|dv)`,
  nlme REML. With independent intercepts the stacked REML fit equals the two separate REML equations and the
  cross-equation fixed-effect covariance is exactly 0, which is the justification of the independent draws made
  explicit. Not offered for 2-2-1 (`m03.mc_joint_unavailable`).
- Path inference: separate lmer equations: t with Satterthwaite df (lmerTest); cluster-level lm: t with n_clusters - p
  df; stacked nlme: Wald z from the model's fixed-effect covariance (labelled asymptotic).

### 1.3 Moderated mediation (M04) and conditional indirect effects
- Linear additive models only. Stage `first` (a path moderated) or `second` (b path moderated) for ONE target
  indirect effect (1-1-1: within (default) or between; 2-1-1 / 2-2-1: the only indirect effect).
- W level 2 (constant within cluster): used as provided; first stage adds `W + a_term:W` to the M equation, second
  stage adds `W + b_term:W` to the Y equation (Hayes models 7 / 14 multilevel analogues).
- W level 1: only the 1-1-1 within indirect may be moderated; W is decomposed, the product uses `W_w` (pure within
  interaction) and `W_w + W_b` enter as main effects; declared values are within-cluster deviations. A level-1 W on a
  between-level path is refused (`m04.moderator_level`).
- Conditional indirect at declared w: first `(a + a3 w) b`, second `a (b + b3 w)`. Index of moderated mediation
  `a3 b` / `a b3` = the contrast per unit of W; contrasts between consecutive declared values = index x (w_k - w_l).
  Every conditional effect, index and contrast is computed from the SAME draw / replicate (aligned); combining draws
  that do not carry identical replicate keys is refused (`m04.unaligned_draws`).
- Random paths with moderation: refused (`m04.modmed_random`).
- Default W values when none declared: mean - 1 SD, mean, mean + 1 SD of W on the analysed rows (level-2 W: over
  clusters, each cluster once; level-1 W: SD of W_w over rows, values -SD, 0, +SD). Values used are stored.

### 1.4 Intervals (M04), seeds, invalid replicates
- `bootstrap` (default for fixed paths): cluster bootstrap, resample the J clusters with replacement and relabel them
  1..J (a cluster drawn twice is two clusters), whole data rows kept, decomposition recomputed per replicate,
  B = 2000 default (200..10000), percentile (quantile type 7), `RNGkind("L'Ecuyer-CMRG")` + seed (default 20261215);
  the B x J index matrix is generated up front (byrow from one `sample.int` call) and its SHA-256 (text rows of
  comma-separated indices) stored with the seed; replicate estimates of every indirect / conditional / index
  quantity stored. Replicates refitted with `lme4::lmer` (same estimates as lmerTest). Invalid replicate = error or
  lme4 convergence message; counted, never redrawn, excluded. Singular replicates are counted and kept. > 5 % invalid
  -> interval withheld (`m04.unstable_bootstrap`).
- `mc_independent`: separate equations, fixed paths only; draws (a, a3) ~ N from the M-equation covariance and
  (b, b3) ~ N from the Y-equation covariance, independent between equations (labelled: asymptotic independence of
  estimates from different equations of a correctly specified recursive model). R = 20000, seeded, percentile.
- `mc_joint`: stacked model; beta ~ N(beta_hat, V_beta) jointly over both equations; with random paths the variance
  parameters are drawn ~ N(natural parameters, apVar) independently of beta (asymptotic block-diagonality of fixed and
  covariance parameters in (RE)ML LMMs) and transformed to sigma_ab per draw. R = 20000, seeded, percentile. A non
  positive-definite apVar refuses the interval (`m04.mc_cov_unavailable`).
- Random paths: interval `mc_joint` only (a stacked nlme bootstrap exceeds the run time; `m01.random_slopes.bootstrap`).
  Deviation from CONTRACTS 6 "default bootstrap": for random paths only; recorded here before implementation.
- Counts always shown: attempted, valid, invalid (by reason), singular.

### 1.5 Temporal order, nonlinear, causal language (M04 / M05)
- Declared order of measurement: `x_m_y` (X before M before Y), `concurrent` (allowed, flagged `m04.concurrent`:
  association only, temporal order not established), `m_before_x` / `y_before_m` refused (`m04.time_order`).
- Y or M not continuous, or the estimand "natural indirect effect" requested: refused (`m04.nonlinear`).
- Identification declaration: `none` (default) -> every text says "indirect association"; `assumptions_declared` ->
  "indirect effect under the declared assumptions", assumptions always listed. A user report note containing causal
  wording (cause, causal, mediates/mediated, effect of, leads to, results in, because of, due to, explains,
  mechanism) without `assumptions_declared` is refused (`m05.causal_language`). App texts never use causal wording
  without the declaration (tested).
- Assumptions listed in every result: temporal order X -> M -> Y; no unmeasured confounding of X-M, X-Y and M-Y at
  each level; no exposure-induced M-Y confounder; consistency / positivity; correct functional form (linear, no X x M
  interaction unless modelled); cluster means are manifest (observed) means, the between paths are attenuated /
  biased versions of latent between paths when clusters are small; level-specific estimands do not transfer between
  levels.

### 1.6 M05 moderation
- Structured mixed model built with E's guided builder (`model_builder.guided`) and fitted by `mixed_struct`
  (reused, never redeclared): `Y ~ X + W + X:W + (1 [+ X] | cluster)`; Gaussian REML + Satterthwaite (default) or
  binomial logit / Poisson log GLMM (Laplace, Wald z, link scale). Conditional effects of X at declared W values via
  L09 contrasts `L b`, SE `sqrt(L V L')` with the full fixed-effect covariance.
- Level of X and W detected from the data; moderation type labelled: within-level (both level 1), cross-level
  (X level 1, W level 2), cluster-level (both level 2). A declared level-2 W that varies within clusters:
  `l09.l2_varies_within`. Users wanting within / between parts of X create D04 variables (Data > derived) first.
- Lower-order coefficients are labelled conditional on the other variable = 0.

### 1.7 Tolerances (CONTRACTS 0.1; fixed now)
- Separate-equation paths: PAR vs an independent numpy REML (own `med_oracle.py`); Satterthwaite df PAR vs PF113's
  independent oracle; cluster-level lm: CF vs numpy OLS / WLS.
- Stacked model: PAR vs independent numpy stacked REML (varIdent, unstructured G); sigma_ab PAR (variance-parameter
  rule); apVar-based Var(sigma_ab) rel 2e-2 vs numpy numerical Hessian (finite differences; documented).
- Bootstrap: BOOTFIX - index matrix regenerated in a fresh native R from the stored seed and compared by SHA-256
  (EXACT); replicate refits PAR vs numpy oracle on sampled replicates; percentile endpoints CF from the stored
  replicate estimates (type 7).
- MC: draws regenerated in a fresh native R from the stored seed; endpoints CF.
- M05 contrasts: CF vs numpy `L b`, `L V L'` from the app's stored beta / V; Satterthwaite contrast df PAR vs PF113
  oracle.
- Calibration (PF117, MC tier): bias |mean - theta| <= 3 MCSE and <= 0.02 (raw scale; DGP variables at unit level-
  specific scale), coverage |c - 0.95| <= 3 sqrt(.95 .05 / R). Conditions and R in `tests/fixtures/v160/PF117_mlmed/`
  (committed before the app is run).

### 1.8 Revisions made before any calibration run (disclosed)
- **Stacked random part.** The first PF117 oracle / native fits of the unstructured 4 x 4 random part (all four random
  effects correlated, the Bauer et al. 2006 default) on `med111_rs.csv` gave a between b path of -0.54 (truth 0.3,
  separate equations 0.32) with a Wald SE of 0.12: with the between component M_b in the Y equation, a free covariance
  of the M and Y random intercepts is almost collinear with b_b (M_b is the M random intercept plus sampling error), so
  b_b sits on a likelihood ridge (restricted model logLik only 2.2 lower) and its conditional SE is far too small. The
  restricted structure in 1.2 was adopted on 2026-12-15 BEFORE any calibration run (only a 20-replicate convergence
  smoke had been run); the original unstructured oracle values stay in `expected.json`, the restricted ones are in the
  append-only `expected_addendum.json`.
- **nlme iteration budget.** In the convergence smoke (J = 30, random paths, unstructured model) 2 of the first 3 fits
  stopped at nlminb's default iteration limit (`msMaxIter = 50`); the stacked fits use `lmeControl(msMaxIter = 500,
  msMaxEval = 2000, maxIter = 500)` (same optimiser, larger budget; recorded deviation from the package default). With
  that budget the unstructured model still failed 7 / 20 (singular convergence) at J = 30 and 8 / 20 at J = 50; the
  restricted model converged 20 / 20 at J = 30. Evidence: `E:\sx_v160_work\med\redgreen\M01_stacked_random_part.md`.
