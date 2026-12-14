# StatExplore v1.5.1 — Final acceptance record (corrective candidate)
Record version: 0.1 (2026-12-14; structure of the v1.5.0 record) | Owner: the project owner (the owner does **not**
sign this record) | Independent reviewer: **none.** The technical review is done by a separate fresh-context AI review
agent working for the developer; the qualification runs are operated by an AI operator agent. Neither is independent
of the developer: this is **not independent human certification**.

**Current decision: HOLD — candidate returned for owner review.** The corrective candidate is build `86f4f34`. Its
release form is a GitHub DRAFT release (OWN-151-04); v1.5.0 stays Latest; the owner decides publication. No
publication authorization has been granted for v1.5.1 (the corrective handoff grants none, and the v1.5.0 delegated
authorization does not carry over). Every value below comes from the evidence; a value that does not exist yet is
marked `@@PENDING:<name>` and is never a pass. Source authority: the corrective handoff (`READ_FIRST.md`,
`Outstanding_Verification_and_Acceptance.md`, `Consolidated_Defect_Register.csv`), the original v1.5 requirements and
the owner decisions (`decision_register_v1.5.1.csv`). Attachments: [Final_Release_Acceptance_Checklist_v1.5.1.md](Final_Release_Acceptance_Checklist_v1.5.1.md),
[Gate_Register_v1.5.1.csv](Gate_Register_v1.5.1.csv), [Test_Register_v1.5.1.csv](Test_Register_v1.5.1.csv),
[requirements_traceability_v1.5.1.csv](requirements_traceability_v1.5.1.csv), [defect_register_v1.5.1.csv](defect_register_v1.5.1.csv),
[decision_register_v1.5.1.csv](decision_register_v1.5.1.csv), [capability_register_v1.5.1.csv](capability_register_v1.5.1.csv),
[Run_Register_v1.5.1.csv](Run_Register_v1.5.1.csv).

## 1. Candidate freeze and provenance
| Field | Actual verified value / evidence |
|---|---|
| Version and candidate metadata | `"version": "1.5.1"`, `"candidate": null` in the source; frozen `_build.json` @@PENDING:build |
| Source commit, clean state, ancestry | build commit `86f4f3462f866fcf92d5ae3e453fa66cf156a491` (branch `dev/v151`, from main 6cb4473 = v1.5.0 build 241076d + records); provenance OVERALL PASS @@PENDING:build. The earlier build of `c26acd8` (assets in the integration scratch folder) is superseded by the G5 fixes and is not the candidate |
| Embedded source digest and recomputation | `3070a76f423ed829fe64218cf9c7d95a7e190db1bcee79ff864fe75ca351b6ac` (368 files), computed with the `tools/sx_provenance.py` rule from the tree of the build commit; `tests/test_v151_docs.py` recomputes it, so these records commits did not change the built source |
| Source ZIP / portable ZIP / exe SHA-256 | @@PENDING:source_zip_sha256 / @@PENDING:portable_sha256 / @@PENDING:exe_sha256 |
| Runtime / dependency inventory | R 4.6.2, mice 3.20.0, Python 3.11.1; `worker.R` and `r/packages.lock.json` unchanged; runtime inventory @@PENDING:runtime_inventory_sha256 |
| Acceptance kit / ATA kit | `SX-ACC-1.5.1-1` (408 checks) @@PENDING:acceptance_kit_sha256; adapter 0.10.1, `ATA-CONTRACT-1.9.0` unchanged @@PENDING:ata_kit_sha256 |
| Runner / roster / fixtures | runner `1.0.0-F151.0` binding @@PENDING:runner_binding_sha256; source roster @@PENDING:test_roster_sha256; Permanent Fixtures v0.17.0 unchanged; corrective fixtures append-only in `tests/fixtures/v151/` |
| Evidence package | consolidated correction / evidence ZIP @@PENDING:evid_package; includes the v1.5.0 public-2 derivative `01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7` (INT-151-06) |

## 2. Findings disposition
24 tracked audit findings, each present once in `defect_register_v1.5.1.csv` with proposed and actual severity,
reproduction on 241076d, reachability, root cause, fix, red / green tests and evidence. Adjacent routes and review
findings that share a root cause point to the primary row (no root cause counted twice); known limitations and carried
items are kept apart.

Totals (defect register, one row per root cause): 37 unique new root causes: P2 9, P3 22, P4 6 (24 audit findings +
5 new root causes found by the workstreams + 8 found by the independent audits of 2026-12-14: SX151-POOL-F1,
SX151-POOL-F7, SX151-MI-D4, SX151-MI-D7, SX151-MI-C2, SX151-MI-C6, SX151-EDU-C8, SX151-POOL-R2-1). 54 further rows
are not counted here: 28 share one of these root causes, 12 are observations, 3 are known limitations and 11 are
carried from v1.5.0.

| Group | Actual severity | Root cause / correction and red evidence | Green evidence | Status |
|---|---|---|---|---|
| SX150-AUD-001, -005, -007, -008, -013, -014, -015, -020, -021 | P2 | see the register; red on 241076d per workstream (mcar, routes, teach, store) and kit X151 12 / 12 FAIL | developer-side green per workstream; X151 12 / 12 PASS; candidate Q1 / Q2 @@PENDING:q1 / @@PENDING:q2 | CORRECTED_PENDING_VERIFICATION |
| SX150-AUD-002, -003, -004, -006, -009, -010, -011, -016, -017, -018, -022, -023, SX150-EVD-001 | P3 (002, 009, 016 downgraded, INT-151-05) | as above; EVD-001: auditor probe and strict verifier on the released asset | as above; public-2 strict verification 0 / 0 | CORRECTED_PENDING_VERIFICATION |
| SX150-AUD-012, -019 | P4 (downgraded, INT-151-05) | as above | as above | CORRECTED_PENDING_VERIFICATION |
| SX151-TEACH-A01, SX151-TEACH-A02, SX151-TEACH-C02, -C03, -C05 | P3 (new root causes found by the workstreams) | design / teach red outputs | teach green outputs | CORRECTED_PENDING_VERIFICATION |
| SX151-POOL-F1 (P3), SX151-POOL-F7 (P4), SX151-POOL-R01 (P4, root cause of SX150-AUD-003), SX151-EVID-R04, -F1, -F5 (root cause of SX150-EVD-001) | P3 / P4 (independent audits 2026-12-14) | pool2 red on 241076d 148 F and on 86f4f34 144 F; sanitizer 15 of 16 new tests red on the previous tool | pool2 337 passed; sanitizer 27 passed | CORRECTED_PENDING_VERIFICATION |
| SX151-MI-D4 (P3), SX151-MI-D7 (P3), SX151-MI-C2, -C6, SX151-EDU-C8 (P4), SX151-MI-D2, SX151-FMT-D6, SX151-MI-C3 (P4, root cause of SX151-MI-D4) | P3 / P4 (independent audits 2026-12-14) | fix2 red on 86f4f34 24 F / 12 P (positive controls) | fix2 36 passed; changed modules' suites | CORRECTED_PENDING_VERIFICATION |
| G5-N1 … G5-N7 | P3 (N1, N2), P4 (N3–N7) | review probes on c26acd8; red 191 F on c26acd8, 194 F on 241076d | 312 passed (fix workstream) | corrected (N6: evidence wording) |
| V150-REV-05, -06, -09 | P4 carried | teach red outputs; superseded tests (`SUPERSEDED_TESTS.md`) | teach green outputs | CORRECTED_PENDING_VERIFICATION |
| V150-PF17-01, SX151-KL-01, SX151-KL-02 | P4 known limitations | — | — | disclosed (OWN-150-10; KL pending owner review) |
| V150-MIGUI-02, V150-TEACH-OBS-01, SX151-POOL-OBS-01 | P4 open | — | — | OPEN (disclosed) |
| SX151-TEVID-OBS-01 … -05, SX151-KIT-OBS-01, SX151-README-OBS-01, SX151-POOL-OBS-02, SX151-EDU-OBS-01 | P4 open (independent test-evidence and records reviews, 2026-12-14) | supplementary red evidence for SX150-AUD-006 / -015 in `evidence/work/evid_extra/` | — | OPEN (disclosed) |
| F140-QUAL-01 and the carried owner-accepted P4s | P4 | — | monitored in frozen A7 runs @@PENDING:kit_frozen | ACCEPTED_DECISION |

## 3. Qualification rounds (not independent of the developer)
| Field | Q1 | Q2 |
|---|---|---|
| Run id / timestamp / workspace | @@PENDING:q1 | @@PENDING:q2 |
| Exact identities (source / portable / exe / runtime) | @@PENDING:q1 | @@PENDING:q2 |
| Result ZIP / SHA-256 | @@PENDING:q1 | @@PENDING:q2 |
| Stage inventory expected / actual | @@PENDING:q1 | @@PENDING:q2 |
| Source suite nodes / pass / fail / skip | full suite of record @@PENDING:full_suite | @@PENDING:q2 |
| Frozen kit (408) and real display | @@PENDING:kit_frozen; @@PENDING:real_display | @@PENDING:q2 |
| ATA configured / frozen pilot | @@PENDING:ata_configured; @@PENDING:ata_pilot | @@PENDING:q2 |
| Round decision | @@PENDING:ai_review | @@PENDING:ai_review |

Developer-side evidence before qualification (not candidate qualification): red / green runs of every workstream;
full source suite on the integration tree 4a095b2 before the G5 fixes, 6691 tests, 0 failed, 251 declared skips;
historical binding of the v1.5.0 register tests verified on records tree 6cb4473 (20 passed, 1 skipped).

Performance: DEFERRED_OWNER_APPROVED (OWN-151-01), not a pass; no matched v1.4.0 → v1.5.0 → v1.5.1 run.
Offline: DEFERRED_OWNER_APPROVED (OWN-151-02), not a pass; no firewall-block round; a network monitor is never
reported as a disconnected run.

## 4. Physical and scope evidence
No person performs a physical session. Real-display evidence is the automated real-display kit run and the N1 native
dialog suite (OWN-150-06), reported as automated evidence: @@PENDING:real_display. Installer, upgrade / rollback /
uninstall, physical display scaling, accessibility and clean-machine qualification stay deferred to v1.8
(INH-150-01), never PASS. Refused MI routes are unchanged (OWN-150-04); no scope was widened to unsupported MI models.

## 5. Gate scoring
| Gate | Scope | Exact candidate evidence | Exceptions | Decision |
|---|---|---|---|---|
| G0 | exact freeze / provenance | build commit and src digest recorded; frozen build @@PENDING:build | — | NOT_RUN |
| G1 | independent references, red / green fixtures | developer-side red / green complete; candidate @@PENDING:full_suite, @@PENDING:kit_frozen, @@PENDING:q1 | OWN-151-03, INT-151-02, INT-151-04 | NOT_RUN |
| G2 | integration, typed results, privacy, UI, consent | @@PENDING:q1; @@PENDING:q2; @@PENDING:real_display | INT-151-01, INT-151-09 | NOT_RUN |
| G3 | regression, history, migration, Q1 / Q2 | @@PENDING:full_suite; @@PENDING:ata_pilot; @@PENDING:ata_configured; v1.5.0 public-2 verified | INT-151-06, INT-151-10 | NOT_RUN |
| G4 | performance, resource / cancel, offline | PERF and OFFLINE DEFERRED_OWNER_APPROVED; resource / cancel in @@PENDING:q2 | OWN-151-01, OWN-151-02 | NOT_RUN (becomes DEFERRED_OWNER_APPROVED (part), never PASS) |
| G5 | distinct reviewer audit | part A GO-with-fixes on c26acd8 (`G5_partA_report.md`, SHA-256 `cfae2c0a376b54f503ab55ec11759d7a938cbb6be14a81a240a02a9b5825bafe`); final review @@PENDING:ai_review | — | NOT_RUN |
| G6 | final record and owner publication decision | this record; owner decision @@PENDING:owner_decision | OWN-151-04 | NOT_RUN |

The authoritative statuses are in `Gate_Register_v1.5.1.csv` (generated; a gate reads PASS only with evidence for
every stage it needs).

## 6. Decision (no signatures)
- All P0–P2 resolved: [ ] — every P0–P2 finding is CORRECTED_PENDING_VERIFICATION; verified only by Q1 / Q2 (@@PENDING:q1)
- No unapproved P3, no mandatory scope reduction: [ ] — every P3 is corrected; severity downgrades and integrator defaults await owner ratification (INT-151-05 and the other INT-151 rows)
- Two complementary rounds on the exact immutable candidate: [ ] — @@PENDING:q1 / @@PENDING:q2
- Technical recommendation: [ ] GO [x] HOLD (default) — part A review GO-with-fixes, fixes applied; final review @@PENDING:ai_review
- Owner review: the candidate is returned for owner review; the owner decides publication of the DRAFT release (OWN-151-04): @@PENDING:owner_decision. The owner does not sign this record.

No public release on an incomplete record. Any material change after freeze requires refreeze and the applicable
cumulative qualification; no post-acceptance rebuild, relabel or repack.
