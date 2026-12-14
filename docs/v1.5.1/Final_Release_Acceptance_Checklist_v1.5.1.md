# StatExplore v1.5.1 — Final release acceptance checklist (corrective candidate)
Prepared 2026-12-14, final for owner review; reconciled 2026-12-14 after publication and ratification | Target: corrective candidate `2d8f5fd`, GitHub DRAFT release (OWN-151-04), published by the owner as Latest on 2026-12-14 (OWN-151-05)
| **PUBLISHED and ratified with conditions (OWN-151-06); INT-151-11 not ratified as-is; conditions outstanding.** (Status
line before the reconciliation: "HOLD — candidate qualified and returned for owner review; publication and
ratifications are the owner's.")

This is a working checklist, not a certification. Binding sources: the corrective handoff (`READ_FIRST.md`,
`Outstanding_Verification_and_Acceptance.md`), the original v1.5 requirements and the owner decisions
(`decision_register_v1.5.1.csv`). The qualification is operated by an AI operator agent and reviewed by a separate
fresh-context AI review agent, both working for the developer: this is not independent human certification. The owner
does not sign it; an unticked box is not done.

## A. Intake and exact identity
- [x] Exact v1.5.0 tag and assets preserved; corrective branch `dev/v151`; build commit `2d8f5fd` (`2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15`), src digest `cb880f61…` (368 files); the builds of `c26acd8` and `86f4f34` are superseded (raw outputs kept). The release tag is on `2d8f5fd`; later commits change only `tools/`, `tests/`, `docs/`, `README.md` and `tasks/`.
- [x] Candidate assets bound to the build: portable `589c0f8c…`, source `efcbcbd2…` (git archive of `2d8f5fd`), kit `4e284cac…`, ATA kit `b356a684…`, runner binding `74a881d9…`, roster `6104e899…` (7515 nodes); recomputed by the G5 part B reviewer.
- [x] Every audit probe reproduced on the released source 241076d; reproduction, reachability, original impact, actual severity and root cause recorded per finding (`defect_register_v1.5.1.csv`).
- [x] No root cause counted twice; known limitations and carried items kept apart (`tests/test_v151_docs.py`).

## B. Gates G0–G6
| Gate | Required exit | Status |
|---|---|---|
| G0 | exact freeze / provenance | REVIEW_REQUIRED — build, provenance and every hash bound to `2d8f5fd` |
| G1 | independent references; red / green fixtures | REVIEW_REQUIRED — developer-side red / green; every cited test passed in the suite of record; kit 408 / 408; Q1 GO |
| G2 | integration, typed results, privacy, UI, consent | REVIEW_REQUIRED — Q1 / Q2 GO; real display 408 / 408, N1 9 / 9 |
| G3 | regression, history, migration, Q1 / Q2 dispositions | REVIEW_REQUIRED — suite of record 7515 / 0 failed / 251 declared skips; ATA configured 429 + 15, frozen pilot 41 + 2; every REVIEW_REQUIRED stage dispositioned |
| G4 | performance, resource / cancel, offline | DEFERRED_OWNER_APPROVED (part) — performance and offline deferred (OWN-151-01, OWN-151-02), never PASS; resource / cancel / recovery in Q2 |
| G5 | distinct reviewer audit | REVIEW_REQUIRED — part A GO-with-fixes on c26acd8 (fixed in 86f4f34); six independent reviews of 2026-12-14 (fixed in 2d8f5fd); part B GO-with-conditions on the qualification of 2d8f5fd |
| G6 | final record and owner publication decision | REVIEW_REQUIRED (owner) — publication approved (OWN-151-05); ratified with conditions (OWN-151-06), INT-151-11 not ratified as-is |

## C. Corrections
- [x] Each finding: red on v1.5.0, green on the corrected tree, independent oracle (`Test_Register_v1.5.1.csv`); positive controls per finding in `defect_register_v1.5.1.csv` (column positive_controls); supplementary native red for SX150-AUD-006 / -015.
- [x] Tolerances, original results and accepted capabilities preserved; no new R package; `worker.R`, `packages.lock.json` and ATA contracts unchanged; historical records immutable (`HISTORICAL_TEST_BINDING.md`, `SUPERSEDED_TESTS.md`).
- [x] G5 part A findings N1–N7 dispositioned (OWN-151-03 for N1).
- [ ] Integrator defaults INT-151-01 … INT-151-12 ratified by the owner — partly: OWN-151-06 (2026-12-14) accepts INT-151-01, -03 … -06, -09, -10, accepts INT-151-02 with validation documentation and INT-151-07 / -08 conditionally (conditions outstanding); INT-151-11 not ratified as-is; INT-151-12 not named (pending). Not ticked while conditions are outstanding.

## D. Qualification
- [x] Full suite of record on the build tree — full2 on `2d8f5fd`: 7515 tests, 7264 passed, 251 declared skips, 0 failed, 0 errors
- [x] Frozen kit `SX-ACC-1.5.1-1` 408 / 408 on the real display, 0 widget dialogs; N1 9 / 9
- [x] ATA configured run (adapter 0.10.1) 429 / 429 + 15 subtests RECONCILED and frozen pilot 41 CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, 55 / 55 anchors
- [x] Q1 (42 stages, 0 FAIL / BLOCKED) and complementary Q2 (28 stages, 0 FAIL / BLOCKED) on the same frozen candidate, raw attempts preserved; G5 part B GO-with-conditions
- [x] Matched performance and offline recorded as owner-approved deferrals (OWN-151-01, OWN-151-02), not as passes.

## E. Evidence
- [x] Corrected public derivative of the v1.5.0 evidence (public-2) built and strictly verified; published v1.5.0 bytes unchanged (SX150-EVD-001).
- [x] v1.5.1 consolidated correction / evidence package `StatExplore-1.5.1-Evidence.zip` (`758a5a762a7f184f3067a3c4a56d2ada1bb6058f98cc5bd85a523b945f517a3f`) with SHA256SUMS, strict verifier exit 0, adapted auditor probe 0 / 0 (SX151-EVID-A01), independent privacy gate over the seven assets: 0 owner-identity hits in the evidence, runner, kits and public-2 (the owner's name only in inherited LICENSE / installer publisher / release-audit lines and one new sanitizer docstring example in the source, SX151-PRIV-OBS-01); synthetic-sample members private-only (SX151-EVID-A02).
- [x] Registers regenerated with the imported suite of record (`evidence_inputs/`); no identity field PENDING (`RECORDS_FINAL`).

## F. Release
- [x] GitHub DRAFT release v1.5.1 with the bound assets, tag on `2d8f5fd` (OWN-151-04); reviewed and published by the owner as the Latest release on 2026-12-14, assets unchanged (OWN-151-05).
- [x] Owner publication decision: published 2026-12-14 (OWN-151-05).
- [ ] Owner ratification of INT-151-01 … INT-151-12, SX151-EVID-A02, SX151-PRIV-OBS-01 and the known limitations — given with conditions on 2026-12-14 (OWN-151-06; per-item columns in `decision_register_v1.5.1.csv`); INT-151-11 not ratified as-is (new privacy derivatives built and verified, not yet published); INT-151-12, SX151-PRIV-OBS-01, SX151-KL-01 / -02 not named (pending); known limitations kept as backlog (`docs/v1.6.0/closeout/CARRY_FORWARD.md`). Not ticked while conditions are outstanding.
- [x] Closure audit preserved as evidence (`closure_audit/`, archive SHA-256 `f24984085be2a3941dd1347cac424e80cdbe907c5ed93178abd04678db931a3a`).
- [x] Performance / offline deferrals recorded as not passed; mandatory for v1.6 (no carried deferral).
