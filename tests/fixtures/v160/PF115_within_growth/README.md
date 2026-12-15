# PF115 - within-between and growth (v1.6.0, workstream F)

Synthetic data only (`generate.py`, seed 115001; true parameters in the generator docstring).

| File | Produced by | Role |
|---|---|---|
| `wb.csv` | generate.py | 50 persons, 2-12 rows, opposite-sign within (+0.6) / between (-0.8) effects, level-2 `z`, adverse `zbad`, `y` missing on 3 % of rows, binary `ybin` |
| `growth.csv` | generate.py | 60 subjects, irregular half-week schedules in [0, 10], piecewise true mean (knot 4), arm A/B |
| `growth_dup.csv` | generate.py | one duplicated (subject, time) row (adverse) |
| `expected_oracle.json` | expected.py + tests/v160_long_oracle.py | independent numpy GLS / (RE)ML optimisation, numerical Satterthwaite df, contrasts L b, L V L' with L built independently (truncated-power natural spline, Cox-de Boor B-spline); no statexplore import |
| `reference_r.json` | reference.R | native lme4 / lmerTest fits, contest1D contrasts with L from model.matrix (separate R session) |

Oracle vs native before any application run: logLik abs <= 1.6e-7, fixed effects abs <= 5e-7, SE rel <= 2.1e-6,
Satterthwaite df rel <= 6.6e-7 (WB cases), contrast estimates abs <= 1.5e-5, contrast df rel <= 1.3e-4 (growth).
Exception: W6 (random slope on the within component) is at a near-boundary (slope variance 1e-4): coefficient df differ
by up to 100 % between the oracle and lmerTest (flat likelihood); W6 df are NOT compared (estimates, SE, logLik are).
G5 (natural spline, REML): the REML log-likelihood depends on the basis of X through log|X'V^-1X| (the oracle's
truncated-power basis differs from splines::ns); compared on logLik + 0.5 log|X'X| (`logLik_basis_invariant`), curve
values, derivatives and variance parameters; spline coefficients are not compared for ns (bs: unique basis, compared).

App tiers (predeclared, CONTRACTS.md 0.1): OBJ / PAR for the fits, PAR for contrasts (estimate abs 1e-4 max(1,|o|), SE
rel 1e-3, df rel 1e-3), EXACT for n, ids and refusal ids; W7 (binary GLMM, Laplace) against native glmer only (PAR) plus
the CF contrast algebra on the app's own covariance.

## Addendum (append-only)
`reference_addendum.R` -> `reference_r_addendum.json`: W7 (binary within-between GLMM) on every row with x and ybin. The original
reference.R W7 entry used the y-complete rows (351) although y is not in that model - a sample-definition error in the
reference found at the first app run (app 362 rows); the original entry is kept unchanged and not used.
