# StatExplore 1.7.1 — the owner-run checks (G4: real Excel §2.23, offline, matched performance)

**FINAL for the frozen v1.7.1 candidate `ce067660`.** The values come from the frozen build and the owner bundle built from it
(`tools/fq171/mk_owner_bundle_f171.py`); this page then travels with the bundle. The owner runs these checks personally on the **final Windows portable**
(integrated candidate item 4; OWN-170-08). Until they exist and are reviewed, every check below is **PENDING** (G4
PENDING_OWNER; never PASS from the bundle alone), except the offline round A, which the owner deferred (OWN-170-10,
2026-12-24): it is recorded as **OWNER_DEFERRED**, never as passed, and its steps stay below for when the owner runs it. Nothing is rebuilt; no result of v1.7.0 (build
`3d2316f9`) or of an earlier bundle counts for v1.7.1, and the bundle SX170OB is never used to test new bytes.
**Do not start the long timing run before the final candidate is identified and the two confirmations in part B are given.**

| Owner check | Status |
|---|---|
| A. Offline G4 (A1 rehearsal + A2 candidate round) | OWNER_DEFERRED (OWN-170-10, owner decision 2026-12-24; a deferral, not a pass) |
| B. Matched timing (PERF171-REV-1) | PENDING; the target and the optional block are to be confirmed by the owner first |
| C. Real Excel §2.23 (C1 – C6) | PENDING |

## Portable-first: everything comes from the owner bundle SX171OB

The developer delivers one folder, the owner bundle **SX171OB**. Copy it unchanged to a short folder on any local drive
(bundle root at most **40** characters, e.g. a folder directly below a drive root) and run everything from there. Every
path below is relative to the bundle root; the bundle never assumes a drive letter or a developer folder, and its own
`Preflight.cmd` checks that.

| Item | Value |
|---|---|
| Build commit | `ce067660949b6f176dba1c6e7307e3dbba4a9e8f` |
| `StatExplore-1.7.1-portable.zip` | `bd150adcc73e69fc8eb80e1be84d55662b2b9d33d8ccc2848816ce1af4df683c` |
| `StatExplore.exe` | `87e5f199cd6b68420e68c7ab15d1a5fd8d079fd871ca963b7829f7c91a00727d` |
| `StatExplore-1.7.1-Acceptance-Kit.zip` | `086f6afa54ce3088185355b4410f590f4069e271e99ca5bcc11bd6c95e71f81f` (kit SX-ACC-1.7.1-1 = SX-ACC-1.7.0-1 532 / 12 + X171) |
| Bound runner | `StatExplore-1.7.1-Qualification-Runner` 1.0.0-F171.0 (bound and sealed; bundle copy `inputs\runner\runner_bound_raw.zip` `ed4d41c1735cbf6b51754ba487ee0f78b55e5336a8543b4d49195cad20eb6730`) |
| Owner bundle `SHA256SUMS.txt` | `f210ece88232b2b18934af7d72695ba3f4c103ef3d80566060ef65a0f19ab445` (compare with the delivery note before anything else) |
| Protocol | PERF171-REV-1 `tools/perf_protocol_v171_rev1.json` (`ee5e5e07ee64312966cca353aa7214b1e1660ba8c9e43901ed46a05da6b1c01d`); optional v1.6.3 block `tools/perf_protocol_v171_rev1_opt_v163.json` (`005c96d1df353b7191246e27cd817a6dba5f186c420add9cdab77f13b2bbe800`) |
| Excel checklist | `docs/v1.7.1/EXCEL_CHECKLIST_v1.7.1.md` (in the bundle as `inputs\excel\EXCEL_CHECKLIST_v1.7.1.md`) |

Prerequisites (the preflight checks them and installs nothing): Windows 10 / 11 64-bit with every firewall profile
enabled; CPython 3.11 x64 with numpy (and PyInstaller) for the timing harness (`SX_PERF_PYTHON`); a Python 3.11+ for
staging and the runner (`SX_FQ_PYEXE`); Microsoft Excel (desktop) for part C; the free disk space the preflight prints.

**Short paths (FREEZE163-02 corrected in the successor runner).** The runner root limit is now derived per planned
stage from measured depths. The owner rounds (offline, performance) run no nested assembly, so their runner root may
have up to **20** characters (default `%SystemDrive%\sx171fq`). A Q1 round of this runner needs at most **6** characters
(measured: its `v171_kit` stage writes 252 characters below the root), e.g. `E:\q8`; the runner refuses a longer root
before any stage starts.

## 0. Session initialization and preflight (read-only)

1. Open a **normal** (not administrator) Command Prompt in the bundle root; run `SetEnv.cmd` (sets `SXB`, and the two
   Python paths if you give them).
2. `Preflight.cmd`. Expected `PREFLIGHT: READY`: every file verified by SHA-256 relative to the bundle root, nothing
   unlisted, bundle root <= 40, runner root <= 20, deepest staged path <= 259, every firewall profile enabled, no
   `SX171-OFFLINE-*` rule left. The record is written to `evidence\preflight\`. If it is not READY, stop and send the
   record.
3. `Stage.cmd` once: extracts the candidate, the baselines and the v1.5.1 runner under `work\`, places the bound F171
   runner in `%SX_RUNNER_ROOT%` (its own `bind_f171.py preflight` must print `PREFLIGHT CLEAN`) and writes the
   performance specs. Run `Preflight.cmd` again afterwards.

## A. Offline G4 — one UAC prompt per round, attended

**Status: OWNER_DEFERRED (OWN-170-10).** Run it only when the owner decides to; until then nothing here counts as run.

Temporary outbound-block rules scoped to exactly the portable's bundled executables, a **positive network control**
before / during / after, the offline workload (including the CFA/SEM kit cases S170 and X171: lavaan fits through the bundled R
library), then exactly those rules removed with a cleanup record and a **restoration proof** (unrelated rules, every
profile and the netsh state equal before and after). **The general firewall stays enabled; never disable it.**

- **A1 rehearsal** on the published v1.6.3 portable (method evidence only, never candidate evidence): bundle README
  section A1, contract `inputs\rehearsal\rehearsal_contract_v163_f171.json` (generated by
  `tools/fq171/mk_offline_rehearsal_f171.py` from the sealed v1.6.3 offline contract `c28463ab…`).
- **A2 candidate round**: from `%SX_RUNNER_ROOT%`, `Run_Offline_F171.cmd` with `inputs\candidate\StatExplore-1.7.1-portable.zip`
  and `inputs\candidate\StatExplore-1.7.1-Acceptance-Kit.zip` (the sealed contract `contracts\offline_f171.json` of the
  bound runner). Keep the result also when it is FAIL or BLOCKED.
- The 20 s GUI smoke: a window titled `StatExplore 1.7.1` (`1.6.3` in A1) opens and closes by itself; do not touch it.

## B. Matched performance — idle, attended blocks (PERF171-REV-1, OWN-170-08)

**To be confirmed by the owner before the first block:** the target (proposed: this final v1.7.1 portable, label `v171`) and
the optional historical block (proposed: not run; v1.6.3 if you want it). Required baselines: v1.4.0 / v1.5.0 / v1.5.1
(identities retained unchanged). Every workload,
repetition count, block size, seed, threshold and the gate rule are unchanged. Confirm in
writing: **PERF171-C1** (the portable hash in the bundle is the timing target) and **PERF171-C2** (optional block or not).

- B0 `Session_Init.cmd` (no timing; prints the harness estimate for your computer).
- B1 – B3 `work\src\statexplore-1.7.1\tools\perf_block.bat "%SXB%\work\G4_v171" 1` / `2` / `3` (about 2.3 h each, idle PC;
  check the first `loaded=` line before walking away).
- B4 calibration A and B5 timing A of the new-only workloads (`perf_new_block.bat`, bundle README B4).
- `sx_bench_frozen.py compare-session --session "%SXB%\work\G4_v171"` after the last block.
- Optional O1 – O2 (only after PERF171-C2): `Session_Init_Optional_v163.cmd`, then `perf_block.bat "%SXB%\work\OPT_v163_v171" 1` / `2`
  (separate session, never part of G4).
- Calibrated timing: about 11.6 – 14.4 h in 6 windows (attended_timing_v171 of the protocol; B0 prints the authoritative
  estimate); optional block +3 h in 2 windows.

Never run unattended in the sense of using the PC meanwhile; close other programs. No CFA/SEM workload is in the timed
set (the protocol keeps the existing workloads and thresholds; a SEM timing workload would be a new revision you decide).

## C. Real Excel checks §2.23

Follow `inputs\excel\EXCEL_CHECKLIST_v1.7.1.md` (generated by `docs/v1.7.1/make_excel_checklist_v171.py`; every quoted
line was produced by the same workbook, import and Inspect dialog on the candidate's source tree). The cases
C1 – C6 are those of v1.7.0 (AUD161-001 blank Excel date, "now" twice, a fixed date twice, two distinct dates, origins now /
today; **C6**, internal v1.6.4 correction AUD163-001): invalid UTC offset minutes `+01:60` / `+00:99` refused
with a typed error before any write, and the `+02:00` control giving 3,600 seconds. Save the workbooks, screenshots
and `EXCEL_RESULTS.txt` in `evidence\excel\`. AUD163-002 (time-zone folds) has no Excel path and is not a part-C case.

## Interruption recovery

- Offline round interrupted: from `%SX_RUNNER_ROOT%` run `Run_Offline_F171.cmd -cleanup <stamp>` (one more UAC prompt),
  then `Preflight.cmd` (no `SX171-OFFLINE-*` rule, every profile enabled). Keep the interrupted run folder (evidence).
- Performance block interrupted: do nothing to `work\G4_v171`; re-run the same block command (the harness resumes whole
  repetitions). `Status.cmd` lists what exists.
- Staging interrupted: delete only `work\` (never `evidence\`) and run `Stage.cmd` again.
- Q1 / Q2 runner rounds (developer-run): the runner now contains every stage process tree in a Windows Job Object. To
  stop a running stage, create the file `STOP_F171` in the runner root: the whole stage tree is ended (nothing else),
  the attempt is sealed as adverse evidence and no further stage starts. Delete `STOP_F171` and start the same round
  again with `--retry-blocked`: the earlier attempt is kept append-only and the stage runs in a fresh folder.
- Never delete a session, results ZIP, run folder, seal record or preflight record.

## D. Evidence return

`Collect_Evidence.cmd`: one ZIP `evidence\collected\SX171_OWNER_EVIDENCE_<stamp>.zip` with its own `SHA256SUMS.txt`
(preflight / stage records, performance sessions without the copied application folders, offline results and session
folders, the Excel folder, the runner binding); it prints its SHA-256. Send that ZIP privately and unchanged; it passes
the evidence sanitizer before any further use (owner paths can appear in preflight records). Owner checks stay PENDING
until the returned evidence is reviewed against the final build.
