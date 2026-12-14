# StatExplore v1.5.1 — Final release acceptance checklist (corrective candidate)
Prepared 2026-12-14 | Target: corrective candidate, GitHub DRAFT release only (OWN-151-04) | **HOLD — candidate
returned for owner review; qualification of the exact frozen candidate has not run.**

This is a working checklist, not a certification. Binding sources: the corrective handoff (`READ_FIRST.md`,
`Outstanding_Verification_and_Acceptance.md`), the original v1.5 requirements and the owner decisions
(`decision_register_v1.5.1.csv`). The qualification is operated by an AI operator agent and reviewed by a separate
fresh-context AI review agent, both working for the developer: this is not independent human certification. The owner
does not sign it; an unticked box is not done; `@@PENDING:<name>` marks a value that does not exist yet.

## A. Intake and exact identity
- [ ] Exact v1.5.0 tag and assets preserved; corrective branch `dev/v151`; build commit `86f4f34`, src digest `3070a76f…` (368 files). — build commit and digest recorded; frozen build @@PENDING:build
- [ ] Candidate assets bound to the build: portable @@PENDING:portable_sha256, source @@PENDING:source_zip_sha256, kit @@PENDING:acceptance_kit_sha256, ATA kit @@PENDING:ata_kit_sha256, runner binding @@PENDING:runner_binding_sha256, roster @@PENDING:test_roster_sha256
- [x] Every audit probe reproduced on the released source 241076d; reproduction, reachability, original impact, actual severity and root cause recorded per finding (`defect_register_v1.5.1.csv`).
- [x] No root cause counted twice; known limitations and carried items kept apart (`tests/test_v151_docs.py`).

## B. Gates G0–G6
| Gate | Required exit | Status |
|---|---|---|
| G0 | exact freeze / provenance | NOT_RUN — @@PENDING:build |
| G1 | independent references; red / green fixtures | NOT_RUN — developer-side red / green done; @@PENDING:full_suite, @@PENDING:kit_frozen, @@PENDING:q1 |
| G2 | integration, typed results, privacy, UI, consent | NOT_RUN — @@PENDING:q2, @@PENDING:real_display |
| G3 | regression, history, migration, Q1 / Q2 dispositions | NOT_RUN — @@PENDING:ata_configured, @@PENDING:ata_pilot |
| G4 | performance, resource / cancel, offline | performance and offline DEFERRED_OWNER_APPROVED (OWN-151-01, OWN-151-02), never PASS; resource / cancel in Q2 |
| G5 | distinct reviewer audit | part A GO-with-fixes on c26acd8, fixes in 86f4f34; final @@PENDING:ai_review |
| G6 | final record and owner publication decision | @@PENDING:owner_decision |

## C. Corrections
- [x] Each finding: red on v1.5.0, green on the corrected tree, independent oracle (`Test_Register_v1.5.1.csv`); positive controls per finding in `defect_register_v1.5.1.csv` (column positive_controls); supplementary native red for SX150-AUD-006 / -015.
- [x] Tolerances, original results and accepted capabilities preserved; no new R package; `worker.R`, `packages.lock.json` and ATA contracts unchanged; historical records immutable (`HISTORICAL_TEST_BINDING.md`, `SUPERSEDED_TESTS.md`).
- [x] G5 part A findings N1–N7 dispositioned (OWN-151-03 for N1).
- [ ] Integrator defaults INT-151-01 … INT-151-11 ratified by the owner — PROPOSED_PENDING_OWNER_RATIFICATION.

## D. Qualification
- [ ] Full suite of record on the build tree — @@PENDING:full_suite
- [ ] Frozen kit `SX-ACC-1.5.1-1` 408 / 408 on the real display, 0 widget dialogs; N1 9 / 9 — @@PENDING:kit_frozen, @@PENDING:real_display
- [ ] ATA configured run (adapter 0.10.1) and frozen pilot — @@PENDING:ata_configured, @@PENDING:ata_pilot
- [ ] Q1 and complementary Q2 on the same frozen candidate, raw attempts preserved — @@PENDING:q1, @@PENDING:q2
- [x] Matched performance and offline recorded as owner-approved deferrals (OWN-151-01, OWN-151-02), not as passes.

## E. Evidence
- [x] Corrected public derivative of the v1.5.0 evidence (public-2) built and strictly verified; published v1.5.0 bytes unchanged (SX150-EVD-001).
- [ ] v1.5.1 consolidated correction / evidence package with SHA256SUMS, strict verifier exit 0, privacy scan — @@PENDING:evid_package
- [ ] Registers regenerated with the imported suite of record; no identity field PENDING (`RECORDS_FINAL`).

## F. Release
- [ ] GitHub DRAFT release v1.5.1 with the bound assets; v1.5.0 stays Latest (OWN-151-04).
- [ ] Owner review and publication decision — @@PENDING:owner_decision. No publication without a new owner instruction.
