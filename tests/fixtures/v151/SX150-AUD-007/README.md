# SX150-AUD-007 — one-sided pooled t tests (v1.5.1 corrective case)

Data: the fixed V15-PF07 data and completions (`../../v150/V15-PF07/PF07_data.csv`, `PF07_completions.csv`; synthetic,
seed 15007, m = 5 mice 3.20.0 completions; see that README). Nothing new is generated (no seed of its own).

Configurations (`expected.json`, keys A-G): t_one_sample mu = 4 greater (A), two-sided (F, positive control),
less at 99 % (G); t_independent grp less at 90 % (B); t_welch grp greater (C, reversed direction, p ~ 0.95);
t_paired post - pre greater (D, deep tail p ~ 6e-23); prop_one ybin event 1, p0 = 0.45, greater (E, logit scale).

Oracle: `oracle_native.R`, written without StatExplore code: plain `stats::t.test` per completed dataset, Rubin pooling
by `mice::pool.scalar` with the declared complete-data df (Welch: minimum per-imputation Welch df), one-sided tail
`pt()` / bound `qt(level)` by hand on the pooled Barnard-Rubin df; complete-case comparator = plain
`t.test(alternative =, conf.level =)` on the complete cases (prop_one: logit Wald z on the complete cases).

Produced on 2026-12-13 with R 4.6.2, mice 3.20.0 (the app's pinned library):

    Rscript oracle_native.R tests/fixtures/v150/V15-PF07 tests/fixtures/v151/SX150-AUD-007/expected.json r/library

Used by `tests/test_v151_routes.py::test_SX150_AUD_007_native_R_pooled_one_sided_and_complete_case` (relative 1e-9).
