# PF127 (workstream D): PCA / EFA teaching datasets and worked-example references

- `data/ds.efa_symptoms9.csv`, `data/ds.efa_climate8.csv`, `data/ds.efa_ability6.csv`: byte-pinned output of
  `statexplore.teaching_library.datasets_efa` (numpy Generator(PCG64), seeds 160401 / 160402 / 160403; generator,
  dictionary and ground truth in that module). Synthetic; no person's data.
- `examples_reference.R`: independent native-R reference for the worked examples ex.F01-ex.F08, written from the pinned
  conventions in docs/v1.6.0/WS_EFA_NOTES.md section 1 (base R, psych, GPArotation), not from the application's
  generated R. Output `examples_expected.json` (jsonlite, 17 digits; package versions recorded under `_versions`).
- Produced BEFORE any application run against these data. Tolerances (CONTRACTS 0.1): CF (relative 1e-7 in the
  inherited example runner) for closed-form / identically replayed values (PCA eigen, polychoric matrix and KMO, MAP,
  parallel analysis on the identical seeded permutation draws, PAF + promax); PAR (1e-4) for ML-based values (psych's
  L-BFGS-B stops at its own tolerance).
- Command: `Rscript -e ".libPaths('<repo>/r/library'); commandArgs <- function(trailingOnly = FALSE) '<this dir>';
  source('<this dir>/examples_reference.R')"`.
