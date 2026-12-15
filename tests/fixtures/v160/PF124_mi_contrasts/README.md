# PF124 - custom pooled contrasts, joint tests, multiplicity and margin decisions (v1.6.0, workstream I, I07)

Synthetic data only. `generate.R` (seed 124001, native mice 3.20.0) writes `PF124_data.csv` (n = 150; MAR missingness
in y, x1, ybin) and `PF124_completions.csv` (m = 8 FROZEN completed datasets). `oracle.R` (independent of StatExplore:
plain lm / glm per completion, Rubin / Barnard-Rubin, one-sided t, p.adjust Holm / Bonferroni, TOST and noninferiority,
D1 with Reiter / Li df and D2 written from the published formulas) writes `expected.csv`.

Predeclared tolerances (CONTRACTS.md 0.1, tier CF, fixed before the app was run): |a - o| <= 1e-10 max(1, |o|); log p
|a - o| <= 1e-8; EXACT for ids, df1 and refusal ids. Test: tests/test_v160_mi_contrasts.py (also the adverse / refusal
controls), tests/test_v160_mi_contrasts_gui.py (GUI + fresh-R concise code, rel 1e-8).
