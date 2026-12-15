# PF109 — rater agreement (A01–A04)

Synthetic data only. Produced 2026-12-14 (workstream C) BEFORE the application was run against these files.

- `generate.py` (numpy default_rng seed 20261214, one spawned stream per case) writes every `*.csv` case file and
  `expected_numpy.csv` from an independent explicit-loop numpy/scipy oracle (formulas cited in its docstring).
- `native_reference.R` (fresh Rscript; oracle library `irr` 0.85, `irrCAC` 1.4 first on `.libPaths`, then the bundled
  library for `psych`) writes `expected_native.csv`. Oracle-vs-oracle agreement was checked before commit: all
  closed-form values agree to < 1e-13 relative; `irr::kappam.fleiss(detail=TRUE)` category kappas and irrCAC
  `coeff.val` / `coeff.se` are printed rounded (3 / 5 decimals) by those packages and are compared at half a unit
  of their last digit.
- `kripp2011.csv` is the worked example of Krippendorff (2011), "Computing Krippendorff's alpha-reliability";
  published alphas (nominal .743, ordinal .815, interval .849, ratio .797) are in `expected_numpy.csv` with tier
  PUBLISHED_3DP.

Cases: `k2_nominal` (missing pairs), `k2_ordinal` (5 declared categories, rater 2 never uses 5; weighted kappas,
custom weights `generate.CUSTOM_TEXT`), `k2_skew` (prevalence skew), `k2_degenerate` (p_e = 1, refusal),
`k2_one_constant`, `m_nominal` (5 raters complete), `m_missing` (varying ratings per unit, one unit unrated, one with a
single rating), `kripp2011`, `kripp_single` (D_e = 0, refusal), `kendall_noties`, `kendall_ties`, `kendall_alltied`
(refusal), `kendall_incomplete` (refusal).

Tolerance tiers (CONTRACTS.md 0.1): EXACT for counts; CF for closed forms; PUBLISHED_3DP = |a - v| <= 5e-4.
