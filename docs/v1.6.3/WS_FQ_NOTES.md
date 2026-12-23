# Workstream fq — runner FQ163 1.0.0-F163.0, offline contract F163, PERF163-REV-1, owner bundle tooling

Branch `v163/fq` from `dev/v163` 9486eefb, worktree `E:\sx_v163_fq`. Templates: bfea9585 (FQ162), 60c093be
(FREEZE162-04), 9486eefb (FREEZE162-05 fixture isolation), `docs/v1.6.2/WS_FQ_NOTES.md`, `WS_FREEZE_NOTES.md`,
`OWNER_ATTENDED_STEPS.md`. Inputs: directive "Private delivery sequence" 3–4, owner decisions 5, 6, 7, 8 (INT-162-08
limits), review "Owner-attended work". Nothing assembled or bound for real (needs the v1.6.3 build); no push / tag /
merge. Scratch generators: `E:\sx_v163_work\scr\fq\` (`mk_offline163.py`, `mk_perf163.py`); logs: `E:\sx_v163_work\ev\fq\`.

## 1. What was done

| Item | Files | Notes |
|---|---|---|
| F163 rules | `tools/fq163/f163_rules.py` | re-exports `f162_rules` (explicit list + module `__getattr__` for every other F162 name; same objects); overrides only the v1.6.3 changes (below) |
| Port F162 -> F163 | `tools/fq163/port_f163.py` | as `port_f162.py`: TOKENS (f162 -> f163, SX162 -> SX163, BINDING / contract / manifest names), exact-count PATCHES, F163 appendix for `f163.py`, F162 GENERATED header replaced; `--check / --write / --diff`; `make_binding` from the unbound F162 skeleton |
| Generated tools | `bind_f163.py`, `roster_freeze_f163.py`, `mk_suite_of_record_f163.py`, `check_junit_f163.py`, `mk_declared_skips_f163.py`, `f163_offline.py`, `offline/SX163_Offline_Firewall.ps1`, `perf_round_f163.py`, `Run_Offline_F163.cmd`, `Run_Performance_F163.bat` | byte-for-byte = `port_f163.transform_tool(tools/fq162/<file>)` (test); fq162 sources unchanged (`port_f162.check()` = []) |
| Assembly | `tools/fq163/mk_runner_f163.py` | published v1.5.1 runner ZIP -> unchanged `mk_runner_f162.py` (F160 + F161 + F162) -> F163 overlay / port; ASSEMBLY manifest only. Manual check `E:\sx_tmp\a163`: 377 files, Q1 77 (+5), Q2 43 (+1) |
| Inherited contract | `tools/fq163/inherited/acceptance_f162.json` = byte copy of the sealed `E:\sx162fq\contracts\acceptance_f162.json` **1bd97e9b…** (= BINDING_F162 contract_files); byte copy of `dc386fb:src/statexplore/acceptance/contract.py` pinned as `tests/fixtures/v163/contract_SX-ACC-1.6.2-1.py` (88830892…); the test regenerates the JSON from it byte-identically |
| Offline | `tools/fq163/contracts/offline_f163.json` (97143416…), `tools/fq163/mk_offline_rehearsal_f163.py` | §3 |
| Perf | `tools/perf_protocol_v163_rev1.json` (PERF163-REV-1, 46b7a2a7…), `tools/perf_protocol_v163_rev1_opt_v161.json` (474eb0c8…) | §4 |
| Owner bundle | `tools/fq163/mk_owner_bundle_f163.py` | §5 |
| Tests | `tests/test_v163_kit_fq163.py` (19, port of `test_v162_kit_fq162.py`), `tests/test_v163_kit_owner_bundle.py` (4) | both in stage `v163_kit`; no inherited test edited |

F163 semantics (f163_rules):
- Identity 1.0.0-F163.0 (predecessor 1.0.0-F162.0), candidate 1.6.3, `statexplore-1.6.3`, 1.6.3 archive names; ANCESTORS
  + v1.6.2 dc386fb… (binding: baseline_build_commit dc386fb, additional ancestors e23cff2, 3b4309b, 2d8f5fd, 241076d,
  fa919a9); worker.R / packages.lock.json pins unchanged (checked on this tree).
- Acceptance SX-ACC-1.6.3-1 = sealed SX-ACC-1.6.2-1 (502 / 12) + exactly X163 in this order (7 ids:
  relative_text_refused, origin_fixed, fixed_duplicate_control, excel_blank_control, numeric_schedule_refused, iso_replay,
  preflight.ar1_date_note) = **509 / 12**; no X163 measurement or fixture. Until the kit workstream merges
  `cases_v163.py` / the SX-ACC-1.6.3-1 `contract.py`, the test binds a synthetic contract (pinned dc386fb + X163) and
  asserts `cases_v163.CHECK_IDS == X163` as soon as the module exists.
- Stages: every F162 stage unchanged (FREEZE162-01 placement included; test: F162 lists of the same tree without the
  v1.6.3 files are identical); new `v163_aud162`, `v163_time` (`tests/test_v163_time_audit.py`), `v163_kit`
  (`test_v163_kit_cases.py`, `test_v163_kit.py`, `test_v163_kit_fq163.py`, `test_v163_kit_owner_bundle.py`),
  `v163_records`, `v163_other` (Q1 +5 = 77); `q2_v163_aud162` (Q2 +1 = 43; selection `tests/test_v163_*{aud162}*`).
  Every `tests/test_v163*.py` has a stage and `v163_other` must stay empty (test). `PENDING_WS163 = ('time', 'records')`
  (written in parallel; set to `()` once merged, before the build commit — the test accepts any subset).
- ATA reference: adapter 0.11.3, `StatExplore-1.6.3-ATA-Pilot-Kit`, ATA-CONTRACT-1.10.0 and CANDIDATE_INVENTORY_1.6.0
  unchanged, configured suite >= 463 testcases (accounted v1.6.2 run).
- `V162_REFERENCE`: the sealed v1.6.2 values, checked against the committed evidence copy
  `tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb/runner/BINDING_F162.json` (b64eac2b…, status PARTIAL = the
  owner-run perf placeholders).
- PF: unchanged from F162 (pf019 stage, `inputs.pf0191` pin, BLOCKED `inputs.pf130_v162` placeholder). PF v0.19.2
  (decision 7) comes after finalization; its pins are a later runner-only rules change.
- FREEZE162-04: the `f162.pins` patch is part of the assembled F162 `f162.py` and carried unchanged into `f163.py` (test:
  the line is present once and `f163.pins()` leaves `pf130_v162` out). FREEZE162-05: the `runner` fixture of
  `test_v163_kit_fq163.py` uses `tests/runner_isolation.py` loaded by explicit path (fresh interpreter, no PYTHONPATH,
  cwd removed); `test_F163_runner_assembly_isolated_from_preloaded_runner_modules` checks the resolved module paths
  (mk_runner_f163 / f163_rules / port_f163 under tools/fq163, f162_rules / mk_runner_f162 under tools/fq162, f161_rules
  under tools/fq161) and reproduces the red control (runner modules preloaded -> in-process import selects the runner
  copy -> `FileNotFoundError acceptance_f162.json`) while the isolated assembly still works.
- Runner manifest: the F162 method with F163 names (`RUNNER_SHA256SUMS_F163.txt` written by `bind_f163.py manifest`
  after bind / seal; `preflight`). **One F163 change:** `MANIFEST_OUTPUT_DIRS` + `OfflineRuns` (the default runs folder
  of `f16x_offline.py`). Under the F162 rule an offline round run from the runner root leaves `OfflineRuns\...` files
  that the final manifest does not list, so `bind_f162.py preflight` would turn NOT CLEAN after the owner's offline round
  (latent in F162: no offline round was ever run). Test: the F162 rule lists them, F163 does not; preflight stays clean
  after a synthetic `OfflineRuns` output.
- Short-root rule unchanged (20 characters; target root `E:\sx163fq`). Perf / offline REQUIRED, never DEFERRED.

## 2. Inherited tests

No inherited test was edited (no successor edit needed: `test_v162_kit_fq162.py` / `test_v161_kit_fq161.py` stage rules
stay green with the v1.6.3 files present — F162 maps `test_v163_*` to the suite_g pool on both sides of its comparison).

## 3. Offline contract offline_f163.json (F163)

Generated deterministically from the committed `tools/fq162/contracts/offline_f162.json` (`scr\fq\mk_offline163.py`):
method unchanged (probe, state record, monitor, timeouts, workload steps, elevation, rule scope, programs rule, pass rule
with the F163 names: test). Rule prefix `SX163-OFFLINE-`, evidence `SX_F163_OFFLINE_*`, kit topic `aud162_dates` = X163,
workflow item `longitudinal_dates_aud162`; `reference_programs_v162` = the 19 programs of the sealed v1.6.2 contract
(b680113b…); the same 9 placeholders bound from the v1.6.3 candidate. Additive `controls_summary` (owner wording of the
unchanged method: temporary rules scoped to the bound program paths, positive control before / during / after, cleanup
of exactly the created names, restoration proof = unrelated rules / every profile / netsh equal before and after, general
firewall never disabled, `-cleanup <stamp>`). Rehearsal `mk_offline_rehearsal_f163.py`: A1 REHEARSAL contract from the
SEALED v1.6.2 offline contract (pinned b680113b…; official v1.6.2 bytes, kit SX-ACC-1.6.2-1, X163 topic removed, X162
kept); tested on the real sealed file (not skipped).

## 4. Performance PERF163-REV-1 (owner decisions 5 and 8)

PERF162-REV-1 (never run) one version further: v163 for v162 as the candidate; every workload, count, block size, seed,
attempt cap, threshold, LOADED rule, smoke-only list, gate rule unchanged (test against PERF162 / PERF-REV-1 / -2 and the
harness's `check_protocol_revision`, which accepts both files and refuses v162 as candidate); harness / driver / launchers
unchanged (prefix pins). Required baselines v1.4.0 / v1.5.0 / v1.5.1: identities unchanged, **re-verified 2026-12-22**
(all 13 files MATCH: `ev\fq\baselines_reverify_20261222.txt`); they are now recorded by file name + SHA-256 only (no
developer staging path) so the protocol travels unchanged in the owner bundle. Optional historical block: **v1.6.1 as
originally specified**, documented separately (`perf_protocol_v163_rev1_opt_v161.json`, v1.6.1 vs v1.6.3); switching
any optional baseline requires owner confirmation (`switch_rule`; the bundle builder refuses any optional label other
than v161). Recorded as **pending owner confirmations, not decisions**: PERF163-C1 (v1.6.3 as candidate, PROPOSED),
PERF163-C2 (whether to run the optional v1.6.1 block).

Attended timing re-estimate (`attended_timing_v163`): basis = the v1.6.2 B0 harness estimate (3 matched blocks of
~138 min) + PERF-REV-2 calibration / timing A (~1.9 h each); no v1.6.x owner run exists, v1.6.3 changes no timed code
path. Required **11.6–14.4 h in 6 windows** (setup + preflight + stage 0.3–0.7 h, B0 0.1–0.2 h, offline A1 + A2 0.4–2.0 h,
Excel 0.3–0.6 h, B1–B3 6.6–6.9 h, B4 1.9 h, B5 1.9 h, evidence 0.1–0.2 h); optional +3 h in 2 windows; B0 on the owner
computer prints the authoritative harness estimate. (The v1.6.2 guide's ~10.5 h counted timing only.)

## 5. Owner bundle tooling `tools/fq163/mk_owner_bundle_f163.py`

`python mk_owner_bundle_f163.py <spec JSON> <out>` -> `<out>\SX163OB`. The spec (developer-only) names every input by
path + expected SHA-256 (mismatch refused): candidate portable / kit / source, the BOUND F163 runner ZIP, the A1 rehearsal
contract + official v1.6.2 portable / kit, baselines v140 / v150 / v151 (+ optional v161) with official sums,
PERF163-REV-1 + optional file, SX001, the published v1.5.1 runner ZIP (new-workload driver), Baseline_Assets.csv, and
optionally the records workstream's Excel checklist. Cross-checks: protocol ids / artifacts; baseline hashes = the
protocol's; runner ZIP holds `BINDING_F163.json` bound to this candidate (version, build, portable, kit; sealed offline
contract SHA) and `RUNNER_SHA256SUMS_F163.txt`; the rehearsal contract is the F163 REHEARSAL of the given v1.6.2 bytes;
the source ZIP holds the harness (its SHA-256 recorded). Output: README.md (identity, prerequisites, session
initialization, preflight / staging, A1 rehearsal + A2 candidate contracts with scoped controls and restoration checks,
B timing spec / B0 / B1–B3 / B4 calibration / B5 timing / compare / optional O, C real-Excel PLACEHOLDER with cases C1
AUD161-001 blank date, C2 AUD162-001 "now", C3 fixed-date duplicate, C4 two dates, interruption recovery, evidence
collection, baseline + input hashes), BUNDLE.json, `Preflight.cmd/.ps1` (read-only; every file by SHA-256 relative to
`$PSScriptRoot`, nothing unlisted, root <= 40 chars, deepest staged path <= 259, runner root <= 20, Python 3.11 x64 +
numpy (PyInstaller warn), disk, Excel (warn), every firewall profile enabled, no `SX163-OFFLINE-*` rule left; record
`evidence\preflight\PREFLIGHT_<stamp>.json`), `SetEnv.cmd`, `Stage.cmd`, `Session_Init.cmd` (+ optional v161),
`Status.cmd`, `Collect_Evidence.cmd`, `tools\sx_owner_f163.py` (verify / stage: extraction under `work\`, runner into the
runner root + its `bind_f163.py preflight` must be CLEAN, specs with the owner's absolute paths / status / collect: one
evidence ZIP with its own SHA256SUMS), `SHA256SUMS.txt`. The builder refuses a bundle whose loose text files contain a
developer path (`X:\sx_`, a drive-letter Users path, `%USERPROFILE%\Desktop`, `/mnt/x/`).

Tests (synthetic): build; every bundle file (ZIPs as bytes) grepped for `E:\sx_`, `C:\Users`, `/mnt/e/` and the spec's
own folder: none; bundle moved to a different short root -> PowerShell preflight READY there (35 / 35 verified) and the
original root untouched; red: changed input, stray file, long runner root, root > 40 characters; stage / status /
collect on the relocated bundle (specs point into the new root, runner preflight clean, partial stage refused, evidence
ZIP verifies); builder refusals (hash, optional v162, missing required baseline, runner of another build, wrong
rehearsal, PERF162 protocol, developer path in a copied CSV, existing output).

## 6. Tests run (Windows venv, `E:\sx_v163_work\t_fq.bat`; logs `E:\sx_v163_work\ev\fq\`)

| Run | Scope | Result | Log |
|---|---|---|---|
| ob1 / ob2 | `test_v163_kit_owner_bundle.py` | 2 failed (test defects: shared input files mutated, CRLF read) -> fixed -> 4 passed | `owner_bundle_1.log`, `owner_bundle_2.log` |
| fq1 / fq3 | `test_v163_kit_fq163.py` (incl. 2 isolated assemblies, synthetic bind + manifest / preflight, sealed v1.6.2 offline rehearsal) | 18 + 1 failed (header line in the leftover-name scan; test fixed) -> 19 passed, 0 skipped | `fq163_1.log`, `fq163_3.log` |
| final | both new files | 23 passed | `fq163_and_bundle_final.log` |
| inh1 | `test_v162_kit_fq162.py`, `test_v161_kit_fq161.py`, `test_v160_kit_fq160.py`, `test_v160_kit_fq160_bind.py` | 60 passed | `inherited_fq160_162.log` |
| inh2 | `test_v160_kit_offline.py`, `test_v160_kit_perf.py`, `test_v160_prefreeze_perf.py`, `test_v162_records.py`, `test_v162_kit.py` | 139 passed | `inherited_offperf_rel.log` |

## 7. Open owner confirmations

1. **PERF163-C1**: v1.6.3 as the candidate of the four-version comparison (replacing v1.6.2) — PROPOSED.
2. **PERF163-C2**: run the optional historical v1.6.1 block (v1.6.1 vs v1.6.3, separate, never G4)? It stays v1.6.1;
   any switch needs explicit confirmation.
3. Which Python the owner computer provides (CPython 3.11.x x64 + numpy (+ PyInstaller) for the harness; 3.11+ for
   staging / runner) — the bundle installs nothing; the preflight checks it.
4. PF v0.19.2 (decision 7): built after finalization; then the PF130 pins (runner-only rules change).

## 8. What the freeze must bind / do

- Merge order: kit (cases_v163 + SX-ACC-1.6.3-1 contract.py; `test_F163_acceptance_rule_against_the_kit_case_and_contract`
  then binds the live contract), time audit, records; then set `f163_rules.PENDING_WS163 = ()` before the build commit.
- Assemble with `mk_runner_f163.py` from a SHORT output root (one more nesting level than F162: FREEZE162-03); move to
  `E:\sx163fq`; `bind_f163.py hashes` (+ `--pf0191`), provenance (ancestry dc386fb / e23cff2 / 3b4309b / 2d8f5fd /
  241076d / fa919a9), acceptance (509 / 12), recovery, offline fill (`f163_offline.py inventory`, ps1 SHA-256, kit id
  SX-ACC-1.6.3-1), groups, inventory, ata (0.11.3, >= 463), seal; `manifest` + `preflight` CLEAN after seal, after the
  evidence pin, after Q2 and after `perf`; preflight on the copy that is zipped.
- The A1 rehearsal contract: `mk_offline_rehearsal_f163.py E:\sx162fq\contracts\offline_f162.json <out>`.
- Owner bundle: write the spec (frozen candidate + bound runner ZIP whose extracted `bind_f163.py preflight` is CLEAN,
  rehearsal contract + official v1.6.2 portable / kit, the three baselines + official sums (+ v1.6.1 only if C2),
  PERF163 files, SX001, F151 runner ZIP, Baseline_Assets.csv, the records Excel checklist), build it, record the
  SHA-256 of `SHA256SUMS.txt` in the delivery note, run its preflight once on a relocated copy. Keep owner checks
  PENDING until the final build; raw owner evidence (the collected ZIP) goes through the evidence sanitizer before any
  publication (owner paths can appear in preflight records).
- Bind `perf_protocol_v163_rev1.json` (46b7a2a7…) as `perf.protocol_revision` at `bind perf`; re-run manifest + preflight.
