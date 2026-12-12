# StatExplore v1.5.0 — Final release acceptance checklist
Prepared 2026-12-12 (skeleton) | Target: stable portable Windows x64 | **HOLD — qualification of the exact frozen
candidate has not run.**

This is a working checklist, not a certification. Binding sources: the v1.5.0 consolidated handoff (00–13, revision
1.0), the owner decisions (`decision_register_v1.5.0.csv`), the accepted Rev4 / ATA requirements and the v1.4.0
records. There is **no independent human reviewer**: the qualification is operated by an AI operator agent and reviewed
by a separate fresh-context AI review agent, both working for the developer. Acceptance and publication are a
delegated authorization under OD18 / OD26, not an owner signature. Every `@@PENDING:<name>` is filled from actual
evidence; an unticked box is not done.

## A. Intake and exact identity
- [ ] Private delivery includes the exact stable-labelled `1.5.0`, source, portable, acceptance kit, ATA kit, Permanent Fixtures v0.17.0 (private and public derivative), qualification runner `1.0.0-F150.0`, evidence ZIP, SHA256SUMS, build provenance, runtime / dependency / license inventory, release notes and registers. — @@PENDING:intake
- [ ] Ancestry from v1.4.0 `fa919a9` reviewed; source clean; source digest and hashes recomputed independently. — @@PENDING:ancestry_check
- [ ] Handoff matrices 06 / 07 / 08 completed with actual ids, exact test node ids, evidence and dispositions (`method_coverage_v1.5.0.csv`, `requirements_traceability_v1.5.0.csv`, `mi_route_matrix_v1.5.0.csv`); every cited node exists (`tests/test_v150_docs.py`). — registers generated; candidate-bound outcomes @@PENDING:suite_counts
- [ ] Runner, kit / ATA contracts and source roster pinned and bound to the candidate (`BINDING_F150.json` has no `@@UNBOUND` placeholder); inherited cases, tolerances and historical records preserved. — @@PENDING:binding
- [ ] Carry-forward items reconciled with red / green evidence: F140-OD-01, F140-AUD-T01, F140-QUAL-01 (P4 monitoring, OWN-150-05), F140-QUAL-04. — red / green recorded in `defect_register_v1.5.0.csv`; candidate evidence @@PENDING:carry_candidate

## B. G0–G6 (cumulative)
| Gate | Required exit / evidence to attach | Status |
|---|---|---|
| G0 | Exact build, baseline, ancestry, immutable identities, provenance and pins | NOT_RUN — @@PENDING:g0_evidence |
| G1 | Scientific estimand, native independent oracle, pooling / df / scale, precision, teaching / math / educational R, new methods | NOT_RUN — @@PENDING:g1_evidence |
| G2 | Integration, typed results, registry, plots, education, UI, ownership, privacy / consent, supported / refused routes | NOT_RUN — @@PENDING:g2_evidence |
| G3 | Regression, history and replay, Q1 / Q2 complete, adverse controls, migration | NOT_RUN — @@PENDING:g3_evidence |
| G4 | Portable Windows, performance, resource / cancel, offline, deferred physical / install scope | NOT_RUN — @@PENDING:g4_evidence |
| G5 | Fresh-context technical source and raw evidence review; traceability complete; no fake independence | NOT_RUN — @@PENDING:g5_evidence |
| G6 | Conditional delegated acceptance and publication authority; final record; all mandatory decisions | NOT_RUN — delegated authorization (no owner signature) @@PENDING:g6_evidence |

## C. ATA-G0–G6 (additional, not interchangeable)
| Gate | Required exit / evidence to attach | Status |
|---|---|---|
| ATA-G0 | Accepted baseline and versioned adapter / runtime / fixtures / contract identities (adapter 0.10.0, `ATA-CONTRACT-1.9.0`, runtime pin bound at build) | NOT_RUN — @@PENDING:ata_g0_evidence |
| ATA-G1 | Reference case contracts (ATA-216 … ATA-219 + inherited), mapping, oracle, gap dispositions | NOT_RUN — @@PENDING:ata_g1_evidence |
| ATA-G2 | Controller / worker / extraction / comparison units and adverse evidence; no mock substitution | NOT_RUN — @@PENDING:ata_g2_evidence |
| ATA-G3 | Fresh A1 on the exact frozen candidate | NOT_RUN — @@PENDING:ata_g3_evidence |
| ATA-G4 | A2 workflows, NC / W traceability, integrated routes | NOT_RUN — @@PENDING:ata_g4_evidence |
| ATA-G5 | A3 Windows GUI / native and A4 performance / portable / offline; deferrals disclosed | NOT_RUN — @@PENDING:ata_g5_evidence |
| ATA-G6 | Versioned handoff, complete evidence, review, delegated authorization; no overwritten baseline | NOT_RUN — @@PENDING:ata_g6_evidence |

## D. Two complementary rounds on the same exact candidate
- [ ] Q1 broad qualification (35 stages): full pinned source suite, native oracles (PF042–044, PF086–PF104), all MI / teaching / educational R routes, kit and ATA, historical reader / replay, adaptive precision, negative controls. — @@PENDING:q1_result
- [ ] Q1 reviewed before Q2; archived with raw failures. — @@PENDING:q1_review
- [ ] Q2 complementary round (26 stages): interruption / recovery / timeout, partial imputation / fit budget, corruption / tamper, old SXP migration, process death, stale context / consent, native dialogs, privacy, relocation / long paths, educational code guards, leakage, simulation limits, RNG streams and m extension, storage stress; repeat of F140-QUAL-01 stress and the native-dialog harness. — @@PENDING:q2_result
- [ ] Identical source / portable / exe / R / runtime / fixture pins in Q1 and Q2. — @@PENDING:q1_q2_identity
- [ ] Matched performance v1.4.0 stable vs v1.5.0 in the owner's idle window (OWN-150-02): 1 warm-up + 10 interleaved pairs, thresholds unchanged, MI / teaching budgets calibrated before timing. — @@PENDING:perf_result
- [ ] V15-PF17 (PF102) 500-replicate calibration run with Monte Carlo uncertainty, design = pinned design.json (V150-PF-02 corrected; INT-150-14 pending ratification); new-workload performance design INT-150-15. — @@PENDING:pf17_result

## E. Real display, offline and defect closure
- [ ] Kit `SX-ACC-1.5.0-1` on the real display: 396 / 396, "0 Qt widget dialog interaction(s)"; N1 9 / 9; B2 / B3 without 0xC0000005 (F140-QUAL-04). Automated real-display evidence, not a person's physical session (OWN-150-06). — @@PENDING:real_display_result
- [ ] Operator steps 2.1–2.13 of `manual_acceptance_v1.5.0.md` with redacted screenshots / logs. — @@PENDING:operator_steps
- [ ] Offline run with the temporary firewall block of the portable exe, `Rscript.exe`, `Rterm.exe` and `R.exe` (OWN-150-01, OWN-150-07); rules removed and verified. — @@PENDING:offline_result
- [ ] Every A7 run of the frozen kit / Q1 / Q2 monitored for F140-QUAL-01 (P4); any recurrence investigated with the redraw log. — @@PENDING:a7_monitoring
- [ ] Open items fixed or dispositioned before freeze: V150-TEACH-OBS-01, V150-MIGUI-02 (V150-PF-01, V150-PF-02, V150-PF-03, V150-A08-01, V150-TEST-01 corrected, pending verification). — @@PENDING:open_items
- [ ] Privacy scan of every public asset including nested archives; the PF v0.17.0 public derivative verified against the private originals (OWN-150-08). — @@PENDING:privacy_scan

## F. Scope dispositions
- [ ] Refused conditional MI routes reasoned and traceable; MI-R12 / R13 / R14 / R20 refused by owner decision OWN-150-04; AMD + MI refused under OD09 (MI-R18, MI-R19). — `mi_route_matrix_v1.5.0.csv`
- [ ] Integrator defaults INT-150-01 … INT-150-10 ratified by the owner or changed; educational code NOT_AVAILABLE list INT-150-11 reviewed. — @@PENDING:owner_ratification
- [ ] v1.8 deferrals recorded as deferred, never PASS (INH-150-01); v1.4 waivers not reused (INH-150-02). — `decision_register_v1.5.0.csv`

## G. Acceptance and release
- [ ] Run register filled for every run (`RUNS`); capability register and `rev4/` crosswalks re-verified by the full run of record (PENDING:FULL_SUITE until then). — @@PENDING:run_register
- [ ] Registers complete and regenerated with the imported evidence (`python docs/v1.5.0/make_registers.py --junit … --label …` after filling `QUAL`); release gate row REL-G1 not BLOCKED; zero open P0–P2; no unapproved P3. — @@PENDING:registers_final
- [ ] Technical GO by the AI agents working for the developer on the exact immutable candidate (no independent human reviewer); delegated authorization under OD18 / OD26 recorded in `Final_Acceptance_Record_v1.5.0.md` §6 (no owner signature). If not satisfied: HOLD. — @@PENDING:technical_recommendation
- [ ] Publish exactly the accepted portable and the source / tag / kits / runner / fixtures / evidence / `SHA256SUMS.txt`; no rebuild, repack or metadata edit; verify the downloaded public portable SHA-256 against the accepted hash and the tag against the build commit. — @@PENDING:public_hash_match
