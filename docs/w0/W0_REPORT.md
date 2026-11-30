# W0 — Application Testing Adapter qualification: developer exit report (qa.ata.3)

**Scope.** This report covers Rev4 work package W0 only, after the owner's statistical decisions of 2026-11-30
(W0-Q01, W0-Q03, W0-Q04). The handoff is *StatExplore v1.4.0 Gated Master Developer Handoff — Revision 4*.

- This is not a release acceptance certificate and not adapter acceptance. ATA-G0…G6 still need the external
  independent review and the owner's acceptance.
- Milestones A–D (W1, W2) have **not** started, and W1 needs explicit authorization.
- The qa.ata.2 report is kept unchanged: [W0_REPORT_qa.ata.2.md](W0_REPORT_qa.ata.2.md).

| Item | Value |
|---|---|
| Accepted baseline | v1.4.0-alpha.2 `1e6b38869cb3` (unchanged) |
| QA predecessor | v1.4.0-alpha.2-qa.ata.2 `3b9d7b4ea1c9` (kept) |
| QA build commit (tag `v1.4.0-alpha.2-qa.ata.3`) | `cd0fbfebabd0`, `_build.json` clean, src digest `5eda9118…` (89 files) |
| QA `StatExplore.exe` SHA-256 | `350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb` |
| QA build manifest (kit `QA_BUILD_SHA256SUMS.txt`) | `48ff6601e84020537c182f56919de704feeb4a4b46a9633ab1f34cd789c1d8a0` |
| Pilot kit ZIP (built from `5f77a74`; only `qa/` differs from `cd0fbfe`) | `50144532d7c1abffa03d63e0ee17cebe68d86e549d23cdf487dc04de6c50233d` |
| QA portable ZIP | `c81ad4a89f083dc3e0253fb59d2a232ae96d064b30a491c9c0e840ebf7610e87` |
| QA tree vs accepted portable | `R/`, `rlib/` and every other file are byte-identical except `StatExplore.exe`, `base_library.zip`, `_build.json` and `_build.txt`; `QA_BUILD_NOTICE.txt` is added |
| Adapter | v0.3.1 (`qa/ata_adapter`), contract **ATA-CONTRACT-1.3** (634 checks per run) |

## 1. Owner decisions applied (decision log: [ledger/DECISION_LOG.md](ledger/DECISION_LOG.md))

| ID | Decision | Implementation | Verification |
|---|---|---|---|
| W0-Q01 | Paired d_z CI = exact noncentral t | The application inverts P(T ≤ t) = E[Φ(t√(V/df) − ncp)] itself, integrating over break points, and labels the result `ci_method = "noncentral t"`. R's `pt(ncp = )` is not used: it approximates above ncp 37.62. | The owner's ATA-002 values are reproduced to 1e-15. 12 regression tests. Fable R3: 379 grid cases, 27 600 scan intervals and 3 000 random cases agree with an independent oracle and SciPy / Boost within the PF026 tolerance |
| W0-Q03 | Survey deff = `"replace"`, labelled | `svymean(deff = "replace")`, `deff_reference = "SRS with replacement"` | Both conventions are computed by R and NumPy. Rescaling the weights ×7.5 changes only the without-replacement deff; mean, SE and CI are unchanged |
| W0-Q04 | ATA-008 scored on the original PF034C reference | All 30 keys use their original archived tolerances (`controller/pf034c.py`). The 34 PF034C-R1 checks are kept as supplemental checks | 30 / 30 pass (largest error 7.3e-12 absolute, 2.2e-14 relative). Equivalence of the fixed initialised scale is claimed for this Gaussian independence pilot only |

## 2. Defects found and fixed (all with red / green tests)

| ID | Sev | Defect | Fix |
|---|---|---|---|
| W0-D02 | P2 | GEE coefficient p came from geepack's `1 - pchisq`, so Time showed p = 0 (true value 3.3e-92) | upper chi-square tail |
| W0-D03 | P2 | `log10_p` columns were treated as p-values and displayed blank or as "< 1e-300" | log columns are shown as numbers |
| W0-D04 | P2 | an underflowed p was displayed as a blank cell | escaped "< 1e-300" |
| W0-D05 | P2 | GEE specifications carried a random / residual structure that GEE does not have | coherent specifications; legacy specifications are normalized |
| W0-D06 | P2 | the GEE time-form comparison was never computed | robust Wald test from the model matrices |
| W0-D07 | P2 | JKn / Fay replicate designs were offered but always failed in R (Fable DEC-04) | refused before any R call |
| W0-D08, D09 | P2 | the first exact d_z inversion diverged or under-sampled at small df and large t (Fable DEC-10 / DEC-11) | break-point integration (`cb98568`); never released |
| W0-D10 | P3 | a worker killed at the time limit after writing COMPLETED left that claim in its case directory (found by SR04 on this build) | controller replaces it with `KILLED_BY_CONTROLLER` and keeps the worker's report (`5f77a74`) |

Register: [ledger/DEFECT_REGISTER.csv](ledger/DEFECT_REGISTER.csv). D02–D07 change alpha.2 behaviour inside the QA
build only, and accepting them is the owner's decision. Open P0 / P1 / P2: 0 / 0 / 0.

## 3. Results on the exact QA build (frozen exe `350609a0…`, real display)

| Case | A1 contract | A3 GUI |
|---|---|---|
| ATA-001 Welch | CONTRACT_PASS (28) | GUI_PASS |
| ATA-002 paired | CONTRACT_PASS (18) | GUI_PASS |
| ATA-003 ANOVA | CONTRACT_PASS (50) | GUI_PASS |
| ATA-004 Pearson | CONTRACT_PASS (8) | GUI_PASS |
| ATA-005 logistic | CONTRACT_PASS (88) | GUI_PASS |
| ATA-006 nlme ML | CONTRACT_PASS (349, 2 underflow-consistent) | GUI_PASS |
| ATA-007 survey | CONTRACT_PASS (15) | GUI_PASS |
| ATA-008 GEE | CONTRACT_PASS (78, 1 underflow-consistent) + PF034C 30 / 30 | GUI_PASS |
| ATA-R01 refusal | REFUSAL_PASS | — |

Run `qa3_frz` gave 634 / 634 contract checks with 0 FAIL, MISSING or DECISION. The independent replay
(`controller/review.py`, pinned exe and tree) is consistent with 55 / 55 anchors.

Other checks on this build:

- Acceptance kit SX-ACC-1.4.0a2-1 on the QA exe: **173 / 173 PASS**, 0 FAIL, 0 BLOCKED.
- `--selftest --full`: OK.
- Full pytest suite on `cd0fbfe`: **1031 passed, 0 failed, 235 skipped**. The skips are the baseline pandas-2 and
  screenshot set.
- Adapter suite on `5f77a74`: **124 / 124**, 0 skipped, including the end-to-end crash and timeout controls.

**Stress / reliability** (plan [W0_stress_plan.md](W0_stress_plan.md), unchanged thresholds, frozen QA build, real
display):

| ID | Result |
|---|---|
| SR02-W0 | **PASS.** 3 consecutive full runs (9 cases, A1 + A3). Statuses and every contract / display observation were identical, with 0 orphan processes after 10 s. Peak working set was 475 MB (limit 2.0 GB). Elapsed 68.1 / 64.2 / 64.3 s, ratio 1.06 (limit 1.5) |
| SR04-W0 (2 s limit) | First run: no case passed falsely and there were 0 orphans. However, ATA-005's worker had written COMPLETED before it was killed, which breaches the threshold "no case directory claims COMPLETED for a killed worker" → **finding W0-D10**, fixed. Rerun on the fixed controller: no case passed falsely (timed-out cases BLOCKED / FAIL); 0 orphans after 10 s. ATA-005 hit the same race again and its status now reads `KILLED_BY_CONTROLLER` (worker reported COMPLETED), with no COMPLETED claim left for any killed worker — **PASS** |
| SR08-W0 | **PASS.** A normal cycle immediately after the SR04 rerun had statuses and every observation identical to SR02 cycle 1, with 0 orphans |
| SR08-unit | NC11 crash / timeout / killed-after-COMPLETED with fake workers — PASS |

**Owner kit dry run** (fresh extraction of the rebuilt kit and the QA portable, pinned archives beside them, then
`Run_ATA_Pilot.cmd`): exit 2 (the normal end of a pilot run). All 9 cases are as above, and the independent review is consistent.

## 4. Independent audits

Fable audited the decision work: FABLE-W0-DECISIONS (Q01 HOLD, then fixed; Q03 GO with DEC-04 → W0-D07; Q04 GO),
then R2 and R3 (DEC-10 / DEC-11 fixed, GO). The earlier W0 audits are listed in the qa.ata.2 report.

The owner instructed (2026-11-30) that minor revisions get no Fable re-review. The W0-D10 controller fix and the
packaging changes are minor, so they were verified by red / green tests and the reruns above rather than by Fable.
Fable reports are recommendations, not approvals.

## 5. Open items and limitations

- The owner still needs to run the qa.ata.3 kit (A1 + A3 on the owner's PC) and accept D02–D07 / D10 in the QA build.
- The external independent review (R10) and owner acceptance (R11) are outstanding.
- W0 does not cover A2 workflows beyond the inherited suite, A4 performance beyond the kit's cases 55–61, a clean
  machine or VM (QA4-05) or physical DPI.
- The ATA-008 equivalence statement is limited to the Gaussian independence pilot.
