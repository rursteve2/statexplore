# Workstream PERF — Beta.2 preparation (directive 45C.2 §8, 45C-D06, AUD23-05)

Branch `b2/perf` (base `dee7c24`). Scope: **preparation only**. The machine was shared with five agents running R
tests, so **no acceptance measurement was taken**; everything timed below is a dry run under load and is **not
evidence**. The matched measurements are run by the integrator on an idle machine with `PERF_PLAN.md`.

## Status

| ID / item | Status | Summary |
|---|---|---|
| §8 A4 frozen harness (45C-D06) | **fixed pending verification** | `tools/sx_bench_frozen.py` = SX-BENCH-FROZEN 1.0.0; three labelled tiers (frozen exe E, frozen-exe kit K, frozen bytecode B); dry run on the exact Beta.1 portable passed end to end |
| §8 matched runner + report | **fixed pending verification** | `E:\sx_b2_work\perf\bench_matched.bat` (interleaved A,B,A,B; warm-up excluded) + `compare` (median/range, abs/rel deltas, >20 % and ≥1 s flags, identity/oracle) |
| §8 pinned Beta.1 A4 baseline | **known open** | needs the idle-machine matched run (integrator); dry-run numbers below are not a baseline |
| §8 other obligations | **coverage map** | §4 below: each obligation mapped to existing kit/test evidence or an exact integrator command |
| §8 runtime inventory | **verified no change needed (Beta.1 copy)**; Beta.2 pending | rebuilt inventory of the extracted Beta.1 copy is byte-identical to the pin `622b2490…`, 8,844 files, 157 packages; Beta.2 must be re-checked after the build |
| AUD23-05 | **verified no change needed** (evidence relabel retained) + disposition text §5 | historical unpinned alpha.3 timing is context only; acceptance baseline is the new matched frozen run |
| A6.export.long_path (clarification) | **coverage map / needs environment** | §4.1: staged vs final paths, refusal before write, this machine's real 259 limit; enabled-policy case needs an existing long-path environment |

## 1. Files

| File | What |
|---|---|
| `tools/sx_bench_frozen.py` (new) | the versioned frozen harness (prepare / fixture / selfcheck / run / matched / compare / inner) |
| `tests/test_b2_perf.py` (new) | 6 pure tests: workloads and fixture bytes equal `sx_bench140a3`; compare flags >20 % regression, absolute delay, noise floor, warm-up exclusion, MISMATCH vs layout-only change, LOADED / dry-run labels, oracle matcher |
| `docs/v1.4.0-beta.2/PERF_PLAN.md` (new) | exact integrator commands |
| `docs/v1.4.0-beta.2/WS_PERF_NOTES.md` (new) | this file |
| `E:\sx_b2_work\perf\bench_matched.bat` (scratch, not committed) | one-command matched runner; uses the pinned copy `E:\sx_b2_work\perf\harness\sx_bench_frozen.py` |

No application source, contract, fixture, tolerance or kit file was changed. **Functions touched outside the obvious
area: none.**

## 2. Why a new harness, and what differs (recorded honestly)

`tools/sx_bench140a3.py` (the A4 benchmark identified in the reconciliation) is **source-only**: it imports
`statexplore` from a tree. The Beta.1 exe cannot change, so only entry points it already has can be driven. Inventory of
the Beta.1 entry points (`src/statexplore/__main__.py`, `ata_pilot.py`, `ata_gui.py`, `acceptance/__init__.py`):

| Entry point | Can it run the A4 100,000-row workloads? |
|---|---|
| `--selftest [--full]` | no (fixed tiny data); measures headless startup + R worker + one analysis |
| `--ata-pilot --case ATA-xxx --dataset ...` | Welch t / one-way ANOVA / Pearson / Welch ANOVA exist (ATA-001/003/004/101/113) but every case **refuses any dataset whose SHA-256 is not its pinned fixture** (`setup`: "fixture hash mismatch") → only the 40-row SX001 fixture |
| `--ata-gui` | same hash pin, one GUI case |
| `--acceptance --only …` | fixed pinned kit fixtures; contains the C-09 100k-row measurements (54B import, 15 lmer fits on 100k rows, 100k project save/open, cancel latency, 16k replay) |
| GUI `StatExplore.exe [file]` | arbitrary data, but fits need UI automation (no automation hooks; not attempted) |
| packaged `R\bin\x64\Rscript.exe` | replays exported scripts; cannot generate them |

Hence three tiers, each labelled in every record:

- **E frozen-exe**: unmodified exe — `--selftest`, GUI launch to the first `StatExplore <version>` window then WM_CLOSE,
  `--ata-pilot` A4 cases on SX001 (40 rows).
- **K frozen-exe kit**: unmodified exe `--acceptance --only 60,61,A3,B1` with each artifact's own kit fixtures.
- **B frozen-bytecode**: the 100,000-row A4 workloads (same generator/seed, byte-identical CSV, SHA-256
  `188e284312b46f6e57c94467a7be263e125de8431779d70add10fda145d8df11`) executed by the artifact's own compiled bytecode
  (all 1,917 PYZ entries + the CArchive `struct` module extracted unchanged from `StatExplore.exe` with PyInstaller
  6.22.3's reader; `.pyc` tree digest recorded in `HOST_MANIFEST.json`), its own `python311.dll`, native extensions,
  data files and packaged R/rlib, hosted by a stock `python.exe` 3.11.1 (version verified against `_build.json`; a
  `python311._pth` isolates `sys.path` to the host; probe shows `statexplore 1.4.0-beta.1` loaded from `.pyc`, isolated).

Differences from `sx_bench140a3` (also printed at the end of every comparison report): different process model
(fresh process per repeat, cold import and worker start reported separately vs. repeats inside one process); tier B
has no PyInstaller bootloader / FrozenImporter / runtime hooks and `sys.frozen` is unset, so `STATEXPLORE_RSCRIPT` /
`STATEXPLORE_R_LIB` point at the same packaged paths the exe resolves; peak memory is exact per process (app and R
scopes separate) instead of 0.25 s tasklist sums of python + every Rscript on the machine; extra phases (report,
export, packaged replay, interpreter start) and tiers E/K have no source counterpart. Source timings are never
labelled frozen.

Measurement: each measured tree runs in a kill-on-close Job Object (created suspended, assigned, resumed); exact
per-process wall, CPU, peak working set and peak commit from the process handles; R scope = `Rscript.exe/Rterm.exe`;
job totals; tier B per-phase app CPU and R-worker CPU / running peak. Load (other R/Python/StatExplore processes, CPU
busy %) recorded at start/end; a run is LOADED if anything else runs or CPU > 25 %. Zero-CPU processes alive > 120 s,
timeouts, orphan kills and non-zero exits are recorded as anomalies.

Correctness: result tables per analysis compared between artifacts (IDENTICAL / same values on all common cells when a
column was added / MISMATCH); base-R oracle (`cor.test`, Welch `t.test`, `anova(lm)`, `oneway.test`, run once per
session with the packaged R) must be found in the app's tables at relative 1e-9; stable across repeats; kit verdict,
ATA worker status, Research Design minimal n, project reopen counts.

## 3. Evidence (dry runs — UNDER LOAD, NOT EVIDENCE)

All raw output under `E:\sx_b2_work\perf\`:

| Run | What | Outcome |
|---|---|---|
| `scratch\selfcheck.txt` | `selfcheck --size 500,100000` (source side) | INH / NEW / MEASURES / DESIGN identical; fixtures 500 (`f6efa94a…`) and 100,000 (`188e2843…`) byte-identical to `sx_bench140a3.make_data`; SELFCHECK PASS |
| `scratch\beta1_zip_sha.txt` | archive check before extraction | `7b153eea…f5f` = `beta1_archive\SHA256SUMS.txt`; extracted copy `beta1_portable\StatExplore`, exe `3566a441…` = Beta.1 expected_build; archive untouched (read-only) |
| `dry1\` | first attempt E,B,K(A3) | **aborted environment anomaly**: GUI step's WM_CLOSE went to a helper window titled `StatExplore` (fixed: match `StatExplore <digit>`); then the kit's R worker `Rscript.exe` hung at process start (0 CPU, 2.8 MB, threads in `LpcReply`) — another agent's Rscript started at the same time hung identically, so this is a machine-level console-allocation stall, not Beta.1 behaviour. The stalled processes could not be terminated (Access denied); the harness job kills them at its K timeout (7,200 s in that run; 3,600 s now). The harness now records such stalls as anomalies. |
| `dry2\`, `dry3\` | E,B, 500 rows | complete; dry3 confirmed the scope fix |
| `dry4\comparison.md` | **the dry run of record**: Beta.1, 1 repetition, 500 rows, tiers E+B+K, kit A3+B1, `--dry-run` | exit 0; no anomaly; LOADED (CPU 34 %, 8 other Rscript); selftest OK; GUI window 3.7 s, clean exit; 5 ATA cases exit 0 / COMPLETED / ok; kit targeted PASS 33/33 (contract SX-ACC-1.4.0b1-1); tier B: all 13 analyses ok, A4 oracle values found for both Pearson (r, t, CI), Welch t (t, df, CI), one-way (F, df), Welch ANOVA (F, df); 8/8 packaged replays exit 0 with result JSON; project reopened 13 results / 500 rows |
| `dry5\comparison.md` | A/A control: Beta.1 copy vs the byte-identical second extraction `E:\sx_pb_work\portable\StatExplore`, E+B, 500 rows, 1 rep | all result tables IDENTICAL between artifacts, oracle matched for both; yet 3 metrics flagged `>20% REGRESSION` (selftest wall +24.5 %, selftest CPU +26.7 %, project save CPU +50 %) — a positive control that the flags work AND that one repetition on a loaded machine produces false flags: acceptance needs the idle machine and ≥ 3 repeats |
| `scratch\kitparse_out.txt` | kit ZIP parser on the Beta.1 final kit results ZIP (copy) | all 12 measurements, verdict and per-case seconds read (60 16.8 s, 61 49.7 s, A3 11.8 s, B1 34.3 s) |
| `scratch\test_b2_perf_out.txt` | `t_perf.bat perfh tests\test_b2_perf.py` | **6 passed** |
| `scratch\inventory_beta1_extracted.json` | runtime inventory of the extracted Beta.1 copy | `files 8844 packages 157`, SHA-256 `622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720`, byte-identical to the pinned file |

Dry-run Beta.1 numbers (500 rows, loaded, one repetition; for plausibility only): selftest 1.07 s wall; GUI first
window 3.7 s; ATA-004 Pearson 1.22 s / ATA-003 one-way 3.55 s per exe process; tier B process 20.8 s, interpreter
start 0.14 s, module import 0.70 s, export 1.46 s; kit A3 13 s, B1 43 s, `B1.replay_direct_s` 3.23 s,
`A3.cancel_latency_s` 0.76 s. Not a baseline.

Red-on-beta.1 does not apply: no product correction in this workstream (the harness is new tooling, its pure logic is
covered by `tests/test_b2_perf.py`, and its end-to-end function is shown by the dry runs on the real Beta.1 portable).

## 4. Other §8 obligations — coverage map

| Obligation | Existing evidence / kit coverage | Integrator action for Beta.2 (exact commands in PERF_PLAN §2) |
|---|---|---|
| Packaged R direct `Rscript` / `source()` replay | kit B1 `B1.replay.direct_vs_source`, `.time_bound`, `.launcher_inert`, measurements `B1.replay_direct_s / _source_s` (frozen c311f9b: 2.682 / 2.712 s) | tier K B1 + tier B replays in the matched run |
| 16k bootstrap | kit B1 (16,000-row draw manifest, 8,612-line script, 123 checks) | matched run tier K |
| 100k bootstrap, exact draw multiplicities incl. row 100000 | source test `tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000` (c311f9b 29.4 s); `tools/bench_a7_p01.py` (source + system R, labelled) | run the test alone on Beta.2 source; optional A7-P01 bundle replay; never change seed / multiplicities / checksums |
| Cancellation acknowledgement | kit `60.cancel` + `60.cancel_latency_s`, `A3.cancel.*` + `A3.cancel_latency_s`, `A3.cancel.no_orphan` | matched tier K |
| Recovery | kit `A3.recovery`, `A3.save.faults`, `A3.save.backups`; Q2 recovery / interruption | full kit run on Beta.2 |
| Large project save/open | kit `A3.large.project`, `A3.large_save_s / _open_s` (0.19 / 0.02 s Beta.1 kit) | matched tier K + tier B `project_save_x4 / project_open` |
| Search stress | kit 61 (15 lmer fits on 100k rows, 4 workers; C-09) + 55/57/60; `qa/ata_adapter/stress/stress_w0.py` | matched tier K; ATA stress runner on the Beta.2 ATA kit |
| Privacy | build privacy check + public-artifact scan (integrator release step) | unchanged, rerun on Beta.2 artifacts |
| Offline launch / no network reliance | manual step P (owner, network disconnected); kit runs offline; source tests `test_console_packages.py::test_O_offline_by_construction`, `test_a4_assistant.py::test_no_network_no_r_no_data`, `test_pb_perf.py::test_a7_p01_launcher_has_no_dependencies_or_network`. No independent network monitor (owner attestation) | full kit with the adapter disabled; owner P step; state "no network monitor" |
| Supported relocation | source tests `test_v133.py::test_full_analysis_bundle_runs_relocated_offline_and_fails_closed`, `test_v134.py::test_validation_manifest_identity_and_relocated_reproduction`; Q2 relocation | `--selftest --full` and `--acceptance --only I,A3` from a second extraction in a folder with a space |
| Short / long paths, controlled non-long-path refusal | kit `A6.export.long_path` (§4.1) | full kit; deep-path `--selftest --full` |
| Transaction cleanup, export consent, original data identity | `export/bundle.py` transaction (stage removed and verified on error); kit 59 (`59.reports.noconsent`), A5 consent, I.* identity | full kit |
| Runtime inventory | verified for the Beta.1 copy (§3) | `build_inventory.py <Beta2>\StatExplore --out …` → must print 8,844 / 157 / `622b2490…` and be byte-identical; else document the authorized change and pin a NEW inventory file (never relabel the pinned JSON) |
| Build identities | `tools/sx_provenance.py` | recompute candidate build metadata, source and runtime identities; no predecessor anchor reused |

### 4.1 A6.export.long_path — staged vs final paths, actual refusal, nothing written

From the code (`export/bundle.py`, `acceptance/cases_a6.py::_export_long`) and this machine:

- **Two paths per file.** Files are written into a hidden sibling stage `<parent>\.<name>.incomplete-<random>\<rel>`,
  and the stage is renamed to the final `<parent>\<name>_<stamp>\<rel>` after every file passed. `_preflight_parent`
  checks every planned relative path against BOTH the stage and the final folder name before anything is created
  (`exporters.planned_paths` → `export_transaction(planned=…)`), and `ExportTransaction._check_length` re-checks the
  real stage path of each file as it is registered.
- **Limit.** `path_limit()` = 259 (file) / 247 (directory) unless `RtlAreLongPathsEnabled()` is true for the process
  (machine policy AND a long-path-aware exe). This machine: `LongPathsEnabled = 0` (registry, read-only query); the
  Beta.1 exe manifest declares `longPathAware = true`. So the kit's "this machine's path limit 259" is the **real**
  process limit here; the check additionally pins `path_limit` to 259 so it also exercises the rule on an enabled
  machine (there it is a simulated limit — state so).
- **Actual refusal.** Destination of 238 characters; `export(... {"xlsx","docx","R","py"}, include_data=True)` raises
  `PathTooLongError` "Not exported: the destination folder path is too long for Windows … at most N … Nothing was
  exported."; the check asserts the error type, the actionable text and that the destination folder is **empty
  afterwards** (no stage, no final folder, no data file). Kit evidence c311f9b: PASS, "destination length 238; this
  machine's path limit 259".
- **Not covered / to do:** enabled-policy long paths (export beyond 260 characters succeeds) only on an existing
  environment where the policy is already enabled (reviewer machine / VM); the policy must not be changed on this
  machine. A clarifying evidence note (no contract change) for the Beta.2 kit record: "staged and final paths both
  preflighted; refusal before any file or folder is created; destination left empty".

## 5. AUD23-05 — disposition text

> **AUD23-05 (P3, evidence provenance) — disposition for Beta.2: CLOSED as relabelled; superseded for acceptance by
> the matched frozen A4 run.** The alpha.3 column "alpha.3 now (8a31a62)" (`docs/v1.4.0-alpha.3/evidence_report_v1.4.0-
> alpha.3.md:76`, left as published) was measured on the working tree immediately before `6fb288e` (src identical to
> `8a31a62`); its JSON records the module path `E:\sx_a3_qual\src` and no commit or digest, so it is **unpinned
> historical context only** (Pearson 0.056 s, one-way ANOVA 2.720 s, Welch ANOVA 0.483 s, Welch t 0.194 s at 100,000
> rows, source tree, tasklist-sampled memory). It is not evidence for Beta.1 or Beta.2 and is not the acceptance
> baseline (directive §8). The acceptance baseline is the **pinned Beta.1 portable** (archive SHA-256 `7b153eea…f5f`,
> exe `3566a441…f9`, commit c311f9b) measured with SX-BENCH-FROZEN 1.0.0 in the same idle session, interleaved with the
> Beta.2 portable: frozen-exe tiers (E, K) and the frozen-bytecode A4 tier (B, Pearson / one-way ANOVA / Welch ANOVA /
> Welch t and the other A4/C-09 workloads at the historical 100,000-row fixture, byte-identical generator and seed).
> Tier B is labelled "frozen bytecode hosted by python.exe", never "frozen exe", and no source timing is labelled
> frozen. Any matched regression > 20 % or delay ≥ 1 s is investigated; no automatic exception (42A-05). Register
> evidence: the matched `comparison.md / .json / .csv` and raw `run.json` files.

## 6. Notes for the integrator / other workstreams

1. **Machine-level stall seen** (dry1): new console-subsystem `Rscript.exe` processes occasionally hang at start
   (`LpcReply`, 0 CPU), affecting another agent's process too. Two such Rscripts (PIDs 113404, 115576) and my dry1
   `StatExplore.exe` (120608) / harness python (115172) could not be terminated (Access denied); dry1's job ends them
   at its timeout (~04:33). Before the matched run, confirm `tasklist` shows no StatExplore / Rscript / python.
2. `packaging/build.py` copies the generated 157-package lock over `r/packages.lock.json` (the committed file is the
   144-package historical lock, SHA-256 `812edbf6…` = `BASELINE_LOCK_PIN`). After building Beta.2 the integ tree will
   show that file modified: do not commit it by accident. The Beta.1 portable's `rlib/packages.lock.json` is
   `4b53fdac…` = the inventory's `candidate_lock_sha256`. (Beta.1 `EVIDENCE.md:15` says "r/packages.lock.json
   byte-identical to alpha.7" — that refers to the post-build working-tree file, not the committed one.)
3. The Beta.2 ATA pilot cases ATA-001/003/004/101/113 must still exist with the same fixture pin for tier E to be
   matched; if a case is changed, tier E for that case is recorded as not comparable (layout-only table differences are
   reported as such, value differences as MISMATCH).
4. If the Beta.2 kit's contract version / pins differ from `SX-ACC-1.4.0b1-1`, tier K uses each artifact's own kit;
   the measurement ids are compared by name (record the two contract versions from `K.verdict`).
5. Tier B needs PyInstaller in the venv (6.22.3 present) and the same CPython (3.11.1) as `_build.json`; `prepare`
   refuses otherwise. Each host is ≈ 360 MB under the matched work folder.
