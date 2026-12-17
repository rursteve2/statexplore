# StatExplore v1.6.1 — decisions

Source of the owner answers: the owner's chat answers of 2026-12-17 as relayed to the workstreams by the integrator
(`tasks/todo.md` "v1.6.1 corrective — plan"; the common brief of the v1.6.1 workstreams). The owner's own wording is not
stored in the repository; the lines below are the relayed content, not a transcript. Integrator / developer proposals
(INT-161-*) are recorded as PROPOSED until the owner ratifies them. `docs/v1.6.1/make_registers.py` reads the tables of
this file (one row per id) into `decision_register_v1.6.1.csv`; the v1.6.0 decisions are carried from
`docs/v1.6.0/decision_register_v1.6.0.csv`.

## Owner decisions (2026-12-17)

| OWN-161-01 | **Permanent Fixtures, practical fill:** PF v0.19.0 is filled practically (shared verifier, native reruns, PF121 / PF128 campaign folders built from the existing generators with native references; PF130 = the v1.6.1 candidate's gate evidence), historical fixtures append-only; workstream pf. |
| OWN-161-02 | **Re-confirmation:** the owner re-confirmed OWN-160-01 … OWN-160-25 (including OWN-160-23 and OWN-160-25) as decided for v1.6.0. Integrator decisions INT-160-01 / INT-160-02 were not part of the re-confirmation. |
| OWN-161-03 | **Severity:** AUD160-001, AUD160-002 and AUD160-003 are P2 (owner-ratified). |
| OWN-161-04 | **Conflicting duplicate visits:** a duplicate (person, time) cell with conflicting observed values counts once toward distinct-visit eligibility and is reported separately (never resolved silently). |

## Integrator / developer proposals (pending owner ratification)

| INT-161-01 | **ATA:** adapter patch bump 0.11.0 -> 0.11.1 (as 0.10.0 -> 0.10.1 for v1.5.1) only because the candidate reports 1.6.1 (`CANDIDATE_APP_VERSION`); ATA-CONTRACT-1.10.0 unchanged (every contract file, row, tolerance and case map byte-identical; 51 planned cases, 2 refusal cases, 32 A3 routes, 55 anchors); runtime rule CANDIDATE_INVENTORY_1.6.0 unchanged (worker.R and r/packages.lock.json byte-identical since 3b4309b); the three v1.6.0 archives (adapter 0.11.0) replay with --legacy. |
| INT-161-02 | **Acceptance kit SX-ACC-1.6.1-1** = SX-ACC-1.6.0-1 unchanged (483 checks, 12 measurements; every id, threshold, pin and fixture; identity digest 4fa01f9a… of the 3b4309b tables reproduced) + corrective case X161 (12 checks, no measurement, no fixture, no R) exercising AUD160-001 / -002 / -003 and R1-F1..F3 on the frozen build; inherited count tests updated by the successor rule (each inherited assertion keeps its subset; the successor case is excluded and named). |
| INT-161-03 | **Review R1 dispositions:** R1-F1 (pre-existing since v1.6.0, inside the AUD160-003 scope) P2, fixed in 5796482 with regression tests and kit check X161.visit.text_ordered; R1-F2 / R1-F3 P3, fixed in 5796482; R1-F4 / R1-F5 / R1-F6 P4: fixed where code changed (refusal detail, "filter / holdout" wording, key-kind comment, duplicate-cell loop) and disclosed otherwise (missing-visits meaning and the clean-data inspector slowdown in the release notes; oracle coverage extended by kit X161). |
| INT-161-04 | **Traceability v1.6.1:** the 703 released rows are carried unchanged except where a candidate test from the trace investigation genuinely covers the route (X02.audit24_replay, X02.rootcause37_replay, X03.privacy_derivative, X03.records_reconcile and the decision-named I04 / F03 / P02 / I03 / R01 tests), marked in `v161_change`; X02.backlog_p4 stays without evidence (NOT FOUND); five new D03 rows map the AUD160 / R1 regression tests and kit X161. Mapping is not acceptance. |
| INT-161-05 | **Qualification runner FQ161** (1.0.0-F161.0) = the F160 runner with every F160 fix (defects 1-10) + the v1.6.1 rules (candidate 1.6.1, SX-ACC-1.6.1-1, ATA 0.11.1, v161 test stages, PF v0.19.0 pins as placeholders until the pf workstream merges); performance protocol revision PERF161-REV-1: the PERF-REV-1 / PERF-REV-2 four-version comparison with the v1.6.1 candidate in place of v1.6.0 against the official v1.4.0 / v1.5.0 / v1.5.1 baselines, plus an optional, separately reported v1.6.0 baseline block. |
| INT-161-06 | **Release mode and G4 (as instructed by the integrator for the owner; the corrective directive's gate rule):** v1.6.1 is a frozen PRIVATE candidate; no publication, push, tag or GitHub release by the workstreams (the integrator prepares a DRAFT after the owner-facing review). The owner personally runs the offline firewall test and the four-version matched performance from the developer's exact instructions; nothing in G4 is marked PASS before that (status PENDING_OWNER, not DEFERRED). Gates are completed on the corrected frozen candidate; v1.6.0 baseline results only if the owner wants them, reported separately; no pass is transferred across builds. |
