# PF123 EFA after MI (v1.6.0, workstream I, I06)

`generate.R`: efa (6 items, loadings 0.75/0.65/0.55, n = 240, seed 123201) and efa2 (loadings 0.85/0.80/0.75,
n = 400, seed 123202), MAR, m = 4 pmm completions. `oracle.R`: factanal varimax per completion, reference of the mean
correlation matrix, alignment by enumeration, bootstrap B = 20 with seed rule set.seed(77 + 1000 i + b) and the
invalid-fit rule of PREDECLARED.md addendum 1. Tiers ROT (abs 1e-4) / BOOTFIX (rel 1e-6). Test:
tests/test_v160_mi_factor.py.
