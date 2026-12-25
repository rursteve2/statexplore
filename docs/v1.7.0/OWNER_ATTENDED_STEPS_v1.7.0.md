# StatExplore 1.7.0 — the owner-run checks (G4: real Excel §2.23, offline, matched performance)

**FINAL for the frozen v1.7.0 candidate `3d2316f9` (2026-12-25).** Every value below comes from the frozen build and the
owner bundle built from it (`tools/fq170/mk_owner_bundle_f170.py`),
and this page then travels with the bundle. The owner runs these checks personally on the **final Windows portable**
(integrated candidate item 4; OWN-170-08). Until they exist and are reviewed, every check below is **PENDING** (G4
PENDING_OWNER; never PASS from the bundle alone), except the offline round A, which the owner deferred (OWN-170-10,
2026-12-24): it is recorded as **OWNER_DEFERRED**, never as passed, and its steps stay below for when the owner runs it. Nothing is rebuilt; no result of v1.6.3 (build
`45b4b87`) or of an earlier bundle counts for v1.7.0, and the old SX163OB bundle is never used to test new bytes.

| Owner check | Status |
|---|---|
| A. Offline G4 (A1 rehearsal + A2 candidate round) | OWNER_DEFERRED (OWN-170-10, owner decision 2026-12-24; a deferral, not a pass) |
| B. Matched timing (PERF170-REV-1; optional v1.6.3 block) | PENDING |
| C. Real Excel §2.23 (C1 – C6) | PENDING |

## Portable-first: everything comes from the owner bundle SX170OB

The developer delivers one folder, the owner bundle **SX170OB**. Copy it unchanged to a short folder on any local drive
(bundle root at most **40** characters, e.g. a folder directly below a drive root) and run everything from there. Every
path below is relative to the bundle root; the bundle never assumes a drive letter or a developer folder, and its own
`Preflight.cmd` checks that.

| Item | Value |
|---|---|
| Build commit | `3d2316f9c3df75801374d7aa395372003e86a318` |
| `StatExplore-1.7.0-portable.zip` | `7850e9094d9d2570feeeef426c93d3c070045716ee20ac6e1eaf10e672213ecf` |
| `StatExplore.exe` | `f76fc4a23d24d88f6faf480ef56cddc0f2f879a5c61ddde9a96e6bd8580fba19` |
| `StatExplore-1.7.0-Acceptance-Kit.zip` | `20953966ac37d1e3d76a02621f8afd35214bd497648bbf6e751b4f4d37f2500a` (kit SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 509 / 12 + S170) |
| Bound runner | `StatExplore-1.7.0-Qualification-Runner` 1.0.0-F170.0 (bound and sealed; bundle copy `inputs\runner\runner_bound_raw.zip` `5d0b9ce501e0d41c87a1e817e1a18012f0c960a6e6500c1b2fb8ed4196d0889b`) |
| Owner bundle `SHA256SUMS.txt` | `f59af2298a85ea648362e7b64e0be7f4150ffa00b47dfb69f8d48a6e08519d5f` (compare with the delivery note before anything else) |
| Protocol | PERF170-REV-1 `tools/perf_protocol_v170_rev1.json` (`cd9d1155df397fafa19bff4abf98210b931dc13436db193a11387f5f3ddec7be`); optional v1.6.3 block `tools/perf_protocol_v170_rev1_opt_v163.json` (`28888593e17c51e1df79bd68970567167d0c46895cb4f39705a33a01a33d49b7`) |
| Excel checklist | `docs/v1.7.0/EXCEL_CHECKLIST_v1.7.0.md` (in the bundle as `inputs\excel\EXCEL_CHECKLIST_v1.7.0.md`) |

Prerequisites (the preflight checks them and installs nothing): Windows 10 / 11 64-bit with every firewall profile
enabled; CPython 3.11 x64 with numpy (and PyInstaller) for the timing harness (`SX_PERF_PYTHON`); a Python 3.11+ for
staging and the runner (`SX_FQ_PYEXE`); Microsoft Excel (desktop) for part C; the free disk space the preflight prints.

**Short paths (FREEZE163-02 corrected in the successor runner).** The runner root limit is now derived per planned
stage from measured depths. The owner rounds (offline, performance) run no nested assembly, so their runner root may
have up to **20** characters (default `%SystemDrive%\sx170fq`). A Q1 round of this runner needs at most **6** characters
(measured: its `v170_kit` stage writes 252 characters below the root), e.g. `E:\q7`; the runner refuses a longer root
before any stage starts.

## 0. Session initialization and preflight (read-only)

1. Open a **normal** (not administrator) Command Prompt in the bundle root; run `SetEnv.cmd` (sets `SXB`, and the two
   Python paths if you give them).
2. `Preflight.cmd`. Expected `PREFLIGHT: READY`: every file verified by SHA-256 relative to the bundle root, nothing
   unlisted, bundle root <= 40, runner root <= 20, deepest staged path <= 259, every firewall profile enabled, no
   `SX170-OFFLINE-*` rule left. The record is written to `evidence\preflight\`. If it is not READY, stop and send the
   record.
3. `Stage.cmd` once: extracts the candidate, the baselines and the v1.5.1 runner under `work\`, places the bound F170
   runner in `%SX_RUNNER_ROOT%` (its own `bind_f170.py preflight` must print `PREFLIGHT CLEAN`) and writes the
   performance specs. Run `Preflight.cmd` again afterwards.

## A. Offline G4 — one UAC prompt per round, attended

**Status: OWNER_DEFERRED (OWN-170-10).** Run it only when the owner decides to; until then nothing here counts as run.

Temporary outbound-block rules scoped to exactly the portable's bundled executables, a **positive network control**
before / during / after, the offline workload (including the CFA/SEM kit case S170: lavaan fits through the bundled R
library), then exactly those rules removed with a cleanup record and a **restoration proof** (unrelated rules, every
profile and the netsh state equal before and after). **The general firewall stays enabled; never disable it.**

- **A1 rehearsal** on the published v1.6.3 portable (method evidence only, never candidate evidence): bundle README
  section A1, contract `inputs\rehearsal\rehearsal_contract_v163_f170.json` (generated by
  `tools/fq170/mk_offline_rehearsal_f170.py` from the sealed v1.6.3 offline contract `c28463ab…`).
- **A2 candidate round**: from `%SX_RUNNER_ROOT%`, `Run_Offline_F170.cmd` with `inputs\candidate\StatExplore-1.7.0-portable.zip`
  and `inputs\candidate\StatExplore-1.7.0-Acceptance-Kit.zip` (the sealed contract `contracts\offline_f170.json` of the
  bound runner). Keep the result also when it is FAIL or BLOCKED.
- The 20 s GUI smoke: a window titled `StatExplore 1.7.0` (`1.6.3` in A1) opens and closes by itself; do not touch it.

## B. Matched performance — idle, attended blocks (PERF170-REV-1, OWN-170-08)

Target = **this final v1.7.0 portable** (label `v170`); required baselines v1.4.0 / v1.5.0 / v1.5.1 (identities retained
unchanged from PERF163-REV-1); optional historical block = **v1.6.3** (replaces the v1.6.1 block). Every workload,
repetition count, block size, seed, threshold and the gate rule are unchanged. Before the first block, confirm in
writing: **PERF170-C1** (the frozen v1.7.0 portable hash in the bundle is the timing target) and **PERF170-C2**
(whether the optional v1.6.3 block is run).

- B0 `Session_Init.cmd` (no timing; prints the harness estimate for your computer).
- B1 – B3 `work\src\statexplore-1.7.0\tools\perf_block.bat "%SXB%\work\G4_v170" 1` / `2` / `3` (about 2.3 h each, idle PC;
  check the first `loaded=` line before walking away).
- B4 calibration A and B5 timing A of the new-only workloads (`perf_new_block.bat`, bundle README B4).
- `sx_bench_frozen.py compare-session --session "%SXB%\work\G4_v170"` after the last block.
- Optional O1 – O2 (only after PERF170-C2): `Session_Init_Optional_v163.cmd`, then `perf_block.bat "%SXB%\work\OPT_v163_v170" 1` / `2`
  (separate session, never part of G4).
- Calibrated timing: about 11.6 – 14.4 h in 6 windows (attended_timing_v170 of the protocol; B0 prints the authoritative
  estimate); optional block +3 h in 2 windows.

Never run unattended in the sense of using the PC meanwhile; close other programs. No CFA/SEM workload is in the timed
set (the protocol keeps the existing workloads and thresholds; a SEM timing workload would be a new revision you decide).

## C. Real Excel checks §2.23

Follow `inputs\excel\EXCEL_CHECKLIST_v1.7.0.md` (generated by `docs/v1.7.0/make_excel_checklist_v170.py`; every quoted
line was produced by the same workbook, import and Inspect dialog on the candidate's source tree). Cases C1 – C5 are
the v1.6.3 cases (AUD161-001 blank Excel date, "now" twice, a fixed date twice, two distinct dates, origins now /
today); **C6 is new** (internal v1.6.4 correction AUD163-001): invalid UTC offset minutes `+01:60` / `+00:99` refused
with a typed error before any write, and the `+02:00` control giving 3,600 seconds. Save the workbooks, screenshots
and `EXCEL_RESULTS.txt` in `evidence\excel\`. AUD163-002 (time-zone folds) has no Excel path and is not a part-C case.

## Interruption recovery

- Offline round interrupted: from `%SX_RUNNER_ROOT%` run `Run_Offline_F170.cmd -cleanup <stamp>` (one more UAC prompt),
  then `Preflight.cmd` (no `SX170-OFFLINE-*` rule, every profile enabled). Keep the interrupted run folder (evidence).
- Performance block interrupted: do nothing to `work\G4_v170`; re-run the same block command (the harness resumes whole
  repetitions). `Status.cmd` lists what exists.
- Staging interrupted: delete only `work\` (never `evidence\`) and run `Stage.cmd` again.
- Q1 / Q2 runner rounds (developer-run): the runner now contains every stage process tree in a Windows Job Object. To
  stop a running stage, create the file `STOP_F170` in the runner root: the whole stage tree is ended (nothing else),
  the attempt is sealed as adverse evidence and no further stage starts. Delete `STOP_F170` and start the same round
  again with `--retry-blocked`: the earlier attempt is kept append-only and the stage runs in a fresh folder.
- Never delete a session, results ZIP, run folder, seal record or preflight record.

## D. Evidence return

`Collect_Evidence.cmd`: one ZIP `evidence\collected\SX170_OWNER_EVIDENCE_<stamp>.zip` with its own `SHA256SUMS.txt`
(preflight / stage records, performance sessions without the copied application folders, offline results and session
folders, the Excel folder, the runner binding); it prints its SHA-256. Send that ZIP privately and unchanged; it passes
the evidence sanitizer before any further use (owner paths can appear in preflight records). Owner checks stay PENDING
until the returned evidence is reviewed against the final build.
