# StatExplore v1.6.2 — decisions

Source of the owner instructions: the owner's corrective request and directive of 2026-12-19 for v1.6.2 (private
developer handoff, `StatExplore_v1.6.2_Corrective_Directive.md` and the accompanying developer message), as relayed to
the workstreams by the integrator (the common brief of the v1.6.2 workstreams). The owner's own wording is not stored in
the repository; the lines below are the relayed content, not a transcript. Developer / integrator proposals (INT-162-*)
are recorded as PROPOSED until the owner ratifies them. `docs/v1.6.2/make_registers.py` reads the tables of this file
(one row per id) into `decision_register_v1.6.2.csv`; every v1.6.1 decision (and, through it, every v1.6.0 decision) is
carried from `docs/v1.6.1/decision_register_v1.6.1.csv` with its status unchanged (v1.6.2 re-confirms nothing by
itself).

## Owner instructions (2026-12-19)

| OWN-162-01 | **Private frozen candidate:** v1.6.2 is a private corrective candidate built from the published v1.6.1 (build e23cff2); one frozen candidate is returned privately with its evidence for independent review before any owner testing; changed bytes are re-frozen and the applicable checks repeated. |
| OWN-162-02 | **No publication without approval:** no publication, tag or GitHub release of v1.6.2, no waiver of a requirement and no move to v1.7 without the owner's explicit approval; only the owner grants final acceptance and publication approval. |
| OWN-162-03 | **Preserve:** existing bytes, test identifiers, scientific tolerances, calibrated refusals, approved deferrals and every standing obligation are preserved; historical fixtures and evidence stay append-only; earlier passes cannot qualify changed bytes. |
| OWN-162-04 | **No feature expansion:** feature development stays out of this patch; the scope is AUD161-001, the five wide-to-long probes, G5-04 and the qualification reconciliation of the directive. |
| OWN-162-05 | **Acceptance criterion:** zero unresolved P0–P2 and no unapproved P3 at acceptance; pending or blocked work is marked accurately. |
| OWN-162-06 | **Mandatory regression and stress testing:** large inputs, repeated use, memory, cancellation and recovery, with raw outcomes and limitations recorded. |
| OWN-162-07 | **Owner-attended checks:** the offline firewall-block test (with a positive control, scoped temporary rules, cleanup and restoration proof; the general firewall stays enabled) and the matched performance stay pending until the owner performs them on the final Windows portable (G4 PENDING_OWNER, never PASS before). |

## Developer / integrator proposals (pending owner ratification)

| INT-162-01 | **Severity of AUD161-001:** P2 as proposed by the independent audit of v1.6.1 (a blank Excel date became a second visit under the default numeric coding: one false repeated-measures eligibility and a gap near 9.22 × 10^18); no fitted-model error was established. |
| INT-162-02 | **Refusal id:** dates and durations under numeric or occasion-index time coding are refused with the existing typed id `d03.reshape.invalid_spec` (detail names the column and dtype and points to Date / time coding with explicit units and an origin); no new refusal id, no new roster route and no new capability-register row. |
| INT-162-03 | **Wide-to-long declared coding made binding:** a declared `time_coding` is validated (the declared time values are encoded under it) before a dataset is returned — the five audit probes W2L-01..05 are refused with `d03.reshape.invalid_spec` / `d03.time.equidistant_substitution`; the stored time values stay as declared and the coding stays recorded in the provenance; an uncoded spec (the GUI default) keeps uncoded labels. Severity of W2L-01..05 proposed P3 (API observations only, no GUI failure demonstrated); fixed. |
| INT-162-04 | **G5-04 fixed, not deferred:** the inspector's irregular-gap count uses the shared occasion-index spacing tolerance `equally_spaced` (atol 1e-12 × max(1, first gap), rtol 0); [0, 0.1, 0.2, 0.3] regular, [0, 0.1, 0.2, 0.4] irregular; raw gaps still reported; the v1.6.1 disclosure is withdrawn. |
| INT-162-05 | **Behaviour change (disclosed):** a complete date column under the default numeric coding was accepted by v1.6.1 (long → wide ordered by storage ticks; the inspector reported gaps in ticks) and is now refused with the pointer to Date / time coding; under Date / time coding numbers and durations are refused (not dates), time-zone aware dates need an aware origin (the raw TypeError is replaced by the typed refusal). |
| INT-162-06 | **Acceptance kit SX-ACC-1.6.2-1** = SX-ACC-1.6.1-1 unchanged (495 checks, 12 measurements; identity digest of the e23cff2 tables reproduced) + corrective case X162 (7 checks, no measurement, no fixture, no R), with three red controls; inherited count / version tests updated by the successor rule only (`docs/v1.6.2/WS_KIT_NOTES.md`). |
| INT-162-07 | **ATA:** adapter patch bump 0.11.1 → 0.11.2 only because the candidate reports 1.6.2; ATA-CONTRACT-1.10.0 byte-identical; runtime rule CANDIDATE_INVENTORY_1.6.0 unchanged (worker.R and the R lock files byte-identical since e23cff2); the three v1.6.1 archives (adapter 0.11.1) replay with --legacy (`docs/v1.6.2/WS_ATA_NOTES.md`). |
| INT-162-08 | **Qualification runner FQ162** (1.0.0-F162.0) = the F161 runner with the v1.6.2 rules (candidate 1.6.2, SX-ACC-1.6.2-1, ATA 0.11.2, v162 test stages); performance protocol revision **PERF162-REV-1**: the PERF-REV-1 / PERF-REV-2 four-version comparison with the v1.6.2 candidate in place of v1.6.1 against the official v1.4.0 / v1.5.0 / v1.5.1 baselines, thresholds unchanged, plus an optional, separately reported v1.6.1 baseline block (workstream FQ162; candidate substitutions listed for owner confirmation). |
| INT-162-09 | **FREEZE162-01 (P4, test hygiene):** `tests/test_v161_pf0191.py` was added after the v1.6.1 build without a runner stage, so the inherited stage-rule test reports it as unassigned; the FQ162 runner assigns it a stage; no product impact. |
| INT-162-10 | **Longitudinal pre-flight AR(1) gap note (OBS162-01, P4 observation):** `analysis/longitudinal_preflight.py` computes its advisory gap note with `pd.to_numeric` on the time column; the GUI time selector excludes date columns, so the exposure is theoretical (API only, no fitted-model effect) and the code is left unchanged in this corrective scope. |
