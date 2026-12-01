# StatExplore — Formal W0 Acceptance and W1 Authorization

**Status:** Owner approved  
**Governing specification:** v1.4.0 Gated Master Developer Handoff, Revision 4, and subsequent owner-approved development directives  
**Accepted adapter:** v0.3.3, delivered in QA-ATA.5  
**Next delivery:** v1.4.0-alpha.3 (Milestones A+B)

## 1. Formal owner acceptance

The owner formally accepts Application Testing Adapter v0.3.3 delivered in QA-ATA.5 within the verified scope and closes W0 within that scope. The owner approves transferring W0-D12, W0-D13 and W0-D14 to mandatory Alpha.3 corrective work, without waiving these defects. Preserve all outstanding workflow, performance and applicable release qualification requirements. The owner authorizes integration of the accepted adapter into Alpha.3 and completion of Milestones A+B under Revision 4 and the approved development policies. All three P2 defects must be corrected and independently verified before Alpha.3 acceptance.

Preserve the formally accepted v1.4.0-alpha.2 corrective baseline and immutable historical evidence. This acceptance applies to the adapter within its qualified scope; it is not general acceptance of the QA application or its outstanding application defects.

## 2. Acceptance evidence

The independent audit and owner-confirmed offline Windows qualification reported:

- 8/8 statistical pilots and 8/8 GUI pilots passed.
- Unsupported-analysis refusal passed (ATA-R01).
- 55/55 original statistical reference anchors passed, including the 30 original PF034C comparisons.
- 634/634 statistical contract checks passed under the documented conventions, including three consistent numerical underflows and 104 native-convention checks.
- 39/39 independent mathematical comparisons passed.
- 238/238 owner evidence file checksums passed.
- Strict evidence replay was consistent using adapter v0.3.3 and ATA-CONTRACT-1.3.
- Offline execution on the owner's existing Windows computer passed.
- Of 573 GUI display observations, 473 passed and 100 were not displayed by design; the latter are not rendered-cell passes.

Owner evidence files:

- `ATA_Pilot_20261130_231943_ede208ad.zip`
- `ATA_Pilot_20261130_231943_ede208ad.zip.review.txt`
- `launcher_20261130_231907.log`

Retain these privately because the original evidence contains local machine information. Independent review replayed returned evidence and performed mathematical comparisons; it did not constitute a second fresh native R or Windows execution.

## 3. Mandatory transferred defects

| ID | Required correction | Status |
|---|---|---|
| W0-D12 | Single-column dataset import and missing-value row preservation | Open P2; blocks Alpha.3 acceptance |
| W0-D13 | Reject invalid nonfinite t-test parameters before statistical execution | Open P2; blocks Alpha.3 acceptance |
| W0-D14 | Numerical accuracy of extreme-effect Cohen's d and Hedges' g confidence intervals | Open P2; blocks Alpha.3 acceptance |

All three require root-cause correction, permanent regression tests, independent numerical or functional verification, and corrective re-audits. Reproduce each failure on the faulty implementation where feasible, then demonstrate correction and affected regression coverage. Preserve original defect identifiers and traceability. Do not waive, downgrade, or silently reclassify these defects as limitations.

## 4. Authorization to proceed with W1

Integrate the accepted Application Testing Adapter into the provisional Alpha.3 development branch and complete Milestones A+B. Follow the Revision 4 master handoff, approved statistical specifications, parallel development directive, and subsequent owner-approved development policies. The prior restriction against integrating the provisional W1 branch before scoped W0 acceptance is now satisfied. Revalidate provisional A+B work against the accepted adapter following integration.

Complete all ten W1 groups as specified in the governing runbooks:

| Task | Scope |
|---|---|
| W1.01 | Shared statistical architecture and capability registry |
| W1.02 | Existing statistical methods and enhancements |
| W1.03 | Categorical, nonparametric, equivalence and noninferiority tests |
| W1.04 | Robust standard errors and bootstrap inference |
| W1.05 | Poisson, NB2, quasi-Poisson and Gamma regression |
| W1.06 | Standardized effect-size library |
| W1.07 | Research Design and assumption assessment |
| W1.08 | Comparisons, missingness, teaching, reproducible R code and integrated plots |
| W1.09 | Persistence, recovery and interface improvements |
| W1.10 | Combined A+B qualification |

The approved statistical scope is unchanged. Preserve all 40 approved implementation decisions, 28 Permanent Development Standards, inherited requirements, statistical references and acceptance gates. Do not begin C+D without explicit subsequent authorization following Alpha.3 acceptance.

## 5. Quality assurance and qualification

- Continue model-agnostic development: the developer selects AI models, while implementation and independent auditing remain separate responsibilities.
- Conduct continuous testing, adversarial auditing and correction rounds throughout every implementation group. Independently re-audit corrections and each milestone; do not impose an arbitrary maximum number of correction rounds.
- Apply targeted and impact-based regression testing during implementation, followed by cumulative applicable automated regression at milestone and work-package completion. Independently audit the test-impact assessment.
- Expand the Application Testing Adapter to cover newly implemented statistical methods and applicable workflows. Verify actual application outputs, analyzed samples, statistical configurations and generated R reproduction against independent references.
- Preserve accepted reference values and tolerances. Do not weaken assertions, suppress material warnings, conceal failures or count unexecuted checks as passes.
- Require zero unresolved P0–P2 defects at acceptance. Any genuinely cosmetic P3 exception requires explicit owner approval.
- Preserve outstanding workflow, performance, reliability and applicable release qualification requirements, including expanded A2 workflow coverage, comprehensive A4 performance qualification and physical display scaling where applicable. Scoped W0 acceptance does not establish these capabilities.
- Preserve mandatory stress and recovery testing. Windows installation and upgrade qualification is limited to the owner's existing computer under the approved QA policy; do not claim clean-machine compatibility.
- Consolidate corrections and complete internal qualification before delivering Alpha.3 for external review. Report progress at designated acceptance checkpoints rather than after each implementation group. Escalate material blockers when necessary.
- Minimize unnecessary owner testing through automated verification and consolidated Windows testing. Do not repeat unchanged owner tests without a justified dependency or candidate change.
- Internal qualification is not external acceptance. External independent verification and explicit owner approval remain mandatory.

## 6. Next expected delivery

Deliver a complete, internally qualified Alpha.3 candidate containing both Milestones A and B, together with:

1. Updated application source and portable build.
2. Expanded Application Testing Adapter and self-contained Windows testing launcher.
3. Independent statistical verification evidence, including actual R execution and generated-code reproduction.
4. Cumulative automated regression results with exact test inventories, failures, skips and applicable denominators.
5. D12–D14 correction and permanent regression evidence.
6. Independent internal audit findings, corrections and corrective re-audit results.
7. Requirements traceability, implementation progress and release confidence scorecard.
8. Applicable performance, stress, cancellation and reliability evidence.
9. Exact artifact checksums, source-to-build identity and provenance.
10. Completed W1 qualification and stop report, identifying any remaining limitations or blockers.

Provide raw evidence sufficient for independent replay and review. Do not submit a candidate as internally qualified if material defects or unverified mandatory requirements remain.

## 7. Stop condition and roadmap

W0 is accepted within scope. W1 is fully authorized. The next planned major delivery is Alpha.3 (A+B).

Stop at the W1 external verification and owner acceptance checkpoint. Do not advance to Alpha.4 (C+D) until explicitly authorized. The subsequent beta/conditional release candidate and stable v1.4.0 qualification remain governed by Revision 4, including the two consecutive complementary final qualification rounds on the same immutable release candidate.

The objective remains maximum verified correctness, high release confidence, continuous testing and minimal unnecessary owner testing. Consolidate deliveries, not testing.
