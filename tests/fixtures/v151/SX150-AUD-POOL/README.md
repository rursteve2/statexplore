# SX150-AUD-003 / -006 / -010 — pooling boundary cases (v1.5.1, mcar)

Fixed inputs only (`cases.json`, no random numbers): Rubin scalar pooling with tiny / underflowing between-imputation
variance and overflowing df / riv (AUD-003 and adjacent), the D1 Reiter (2007) df over complete-data df 1..10, three
(k, m) designs (k(m - 1) = 38, 5, 6) and between-imputation spreads 0 .. 2.5 plus a tiny-r family (AUD-006), D1 with
infinite complete-data df and tiny r, and D2 with tiny / equal / ordinary / large statistics (AUD-010).

Oracles (run in this order):
1. `oracle_exact.py` — exact rational arithmetic (fractions.Fraction; standard library only) for every rational
   quantity, 60-digit decimals for D2. Values beyond binary64 are recorded as "Inf" with their base-10 exponent.
   `python oracle_exact.py` -> `expected_exact.json`.
2. `oracle_pool.R` — native mice 3.20.0 `pool.scalar` / `D2.chisq` (app library, read only) and mitml 0.4-5 `.D1`
   (separate reference library; what `mice::D1` delegates to), plus R tails `pt` / `qt` / `pnorm` / `qnorm` / `pf` /
   `pchisq` evaluated at the EXACT statistic and df of step 1 (`at_exact`).
   `Rscript oracle_pool.R <this dir> <app r/library> <reference library>` -> `expected_native.json`.

Recorded native limitations (the exact oracle is the reference there): mice gives NaN df for complete-data df 1e200
and NaN FMI when riv overflows; mitml gives NaN at k(m - 1) > 4, dfcom = 3, r = 0 (0/0) and df2 = 4 instead of ~2 at
dfcom = 3 with r = 2.8e-160 (c1 rounds to 0); R's qt / pt are not usable at df 1.1e-319 (the analytic df -> 0 limit
is used: p -> 1, unbounded interval).
