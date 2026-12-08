# Alpha.7 developer evidence (unit, build, smoke, actual button routes)

Scope: the developer runs essential unit, build and smoke tests, exercises the actual button routes, and supplies
working testing interfaces. The independent reviewer and the owner run comprehensive qualification (directive §5).
Nothing here is an acceptance verdict.

## Build and release files

| Item | Result |
|---|---|
| Build commit (tag `v1.4.0-alpha.7`) | `5d36ac74da95e38fdcfc0c04a611f729d33a3265` |
| `_build.json` | `clean = true`, no dirty paths; source digest `8f914460987d31c9…` over 153 program source files; Python 3.11.1, pandas 3.1.1, PySide6 6.12.0, PyInstaller 6.22.3 |
| `StatExplore.exe` SHA-256 | `a5c2bdd7714fc93166d0aa7313482951380e706b0c3f5f0be0b40459c0e70809` (fresh extraction of the portable zip) |
| Provenance (`tools/sx_provenance.py --source-zip … --portable …`) | **OVERALL PASS**: archive commit = build commit; archive source digest = build digest (153 files) |
| Candidate R runtime (`build_inventory.py` on the portable) | 8,844 files, 157 packages; inventory SHA-256 `622b2490…` = `INVENTORY_PIN` of `CANDIDATE_INVENTORY_1.4.0-alpha.7` (no R package added or changed) |
| Build privacy check | 10,555 files and their compressed contents: no builder identity; evidence and kits scanned again (clean) |
| Release file SHA-256 values | `SHA256SUMS.txt` attached to the release |

## Tests

**Pinned full suite on `7a960cc`** (merge of the four correction workstreams S, P, V, T; 114 test files in 8 groups,
file list regenerated from the pinned tree).
- JUnit total 3,397: **3,154 passed, 242 declared skips, 1 failed, 0 errors.**
- The failure was `tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000`: the exported replay hit
  the test's 1800 s limit while the kit workstream's R tests ran concurrently. Re-run **alone on the tip: PASSED in
  1553 s** (alpha.6: 1500 s). Diagnosis: the same bundle replays in ~8 s through `source()`, but ~25 min with
  `Rscript validation_reproduce.R` (Rscript's file mode re-parses the multi-megabyte script); identical on alpha.6, so
  pre-existing. Recorded as **A7-P01** (P3, open; the bundle layout is frozen by accepted contracts).
- Skips: pandas-2-only tests and declared skips (unchanged from alpha.6).

**After the pin** (`7a960cc` → build `5d36ac7`): kit / adapter workstream K (incl. the Ctrl+Shift+S main-window fix),
version, documentation. Re-run on the tip: `test_a7_acceptance`, `test_a5_acceptance`, `test_a6_ata`, `test_ata_pilot`,
`test_a7_studio`, `test_gui`, `test_a6_gui`, `test_v140a1` (minus the 100k test, run separately): **163 passed,
1 skipped** (needs `ATA_CANDIDATE_PORTABLE_DIR`; the frozen pilot below covers it). Adapter suite (workstream K):
359 OK, 200 environment-gated skips; `test_x17` with the GUI route: 24 OK.

**New alpha.7 test files**: `test_a7_studio.py` (26 tests), `test_a7_pred.py` (10), `test_a7_valid.py` (50 incl.
parametrized), `test_a7_teach.py` (400 incl. parametrized), `test_a7_acceptance.py` (8), `qa/ata_adapter/tests/test_x17.py`.
Every correction's tests were red on the alpha.6 code (details in `WS_*_NOTES.md`): the real-click save raised
`AttributeError: 'bool' object has no attribute 'strip'`; all 20 EXT-A3-03 tests and the 8 EXT-A4-21 adverse controls
failed; 327 of the EXT-A3-07 tests failed.

## Frozen application (fresh extraction of the portable zip)

| Check | Result |
|---|---|
| `StatExplore.exe --selftest --full` | **OK**: all analyses, discovery variants, transfer identity, 133 export files (destination 34 characters, longest full path 191, limit 259), project save/reopen, R console |
| Acceptance kit `SX-ACC-1.4.0a7-1` | Fresh extraction of the kit ZIP against the portable, offline, bundled R only. **Overall PASS: 255 / 255 mandatory checks** (cases D, I, 55–61, A3, A5, A6 and the new A7, 23/23). Result ZIP `…_20261208_035238_452.zip` (SHA-256 `fc425a59…`) in the Evidence asset |
| Kit measurements (evidence) | 15 lmer fits on 100k rows 43.1 s; peak app working set 281 MB; 100k project save 0.17 s / open 0.02 s; R cancellation 0.42 s |
| Frozen ATA pilot (adapter 0.7.0, `ATA-CONTRACT-1.7.0`) | Release executable (`--worker-exe`, SHA pinned, QA build tree verified) with `--candidate-runtime --gui` on the real display. **35 CONTRACT_PASS, 2 REFUSAL_PASS, A3 31 GUI_PASS** (incl. ATA-210 Studio save / favourites / reopen through real clicks), anchors 55/55. Archive `ATA_Pilot_20261208_041044_37b6b86a.zip` (SHA-256 `12d14623…`). Exit code 2 is the adapter's deliberate "pilot gates outstanding" code |
| Strict review (`controller/review.py --worker-sha --worker-tree-sha`) | **STRICT_REPLAY CONSISTENT**: every claimed record matches the recomputation; all cases pass |
| Candidate-source pilot (workstream K, offscreen) | 35 CONTRACT_PASS, 2 REFUSAL_PASS, 31 GUI_PASS, anchors 55/55; strict replay CONSISTENT |

## Privacy (owner decision 7)

`tools/verify_public_derivatives.py` against the private originals: 13 / 13 checks PASS
(`PRIVACY_DECISION7_VERIFICATION.md`; report without identifiers in the Evidence asset). Build privacy check and a
second identifier scan of every evidence file and kit: clean (the source archive contains only the owner's published
author / publisher entries, as in every release).

## Not run by the developer (independent environment / owner)

Physical DPI 100/125/150 %, 1536×864 logical resolution, screen reader, installed upgrade / rollback / uninstall on the
owner's PC, remaining ATA negative / interrupted-run controls, Q1 / Q2 qualification rounds. Clean-machine install:
owner-approved deferral (not run).
