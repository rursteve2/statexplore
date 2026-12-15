# PF112 MC recovery calibration (F02 ML + F07 oblimin) — predeclared protocol

Written and committed BEFORE the run (WS_EFA_NOTES section 2; CONTRACTS 0.1 tier MC and the MC multiplicity rule).

- **DGP.** The PF111 `cont12` generating truth (`../../PF111_factor_matrices/generating_truth.json`): p = 12, m = 3,
  Lambda with loadings .5-.8 and two cross-loadings (.25, .20), Phi off-diagonals .30 / .20 / .25, standardized items
  (correlation metric). n = 500 rows per replicate, multivariate normal, R = 500 replicates, seed 112001
  (`set.seed(112001, kind = "Mersenne-Twister", normal.kind = "Inversion")`, data X = Z chol(Sigma), Z n x p
  `rnorm`, replicates in order). All replicates are archived (results.json); none is redrawn.
- **Estimand (population truth of the procedure).** The rotation estimates the oblimin (gamma = 0) solution of the
  POPULATION correlation matrix, not the generating Lambda (rotations are not unique). `truth.py` computes it with the
  independent numpy oracle: exact ML factors of Sigma (psi = true uniquenesses), oracle GPA oblimin (Kaiser normalized,
  50 starts), oracle post-processing -> P*, Phi* (truth.json).
- **Procedure under test.** The application's own R helpers (`statexplore.analysis.factor_r.FA_R`, exported verbatim
  by mc_run.py): `sx_fa_matrix(X, "pearson")`, `sx_fa_extract(R, 3, "ml", n)`, `sx_fa_rotate(L, "oblimin", seed =
  1606, n_starts = 50)`. A replicate is invalid when the extraction did not converge, is Heywood, or the rotation
  failed (counted).
- **Alignment.** Each replicate's pattern is aligned to P* by the exhaustive permutation maximising sum |Tucker
  congruence| and signs (Phi permuted / reflected accordingly).
- **Criteria (binding).**
  - C1 recovery: share of replicates (invalid counted as failures) with min matched congruence >= .95 must be >= .95.
  - C2 factor correlations: for each of the 3 off-diagonals, |mean(phi_hat) - phi*| <= 3 MCSE AND <= delta = .02.
  - C3 pattern: max over 36 entries |mean(aligned loading) - P*| <= delta = .02 (descriptive, no MCSE rule).
  - Multiplicity rule (CONTRACTS 0.1): an isolated C2 check between 3 and 4 MCSE -> REVIEW_REQUIRED (no rerun with a new
    seed); beyond 4 MCSE or two failing C2 checks -> FAIL.
- **Outputs.** results.json: per-replicate min congruence, phi_hat, validity reason; summaries with MCSE; verdicts.

## Run log (append-only)
- Attempt 1 (archived as `results_attempt1_invalid.json`, INVALID): the application helper `sx_fa_starts` called
  `set.seed(1606)` on the GLOBAL RNG inside every replicate, so after replicate 1 every replicate regenerated the
  same data set (the "MCSE" collapsed and C2 / C3 reported z of several hundred). Harness/helper defect, not a
  statistical result. Correction: `sx_fa_starts` now restores the caller's RNG kind and stream (no change to any
  application output: the starts are identical). Attempt 2 reruns the SAME protocol and seed unchanged.
- Attempt 2 (`results.json`, the protocol run): 500 / 500 valid. **C1 PASS** (recovery share 1.000; the binding
  CONTRACTS criterion "congruence >= .95 in >= 95 % of replicates"). **C3 PASS** (max |pattern bias| .0086 <= .02).
  **C2 FAIL** under the predeclared rule: mean phi_hat .3366 / .1946 / .2778 vs phi* .3461 / .2001 / .2888 (bias
  -.0095 / -.0055 / -.0110, all within delta = .02, but z = 4.48 / 2.23 / 4.51 MCSE: two checks beyond 4 MCSE).
  Not rerun, tolerances unchanged.
- Investigation (not a rerun of the protocol; `investigation_n2000.json`, same seed rule, R = 200, n = 2000): bias
  -.0022 / -.0035 / -.0056 (z 1.30 / 1.62 / 3.19): the attenuation of the ML + quartimin factor correlations shrinks
  with n, i.e. a finite-sample property of the estimator (rotation of noisy loadings), not an implementation defect
  (the implementation reproduces native GPArotation and the numpy oracle at the ROT tier on fixed data, PF112 tests).
  Disposition: C2 recorded as FAIL with this evidence for the reviewer; Phi is reported as an estimate without an
  interval; the bootstrap stability route shows its sampling variability.
