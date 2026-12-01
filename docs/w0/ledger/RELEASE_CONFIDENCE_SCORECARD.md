# Release confidence scorecard — W0 closure (qa.ata.5)

Candidate: kit source `1907845ce41abd5a4baf9b67b989c063c681bf88` (adapter 0.3.3); kit `8b54a3c3…`; frozen controller digest
`3d8e8bb0…` (= source); QA exe `350609a0…` unchanged (build `cd0fbfe`); contract ATA-CONTRACT-1.3 unchanged. Earlier
scorecards: `RELEASE_CONFIDENCE_SCORECARD_qa.ata.4.md`, `RELEASE_CONFIDENCE_SCORECARD_qa.ata.3.md`. An evidence
checklist, not a probability that there are no bugs. Exclusions never count as passes.

| Criterion | Required | Actual | Evidence |
|---|---|---|---|
| Directive SX-REV4-W0W1-02 §3 (AUD-ATA4-01) | corrected, red/green, W0-PROC-01..14 | red on the QA-ATA.4 reviewer (null worker / gui → all pass), rejected by 0.3.3; W0-PROC-01..14 executed on source and frozen controllers | W0_REPORT §1, §3; REQUIREMENTS_TRACEABILITY |
| Independent audit of every correction | GO, findings closed | aud1 GO → aud2 / aud3 GO-with-fixes → aud4 **GO, no open findings** (AUD-W0D-01..12 closed; 06b accepted as designed) | closure/AUD-W0D_aud1..4 |
| Numerical comparisons | 100% | 634 / 634 (631 PASS + 3 UNDERFLOW_CONSISTENT); 55 / 55 anchors; PF034C 30 / 30; R1 34 / 34 (inside the 634) | public archive a40cecf0 |
| Cross-version strict replay | identical on every claimed reviewer | identical case outputs on CPython 3.11.1, 3.13.9 and the frozen controller (positive, killed and source archives; QA-ATA.3 / QA-ATA.4 originals in legacy mode) | pubrev/, suite_c4 |
| Negative controls / regression tests | 100% applicable | adapter suite **211 / 211**, 0 skipped (NC01–22, XVER-00..07, W0-PROC, AUD-W0D, launcher, E2E) | logs/suite_c4.txt, TEST_INVENTORY |
| Inherited application regression | 100% applicable | application source identical to `cd0fbfe` (1031 / 0 there; 235 skips reconciled per ID) — not rerun, no input changed | closure/SKIP_RECONCILIATION_qa.ata.3.csv |
| GUI (A3) | 100% applicable | 8 / 8 GUI_PASS on the real display; 473 displayed PASS + 100 not displayed by design (traced) | owner_dry_c4, SR02 |
| Stress / forced termination / recovery | 100% applicable | SR04 / SR02 ×2 / SR08 PASS, 0 orphans (quiet machine); C1 / C2 orphan samples invalidated (parallel W1 R jobs) and retained | STRESS_RUN_REGISTER |
| Privacy of published evidence | 0 private strings | pilot archives: 0 hits without redaction (originals); text logs / audit reports: redacted copies, index of original hashes | Evidence ZIP REDACTION_INDEX.csv |
| Owner existing-PC offline run | 100% applicable | PENDING (after external GO) | — |
| Unexplained failures / skips / flakes | 0 | 0 (failed attempts retained and explained) | W0_REPORT §4 |
| Open P0 / P1 / P2 — W0 controller and kit | 0 each | 0 / 0 / 0 | DEFECT_REGISTER |
| Open P2 — inherited application (alpha.2 baseline) | 0 at acceptance | **3 OPEN** (W0-D12..D14; outside the W0 pilot cases; owner disposition requested) | W0_REPORT §9 |
| Open non-cosmetic P3 | 0 | 0 | |
| External review | GO | pending | |
| Owner acceptance | explicit | pending | |

Final: controller candidate internally qualified, READY_FOR_EXTERNAL_REVIEW. W0 acceptance HOLD until external GO, the
owner's offline run and acceptance, and the owner's disposition of W0-D12..D14.
