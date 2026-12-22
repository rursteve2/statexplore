# Workstream fq — qualification runner FQ162 1.0.0-F162.0, offline contract, PERF162-REV-1

Branch `v162/fq` from `dev/v162` ed166e1d, worktree `E:\sx_v162_fq`. Template: 81196a2a (FQ161 / PERF161-REV-1) and the
F161 method of `docs/v1.6.1/WS_FREEZE_NOTES.md` §3 / §4 / §7. Nothing assembled or bound for real (needs the v1.6.2
build); no push / tag / merge. Scratch: `E:\sx_v162_work\scr\fq\`, logs: `E:\sx_v162_work\ev\fq\`.

## 1. What was done

| Item | Files | Notes |
|---|---|---|
| F162 rules | `tools/fq162/f162_rules.py` | re-exports `f161_rules` (which re-exports `f160_rules`); overrides only what v1.6.2 changes (below) |
| Port F161 -> F162 | `tools/fq162/port_f162.py` | as `port_f161.py`: TOKENS (f161 -> f162, SX161 -> SX162, BINDING / contract names, v1.6.1 -> v1.6.2 identity text), exact-count PATCHES, F162 appendix for `f162.py`; the F161 "GENERATED" header line is replaced by the F162 one; `--check / --write / --diff`; `make_binding` from the unbound F161 skeleton |
| Generated tools | `bind_f162.py`, `roster_freeze_f162.py`, `mk_suite_of_record_f162.py`, `check_junit_f162.py`, `mk_declared_skips_f162.py`, `f162_offline.py`, `offline/SX162_Offline_Firewall.ps1`, `perf_round_f162.py`, `Run_Offline_F162.cmd`, `Run_Performance_F162.bat` | byte-for-byte = `port_f162.transform_tool(tools/fq161/<file>)` (test); the fq161 sources are themselves the checked port of tools/fq160 |
| Assembly | `tools/fq162/mk_runner_f162.py` | published v1.5.1 runner ZIP -> unchanged `mk_runner_f161.py` (F160 + F161) -> F162 overlay / port; writes the ASSEMBLY manifest only (see §3) |
| Inherited contract | `tools/fq162/inherited/acceptance_f161.json` | regenerated from `e23cff2:src/statexplore/acceptance/contract.py` with the bind rule's layout: **byte-identical to the sealed `E:\sx161fq\contracts\acceptance_f161.json`, SHA-256 7ae91df5ab21a574094cda5e46cf93e7cf89299a04ab36c02323f1940772fb71** (= BINDING_F161 contract_files); byte copy of that contract.py pinned as `tests/fixtures/v162/contract_SX-ACC-1.6.1-1.py` (6e21f2cc…; generator `scr\fq\gen_acc161.py`) |
| Offline | `tools/fq162/contracts/offline_f162.json`, `tools/fq162/mk_offline_rehearsal_f162.py` | §4 |
| Perf | `tools/perf_protocol_v162_rev1.json` (PERF162-REV-1), `tools/perf_protocol_v162_rev1_opt_v161.json` | §5 |
| Tests | `tests/test_v162_kit_fq162.py` (new, 18 tests); `tests/test_v161_kit_fq161.py` (FREEZE162-01 edit, §2) | |

F162 semantics (f162_rules):
- Identity 1.0.0-F162.0 (predecessor 1.0.0-F161.0), candidate 1.6.2, `statexplore-1.6.2`, 1.6.2 archive names; ancestors
  + v1.6.1 e23cff25…; worker.R / packages.lock.json pins unchanged (checked on this tree).
- Acceptance SX-ACC-1.6.2-1 = sealed SX-ACC-1.6.1-1 (495 / 12) + exactly X162 in the order of
  `src/statexplore/acceptance/cases_v162.py` (7 ids) = **502 / 12**; no X162 measurement or fixture; real display;
  N1 + V16 + W16 + X161 + X162 (stage inventory text).
- Stages: every F161 stage unchanged; new `v162_aud161`, `v162_kit`, `v162_records`, `v162_other` (Q1, +4 = 72) and
  `q2_v162_aud161` (Q2, +1 = 42; selection `tests/test_v162_*{aud161}*`). `PENDING_WS162 = ('records',)` (the records
  stage may be empty until that workstream merges, as F161 had `('pf', 'records')` at its template commit; set to `()`
  when merged, before the build commit).
- ATA reference: adapter 0.11.2, pilot kit `StatExplore-1.6.2-ATA-Pilot-Kit`, ATA-CONTRACT-1.10.0 and runtime rule
  CANDIDATE_INVENTORY_1.6.0 unchanged, configured suite >= 455 testcases (v1.6.1 configured run).
- `V161_REFERENCE`: the sealed v1.6.1 values, checked against the committed evidence copy
  `tests/fixtures/v161/PF130_candidate/bound_v1.6.1-e23cff2/runner/BINDING_F161.json` (7c2c7d92…).
- PF: all PF stages unchanged (`pf019` still verifies the immutable PF v0.19.0 archive). **Finding:** after a0d69ea4 the
  pins in `tools/fq161/f161_rules.py` are still the PF **v0.19.0** pins (269f2d37… / f706523e…); the PF **v0.19.1** pins
  live in `tools/pf019/expected_zip_v0191.sha256` (a0b17d28…) / `expected_public_zip_v0191.sha256` (c6ed26c9…). F162
  pins v0.19.1 as the current archive (`PF0191_SHA256` / `PF0191_PUBLIC_SHA256`, test = those files), bound as
  `inputs.pf0191` by `bind_f162.py hashes --pf0191` (other bytes refused). The PF130 re-bind to the v1.6.2 candidate is a
  PLACEHOLDER exactly like F161's PF019 pins before its build: `PF130_V162_ARCHIVE / _SHA256 / _PUBLIC_SHA256 = None`,
  binding `inputs.pf130_v162 = {sha256: null, status: "BLOCKED: PLACEHOLDER ..."}`, `hashes --pf130-v162` refused
  UNBOUND_PLACEHOLDER until set. No Q1 / Q2 stage consumes it (in v1.6.1 the PF130 bind came after Q1 / Q2, phase B step
  10), so "BLOCKED" is the bind refusal.
- Short-root rule unchanged (20 characters; target root `E:\sx162fq`). Perf / offline REQUIRED, never DEFERRED.

## 2. FREEZE162-01 (post-freeze hygiene defect, pre-existing on main)

`tests/test_v161_pf0191.py` was added after the v1.6.1 build (a0d69ea4, PF v0.19.1 pins). The F161 file rule matches the
workstream `pf019` only as `pf019_*` / `pf019.py`, so the file falls into `v161_other`, and the inherited test
`tests/test_v161_kit_fq161.py::test_F161_stage_rules_new_and_inherited_unchanged` (`assert not g["v161_other"]`) fails on
dev/v162 (reproduced: `E:\sx_v162_work\ev\fq\f161_stage_rules_before.log`, 1 failed). The v1.6.1 suite of record (build
e23cff2) was not affected: the file did not exist in that tree.
- F162: `f162_rules.V161_FILE_STAGES = {'tests/test_v161_pf0191.py': 'v161_pf019'}` - the file named explicitly in its
  family stage; no other v1.6.1 file moves (test: the F161 stage lists of the same tree equal F162's except this one
  named move; the F161 placement is refused by `check_suite_files`).
- Inherited F161 test, minimal successor-style edit (the only edit of an inherited test): `assert not g["v161_other"]`
  -> `assert g["v161_other"] == ["tests/test_v161_pf0191.py"]` with a comment naming FREEZE162-01. Nothing else changed.

## 3. RUNNER_SHA256SUMS_F161.txt vs BINDING_F161.json / offline_f161.json (audit finding) and the F162 fix

Investigation (read-only; script `E:\sx_v162_work\scr\fq\sums161.py`):
- `RUNNER_SHA256SUMS_F161.txt` (331 rows) is written by `mk_runner_f161.py` as the LAST step of the assembly. In the
  assembly copy `E:\sx_v161_work\freeze\fq\template161` all 331 rows match (it lists the UNBOUND skeleton BINDING_F161.json
  6c2ed13b… and the committed PREDECLARED_UNBOUND offline_f161.json bbe7f3fc…).
- Chronology in the bound runner `E:\sx161fq` (file times 2026-12-17/18, -05:00): manifest 20:08:44 (assembly) ->
  contracts/acceptance_f161.json 20:08:48 (`bind acceptance`) -> contracts/offline_f161.json 20:08:51 (fill from the
  candidate + `bind offline`) -> source_suites / b3_source_groups / declared_skips 20:14:56 (`bind groups`) -> inventory /
  ata / seal (~01:13) -> BINDING_F161.json 04:24:38 (`bind evidence` after the Q1 review). The manifest was never
  regenerated afterwards.
- Result: in `E:\sx161fq` and in the published `StatExplore-1.6.1-Qualification-Runner.zip` (2d91c567…) exactly 2 of
  331 rows differ - `BINDING_F161.json` (listed 6c2ed13b…, shipped 7c2c7d92… = the evidence copy) and
  `contracts/offline_f161.json` (listed bbe7f3fc…, shipped 87971ad4… = `offline.contract_sha256` and
  `contract_files` in that binding); 329 rows match. Not listed at all: the 5 contract files created by bind
  (acceptance / b3_source_groups / declared_skips / q2_recovery / source_suites `_f161.json`; all pinned by the binding's
  `contract_files` / source_suites keys, all verified OK) and, in the ZIP, the privacy-derivative note and ledger. So the
  sums were generated BEFORE bind / seal rewrote those two files: a timing defect of the manifest, not a content change;
  the binding (which pins the offline contract and every sealed contract file) is the authority. The v1.6.1 artifacts
  and their hashes are left unchanged (chronology retained).
- F162 fix: `mk_runner_f162.py` writes only the ASSEMBLY manifest `RUNNER_SHA256SUMS_F162_ASSEMBLY.txt` (history, never
  rewritten); no final manifest exists before binding. New `bind_f162.py manifest` writes the FINAL
  `RUNNER_SHA256SUMS_F162.txt` AFTER bind / seal (refused while a placeholder outside perf / evidence remains, while the
  offline contract is unbound or differs from `offline.contract_sha256`, a sealed contract file changed, or any assembled
  file other than BINDING_F162.json / offline_f162.json changed); re-run after `perf` / `evidence`. New
  `bind_f162.py preflight`: clean only when the final manifest verifies the folder exactly (every row equal, every runner
  file listed, nothing extra; BINDING_F162.json and offline_f162.json listed), the binding is sealed and nothing but the
  binding / offline contract changed since assembly. Both are read-only on the binding. Run output (`Q1/`, `Q2/`,
  `Results/`, top level) and `__pycache__` are excluded. Test `test_F162_final_manifest_written_after_binding_and_clean_preflight`
  reproduces the v1.6.1 situation (assembly rows != bound files), then manifest -> PREFLIGHT CLEAN, and red controls (a
  later unmanifested binding change, a code change, a stray file).
- Release sequence for v1.6.2 (phase B, after seal): `bind_f162.py manifest` -> `preflight` (must print PREFLIGHT CLEAN)
  before Q1, again after `evidence` (before Q2) and after `perf`, and on the copy that is zipped for release.

## 4. Offline contract offline_f162.json

Generated deterministically from `tools/fq161/contracts/offline_f161.json` (`E:\sx_v162_work\scr\fq\mk_offline162.py`):
same method (probe, state record, monitor, timeouts, workload steps, elevation, rule scope, programs rule: equal, test);
rule prefix SX162-OFFLINE-, evidence SX_F162_OFFLINE_*; kit topic `aud161_dates` = X162 and workflow item
`longitudinal_dates_aud161`; `reference_programs_v161` = the 19 programs of the sealed v1.6.1 contract (87971ad4…); the
same 9 placeholders (candidate block, ps1 SHA-256, programs, kit id / folder) bound from the v1.6.2 candidate. Rehearsal:
`mk_offline_rehearsal_f162.py` builds the A1 REHEARSAL contract from the sealed v1.6.1 offline contract (pinned
87971ad4…; official v1.6.1 bytes, kit SX-ACC-1.6.1-1, X162 topic removed, X161 kept); method evidence only.

## 5. Performance PERF162-REV-1

PERF161-REV-1 with v1.6.2 (`v162`) as the candidate; every workload, count, block size, seed, attempt cap, threshold,
LOADED rule, smoke-only list and gate rule unchanged (test against PERF161-REV-1 / PERF-REV-1 / -2 and the harness's
`check_protocol_revision`); harness / driver / launchers unchanged since e23cff2 (`git diff e23cff2 HEAD` empty).
Baselines v1.4.0 / v1.5.0 / v1.5.1 re-verified 2026-12-21 against their official sums (all MATCH; sums files 91b1e73a… /
2302c16c… / 15fc3947…, Baseline_Assets.csv 3a8cf3b6… unchanged). **Candidate substitutions for owner confirmation:**
(1) v162 for v161 as the candidate; (2) optional separate block = the immediately preceding release v1.6.1 (minimal
change: the PERF161-REV-1 rule one version further), file `perf_protocol_v162_rev1_opt_v161.json`, v1.6.1 portable
6a86f9a0… / kit 48b6e43a… verified against `E:\sx_v161_work\publish161\assets\SHA256SUMS.txt` (ab0cd4b3…); the v1.6.0
optional block is not repeated. Session paths `E:\sx_v162_work\perf\G4_v162` / `OPT_v161_v162` are proposals.

## 6. Tests run (developer-side, Windows venv, `E:\sx_v162_work\t_fq.bat`)

| Run | Scope | Result | Log (`E:\sx_v162_work\ev\fq\`) |
|---|---|---|---|
| f161pre | `test_v161_kit_fq161.py -k stage_rules` before the edit | 1 failed (FREEZE162-01 reproduced) | `f161_stage_rules_before.log` |
| fq162a | `test_v162_kit_fq162.py` (incl. the assembled runner, synthetic bind + manifest / preflight, sealed v1.6.1 offline rehearsal) | 18 passed, 0 skipped | `fq162_a1.log` |
| fq161 | `test_v161_kit_fq161.py` | 17 passed | `fq161_tests.log` |
| fq160 | `test_v160_kit_fq160.py`, `test_v160_kit_fq160_bind.py` | 24 passed | `fq160_tests.log` |
| offperf | `test_v160_kit_offline.py`, `test_v160_kit_perf.py` | 122 passed | `offline_perf_inherited.log` |
| rel | `test_v160_ifix_docs`, `test_v160_kit_release`, `test_v160_prefreeze_perf`, `test_v160_prefreeze_release`, `test_v161_kit`, `test_v161_records` | 41 passed | `related.log` |

Manual assembly check: `E:\sx_tmp\fq162_asm\StatExplore-1.6.2-Qualification-Runner` (354 files; Q1 72, Q2 42;
`binding_F162.diff` reviewed: the runner-module delta is the same mechanical pattern as F161's).

## 7. Open items / owner and integrator questions

1. **Perf substitutions** (§5): confirm v162 as candidate and v1.6.1 (instead of v1.6.0) as the optional block.
2. **PF130 re-bind**: the pf work must set `f162_rules.PF130_V162_*` (archive name + both pins, e.g. a PF v0.19.2 append
   build) after the v1.6.2 gates; until then `hashes --pf130-v162` is refused. Owner: should a Q1 stage also verify PF
   v0.19.1 (a `pf0191` stage replacing `pf019`)? Not done here: the brief keeps every existing stage unchanged.
3. `PENDING_WS162 = ('records',)` must become `()` once the records workstream merges (before the build commit).
4. **Kit workstream merge**: when `contract.py` becomes SX-ACC-1.6.2-1 (X162), the inherited
   `test_v161_kit_fq161.py` (live-contract rule / acceptance bind) and `test_v160_kit_fq160.py` (`_contracts`) need the
   established successor edit (X162 excluded like X161; bind against `tests/fixtures/v162/contract_SX-ACC-1.6.1-1.py`).
   `test_v162_kit_fq162.py` already handles both states.
5. The two private-input tests of `test_v162_kit_fq162.py` (`SX_F151_RUNNER_ZIP`, `SX_F161_OFFLINE_SEALED`) need
   predeclared ENV_PRIVATE skips in a clean SoR extract if those inputs are absent there (as for FQ161).
6. ATA values (0.11.2 / 455) are taken from the brief; the ata workstream must deliver adapter 0.11.2.
