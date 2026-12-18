# StatExplore 1.6.1 — the owner-run qualification steps (G4)

**Final version for the frozen candidate `e23cff2` (filled 2026-12-17 after the build and binding; every command is
exact and can be pasted as written).** The owner runs these steps personally (INT-161-06); until they exist, G4 is **PENDING_OWNER** (not DEFERRED, never PASS).
Both steps use the exact frozen v1.6.1 candidate below; nothing is rebuilt, and no result of v1.6.0 (build `3b4309b`)
counts for v1.6.1. Plan: [manual_acceptance_v1.6.1.md](manual_acceptance_v1.6.1.md) §3 / §4; protocol:
`docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md` Part A / B + revision PERF161-REV-1
(`tools/perf_protocol_v161_rev1.json`; the optional v1.6.0 block: `tools/perf_protocol_v161_rev1_opt_v160.json`).

## Frozen candidate (the bytes every step uses)

| Item | Value |
|---|---|
| Build commit | `e23cff2` (the full id is in `_build.json` and the source ZIP comment) |
| `StatExplore-1.6.1-portable.zip` | `6a86f9a05f3ab59912f741eb78b85fbd4aedbc52682c73d50dd4d17f5c9b0b42` |
| `StatExplore.exe` | `0a527870de52c519f76edd5a438387463aa4e72a70ae20425ef461f5711c64b0` |
| `StatExplore-1.6.1-Acceptance-Kit.zip` | `48b6e43ad3f3e78f9c3c1b812c24e29f5665a0e49311b2ee055bd8db81289edb` |
| Folder with the frozen inputs (`<IN>`) | `E:\sx_v161_work\freeze\inputs\` |
| Bound qualification runner (`<RUNNER>`) | `E:\sx161fq\` (a short root: the runner refuses a root longer than 20 characters) |
| Frozen source extract (`<SRC>`) | `E:\sx_v161_work\freeze\src_extract\statexplore-1.6.1` |
| Audit Python (`SX_FQ_PYEXE`) | `E:\fq\FQ\.venv\Scripts\python.exe` (the isolated audit venv used for the qualification rounds) |

Baselines (verified 2026-12-17 against the official sums; the harness re-verifies them at every init and block):

| Version | Portable SHA-256 | Official sum |
|---|---|---|
| 1.4.0 | `1d997e3ead6de2cf15abac692f68740e858b806912b4c5da93de550e04e43766` | `E:\sx_v160_work\baseline\v1.4.0\SHA256SUMS.txt` + `Baseline_Assets.csv` |
| 1.5.0 | `3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458` | `E:\sx_v160_work\baseline\v1.5.0\SHA256SUMS.txt` + `Baseline_Assets.csv` |
| 1.5.1 | `589c0f8cb8c8cb74c8a3abf753acd2e8a57a699066643cff9bc1c2b723881b0f` | `E:\sx_v160_work\baseline\v1.5.1\SHA256SUMS.txt` + `Baseline_Assets.csv` |
| 1.6.0 (optional block / A1 rehearsal only) | `92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647` | `E:\sx_v160_work\publish\assets\SHA256SUMS.txt` |

Before each step: close StatExplore, R / RStudio, browsers, emulators and other heavy programs; do not use the PC while
it runs. Open a **normal** (not administrator) Command Prompt for every command.

## A. Offline test (OWN-160-02) — one UAC prompt per round, attended

The round creates temporary Windows Firewall outbound-block rules for **only** the executables of the portable found on
disk (19 expected, as in v1.6.0: `StatExplore.exe`, the bundled `R\bin\...` programs, `R\Tcl\bin\tclsh86.exe` /
`wish86.exe`, the `processx` / `ps` helpers in `rlib\`), checks a positive network control before / during / after,
runs the offline workload (including the v1.6.1 kit topic `aud160_inspector` = case X161) and always removes exactly its
own rules (`SX161-OFFLINE-<stamp>-<n>`). Declining the UAC prompt gives BLOCKED and creates nothing. Never disable the
firewall in general.

### A1. Rehearsal on the official v1.6.0 portable (first; method evidence only, never candidate evidence)

```
set SX_FQ_PYEXE=E:\fq\FQ\.venv\Scripts\python.exe
cd /d E:\sx161fq
"%SX_FQ_PYEXE%" -B f161_offline.py round --contract E:\sx_v161_work\freeze\offline\rehearsal_contract_v160_f161.json --portable-zip E:\sx_v160_work\freeze\inputs\StatExplore-1.6.0-portable.zip --kit-zip E:\sx_v160_work\freeze\inputs\StatExplore-1.6.0-Acceptance-Kit.zip --runs-dir E:\sx_v161_work\freeze\offline\rehearsal\runs --results-dir E:\sx_v161_work\freeze\offline\rehearsal\results
```

Accept the one UAC prompt. Expected: every firewall step works (rules created, verified, control blocked, rules
removed). The rehearsal contract is marked REHEARSAL; the v1.6.0 kit has no X161, so the overall status is not a
candidate result whatever it reads.

### A2. Candidate round (the qualification run)

```
set SX_FQ_PYEXE=E:\fq\FQ\.venv\Scripts\python.exe
cd /d E:\sx161fq
Run_Offline_F161.cmd E:\sx_v161_work\freeze\inputs\StatExplore-1.6.1-portable.zip E:\sx_v161_work\freeze\inputs\StatExplore-1.6.1-Acceptance-Kit.zip
```

Accept the one UAC prompt. Result line `Status: PASS / FAIL / BLOCKED`; evidence
`E:\sx161fq\Results\SX_F161_OFFLINE_<stamp>.zip`. Keep the result also when it is FAIL or BLOCKED.

**The 20 s GUI smoke (both rounds):** a StatExplore window opens by itself on the real display for about 20 seconds and
closes by itself. Do not click, type or move it; confirm it appeared (title `StatExplore 1.6.1`, or `1.6.0` in the
rehearsal) and tell the developer if an error dialog was shown.

## B. Matched performance (OWN-160-20 / -21, PERF161-REV-1) — idle, attended blocks

For every block, in a **normal** Command Prompt:

```
set SX_PERF_PYTHON=%USERPROFILE%\Desktop\My stuff\statexplore\.venv\Scripts\python.exe
cd /d E:\sx_v161_work\freeze\src_extract\statexplore-1.6.1\tools
```

Each block verifies the artifacts, prints the attestation and waits for **Enter**; then leave the PC idle. **Check the
first run's `loaded=` line before walking away** (it must not say LOADED).

### B0. Session setup — DONE by the developer on 2026-12-17 (no timing; log `E:\sx_v161_work\freeze\perf\init_log.txt`;
interpreter `%USERPROFILE%\Desktop\My stuff\statexplore\.venv\Scripts\python.exe`, CPython 3.11.1, the same `SX_PERF_PYTHON` as the blocks)

```
"%SX_PERF_PYTHON%" -B sx_bench_frozen.py init --session E:\sx_v161_work\perf\G4_v161 --spec E:\sx_v161_work\freeze\perf\perf_spec_v161.json --candidate v161 --primary v151 --official-sums E:\sx_v160_work\in\References\Baseline_Assets.csv --official-sums E:\sx_v160_work\baseline\v1.4.0\SHA256SUMS.txt --official-sums E:\sx_v160_work\baseline\v1.5.0\SHA256SUMS.txt --official-sums E:\sx_v160_work\baseline\v1.5.1\SHA256SUMS.txt --reps-per-block 7 --sx001 E:\sx_a3_work\pf\StatExplore_Permanent_Fixtures_v0.16.0\datasets\SX001_Independent_Groups.csv --protocol-revision perf_protocol_v161_rev1.json
```

(4 artifacts v140 / v150 / v151 / v161, candidate v161, primary v151, 2 warm-ups + 20 valid repetitions, ≤ 30 attempts,
3 planned blocks; the spec is `E:\sx_v161_work\freeze\perf\perf_spec_v161_TEMPLATE.json` filled with the candidate.)

### B1–B3. Matched four-version blocks (~2.3 h each)

```
perf_block.bat E:\sx_v161_work\perf\G4_v161 1
perf_block.bat E:\sx_v161_work\perf\G4_v161 2
perf_block.bat E:\sx_v161_work\perf\G4_v161 3
```

One block per idle window. Only after a LOADED or killed repetition: `perf_block.bat E:\sx_v161_work\perf\G4_v161 4`
(~50 min). Status at any time: `"%SX_PERF_PYTHON%" -B sx_bench_frozen.py status --session E:\sx_v161_work\perf\G4_v161`.

### B4–B5. New-only workloads (calibration, then timing; as PERF-REV-2)

The id list **must be in quotes**; paste the commands as written (the candidate folder is the extracted frozen
portable, the last path the published v1.5.1 runner that holds the inherited driver).

| Block | Command | Estimate |
|---|---|---|
| B4 calibration A | `perf_new_block.bat calibration E:\sx_v161_work\freeze\perf\art\v161\StatExplore E:\sx_v161_work\perf\NW_cal_A "LM-W02,MI-W11,ME-W01,PW-W01" E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner` | ~1.9 h |
| B5 timing A | `perf_new_block.bat timing E:\sx_v161_work\freeze\perf\art\v161\StatExplore E:\sx_v161_work\perf\NW_tim_A "LM-W02,MI-W11,ME-W01,PW-W01" E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner E:\sx_v161_work\perf\NW_cal_A\summary.json` | ~1.9 h |

**Required owner-attended idle time ≈ 6.6 h (B1–B3, harness estimate) + 3.8 h (B4–B5) ≈ 10.5 h in 5 windows.**

### O. Optional, separate v1.6.0 baseline (only if the owner wants it; reported separately, never part of G4)

The developer initialises O0 only if the owner asks for it (not done). Owner's choice between (a) a two-artifact v1.6.0 vs v1.6.1 session, ~3 h:

```
(developer, O0) "%SX_PERF_PYTHON%" -B sx_bench_frozen.py init --session E:\sx_v161_work\perf\OPT_v160_v161 --spec E:\sx_v161_work\freeze\perf\perf_spec_opt160.json --candidate v161 --primary v160 --official-sums E:\sx_v160_work\publish\assets\SHA256SUMS.txt --reps-per-block 10 --protocol-revision perf_protocol_v161_rev1_opt_v160.json
perf_block.bat E:\sx_v161_work\perf\OPT_v160_v161 1
perf_block.bat E:\sx_v161_work\perf\OPT_v160_v161 2
```

or (b) the existing, still unused v1.6.0 four-version session `E:\sx_v160_work\perf\G4_v160` (~6.6 h, v1.6.0's own
result, run with the v1.6.0 frozen source tools as in `docs/v1.6.0/OWNER_ATTENDED_STEPS.md` B1–B3).

## Interruption and cleanup

- Offline round interrupted (window closed, PC restarted): `Run_Offline_F161.cmd -cleanup <stamp>` from `E:\sx161fq`
  (one more UAC prompt; `<stamp>` is printed at the start and names the run folder), then check in `wf.msc` → Outbound
  Rules that no `SX161-OFFLINE-*` rule remains. Keep the interrupted run folder (it is evidence).
- Performance block interrupted: do nothing to the session folder; tell the developer. The harness records the
  repetitions done; the block is re-run as planned (a re-run block, never an edit of results).
- Never delete a session, results ZIP or run folder; raw sessions and cleanup records go back to the developer privately.

## What the developer does after

1. Offline: verify the A2 results ZIP and its rule-cleanup record; `bind_f161.py offline` evidence; record in the Run
   register (OFFLINE) and the Gate register (G4 offline part).
2. Performance: `"%SX_PERF_PYTHON%" -B sx_bench_frozen.py compare-session --session E:\sx_v161_work\perf\G4_v161` →
   `comparison_session.json/.md`; every flag gets a root cause and an owner disposition (no threshold changes); then in
   `E:\sx161fq`: `bind_f161.py perf --session E:\sx_v161_work\perf\G4_v161\session.json --source-dir <SRC>
   --calibration E:\sx_v161_work\perf\NW_cal_A\summary.json` and `bind_f161.py seal`.
3. The optional v1.6.0 block (if run) is compared separately and reported as v1.6.0 baseline information only.
4. G4 becomes PASS only when both owner runs exist and pass; otherwise it stays PENDING_OWNER / FAIL as measured.

## What is NOT asked of the owner

Build, suite of record, real-display kit, ATA, Q1, Q2, traceability re-run and the privacy scan are run by the developer
side on these bytes. The 20 s GUI smoke of A is the only GUI step for the owner.
