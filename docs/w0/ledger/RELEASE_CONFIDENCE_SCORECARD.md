# Release confidence scorecard — W0 (qa.ata.2, candidate 3b9d7b4, QA exe a8855205…)
Do not compute a probability of no bugs. This is an evidence-based gate checklist. Complete separately for W0, A, B, C, D, combined W1/W2, final W3 and W4 as applicable; all applicable entries required. Record exact numerator/denominator, case IDs, raw evidence and exclusions. Reconcile original frozen inventory; exclusions never count as passes.

Package / milestone / group scope:
Candidate SHA / source and distributable hashes / environment:
Approved test inventory / reference and oracle version:

| Criterion | Required | Actual | Evidence / exclusions / review |
|---|---|---|---|
| Mandatory requirements verified | 100% applicable | W0.01–W0.05 delivered; owner decisions Q01/Q03/Q04 open | W0_REPORT.md |
| Applicable numerical comparisons | 100% | 634 checks / run: 0 FAIL, 0 MISSING; 6 DECISION (Q01); ATA-008 R1 34/34 not adopted | frozen_gui_2 |
| Applicable negative controls | 100% | NC01–22 all executed, 115/115 adapter tests | W0.04_negative_controls.md |
| Applicable inherited/new regression | 100% | full suite 1009/0 (235 baseline skips); kit 173/173 | final1, qa2_kit |
| Applicable workflows/GUI | 100% | A3 8/8 frozen real display; A2 via inherited suite | W0.05_workflow_trace.md |
| Applicable fresh R replay | 100% | inherited export / replay tests in the full suite | final1 |
| Applicable stress/recovery | 100% | SR02 / SR04 / SR08 PASS (SR04 first attempt not exercised, rerun) | W0_stress_plan.md, stress register |
| Required offline/packaging/upgrade on existing owner PC | 100% applicable | owner run of the qa.ata.2 kit pending | — |
| Groups with required Fable audits | 100% | all groups and corrections audited (8 reports), final GO | audits |
| Corrections independently verified | 100% applicable | yes (R6–R8) | audits |
| Unexplained failures/skips/flakes | 0 | 0 | |
| Mandatory unverified configurations / blocked / pending review | 0 | ATA-002 REVIEW (Q01), ATA-008 BLOCKED (Q04): owner decisions | |
| Open known P0/P1/P2 (separate counts) | 0 each | 0 / 0 / 0 | DEFECT_REGISTER |
| Open noncosmetic or unapproved cosmetic P3 | 0 | 0 | |
| Cosmetic P3 approvals | All open cosmetic P3 explicitly approved | NOT_RUN | |
| Final consecutive qualification rounds Q1/Q2 | At least 2 on immutable candidate (W3 only) | NOT_RUN | |
| External review | GO for exact scope/candidate at package stop | pending | |
| Owner acceptance | Explicit exact candidate and next authority | publication requested; acceptance and W1 authorization pending | |

Planned / executed / PASS / FAIL / BLOCKED / REVIEW / NOT_RUN / justified N/A / approved cosmetic exceptions:
Unexpected warnings, flakes, repeated failures and corrective evidence:
Scope limitations (clean machine/VM OUT_OF_SCOPE per QA4-05; actual current owner PC details):
Known residual risks and supported configurations:
Fable final recommendation and exact SHA:
External independent recommendation:
Owner decision and date:
Final GO/HOLD (HOLD unless all required criteria and approvals met):
