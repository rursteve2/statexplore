# SX150-AUD-001 / -002 — Little's MCAR test under changes of origin / units; degenerate inputs (v1.5.1, mcar)

Synthetic data only. Inputs: the V15-PF02 fixtures (`tests/fixtures/v150/V15-PF02/pf02_mar.csv`, `pf02_mcar.csv`,
unchanged) and `near_singular.csv` (written by the generator, seed 151001).

Generator / oracle: `ref_aud001.R` (run with R 4.6.2):

    Rscript ref_aud001.R <this dir> <tests/fixtures/v150/V15-PF02> <reference library with norm, naniar> <app r/library>

The reference library (norm 1.0-11.1, naniar 1.1.0 and their dependencies) is a separate folder used ONLY by this
oracle; the application never loads it and `r/library` was not modified.

`expected.json`:
- `transforms`: the exact column-wise transforms y = a + b x (shifts 1e8 / -3e5 / 1e6, power-of-two scales, a sign
  flip). Every transform is exact in binary64 for these data (checked in R and in the test), so the invariance law
  gives the expected d2 / df / p: the untransformed native values of V15-PF02 `expected.json` ("tight").
- `cases["<case>|<transform>"]`: native `norm::em.norm` (criterion 1e-12) + Little d2, and an independent base-R EM
  written in the script, on each transformed set. Native norm centres in the raw scale and loses up to 8e-8 relative
  on `affine_mixed` (spread 1e-3 around 1e6); the law, not the native number, is the oracle there.
- `constant_x1`: native behaviour with the observed x1 values set to 1 (norm stops: computationally singular; naniar
  returns a number) — the app refuses with `mi.mcar.singular_covariance` (documented divergence, as V15-PF02).
- `near_singular`: positive control (correlation eigenvalue ratio 1.3e-5): native norm and base-R EM statistics.

Tolerance: the predeclared V15-PF02 `tolerance_vs_tight_native` (mi_predeclared_defaults.json).
