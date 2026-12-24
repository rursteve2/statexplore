# WS kit (v170/kit): runner F170, kit SX-ACC-1.7.0-1, ATA 0.12.0, owner bundle SX170OB, release tooling

Branch `v170/kit` from `7dbfed26` (all CFA/SEM groups + v1.6.4 corrections merged), worktree `<drive>/sx7_kit`. No build, no
tag, no push. Application code outside the brief untouched (no edit in `src/statexplore/gui`, `analysis/sem`, `worker.R`,
R locks). Templates: v1.6.3 `36fb55e9` / `78543e32` / `619f3571` / `36312d8c`, v1.6.0 `15a4dd31`, v1.6.4 `7d034208`
(RUNNER_v1.6.4.md). Private evidence: `evidence/kit\` (`runner\`, `depth\`, `demo\`, `kit\`, `ata\`, `rel\`).

## Kit case S170 / SX-ACC-1.7.0-1, version 1.7.0

- Case **S170** (`src/statexplore/acceptance/cases_v170.py` + `s170_inputs.py` + `s170_data.py`; registered after X163, last
  in `CASE_ORDER`): **23 checks**, one per tracker row A01–A03, B01–B08, C05–C08, D01–D04, E01–E03, plus
  `S170.inputs.regenerated`. Public non-GUI SEM routes, every step under `_guarded`. Ids predeclared in
  `f170_rules.S170_IDS` (= `cases_v170.CHECK_IDS`, test).
- Inputs: the 6 handoff synthetic controls (port of `generate.py`, seed 170018; SHA-256 = the handoff SHA256SUMS) and 9
  oracle-generated files, regenerated inside the case and checked against `s170_data.INPUT_SHA256` before any
  comparison (no new kit fixture file). References `s170_data.REF` = extraction of `tests/fixtures/v170/oracle*` (test
  re-extracts). PLAN.md tolerances unchanged (1e-10 / 1e-6 / 1e-6 rel / 1e-5); DEV-170-B02 quantities (WLSMV SE / test
  statistics) and bootstrap intervals are not compared and the evidence says so; MLR scaled test vs `lavaan_yb_mplus`
  (DEV-170-03). E03 runs 200,000 rows (the million-row run stays in `tests/test_v170_res_stress.py`); its orphan check is
  Windows-only.
- Contract **SX-ACC-1.7.0-1** = SX-ACC-1.6.3-1 unchanged (509 / 12) + S170 = **532 checks / 12 measurements**; removing
  S170 reproduces the v1.6.3 digest `436270e8…926d`; `tests/fixtures/v170/contract_SX-ACC-1.6.3-1.py` = byte copy of
  `45b4b87` (`154f3747…dcdf3`). `CASE_FIXTURES["S170"] = ["StatExplore_Test52S_Persistence.sxp"]` (an already pinned
  fixture, the older project of E02; F170 rule `NEW_CASE_FIXTURES`). **`TEACHING_LIBRARY_MANIFEST` re-derived**
  (`ed2cd861…a27285`; old `84c3c78c…e2ae5d` kept recorded) because the res workstream's SEM lessons change the shipped
  library; re-derive again at the freeze if integ changes lessons.
- Version 1.7.0 (`__candidate__ = None`): `__init__.py`, `pyproject.toml`, `packaging/statexplore.iss`; kit texts
  (`packaging/acceptance_kit/*`), `docs/v1.4.0-beta.3/make_registers.py`.
- New tests: `tests/test_v170_kit.py`, `tests/test_v170_kit_cases.py` (S170 from source all PASS + red controls with exact
  failing sets: latent interaction silently dropped -> {C08}; indirect as a sum of paths -> {C06, C08} (the app's own
  reduced-form check also catches it; expected set corrected once, then green); FIML silently listwise -> {B03}; stale
  result exported as current -> {A03}; changed generator seed -> input pin check).
- Successor edits (78543e32 pattern one version further: S170 in case tuples, SX-ACC-1.7.0-1 in contract sets, 1.7.0 in
  version / README sets): test_a5_acceptance, test_a7_acceptance, test_pb_acceptance, test_b2_kit, test_b3_kit,
  test_f140_kit, test_b3_docs, test_f140_docs, test_v140a1 (+23 in the length set), test_v150_docs (`cur` + 1.7.0:1.6.3),
  test_v150_kit, test_v151_kit, test_v160_kit, test_v161_kit, test_v162_kit, test_v160_prefreeze_release,
  test_v161_records, test_v162_records, test_v163_records (`v in ("1.6.3", "1.7.0")`); test_v163_kit becomes history as
  test_v162_kit did in 78543e32; teaching pin: v161 / v162 / v163 kit tests accept the re-derived pin and require the old
  one to stay recorded. Runner side (this workstream): `tests/test_v160_kit_fq160.py` (`succ` + S170, contract set +
  SX-ACC-1.7.0-1; ATA roster: the first 51 = 1.10.0, tail = ATA-228..233).

## ATA successor (adapter 0.12.0 / ATA-CONTRACT-1.11.0 / CANDIDATE_INVENTORY_1.7.0)

- **ATA-CONTRACT-1.11.0** = 1.10.0 byte-preserved + **ATA-228..ATA-233** (`test_v0120` pins every inherited contract
  file, check table and scorer module x14..x20 / contract / display against the v1.6.3 values). Data-driven like 1.10.0:
  `controller/x21.py`, `reference/x21/build_x21.py` (`--check` reproduces), 570 rows under 37 check ids, seam
  `--ata-pilot-x21` (`worker/pilot_worker_x21.py` = `src/statexplore/ata_pilot_x21.py`; `__main__.py` route,
  `packaging/statexplore.spec` hiddenimport). Expected values = SHA-pinned byte copies of `tests/fixtures/v170/oracle`.
  ATA-228 CFA ML (21 implied entries incl. .56 / .272 at 1e-10; estimates, observed-information SE, CI, 13 fit measures);
  ATA-229 CFA MLR (robust SE, YB scaled fit vs `lavaan_yb_mplus`); ATA-230 ordinal WLSMV (24 thresholds, DWLS estimates,
  scaled-shifted terms vs `outer`; ordinal FIML refused) at 1e-5; ATA-231 latent mediation parallel + serial (defined
  effects with SE); ATA-232 configural -> metric invariance step; ATA-233 latent interaction refused (no estimates, 0 R
  requests). WLSMV robust SE / test statistics "R-replay verified only" (DEV-170-B02). A1 only: GUI routes stay 32,
  refusal cases R01 / R02, plan 57 cases.
- **Runtime rule CANDIDATE_INVENTORY_1.7.0** = 1.6.0 additions + lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools
  0.5-10 = 163 packages, 8957 files; **provisional** (`INVENTORY_BOUND_170 = False`, emulated from the v1.6.3 portable by
  build.py's own merge, `emulate_170.py`); `build_kit.py` refuses until the freeze binds it to the real build
  (`INVENTORY_PIN_170` `cfffa717…f126`). Red / green: the 1.6.0 rule refuses the v1.7.0 runtime, the 1.7.0 rule verifies it.
- Adapter 0.12.0 (candidate 1.7.0; `CANDIDATE_RULE['0.11.3'] = '1.6.3'`), controller source digest `01de5ee8…806e`;
  0.11.3 legacy (digest `09fc05e2…`, v1.6.3 pilots `0091acd0` / `ffd0016c` / `38842307` pinned; strict replay consistent,
  refused as current). Configured suite expected >= **492** testcases / 15 subtests (471 + the 21 of test_v0120; needs
  `ATA_X21_LIVE=1`, `ATA_CANDIDATE_SRC`, `ATA_LEGACY113_ZIPS`), enforced by `bind_f170.py ata`.
- Successor edits: CANDIDATE_RULE filters + 0.11.3 in test_v090 / v0100 / v0101 / x15..x18 / v0111, test_v0112 filters
  it out (619f3571 pattern); test_x143 / x144 current 0.12.0 / 1.7.0; test_v0113 becomes history as test_v0112 did;
  history pins `PLANNED[:51]`, `RULE_CANDIDATE_160`, current guard 170 in test_v0100 / v0110 / v0111..v0113 (15a4dd31
  pattern); `tests/test_a6_ata.py` ADAPTER_VERSION 0.12.0 (+ the kit successor edit S170 / SX-ACC-1.7.0-1, this file being
  ATA-owned); `test_b2_ata.py` CONTRACT 1.11.0, LEGACY 0.11.3 = 1.10.0; `test_b2_fix.py` `_fake_tree` + test_v0120;
  `tools/ata_configured` env_template (+ `ATA_LEGACY113_ZIPS`, `ATA_X21_LIVE`) and run_configured_suite (+ test_v0120).

## Runner F170 (tools/fq170, 1.0.0-F170.0)

Successor of FQ163 by the established port method; nothing in `tools/fq160..fq163`, `tests/runner_isolation.py` or the
v1.6.4 modules `f170_root.py` / `f170_proc.py` was changed.

| File | What |
|---|---|
| `f170_rules.py` | re-exports `f163_rules` (same objects), overrides only the v1.7.0 changes (below) |
| `port_f170.py` | F163 -> F170 token port + exact-count patches + `f170.py` appendix; `--check / --write / --diff`; `make_binding` |
| generated tools | `bind_f170.py`, `roster_freeze_f170.py`, `mk_suite_of_record_f170.py`, `check_junit_f170.py`, `mk_declared_skips_f170.py`, `f170_offline.py`, `offline/SX170_Offline_Firewall.ps1`, `perf_round_f170.py`, `Run_Offline_F170.cmd`, `Run_Performance_F170.bat` = byte-for-byte `port_f170.transform_tool(tools/fq163/<file>)` (test) |
| `mk_runner_f170.py` | published v1.5.1 runner ZIP -> unchanged `mk_runner_f163.py` in the scratch level `_a` -> F170 overlay / port |
| `inherited/acceptance_f163.json` | byte copy of the SEALED `contracts/acceptance_f163.json` of the bound v1.6.3 runner (`542fddbe…`; listed in the committed evidence manifest `tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87/runner/RUNNER_SHA256SUMS_F163.txt`) |
| `contracts/offline_f170.json` + `mk_offline_f170.py` | generated from the committed F163 contract + the sealed v1.6.3 program list (`--check` = regeneration); method unchanged; kit topic `sem_cfa` = S170 |
| `mk_offline_rehearsal_f170.py` | A1 REHEARSAL contract from the sealed v1.6.3 offline contract (`c28463ab…`) |
| `mk_perf_protocol_f170.py` | writes `tools/perf_protocol_v170_rev1.json` (`cd9d1155…`) and `tools/perf_protocol_v170_rev1_opt_v163.json` (`28888593…`); `--check` |
| `demo_interrupt_f170.py` | FREEZE163-03 demonstration on a REAL stage through the assembled runner modules |
| `mk_owner_bundle_f170.py` | owner bundle SX170OB (section below) |

F170 semantics (`f170_rules`):
- Identity 1.0.0-F170.0 (predecessor 1.0.0-F163.0), candidate 1.7.0, `statexplore-1.7.0`; ancestors + v1.6.3 `45b4b87`;
  worker.R / packages.lock.json pins unchanged; NEW predeclared source pin `r/packages_v170_additions.lock.json`
  (`a8d6eff4…`). `V163_REFERENCE` = the sealed v1.6.3 binding (evidence copy `e2e60d5c…`).
- Stages: every F163 stage unchanged + `v164_<ws>` (aud163, runner) + `v170_<ws>` (cfa, gui, integ, kit, meas, oracle,
  path, register, res, sem) + `v164_other` / `v170_other` (must stay empty). These files leave the suite_g pool (under the
  F163 rule they were round-robin suite_g files; test: the F163 lists of the tree without them are identical).
  `PENDING_WS170 = ('integ',)` — set to `()` once the integration branch is merged, before the build commit.
- Q1 = F163 Q1 (77) + 14 = **91**; Q2 = F163 Q2 (43) + `q2_v164_aud163` + `q2_v170_oracle` = **45**.
- Acceptance SX-ACC-1.7.0-1 = sealed SX-ACC-1.6.3-1 (509 / 12, every pin unchanged) + exactly S170 (`S170_IDS`, order
  included; new fixture pins only `NEW_FIXTURE_PINS`, the case's fixture list exactly `NEW_CASE_FIXTURES`); a rule with
  empty ids refuses (`UNBOUND_PLACEHOLDER`).
- ATA: adapter 0.12.0, ATA-CONTRACT-1.11.0 (1.10.0 inherited), runtime rule CANDIDATE_INVENTORY_1.7.0 (163 packages),
  roster = the inherited 51 + ATA-228..233, GUI routes 32, refusal cases R01 / R02; configured suite >= **492**
  (471 + the 21 successor tests; `bind_f170.py ata` patched from the inherited 471). `bind_f170.py inventory` reads
  `INVENTORY_BOUND_<tag>` / `INVENTORY_PIN_<tag>` of the bound rule (patched from the hard-coded 160 names).
- PF: PF v0.19.0 / v0.19.1 pins and the BLOCKED PF130 placeholder unchanged; `PF0192_PENDING` = PF192-P01..P03 (the same
  ids as `mk_release_v170.py`), never an input. Perf (PERF170-REV-1) and offline REQUIRED, never DEFERRED.

### FREEZE163-02 wired (per-stage measured root rule)

- `combined.py`: `require(f170.root_problem(ROOT, a.only or planned) is None, …)` replaces the single 20-character rule.
- **Flatter assembly, measured.** `mk_runner_f170` runs the unchanged F163 assembly in the 3-character scratch level `_a`
  instead of a 15-character `_f163_assembly` level. Measured with `f170_root.measure_assembly` (audit hook, fresh
  interpreter; `ev/kit/depth/measure_assembly.json`): F170 **227** below its output folder (the projection for an
  `_f163_assembly` level was 239), F163 224, F162 209, F161 194, F160 179.
- `STAGE_DEPTH` (f170_rules) for **every** nested-runner stage: v160_kit 205, v161_kit 219, v162_kit 234, v163_kit 249,
  v164_runner 248 (`Q1\W\tmp_v164_runner\m0\` + 224), v170_kit **252** (`Q1\W\tmp_v170_kit\fq1700\` + 227). A test checks
  that every test file that assembles a runner sits in a stage with a declared depth, and re-measures the F170 depth.
- Result: **Q1 root limit 6 characters** (set by v170_kit; target `<drive>/q7`), Q2 and the owner rounds 20. Red control:
  the F163 rule accepts `<drive>/sx170fq` (10) although v170_kit would reach 263 characters; F170 refuses it before any stage.
- No `short_workspace` was needed.

### FREEZE163-03 wired (contained stage trees, attempts, sealing)

- `runner.command` -> `f170_proc.run_tree(…, stop=f170.operator_stop)` (Job Object; inherited body kept as
  `_command_f151`, never called). Every runner stage that used `r.command` (pytest suites, kit, ATA, native R) is
  therefore contained.
- The stage loop is `f170.stage_loop` (`combined.py` keeps the inherited dispatch unchanged as `dispatch(name, d)`):
  `begin_attempt` / `finish_attempt` (append-only `prior_attempts`, adverse attempts sealed), `StageInterrupted` and
  KeyboardInterrupt recorded with the process record; operator stop file **`STOP_F170`** in the runner root interrupts the
  running stage and starts no further stage; a round refuses to start while it exists; `stage.json` is written before
  the seal (part of the sealed attempt).
- End of round: `verify_attempts` into the session, then `f170.seal_round` = `f170_proc.seal_evidence` (replaces
  `package_evidence`; `<zip>.seal.json` with late writes).
- **Real-stage demonstration** (`tools/fq170/demo_interrupt_f170.py`, `ev/kit/demo/demo_run2.log`, `DEMO_F170.json`,
  `Results/`): assembled runner `<temp>/m170\…`, stage `v164_runner` running the real `tests/test_v164_runner.py`
  (16 tests, nested process trees) through `runner.command`; STOP_F170 after 8 s -> OPERATOR_STOP, 22 tree PIDs seen and
  all dead, cleanup verified, attempt sealed (`ffbd3fde…`), unrelated control process alive, resume refused while the stop
  file existed; seal 1 `SX_F170_DEMO_1_87b52e2e.zip` (`5d842ae7…`); resume -> PASS_WITHIN_SCOPE 16 / 16 in
  `v164_runner/retry_fc137469`, prior attempt kept; `verify_attempts` = []; seal 2 (`e201b1c9…`) contains the adverse
  attempt; seal 1 unchanged; both ZIPs verify; no late writes. 14 / 14 checks OK. This is development evidence on the
  source tree, NOT a frozen-build result: FREEZE163-02/03 close only after the Q1 run of the frozen build (register F003 /
  F004 PENDING).
- The demo ran an earlier failed attempt first (`demo_run1.log`): the stage's basetemp parent did not exist (demo
  script defect, fixed; the runner creates `W` itself). Its work folder `<drive>/d7` remains (top-level drive folders cannot
  be removed by the agent: please delete `<drive>/d7` by hand).

### Suite of record: both R addition libraries

`STATEXPLORE_R_LIB_EXTRA` is a path-separator list that replaces BOTH addition libraries (LATER.md INFRA). F170
`mk_suite_of_record_f170.py --extra-lib <v1.6.0 additions> --extra-lib <v1.7.0 additions>` writes
`set "STATEXPLORE_R_LIB_EXTRA=<a>;<b>"`; any other count, a duplicate or an embedded separator refuses
(`f170_rules.r_lib_extra`). Red control: the F163 script's single `--extra-lib` writes one library only (lavaan would be
dropped); the application's `locate.r_library_extras()` reads both in order.

## Owner bundle SX170OB (`tools/fq170/mk_owner_bundle_f170.py`)

Port of `mk_owner_bundle_f163.py` one version further: candidate 1.7.0, bound F170 runner, A1 rehearsal on the official
v1.6.3 bytes, required baselines v1.4.0 / v1.5.0 / v1.5.1 (PERF identities retained), optional block **v1.6.3 only**
(OWN-170-08; v1.6.1 refused), PERF170-REV-1 files, short-path preflight (bundle root <= 40, runner root <= 20 =
`f170_rules.root_limit(PERF, PERFNEW, OFFLINE)`, deepest staged path <= 259), setup / staging, offline G4 (firewall
outbound-block kit, scoped controls, restoration proof, `-cleanup`), the real-Excel checklist **required** and checked
(`docs/v1.7.0/EXCEL_CHECKLIST_v1.7.0.md`), calibrated timing commands, interruption recovery, evidence return;
`BUNDLE.json` `owner_checks` all **PENDING**. Owner steps: `docs/v1.7.0/OWNER_ATTENDED_STEPS_v1.7.0.md` (DRAFT; `@@BUILD`
values filled at the freeze).

**Real Excel §2.23** `docs/v1.7.0/EXCEL_CHECKLIST_v1.7.0.md`, generated by `docs/v1.7.0/make_excel_checklist_v170.py`:
every quoted line is produced by an openpyxl workbook + `import_xlsx` + the real `LongitudinalInspectorDialog`
(offscreen, two presses, identical text required). C1 – C5 = the v1.6.3 cases (their v1.6.3 fragments still hold);
**C6 new** = AUD163-001: `+01:60` and `+00:99` refused (typed `d03.reshape.invalid_spec`, no write), `+02:00` control
3,600 s. AUD163-002 has no Excel path (stated in the checklist). Full report texts: `ev/kit/excel_checklist_reports.json`.
Regenerate with `--check` at the freeze (integ may change dialog wording).

**PERF170-REV-1** (OWN-170-08): PERF163-REV-1 with the candidate `v170` (target = the final v1.7.0 portable), required
baselines v1.4.0 / v1.5.0 / v1.5.1 byte-identical identities, optional block v1.6.3 (released bytes, official sums
`8d2fbdf2…`, portable / kit re-hashed MATCH), every workload / count / seed / threshold / gate rule unchanged (harness
accepts both files, refuses v163 as candidate). PERF170-C1 (target hash at execution) and PERF170-C2 (optional block)
PENDING OWNER CONFIRMATION. Attended timing 11.6 – 14.4 h in 6 windows (+3 h optional). No CFA/SEM workload added.

## Release tooling (`tools/release/mk_release_v170.py`)

Successor of `mk_release_v160.py` (unchanged; helpers imported). Assembles, never builds / tags / publishes:
`python -I tools/release/mk_release_v170.py --spec <spec.json> (--out <new folder> | --check)`.
- Inputs (portable, source, kit, ATA kit, runner, optional `SX170OB*.zip`) by path + SHA-256 = spec = qualified manifest;
  byte-for-byte copies; source ZIP comment = build commit; portable `_build.json` = clean 1.7.0 build, candidate null.
- Ledgers: EXECUTABLE_MANIFEST.csv, RUNTIME_MANIFEST.json, DEPENDENCIES_LICENSES.csv (R from the portable's DESCRIPTION
  files vs the bundle lock + `r/packages*.lock.json`; lavaan 0.7-4 / semTools / pbivnorm / quadprog REQUIRED with the v170
  lock licenses; THIRD-PARTY-NOTICES.md = repository file with the SEM GPL row), PF_PRESERVED.json (PF v0.19.0 / v0.19.1
  pinned, never rebuilt, replacement refused), PF_v0.19.2_PENDING.json (PENDING, `PF192-P01..P03`, the same ids as
  `f170_rules.PF0192_PENDING`), NEW_FIXTURES_v1.7.0.csv (`FX170-*` ids; collisions refused), evidence member list, both
  privacy-gate reports; SHA256SUMS for assets and ledgers; deterministic.
- Privacy: the v1.6.0 identifier gate + a descending v1.7.0 gate (host / user path / USERPROFILE / e-mails / names /
  computers / any non-placeholder user path / `hostname=`) over assets and ledgers, nested ZIPs at any depth and `.sxp`
  projects cell by cell; self-tests first; allow lines must be used. Refuses an existing output folder; `--check` writes
  nothing.

## Register appends

`docs/v1.7.0/register_v1.7.0.csv`: 36 inherited rows untouched; fresh rows **F001 – F011** appended (Q1, Q2, FREEZE163-02,
FREEZE163-03, kit, ATA, suite of record, offline G4, matched timing, Excel §2.23, release), all **PENDING**, Build
`PENDING_FREEZE`, no Actual; `make_register.py --check`: 0 errors. Tracker mapping column filled for A01–E03 (S170 ids + ATA cases), C03 Integrated, Q01–Q03.

## Tests and evidence

| Run | Scope | Result | Log (`evidence/kit\`) |
|---|---|---|---|
| F170 | `test_v170_kit_fq170.py` (24 incl. 2 real assemblies, measured depth, assembled-runner stage loop, synthetic bind / manifest / preflight, sealed v1.6.3 offline rehearsal) + `test_v170_kit_owner_bundle.py` (4) + `test_v160_kit_fq160.py` | 1 failed (fq160 ATA roster tail: successor edit, then green below), 41 passed; earlier runs red only on the then-unpredeclared S170 ids (`UNBOUND_PLACEHOLDER`, as designed) | `runner/fq170_1.log`, `fq170_2.log`, `fq170_final.log`, `owner_bundle_1.log` |
| inherited runner | `test_v160_kit_fq160` (+ edit), `_bind`, `test_v161_kit_fq161`, `test_v162_kit_fq162`, `test_v163_kit_fq163`, `test_v163_kit_owner_bundle`, `test_v164_runner` | 99 passed | `runner/inherited_runner_final.log` |
| depth | `measure_assembly` F160..F163, F170 | 179 / 194 / 209 / 224 / 227 | `depth/measure_assembly.json` |
| demo | FREEZE163-03 real stage (v164_runner) interrupt / resume / seal | 14 / 14 checks OK | `demo/demo_run2.log`, `demo/DEMO_F170.json`, `demo/Results/` |
| Excel | checklist generation (real dialog, offscreen) | 10 cases, two presses identical | `excel_checklist_reports.json` |
| kit (fork) | S170 source run; red controls; inherited kit / docs / records groups | S170 23 / 23 PASS (max gap 1.05e-8); red sets exact; inherited 58 + 58 (8 declared skips) + 53 passed; remaining failures listed under open items | `kit/s170_final_green.log`, `s170_green_rows.json`, `s170_cases_red_green.log`, `g2..g5*.log` |
| ATA (fork) | `qa/ata_adapter/tests` + test_a6_ata / b2_ata / b2_fix; test_v0120 live + legacy | 347 passed, 225 env-gated skips (+ test_a6_ata 18 passed on rerun); 21 passed | `ata/qa_adapter_tests_4.log`, `ata/test_v0120_live_legacy.log`, `ata/runtime_170_red_green.log` |
| release (fork) | `test_v170_kit_release.py`; inherited release tests | 12 passed; 22 passed | `rel/rel_final.log`, `rel/rel_inherited.log` |
| register | `make_register.py --check` | 0 errors | — |

## Open items

1. **Freeze (not done here, by brief):** set `f170_rules.PENDING_WS170 = ()` after the integ merge; build; bind the ATA
   runtime inventory (`INVENTORY_BOUND_170`); build the ATA pilot kit and run the 0.12.0 pilots (source / frozen /
   killed) + configured suite (>= 492; Python 3.11 + 3.13); assemble F170 with `mk_runner_f170.py` (short output root),
   move it to a root of <= 6 characters (e.g. `<drive>/q7`), bind / seal / `manifest` / `preflight`; Q1 then Q2; real-display
   kit; suite of record with BOTH `--extra-lib`; regenerate `EXCEL_CHECKLIST_v1.7.0.md` with `--check`; re-derive the
   teaching pin if lessons changed; owner bundle from the frozen inputs; fill `@@BUILD` in OWNER_ATTENDED_STEPS; register
   rows F001–F011 then get their actual results (all PENDING now).
2. FREEZE163-02 / -03: wired and demonstrated on a real stage of the source tree; they close only after a Q1 of the frozen
   build passes (register F003 / F004). The POSIX process-group branch of `f170_proc` is still untested (Windows only).
3. Failures outside this brief, reported by the kit fork: (a) the capability-register tests in `test_v161_records` /
   `test_v162_records` / `test_v163_records` already fail on HEAD `7dbfed26` (order-dependent: they passed once in another
   order); (b) `test_v163_kit_cases.py::test_KIT163_red_relative_and_partial_text_parsed`: its red control now fails 6
   checks instead of 2, probably because of the v1.6.4 date corrections (time workstream / integrator to re-derive the
   expected set); (c) `test_KIT170_manual_acceptance_guide_exists` red until the records workstream writes
   `docs/v1.7.0/manual_acceptance_v1.7.0.md`.
4. The release privacy gate's "any user path" check has not met a real portable (compiled binaries may hold build paths:
   reviewed allow lines, never blind waivers); Python licenses come from a fixed table.
5. `docs/v1.7.0/register_v1.7.0.csv` fresh rows F001–F011 were appended here: other workstreams appending in parallel may
   collide on the F### numbers at merge (renumber, never rewrite).
6. Leftover demo folder `<drive>/d7` (top-level drive folder; the agent may not remove it): delete by hand.
7. No CFA/SEM workload in PERF170-REV-1 (thresholds / workloads preserved); adding one is an owner decision.

## Owner questions

1. FREEZE163-02 / -03: may the disposition be re-recorded as "corrected in the successor runner F170" once the frozen
   Q1 passes (wired + demonstrated here)?
2. PERF170-C1 / C2: confirm the frozen v1.7.0 portable hash as the timing target at execution; run the optional v1.6.3
   block or not? (The handoff item 4 text still says "optional v1.6.1 block"; OWN-170-08 replaced it with v1.6.3, which
   is what the protocol and bundle implement.)
3. OK that the matched timing keeps the existing workloads (no SEM timing workload) for v1.7.0?
4. Kit: S170 E03 runs 200,000 rows (million-row handling stays in the source stress suite); acceptable for the kit?
