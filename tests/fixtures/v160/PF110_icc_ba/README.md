# PF110 — ICC, Bland–Altman, CCC, SEM / MDC (A05–A09)

Synthetic data only. Produced 2026-12-14 (workstream C) BEFORE the application was run against these files.

- `generate.py` (numpy default_rng seed 20261215, spawned stream per case) writes the case CSVs and
  `expected_numpy.csv` from an independent numpy / scipy oracle (explicit-loop ANOVA mean squares, McGraw & Wong
  closed forms with scipy F quantiles, dense-matrix REML maximisation, noncentral-t quantiles twice: scipy/Boost and
  a quadrature root; exact rational moments for Lin's CCC).
- `native_reference.R` (fresh Rscript; oracle library first, then the bundled library) writes `expected_native.csv`
  from psych::ICC, irr::icc, lme4::lmer, stats::qt(ncp), stats::lm, stats::shapiro.test and a direct R transcription
  of Lin (1989). Oracle-vs-oracle before commit: closed forms < 4e-14 relative; noncentral-t limits < 2e-12
  relative (R's AS 243 at n <= 100); lme4 vs numpy REML variance components < 2e-6 relative (PAR tier), REML criterion
  < 1e-13 relative.

Cases: `icc_balanced` (30 x 4, sigma_s 2, rater offsets, sigma_e 1), `icc_scale` (rater 4 rescaled 1.3x: agreement
vs consistency), `icc_negative`, `icc_zero` (refusal), `icc_unbalanced_wide` (refusal -> A06), `vc_crossed` (40
subjects, 5 raters, incomplete crossed), `vc_oneway` (unbalanced 1-4 ratings, different raters), `vc_disconnected`
(refusal), `vc_balanced` (= icc_balanced long: REML equals ANOVA when components are positive), `ba_paired`,
`ba_proportional`, `ba_positive` (log ratio), `ba_nonpositive` (refusal), `ba_repeated_rows` (refusal), `ba_large`
(n = 600: ncp z sqrt(n) > 37.62), `ba_replicates` (24 subjects, 1-4 paired replicates), `ccc_pairs`, `ccc_constant`
(refusal).

Tiers (CONTRACTS.md 0.1): CF closed forms; SF interval endpoints from F / noncentral-t quantiles (rel 1e-7); PAR for
REML variance components (SD scale abs 1e-3 x max(1, |o|)) and ICC_vc; OBJ for the REML criterion.
