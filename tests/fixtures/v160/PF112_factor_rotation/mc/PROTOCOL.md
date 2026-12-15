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
