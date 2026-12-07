# Alpha.6 developer evidence (unit, build, smoke)

Scope: the developer runs essential unit, build and smoke tests and supplies working testing interfaces. The
independent reviewer and the owner handle comprehensive qualification (directive §1, §6). Nothing here is an
acceptance verdict.

## Build and release files

| Item | Result |
|---|---|
| Build commit (tag `v1.4.0-alpha.6`) | `80ff1bf52ba9d17f2318b7c382c46ab9ab7fbabe` |
| `_build.json` | `clean = true`, no dirty paths; source digest `8cccc8714efdab53…` over 149 program source files; Python 3.11.1, pandas 3.1.1, PySide6 6.12.0 |
| `StatExplore.exe` SHA-256 | `15ea8ae93449b8875a4e292e949644c4ba0d5569b9a5dd34cac797acb17ff2cb` (fresh extraction of the portable zip) |
| Provenance (`tools/sx_provenance.py --source-zip … --portable …`) | **OVERALL PASS**: archive commit = build commit; archive source digest = build digest (149 files) |
| Candidate R runtime (`qa/ata_adapter/controller/runtime.py`) | **RUNTIME VERIFIED**: 8,844 files = `CANDIDATE_INVENTORY_1.4.0-alpha.6` (inventory `778cc861…`); Alpha.2 files byte-identical to the pinned Alpha.2 portable; only the 13 approved additions beyond it |
| Release file SHA-256 values | `SHA256SUMS.txt` attached to the release |
| Dependency inventory | `DEPENDENCIES.md`; no new production dependency |

## Tests

**Full suite on a pinned worktree of `0a4371a`** (all six workstreams merged plus integration fixes A6-I01..I03;
110 test files in 8 groups; the file list was regenerated from the pinned tree before the run).
- JUnit total 2,909: **2,666 passed, 242 declared skips, 1 failed, 0 errors.**
- The failure was `tests/test_ata_pilot.py::test_gui_seam_isolates_every_qsettings_object`. It patched the
  module-level QSettings that the isolated-profile change removed. The test was updated on `a6/ata` (it now uses
  `gui.settings`; the seam still isolates settings) and passes on the tip.
- The skips are pandas-2-only tests and declared skips (241 in alpha.5, plus 1 screenshot test that runs only with
  `STATEXPLORE_SHOTS`).

**After the pin** (`0a4371a` → build `80ff1bf`): kit case A6, version/count updates, documentation.
- Every changed or affected test file was re-run on `7db65e9`: `test_ata_pilot`, `test_v140a1`, `test_a5_acceptance`,
  `test_a6_ata`, `test_v136`, `test_a6_integ`. Result: **166 passed, 1 skipped** (it needs `ATA_CANDIDATE_PORTABLE_DIR`;
  the frozen runtime preflight above covers it).
- The commits from `7db65e9` to `80ff1bf` change only documentation, registers and the installer script.

**New alpha.6 test files** (test functions; parametrized cases counted once):
`test_a6_int.py` 31 · `test_a6_viz.py` 17 · `test_a6_val.py` 24 · `test_a6_tch.py` 22 · `test_a6_tch_c56.py` 11 ·
`test_a6_tch_mixed.py` 6 · `test_a6_tch_report.py` 11 · `test_a6_gui.py` 17 · `test_a6_ata.py` 12 ·
`test_a6_integ.py` 3. Each correction has a test named after its ID. Red-on-old-code evidence is in each
workstream's notes (`WS_A..F_NOTES.md`); the integration tests A6-I01..I03 were red on the merged tree before their
fixes.

**Owner decision 1 reference campaign A6-MEQ-1** (`tests/fixtures/a6/mean_equiv_power/`): 1,640 TOST and 2,160
noninferiority reference rows and 19 minimal-n specifications (PowerTOST 1.5-7, TOSTER 0.8.6, separate library). Max
deviation 4.2e-10 (TOST, tolerance 5e-8) and 5.9e-13 (NI, tolerance 1e-9); 19/19 minimal n. Two negative controls
fail by more than 1000x.

## Frozen application (fresh extraction of the portable zip)

| Check | Result |
|---|---|
| `StatExplore.exe --selftest --full` | **OK**, 0 BAD: all analyses, discovery variants, transfer identity, 133 export files (destination 34 characters, longest full path 191, path limit 259), project save/reopen, R console |
| Acceptance kit `SX-ACC-1.4.0a6-1` | Fresh extraction of the kit ZIP against the portable, offline, bundled R only, neutral TEMP. **Overall PASS: 232 / 232 mandatory checks.** Cases D, I, 55–61, A3, A5 (24/24) and A6 (23/23) completed. Result ZIP in the Evidence asset. |
| Kit measurements (evidence, not pass / fail) | cancel acknowledgement 1.27 s; 100k import 1.6 s; 15 lmer fits on 100k rows 43.0 s; peak app working set 279 MB; R cancellation 0.41 s |
| Frozen ATA pilot (adapter 0.6.0, `ATA-CONTRACT-1.6.0`) | Release executable (`--worker-exe`, SHA pinned, QA build tree of 1,709 files verified) with `--candidate-runtime --gui` on the **real display**. **31 CONTRACT_PASS, 2 REFUSAL_PASS, A3 30 GUI_PASS** (ATA-206 is API-only), anchors 55/55. Archive `ATA_Pilot_20261207_100405_aab0aa7b.zip` (SHA-256 `6bcded86…`). Exit code 2 is the adapter's deliberate "pilot gates outstanding" code. |
| Strict review (`controller/review.py --worker-sha --worker-tree-sha`) | **STRICT_REPLAY CONSISTENT**: every claimed record matches the recomputation; all cases pass |
| Candidate-source pilot (`db03617`, offscreen) | 31 CONTRACT_PASS, 2 REFUSAL_PASS, 30 GUI_PASS, anchors 55/55; strict replay CONSISTENT |

## Privacy

| Artifact | Result |
|---|---|
| Built application folder (10,553 files and their compressed contents), portable zip | Build privacy check: no builder identity |
| Setup, Acceptance-Kit zip, ATA-Pilot-Kit zip, Evidence zip | Same check: no builder identity |
| Source zip | Plain `git archive` of `80ff1bf` (zip comment = commit). **No sanitizing step was needed**: owner decision 2 replaced the two AUD23-04 files in the repository. Scan: no builder identity. Positive control: the private original of `v1_0_project.sxp` is flagged by the same scanner. |

The Evidence zip was assembled from neutral-TEMP runs; test-log warning lines that contained the developer's
environment path were excluded (results lines only).

## Not run by the developer

Owned by the independent environment or the owner, or approved deferrals:
- installed upgrade / rollback on the owner's computer (guide: `UPGRADE_AND_ROLLBACK.md`);
- physical display scaling (100/125/150 %), screen readers, real-mouse splitter dragging;
- stress, orphan sampling and performance against alpha.5;
- pandas 2.x runtimes;
- second-computer portable test (supplemental);
- clean-machine installation (owner-approved deferral).
