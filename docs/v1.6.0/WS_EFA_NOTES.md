# Workstream D (efa) — PCA and exploratory factor analysis (F01–F09), teaching T01–T04 for F

Status: in progress. Binding sources: `binding/CONTRACTS.md` §4 (F), §0 / §0.1 (conventions, tolerance tiers),
`binding/ROUTE_ROSTER.csv` (69 workstream-D rows), `binding/PF_ALLOCATION.md` (PF111, PF112), handoff 03 §F, 07.

## 1. Pinned contract (written BEFORE the implementation and before any app output existed)

Everything below follows CONTRACTS §4; where the binding left a choice open it is fixed here. Deviations are marked
**DEVIATION** with the reason.

### 1.0 Common
- **Items.** Numeric continuous variables, or categorical variables with numeric codes. Pearson-based routes on
  ordinal / binary items need the explicit confirmation "treat ordinal codes as interval scores"
  (`f03.matrix.ordinal_unconfirmed`, additional refusal id, see §4); latent-response matrices use the declared category
  order (`VariableMeta.category_order` via the labels -> codes map, never factor indexes). Nominal items (> 2
  categories) and text categories are input errors.
- **Sample.** Listwise complete cases on all selected items after the view's filters; excluded n reported. Pairwise
  deletion only for the Pearson matrix (F03.matrix.pearson.pairwise) with the per-pair n table and a PD check.
- **Matrix input** (`input = "matrix"`): the selected variables are the p columns of a square correlation matrix
  stored as exactly p rows. Checks: p rows, finite, |r_ij - r_ji| <= 1e-8, |r_ii - 1| <= 1e-8, |r_ij| <= 1. The
  analysis uses (R + R')/2 with unit diagonal. The user declares the matrix type (`pearson_complete`,
  `pearson_pairwise`, `polychoric`, `unknown`) and n (`n_obs`, required for every sample-dependent statistic; 0 =
  unknown). No row scores ever (`f01.pca.matrix_only_scores`, `f08.scores.matrix_only`).
- **Matrix validity.** Eigenvalues of the analysed matrix (symmetric eigen); "PD" = smallest eigenvalue >
  1e-10 x largest; rank deficiency = eigenvalues <= 1e-10 x largest, reported as zero (never ridged / smoothed).
- **Randomness.** Every stochastic option records the seed and RNG kind; draws are regenerated from them by the
  independent native reference scripts (BOOTFIX).
- **Numbers.** Unrounded in tables / values; surfaces through `core.numfmt`.

### 1.1 F01 PCA (`fa_pca`)
- Basis: correlation matrix (default) or covariance matrix (n - 1 denominator) of the listwise sample.
- `eigen(symmetric = TRUE)`; eigenvalues, % of trace, cumulative %.
- **Sign convention:** each eigenvector is reflected so that its largest-|element| is positive (first on ties).
- Loadings, both labelled: (a) eigenvectors V (unit length, "eigenvector coefficients"); (b) variable-component
  correlations: correlation basis V_jk sqrt(lambda_k); covariance basis V_jk sqrt(lambda_k) / sd_j.
- Scores (raw data only): Z V with Z = standardized (correlation basis, n - 1 SD) or centred (covariance basis)
  training data, means / SDs frozen and stored; "standardized" option Z V / sqrt(lambda). Rows with a missing item
  get no score (NA, counted). Components with a zero eigenvalue get no standardized score.
- Number of components kept for loadings / scores / rotation: `n_comp` (user, default all p).
- Biplot (Gabriel 1971) from the SVD Z = U D V' (V sign-aligned as above), first two components:
  alpha = 1 (row principal, "form"): rows G = U D (= scores Z V), columns H = V;
  alpha = 0 (column principal, "covariance"): rows G = sqrt(n - 1) U, columns H = V D / sqrt(n - 1).
- Rotated components (IMPLEMENT_CONDITIONAL): varimax of the first `n_comp` variable-component correlations, exactly as
  F07 varimax; labelled "rotated components (not common factors)".
- Refusals: constant item `f01.pca.constant_column`; scores from matrix input `f01.pca.matrix_only_scores`; flag
  `f01.pca.rank_deficient` (zero eigenvalues reported).

### 1.2 F02 extraction (`fa_efa`)
- Model R ~ Lambda Phi Lambda' + Psi; m factors chosen explicitly by the user (1 <= m < p).
- Engine: `psych::fa(r = R, nfactors = m, n.obs, fm, rotate = "none", SMC = TRUE, warnings = TRUE)` on the analysed
  matrix (never on raw data, so psych never smooths or imputes); non-PD input is refused before the call.
  - ML: fm = "ml" (objective F = log|Sigma| - log|R| + tr(Sigma^-1 R) - p, = factanal's).
  - PAF: fm = "pa", SMC start, `min.err = 1e-6` (psych criterion: |change of the sum of communalities|),
    `max.iter = 1000`; non-convergence = psych's "maximum iteration exceeded" message.
  - MINRES: fm = "minres" (psych default; objective = sum of squared below-diagonal residuals).
  - ML / MINRES convergence (psych's L-BFGS-B result code is not exposed): the projected gradient of the method's
    concentrated objective w.r.t. the uniquenesses is computed in the script by central differences (h = 1e-6) at
    the returned solution, excluding uniquenesses at the 0.005 bound; non-convergence if max |g| > 1e-3.
    **DEVIATION (rationale):** the binding names psych::fa, which hides optim's convergence code.
- Heywood: an estimated uniqueness <= 0.005 + 1e-6 (psych's lower bound) or a communality >= 1 ->
  `f02.efa.heywood` (detail: items, communalities); no clipping. With scores requested the refusal is
  `f08.scores.unidentified`.
- Non-PD / singular analysed matrix -> `f02.efa.non_pd` (unless explicit consented smoothing, F03).
- ML degrees of freedom df = ((p - m)^2 - (p + m)) / 2 < 0 -> `f02.efa.too_many_factors`; m >= p is an input error.
- Outputs: unrotated loadings, communalities h2 = diag(Lambda Phi Lambda'), uniquenesses 1 - h2, objective value of
  the method, PAF iterations, reproduced correlations Lambda Phi Lambda' (off-diagonal), residuals R - reproduced,
  RMSR of the off-diagonal residuals, eigenvalues of R and of the SMC-reduced R.
- **ML fit statistics** (only ML on a Pearson matrix from complete raw data or a declared `pearson_complete` matrix
  with n; otherwise a stated "not applicable" note; option `fit_tests = "require"` on another matrix ->
  `f02.efa.fit_tests_invalid_matrix`). Computed directly (not psych's fa.stats):
  chi2 = (n - 1 - (2p + 5)/6 - 2m/3) F; df as above; p = upper tail (log p kept);
  RMSEA = sqrt(max((chi2 - df) / (df (n - 1)), 0)), 90 % CI by inverting the noncentral chi-square
  (pchisq(chi2, df, ncp) = 0.95 / 0.05; bound 0 when pchisq(chi2, df) < 0.95 / 0.05);
  null model F0 = -log|R|, chi2_0 = (n - 1 - (2p + 5)/6) F0, df0 = p(p - 1)/2;
  TLI = (chi2_0/df0 - chi2/df) / (chi2_0/df0 - 1); BIC = chi2 - df ln(n).

### 1.3 F03 matrices (`fa_matrix`, and the matrix step of every route)
- Pearson listwise (`stats::cor`), Pearson pairwise (`use = "pairwise.complete.obs"`, per-pair n, smallest
  eigenvalue, PD flag).
- Polychoric / tetrachoric: `psych::polychoric` / `psych::tetrachoric` with `correct = 0, smooth = FALSE`, two-step
  (thresholds qnorm of each item's cumulative marginal proportions, global = TRUE; pairwise ML for rho). Listwise.
  Thresholds reported. Any empty bivariate cell or a declared category unobserved -> `f03.polychoric.sparse_cells`
  (no continuity correction). At most 8 categories (psych max.cat).
- Mixed (IMPLEMENT_CONDITIONAL): `psych::mixedCor(c = continuous, p = ordinal, correct = 0, smooth = FALSE)`.
- Smoothing only on request with consent: option `smooth = "eigen_consented"` + `smooth_consent = TRUE`
  (`psych::cor.smooth`); without consent -> `f03.matrix.hidden_smoothing`. Original matrix retained and shown;
  sensitivity table: eigenvalues of both matrices and max |difference|; downstream results labelled "smoothed".

### 1.4 F04 KMO / Bartlett (part of `fa_matrix`)
- Anti-image: Q = R^-1, partial r_ij = -Q_ij / sqrt(Q_ii Q_jj). KMO = sum_{i!=j} r^2 / (sum r^2 + sum partial^2);
  MSA_j per item (column sums). Any PD matrix (descriptive). Singular -> `f04.kmo.singular`.
- Bartlett: chi2 = -(n - 1 - (2p + 5)/6) ln|R|, df = p(p - 1)/2, upper-tail p (log p kept). Only Pearson listwise from
  raw data or a declared `pearson_complete` matrix with n. Pairwise / polychoric / mixed / smoothed / unknown ->
  `f04.bartlett.invalid_matrix`; n unknown -> `f04.bartlett.n_unknown`; singular -> `f04.kmo.singular`.

### 1.5 F05 parallel analysis and scree (`fa_retention`)
- Criteria (both shown, separately labelled): PCA = eigenvalues of R; FA = eigenvalues of the SMC-reduced R
  (diag replaced by 1 - 1/diag(R^-1)) (Humphreys & Ilgen 1969).
- Null: column permutation (default; each column permuted independently, j = 1..p in order, `x[sample.int(n), j]`) or
  multivariate normal (`matrix(rnorm(n * p), n, p)`); the null matrix is of the same type as the observed one.
- RNG: `set.seed(seed, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")`, replicates
  b = 1..B generated in order (permutation: all p columns of replicate b, then b + 1). B = 1000 default; null
  quantile 95 % (R quantile type 7) or the mean (option). The B x p null eigenvalue matrices are stored.
- Rank-specific comparison; suggested count = number of LEADING ranks with observed > null (strict; a tie does not
  exceed). Descriptive only; `auto_select` -> `f05.retention.auto_select`.
- Polychoric PA (IMPLEMENT_CONDITIONAL): permutation null only, polychoric recomputed per replicate, B <= 500 (flagged);
  a replicate whose matrix has NA / non-finite eigenvalues is invalid (counted, excluded); normal null ->
  `f05.pa.ordinal_normal_null`.
- Scree: eigenvalue table (both criteria) and plot data.

### 1.6 F06 MAP (`fa_retention`)
- Velicer (1976): A_m = first m PCA loadings (V sqrt(lambda)); C_m = R - A_m A_m'; partial
  R*_m = D^-1/2 C_m D^-1/2 (D = diag C_m); MAP(m) = mean of squared off-diagonal R*_m (sum / (p(p - 1))),
  m = 0..p - 1 (m = 0: R itself). O'Connor (2000) fourth-power variant (^4), labelled. Minimum (first on ties)
  reported, including m = 0. A diag(C_m) <= 1e-12 makes MAP(m) undefined (NA, stated). Singular / non-PD R ->
  `f06.map.singular`.

### 1.7 F07 rotations (`fa_efa` option `rotation`)
- GPArotation `GPFRSorth` / `GPFRSoblq`, `normalize = TRUE` (Kaiser), package defaults eps = 1e-5, maxit = 2000.
  Starts: identity + 50 random orthogonal matrices `qr.Q(qr(matrix(rnorm(m * m), m)))` generated after
  `set.seed(rot_seed, kind = "Mersenne-Twister", normal.kind = "Inversion")` (default rot_seed 1606). Selection:
  minimum criterion among converged attempts (first on ties within 1e-12); every attempt (start, criterion, converged,
  iterations) is retained. None converged -> `f07.rot.nonconvergence`.
- varimax (`method = "varimax"`), quartimax (`"quartimax"`), equamax = Crawford-Ferguson (`"cf"`, kappa = m/(2p),
  orthogonal), oblimin (`"oblimin"`, gam = 0 = quartimin), promax = `stats::promax(Lambda, m = 4)` (deterministic,
  from stats::varimax with normalization; no starts), none.
- Post-processing (all rotations): each factor reflected so its largest-|pattern loading| is positive; factors ordered
  by decreasing column sum of squared pattern loadings; Phi reflected / permuted accordingly.
- Outputs: pattern P, structure S = P Phi (orthogonal: S = P, labelled), Phi, communalities diag(P Phi P'),
  reproduced and residual correlations, criterion value (GPArotation's, on Kaiser-normalized loadings), attempts.
- m = 1: rotation not applicable (stated; unrotated solution).

### 1.8 F08 (VERIFY, conditional)
- geomin: `geominQ` (oblique) / `geominT` (orthogonal), delta = 0.01, 100 random starts + identity, same rule as F07.
- Scores (raw data, complete rows only, training means / SDs frozen and stored, Z = standardized items):
  regression (Thurstone) W = R^-1 S; Bartlett W = Psi^-1 P (P' Psi^-1 P)^-1 with Psi = 1 - h2;
  ten Berge (1999) L = P Phi^1/2, C = R^-1/2 L (L' R^-1 L)^-1/2, W = R^-1/2 C Phi^1/2 (symmetric square roots by
  eigen). Scores = Z W; weights stored. Rows with a missing item: no score (NA, counted); option
  `score_incomplete = TRUE` -> `f08.scores.missing_items`. Matrix input -> `f08.scores.matrix_only`; Heywood /
  unconverged -> `f08.scores.unidentified`. Scale / indeterminacy note on every score table.
- Bootstrap stability: B = 500 default (50..2000), `RNGkind("L'Ecuyer-CMRG"); set.seed(boot_seed)`; index matrix
  B x n (`sample.int(n, n, replace = TRUE)` per row, rows in order) or, with a cluster variable, cluster indices
  (all rows of each drawn cluster); then the per-replicate rotation starts (identity + 10 random). Each replicate:
  same matrix type, extraction, rotation. Invalid replicate (error, Heywood, non-PD, non-convergence) counted, never
  redrawn. Alignment to the full-sample pattern: Tucker congruence matrix, permutation maximising the sum of
  |congruence| (exhaustive for m <= 8), sign so that the matched congruence is positive; unmatched if any matched
  congruence < 0.85. Then orthogonal Procrustes rotation (T = U V' from svd(L_b' L_ref)) of the sign/permutation-
  aligned loadings. Reported: matched congruence per factor (median, 5 %, 95 %), percentile intervals (type 7,
  2.5 / 97.5) of the Procrustes-aligned loadings over valid matched replicates, counts (valid, invalid by reason,
  unmatched). > 5 % invalid or unmatched -> intervals withheld (`f08.bootstrap.unstable`, additional id). Averaging
  unaligned loadings (`average_unaligned`) -> `f08.bootstrap.unaligned`.

### 1.9 F09 comparison and selection (Python, `analysis/factor_compare.py`)
- Inputs: two or more STORED `fa_efa` / `fa_pca` results (immutable; never refitted). Same-sample check: identical
  n, sample flow and analysed-matrix digest; otherwise every comparison is labelled "different samples" and N
  differences are flagged.
- Alignment of each solution to a user-chosen reference: congruence matrix, best permutation + signs as in F08 (no
  Procrustes); unmatched factors shown, never forced.
- Loading diagnostics with user-configurable descriptive thresholds (default salient |loading| 0.30, cross-loading
  when >= 2 factors are salient, low communality 0.20 — labelled "descriptive, not universal cutoffs").
- Selection record (`sx-factor-selection/1`): explicit user choice of factor count, extraction, rotation, matrix
  and retained items; with a reason; the history is append-only; nothing is deleted. `auto_delete` ->
  `f09.auto_delete`. The Scale Development Assistant (workstream B) consumes `scale_step_evidence(selection)` for its
  factor-analysis step (see §5).
- Publication table: pattern (and structure for oblique), Phi, communalities / uniquenesses, matrix type, N,
  extraction, rotation, retention evidence, fit limitations; PCA labelled as components.

## 2. Tolerances (predeclared; CONTRACTS §0.1)
- Eigen, KMO, Bartlett, MAP, correlation matrices, PCA loadings / scores / biplot, score weights from given
  loadings: **CF**.
- Extraction: **OBJ** (oracle evaluates the method's objective at the app's uniquenesses: rel 1e-9 of the reported
  objective; app objective within 1e-6 of the independent scipy optimum, expressed per n: |F_app - F_oracle| (n - 1)
  /2 <= 1e-6 for ML; |F_app - F_oracle| <= 1e-6 for MINRES / PAF residual SS) and **PAR** (communalities,
  uniquenesses, reproduced correlations abs 1e-4).
- Rotation: **ROT** after sign / permutation alignment (loadings and Phi abs 1e-4, criterion rel 1e-6).
- PA: **BOOTFIX** (null eigenvalues recomputed on the identical regenerated draws: CF; quantiles type 7).
- Polychoric: thresholds CF; rho PAR (abs 1e-4).
- Bootstrap stability: BOOTFIX (same indices; refit statistics PAR / ROT).
- MC recovery (PF112): congruence >= 0.95 in >= 95 % of replicates on the strong-loading DGP; delta in the PF112
  contract.

## 3. Status per requirement (filled in as work completes)
(pending)

## 4. Additional refusal ids (not in the roster; declared in ws_efa.py)
- `f03.matrix.ordinal_unconfirmed` — Pearson on ordinal / binary codes without the explicit interval confirmation.
- `f08.bootstrap.unstable` — more than 5 % invalid or unmatched bootstrap replicates (family `*.unstable_bootstrap`
  rule of CONTRACTS §0).

## 5. Integration with the Scale Development Assistant (workstream B)
(pending)
