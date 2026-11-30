# Release confidence scorecard — W0 closure (qa.ata.4)

Candidate: kit source `6023e47` (controller identical to `18656d4`); kit `fb7f9022…`; QA exe `350609a0…` (unchanged, build `cd0fbfe`);
contract ATA-CONTRACT-1.3. The qa.ata.3 scorecard is kept unchanged in `RELEASE_CONFIDENCE_SCORECARD.md`.
This is an evidence checklist, not a probability that there are no bugs. Exclusions never count as passes.

| Criterion | Required | Actual | Evidence |
|---|---|---|---|
| Mandatory directive items (4.1–4.4, 7 Delivery 1) | 100% | AUD-ATA3-01 fixed; D10 re-audited; Q01 / Q03 / Q04 and D01–D10 requalified; records reconciled | W0_REPORT.md |
| Numerical comparisons | 100% | 634 / 634 (631 PASS + 3 UNDERFLOW_CONSISTENT); 55 / 55 anchors; PF034C 30 / 30; R1 34 / 34 (inside the 634) | owner_dry, candg_c2 |
| Cross-version strict replay | identical on every supported reviewer | QA3 legacy and fresh 0.3.2 archives: identical cases on 3.11.1, 3.13.9 and the frozen controller (3.14 Linux too) | test_xver, suite_final1 |
| Negative controls | 100% | NC01–22 + XVER-00..07: 155 / 155 at 18656d4 and 156 / 156 at 6023e47, 0 skipped | suite_final1 |
| Inherited / impacted regression | 100% applicable | app source identical to cd0fbfe (1031 / 0 there); impacted tests 51 / 51; pandas-2 skipped IDs 136 / 136 executed | app_w0, w0c_pd22_v140a2 |
| GUI (A3) | 100% applicable | 8 / 8 GUI_PASS on the real display; 473 displayed PASS + 100 not displayed by design (traced) | owner_dry |
| Stress / recovery | 100% applicable | SR04 / SR02 ×3 / SR08 PASS on the frozen controller; 0 orphans | stress/f1 |
| Owner existing-PC offline run | 100% applicable | PENDING (after external intake) | — |
| Fable audits | design + final | FABLE-W0C-01 and -02 GO-with-fixes; all findings fixed or documented | closure/FABLE_AUDITS.md |
| Unexplained failures / skips / flakes | 0 | 0 (235 QA3 skips reconciled per ID; failed attempts retained and labelled) | closure/SKIP_RECONCILIATION_qa.ata.3.csv |
| Open P0 / P1 / P2 | 0 each | 0 / 0 / 0 | DEFECT_REGISTER |
| Open noncosmetic P3 | 0 | 0 | |
| External review | GO | pending | |
| Owner acceptance | explicit | pending | |

Final: READY_FOR_EXTERNAL_REVIEW, not GO. W0 stays HOLD for acceptance until R10 and R11.
