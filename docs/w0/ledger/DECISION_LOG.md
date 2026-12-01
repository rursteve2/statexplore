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
  Revised after the Fable audit (DEC-01): effectsize's interval relies on R's pt(ncp = ), which switches to an
  approximation for ncp > 37.62 (e.g. n = 5, d_z = 15.4: upper limit 25.10 vs exact 25.69). The application now inverts
  the noncentral-t CDF itself: P(T <= t) = E[pnorm(t sqrt(V/df) - ncp)], V ~ chi-square(df), integrated over break
  points at the chi-square quantiles and across the whole pnorm transition, symmetry for negative t (commit 82f81ed,
  hardened in cb98568 after Fable DEC-10 / DEC-11: the first version failed outright for some n <= 4 inputs and
  under-sampled the transition for t >~ 100 at small df; R's pt(ncp = ) is not used at all — its AS 243 branch emitted
  precision warnings). Fable R3: 0 errors / warnings / failures on 379 grid cases (df 1-10000, |t| 0-1000,
  conf .5-.9999), 14 400 + 13 200 scan intervals and 3 000 random cases vs an independent oracle and SciPy / Boost,
  all within the PF026 tolerance; <= 0.07 s per interval. The owner's ATA-002 values are reproduced to 1e-15.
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
  deff unchanged while the without-replacement deff changes (test_w0_q03_*). Replicate-weight designs: JK1, BRR and bootstrap
  report deff = "replace"; JKn and Fay replicate designs could never run (missing rscales / rho, pre-existing W0-D07) and
  are now refused before any R call (correction of an earlier statement in this entry, Fable DEC-04).
- Historical results keep their stored tables and scripts. Commit 90c0050.

## W0-Q04 — GEE reference for ATA-008 (owner decision 2026-11-30)
- Chosen: score ATA-008 against the ORIGINAL accepted PF034C reference: all 30 dynamic keys (initialized_scale 2,
  score_zero 3, robust_covariance 9, coef 3, independence_naive_covariance 9, QIC 4) re-applied to the application's
  native fit with their original tolerances read from the archived PF034C comparisons
  (`qa/ata_adapter/controller/pf034c.py`). PF034C's scale.fix = TRUE holds the initialised Pearson scale (11.9541358485423
  in the archive), equal to the application's estimated scale for this Gaussian independence pilot; this numerical
  equivalence does **not** establish equivalence for other GEE configurations.
- PF034C-R1 (34 checks) retained as supplemental independent checks; they are mandatory in the contract (a failing
  supplemental check fails ATA-008: they verify the same fit independently at tighter tolerances). Original PF034C not
  overwritten or weakened; GEE estimator unchanged. For the application's independence fit the PF034C independence
  comparator is the fit itself, so initialized_scale.2 repeats initialized_scale.1: 30 keys, 29 distinct relationships
  (Fable DEC-05). Commit 2833a23.

Independent audit: Fable FABLE-W0-DECISIONS (Q01 HOLD → fixed 82f81ed; Q03 GO, DEC-04 fixed as W0-D07; Q04 GO, docs); external independent verification and
owner acceptance pending.

## SX-REV4-W0W1-01 — parallel W0 closure / provisional W1 (owner directive, 2026-11-30)
- Recorded owner authorization: Track 1 (W0 closure, first priority) and Track 2 (provisional A+B on an isolated
  branch, no merge / qualification / release / W2). Q01 / Q03 / Q04 recorded as transmitted; not reopened.
- PF034C-R1 replacement premise of Rev4 W0.03 is historical (superseded by W0-Q04); R1 stays supplemental.

## W0C-ARITH — AUD-ATA3-01 correction design (developer, Fable-challenged FABLE-W0C-01, 2026-11-30)
- Chosen: explicitly specified deterministic arithmetic (ATA-ARITH-1: left-to-right double summation, x * x) instead
  of a reproducibility allowance or math.fsum. Reason: it reproduces the archived 3.11 values exactly, keeps exact
  record equality, adds no second tolerance and needs no change to any frozen scientific tolerance.
- Legacy replay of adapter 0.3.1 archives is a separate, labelled mode (--legacy) under the identical contract;
  diagnostic re-scoring stays separate (exit 4). Historical archives are unchanged.

## SX-REV4-W0W1-02 rev 1.1 — W0 closure (AUD-ATA4-01) and Alpha.3 continuation (owner directive, 2026-11-30)
- Recorded owner authorization: continue W0 closure (correct AUD-ATA4-01, complete records, one consolidated
  internally qualified candidate) and provisional A+B on the isolated branch concurrently. No W1 integration, formal
  qualification or Alpha.3 release before external W0 verification, owner acceptance and continuation authorization;
  no C+D.
- Owner-approved standing policies DP-01..DP-04 recorded with their precedence in
  [STANDING_POLICIES.md](STANDING_POLICIES.md); they supersede model-specific assignments everywhere.
- Q01 / Q03 / Q04 unchanged and not reopened.

## W0D-PROC — AUD-ATA4-01 correction design (developer, 2026-11-30)
- Chosen: validate the whole `process.json` of current evidence (object; only `worker` / `gui`; worker mandatory; GUI
  record only where the GUI is planned, mandatory after a completed A1 evaluation and absent otherwise; exact fields
  with typed, mutually consistent `exit_code` / `killed` / `reason`; kill flag equal to the status file). Invalid or
  missing evidence raises `ProcessEvidenceError` and is reported as `EVIDENCE_INVALID`, never folded into a worker
  failure or treated as absent.
- Historical archives: 0.3.1 (QA-ATA.3) keep "no process records, only the kill is known". 0.3.2 (QA-ATA.4) archives
  are replayed only under `--legacy`, only with the pinned 0.3.2 controller digest `f94e7f11…`, with the 0.3.3 process
  validation; such a replay is historical and never qualifies the current candidate. Current qualification uses fresh
  0.3.3 evidence only. Scoring, references, tolerances and contract 1.3 are unchanged.
- Rejected: a reviewer that accepts 0.3.2 archives in strict mode (would relabel historical evidence as current), and a
  status vocabulary change for ordinary failures (would break exact replay of every earlier archive).
