# StatExplore v1.8.0 decisions

## Owner decisions of 27 December 2026

| Id | Decision |
|---|---|
| OWN-180-01 | **Timing target (answers PERF171-C1):** the published v1.7.1 portable, build `ce067660949b6f176dba1c6e7307e3dbba4a9e8f`, SHA-256 `bd150adcc73e69fc8eb80e1be84d55662b2b9d33d8ccc2848816ce1af4df683c`. |
| OWN-180-02 | **Optional block (answers PERF171-C2):** the historical v1.6.3 timing is not run. The baselines v1.4.0, v1.5.0 and v1.5.1 stay required. |
| OWN-180-03 | **Minor corrections:** the remaining minor corrections, including AUD171-001 and CR-1, go into v1.8.0, provided that no additional significant defect emerges. A significant new finding goes to the owner at once. |
| OWN-180-04 | **Planning only:** the v1.8.0 specification and estimates may be prepared alongside the v1.7.1 checks. The implementation stays on hold (OWN-171-04). No program change, tag or publication is part of this. |
| OWN-180-05 | **Design approved (D1 to D8 of the approved handoff, ZIP SHA-256 `7aa71a471af40f570de50e610f4fa2d753e07683150f81bd5a9c964fcb336d44`):** D1 one independent estimate per study; D2 RR, OR, RD, MD, Hedges g and generic estimates; D3 the user chooses the model, REML with modified Knapp-Hartung suggested; D4 no automatic correction for sparse data, Mantel-Haenszel for RR and OR; D5 subgroups, one moderator, leave-one-out, restricted small-study checks; D6 guided and advanced workflow with plots and reproducible exports; D7 pinned offline metafor with separate reference calculations; D8 platform checks and v1.7.1 follow-ups as separate work packages in v1.8.0. |

The handoff replaces the first draft specification, including its choices C1 to C12. These decisions do not accept v1.7.1 as a whole, do not authorize implementation or publication, and do not ratify INT-171-01 to INT-171-05 or older carried items.

## Open

T1 to T5 in [SPEC_v1.8.0.md](SPEC_v1.8.0.md), section 6; the authorization to implement; resolution of the v1.7.1 milestone; clean-computer coverage
(not available today; until decided, recorded as unresolved scope and never as a pass).
