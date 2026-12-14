# StatExplore v1.5.1 — Final acceptance record (corrective candidate)
Record version: 1.1 (2026-12-14, post-publication reconciliation after the owner's ratification and closeout directive;
version 1.0 was the final record for owner review, kept verbatim in section 7 and in git history) | Owner: the project
owner (the owner does **not** sign this record) | Independent reviewer: **none.** The technical review is done by a separate fresh-context AI review
agent working for the developer; the qualification runs are operated by an AI operator agent. Neither is independent
of the developer: this is **not independent human certification**.

**Current decision: PUBLISHED as the Latest release on 2026-12-14 by owner decision (OWN-151-05), ratified with
conditions on 2026-12-14 (OWN-151-06); not an unconditional acceptance.** The owner accepted the recommendations of
the independent closure audit with their conditions: INT-151-01, -03, -04, -05, -06, -09 and -10 accepted, INT-151-02
accepted with validation documentation, INT-151-07, INT-151-08 and SX151-EVID-A02 conditionally accepted (conditions
outstanding), **INT-151-11 not ratified as-is** (the third-party user-folder identifier must leave the public fixture
derivatives; new separately versioned derivatives are built and verified but not yet published). INT-151-12,
SX151-PRIV-OBS-01, SX151-KL-01 and SX151-KL-02 are not named in the directive and stay pending. v1.5.1 is the
operational baseline for v1.6; no v1.5.2 rebuild was requested; performance and offline stay DEFERRED_OWNER_APPROVED
for v1.5.1 (not passed) and are mandatory for v1.6. Per-item dispositions, conditions and outstanding status:
[decision_register_v1.5.1.csv](decision_register_v1.5.1.csv) (columns owner_disposition, owner_conditions,
outstanding_status); closeout status: `docs/v1.6.0/closeout/CLOSEOUT_RECORD_v1.5.1.md`. The decision line of record
version 1.0 was "HOLD — candidate returned for owner review" (section 7). The corrective candidate is build `2d8f5fd`
(`2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15`); it supersedes `c26acd8` (G5 part A fixes) and `86f4f34` (the six
independent reviews of 2026-12-14 found source defects that were fixed before the refreeze). Its release form is a
GitHub DRAFT release with the tag on `2d8f5fd` and the qualified `2d8f5fd` bytes as assets (OWN-151-04); after
reviewing it the owner published it as the Latest release on 2026-12-14 (OWN-151-05), with the assets unchanged.
Publication did not by itself ratify the integrator defaults, SX151-EVID-A02, SX151-PRIV-OBS-01 or the known
limitations; the owner's ratification followed separately on 2026-12-14 (OWN-151-06, above). Commits after `2d8f5fd` on
`dev/v151` change only `tools/`, `tests/`, `docs/`, `README.md` and `tasks/` (packaging tool 1.0.1 and records:
`66eb2c7`, `fb886bf`, `28193d1` and the final records commits); `src/` is byte-identical to the build. Every value
below comes from the evidence; nothing is reported as a pass without it. Source authority: the corrective handoff (`READ_FIRST.md`,
`Outstanding_Verification_and_Acceptance.md`, `Consolidated_Defect_Register.csv`), the original v1.5 requirements and
the owner decisions (`decision_register_v1.5.1.csv`). Attachments: [Final_Release_Acceptance_Checklist_v1.5.1.md](Final_Release_Acceptance_Checklist_v1.5.1.md),
[Gate_Register_v1.5.1.csv](Gate_Register_v1.5.1.csv), [Test_Register_v1.5.1.csv](Test_Register_v1.5.1.csv),
[requirements_traceability_v1.5.1.csv](requirements_traceability_v1.5.1.csv), [defect_register_v1.5.1.csv](defect_register_v1.5.1.csv),
[decision_register_v1.5.1.csv](decision_register_v1.5.1.csv), [capability_register_v1.5.1.csv](capability_register_v1.5.1.csv),
[Run_Register_v1.5.1.csv](Run_Register_v1.5.1.csv).

## 1. Candidate freeze and provenance
| Field | Actual verified value / evidence |
|---|---|
| Version and candidate metadata | `"version": "1.5.1"`, `"candidate": null`; frozen `_build.json`: version 1.5.1, candidate null, clean, commit `2d8f5fd`, src digest below |
| Source commit, clean state, ancestry | build commit `2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15` (branch `dev/v151`, from main 6cb4473 = v1.5.0 build 241076d + records; ancestry of 241076d and fa919a9 checked by the runner binding); build exit 0, privacy check clean, frozen `--selftest --full` OK, provenance OVERALL PASS. The builds of `c26acd8` and `86f4f34` are superseded and not the candidate (their raw outputs are under `predecessors/` in the evidence) |
| Embedded source digest and recomputation | `cb880f618bd19314ed3865b13a67145bf314d8658618703e484990c145e54542` (368 files), `tools/sx_provenance.py` rule; equal in `_build.json`, the runner binding and Q1 / Q2; recomputed by the G5 part B reviewer from a `git archive` of `2d8f5fd` and by `tests/test_v151_docs.py` from this tree, so the records commits did not change the built source |
| Source ZIP / portable ZIP / exe SHA-256 | `efcbcbd2e38052d2916f4d99feab83769403fa4739b1a3748d6f714b395538cf` (git archive of `2d8f5fd`, byte-identical) / `589c0f8cb8c8cb74c8a3abf753acd2e8a57a699066643cff9bc1c2b723881b0f` / `2130fd88920ed4143e056e4a08df0e9a2d2bc1db6af2d9c77906251c06a6a860` |
| Runtime / dependency inventory | R 4.6.2, mice 3.20.0, Python 3.11.1; `worker.R` and `r/packages.lock.json` byte-identical to v1.5.0; runtime inventory `51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66` (8866 files, 158 packages, = the pin) |
| Acceptance kit / ATA kit | `SX-ACC-1.5.1-1` (408 checks) `4e284caccc92f2c49210e48c59a0f1bf3426225f28d9bffc9b2257fd456c20e6`; adapter 0.10.1, `ATA-CONTRACT-1.9.0` unchanged, `b356a68476dd7bb5b804115d0bbf2b81aa48f6d65d8b0ae307769a6f0e3d8766` |
| Runner / roster / fixtures | runner `1.0.0-F151.0`, `BINDING_F151.json` `74a881d976541b54c3f72212c492122b629a90647aca57bfc85c11d66e1c0b6c` (BOUND, sealed, Q1 pinned); source roster `contracts/b3_source_groups_f151.json` `6104e8997e459381d9c3ff6fe2eac87809c82f9a4995d79b1551fd4f2caef63f` (7515 nodes, 251 declared skips); Permanent Fixtures v0.17.0 unchanged; corrective fixtures append-only in `tests/fixtures/v151/` |
| Evidence package | `StatExplore-1.5.1-Evidence.zip` `758a5a762a7f184f3067a3c4a56d2ada1bb6058f98cc5bd85a523b945f517a3f` (sanitizer 1.0.1 derivative, strict verify exit 0, 0 privacy hits, adapted auditor probe 0 / 0, SX151-EVID-A01 / -A02; independent privacy gate: SX151-PRIV-OBS-01); released next to it: the v1.5.0 public-2 derivative `01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7` (INT-151-06) and the runner derivative `StatExplore-1.5.1-Qualification-Runner.zip` `9a83d3fec89065abe0e2a4b400782e4b03126432a03707c2dc669353cf452a1a` |

## 2. Findings disposition
24 tracked audit findings, each present once in `defect_register_v1.5.1.csv` with proposed and actual severity,
reproduction on 241076d, reachability, root cause, fix, red / green tests and evidence. Adjacent routes and review
findings that share a root cause point to the primary row (no root cause counted twice); known limitations and carried
items are kept apart.

Totals (defect register, one row per root cause): 37 unique new root causes: P2 9, P3 22, P4 6 (24 audit findings +
5 new root causes found by the workstreams + 8 found by the independent audits of 2026-12-14: SX151-POOL-F1,
SX151-POOL-F7, SX151-MI-D4, SX151-MI-D7, SX151-MI-C2, SX151-MI-C6, SX151-EDU-C8, SX151-POOL-R2-1). 64 further rows
are not counted here: 28 share one of these root causes, 22 are observations, 3 are known limitations and 11 are
carried from v1.5.0.

| Group | Actual severity | Root cause / correction and red evidence | Green evidence | Status |
|---|---|---|---|---|
| SX150-AUD-001, -005, -007, -008, -013, -014, -015, -020, -021 | P2 | see the register; red on 241076d per workstream (mcar, routes, teach, store) and kit X151 12 / 12 FAIL | developer-side green per workstream; X151 12 / 12 PASS; suite of record on `2d8f5fd` and Q1 / Q2: every cited test passed (Test register) | CORRECTED_PENDING_VERIFICATION (owner) |
| SX150-AUD-002, -003, -004, -006, -009, -010, -011, -016, -017, -018, -022, -023, SX150-EVD-001 | P3 (002, 009, 016 downgraded, INT-151-05) | as above; EVD-001: auditor probe and strict verifier on the released asset | as above; public-2 strict verification 0 / 0 | CORRECTED_PENDING_VERIFICATION |
| SX150-AUD-012, -019 | P4 (downgraded, INT-151-05) | as above | as above | CORRECTED_PENDING_VERIFICATION |
| SX151-TEACH-A01, SX151-TEACH-A02, SX151-TEACH-C02, -C03, -C05 | P3 (new root causes found by the workstreams) | design / teach red outputs | teach green outputs | CORRECTED_PENDING_VERIFICATION |
| SX151-POOL-F1 (P3), SX151-POOL-F7 (P4), SX151-POOL-R01 (P4, root cause of SX150-AUD-003), SX151-EVID-R04, -F1, -F5 (root cause of SX150-EVD-001) | P3 / P4 (independent audits 2026-12-14) | pool2 red on 241076d 148 F and on the superseded 86f4f34 144 F; sanitizer 15 of 16 new tests red on the previous tool | pool2 337 passed; sanitizer 27 passed | CORRECTED_PENDING_VERIFICATION |
| SX151-MI-D4 (P3), SX151-MI-D7 (P3), SX151-MI-C2, -C6, SX151-EDU-C8 (P4), SX151-MI-D2, SX151-FMT-D6, SX151-MI-C3 (P4, root cause of SX151-MI-D4) | P3 / P4 (independent audits 2026-12-14) | fix2 red on the superseded 86f4f34 24 F / 12 P (positive controls) | fix2 36 passed; changed modules' suites | CORRECTED_PENDING_VERIFICATION |
| G5-N1 … G5-N7 | P3 (N1, N2), P4 (N3–N7) | review probes on c26acd8; red 191 F on c26acd8, 194 F on 241076d | 312 passed (fix workstream) | corrected (N6: evidence wording) |
| V150-REV-05, -06, -09 | P4 carried | teach red outputs; superseded tests (`SUPERSEDED_TESTS.md`) | teach green outputs | CORRECTED_PENDING_VERIFICATION |
| V150-PF17-01, SX151-KL-01, SX151-KL-02 | P4 known limitations | — | — | disclosed (OWN-150-10; KL pending owner review) |
| V150-MIGUI-02, V150-TEACH-OBS-01, SX151-POOL-OBS-01 | P4 open | — | — | OPEN (disclosed) |
| SX151-TEVID-OBS-01 … -05, SX151-KIT-OBS-01, SX151-README-OBS-01, SX151-POOL-OBS-02, SX151-EDU-OBS-01 | P4 open (independent test-evidence and records reviews, 2026-12-14) | supplementary red evidence for SX150-AUD-006 / -015 in `evidence/work/evid_extra/` | — | OPEN (disclosed) |
| SX151-QUAL-OBS-01 … -08 | P4 (G5 part B review of the qualification; qualification chain) | sealed binding prose, Q1 review timing, network monitor scope, generated skip list, path_long coverage, owner deferral source, Q2-POWER-ENV, a launcher line on the superseded 86f4f34 | — | OPEN / CLOSED (disclosed) |
| F140-QUAL-01 and the carried owner-accepted P4s | P4 | — | monitored in the frozen A7 runs of the kit, Q1 and Q2 on `2d8f5fd` | ACCEPTED_DECISION |

## 3. Qualification rounds (not independent of the developer)
| Field | Q1 | Q2 |
|---|---|---|
| Run id / timestamp / workspace | `SX_F151_Q1_20261214_091756_f7c49ce0`, 07:02–09:18 (2026-12-14), runner `1.0.0-F151.0` bound and sealed | `SX_F151_Q2_20261214_102614_2fcf7ea8`, 09:19–10:26, Q1 archive pinned and unchanged |
| Exact identities (source / portable / exe / runtime) | `2d8f5fd` / `589c0f8c…` / `2130fd88…` / inventory `51e78a39…` | same |
| Result ZIP / SHA-256 | `0a369053d286b7b77242ee22b2d0cb303037ff7446dbae83df3462f8213749c2` (manifest 2001 / 2001) | `69eafbd7e6ddbb585f6c1f2cb2c0e80fd8ebde31e12f101e2a68f53e91b52b2c` (manifest 1914 / 1914) |
| Stage inventory expected / actual | 42 / 42: 31 PASS_WITHIN_SCOPE, 11 REVIEW_REQUIRED, 0 FAIL / BLOCKED, not executed none, no retry | 28 / 28: 22 PASS_WITHIN_SCOPE, 6 REVIEW_REQUIRED, 0 FAIL / BLOCKED; only retry the designed ata_adverse control |
| Source suite nodes / pass / fail / skip | suite of record full2 (04:38–05:44): 7515 / 7264 / 0 / 251 declared; in Q1 7203 run + 262 NOT_RUN (251 declared + 11 HRS, private data withheld by design, passed in full2) + 50 real-data nodes excluded (passed in full2) | suite stages g1 / g4 / g6: declared skips and HRS only |
| Frozen kit (408) and real display | 408 / 408 real display, 16 native dialogs, 0 widget dialogs; N1 9 / 9; frozen_acceptance 408 / 408 in Q1 | frozen 408 / 408; native_dialogs 9 / 9 |
| ATA configured / frozen pilot | configured 429 / 429 + 15 subtests RECONCILED; frozen pilot 41 + 2, 32 GUI, 55 / 55 anchors | ata_adverse 10 / 10, ata_timeout 4 / 4, q2_recovery 30 / 30, portable_relocated PASS |
| Round decision | GO (G5 part B; every REVIEW_REQUIRED dispositioned: HRS NOT_RUN, Q2-POWER-ENV environment identity, declared skips, pf017 oracle-script R warnings with byte-identical outputs) | GO (path_long by-design typed refusal, Q2-POWER-ENV, declared skips, pf017 warnings) |

Network: monitored, not disconnected: 0 connections in Q1 (3934 samples) and Q2 (3081 samples); the monitor watches
the application, R and the ATA controller only (SX151-QUAL-OBS-03).

Developer-side evidence before qualification (not candidate qualification): red / green runs of every workstream;
full source suite on the integration tree 4a095b2 before the G5 fixes, 6691 tests, 0 failed, 251 declared skips;
historical binding of the v1.5.0 register tests verified on records tree 6cb4473 (20 passed, 1 skipped).

Performance: DEFERRED_OWNER_APPROVED (OWN-151-01), not a pass; no matched v1.4.0 → v1.5.0 → v1.5.1 run.
Offline: DEFERRED_OWNER_APPROVED (OWN-151-02), not a pass; no firewall-block round; a network monitor is never
reported as a disconnected run.

## 4. Physical and scope evidence
No person performs a physical session. Real-display evidence is the automated real-display kit run and the N1 native
dialog suite (OWN-150-06), reported as automated evidence: 408 / 408 on the real display with 16 native dialog
interactions and 0 Qt widget dialogs; N1 9 / 9. Installer, upgrade / rollback /
uninstall, physical display scaling, accessibility and clean-machine qualification stay deferred to v1.8
(INH-150-01), never PASS. Refused MI routes are unchanged (OWN-150-04); no scope was widened to unsupported MI models.

## 5. Gate scoring
| Gate | Scope | Exact candidate evidence | Exceptions | Decision |
|---|---|---|---|---|
| G0 | exact freeze / provenance | build `2d8f5fd`, src digest `cb880f61…`, all asset hashes bound (section 1) | — | REVIEW_REQUIRED |
| G1 | independent references, red / green fixtures | developer-side red / green; every cited test passed in the suite of record; kit 408 / 408; Q1 | OWN-151-03, INT-151-02, INT-151-04 | REVIEW_REQUIRED |
| G2 | integration, typed results, privacy, UI, consent | Q1; Q2; real display 408 / 408 and N1 9 / 9 | INT-151-01, INT-151-09 | REVIEW_REQUIRED |
| G3 | regression, history, migration, Q1 / Q2 | suite of record 7515 / 0 failed; ATA pilot and configured run; v1.5.0 public-2 verified | INT-151-06, INT-151-10 | REVIEW_REQUIRED |
| G4 | performance, resource / cancel, offline | PERF and OFFLINE DEFERRED_OWNER_APPROVED (OWN-151-01, OWN-151-02); resource / cancel / recovery in Q2 | OWN-151-01, OWN-151-02 | DEFERRED_OWNER_APPROVED (part), never PASS |
| G5 | distinct reviewer audit | part A GO-with-fixes on c26acd8 (`G5_partA_report.md`, SHA-256 `cfae2c0a376b54f503ab55ec11759d7a938cbb6be14a81a240a02a9b5825bafe`); six independent reviews of 2026-12-14 (source findings fixed in `2d8f5fd`); part B GO-with-conditions on the qualification of `2d8f5fd` (`G5_partB/REPORT.md`, SHA-256 `c2b2c69e705bcea25df5015c6a3eaab039463c26119f5904adddbdeb72237c4d`) | — | REVIEW_REQUIRED |
| G6 | final record and owner publication decision | this record; DRAFT release reviewed and published by the owner (Latest); ratified with conditions on 2026-12-14, INT-151-11 not ratified as-is, conditions outstanding | OWN-151-04; OWN-151-05; OWN-151-06 | REVIEW_REQUIRED (owner; never PASS while conditions are outstanding) |

The authoritative statuses are in `Gate_Register_v1.5.1.csv` (generated; a gate reads PASS only with evidence for
every stage it needs).

## 6. Decision (no signatures)
- All P0–P2 resolved: [x] — every P0–P2 finding is corrected; every cited test passed in the suite of record of `2d8f5fd`; Q1 / Q2 GO; status CORRECTED_PENDING_VERIFICATION until the owner's review
- No unapproved P3, no mandatory scope reduction: [x] with conditions — every P3 is corrected; the severity downgrades (INT-151-05) and the integrator defaults were ratified on 2026-12-14 (OWN-151-06) except INT-151-11 (not ratified as-is; privacy derivative outstanding) and INT-151-12 (not named; pending); conditions of INT-151-02, -04, -07, -08 and SX151-EVID-A02 are outstanding
- Two complementary rounds on the exact immutable candidate: [x] — Q1 and Q2 on `2d8f5fd`, raw attempts of the superseded candidates kept
- Technical recommendation: [x] GO for owner review (G5 part B: GO-with-conditions; its conditions: P2-1 records named the superseded build, corrected here; tag and assets on `2d8f5fd`; owner ratifications; PERF / OFFLINE stay DEFERRED_OWNER_APPROVED) [ ] publication — not the developer's decision
- Owner review: the candidate was returned for owner review as a DRAFT release (OWN-151-04) and published by the owner as the Latest release on 2026-12-14 (OWN-151-05); ratification on 2026-12-14 (OWN-151-06): accepted / conditionally accepted as listed above, INT-151-11 not ratified as-is; INT-151-12, SX151-PRIV-OBS-01, SX151-KL-01 and SX151-KL-02 still pending (owner). The owner does not sign this record.

No public release on an incomplete record. Any material change after freeze requires refreeze and the applicable
cumulative qualification; no post-acceptance rebuild, relabel or repack.

## 7. Record history (post-publication reconciliation)
| Record version | Date | Decision line | Where |
|---|---|---|---|
| 1.0 | 2026-12-14 | "**Current decision: HOLD — candidate returned for owner review.**" (final record for owner review; the commit of the publication, `3dab75f`, added the publication sentence and kept HOLD) | git history: `17a849a`, `3dab75f` (branch `dev/v151`) |
| 1.1 | 2026-12-14 | PUBLISHED (Latest, OWN-151-05) and ratified with conditions (OWN-151-06); INT-151-11 not ratified as-is | this version (v1.6.0 closeout workstream; records only, no rebuild, no change of any published asset) |

Actual dates: candidate build `2d8f5fd` and qualification Q1 / Q2 on 2026-12-14; GitHub DRAFT release per OWN-151-04
(decided 2026-12-13); publication as Latest at 2026-12-14T18:15:10Z (OWN-151-05); owner ratification and closeout
directive 2026-12-14 (OWN-151-06). Reconciliation is records-only: the tag, the published assets and their SHA-256
values are unchanged (re-verified from the release on 2026-12-14, `docs/v1.6.0/closeout/BASELINE_VERIFICATION.md`). The
reviewers named in this record remain developer-side fresh-context AI reviewers and the closure audit is a separate AI
review project: not independent human certification.
