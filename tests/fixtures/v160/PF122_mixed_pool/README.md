# PF122 part A - pooled mixed-model fixed effects (v1.6.0, workstream I, I04)

`generate.R` (seed 122001): 24 clinics x 12 patients, MAR missingness; m = 6 FROZEN completions by native mice
2l.lmer / 2l.bin (cluster -2, random slope of x for y). `oracle.R`: lme4 lmer (REML, ML) / glmer (Laplace) per
completion; Rubin with infinite complete-data df (Rubin 1987 df) and D1 of the arm term written out -> `expected.csv`.
Tier CF (same lme4 call; |a - o| <= 1e-10 max(1, |o|), log p 1e-8). Test: tests/test_v160_mi_pooled_mixed.py.
