# Alpha.5 developer evidence (unit, build, smoke)

Scope, per the owner directive of 2026-12-03: the developer runs essential unit, build and smoke tests. The
independent reviewer and test environment own comprehensive verification, stress, performance, physical DPI, installer
upgrade, and frozen GUI pilot / real-display runs.

This file replaces the alpha.4 EVIDENCE.md, which the reviewer reported missing from the delivery. It is included in
this release's source zip and in the repository.

## Build and release files

| Item | Result |
|---|---|
| Build commit (tag `v1.4.0-alpha.5`) | `8d0a0c6794a5b7ace3982f32280db87393ac6a02` |
| `_build.json` | `clean = true`, no dirty paths; source digest `d8502c7fe2df81a6…` over 139 program source files; Python 3.11.1 |
| `StatExplore.exe` SHA-256 | `ff7541427bb364bd581147df5cdcccb51ca1136ac2c4effc813e2b93472698e8`, identical in a fresh extraction of the portable zip |
| Release file SHA-256 values | `SHA256SUMS.txt` attached to the GitHub release (portable, Setup, Acceptance-Kit, Evidence, source) |
| Provenance (`tools/sx_provenance.py --source-zip … --portable …`) | OVERALL PASS. Archive commit equals build commit; archive source digest equals the build's. |
| Dependency inventory | `DEPENDENCIES.md`. No new R or Python dependency in alpha.5. |

## Tests

**Full suite on a pinned worktree of `17e5b08`.**
- What `17e5b08` is: the integration of all five workstreams, with the version set to 1.4.0-alpha.5.
- Size: 100 test files in 8 groups; the file list was regenerated from the pinned tree before the run.
- Result (JUnit total 2584): **2343 passed, 241 declared skips, 0 failed, 0 errors**.
- The skips are pandas-2-only tests and declared skips. The 100k-row review bootstrap (`test_v140a1`) passed in this
  run. It timed out in two workstream runs on a loaded machine and needs to run alone.

**Commits after `17e5b08`, up to the build commit `8d0a0c6`, with targeted re-runs.**
- **A5-D02** (Cronbach's alpha, `analysis/builders.py`): `test_a5_integration.py::test_a5_d02_*` was red before the
  fix and is green now. `test_analyses.py -k cronbach` passes, and `test_a5_teach.py -k EXT_A4_08` (every level and
  style for every kind, including alpha) passes.
- **Kit launcher texts:** `test_v140a1.py -k launcher` passes.
- **The rest:** documentation and registers only.

**New alpha.5 test files** (collected test cases in the pinned full run, parametrized cases counted individually).
- `tests/test_a5_integrity.py`: 41.
- `tests/test_a5_viz.py`: 28.
- `tests/test_a5_screen.py`: 57.
- `tests/test_a5_teach.py`: 82.
- `tests/test_a5_acceptance.py`: 5 (kit case A5).
- `tests/test_a5_integration.py`: A5-D01 in the pinned run; A5-D02 added afterwards (2 tests now).
- Each correction has a test named after its ID. Workstream red runs against 4a7ef82 are recorded in each workstream's
  report: the new viz tests were 27 / 27 red; integrity, teaching and screening were red per ID, with exceptions
  stated in the defect register notes.

**ATA adapter 0.5.0 (candidate-source pilot).**
- Run on an export of `07b977e` (adapter integration) with the alpha.5 version, using `--candidate-src --gui
  --gui-offscreen` with real R.
- Result: 28 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22 GUI_PASS, anchors 55/55.
- Strict replay: CONSISTENT. Legacy replays of the alpha.3 archives: CONSISTENT.
- Adapter suite: 295 pass + 36 skips (the frozen-current tests, which need a frozen 0.5.0 run).

## Frozen application (portable)

| Check | Result |
|---|---|
| `StatExplore.exe --selftest --full` (build folder) | OK: all analyses, discovery variants, transfer identity, 133 export files, project save/reopen, R console |
| Acceptance kit `SX-ACC-1.4.0a5-1` | Run from a fresh extraction of the kit ZIP against a fresh extraction of the portable ZIP, offline, with the bundled R only. **Overall PASS: 209 / 209 mandatory checks.** Cases D, I, 55–61, A3 and A5 all completed. A5 (C+D workflows: screening, Assistant, actual ggplot2 / base R Studio drawings, export manifest, binding verdicts, AMD Poisson / BY) passed 24 / 24. The result ZIP is the release asset `StatExplore-1.4.0-alpha.5-Evidence.zip`. |
| Measurements (evidence, not pass / fail) | Cancel acknowledgement 1.62 s; 100k import 1.96 s; 15 lmer fits on 100k rows 53.4 s; peak app working set 275 MB; R cancellation 0.42 s |

## Privacy

| Artifact | Result |
|---|---|
| Built application folder (10,553 files and their compressed contents) and portable zip | Build privacy check (AUD23-02 extended forms): no builder identity |
| Installer, Acceptance-Kit zip, Evidence zip | Same check: no builder identity |
| Source zip | The plain `git archive` hit two known AUD23-04 files. The public archive sanitizes both; see `PUBLIC_SOURCE_NOTE.md` inside it. **Re-scan: no builder identity. Provenance: PASS.** |

How the source zip was sanitized:
- `tests/fixtures/v1_0_project.sxp`: an equal-length placeholder replaces the name. SQLite integrity_check is ok, and
  the 93 tests that use the file pass with the sanitized copy.
- The historical v1.3.6 owner acceptance ZIP is omitted from the source zip. No test or build step uses it.

The git repository keeps the originals: the owner chose no history rewrite, and AUD23-04 is an open owner decision.

## Not run by the developer

These are owned by the independent environment or are approved deferrals:
- frozen ATA pilot with the 0.5.0 owner kit (the kit launcher is not rebuilt for alpha.5);
- real-display GUI automation;
- stress and orphan sampling;
- performance benchmarks against alpha.4;
- pandas 2.x runtimes;
- physical display scaling;
- installer upgrade on the owner's PC;
- clean-machine installation (owner-approved deferral).
