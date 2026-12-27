# StatExplore v1.7.1 decisions

Source of the owner instructions: the consolidated v1.7.1 corrective handoff of 25 December 2026 (private copy outside the
repository). The lines below state its content; they are not a transcript. Approving a decision authorizes only the work it
names: implementation, verification and acceptance stay separate. Integrator dispositions (INT-171-*) are PROPOSED until
the owner ratifies them. `make_registers.py` reads the tables of this file (one row per id) into
`decision_register_v1.7.1.csv` and carries every v1.7.0 row unchanged (column `v171_note` appended; nothing is re-confirmed).

## Owner decisions (handoff of 25 December 2026)

| OWN-171-01 | **Focused corrective round approved:** AUD170-001, AUD170-002, the Stop and large-diagram items, the numerical coverage and the traceability items are to be corrected and verified on a v1.7.1 candidate. This replaces the earlier request to propose a round first. |
| OWN-171-02 | **No blanket ratification:** earlier deviations, severity changes and P3 deferrals are not ratified as a group. Each one stays as recorded until the owner decides it individually. |
| OWN-171-03 | **Private delivery, no publication:** no public tag, release (draft included) or change of Latest is authorized. The conditional release decision OWN-170-09 applied to the v1.7.0 build only. A release of v1.7.1 needs a separate owner authorization. |
| OWN-171-04 | **v1.7.0 is preserved and v1.8.0 is on hold:** the v1.7.0 build, tag, assets and records stay unchanged. Meta-analysis stays the next feature milestone and does not start before the corrective milestone is resolved. |
| OWN-171-05 | **Offline G4 stays deferred (OWN-170-10 continues):** recorded as OWNER_DEFERRED, never as a pass. |
| OWN-171-06 | **Excel and timing wait for the final candidate:** real Excel section 2.23 and matched timing stay PENDING until the final candidate is identified. The timing target and the optional block are confirmed with the owner before any run. No pass is transferred and no long owner run is repeated without need. |
| OWN-171-07 | **AUD163 corrections retained:** the AUD163-001 and AUD163-002 corrections are retained within their verified scope and their regressions are rerun. Overall acceptance stays open. |
| OWN-171-08 | **Unverifiable routes:** a route that cannot be verified gets a specific restriction proposed to the owner. No silent removal, unsupported claim or relaxed tolerance. |
| OWN-171-09 | **Reviews and exit:** a Fable review after each group, after corrections and at completion. Acceptance needs zero open P0 to P2 and no unapproved P3. |

## Owner decision during the round

| OWN-171-16 | **Known-issue notice for the published v1.7.0:** the owner approved on 25 December 2026 that a known-issue notice is added to the release notes of v1.7.0. It was added that day. The files and the tag of v1.7.0 are unchanged. Nothing else is approved by this: the notices that 1.7.1 shows on stored results belong to the proposed method OWN-171-14. |

## Owner decisions of 27 December 2026

Nine proposals were put to the owner one by one, each with what accepting it means. The owner accepted all nine as recommended and authorized the
publication. These are individual decisions; OWN-171-02 (no blanket ratification) stays. An accepted open deviation is still reported as an open deviation.

| OWN-171-10 | **NUM-1, robust indices of WLSMV models with several groups:** withhold the robust CFI, TLI, NNFI and RNI, with a stated reason, because the engine's null-model correction is not correct for more than one group. The scaled indices and the robust RMSEA stay. **Accepted by the owner on 2026-12-27 for v1.7.1:** the four values stay withheld. Computing them in the application would need its own qualification. |
| OWN-171-11 | **NUM-3, RMSEA confidence limits (open deviation):** some limits of ML and MLR fits miss the predeclared relative tolerance of 1e-6 (largest difference 3.4e-6) because of the engine's root search. The two tests stay strict expected failures in the category OPEN_DEVIATION: not a pass and not a skip. **Accepted by the owner on 2026-12-27 for v1.7.1:** the limits are accepted with the statement "agree with the independent reference to 4e-6 relative". |
| OWN-171-12 | **Deviations DEV-171-N1 to DEV-171-N4:** the four recorded deviations of the numerical references (`WS_NUM_NOTES.md`). **Accepted by the owner on 2026-12-27 for v1.7.1:** the four deviations are ratified as recorded. |
| OWN-171-13 | **Page size of very large diagrams:** a diagram with six factors and six items per factor is exported complete and unclipped, but on a poster-size page that cannot be read when it is reduced to a letter page. **Accepted by the owner on 2026-12-27 for v1.7.1:** the poster-size page is accepted. |
| OWN-171-14 | **Numerical method of ML and MLR fits, relative to DEV-170-01:** the statistical convention stays (observed information, Hessian). The optimizer scales every parameter, and some internal functions of the engine that assume variables of about unit scale are replaced while a model is fitted. Models with a predictor far from zero are fitted in the coordinates of a centered predictor; the data and the reported parameters stay the same. Every fit is checked, and a solution that fails the check is not interpretable. Results of 1.7.0 whose units may matter show a notice when they are opened. Ordinary data change by less than 1e-6. **Accepted by the owner on 2026-12-27 for v1.7.1:** the method is accepted, including the notices on stored results of 1.7.0. |
| OWN-171-15 | **Models with an identified gap in the data:** when an item or a pair of items was never observed in a group but the model is still identified, fit the model without a fit test and say so. **Accepted by the owner on 2026-12-27 for v1.7.1:** such models are fitted without a fit test, and the result says so. |
| OWN-171-17 | **Crowded path diagrams:** in 5 of 34 tested drawings a line still runs through a printed number that belongs to another path (`OWN-171-17_crowded_paths.png`; the five are described in `WS_STOP_NOTES.md`). Not in that count: an arc between two residuals also crosses the residual values of its own two ends (STOP-R4-1). All values stay readable, and the results table is not affected. The independent review recommended accepting this. **Accepted by the owner on 2026-12-27 for v1.7.1:** the crossings are accepted. |
| OWN-171-18 | **NUM-7, a limit on a loading in two groups with full-information ML (open deviation):** 5 of 42 estimates miss the predeclared tolerance of 1e-6 (largest difference 2.6e-6). These solutions lie on the limit and are shown as not interpretable. The two tests stay strict expected failures in the category OPEN_DEVIATION: not a pass and not a skip. **Accepted by the owner on 2026-12-27 for v1.7.1:** the estimates are accepted with the statement "agree with the reference to about 3e-6". |
| OWN-171-19 | **Four known limits of CFA / SEM fits:** (1) PRE-R4-1: with equal loadings and intercepts across groups, a correct result is withheld when a factor depends on a predictor whose mean is about 1,300 standard deviations or more from zero. (2) PRE-R4-2: a nested comparison is refused when the standard deviations of the variables differ by a factor of roughly 100,000 to 1,000,000. (3) PRE-R4-3: a limit on a parameter together with an equality between very different units is less accurate (3e-4 standard errors at a ratio of 1,000,000) and is reported as failed at larger ratios. (4) PRE-R3-5: a constraint such as `l2 == 0.8` is reported as not interpretable, as in v1.7.0; `0.8*a2` works. No wrong result shown as interpretable was found in these cases, apart from the reduced accuracy in (3). **Accepted by the owner on 2026-12-27 for v1.7.1:** the four limits are accepted as documented limits. Their correction is planned for the next release. |
| OWN-171-20 | **Publication of v1.7.1 authorized, with a condition:** v1.7.1 may be published once the independent completion review is clean. This is the separate authorization that OWN-171-03 asks for. The release says that three checks are not yet done: the real Excel checklist (section 2.23), the matched timing comparison and the owner's own offline test (G4). None of them is reported as a pass. The decision covers the build that this completion review examines. |
| OWN-171-21 | **CR-1, chi-square of two groups whose predictor means are very far apart:** a factor depends on a predictor, the regressions are equal in both groups, and the group means of the predictor are about 900 standard deviations or more apart. The chi-square can then be slightly too high; the largest measured error is 0.0005 (0.0035 % relative), against a predeclared tolerance of 1e-6. Estimates and standard errors are right, and the result does not say that the chi-square is off. The cause is not known yet. Found by the completion review and put to the owner separately, after the nine decisions above. **Accepted by the owner on 2026-12-27 for v1.7.1:** it is a documented limit; finding the cause and correcting it is planned for the next release. |

## Proposed to the owner (PROPOSED / PENDING_OWNER: nothing in this table is approved)

No proposal is open. OWN-171-21 was decided on 27 December 2026 (table above).

## Integrator dispositions (pending owner ratification)

| INT-171-01 | **Kit case X171:** SX-ACC-1.7.1-1 is the unchanged SX-ACC-1.7.0-1 contract (532 checks, 12 measurements) and one corrective case X171 with 19 checks: AUD170-001 and AUD170-002 (7), Stop in every phase (8) and the six-factor diagram with its exports (4), the last two in a real main window. The numerical items are covered by the source suite and Q2. |
| INT-171-02 | **ATA adapter 0.12.1:** a patch version of the testing adapter is needed because adapter 0.12.0 refuses a build that reports 1.7.1. The contract ATA-CONTRACT-1.11.0, every scorer, the controller digest and the runtime rule are unchanged by this. One stand-in for `AppState.run_r` in `worker/gui_worker.py` (= `ata_gui.py`) now accepts its keyword options; no request, expected value or scoring changes. |
| INT-171-03 | **Runner F171:** the F170 runner one version further. The assembly adds no folder level, so the Q1 runner root limit stays 6 characters. |
| INT-171-04 | **Optional timing block not run by default:** the independent review recommends skipping the historical v1.6.3 block unless it is needed. The inputs can still be put in the owner bundle if the owner asks for them (PERF171-C2). |
| INT-171-05 | **Approach to R164-05:** the finding is answered with a classification and new evidence, and closes only after the group review. The recorded red run stays as it is; the 14 checks are classified and their behaviour is measured on the old code (`R164_05.md`). |

## Open owner questions (not decisions)

| PERF171-C1 | **Timing target, to be confirmed by the owner:** is the final v1.7.1 portable (hash filled at the freeze) the target of the four-version comparison? |
| PERF171-C2 | **Optional block, to be confirmed by the owner:** run the historical v1.6.3 block (separate, never part of G4) or not? Proposed: not run. |

The owner questions and proposed dispositions of v1.7.0 (OWN-164-01, OWN-164-02, OQ170-01, OQ170-02, OWN-FX2-01, INT-170-01 to
INT-170-12, OWN-TIME-01 to OWN-TIME-03) stay open. They are in the carried part of the register. The decisions of 27 December 2026 do not cover
them, nor PERF171-C1, PERF171-C2 and INT-171-01 to INT-171-05.
