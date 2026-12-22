# StatExplore 1.6.2 — the owner-run qualification steps (G4)

**DRAFT, prepared before the build (2026-12-21). Do not run anything yet.** Every `@@…@@` value is filled by the
developer after the frozen candidate is built and bound (final commands, verified paths and hashes); the developer then
sends the final version of this page. The owner runs these steps personally on the final Windows portable (OWN-162-07);
until they exist, G4 is **PENDING_OWNER** (not DEFERRED, never PASS). Both steps use the exact frozen v1.6.2 candidate
below; nothing is rebuilt, and no result of v1.6.1 (build `e23cff2`) counts for v1.6.2. Plan:
[manual_acceptance_v1.6.2.md](manual_acceptance_v1.6.2.md) §3 / §4; protocol: `docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md`
Part A / B + revision PERF162-REV-1 (`@@PERF_PROTOCOL_V162@@`; the optional v1.6.1 block: `@@PERF_PROTOCOL_OPT_V161@@`;
FQ162 workstream, runner 1.0.0-F162.0).

## Frozen candidate (the bytes every step uses)

| Item | Value |
|---|---|
| Build commit | `@@BUILD_COMMIT@@` (the full id is in `_build.json` and the source ZIP comment) |
| `StatExplore-1.6.2-portable.zip` | `@@PORTABLE_SHA256@@` |
| `StatExplore.exe` | `@@EXE_SHA256@@` |
| `StatExplore-1.6.2-Acceptance-Kit.zip` | `@@KIT_SHA256@@` |
| Folder with the frozen inputs (`<IN>`) | `@@INPUTS_DIR@@` |
| Bound qualification runner (`<RUNNER>`) | `@@RUNNER_ROOT@@` (a short root: the runner refuses a root longer than 20 characters) |
| Frozen source extract (`<SRC>`) | `@@SRC_EXTRACT@@` |
| Audit Python (`SX_FQ_PYEXE`) | `@@AUDIT_PYTHON@@` (isolated audit venv; the developer names it) |

Baselines (verified for v1.6.1 on 2026-12-17 against the official sums; re-verified by the developer for v1.6.2 on
`@@BASELINE_VERIFY_DATE@@`; the harness re-verifies them at every init and block):

| Version | Portable SHA-256 | Official sum |
|---|---|---|
| 1.4.0 | `1d997e3ead6de2cf15abac692f68740e858b806912b4c5da93de550e04e43766` | `E:\sx_v160_work\baseline\v1.4.0\SHA256SUMS.txt` + `Baseline_Assets.csv` |
| 1.5.0 | `3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458` | `E:\sx_v160_work\baseline\v1.5.0\SHA256SUMS.txt` + `Baseline_Assets.csv` |
| 1.5.1 | `589c0f8cb8c8cb74c8a3abf753acd2e8a57a699066643cff9bc1c2b723881b0f` | `E:\sx_v160_work\baseline\v1.5.1\SHA256SUMS.txt` + `Baseline_Assets.csv` |
| 1.6.1 (optional block / A1 rehearsal only) | `6a86f9a05f3ab59912f741eb78b85fbd4aedbc52682c73d50dd4d17f5c9b0b42` | `E:\sx_v161_work\publish161\assets\SHA256SUMS.txt` |

Candidate substitutions for owner confirmation (PERF162-REV-1): the v1.6.2 candidate takes the place of v1.6.1 in the
four-version comparison; the official v1.4.0 / v1.5.0 / v1.5.1 baselines, thresholds and comparison rules are unchanged;
the optional baseline block is v1.6.1 (was v1.6.0).

Before each step: close StatExplore, R / RStudio, browsers, emulators and other heavy programs; do not use the PC while
it runs. Open a **normal** (not administrator) Command Prompt for every command.

## A. Offline test (OWN-160-02, OWN-162-07) — one UAC prompt per round, attended

The round creates temporary Windows Firewall outbound-block rules **scoped to only** the executables of the portable
found on disk (`@@OFFLINE_EXE_COUNT@@` expected: `StatExplore.exe`, the bundled `R\bin\...` programs,
`R\Tcl\bin\tclsh86.exe` / `wish86.exe`, the `processx` / `ps` helpers in `rlib\`), checks a **positive network control**
before / during / after (the control must reach the network before and after and be blocked during), runs the offline
workload (including the v1.6.2 kit topic for case X162) and always removes exactly its own rules
(`SX162-OFFLINE-<stamp>-<n>`), writing a cleanup record and a **restoration proof** (the outbound rule set and the
firewall profile state equal to the state recorded before the round). Declining the UAC prompt gives BLOCKED and creates
nothing. **The general firewall stays enabled; never disable it.**

### A1. Rehearsal on the official v1.6.1 portable (first; method evidence only, never candidate evidence)

```
set SX_FQ_PYEXE=@@AUDIT_PYTHON@@
cd /d @@RUNNER_ROOT@@
@@OFFLINE_REHEARSAL_COMMAND@@
```

Accept the one UAC prompt. Expected: every firewall step works (rules created, verified, control blocked, rules
removed, restoration proof written). The rehearsal contract is marked REHEARSAL; the v1.6.1 kit has no X162, so the
overall status is not a candidate result whatever it reads.

### A2. Candidate round (the qualification run)

```
set SX_FQ_PYEXE=@@AUDIT_PYTHON@@
cd /d @@RUNNER_ROOT@@
@@OFFLINE_CANDIDATE_COMMAND@@
```

Accept the one UAC prompt. Result line `Status: PASS / FAIL / BLOCKED`; evidence `@@OFFLINE_RESULTS_ZIP_PATTERN@@`. Keep
the result also when it is FAIL or BLOCKED (failed attempts are preserved).

**The 20 s GUI smoke (both rounds):** a StatExplore window opens by itself on the real display for about 20 seconds and
closes by itself. Do not click, type or move it; confirm it appeared (title `StatExplore 1.6.2`, or `1.6.1` in the
rehearsal) and tell the developer if an error dialog was shown.

## B. Matched performance (OWN-160-20 / -21, PERF162-REV-1) — idle, attended blocks

For every block, in a **normal** Command Prompt:

```
set SX_PERF_PYTHON=@@PERF_PYTHON@@
cd /d @@SRC_EXTRACT@@\tools
```

Each block verifies the artifacts, prints the attestation and waits for **Enter**; then leave the PC idle. **Check the
first run's `loaded=` line before walking away** (it must not say LOADED).

### B0. Session setup — done by the developer after the build (no timing)

```
@@PERF_INIT_COMMAND@@
```

(4 artifacts v140 / v150 / v151 / v162, candidate v162, primary v151, 2 warm-ups + 20 valid repetitions, ≤ 30 attempts,
3 planned blocks; the spec `@@PERF_SPEC_V162@@` filled with the candidate; calibrated budgets `@@PERF_BUDGETS@@`.)

### B1–B3. Matched four-version blocks (~2.3 h each)

```
perf_block.bat @@PERF_SESSION@@ 1
perf_block.bat @@PERF_SESSION@@ 2
perf_block.bat @@PERF_SESSION@@ 3
```

One block per idle window. Only after a LOADED or killed repetition: `perf_block.bat @@PERF_SESSION@@ 4`. Status at any
time: `"%SX_PERF_PYTHON%" -B sx_bench_frozen.py status --session @@PERF_SESSION@@`.

### B4–B5. New-only workloads (calibration, then timing; as PERF-REV-2)

The id list **must be in quotes**. `<APP162>` = `@@APP162@@` (the extracted candidate `StatExplore` folder), `<F151>` =
`E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner`.

| Block | Command | Estimate |
|---|---|---|
| B4 calibration A | `@@PERF_NEW_CALIBRATION_COMMAND@@` | ~1.9 h |
| B5 timing A | `@@PERF_NEW_TIMING_COMMAND@@` | ~1.9 h |

**Required owner-attended idle time ≈ `@@PERF_TOTAL_HOURS@@` h in 5 windows** (harness estimate after B0).

### O. Optional, separate v1.6.1 baseline (only if the owner wants it; reported separately, never part of G4)

```
@@PERF_OPT_V161_COMMANDS@@
```

## Interruption, cleanup and restoration

- Offline round interrupted (window closed, PC restarted): `@@OFFLINE_CLEANUP_COMMAND@@` from `@@RUNNER_ROOT@@` (one more
  UAC prompt; `<stamp>` is printed at the start and names the run folder), then check in `wf.msc` → Outbound Rules that
  no `SX162-OFFLINE-*` rule remains and that the firewall is still **on** for every profile; the cleanup writes the
  restoration proof. Keep the interrupted run folder (it is evidence).
- Performance block interrupted: do nothing to the session folder; tell the developer. The harness records the
  repetitions done; the block is re-run as planned (a re-run block, never an edit of results).
- Never delete a session, results ZIP or run folder; raw sessions and cleanup records go back to the developer privately.

## What the developer does after

1. Offline: verify the A2 results ZIP, its rule-cleanup record and the restoration proof; bind the offline evidence in
   the FQ162 runner; record in the Run register (OFFLINE) and the Gate register (G4 offline part).
2. Performance: compare the session (`comparison_session.json/.md`); every flag gets a root cause and an owner
   disposition (no threshold changes); then bind the performance evidence and seal the binding.
3. The optional v1.6.1 block (if run) is compared separately and reported as v1.6.1 baseline information only.
4. G4 becomes PASS only when both owner runs exist and pass; otherwise it stays PENDING_OWNER / FAIL as measured.

## What is NOT asked of the owner

Build, suite of record, stress checks, real-display kit, ATA, Q1, Q2, traceability re-run and the privacy scan are run
by the developer side on these bytes. The 20 s GUI smoke of A is the only GUI step for the owner; the attended real-Excel
AUD161-001 step (manual_acceptance_v1.6.2.md §2.23) is an operator step.
