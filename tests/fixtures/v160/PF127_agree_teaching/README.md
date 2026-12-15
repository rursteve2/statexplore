# PF127_agree_teaching (v1.6.0, integration workstream ifix): agreement teaching datasets and worked examples

Synthetic data only (seeded generators; no person's data).

| File | Generator / seed | How produced |
|---|---|---|
| `data/ds.ulcer_staging.csv` | `statexplore.teaching_library.datasets_agree._ulcer`, seed 160301 (numpy Generator(PCG64)) | `DATASETS[id].csv_text()` written as UTF-8 bytes; byte-pinned by `tests/test_v160_ifix_teach.py` |
| `data/ds.wound_area.csv` | `_wound`, seed 160302 | as above |
| `data/ds.mobility_raters_long.csv` | `_mobility_raters`, seed 160303 | as above |
| `data/ds.bp_devices_long.csv` | `_bp`, seed 160304 | as above |
| `examples_reference.R` -> `examples_expected.json` | the four CSVs | independent native R, fresh `Rscript --vanilla` (see ../PF127_registry/README.md), run BEFORE any application run on these data |

Worked examples ex.A01-ex.A09m cover the ten agreement production keys (agree_kappa, agree_multi, agree_kripp,
agree_kendall, agree_icc, agree_icc_vc, agree_ba, agree_ba_repeated, agree_ccc, agree_sem). Tolerances: relative 1e-7
(inherited example tier) for closed forms; relative 1e-4 for the REML variance components / ICC_vc (ex.A06).
