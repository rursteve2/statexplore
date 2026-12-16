# StatExplore 1.6.0 — the two owner-attended qualification steps (G4)

Prepared at the freeze (2026-12-15); **not run yet**. Both steps use the exact frozen candidate below; nothing is
rebuilt. Everything else (suite of record, acceptance kit on the real display, ATA, Q1 / Q2 stages that need no owner)
is run by the developer side. Plan: `docs/v1.6.0/manual_acceptance_v1.6.0.md` §3 / §4; protocol:
`docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md` + revision PERF-REV-1 (`tools/perf_protocol_v160_rev1.json`).

## Frozen candidate (the bytes both steps use)

| Item | Value |
|---|---|
| Build commit | `3b4309b` (the full id is in `_build.json` and the source ZIP comment) |
| `StatExplore-1.6.0-portable.zip` | `92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647` |
| `StatExplore.exe` | `5066ef9837fd266c8868e7cd1d446da342b28b727076dcff70af185609dddf15` |
| `StatExplore-1.6.0-Acceptance-Kit.zip` | `9aa72e7a559eec840ed4b30f4964017f1b5145b0e606ce7f1933d28255148e5c` |
| Folder with the frozen inputs | `E:\sx_v160_work\freeze\inputs\` |
| Bound qualification runner | `E:\sx160fq\` (below: `<RUNNER>`; a short root, see WS_FREEZE_NOTES section 4) |

Before each step: close StatExplore, R / RStudio, browsers and other heavy programs; do not use the PC while it runs.
Open a **normal** (not administrator) Command Prompt for every command.

## A. Offline test (OWN-160-02) — one UAC prompt per round, ~10–60 min each, attended

The round creates temporary Windows Firewall outbound-block rules for **only** the 19 executables of the portable
(`StatExplore.exe`, the bundled `R\bin\...` programs, `R\Tcl\bin\tclsh86.exe` / `wish86.exe`, and the `processx` /
`ps` helper programs in `rlib\`), checks a positive network control before / during / after, runs the offline workload,
and always removes exactly its own rules (`SX160-OFFLINE-<stamp>-<n>`). Declining the UAC prompt gives BLOCKED and
creates nothing.

### A1. Rehearsal on the official v1.5.1 portable (recommended first; exercises every firewall step)

```
set SX_FQ_PYEXE=E:\fq\FQ\.venv\Scripts\python.exe
cd /d <RUNNER>
"%SX_FQ_PYEXE%" -B f160_offline.py round --contract E:\sx_v160_work\freeze\offline\rehearsal_contract_v151.json --portable-zip E:\sx_v160_work\baseline\v1.5.1\StatExplore-1.5.1-portable.zip --kit-zip E:\sx_v160_work\baseline\v1.5.1\StatExplore-1.5.1-Acceptance-Kit.zip --runs-dir E:\sx_v160_work\freeze\offline\rehearsal\runs --results-dir E:\sx_v160_work\freeze\offline\rehearsal\results
```

Accept the one UAC prompt. Expected: the firewall part (rules created, verified, control blocked, rules removed) works;
the overall status is **FAIL by design** because the v1.5.1 kit has no v1.6.0 cases (the rehearsal contract names
`DRYRUN_*` cases). It is evidence of the method only, never of the candidate.

### A2. Candidate round (the qualification run)

```
set SX_FQ_PYEXE=E:\fq\FQ\.venv\Scripts\python.exe
cd /d <RUNNER>
Run_Offline_F160.cmd E:\sx_v160_work\freeze\inputs\StatExplore-1.6.0-portable.zip E:\sx_v160_work\freeze\inputs\StatExplore-1.6.0-Acceptance-Kit.zip
```

Accept the one UAC prompt. Result line `Status: PASS / FAIL / BLOCKED`; evidence `<RUNNER>\Results\SX_F160_OFFLINE_<stamp>.zip`.

**The 20 s GUI smoke (both rounds):** during the round a StatExplore window opens by itself on the real display and
stays about 20 seconds, then closes by itself. Do not click, type or move it; just confirm it appeared (title
`StatExplore 1.6.0`, or `1.5.1` in the rehearsal) and tell the developer if an error dialog was shown.

If a round is interrupted (window closed, PC restarted): `Run_Offline_F160.cmd -cleanup <stamp>` (one more UAC prompt;
`<stamp>` is printed at the start and is the name of the run folder), then check that no `SX160-OFFLINE-*` rule remains
(`wf.msc` → Outbound Rules).

## B. Matched performance (OWN-160-03 / -12 / -20, PERF-REV-1) — idle, attended blocks

Open a **normal** Command Prompt and set, for every block:

```
set SX_PERF_PYTHON=<main checkout>\.venv\Scripts\python.exe
cd /d E:\sx_v160_work\freeze\src_extract\statexplore-1.6.0\tools
```

(the tools of the frozen source; `sx_bench_frozen.py`, `perf_newwl_v160.py` and both launchers are byte-identical to the
working tree). Each block verifies the artifacts, prints the attestation and waits for **Enter**; then leave the PC
idle. **Check the first run's `loaded=` line before walking away** (it must not say LOADED).

### B0. Session — already created by the developer (no timing)

`E:\sx_v160_work\perf\G4_v160` was initialised on 2026-12-16 with the frozen candidate, the three official baselines,
`--reps-per-block 7` and `--protocol-revision perf_protocol_v160_rev1.json` (log `E:\sx_v160_work\freeze\perf\init_log.txt`):
4 artifacts, candidate v160, primary v151, 20 valid repetitions (≤ 30 attempted), 3 planned blocks.

### B1–B3. Matched four-version blocks (~2.3 h each, ~6.6 h in total by the harness estimate)

```
perf_block.bat E:\sx_v160_work\perf\G4_v160 1
perf_block.bat E:\sx_v160_work\perf\G4_v160 2
perf_block.bat E:\sx_v160_work\perf\G4_v160 3
```

One block per idle window (7 / 7 / 6 repetitions + 8 warm-ups each). A LOADED / killed repetition adds a short re-run
block `perf_block.bat E:\sx_v160_work\perf\G4_v160 4` (~50 min). Status at any time:
`"%SX_PERF_PYTHON%" -B sx_bench_frozen.py status --session E:\sx_v160_work\perf\G4_v160`.

### B4–B9. New-only workloads: calibration first, then timing (2 warm-ups + 5 each, PERF-REV-1)

The id list **must be in quotes** (cmd splits unquoted commas). `<F151>` =
`E:\sx_v160_work\freeze\perf\f151_runner\StatExplore-1.5.1-Qualification-Runner`, `<APP>` =
`E:\sx_v160_work\freeze\perf\art\v160\StatExplore`. Driver estimates at the freeze (`--estimate-only`, 2026-12-16):
all new ids together 2.85 h > the 2.5 h session cap, so they are split:

| Block | Command | Estimate |
|---|---|---|
| B4 calibration A | `perf_new_block.bat calibration <APP> E:\sx_v160_work\perf\NW_cal_A "LM-W02,MI-W11,ME-W01,PW-W01" <F151>` | ~1.9 h |
| B5 calibration B | `perf_new_block.bat calibration <APP> E:\sx_v160_work\perf\NW_cal_B "SC-W01,SC-W02,RE-W01,RE-W02,AG-W01,FA-W01,FA-W02,LM-W01,LM-W03,ED-W01,AM-W01" <F151>` | ~0.95 h |
| B6 calibration inherited | `perf_new_block.bat calibration <APP> E:\sx_v160_work\perf\NW_cal_I "MI-W01,MI-W02,MI-W03,MI-W04,MI-W05,MI-W06,MI-W07,MI-W08,MI-W09,MI-W10,TE-W01,TE-W02,TE-W03" <F151>` | ~2.45 h |
| B7 timing A | `perf_new_block.bat timing <APP> E:\sx_v160_work\perf\NW_tim_A "LM-W02,MI-W11,ME-W01,PW-W01" <F151> E:\sx_v160_work\perf\NW_cal_A\summary.json` | ~1.9 h |
| B8 timing B | `perf_new_block.bat timing <APP> E:\sx_v160_work\perf\NW_tim_B "SC-W01,SC-W02,RE-W01,RE-W02,AG-W01,FA-W01,FA-W02,LM-W01,LM-W03,ED-W01,AM-W01" <F151> E:\sx_v160_work\perf\NW_cal_B\summary.json` | ~0.95 h |
| B9 timing inherited | `perf_new_block.bat timing <APP> E:\sx_v160_work\perf\NW_tim_I "MI-W01,…,TE-W03" (same list as B6) <F151> E:\sx_v160_work\perf\NW_cal_I\summary.json` | ~2.4 h |

B5 and B8 can share one idle window (B5 then B8, ~1.9 h). **Total owner-attended idle time ≈ 6.6 h (matched) + ≈ 10.6 h
(new workloads) ≈ 17 h in about 8 windows**, not the ~11–12 h of OWN-160-20 (the PERF-REV-1 text estimated the new
workloads at ~4–5 h; calibration alone is 2 + 5 runs, the same size as timing). Nothing is changed without the owner:
either accept this plan, or decide a dated protocol revision (e.g. fewer variants / sizes) **before** the first candidate
measurement.

### After the blocks (developer)

`sx_bench_frozen.py compare-session --session E:\sx_v160_work\perf\G4_v160` → `comparison_session.json/.md`; every flag
gets a root cause and an owner disposition (no threshold changes). Then in `<RUNNER>`: `bind_f160.py perf --session
E:\sx_v160_work\perf\G4_v160\session.json --source-dir E:\sx_v160_work\freeze\src_extract\statexplore-1.6.0
--calibration <calibration summary>` and `bind_f160.py seal` (only the perf contract is still open).
Note for the binding: `bind_f160.py perf` takes ONE calibration summary; with the three calibration sessions above the
developer merges their budgets (or binds per session after a small tool change) - a tooling step, no measurement.

## C. What is NOT asked of the owner

Everything else (suite of record, real-display kit, ATA, Q1, Q2) was run by the developer side on these bytes
(WS_FREEZE_NOTES.md section 4). The 20 s GUI smoke of A is part of the offline round; there is no other GUI step for
the owner.
