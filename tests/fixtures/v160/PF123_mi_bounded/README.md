# PF123 bounded coefficients (v1.6.0, workstream I, I05)

`generate.R` (seeds 123101 / 123102): items (5 items, MAR, pmm, m = 5) and two balanced 25 x 4 cluster designs
(2l.lmer, m = 5); `cluster` contains a completed dataset with MSB < MSW (boundary refusal control), `cluster2` is the
positive control. `oracle.R`: psych::alpha + van Zyl et al. (2000) variance, aov mean squares, transformed-scale Rubin
(df = Inf). Tier CF. Test: tests/test_v160_mi_transformed.py.
