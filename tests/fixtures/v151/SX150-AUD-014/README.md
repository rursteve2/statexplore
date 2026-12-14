# SX150-AUD-014 — pooled pairwise marginal-mean contrasts with the selected adjustment (v1.5.1 corrective case)

Data: the fixed V15-PF07 data and completions (`../../v150/V15-PF07/`; synthetic, m = 5); one-way ANOVA y ~ arm3
(3 groups: Control / Low / High). No new data or seed.

Oracle: `oracle_native.R`, written without StatExplore code: `lm(y ~ arm3)` (treatment coding) per completed
dataset, each pairwise difference of group means as L'b with variance L'VL, Rubin pooling by `mice::pool.scalar`
(dfcom = n - 3 = 157), two-sided pooled p by `pt()`, and `p.adjust(..., "holm")` / `p.adjust(..., "bonferroni")` over
the three pooled p values (the family of the factor). Holm and Bonferroni differ here (Low - High: 0.048 vs 0.072).

Produced on 2026-12-13 with R 4.6.2, mice 3.20.0:

    Rscript oracle_native.R tests/fixtures/v150/V15-PF07 tests/fixtures/v151/SX150-AUD-014/expected.json r/library

Used by `tests/test_v151_routes.py::test_SX150_AUD_014_native_R_selected_adjustment_matches_p_adjust` (relative 1e-9).
