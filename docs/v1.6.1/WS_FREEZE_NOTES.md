# Workstream freeze — v1.6.1 freeze and qualification, PHASE A (developer side)

Branch `v161/freeze` from `dev/v161` dddb021, worktree `E:\sx_v161_freeze`. Scope of phase A: everything that must
exist before the build commit. **No build, no build commit, nothing pushed / tagged / published.** Scratch and evidence:
`E:\sx_v161_work\freeze\`. Phase B starts only on the integrator's message.

## 1. What phase A delivers

| Item | Files | Notes |
|---|---|---|
| Version 1.6.1 (stable-label rule) | `src/statexplore/__init__.py` (1.6.1, `__candidate__ = None`), `pyproject.toml`, `packaging/statexplore.iss` | candidate label only in `_build.json` / tag per lessons; `_build.json` rules of v1.6.0 unchanged (`packaging/build.py`) |
| Version successor rules | `tests/test_b2_kit.py`, `test_b3_docs.py`, `test_b3_kit.py`, `test_f140_docs.py`, `test_f140_kit.py`, `test_pb_acceptance.py`, `test_v150_docs.py` (+ Q08: tagged downloads of the latest published version while 1.6.1 is private), `test_v160_prefreeze_release.py`, `docs/v1.4.0-beta.3/make_registers.py` (SUCCESSOR_READMES) | same pattern as 0eb17c6 (v1.6.0): the accepted set grows by the successor; every inherited assertion keeps its subset |
| Kit contract SX-ACC-1.6.1-1 | `src/statexplore/acceptance/contract.py` (X161 inventory, order, case fixtures, docstring 495 / 12), `cases_v161.py` (new), `cases.py` (registration), `packaging/acceptance_kit/README.md`, `Run_Acceptance.cmd`, `Run_Acceptance.ps1` | INT-161-02; kit contract files are in `src/statexplore/acceptance` (allowed by the brief: kit contract); no application behaviour changed |
| Kit successor rules | `tests/test_a5_acceptance.py`, `test_a6_ata.py`, `test_a7_acceptance.py`, `test_b2_kit.py`, `test_b3_kit.py`, `test_b3_docs.py`, `test_f140_docs.py`, `test_f140_kit.py`, `test_pb_acceptance.py`, `test_v140a1.py` (aud136_03: + 495), `test_v150_kit.py`, `test_v151_kit.py`, `test_v160_kit.py`, `test_v160_kit_fq160.py` (F160 rule applied to the SX-ACC-1.6.0-1 tables; binding test uses the byte copy `tests/fixtures/v161/contract_SX-ACC-1.6.0-1.py` = `3b4309b:src/statexplore/acceptance/contract.py`, SHA-256 cbd4a4f5…) | X161 named and excluded like V16 / X151 before it; no inherited assertion edited otherwise |
| New kit tests | `tests/test_v161_kit.py` (identity: digest of the 3b4309b tables `4fa01f9a…` reproduced without X161; 483 + 12 = 495; pins unchanged; audit pins = handoff text; oracle on the hand examples; kit texts), `tests/test_v161_kit_cases.py` (X161 from source + 3 red controls) | |
| ATA adapter 0.11.1 | `qa/ata_adapter/**` (adapter / review / runtime / launcher / README / tests incl. new `test_v0111.py`), `tests/test_a6_ata.py` (version line), `tests/test_b2_fix.py`, `tools/ata_configured/*.bat` | INT-161-01; contract ATA-CONTRACT-1.10.0 byte-identical (pinned to 3b4309b hashes in test_v0111); runtime rule CANDIDATE_INVENTORY_1.6.0 unchanged; controller digest 0.11.1 (source) `50897e9d7bec6d7233ac0f66dfcf04134c3c67c20aa3fb53b923ce9ed7482cf5` (0.11.0: d4fda1f6…); v1.6.0 archives → `--legacy`: source pilot `1a761627…64e3`, frozen `35db7515…a40a`, killed `1ea4e058…87f1` |
| Runner FQ161 1.0.0-F161.0 | `tools/fq161/` (`f161_rules.py`, `port_f161.py`, `mk_runner_f161.py`, generated `bind_f161.py` / `roster_freeze_f161.py` / `mk_suite_of_record_f161.py` / `check_junit_f161.py` / `mk_declared_skips_f161.py` / `f161_offline.py` / `offline/SX161_Offline_Firewall.ps1` / `perf_round_f161.py` / launchers, `contracts/offline_f161.json`, `inherited/acceptance_f160.json` sealed SX-ACC-1.6.0-1 a95b7aa8…, `mk_offline_rehearsal_f161.py`), `tests/test_v161_kit_fq161.py` | INT-161-05; details §3 |
| Perf protocol | `tools/perf_protocol_v161_rev1.json` (PERF161-REV-1), `tools/perf_protocol_v161_rev1_opt_v160.json` (optional v1.6.0 block); spec templates `E:\sx_v161_work\freeze\perf\perf_spec_v161_TEMPLATE.json`, `perf_spec_opt160_TEMPLATE.json` | §4 |
| Records | `docs/v1.6.1/DECISIONS_v1.6.1.md`, `make_registers.py` → decision / defect / Gate / Run registers + `requirements_traceability_v1.6.1.csv`; `make_capability_register.py` → `capability_register_v1.6.1.csv`; `RELEASE_NOTES_v1.6.1.md` (DRAFT); `manual_acceptance_v1.6.1.md`; `OWNER_ATTENDED_STEPS.md` (DRAFT, placeholders `@@…@@`); `README.md` | §5 |
| Records tests | `tests/test_v161_records.py` (REL161: version, README, release notes, registers stale-check + G4 PENDING_OWNER + nothing transferred, 703 released rows carried, capability register --check) | |

## 2. Kit case X161 (12 checks, no R, no fixture, no measurement)

`src/statexplore/acceptance/cases_v161.py`. Expected values are independent of the code under test: the audit's own
stated expectations (pinned `AUDIT_001` / `AUDIT_002`, the audit's `reproduce.py` data) and `_oracle`, a brute-force
count over plain tuples (no pandas, no application code), extended over the test oracle with ties, duplicate cells and
conflicting persons (R1-F6). Checks: `X161.inspect.aud001_example`, `.aud002_nested_declared`, `.duplicates_conflict`
(OWN-161-04 rule as a closed-form table), `.missing_and_outcomes` (incl. the new missing-visits meaning and filtered
rows), `.oracle_grid` (300 random datasets, seeds 16101 / 16102, nested and not), `.ambiguous_key` (R1-F3);
`X161.time.nonfinite_refused`, `.nonnumeric_refused`, `.downstream_refused` (inspector, long → wide, wide → long
declared times), `.valid_controls` (incl. R1-F2); `X161.visit.text_ordered` (R1-F1: `import_file` of a text visit CSV,
pd.NA); `X161.gui.inspector` (real MainWindow, the Mixed & Longitudinal Models page's `_inspector` slot opens the modal
dialog, a timer drives the real widgets and the Inspect button; audit counts and the infinite-time refusal read from the
dialog).

Evidence: green from source 12 / 12 PASS, `contract.verify` satisfied (`E:\sx_v161_work\freeze\redgreen\x161_green_src.txt`);
**red on the v1.6.0 source 12 / 12 FAIL** (copy of the v1.6.0 `src` + `cases_v161.py`;
`redgreen\x161_red_v160src.txt`, runner `scr\runx161_red.bat`). Red controls in `test_v161_kit_cases.py`: finite-time
check removed → exactly the 5 time / GUI checks fail; row-metric label dropped → only aud001 fails; row-based persons /
eligibility → aud001 and the grid fail. The kit of record must run X161 on the frozen exe on the real display (phase B).

## 3. Runner FQ161 (summary of the design)

- Inherited body: the same published v1.5.1 runner ZIP (9a83d3fe…) assembled by the unchanged `tools/fq160/mk_runner.py`
  (F160 overlay), then ported to F161 by `port_f161.py` (name replacements + exact-match patches; `--check / --write /
  --diff`). Neither the privacy derivative nor the private bound v1.6.0 runner is used.
- Reused byte-identical: `tools/fq160/f160_rules.py`, `mk_runner.py`, `port_f160.py`, `sx_bench_frozen.py`, `perf_block.bat`,
  `perf_newwl_v160.py`, `perf_new_block.bat`. Generated F161 copies are checked byte for byte by a test.
- All F160 runner defects 1-10 are in the fq160 sources at dddb021 (5, 8, 9, 10 pinned by a test). One new defect found
  and fixed while porting: `bind seal` would have kept writing `_f160_sha256` keys (binding could never reach BOUND).
- Stages: F160 unchanged + `v161_aud160`, `v161_trace`, `v161_kit`, `v161_pf`, `v161_records`, `v161_other`; Q1 69 stages
  (+7), Q2 42 (+2: `pf019`, `q2_v161_aud160`). Acceptance rule: sealed SX-ACC-1.6.0-1 + X161 ids in order (495 / 12).
  ATA reference 0.11.1, configured suite ≥ 447 testcases. Perf / offline REQUIRED (a DEFERRED value is refused).
- PF v0.19.0: `PF019_SHA256 = None` (marked placeholder); `pf019` stage BLOCKED and `bind_f161.py hashes --pf019`
  refused until the pf workstream merges and the pins are set **before the build commit**.
- Long-path lesson: the runner refuses (BLOCKED) a root longer than 20 characters; target root `E:\sx161fq`.
- Offline contract `offline_f161.json`: same method as v1.6.0 + kit topic `aud160_inspector` (= X161); 9 placeholders
  (candidate block, ps1 SHA-256, program list, kit id / folder) bound from the candidate. A1 rehearsal contract
  `E:\sx_v161_work\freeze\offline\rehearsal_contract_v160_f161.json` (68cfa410…; official v1.6.0 bytes, status REHEARSAL).

## 4. Performance (PERF161-REV-1) and baselines

v1.6.1 replaces v1.6.0 as the candidate of the four-version comparison; every workload, count, threshold and rule of
PERF-REV-1 / -2 unchanged; optional separate v1.6.0 block (`perf_protocol_v161_rev1_opt_v160.json`), never part of G4.
Baselines verified 2026-12-17 against the official sums (all MATCH): v1.4.0 portable 1d997e3e… / kit 6d118e1a…; v1.5.0
3066a069… / 786fbb7f…; v1.5.1 589c0f8c… / 4e284cac…; v1.6.0 92c336a7… / 9aa72e7a… (`E:\sx_v160_work\publish\assets\SHA256SUMS.txt`);
published v1.5.1 runner 9a83d3fe…. Sums files unchanged since the v1.6.0 session init.

Inspector re-measure (R1-F5 follow-up; developer figures, best of 3, not evidence; one run overlapped a light assembly
job): 200k clean rows, 1 value 2.422 s (v1.6.0) → 2.858 s (+18 %); 200k, 2 values nested 2.563 → 3.159 s (+23 %);
perf workload SC-W02 full-size inspect (1M rows) 7.368 → 8.832 s (+20 %), `absent_cells` 0 in both. Only SC-W02 calls the
inspector and it is smoke-only under PERF-REV-2: no timed G4 workload is affected. Disclosed in the release notes.

## 5. Records

- Decisions: OWN-161-01..04 (owner, as relayed; the owner's wording is not in the repository) + INT-161-01..06
  (proposals). Every v1.6.0 decision carried; OWN-160-01..25 marked re-confirmed (OWN-161-02); INT-160-01 / -02 stay
  proposed.
- Defects: AUD160-001..003 P2 (OWN-161-03), FIXED_PENDING_QUALIFICATION; R1-F1 P2 (review severity; pre-existing since
  v1.6.0; fixed 5796482), R1-F2 / -F3 P3 fixed, R1-F4..F6 P4 closed (fixed / disclosed / accepted residual); errata
  ERR161-01..07 from the trace notes; every v1.6.0 row carried with its kind.
- Gates: G0–G6 NOT_RUN / PENDING except **G4 PENDING_OWNER**; informational row G08 (SCOPE_ONLY, no gate).
- Runs: developer-side runs of v1.6.1 (never qualification); qualification runs PENDING (owner runs PENDING_OWNER,
  incl. the optional v1.6.0 block and the A1 rehearsal); the v1.6.0 Q1 attempts 1 / 2 / 3 as HISTORY_V160 (erratum).
- Traceability: 703 released rows carried byte-for-byte except `test_node_ids` of 11 rows where a trace-investigation
  candidate genuinely covers the route (X02 ×2, X03 ×2 (+ the v1.6.1 records / trace tests for X03.records_reconcile),
  I04 ×3, F03, P02, I03, R01; `v161_change` names the source); X04.offline_no_network deliberately NOT mapped (logic
  tests are not offline evidence); X02.backlog_p4 NO_EVIDENCE_FOUND; + 5 new D03 rows for AUD160-001 / -002 / -003, R1-F1
  and R1-F2 / -F3. Dry run of `tools/trace161` with the v1.6.1 matrix and registers on the **v1.6.0** SoR (tool
  compatibility only, not evidence): `E:\sx_v161_work\freeze\trace_dry_v161matrix_v160sor\` — 589 ALL_PASS, 101
  REFUSAL_VERIFIED, 8 GATE, 4 PARTIAL, 6 NO_TEST_EVIDENCE (X02.backlog_p4 + the 5 new rows, whose nodes do not exist in
  the v1.6.0 SoR), 1 disposition mismatch (I04.refuse.reiter_domain: free-text id, ERR161-01), G08 no gate record.
- Capability register: generated from the live code with the unchanged v1.6.0 generator; every row "unchanged since
  v1.6.0" except the notes on d03.reshape.invalid_spec / d03.time.equidistant_substitution / d03.keys.ambiguous_nesting
  and the errata on v02.validation.clmm / mmrm; + row `reason:reiter_domain` (ERR161-01). v1.6.1 adds no capability.

## 6. Tests run (phase A; developer-side, not qualification)

| Run | Scope | Result | Log |
|---|---|---|---|
| k161c | `test_v161_kit_cases.py` | 5 passed | `E:\sx_v161_work\freeze\k161c.log` |
| ra1 | `test_v161_kit`, `test_v161_records`, `test_v160_kit`, `test_v151_kit`, `test_v150_kit`, `test_f140_kit`, `test_b3_kit`, `test_b2_kit` | 63 passed, 2 failed (README id spelling; OWNER_ATTENDED_STEPS not yet written) → fixed, re-run in ra4 | `ra1.log` |
| ra2 | `test_a5_acceptance`, `test_a6_ata`, `test_a7_acceptance`, `test_pb_acceptance`, `test_b3_docs`, `test_f140_docs`, `test_v150_docs`, `test_v160_prefreeze_release` | 81 passed, 9 declared historical skips, 1 failed (Q08 tagged downloads) → successor fixed, re-run green (ra3) | `ra2.log`, `ra3.log` |
| ra4 / ra5 | `test_v161_records`, `test_v161_kit`, `test_v160_kit_fq160` (+ `_bind`), `test_v161_kit_fq161`, `test_v160_prefreeze_release`, `test_v161_trace`, `test_v161_aud160` | 93 passed, 1 failed (F160 rule test: X161 in the inherited case-fixture table) → fixed; `test_v160_kit_fq160` 14 passed | `ra4.log` |
| ra6 | `test_v140a1`, `test_b2_fix`, `test_b2_ata`, `test_v160_ifix_docs`, `test_v160_ifix_round3` | 158 passed | `ra6.log` |
| ata111a / b | `qa/ata_adapter/tests`; `test_a6_ata`, `test_b2_fix`, `test_b2_ata` | 235 passed / 220 env-gated skips; 79 passed (1 failure was the kit successor line, fixed and green in ra2) | `E:\sx_v161_work\freeze_ata111a.log`, `freeze_ata111b.log` |
| fq161 | `test_v161_kit_fq161.py`; `test_v160_kit_offline` + `test_v160_kit_perf` | 15 passed; 122 passed | `E:\sx_v161_work\freeze\logs\fq161_tests_3.txt`, `offline_perf_inherited.txt` |

Not run in phase A: the full suite (that is the suite of record on the frozen tree, phase B), the ATA configured suite
and the legacy-0.11.0 replay (need the v1.6.1 build), `build_inventory.py` on the real portable.

## 7. Phase B sequence (on the integrator's message)

1. Merge state check: pf workstream merged? If yes, set `PF019_SHA256` / `PF019_PUBLIC_SHA256` in `f161_rules` (and the
   v161_pf stage files) BEFORE the build commit; otherwise build with the marked placeholders (pf019 BLOCKED, PF130 bind
   later = a runner-only change, disclosed).
2. Build commit (records preset: `src_digest` of the build tree where a docs test needs it — lesson v1.5.1), committed
   clean; build checkout created with **Windows git, `core.autocrlf=false`**, `STATEXPLORE_BUILD_DIR` on E:; build;
   check `_build.json` (version 1.6.1, candidate null, clean, commit = intended SHA); `--selftest --full`; compare the
   built tree with the v1.6.0 portable (only expected files differ).
3. ATA: runtime inventory = INVENTORY_PIN_160 on the real build (`build_inventory.py`); candidate-source / frozen / killed
   pilots (adapter 0.11.1); legacy replay of the three 0.11.0 archives.
4. Freeze roster + declared skips (F160-SKIPS/1; the two new env-gated runner tests need declarations if their private
   inputs are absent in the clean extract), suite of record from the clean source ZIP extract — launched DETACHED
   (`powershell Start-Process`), monitored without busy polling, one heavy job at a time.
5. Kit on the real display (`Run_Acceptance.cmd <exe> -RealDisplay`, 495 / 495, 0 widget dialogs) + `-NativeDialogs`.
6. Configured ATA (`run_configured_suite.bat`, ATA_REQUIRE_FROZEN=1, incl. test_v0111).
7. Assemble FQ161 at `E:\sx161fq` (`mk_runner_f161.py`), bind (hashes, provenance incl. 3b4309b ancestry, inventory,
   acceptance, ata, groups, offline) + seal (perf stays open until the owner's run).
8. Q1 (detached), triage; evidence pin; Q2 (detached) on the same bytes.
9. Trace re-run on the v1.6.1 SoR (`--matrix docs\v1.6.1\requirements_traceability_v1.6.1.csv --registers docs\v1.6.1`)
   → `docs/v1.6.1/qualification/trace_v161/`.
10. PF130 bind (the candidate's gate evidence into PF v0.19.0 per the pf workstream).
11. Fill `OWNER_ATTENDED_STEPS.md` (`@@…@@`: commit, hashes, paths, audit / perf Python, spec files), developer B0 init of
    `G4_v161` (and O0 if the owner wants the optional block), the A1 rehearsal contract re-check; send to the owner.
12. Records from bound evidence only (registers, release notes identity / qualification tables, README), release
    assets + `SHA256SUMS.txt`, evidence privacy derivative, identifier / privacy scan (nested ZIPs, positive control).
    No push / tag / release.

## 8. Open items and questions

1. **INT-161-01..06** need owner ratification (ATA bump, kit successor, R1 dispositions, traceability mapping, runner /
   perf revision, release mode / G4 handling).
2. **R1-F1 severity** P2 is the reviewer's; owner ratification requested (it is fixed, so no open P2 either way).
3. **PF v0.19.0** pins are placeholders; the pf workstream must merge before the build commit or pf019 stays BLOCKED.
4. **Optional v1.6.0 baseline**: two-artifact v1.6.0 vs v1.6.1 session (~3 h) or the existing v1.6.0 four-version
   session `G4_v160` (~6.6 h) — owner's choice, or none.
5. **Runner root limit** of 20 characters (enforced BLOCKED) — acceptable?
6. The new-workload driver keeps its internal host folder label `host_v160`; identity is the exe SHA-256 in every
   record (stated in PERF161-REV-1). Acceptable?
7. **G08** (roadmap boundary v1.8) has no decision id: confirm the v1.8 deferral decision or name it.
8. **Errata needing application changes** (not in this corrective scope; proposed for a later release): a typed id for
   `reiter_domain` (ERR161-01); the CLMM / MMRM refusal texts (ERR161-02); dependency guards for the two auditor tests
   (ERR161-07, test hygiene).
9. **X02.backlog_p4** has no evidence; owner: test, waive or re-scope. Family-level mapping of the other rows: accept
   or require route-specific nodes (WS_TRACE_NOTES question 1).
10. **OWN-160-23** was the v1.6.0 G4 deferral; for v1.6.1 G4 is PENDING_OWNER (INT-161-06). Owner to confirm.
11. Two new FQ161 tests read private inputs (`SX_F151_RUNNER_ZIP`, `SX_F160_OFFLINE_SEALED`); in the clean SoR extract
    they need predeclared ENV_PRIVATE skips (or the inputs on the SoR env).

## 9. Phase B (superseded): freeze attempts 1 and 2

Branch `v161/freeze` (local only, never pushed; see section 10). Results kept as evidence under a superseded label;
nothing of them is transferred to the frozen candidate of section 11.

| Attempt | Build | Outcome | Evidence |
|---|---|---|---|
| 1 | b3598f1 | suite of record NOT_RECONCILED: 9790 PASS, 1 FAIL (FREEZE161-01: `test_PF019_verifier_R_step_pinned_libs_and_failure` resolved R libraries only from the developer checkout; fixed in the test) | `E:\sx_v161_work\freeze\superseded_attempt1_b3598f1\` |
| 2 | 33d9509 | full chain: SoR RECONCILED (9791 PASS, 265 declared skips), kit 495 / 495 + N1 9 / 9, ATA pilots 49 + 2 / 32 GUI, configured ATA 455 + 15, Q1 51 PASS_WITHIN_SCOPE / 17 REVIEW_REQUIRED, Q2 33 / 8, PF130 bound, PF v0.19.1 built, assets staged; the staging scan found the developer machine's host name in the PF128 fixture JUnit inside the source ZIP and the PF public-1 archives (FREEZE161-02) -> superseded | `E:\sx_v161_work\freeze\superseded_attempt2_33d9509\` (incl. `sx161fq_runner`, `publish161`, `perf_G4_v161`), build `E:\sx_v161_build_33d9509` |

The G5 fresh-context review of 33d9509 (`qualification/G5_REVIEW.md`, verdict GO for the application change, no P0-P2)
and its disposition table are in `docs/v1.6.1/qualification/G5_REVIEW.md`; G5-01/02/03/05 were fixed on dev/v161
(a1a0182, red 11 failed on dddb021 / green 41 passed), G5-06/07/08 in the records, G5-04 disclosed, G5-09 accepted.

## 10. Phase C: privacy fix (FREEZE161-02) and re-freeze

**History rewrite.** `v161/pf2` = 4ed30ec..v161/pf rewritten (git filter-branch --tree-filter in a scratch clone): in
every commit each file under `tests/fixtures/v161` that carries a `hostname=` attribute (the PF128
`native_results/junit.xml`, and in one early commit an archived run copy of it) gets the neutral value `REDACTED-HOST`
and loses the UTC offset of its timestamp; every manifest / record line that hashed such a file was updated in the same
commit (PF128 `SHA256SUMS.txt`, one archived run record). Checks: `git log -i -S<host name> 4ed30ec..v161/pf2` empty
and a case-insensitive grep of every rewritten tree (9 commits) for the host name: 0 hits. Two commits follow on pf2:
the extended privacy gate in the PF builds, and the PF v0.19.0 re-cut with new pins. The old local branches `v161/pf`
and `v161/freeze` are kept unchanged, local-only, and are never pushed.

**PF v0.19.0 re-cut** (same label, new bytes; the first cut was never published and is withdrawn): private
`269f2d378453a22df3feb30a43788de757cc57bc2b1f35ea55ad436e30569128`, public-1
`f706523e5717144e6ca08f3d5c2bb4e67ae6550d5b762e6fb3c2a60f4c6f6d7a`; withdrawn cut private `3b521b36…df49791`,
public-1 `38c11d34…f3d71f3` (kept privately in `E:\sx_v161_work\pf019\withdrawn_cut1_privacy\`). The 1486 v0.18.0
members are byte-identical; exactly 4 members differ from the withdrawn cut (the junit, PF128 `SHA256SUMS.txt`, the
campaign inventory, the complete manifest); two rebuilds byte-identical; identifier gate and extended host gate PASS.

**Extended privacy gate** `tools/v161_privacy/host_gate.py` (one scanner authority with
`tools/v160_closeout/scan_identifier.py`): the host name (from the runtime environment), the user name in path form and
the USERPROFILE path, any `hostname=` attribute other than `REDACTED-HOST`, identity e-mails; raw / UTF-16 / compressed
streams / nested ZIPs, and `--git <repo> --range` over every blob added or modified and every commit message. Values
are never written or printed. Self-test (10 cases + allow rules) and `tests/test_v161_pf019_privacy_gate.py` (a planted
host name in a junit.xml nested twice in ZIPs is caught, REDACTED-HOST passes, user path / e-mail / allow rules, git
history keeps an old blob). The PF builders now run it on the public derivative (`tools/pf018/build_pf018.py run_gate`,
refuse on any hit). Declared synthetic residuals: `tools/v161_privacy/allow_synthetic.txt` (reviewed; a declared line
without a hit fails).

**v161/freeze2** from dev/v161 a1a0182: merge of v161/pf2; replayed (cherry-pick -x) phase A (version / kit, ATA
0.11.1, FQ161, records), the PF019 pins (then updated to the re-cut), the FREEZE161-01 test fix + PF v0.19.1 builder,
the FREEZE161-03 privacy-derivative fix and its test; Phase C records (G5 review + dispositions, registers, release
notes, INT-161-07, `tools/trace161/route_annotations_v161.csv`). Not carried: the build commits' evidence, the PF130
binding and PF v0.19.1 pins bound to 33d9509, the 33d9509 records. Pre-build history scan of 3b4309b..v161/freeze2
with the extended gate: PASS (3397 items, 4 declared synthetic `hostname=` residuals).

## 11. Attempt 3 results (frozen candidate e23cff2)

Build `e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69`; portable `6a86f9a0...`, exe `0a527870...`, source `9ead5e0e...`, kit
`48b6e43a...`, ATA kit `59c21b77...`. Results are in the Run register (bound to this commit only).

- Suite of record: the first launch was interrupted by host memory exhaustion (MemoryError in suite_g4, access
  violation in suite_g5; kept in `sor/interrupted1`). This is an environment failure, recorded, not waived; the identical
  generated suite was relaunched in full alone and is RECONCILED (10071 nodes, 9806 PASS, 0 FAIL / ERROR / NOT_RUN).
- B0 perf init: the first try hit a MemoryError while the suite ran (kept as `b0_partial_memoryerror_*`); re-run alone,
  exit 0, with the interpreter named in OWNER_ATTENDED_STEPS.md.
- Kit 495 / 495 real display, N1 9 / 9; configured ATA 455 + 15 subtests; FQ161 bind + seal; Q1 50 PASS_WITHIN_SCOPE +
  18 REVIEW_REQUIRED, Q2 33 + 8, 0 FAIL / BLOCKED; PF130 bound, PF v0.19.1 private `a0b17d28...`, public-1 `c6ed26c9...`.
- Staging: the first staging run failed at the evidence step (stale runtime-inventory file name in the staging script;
  fixed) and was redone into a fresh folder; the first output is kept in `freeze/publish161_rest1`.
- FREEZE161-04, host gate on the assets: raw **FAIL**, 57 HOSTNAME_ATTR rows. Reviewed: every value is non-identifying -
  the `REDACTED-COMPUTER` placeholder in the v1.3.4 / v1.3.5 junit evidence, the independent auditors' sandbox
  container IDs `78f74e95f889` / `71748e6f9e4f` inside byte-frozen inherited runner components, and regex / placeholder
  text (`<host>`, `<computer>`, `{c}`) in sanitiser code and audit prose. Disposition: exact values declared as
  `HOSTNAME_VALUE` lines (an unused declaration fails the gate) plus member globs in
  `tools/v161_privacy/allow_assets_v161.txt`; rerun **PASS** (0 unexpected, 20 allowed). Identifier gate PASS (8 assets);
  history 3b4309b..v161/freeze2 PASS.
- Open: G4 owner-run (timing, offline); G5 / trace REVIEW_REQUIRED rows for the owner; G6 owner authorization.

