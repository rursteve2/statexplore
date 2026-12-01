# AUD-W0D aud3: re-audit #2 of candidate C3 (fb965be) against AUD-W0D-07..10

- **Candidate:** commit `fb965becef84a4fcb37a4338f1fcec30ea22304c`, pinned checkout `E:\sx_w0d_c3`, not modified. Diff reviewed: `fc29f70..fb965be -- qa/ata_adapter` (adapter.py, review.py, README, three test files; the launcher is unchanged). C3 controller digest `144e0f41…`; the frozen kit in `owner_dry_c3` bundles the same digest.
- **Method:** the aud2 harness was re-pointed at C3 (`harness3.py`, which loads `aud2_mutations.py` and the new `aud3_mutations.py`).
  - **Restamped pass** (`results.json`, 168 runs): C1 archives with the digest re-stamped to C3's.
  - **Real pass** (`results_real.json`, `raw_real/`, 180 runs): fresh C3 archives — source `runs/candg_c3/…211036_9ee0cac8`, frozen kit dry run `owner_dry_c3/…/211300_12c8f71f`, killed run `stress_c3/sr04_1/…212314_4427555f` — reviewed with Python 3.11, 3.13 and the C3 frozen exe.
  - **`legacy_underpin.py` / `.out`:** the legacy semantic checks *below* the new SHA-256 pin, exercised in-process by pinning each mutated copy temporarily. This is audit-only; the repository was not modified.
  - **`impl_tests_c3_full.txt`:** the implementer suite with every archive environment variable set.
- **Rules followed:** no edits to the repository or originals; copies only; regenerated manifests for semantic tests.

## Verdict: GO-with-fixes

AUD-W0D-07, 08, 09 and 10 are closed. No current strict replay produced a false all-pass, and all legitimate evidence replays as before. The one required fix is again in the tests: C3's own suite is red because of one stale assertion (AUD-W0D-12). Fix it and re-run the suite with the archive environment variables set. That variable set is what exposes it, and the implementer's run apparently did not have them.

## Status of the C2 findings

| ID | Status | Evidence |
|---|---|---|
| AUD-W0D-07 (self-note made a mismatch "consistent") | **CLOSED** | `N-SELFNOTE-PASS`, `N3-SELFNOTE-PASS-DETAIL-ONLY`, `N3-SELFNOTE-GUI` (note inside the gui detail), `N-SELFNOTE-GMISS`: all rc 3, INCONSISTENT, NOT all pass (real C3 archives). Mismatch is now decided before annotation, and `consistent = not any(mismatch)`. Reordering summary keys stays CONSISTENT (`N3-CLAIM-KEYORDER`), which is correct because dict equality ignores order. |
| AUD-W0D-08 (legacy trusts self-declared labels) | **CLOSED** | `--legacy` now requires `sha256(archive)` to be one of 4 pins. All 4 match the originals in `E:\sx_w0d_work\orig` (`03f9ddeb…` QA-ATA.3, `aba0dd61…` QA-ATA.3 SR04, `1d797ce5…` QA-ATA.4 dry run, `01957c2d…` QA-ATA.4 FT). The full 0.3.1 reshape (`N-031-FORGED`, `N-031-FORGED-EXIT1`), every other legacy mutation, and even an *unmodified re-pack* of an original (`N3-LEG-REZIP-A3`, `N3-LEG-REZIP-FT`) are rejected with "only the pinned historical archives". This holds in py311, py313 and the frozen exe (`FRZ-AS-031-EXE`). **No runtime hook:** `LEGACY_ARCHIVES` is a module constant. `review.py`, `adapter.py`, `ata_controller.py` and `Run_ATA_Pilot.ps1` read no environment variable or file that could extend it; the only `environ` use near the controller is `build_kit.py` (build time, digest file). The tests use `mock.patch.dict` in-process, which is test-only. **The layer below the pin is intact:** with each mutated copy pinned in-process, all 28 legacy mutations give the same rc and reason as in aud2 (`legacy_underpin.out`). **Rescore:** the verdict line now reads "Diagnostic recomputation only (no claim about this archive): every recomputed case passes" (`N3-RES-PASS-LINE`, `N-RES-030-FORGED`, rc 4). The JSON field `all_cases_pass` is still `true` for a passing diagnostic. That is informational only: exit 4, the launcher does not use rescore, and the line makes no claim. |
| AUD-W0D-09 (not-started record beside real output) | **CLOSED** (see AUD-W0D-11 for a narrow remainder) | `N3-NS-WITH-OUTPUT` (worker) and `N3-NS-GUI-WITH-OUTPUT`: EVIDENCE_INVALID "says not started, but its output folder is not empty"; with the summary co-edited: CONSISTENT, NOT all pass. Legitimate not-started evidence (`N-NS-WORKER`, `N-NS-WORKER-R01`, `N-NS-GUI`, empty `raw/` dir `N3-NS-RAW-EMPTYDIR`) still replays CONSISTENT as BLOCKED. |
| AUD-W0D-10 (stale XVER-03 assertion) | **CLOSED** | The `test_xver03_native_scale_outside_tolerance` assertion was updated, and this test passes in the C3 suite. |
| test_nc20 update | **Legitimate; it strengthens the test** | The test still claims `NOT_APPLICABLE` for a passing case and still asserts `consistent_with_claimed_summary is False` and the "claimed result not verified" detail. Only the expected recomputed status changed, from FAIL (the C1 overwrite that AUD-W0D-02 removed) to the true recomputed CONTRACT_PASS. It also adds `all_cases_pass is False`, a new and stronger assertion. Independent check: `N3-CLAIM-NA` (rc 3, NOT all pass) and `N3-CLAIM-FAIL-ON-PASS` (rc 3). |
| AUD-W0D-01..06 | **Remain CLOSED** | Every aud1 and aud2 mutation was re-run. Each gives the same rc and all-pass value as on C2, except where the new pin makes legacy copies rejected earlier, which is expected. |

## New findings

| ID | Sev | Finding | Reproduction / fix |
|---|---|---|---|
| AUD-W0D-12 | **P3, fix before release (red suite)** | **C3's own test suite fails one test.** `test_process_records.CurrentMutations.test_proc14_identity_tampering_no_fallback` (line 374) asserts `'pinned controller digest'` for a current archive relabelled 0.3.2 under `--legacy`. The new archive pin rejects it earlier, with "only the pinned historical archives". The reviewer behaviour is correct (rc 1, no fallback); only the assertion is stale. | `impl_tests_c3_full.bat`: 210 tests, **1 failure**, 92 skipped. Fix: assert the pin message, and exercise the digest-pin layer through `review_pinned`. My in-process run (`ID-032-LEG-BADDIG` in `legacy_underpin.out`) shows that layer still rejects with "pinned controller digest". |
| AUD-W0D-11 | P3 (optional) | **The not-started check only looks inside the `raw/` or `gui/` folder.** A not-started record is still accepted as BLOCKED when `raw` is a *file* rather than a folder (`N3-NS-RAW-IS-FILE`), or when the output sits in a differently named sibling folder (`N3-NS-OUTPUT-ELSEWHERE`). It is never a pass, and the controller never writes such a layout. | Both cases: rc 2, CONSISTENT, BLOCKED, NOT all pass. Optional fix: require that `raw`/`gui` does not exist at all, or is an empty folder, and that the case folder has nothing beyond the files the controller writes. |

**Informational, no action needed:** the pin is checked by hashing the file path before the ZIP is opened. Swapping the file between the hash and the open would need local write access during the review; that risk is negligible.

## Legitimate evidence (real C3 archives and originals)

| Control | Result |
|---|---|
| QA-ATA.3 (0.3.1, pinned) `--legacy` | rc 2, LEGACY CONSISTENT, 8 CONTRACT_PASS, 1 REFUSAL_PASS, A3 8 GUI_PASS, 55/55, all pass (py311, py313, exe) |
| QA-ATA.3 SR04 (0.3.1, pinned) `--legacy` | rc 2, LEGACY CONSISTENT, 2 BLOCKED, 5 CONTRACT_PASS, 1 FAIL, 1 REFUSAL_PASS; A3 5 BLOCKED, 43/43, NOT all pass (py311, py313, exe) |
| QA-ATA.4 dry run (0.3.2, pinned) `--legacy` | rc 2, LEGACY CONSISTENT, all pass, 55/55 (py311, py313, exe) |
| QA-ATA.4 forced termination (pinned) `--legacy` | rc 2, LEGACY CONSISTENT, **3 BLOCKED, 4 CONTRACT_PASS, 1 FAIL, 1 REFUSAL_PASS; A3 4 BLOCKED**, 40/40, NOT all pass (py311, py313, exe) |
| C3 source, strict | rc 2, CONSISTENT, all pass, 55/55 (py311, py313, exe) |
| C3 frozen kit dry run, strict | rc 2, CONSISTENT, all pass, 55/55 (py311, py313, exe). The kit launcher log says "PILOT OUTCOME: all cases pass …" |
| C3 killed run (sr04), strict | rc 2, CONSISTENT, 3 BLOCKED, 5 CONTRACT_PASS, 1 REFUSAL_PASS; A3 5 BLOCKED; NOT all pass (py311, py313, exe) |
| AUD-ATA4-01 controls | The 0.3.2 reviewer still gives "All cases pass" on null mutations (`REPRO-032-*`). C3 rejects null mutations on the frozen, source and killed archives (`FRZ-WNULL(-EXE)`, `FRZ-GNULL(-EXE)`, `SRC-*NULL*`, `SR04-GNULL-001`). |

The only all-pass outcomes among the 180 real-pass runs are the positives, the re-pack control, the 0.3.2-reviewer reproduction, and the benign controls (`SRC-FILE-CASE`, `SRC-EXIT-NEG0`, `SRC-GUI-STRFALSE`, `N3-CLAIM-KEYORDER`).
