# fix2_hist_alt — a genuine StatExplore 1.5.0 pooled record with a selected one-sided alternative

`record_v150.json` was produced by `make_record.py write <path>` with `PYTHONPATH=<v1.5.0 source 241076d>/src`
(synthetic data, five fixed per-imputation fits q = 0.9, 1.3, 1.1, 0.7, 1.25, u = 0.40, 0.42, 0.39, 0.45, 0.41,
complete-data df 10; spec `t_independent`, options `{"alternative": "greater"}`). It is the v1.5.0 sealed record as
stored: routes_version `v1.5.0-pool-1`, no record-level `alternative`, two-sided p 0.1776833325334735 (SX150-AUD-007:
v1.5.0 did not apply the alternative). Used by tests/test_v151_fix2.py (SX151-FIX2-F7: read-time notice, stored values
unchanged). No R run is needed: the fits are given.
