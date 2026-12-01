# Release confidence scorecard — W0 (qa.ata.3, candidate cd0fbfe, QA exe 350609a0…, kit controller 5f77a74)

The qa.ata.2 scorecard is in git history (commit 211072c).
Do not compute a probability of no bugs. This is an evidence-based gate checklist. Complete separately for W0, A, B, C, D, combined W1/W2, final W3 and W4 as applicable; all applicable entries required. Record exact numerator/denominator, case IDs, raw evidence and exclusions. Reconcile original frozen inventory; exclusions never count as passes.

Package / milestone / group scope:
Candidate SHA / source and distributable hashes / environment:
Approved test inventory / reference and oracle version:

| Criterion | Required | Actual | Evidence / exclusions / review |
|---|---|---|---|
| Mandatory requirements verified | 100% applicable | W0.01–W0.05 delivered; owner decisions Q01 / Q03 / Q04 implemented | W0_REPORT.md |
| Applicable numerical comparisons | 100% | 634 checks / run: 634 pass (3 underflow-consistent), 0 FAIL / MISSING / DECISION; PF034C original 30 / 30 | qa3_frz |
| Applicable negative controls | 100% | NC01–22 all executed, 124 / 124 adapter tests (incl. W0-D10) | W0.04_negative_controls.md |
| Applicable inherited/new regression | 100% | full suite 1031 / 0 (235 baseline skips); kit 173 / 173 | cd0fbfe suite, qa3_kit_cd0fbfe |
| Applicable workflows/GUI | 100% | A3 8/8 frozen real display; A2 via inherited suite | W0.05_workflow_trace.md |
| Applicable fresh R replay | 100% | inherited export / replay tests in the full suite | final1 |
| Applicable stress/recovery | 100% | SR02 / SR04 / SR08 PASS; first SR04 found W0-D10 (fixed, rerun PASS) | W0_stress_plan.md, stress register |
| Required offline/packaging/upgrade on existing owner PC | 100% applicable | owner run of the qa.ata.3 kit pending; developer dry run of the released kit PASS | — |
| Groups with required Fable audits | 100% | all groups audited; decisions audited (DECISIONS, R2, R3) GO; minor revisions (W0-D10, packaging) not re-reviewed per owner instruction 2026-11-30 | audits |
| Corrections independently verified | 100% applicable | yes (R6–R8, decisions R2 / R3); W0-D10 by red / green tests and reruns | audits |
| Unexplained failures/skips/flakes | 0 | 0 | |
| Mandatory unverified configurations / blocked / pending review | 0 | 0 | |
| Open known P0/P1/P2 (separate counts) | 0 each | 0 / 0 / 0 | DEFECT_REGISTER |
| Open noncosmetic or unapproved cosmetic P3 | 0 | 0 | |
| Cosmetic P3 approvals | All open cosmetic P3 explicitly approved | NOT_RUN | |
| Final consecutive qualification rounds Q1/Q2 | At least 2 on immutable candidate (W3 only) | NOT_RUN | |
| External review | GO for exact scope/candidate at package stop | pending | |
| Owner acceptance | Explicit exact candidate and next authority | publication authorized without a stop; acceptance and W1 authorization pending | |

Planned / executed / PASS / FAIL / BLOCKED / REVIEW / NOT_RUN / justified N/A / approved cosmetic exceptions:
Unexpected warnings, flakes, repeated failures and corrective evidence:
Scope limitations (clean machine/VM OUT_OF_SCOPE per QA4-05; actual current owner PC details):
Known residual risks and supported configurations:
Fable final recommendation and exact SHA:
External independent recommendation:
Owner decision and date:
Final GO/HOLD (HOLD unless all required criteria and approvals met):
