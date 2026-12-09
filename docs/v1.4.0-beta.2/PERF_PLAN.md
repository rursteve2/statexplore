# v1.4.0 Beta.2 — performance, offline and packaging plan (directive 45C.2 §8)

Owner of the commands below: the **integrator**, on an **idle** machine (no other R / Python / StatExplore process, no
pytest, no build), after the Beta.2 portable is built. Nothing here was measured as evidence during development: the
machine was shared with five agents running R tests. Workstream notes: `WS_PERF_NOTES.md`.

Harness: `tools/sx_bench_frozen.py` = **SX-BENCH-FROZEN 1.0.0** (version label in every output). A pinned copy is used
for the measurement (`E:\sx_b2_work\perf\harness\sx_bench_frozen.py`; its SHA-256 is written to `session.json`).

## 0. Preconditions (once)

```bat
rem a. copy the committed harness next to the runner (re-copy if the branch changes it)
copy /Y E:\sx_b2_integ\tools\sx_bench_frozen.py E:\sx_b2_work\perf\harness\sx_bench_frozen.py
rem b. the Beta.1 archive is unchanged (SHA-256 must be 7b153eea2bdd0c3311ef30ae9fc827c35efb1de878f2329300f8163e8be1a2d5)
certutil -hashfile E:\sx_b2_work\beta1_archive\StatExplore-1.4.0-beta.1-portable.zip SHA256
rem c. the extracted Beta.1 copy is E:\sx_b2_work\perf\beta1_portable\StatExplore (exe 3566a441...); its acceptance kit
rem    fixtures are E:\sx_b2_work\perf\beta1_acceptance_kit\StatExplore-1.4.0-beta.1-Acceptance-Kit\fixtures
rem d. extract the Beta.2 portable ZIP and its acceptance kit ZIP to fresh folders on E: (never run from the build tree)
rem e. source-side equivalence proof of the workloads and the 100,000-row fixture bytes (cheap)
cmd /c E:\sx_b2_work\py_integ.bat tools\sx_bench_frozen.py selfcheck --size 500,100000
rem    expected: INH / NEW / MEASURES / DESIGN identical; fixture n=100000 sha256 188e2843...df11 identical; SELFCHECK PASS
rem f. idle check: no Rscript.exe / python.exe / StatExplore.exe in `tasklist`, close other applications
```

## 1. Matched A4 benchmark (one command)

```bat
E:\sx_b2_work\perf\bench_matched.bat <Beta2 portable folder with StatExplore.exe> <Beta2 kit fixtures folder>
rem defaults: 3 repeats + 1 warm-up per artifact (excluded), 100,000 rows, tiers E+B+K, kit cases 60+61+A3+B1,
rem order A,B,A,B,A,B (beta1 first in each pair). Optional args: [reps] [rows] [tiers] [kitcases], e.g. 5 100000 E+B+K 60+61+A3+B1
```

Output `E:\sx_b2_work\perf\runs\matched_<stamp>\`: `session.json` (artifact identities, host manifests, fixture SHA-256,
base-R oracle, schedule, machine, load), `runs\<label>_rep<i>\run.json` (raw per-process records), and
`comparison.md / .json / .csv`. Expected duration: roughly 2 × 4 × (selftest + GUI + 5 ATA cases ≈ 1.5 min, kit
60/61/A3/B1 ≈ 5–8 min, tier B ≈ 2–4 min) ≈ 1–1.5 h.

What it measures (labels never mixed):

| Tier | What runs | Separated phases / metrics |
|---|---|---|
| E frozen-exe | unmodified `StatExplore.exe --selftest`; GUI launch to first main window then WM_CLOSE; `--ata-pilot --case` ATA-001 Welch t, ATA-003 one-way ANOVA (Tukey), ATA-004 Pearson, ATA-101 Welch ANOVA, ATA-113 one-way ANOVA + typed/report (pinned 40-row SX001) | per process tree: wall, app CPU, app peak WS, R-worker CPU / peak WS, job CPU; result tables digest |
| K frozen-exe kit | unmodified `--acceptance --only 60,61,A3,B1` with each artifact's own kit fixtures | kit measurements `60.cancel_latency_s`, `61.load_s`, `61.identity_*`, `61.search_wall_s` (C-09 100k lmer search), `61.peak_memory_mb`, `A3.large_save_s`, `A3.large_open_s`, `A3.reopen_cycle_s`, `A3.cancel_latency_s`, `B1.replay_direct_s`, `B1.replay_source_s`; per-case seconds; verdict |
| B frozen-bytecode | the artifact's own bytecode / DLLs / packaged R hosted by python.exe 3.11.1; sx_bench140a3 INH+NEW at 100,000 rows | interpreter start, module import, data import, R worker start, data load, fit per analysis (Pearson, one-way, Welch ANOVA, Welch t, lm, GLMs, HC3, MW, KW, TOST, binomial, bootstrap 2000), report per A4 analysis, export (xlsx/docx/R with data), packaged-Rscript replay direct and `source()` per A4 analysis, project save ×4 / open, Research Design engine; app CPU per phase, R-worker CPU and running peak per phase |

Report rules (`compare`): median and range per artifact; absolute and relative delta; flag `>20% REGRESSION` (median B >
1.2 × median A and ≥ 0.05 s / 10 MB more) and `ABSOLUTE DELAY` (≥ 1 s more). Every flag needs an investigation note;
no automatic exception (42A-05). Numerical identity: result tables per analysis IDENTICAL between artifacts, or same
values on every common cell when Beta.2 added columns (layout difference explained), else MISMATCH = blocker; each
A4 analysis's base-R oracle values (cor.test, Welch t.test, anova(lm), oneway.test) must be found in the app's tables
(relative 1e-9) for both artifacts. Any run marked LOADED is re-run.

Re-render a report without re-running: `python tools\sx_bench_frozen.py compare --work <matched folder> --a beta1 --b beta2`.

## 2. Other §8 obligations — what the integrator runs

| Obligation | Command / evidence | Pass criterion |
|---|---|---|
| Packaged R direct `Rscript` / `source()` replay | tier K `B1.replay.*` (16,000-row bundle, frozen exe) + tier B `replay_direct.* / replay_source.*` (A4 bundles, packaged Rscript) in the matched run | exit 0, no FAIL, identical results; matched timings |
| 16k bootstrap | tier K case B1 (`B1.replay.direct_vs_source`, `B1.replay.time_bound`) | PASS |
| 100k bootstrap + exact draw multiplicities incl. row 100000 | `cmd /c E:\sx_b2_work\t_integ.bat perf100k tests\test_v140a1.py -k test_review_bootstrap_on_100k_rows_keeps_row_100000` (source, alone) and the A7-P01 bundle replay with the packaged R: `python tools\bench_a7_p01.py gen E:\sx_b2_work\perf\a7p01_b2` then `run <bundle> E:\sx_b2_work\perf\a7p01_runs b2_direct direct` / `b2_source source` — SOURCE-side generation and system R 4.6.2 + `r\library` (label it so; the frozen-exe replay evidence is tier K B1 and tier B replay) | PASS; 100,000 drawn rows incl. row 100000; checks 123, 0 FAIL; seed / multiplicities / checksums unchanged |
| Cancellation acknowledgement | tier K `60.cancel_latency_s`, `A3.cancel_latency_s`, `A3.cancel.no_orphan` | < 30 s / < 10 s, no orphan; matched comparison |
| Recovery | full kit run (below) `A3.recovery`, `A3.save.faults` | PASS |
| Large project save / open | tier K `A3.large_save_s / _open_s` + tier B `project_save_x4 / project_open` | matched, no flag |
| Search stress | tier K `61.*` (15 lmer fits on 100k rows, 4 workers), full kit 55/57/60; ATA stress runner `qa\ata_adapter\stress\stress_w0.py --cycles 3` against the Beta.2 ATA kit (orphans / determinism / memory) | PASS, no orphans, deterministic |
| Full frozen acceptance kit | `StatExplore.exe --acceptance --fixtures <Beta2 kit>\fixtures --out E:\sx_b2_work\perf\kit_full --expect-sha256 <Beta2 exe sha>` (fresh extraction, offline) | Overall PASS, all mandatory ids |
| Offline / no network | owner step P (manual acceptance) on the physical machine with the network disconnected; developer side: the run of the full kit with the network adapter disabled is recorded (no independent network monitor: say so) | starts, fits, replays |
| Relocation | extract the Beta.2 portable to a second folder (e.g. `E:\sx_reloc\a b\StatExplore` with a space) and run `StatExplore.exe --selftest --full` and `--acceptance --only I,A3` from there | OK / PASS; nothing written next to the old location |
| Short / long paths | `A6.export.long_path` from the full kit (this machine: `LongPathsEnabled = 0`, exe manifest `longPathAware = true`, so the real process limit is 259) + `--selftest --full` from a portable extracted at a deep (~200-char) path | refusal before anything is written, no stage left; selftest OK |
| Enabled-policy long paths | only on an existing environment where `LongPathsEnabled = 1` already (reviewer machine / VM); never change the policy here | export succeeds beyond 260 chars |
| Runtime inventory | `python qa\ata_adapter\reference\runtime\build_inventory.py <Beta2 portable>\StatExplore --out E:\sx_b2_work\perf\inventory_beta2.json` then compare bytes with `qa\ata_adapter\reference\runtime\Candidate_Runtime_Inventory_1.4.0-alpha.7.json` | prints `files 8844 packages 157`, SHA-256 `622b2490…7720`, byte-identical; `rlib\packages.lock.json` SHA-256 = `candidate_lock_sha256` `4b53fdac…` |
| Build identity | `python tools\sx_provenance.py --source-zip … --portable …` (new candidate build metadata, source digest, exe SHA-256) | OVERALL PASS; new identities recorded, no predecessor anchor reused |

## 3. AUD23-05 disposition text (for the register / evidence)

See `WS_PERF_NOTES.md` §AUD23-05.
