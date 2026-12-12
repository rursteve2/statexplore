# V15-PF06 — scalar / vector Rubin pooling, Barnard–Rubin df, FMI, p / log p, D1 and D2 (provisional id)

Status: PROPOSED / pinned reference (v1.5.0 `pool` workstream). Pinned BEFORE the application implementation
(`statexplore.mi.pooling`). Fixed inputs only: this case tests pooling ALGEBRA, not stochastic MI validity.

## Inputs
- `cases.json` (written by `gen_cases.py`, deterministic, no random numbers): 24 scalar cases (S01–S14 regular and
  near-degenerate, A01–A10 adverse), 13 vector cases (V01–V06 regular / degenerate, VA1–VA7 adverse) and 6 D2 cases.
  Each case carries its predeclared expected STATUS (`ok` / `refused` / `invalid` / `nonestimable`) and reason id.
- `inputs/PF043_Fixed_Completions.csv`, `inputs/SX009_Missingness.csv`: byte copies of the inherited Permanent
  Fixtures v0.16.0 PF042_048 datasets (SHA-256 `7fa0e946…2e46` and `409dc685…9c1c`, as listed in that archive's
  SHA256SUMS.txt); `inputs/PF043_expected_v0160.csv`: the 74 accepted PF043 expected rows (columns campaign, key,
  expected, atol, rtol) — the inherited anchor (V04 / V05 reuse its five lm fits).

## Oracles (three, independent)
1. `oracle_mice.R` — native: mice 3.20.0 `pool.scalar`, `pool(as.mira(lm fits))`, `D1`, internal `D2.chisq`;
   mitml 0.4-5 `.D1` / `.D2` (what `mice::D1` / `D2` delegate to; installed in a separate reference library, never
   in the application's library); mitools `MIcombine` (full pooled covariance); stats `pbeta` / `pnorm` (log tails),
   `qt` / `qnorm`. Writes `expected_native.csv`, `pf043_fits.json` (Q, full U and residual df of the five PF043 fits,
   17 significant digits) and `logs/oracle_mice_session.txt`.
   Run: `Rscript oracle_mice.R <this dir> <app r/library> <reference library>`.
2. `oracle_exact.py` — exact rational arithmetic (`fractions.Fraction`; inputs converted from doubles exactly) for
   every rational quantity (qbar, ubar, b, t, riv, lambda, Barnard–Rubin df, FMI, full T, D1 F / df2 / riv incl.
   Reiter 2007 df); 60-digit decimals for SE and D2. Standard library only. Writes `expected_exact.csv`.

3. `oracle_tail_mpmath.py` — p and natural-log p at 60 digits (mpmath 1.4.1, reference-only environment) evaluated
   at the EXACT statistic and df of oracle 2 (incomplete beta; density quadrature for df > 1e7, the two agree to all
   25 checked digits, `logs/oracle_tail_selfcheck.txt`). It is the reference for every p / log p key: R's tails
   receive x = df/(df + t^2) already rounded to double (S08, df ~ 1.8e36: R's log p is 0, true −1.1479) and R's
   pbeta loses ~5e-13 relative at df 4e11 (S12), both disclosed in `logs/oracle_agreement.log`.
   `tail_grid_mpmath.py` writes `tail_grid.csv`: 132 log upper tails (t: df 2.1e-11 … 1.8e36, |t| 0.01 … 5000;
   F: df1 1/2/5, df2 3.5 … 1e9) at 100 digits, the reference for the tail functions across their whole range.

`build_expected.py` compares the oracles on every shared key, checks cross-route identities (mice::pool vs
pool.scalar, mice::D1 vs mitml .D1, L'TL from the vector covariance vs scalar pooling of the contrast) and writes
`expected.csv` (case, key, expected, oracle, tolerance_class). It exits non-zero on any unexplained disagreement.
Log: `logs/oracle_agreement.log` (0 disagreements; worst exact-vs-native relative difference 4.5e-16 in class alg).

## Conventions pinned here (contract 03 section 3)
- T = ubar + (1 + 1/m) b; riv = (1 + 1/m) b / ubar; lambda = (1 + 1/m) b / t; FMI = (riv + 2/(df + 3)) / (riv + 1)
  (Barnard–Rubin / mice convention; lambda and FMI are reported separately and differ, e.g. S01 lambda 4/7, FMI 0.7338).
- Barnard–Rubin df in mice 3.20.0's algebraic form (finite complete-data df): df = (m-1) tmp / ((nu_com+3)(m-1) +
  lambda^2 tmp), tmp = (1-lambda)(1+nu_com) nu_com — equal to (1/nu_old + 1/nu_obs)^-1 for lambda > 0 and to nu_obs at
  b = 0 (S06: df = 420/23, FMI = 2/(df+3) > 0 although b = 0: a property of the BR FMI formula, disclosed).
  Infinite complete-data df (asymptotic / z-based complete-data inference): df = nu_old = (m-1)/lambda^2, infinite at
  b = 0 (S07: normal reference, FMI = lambda = 0).
- **No small-lambda guard in mice 3.20.0.** Earlier mice versions floored lambda at 1e-4 in `barnard.rubin`; the
  pinned 3.20.0 source has no floor (`logs/mice_3.20.0_pooling_source.txt`). PF043's own
  Python oracle (v0.16.0) applied `max(lambda, 1e-4)`, which does not bind there (lambda >= 0.35). S08 / S09
  (lambda ~ 1e-18) pin the unguarded behaviour: df finite and huge (asymptotic) or = nu_obs (finite nu_com).
- p and log p are two-sided unless the case says otherwise; the reference log tail is the exact-scale
  `pbeta(df/(df+t^2), df/2, 1/2, log.p = TRUE)` (pnorm for infinite df), because R's `pt()` switches to a normal
  approximation above df = 4e5 (S12 / S13: pt's log p differs in the 13th digit; recorded as `logp_r_pt`, disclosure
  only). S12 / S13 p underflow to 0 in double precision: only log p is compared.
- D1: Li, Raghunathan & Rubin (1991) statistic with Ttilde = (1 + riv) ubar; df2 Li et al. when nu_com is infinite,
  Reiter (2007) when finite (as mitml 0.4-5). Reiter's df is defined for k(m-1) > 4 and tends to 4 as k(m-1) -> 4 from above (VA6: df2 = 4, as mitml);
  k(m-1) < 4 is undefined (VA8: nonestimable). Singular ubar: VA7
  nonestimable. `mice::D1(dfcom = Inf)` returns NaN df2 (mitml applies the Reiter branch with infinite vstar) — a
  disclosed native limitation; the asymptotic reference is Li et al. (mitml df.com = NULL).
- D2 (from per-imputation chi-square statistics with common df k): mice 3.20.0 `D2.chisq`, F truncated at 0
  (D203; the untruncated value is pinned too, mitml `.D2`).

## Tolerance classes (predeclared)
| class | rule | applies to |
|---|---|---|
| alg | relative 1e-12 | pooled algebra of well-conditioned inputs (oracle agreement measured: 4.5e-16) |
| cond | relative 1e-6 | b and quantities derived from it in S08 / S09 / S12 / S13 / V06 (variance of doubles agreeing to 9–10 digits: any double evaluation has relative error ~ eps·|Q|/sd(Q) ≈ 1e-7) |
| tail | relative 1e-10, absolute 1e-14 | log p (natural log); the absolute floor is the double precision of p itself when p is near 1 (log p near 0) |
| tailp | relative 1e-10, absolute 1e-300 | p, CI bounds |
| status | exact string | predeclared status / reason ids of adverse cases |

Disclosed oracle-agreement exception: S10 (lambda = 1 − 7.5e-13): mice's df forms 1 − lambda by subtraction, relative
error ≤ eps/(1 − lambda) = 3e-4 (measured 8.9e-5). The exact df is the reference; S10's native tail values were
evaluated at the inexact df and are therefore not pinned.

## Adverse controls (expected statuses predeclared in cases.json)
m = 1 (A01, VA4), Q/U shape mismatch (A02, VA5), negative variance (A03), NaN / infinite inputs (A04, A05), zero
within variance with b > 0 (A06, nonestimable), zero total variance (A07, nonestimable), invalid nu_com (A08, A09),
nonfinite null (A10), different coefficient sets across imputations (VA1, refused), non-symmetric (VA2) and non-PSD
(VA3) covariance (invalid), Reiter df undefined (VA6), singular ubar (VA7), D2 negative statistic / m = 1.
`expected_native.csv` records what the native functions do with each adverse input (`native_behavior`), e.g. mice
pools m = 1 / negative variances without complaint — the application must refuse them instead.

## Reproduction
`python gen_cases.py; Rscript oracle_mice.R ...; python oracle_exact.py; python build_expected.py` (in this order).
SHA-256 of every file: `SHA256SUMS`.

## Changelog
- revision 1 (8fa08d8 / 6676732): initial pin.
- revision 2: VA6 corrected (k(m-1) = 4 is the limit 4 of Reiter's df, which mitml returns; revision 1 had declared it
  nonestimable, which would have refused every 1-df term test at m = 5); VA8 added for the undefined k(m-1) < 4 case.
  Found when pinning V15-PF08 A1 (the 1-df `grp` term at m = 5). No other value changed.
