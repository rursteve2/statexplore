# V15-PF10 — MNAR delta sensitivity (continuous / binary), tipping display, complete-case comparator (provisional id)

Status: PROPOSED / pinned before `statexplore.mi.sensitivity`. The delta-adjusted imputations themselves are the mi
workstream's (MI-R21 imputation side); this fixture provides FIXED scenario completions for the comparison side.

## Data and scenarios — `gen_data.R` (seed 15010, mice 3.20.0)
n = 150: `grp` (1 A / 2 B), `x1` complete; `y` continuous (39 missing, more in group B), `yb` binary (29 missing,
depending on x1). Scenarios (m = 5 each, the SAME seed in every scenario: common random numbers): `MAR` (norm /
logreg), `y-1`, `y-0.5`, `y0`, `y0.5`, `y1` (mnar.norm, constant delta added to every imputed y, outcome units) and
`b-1.5`, `b0`, `b1.5` (mnar.logreg, delta added to the imputation model's log-odds). y and yb are imputed from the
complete covariates only, so the streams are identical across scenarios and the known-delta algebra holds exactly
(verified by the tests): y(delta) − y(MAR) = delta on every missing cell; observed cells unchanged; delta = 0 equals
the MAR completion; imputed 1s of yb grow monotonically with delta.

## Analyses and expected values — `oracle_native.R` (plain R + mice pool.scalar)
S1: lm y ~ x1 + grp, term grpB (nu_com 147); S2: mean of y (lm y ~ 1, nu_com 149); S3: logistic yb ~ x1 + grp, term
grpB (nu_com ∞). Per scenario: pooled qbar, se, df, fmi, 95% CI, log p, significance (CI excludes 0); MAR reference;
tipping intervals outward from delta = 0 in each direction (`bracketed` with from / to and the linearly interpolated
null crossing of the relevant CI bound, or `none_in_grid`); sign reversal flag; complete-case comparator (plain R on the
complete cases, n_cc = 111 / 111 / 121 — a DIFFERENT sample from the MI analyses' 150 rows).
Tolerances: pooled and CC values 1e-9 × scale (SE for estimates / bounds); interpolated tipping value 1e-9 relative;
statuses / significance exact.

## Adverse controls (in the tests, predeclared)
observed values altered in a scenario (refused); nonfinite delta (refused); a scenario set that does not match the
prespecified grid or reference (refused / labelled post hoc); delta grid without the MAR reference (no tipping
reference); sign reversal across scenarios (flagged); a target with no missing values (not applicable: delta has no
effect); binary delta on a non-binary target (refused: delta scale).

Reproduce: `Rscript gen_data.R <dir> <app lib>; Rscript oracle_native.R <dir> <app lib>`. SHA-256: `SHA256SUMS`.
