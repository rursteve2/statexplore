# PF127_med_teaching (v1.6.0, workstream G, T01/T03)

Synthetic teaching fixtures for the multilevel mediation / moderation lessons (method.M01, method.M05) and the worked
examples ex.M01 / ex.M05. No real persons; all data come from seeded generators.

| File | Generator / seed | How produced |
|---|---|---|
| `data/ds.ward_strain.csv` | `statexplore.teaching_library.datasets_med._ward_strain`, seed 160601 (numpy Generator(PCG64)) | `DATASETS["ds.ward_strain"].csv_text()` written as UTF-8 bytes; byte-pinned by `tests/test_v160_med_teach.py` |
| `data/ds.overtime_support.csv` | `datasets_med._overtime_support`, seed 160602 | as above |
| `examples_reference.R` -> `examples_expected.json` | the two CSVs | independent native R (decomposition by `ave()`, separate `lmerTest::lmer` REML equations at a tighter optimum, Monte Carlo draws regenerated from the declared seed 160603 and the documented draw order, `lmerTest::contest1D` simple slopes); run `Rscript examples_reference.R <this folder> <repo>/r/library` (R 4.6.2, pinned library) BEFORE any app comparison |

Order of work: the datasets were generated and byte-pinned, the reference script was written and run, its output was
appended to the package file `teaching_library/data/examples_expected.json` (existing keys and CRLF line endings
unchanged), and only then were the worked examples run through the production route.

Predeclared tolerances (fixed before the app comparison):
- worked examples: the PAR tier of CONTRACTS.md section 0.1 (relative 1e-4) for path estimates, SE, Satterthwaite df,
  indirect products, Monte Carlo percentile endpoints (same seed and draw order, draws scaled by each fit's own
  fixed-effect covariance) and simple slopes; the app uses the package-default optimizer, the reference a tighter
  optimum;
- lesson numbers and exercise answer keys are recomputed in the test by numpy (independent of the app and of the
  r_check, which the inherited library test runs in native R at 1e-9).
