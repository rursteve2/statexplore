# StatExplore v1.5.0 — Final acceptance record (skeleton, NOT EXECUTED)
Record version: 0.1 (skeleton of 2026-12-12 from the handoff template `Final_Acceptance_Record_Template.md` and the
v1.4.0 record structure) | Owner: the project owner (owner role; the owner does **not** sign this record, see §6) |
Independent reviewer: **none (no independent human reviewer).** The technical review is done by a separate
fresh-context AI review agent working for the developer; the qualification runs are operated by an AI operator agent.
Neither is independent of the developer.

**Current decision: HOLD** until exact-build evidence and all gates are complete. Every value written
`@@PENDING:<name>` is filled from the actual evidence of the exact frozen candidate; nothing here reports unperformed
work as PASS. Source authority: handoff 00–13 (revision 1.0, 2026-12-11), the owner decisions of 2026-12-11 and
2026-12-12 (`decision_register_v1.5.0.csv`), the accepted Rev4 / ATA requirements and the v1.4.0 records. Attachments:
`Final_Release_Acceptance_Checklist_v1.5.0.md`, `Gate_Register_v1.5.0.csv`, `Test_Register_v1.5.0.csv`,
`requirements_traceability_v1.5.0.csv`, `method_coverage_v1.5.0.csv`, `mi_route_matrix_v1.5.0.csv`,
`defect_register_v1.5.0.csv`, `decision_register_v1.5.0.csv`, `capability_register_v1.5.0.csv`,
`Run_Register_v1.5.0.csv`, `rev4/*.csv`.

## 1. Candidate freeze and provenance
| Field | Actual verified value / evidence |
|---|---|
| Version and candidate metadata | `_build.json` `"version": "1.5.0"`, `"candidate": null`, `"clean": true`; member SHA-256 @@PENDING:build_json_sha256 |
| Source commit, clean state, ancestry | Build commit @@PENDING:build_commit (branch `dev/v150`); ancestry from v1.4.0 `fa919a9` @@PENDING:ancestry_check |
| Source ZIP name / SHA-256 | `statexplore-1.5.0-source.zip` @@PENDING:sha256_source |
| Portable ZIP name / SHA-256 | `StatExplore-1.5.0-portable.zip` @@PENDING:sha256_portable |
| StatExplore.exe SHA-256 | @@PENDING:exe_sha256 |
| Embedded source digest and recomputation | `src_digest` @@PENDING:src_digest (recomputed with `tools/sx_provenance.py` from the source ZIP: @@PENDING:provenance_result) |
| Rscript SHA-256 / R version | @@PENDING:rscript_sha256; R 4.6.2 |
| Python / dependency / license manifest | `_build.json` packages @@PENDING:package_manifest; new R package mice 3.20.0 (GPL ≥ 2); `r/packages.lock.json` and `worker.R` unchanged (ATA pins) |
| Acceptance kit / ATA kit / evidence ZIP hashes | `StatExplore-1.5.0-Acceptance-Kit.zip` (`SX-ACC-1.5.0-1`, 396 checks) @@PENDING:sha256_acceptance_kit; `StatExplore-1.5.0-ATA-Pilot-Kit.zip` (adapter 0.10.0, `ATA-CONTRACT-1.9.0`) @@PENDING:sha256_ata_pilot_kit; `StatExplore-1.5.0-Evidence.zip` in the release `SHA256SUMS.txt` |
| Runner / roster / fixtures hashes | Runner `1.0.0-F150.1` @@PENDING:sha256_runner (binding `BINDING_F150.json` @@PENDING:binding_sha256); source roster @@PENDING:roster_sha256; Permanent Fixtures v0.17.0 private archive `6e6a771f…` (KIT_PF017_NOTES.md), public derivative @@PENDING:sha256_pf_public_archive (OWN-150-08) |
| Freeze timestamp / evidence location | @@PENDING:freeze_time; evidence @@PENDING:evidence_location |
| Developer internal qualification and release notes | Suite of record @@PENDING:suite_counts; `RELEASE_NOTES_v1.5.0.md` |

## 2. Findings disposition
| ID | Provisional severity | Root cause / correction and exact red evidence | Q1 / Q2 green evidence | Final severity / status |
|---|---|---|---|---|
| F140-OD-01 | P3 (v1.4.0 residual) | A07 typed wording from verified design columns; red 8 / 8 on v1.4.0 | @@PENDING:q1_q2_a07 | CORRECTED_PENDING_VERIFICATION |
| F140-AUD-T01 | P3 (v1.4.0 residual) | A08 visible reasons with ids; red 11 failed / 1 positive control on v1.4.0 | @@PENDING:q1_q2_a08 | CORRECTED_PENDING_VERIFICATION (incl. V150-A08-01) |
| F140-QUAL-01 | P4 monitoring (OWN-150-05) | A09: root cause not established; silent-loss mechanisms fixed (red 4 / 4 on v1.4.0) | @@PENDING:a7_monitoring | ACCEPTED_DECISION (monitoring) |
| F140-QUAL-04 | P4 (kit harness) | A10 native dialogs from a separate UI Automation process; red 0xC0000005 on the real display with v1.4.0 | @@PENDING:real_display_b2_b3 | CORRECTED_PENDING_VERIFICATION |
| v1.5 defects | see register | V150-PREC-01 … 06, V150-MIGUI-01 (red on v1.4.0); V150-MI-01, V150-MI-02, V150-MIGUI-03, V150-KIT-01, V150-TEACH-01 (new code, before release) | @@PENDING:q1_q2_v150_defects | `defect_register_v1.5.0.csv` |
| Corrected by the fix workstream | P2 / P3 / P4 (proposed) | V150-PF-01 (public PF derivative), V150-PF-02 (PF102 texts; design INT-150-14), V150-PF-03 (PF pin), V150-A08-01, V150-TEST-01 (inherited; red on v1.4.0) | @@PENDING:q1_q2_fix_items | CORRECTED_PENDING_VERIFICATION |
| Open before freeze | P4 (proposed) | V150-TEACH-OBS-01, V150-MIGUI-02 | — | OPEN: fix or disposition required |
| Carried P4 | P4 | F140-AUD-P4-3, F140-AUD-P4-4, F140-AUD-P4-6, BETA3-RB-05, M-01 (unchanged) | — | ACCEPTED_DECISION (v1.4.0) |

## 3. Separate qualification rounds (Q1 / Q2; not independent of the developer) and benchmark
| Field | Q1 | Q2 |
|---|---|---|
| Run ID / timestamp / fresh workspace | @@PENDING:q1_run_id | @@PENDING:q2_run_id |
| Exact source / portable / exe / runtime hashes | @@PENDING:q1_identity | @@PENDING:q2_identity |
| Result ZIP / SHA-256 / manifest verification | @@PENDING:q1_zip | @@PENDING:q2_zip |
| Stage inventory expected / actual | 35 stages planned (runner `1.0.0-F150.1`) / @@PENDING:q1_stages | 26 stages planned / @@PENDING:q2_stages |
| Source unique nodes / PASS / FAIL / SKIP / errors | @@PENDING:q1_source | @@PENDING:q2_source |
| Frozen required check roster / actual | `SX-ACC-1.5.0-1` 396 declared / @@PENDING:q1_kit | @@PENDING:q2_kit |
| ATA contract / routes / subtest reconciliation | @@PENDING:q1_ata | @@PENDING:q2_ata |
| Native and independent numerical roster (incl. PF042–044, PF086–PF104) | @@PENDING:q1_native | @@PENDING:q2_native |
| Historical typed / reference checks | @@PENDING:q1_history | @@PENDING:q2_history |
| New MI / teaching / R education routes | @@PENDING:q1_new_routes | @@PENDING:q2_new_routes |
| Adverse / cancel / timeout / recovery / relocation | @@PENDING:q1_adverse | @@PENDING:q2_adverse |
| Raw failures / skips / disposition references | @@PENDING:q1_failures | @@PENDING:q2_failures |
| Round decision / date | @@PENDING:q1_decision | @@PENDING:q2_decision |

Performance (matched v1.4.0 stable vs v1.5.0, owner idle window OWN-150-02): archive @@PENDING:perf_zip; flags and
disposition @@PENDING:perf_result. The inherited `matched_power` environment anchor is expected to fail again
(Q2-POWER-ENV); it needs its own deviation disposition (the v1.4.0 acceptance was build-specific, INH-150-02).
V15-PF17 (PF102) 500-replicate calibration: @@PENDING:pf17_result (design = pinned design.json, INT-150-14 pending ratification).

## 4. Physical and scope evidence
No person performs a physical session (handoff 11: no routine owner-operated testing). Real-display evidence is the
automated real-display kit run (`-RealDisplay`, 396 checks, 0 in-process widget dialogs), the N1 native dialog suite
and the operator steps of `manual_acceptance_v1.5.0.md` §2, reported as automated real-display evidence, not as a
person's physical test (OWN-150-06): @@PENDING:real_display_result. Offline: temporary firewall outbound block of the
portable exe, bundled `Rscript.exe`, `Rterm.exe` and `R.exe` (OWN-150-01, OWN-150-07), rules created and removed
verified: @@PENDING:offline_result.

Scope carried and deferred: installed operation, installer / upgrade / rollback / uninstall, physical scaling,
accessibility and clean-machine / VM qualification stay deferred to v1.8 (INH-150-01; deferred, never PASS). Refused
conditional routes (MI-R12 … MI-R16, MI-R18 … MI-R20, MI-R22) are reasoned and traceable (`mi_route_matrix_v1.5.0.csv`;
MI-R12 / R13 / R14 / R20 by owner decision OWN-150-04). Integrator defaults INT-150-01 … INT-150-10 await owner
ratification; INT-150-11 (educational code NOT_AVAILABLE list) awaits owner review.

## 5. Gate scoring
| Gate | Scope / mandatory inventory | Exact candidate evidence | Exceptions and rationale | Decision |
|---|---|---|---|---|
| G0 | Exact build, baseline, ancestry, immutable identities, provenance and pins | @@PENDING:g0_evidence | — | NOT_RUN |
| G1 | Scientific estimand, native oracle, pooling / df / scale, precision, teaching / math / educational R, new methods | @@PENDING:g1_evidence | INT-150-01 … INT-150-04 (pending ratification) | NOT_RUN |
| G2 | Integration, typed results, registry, plots, education, UI, ownership, privacy / consent, supported / refused routes | @@PENDING:g2_evidence | OWN-150-04 | NOT_RUN |
| G3 | Regression, history and replay, Q1 / Q2, adverse controls, migration, no stale / partial masquerade | @@PENDING:g3_evidence | INT-150-12, INT-150-13 | NOT_RUN |
| G4 | Portable Windows, performance, resource / cancel, offline, deferred physical / install scope | @@PENDING:g4_evidence | OWN-150-01, OWN-150-02, OWN-150-07, INH-150-01 | NOT_RUN |
| G5 | Fresh-context technical source and raw evidence review, traceability complete | @@PENDING:g5_evidence | INH-150-02 | NOT_RUN |
| G6 | Conditional delegated acceptance and publication authority, final record, mandatory decisions | @@PENDING:g6_evidence | OD18, OD26 | NOT_RUN |
| ATA-G0 | Baseline and versioned adapter / runtime / fixtures / contract identities | @@PENDING:ata_g0_evidence | runtime inventory pin provisional until build | NOT_RUN |
| ATA-G1 | Reference case contracts, mapping, sample / estimand / oracle, gap dispositions | @@PENDING:ata_g1_evidence | — | NOT_RUN |
| ATA-G2 | Controller / worker / extraction / comparison units and adverse evidence | @@PENDING:ata_g2_evidence | — | NOT_RUN |
| ATA-G3 | Fresh A1 on the exact frozen candidate | @@PENDING:ata_g3_evidence | — | NOT_RUN |
| ATA-G4 | A2 workflows, NC / W traceability, integrated routes | @@PENDING:ata_g4_evidence | — | NOT_RUN |
| ATA-G5 | A3 Windows GUI / native and A4 performance / portable / offline | @@PENDING:ata_g5_evidence | INH-150-01 | NOT_RUN |
| ATA-G6 | Versioned handoff, complete evidence, review, delegated authorization | @@PENDING:ata_g6_evidence | OD18 | NOT_RUN |

The authoritative statuses are in `Gate_Register_v1.5.0.csv` (generated; a gate reads PASS only with evidence for every
stage it needs). Gate label alone or a high pass count is not sufficient.

## 6. Decision and delegated authorization (no signatures)
- All applicable mandatory requirements met: [ ] Yes [ ] No — @@PENDING:mandatory_requirements
- Two complementary successful rounds on the exact immutable build: [ ] Yes [ ] No — @@PENDING:q1_q2_go
- Zero unresolved P0–P2: [ ] Yes [ ] No — `defect_register_v1.5.0.csv`; release gate row REL-G1 in `requirements_traceability_v1.5.0.csv`
- No unapproved residual P3 and no mandatory scope reduction: [ ] Yes [ ] No — @@PENDING:p3_and_scope
- Portable-only distribution and deferrals correctly disclosed: [ ] Yes [ ] No — release notes §4
- Technical recommendation: [ ] GO [x] HOLD (default HOLD) — given by AI agents working for the developer (operator agent and fresh-context review agent), not by an independent human reviewer: @@PENDING:technical_recommendation
- Reviewer identity / role / date and exact accepted portable SHA-256: no independent human reviewer; fresh-context AI review agent @@PENDING:reviewer_record; accepted portable @@PENDING:sha256_portable. AI agents do not sign.
- Owner acceptance: delegated authorization under handoff decisions OD18 / OD26 (developer and separate AI review agent conduct qualification; conditional publication after all approved gates pass; material scope reductions, new residual P3 or new exceptions need explicit owner approval first). This is a delegated authorization, not an owner signature; the owner does not sign this record.
- Publication authorization: conditional on every gate and mandatory requirement being genuinely satisfied and documented; exact artifact @@PENDING:sha256_portable. Any newly discovered material defect or additional waiver goes back to the owner before publication.

No public release on an incomplete record. Any material change after freeze requires refreeze and the applicable
cumulative qualification; no post-acceptance rebuild, relabel or repack.

## 7. Publication verification (after authorization)
Public release URL and tag / commit: https://github.com/rursteve2/statexplore/releases/tag/v1.5.0, tag `v1.5.0` →
@@PENDING:build_commit; Latest, not a pre-release: @@PENDING:release_state; downloaded archive hash (anonymous public
download): @@PENDING:public_download_sha256; match to the accepted hash: @@PENDING:public_hash_match; the other public
assets against the release `SHA256SUMS.txt`: @@PENDING:public_assets_check.
