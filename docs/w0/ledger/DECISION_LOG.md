# Decision log

Original 24 decisions, 40 implementation decisions and 28 PDS remain in approved specifications. Do not treat this blank log as changed scope.

For each proposed change: ID/date, source requirement, question, alternatives, chosen option and rationale, statistical/identity/privacy/regression impact, independent reviewer input, owner approval if required, effective commit and affected test IDs. Preserve old entries; no silent default change.

## W0-Q01 — Paired Cohen's d_z confidence interval (owner decision 2026-11-30)
- Source: W0.02 contract review (ATA-002); accepted PF026 / PF037 reference; crosswalk C04 "dz/gz, sign and nct".
- Question: the application reported the normal-approximation interval of `effectsize::repeated_measures_d(method = "z")`
  ([0.5385, 0.9424]); the accepted reference is the exact noncentral-t interval ([0.537130548769, 0.941322690174]).
- Alternatives: (a) noncentral t; (b) keep the normal approximation, labelled.
- Chosen: **(a)** noncentral t; point estimate and difference direction (first − second) unchanged. Implemented with
  `effectsize::cohens_d(sx_diff, mu = 0)` (verified against the bundled effectsize 1.0.3: endpoints within 2.8e-9 /
  1.5e-8 of the exact inversion — effectsize's root-finding precision, inside the PF026 tolerance 2e-9 + 2e-6·|e|).
  The CI method is shown in the result table (`ci_method = "noncentral t"`), its notes, the generated / exported R code
  (comment + call) and the stored result metadata; no teaching text exists for paired d_z (nothing to change).
- Impact: changes the displayed d_z CI of paired t-tests (slightly narrower / shifted); estimate, t, df, p unchanged.
  Historical results keep their stored tables and scripts.
- Commit 6fca4ba; tests tests/test_w0.py::test_w0_q01_* (small n, negative, large, conf 90/99, reversed order,
  incomplete pairs, zero-variance refusal); contract ATA-CONTRACT-1.3 ATA-002 nct + PF026 delta.ci + ci_method checks.

## W0-Q03 — Survey weighted-mean design effect (owner decision 2026-11-30)
- Question: `survey::svymean(deff = TRUE)` uses the sum of weights as the population size (without-replacement
  convention): 3.03 for SX010 (Σw = 182.6, n = 96) vs 1.44 with replacement; arbitrary imported weights need not be
  unscaled inverse inclusion probabilities.
- Chosen: `deff = "replace"` (design variance relative to SRS WITH replacement), labelled in the table
  (`deff_reference = "SRS with replacement"`), notes and code; the without-replacement convention is not reported
  (no new configuration interface in W0). Mean, SE and CI are unchanged (verified).
- Verification: both conventions computed by direct R and by independent NumPy (SUP-1 keys `mean.design_effect`,
  `mean.design_effect.wor`); positive constant weight rescaling (×7.5) leaves mean, SE, CI and the with-replacement
  deff unchanged while the without-replacement deff changes (test_w0_q03_*); replicate (JKn) designs supported.
- Historical results keep their stored tables and scripts. Commit 90c0050.

## W0-Q04 — GEE reference for ATA-008 (owner decision 2026-11-30)
- Chosen: score ATA-008 against the ORIGINAL accepted PF034C reference: all 30 dynamic keys (initialized_scale 2,
  score_zero 3, robust_covariance 9, coef 3, independence_naive_covariance 9, QIC 4) re-applied to the application's
  native fit with their original tolerances read from the archived PF034C comparisons
  (`qa/ata_adapter/controller/pf034c.py`). PF034C's scale.fix = TRUE holds the initialised Pearson scale (11.9541358485423
  in the archive), equal to the application's estimated scale for this Gaussian independence pilot; this numerical
  equivalence does **not** establish equivalence for other GEE configurations.
- PF034C-R1 (34 checks) retained as supplemental independent checks; original PF034C not overwritten or weakened;
  GEE estimator unchanged. Commit 2833a23.

Independent audit: Fable (separate context) — pending at the time of writing; external independent verification and
owner acceptance pending.
