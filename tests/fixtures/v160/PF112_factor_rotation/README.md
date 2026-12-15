# PF112 — rotation, retention, scores, stability (workstream D, F05–F08)

Synthetic data only (the PF111 CSVs, referenced by relative path `../PF111_factor_matrices`). Produced BEFORE any
application run; the oracle never reads application output.

## Files
| File | What |
|---|---|
| `reference.R` -> `reference_r.json` | native R (psych 2.6.9, GPArotation 2026.8-2, base R): rotations of the native ML loadings (randomStarts 50 / geomin 100), stats::promax, psych::factor.scores weights, psych::VSS MAP, parallel-analysis null eigenvalues (tiny5 B = 30, cont12 B = 200, seed 7, both nulls) with the pinned RNG rule, bootstrap stability reference (cont12, ML m = 3, oblimin, B = 30, boot_seed 11) |
| `pa_draws_tiny5_permutation.csv` | regenerated permutation indices: one row per (b, j): columns b, j, r1..r40 (1-based row index of each permuted row) |
| `pa_draws_tiny5_normal.csv` | regenerated normal draws: one row per (b, i): b, i, z1..z5 (17 significant digits) |
| `expected.py` -> `expected.json` | numpy oracle values: rotations of the oracle's OWN ML loadings (cont12 m = 3, cont24 m = 4), promax, score weights / first-5-row scores of the oblimin solution, oblimin residuals, tiny5 PA statistics recomputed in numpy from the regenerated draws |
| `contract.json` | route ids, tiers, pinned RNG rules, packages, warning policy |

## Pinned RNG rules (WS_EFA_NOTES.md 1.5 / 1.7 / 1.8) as implemented by reference.R
- PA: `set.seed(seed, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")`; replicates in
  order; permutation: for j = 1..p `idx <- sample.int(n)`, `x[idx, j]`; normal: `matrix(rnorm(n * p), n, p)`. Each null
  type starts from its own `set.seed`.
- Full-sample rotation starts: `set.seed(1606, kind = "Mersenne-Twister", normal.kind = "Inversion")`; identity + 50
  `qr.Q(qr(matrix(rnorm(m * m), m)))`.
- Bootstrap: `RNGkind("L'Ecuyer-CMRG", normal.kind = "Inversion", sample.kind = "Rejection"); set.seed(boot_seed)`;
  first the whole B x n index matrix (row b = `sample.int(n, n, replace = TRUE)`), then for b = 1..B ten random start
  matrices (identity prepended). INTERPRETATION of notes 1.8 ("then the per-replicate rotation starts"): all indices
  first, then all starts, replicate by replicate. Replicate: psych::fa ML rotate none, Heywood (uniqueness <= 0.005 +
  1e-6) invalid, GPFRSoblq oblimin from each start, minimum criterion among converged; post-processing (reflect
  largest |loading| positive, order by column SS); congruence with the full-sample pattern, exhaustive permutation
  maximising sum |congruence|, sign; unmatched if any matched |congruence| < 0.85; orthogonal Procrustes; type-7
  2.5 / 97.5 % intervals of the aligned loadings over valid matched replicates. (The ML convergence-gradient check of
  notes 1.2 is not applied in this reference.)

## Commands
```
Rscript.exe E:/sx_v16_efa/tests/fixtures/v160/PF112_factor_rotation/reference.R
python tests/fixtures/v160/PF112_factor_rotation/expected.py
```

## Oracle vs native agreement (checked 2026-12-14, before any app run)
- Criterion definitions: the oracle's criteria evaluated at GPArotation's solutions reproduce GPArotation's reported
  criterion values to <= 2e-16 (relative), for all six GPA rotations, both datasets.
- Rotated solutions (oracle multistart on the oracle's ML loadings vs native GPArotation on psych's ML loadings), after
  post-processing and sign / permutation alignment: pattern <= 2.8e-6, Phi <= 2.4e-7 (promax 6.7e-7); minimum
  congruence 1.000000. The loading difference is inherited from the two ML extractions (psych ~4e-6 in h2).
- Criterion minimum: native vs oracle relative difference <= 5.5e-7 (oblimin 5.1e-7, geominT 5.5e-7): GPArotation stops
  at eps = 1e-5 (gradient norm), the oracle at 1e-9. This is INSIDE the ROT criterion tier (rel 1e-6) but with a
  narrow margin; an app using GPArotation defaults should be compared against the native value or with the criterion
  evaluated at its own solution.
- Score weights (Thurstone / Bartlett / ten Berge) vs psych::factor.scores: <= 5e-6 (after alignment; same source of
  difference).
- MAP: psych::VSS `map` (m = 1..p-1) = oracle `map_sq[1:]` to 4e-12. VSS does not report m = 0.
- PA tiny5: null eigenvalues (PCA and SMC-reduced), 95 % quantiles and suggested counts: numpy from the regenerated
  draws = native to <= 2e-15; counts identical. cont12 B = 200: native suggested count 3 for every criterion / null.
- Bootstrap cont12: 30 / 30 valid, none unmatched; median matched congruence .996 / .994 / .995; the full-sample
  oblimin pattern of the reference = the oracle's oblimin pattern to 2.8e-6.

## Not produced here
- The PF112 Monte Carlo recovery calibration (congruence >= .95 in >= 95 % of replicates) is not part of this
  fixture; it needs its own predeclared protocol.
