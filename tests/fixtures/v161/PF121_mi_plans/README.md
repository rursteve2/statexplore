# PF121 - questionnaire and multilevel MI plans (I01-I03)

Appended in Permanent Fixtures v0.19.0 (StatExplore v1.6.1, owner decision OWN-161-01 "practical fill"). PF v0.18.0
listed PF121 as ABSENT (OWN-160-25). This folder is ASSEMBLED from existing v1.6.0 evidence plus a fresh native
replay; what comes from where is stated below. Synthetic data only.

| File | Produced by | Derived from |
|---|---|---|
| `generate_pf121.py` | written for v0.19.0 | the three data generators are copied VERBATIM from the v1.6.0 source tests `tests/test_v160_mi_pmm.py::_frame("tail")` (I01, seed 121001), `tests/test_v160_mi_multilevel.py::frame` (I03, seed 121101), `tests/test_v160_mi_items.py::_data` (I02, seed 121201) |
| `data_i01.csv`, `data_i03.csv`, `data_i02.csv` | `generate_pf121.py` | the generated data as decimal text (empty = missing) |
| `native_i0*/data.csv`, `where.csv` | `generate_pf121.py` | the replay input encoding (column v00k = k-th generated column; numeric cells exact binary hex, categories as 1-based positions of the declared levels; where.csv in the declared visit order). Checked at assembly: byte-identical to what the application's MI engine writes for the same plans (`engine.data_files`; check in `tests/test_v161_pf019.py`) |
| `replay_pf121.R` -> `expected_native.json` | native R 4.6.2 + mice 3.20.0, hand-written | the declared designs below; the replay rule (one `mice()` call per L'Ecuyer-CMRG stream k, maxit iterations at once) and the I01 / I03 model specifications are those of the hand-written native scripts in `tests/test_v160_mi_pmm.py` / `tests/test_v160_mi_multilevel.py`; the I02 replay (polr) is new, written from the I02 design |
| `oracle_pf121.py` -> `expected_oracle.json` | numpy, no statexplore import | I01 tail-risk metrics (the rule of `test_v160_mi_pmm._numpy_oracle`) and flag; I03 level-2 broadcast / observed-cell / where checks; I02 score per completed dataset (`test_v160_mi_items` oracle rule) and the pooled mean by Rubin's rules with Barnard-Rubin df (dfcom = n - 1) |
| `contract.json` | written for v0.19.0 | routes, tiers (CONTRACTS.md 0.1), seeds, packages, warning policy |
| `SHA256SUMS.txt` | assembly | file digests |

## Declared designs

- **I01** (PF121 part A, PMM guidance): x, z (binary, levels 0 / 1) complete, y missing in the predictor tail (n 300,
  63 missing). Plan: the explicit **norm alternative** of the PMM plan (y ~ x + z), m = 3, maxit 4, seed 121007.
- **I03** (part B, two-level): 30 clinics x 10, level-2 w (6 whole clinics missing), y, b (binary) missing; clinic =
  cluster (code -2); y `2l.lmer` with a random slope of x (code 2), b `2l.bin`, w `2lonly.norm`; visit y, b, w;
  m = 2, maxit 3, seed 121103.
- **I02** (part C, questionnaire items): items i1-i4 (1-5; i3 reversed in the score), age complete, i1 / i2 / i4
  missing (MAR on age); i1, i2, i4 by `polr` from the other items and age; the scale score `total` is neither imputed
  nor a predictor (post-imputation scoring); visit i1, i2, i4; m = 3, maxit 4, seed 121202.

The designs are those the application's plan recommendation produces for the v1.6.0 source tests' calls (I01:
`recommend(..., seed=121007, maxit=4)` + `pmm_guidance.norm_alternative`, m = 3; I03: `multilevel.recommend` as in
`test_v160_mi_multilevel._rec`, m = 2; I02: `items.recommend(..., seed=121202, maxit=4)`, m = 3) - written out here
as fixed parameters (the visit order and the predictor matrices are stated in `replay_pf121.R`).

## Expected values and tolerances (predeclared, `contract.json`)

- `expected_native.json`: the imputed value of every imputed cell (numeric as `%a` hex, categorical as level
  positions) per part and imputation. An application run of the same plan must reproduce them bit-identically
  (REPLAY tier); the application comparison is application evidence and is kept OUTSIDE this library (the source
  test `tests/test_v161_pf019.py::test_PF121_app_engine_reproduces_frozen_native_replay` at v1.6.1).
- `expected_oracle.json`: EXACT for flags / counts / identities, CF (|a - o| <= 1e-10 max(1, |o|)) for the pooled mean.
- Re-execution of the campaign's scripts: REPLAY (equality).

## Calibration evidence (not re-created here)

The Monte Carlo calibration of I01 (C1, TAIL / MCAR x pmm / norm, R = 500) and of the two-level imputation (C2,
cells A-D, R = 500) is in `PF105_130/PF123/PF123_mi_calibration/` (PREDECLARED.md, RESULTS.md, summary.json, scripts)
and its v0.19.0 rerun record (library `PF105_130/RERUN_v0190/PF123_mi_calibration/`; repository
`tests/fixtures/v161/RERUN_v0190/PF123_mi_calibration/`). I02 has no MC calibration in v1.6.0 (none was
predeclared); see `docs/v1.6.1/PF019_ALTERNATIVE_EVIDENCE_REQUEST.md`.

## Run

    python -I generate_pf121.py            # data + native inputs
    Rscript --vanilla replay_pf121.R .     # pinned library with mice 3.20.0 first on .libPaths()
    python -I oracle_pf121.py              # expected_oracle.json

Verifier: `tools/pf019/verify_campaign.py --campaign PF121_mi_plans` (re-executes all three in a sandbox and compares
with the committed files).
