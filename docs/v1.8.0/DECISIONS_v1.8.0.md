# StatExplore v1.8.0 decisions

## Owner decisions of 27 December 2026

| Id | Decision |
|---|---|
| OWN-180-01 | **Timing target (answers PERF171-C1):** the published v1.7.1 portable, build `ce067660949b6f176dba1c6e7307e3dbba4a9e8f`, SHA-256 `bd150adcc73e69fc8eb80e1be84d55662b2b9d33d8ccc2848816ce1af4df683c`. |
| OWN-180-02 | **Optional block (answers PERF171-C2):** the historical v1.6.3 timing is not run. The baselines v1.4.0, v1.5.0 and v1.5.1 stay required. |
| OWN-180-03 | **Minor corrections:** the remaining minor corrections, including AUD171-001 and CR-1, go into v1.8.0, provided that no additional significant defect emerges. A significant new finding goes to the owner at once. |
| OWN-180-04 | **Planning only:** the v1.8.0 specification and estimates may be prepared alongside the v1.7.1 checks. The implementation stays on hold (OWN-171-04). No program change, tag or publication is part of this. |
| OWN-180-05 | **Design approved (D1 to D8 of the approved handoff, ZIP SHA-256 `7aa71a471af40f570de50e610f4fa2d753e07683150f81bd5a9c964fcb336d44`):** D1 one independent estimate per study; D2 RR, OR, RD, MD, Hedges g and generic estimates; D3 the user chooses the model, REML with modified Knapp-Hartung suggested; D4 no automatic correction for sparse data, Mantel-Haenszel for RR and OR; D5 subgroups, one moderator, leave-one-out, restricted small-study checks; D6 guided and advanced workflow with plots and reproducible exports; D7 pinned offline metafor with separate reference calculations; D8 platform checks and v1.7.1 follow-ups as separate work packages in v1.8.0. |
| OWN-180-06 | **T1, Mantel-Haenszel risk ratio:** a study in which every patient of both arms has the event is left out and named with the reason; the result with it is shown as a labelled comparison. |
| OWN-180-07 | **T2, size limit:** models are fitted for up to 1,000 studies; above that the fit is refused with the reason. Import, check, table and plots work up to 10,000. Leave-one-out asks for confirmation above 100 studies. This is the explicit approval to narrow check MA-035. |
| OWN-180-08 | **T3, zero sampling variance** (risk difference, inverse-variance risk ratio): pause, then exclude such studies after the user confirms, with a note on how this can move the pooled result. For all against none, the labelled 0.5 sensitivity stays available. |
| OWN-180-09 | **T4, subgroup test:** offered only with random effects. With a common effect: subgroup estimates, no test. |
| OWN-180-10 | **T5, off-center confidence interval:** accepted only if rounding of the entered digits can explain it, and the difference is shown; otherwise refused. |
| OWN-180-11 | **Implementation authorized:** work packages A to H may be built now. This releases the hold of OWN-171-04 and OWN-180-04. The v1.7.1 owner checks (real Excel, timing) stay open and run separately on the frozen v1.7.1; they no longer have to be finished before the start. |

T1 to T5 are the choices of [SPEC_v1.8.0.md](SPEC_v1.8.0.md), section 6. The owner accepted all five recommendations.

The handoff replaces the first draft specification, including its choices C1 to C12. These decisions do not accept v1.7.1 as a whole and do not ratify INT-171-01 to INT-171-05 or older carried items.

## Choices made during the work, to be confirmed by the owner

| Id | Choice |
|---|---|
| INT-180-01 | Stored results with the CR-1 chi-square show a notice with the right value; the record stays unchanged. |
| INT-180-02 | FIX180-1 is a new defect of 1.7.x, found in this work. Correct results were withheld; shown results were at most 0.0004 standard errors off in the tests. It is corrected here and described in the release notes. No separate 1.7.2 and no notice for the published 1.7.1. |
| INT-180-03 | Under a dark Windows 11 theme the program asks for light colors. In the R Console the Tab key leaves the editor. |
| INT-180-04 | Export for a publication: study names, moderator, question and reasons are selected at first; identifiers and notes are not. Without consent to export the entered numbers no R code file is written. |
| INT-180-05 | Studies without events in both arms are listed with a note for risk and odds ratios, without a separate confirmation. A changed moderator makes the whole result out of date. |
| INT-180-06 | When the engine warns about a second peak of the likelihood, the result is withheld, also when its value is right. |
| INT-180-07 | The installer stays private. Timing and the offline test of 1.8.0 are not authorized and stay open. |
| INT-180-08 | The names in the question always mean the analysed arms, so the direction labels of a plot change sides only when the question itself is turned around (differs from row 10 of the predeclared rule for MA-027). |
| INT-180-09 | Qualification round Q1: one skipped test, declared before the run, was missing in the list of accepted review stages. The list was supplemented after Q1 by exactly this one entry; the first verdict is kept. The skipped test passed in the build tree of the frozen commit. |

## Open

Resolution of the v1.7.1 milestone; clean-computer coverage
(not available today; until decided, recorded as unresolved scope and never as a pass).
