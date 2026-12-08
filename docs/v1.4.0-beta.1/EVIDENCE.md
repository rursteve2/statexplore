# Beta.1 developer evidence (unit, build, smoke, actual button routes)

Scope: the developer runs essential unit, build and smoke tests, exercises the actual button routes, and supplies
working testing interfaces. The independent reviewer and the owner run comprehensive qualification (directive §6).
Nothing here is an acceptance verdict, and no requirement is satisfied by a developer pass count alone.

## Build and release files

| Item | Result |
|---|---|
| Build commit (tag `v1.4.0-beta.1`) | `c311f9b5bd32128470344320356ce0e248466e3b` |
| `_build.json` | `clean = true`, no dirty paths; source digest `8d0eece26ab42a68…` over 155 program source files; Python 3.11.1, pandas 3.1.1, PySide6 6.12.0, PyInstaller 6.22.3 |
| `StatExplore.exe` SHA-256 | `3566a4417b3f23055db91e674333cd08c2489842a011731241de7a2c626ad9f8` (fresh extraction of the portable zip) |
| Provenance (`tools/sx_provenance.py --source-zip … --portable …`) | **OVERALL PASS**: archive commit = build commit; archive source digest = build digest (155 files) |
| Candidate R runtime (`build_inventory.py` on the portable) | 8,844 files, 157 packages; inventory SHA-256 `622b2490…` = pin of `CANDIDATE_INVENTORY_1.4.0-alpha.7` (`r/packages.lock.json` byte-identical to alpha.7) |
| Build privacy check | 10,555 files and their compressed contents: no builder identity |
| Release file SHA-256 values | `SHA256SUMS.txt` attached to the release |

## Tests

**Final-commit full suite on the build commit `c311f9b`** (123 test files in 8 groups, file list regenerated from the
pinned tree; JUnit totals checked): **3,560 tests: 3,318 passed, 242 declared skips, 0 failed, 0 errors.** The skips are
the alpha.7 set: pandas-2-only tests (`test_v140a2.py`, 234 incl. parametrized), the candidate-portable test in
`test_a6_ata.py` (covered by the frozen pilot below), one contract test (`mu` exists only for the one-sample test) and
the screenshot test.
The A7-P01 test `tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000` passed inside the full
suite (alpha.7: timed out at 1,800 s under load; 1,553 s alone).

Earlier pin `c9ce0ae` (merge of the five correction workstreams before the kit / version commit): 3,545 tests, 3,303
passed, 242 skips, 0 failed. Delta `c9ce0ae` → `c311f9b`: kit case B1, ATA adapter 0.8.0, version 1.4.0-beta.1, the
model-editor fix PB-D03 was already in; documentation.

**New beta.1 test files** (each correction red on the alpha.7 code, details in `WS_*_NOTES.md`): `test_pb_teach.py`
(64; on alpha.7 source 55 failed, 1 error), `test_pb_iso.py` (34 incl. parametrized; 32 of 33 red on alpha.7),
`test_pb_context.py`, `test_pb_d10.py` (9; 9 red), `test_pb_val.py` (23; 20 red), `test_pb_perf.py` (8; 4 red, the other
4 check behaviour that must not change), `test_pb_integ.py` (PB-D03; red), `test_pb_acceptance.py` (14; 7 red controls),
`qa/ata_adapter/tests/test_x18.py` (19).

## A7-P01 benchmark (matched; `WS_PERF_NOTES.md`, `tools/bench_a7_p01.py`)

One exported 100,000-row bootstrap bundle (seed 1, row 100000 drawn), system R 4.6.2 with the shipped library,
`--vanilla`, bundle folder as working directory; every run exit 0, 123 checks, 0 FAIL, byte-identical check roster.

| Path | Runs | Wall (s) |
|---|---|---|
| alpha.7, direct `Rscript validation_reproduce.R` | 2 | 2,118 / 1,869 |
| alpha.6, direct `Rscript` | 1 | 1,875 |
| alpha.7 / alpha.6, `Rscript -e "source(...)"` | 3 / 1 | 7.5 – 8.4 |
| beta.1, direct `Rscript` (launcher) | 3 | 7.77 / 7.81 / 7.89 (median 7.81) |

Peak working set ≈ 495 MB (fixed and `source()` paths) vs ≈ 585 MB (old direct path). The slow alpha.7 runs overlapped
other jobs (recorded per run); the slow path is CPU-bound. Kit B1 on the frozen build: 16,000-row bundle direct
2.68 s vs `source()` 2.71 s, identical output.

## Frozen application (fresh extraction of the portable zip)

| Check | Result |
|---|---|
| `StatExplore.exe --selftest --full` | **OK**: all analyses, discovery variants, transfer identity, 133 export files (longest full path 191, limit 259), project save/reopen, R console |
| Acceptance kit `SX-ACC-1.4.0b1-1` | Fresh extraction of the kit ZIP against the portable, offline, bundled R only. **Overall PASS: 276 / 276 mandatory checks** (cases D, I, 55–61, A3, A5, A6, A7 and the new B1, 21/21). Result ZIP `StatExplore_v1.4.0-beta.1_Acceptance_Results_20261208_180714_144.zip` (SHA-256 `c039e431…`) in the Evidence asset |
| Kit measurements (evidence) | 15 lmer fits on 100k rows 46.2 s; peak app working set 283 MB; 100k project save 0.19 s / open 0.02 s; R cancellation 0.45 s; cancel acknowledgement 1.36 s |
| Frozen ATA pilot (adapter 0.8.0, `ATA-CONTRACT-1.8.0`) | Release executable (`--worker-exe`, SHA pinned, QA build tree verified) with `--candidate-runtime --gui` on the real display. **37 CONTRACT_PASS, 2 REFUSAL_PASS, A3 32 GUI_PASS** (incl. ATA-215 Teaching Studio A → B), anchors 55/55. Archive `ATA_Pilot_20261208_181545_f7421e21.zip` (SHA-256 `733162f5…`). Exit code 2 is the adapter's deliberate "pilot gates outstanding" code |
| Strict review (`controller/review.py --worker-sha --worker-tree-sha`) | **STRICT_REPLAY CONSISTENT**: every claimed record matches the recomputation; all cases pass |
| Candidate-source pilot (workstream KIT, offscreen) | 37 CONTRACT_PASS, 2 REFUSAL_PASS, 32 GUI_PASS, anchors 55/55; strict replay CONSISTENT |

## Privacy (decision 42A-04)

The independent 16/16 mapping evidence is acknowledged (no new derivative was produced). Fresh scan of the candidate's
public artifacts: the build privacy check (portable, installer, both kits, source zip, kit results) and a second scan
for user paths, e-mail and computer names including nested ZIPs (positive control first) — clean; the source archive
contains only the owner's published repository URL / publisher entries and the historical commit-author line of the
v1.0 release audit, as in every release.

## Not run by the developer (independent environment / owner)

Physical DPI 100/125/150 %, 1536×864 logical resolution, screen reader, long-path controlled refusal on the owner's
Windows policy, installed upgrade / rollback / uninstall on the owner's PC, re-timing A7-P01 on the packaged build by
the reviewer, Q1 / Q2 qualification rounds. Clean-machine install: owner-approved deferral (not run).
