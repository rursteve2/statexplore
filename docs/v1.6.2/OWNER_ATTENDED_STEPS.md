# StatExplore 1.6.2 — the owner-run qualification steps (G4)

**FINAL (2026-12-22): every command, path and hash below is the verified value of the frozen candidate; do not run
anything before the developer hands this page over with the candidate.** The owner runs these steps personally on the
final Windows portable (OWN-162-07); until they exist, G4 is **PENDING_OWNER** (not DEFERRED, never PASS). Both steps use
the exact frozen v1.6.2 candidate below; nothing is rebuilt, and no result of v1.6.1 (build `e23cff2`) counts for v1.6.2.
Plan: [manual_acceptance_v1.6.2.md](manual_acceptance_v1.6.2.md) §3 / §4; protocol: `docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md`
Part A / B + revision PERF162-REV-1 (`tools/perf_protocol_v162_rev1.json`, SHA-256 7f66f0efcdaaa47e55bfb8af1975313fd45bf8b4b888c926ba95d9048f33d520; the optional v1.6.1 block: `tools/perf_protocol_v162_rev1_opt_v161.json`, SHA-256 0394fc8d4ad8edaa5e3fc11300d3ad31d9f4db5e9bc8c6c23064890452158791;
FQ162 workstream, runner 1.0.0-F162.0).

## Frozen candidate (the bytes every step uses)

| Item | Value |
|---|---|
| Build commit | `dc386fb082df73dd2606428cc3751da6a4de9b12` (the full id is in `_build.json` and the source ZIP comment) |
| `StatExplore-1.6.2-portable.zip` | `b6af3ebfbab77a69d2ddcec6138aef6f89ddc8bc866e6895e6e383991a9afd4a` |
| `StatExplore.exe` | `12197883318ce1a664ab902770af0fe6d834ce57ea9428b9ac77922e013fa783` |
| `StatExplore-1.6.2-Acceptance-Kit.zip` | `1a27a8b892b073db1fa268852bdc13c67fb9a6a3f75cc1cce20a8ce535ae9f08` |
| Folder with the frozen inputs (`<IN>`) | `E:\sx_v162_work\freeze\inputs` |
| Bound qualification runner (`<RUNNER>`) | `E:\sx162fq` (a short root: the runner refuses a root longer than 20 characters) |
| Frozen source extract (`<SRC>`) | `E:\sx_v162_work\freeze\src_extract\statexplore-1.6.2` |
| Audit Python (`SX_FQ_PYEXE`) | `E:\fq\FQ\.venv\Scripts\python.exe` (isolated audit venv; the developer names it) |

Baselines (verified for v1.6.1 on 2026-12-17 against the official sums; re-verified by the developer for v1.6.2 on
`2026-12-22 (B0 init re-verified every baseline against its official sums: all MATCH)`; the harness re-verifies them at every init and block):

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
found on disk (`19` expected: `StatExplore.exe`, the bundled `R\bin\...` programs,
`R\Tcl\bin\tclsh86.exe` / `wish86.exe`, the `processx` / `ps` helpers in `rlib\`), checks a **positive network control**
before / during / after (the control must reach the network before and after and be blocked during), runs the offline
workload (including the v1.6.2 kit topic for case X162) and always removes exactly its own rules
(`SX162-OFFLINE-<stamp>-<n>`), writing a cleanup record and a **restoration proof** (the outbound rule set and the
firewall profile state equal to the state recorded before the round). Declining the UAC prompt gives BLOCKED and creates
nothing. **The general firewall stays enabled; never disable it.**

### A1. Rehearsal on the official v1.6.1 portable (first; method evidence only, never candidate evidence)

```
set SX_FQ_PYEXE=E:\fq\FQ\.venv\Scripts\python.exe
cd /d E:\sx162fq
"%SX_FQ_PYEXE%" -B f162_offline.py round --contract E:\sx_v162_work\freeze\offline\rehearsal_contract_v161_f162.json --portable-zip E:\sx_v162_work\freeze\inputs\StatExplore-1.6.1-portable.zip --kit-zip E:\sx_v162_work\freeze\inputs\StatExplore-1.6.1-Acceptance-Kit.zip --runs-dir E:\sx_v162_work\freeze\offline\rehearsal\runs --results-dir E:\sx_v162_work\freeze\offline\rehearsal\results
```

Accept the one UAC prompt. Expected: every firewall step works (rules created, verified, control blocked, rules
removed, restoration proof written). The rehearsal contract is marked REHEARSAL; the v1.6.1 kit has no X162, so the
overall status is not a candidate result whatever it reads.

### A2. Candidate round (the qualification run)

```
set SX_FQ_PYEXE=E:\fq\FQ\.venv\Scripts\python.exe
cd /d E:\sx162fq
Run_Offline_F162.cmd E:\sx_v162_work\freeze\inputs\StatExplore-1.6.2-portable.zip E:\sx_v162_work\freeze\inputs\StatExplore-1.6.2-Acceptance-Kit.zip
```

Accept the one UAC prompt. Result line `Status: PASS / FAIL / BLOCKED`; evidence ``E:\sx162fq\Results\SX_F162_OFFLINE_<stamp>.zip``. Keep
the result also when it is FAIL or BLOCKED (failed attempts are preserved).

**The 20 s GUI smoke (both rounds):** a StatExplore window opens by itself on the real display for about 20 seconds and
closes by itself. Do not click, type or move it; confirm it appeared (title `StatExplore 1.6.2`, or `1.6.1` in the
rehearsal) and tell the developer if an error dialog was shown.

## B. Matched performance (OWN-160-20 / -21, PERF162-REV-1) — idle, attended blocks

For every block, in a **normal** Command Prompt:

```
set SX_PERF_PYTHON=%USERPROFILE%\Desktop\My stuff\statexplore\.venv\Scripts\python.exe
cd /d E:\sx_v162_work\freeze\src_extract\statexplore-1.6.2\tools
```

Each block verifies the artifacts, prints the attestation and waits for **Enter**; then leave the PC idle. **Check the
first run's `loaded=` line before walking away** (it must not say LOADED).

### B0. Session setup — DONE by the developer on 2026-12-22 (no timing)

Log `E:\sx_v162_work\freeze\perf\init_log.txt` (exit 0); interpreter
`%USERPROFILE%\Desktop\My stuff\statexplore\.venv\Scripts\python.exe`, CPython 3.11.1 (the same `SX_PERF_PYTHON` as
the blocks); session `E:\sx_v162_work\perf\G4_v162\session.json` SHA-256
`6742b9a418693bcb75d8eff30fa694f03b6c2b601fcc0f76e570125dfd613414`:

```
"%SX_PERF_PYTHON%" -B sx_bench_frozen.py init --session E:\sx_v162_work\perf\G4_v162 --spec E:\sx_v162_work\freeze\perf\perf_spec_v162.json --candidate v162 --primary v151 --official-sums E:\sx_v160_work\in\References\Baseline_Assets.csv --official-sums E:\sx_v160_work\baseline\v1.4.0\SHA256SUMS.txt --official-sums E:\sx_v160_work\baseline\v1.5.0\SHA256SUMS.txt --official-sums E:\sx_v160_work\baseline\v1.5.1\SHA256SUMS.txt --reps-per-block 7 --sx001 E:\sx_a3_work\pf\StatExplore_Permanent_Fixtures_v0.16.0\datasets\SX001_Independent_Groups.csv --protocol-revision perf_protocol_v162_rev1.json
```

Result: 4 artifacts v140 / v150 / v151 / v162, candidate v162, primary v151, 2 warm-ups + 20 valid repetitions, ≤ 30
attempts, 7 per block, 3 planned blocks of ~138 min (session ~6.6 h). Spec `E:\sx_v162_work\freeze\perf\perf_spec_v162.json`
(SHA-256 `5bda5ccc31ce64dfa370cf2e9b43e30e4cb374cf17079254d5d0ee108bbd48d1`; v162 = the extract
`E:\sx_v162_work\freeze\perf\art\v162\StatExplore` of the frozen portable, kit fixtures
`E:\sx_v162_work\freeze\perf\kits\v1.6.2\...`). A first init with a spec that still named the superseded attempt-1
bytes was REFUSED[IDENTITY] by the harness (nothing timed; kept in
`E:\sx_v162_work\freeze\perf\superseded_init_wrong_spec\`). Harness (frozen source tools): `sx_bench_frozen.py`
`c9e78a7841e776cba4faa501cd216b07db987867ee45694d17032dd217dbc5f8`, `perf_block.bat`
`ff1e8a77ce938bcb9bac93385d8a1bc022e11adf05a24bccc1376ad3f95ec071`, `perf_new_block.bat`
`7e2c107a3be8b9080fbbd2255d8548fcfb8562c28aa33e8fb31a327f7f9666bd`, new-workload driver `perf_newwl_v160.py`
`2c68f9b7a06cf4c7f60922e67923164dd1c7383c782ff9730df970042d796795`. Budgets: the new-workload budgets are calibrated by
B4 itself (`NW_cal_A\summary.json`, consumed by B5 as its last argument); the matched blocks have no budget (repetition
counts as PERF-REV-1). A readiness check alone supplies no timings: every timing comes from B1–B5.

### B1–B3. Matched four-version blocks (~2.3 h each)

```
perf_block.bat E:\sx_v162_work\perf\G4_v162 1
perf_block.bat E:\sx_v162_work\perf\G4_v162 2
perf_block.bat E:\sx_v162_work\perf\G4_v162 3
```

One block per idle window. Only after a LOADED or killed repetition: `perf_block.bat E:\sx_v162_work\perf\G4_v162 4`. Status at any
time: `"%SX_PERF_PYTHON%" -B sx_bench_frozen.py status --session E:\sx_v162_work\perf\G4_v162`.

### B4–B5. New-only workloads (calibration, then timing; as PERF-REV-2)

The id list **must be in quotes**. `<APP162>` = `E:\sx_v162_work\freeze\perf\art\v162\StatExplore` (the extracted candidate `StatExplore` folder), `<F151>` =
`E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner`.

| Block | Command | Estimate |
|---|---|---|
| B4 calibration A | `perf_new_block.bat calibration E:\sx_v162_work\freeze\perf\art\v162\StatExplore E:\sx_v162_work\perf\NW_cal_A "LM-W02,MI-W11,ME-W01,PW-W01" E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner` | ~1.9 h |
| B5 timing A | `perf_new_block.bat timing E:\sx_v162_work\freeze\perf\art\v162\StatExplore E:\sx_v162_work\perf\NW_tim_A "LM-W02,MI-W11,ME-W01,PW-W01" E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner E:\sx_v162_work\perf\NW_cal_A\summary.json` | ~1.9 h |

**Required owner-attended idle time ≈ `10.5 (6.6 h B1–B3, harness estimate, + 3.8 h B4–B5)` h in 5 windows** (harness estimate after B0).

### O. Optional, separate v1.6.1 baseline (only if the owner wants it; reported separately, never part of G4)

```
(developer, O0, only if the owner asks; not done) "%SX_PERF_PYTHON%" -B sx_bench_frozen.py init --session E:\sx_v162_work\perf\OPT_v161_v162 --spec E:\sx_v162_work\freeze\perf\perf_spec_opt161.json --candidate v162 --primary v161 --official-sums E:\sx_v161_work\publish161\assets\SHA256SUMS.txt --reps-per-block 10 --protocol-revision perf_protocol_v162_rev1_opt_v161.json
perf_block.bat E:\sx_v162_work\perf\OPT_v161_v162 1
perf_block.bat E:\sx_v162_work\perf\OPT_v161_v162 2
```

## Interruption, cleanup and restoration

- Offline round interrupted (window closed, PC restarted): `Run_Offline_F162.cmd -cleanup <stamp>` from `E:\sx162fq` (one more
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
