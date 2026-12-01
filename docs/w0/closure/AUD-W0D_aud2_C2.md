# AUD-W0D aud2: re-audit of candidate C2 (fc29f70) against AUD-W0D-01..06

- Candidate: commit `fc29f7049772a7b1a9841ceac3bdeac5bf0f9f37`, pinned checkout `E:\sx_w0d_c2`, not modified. Diff reviewed: `4a91fb6..fc29f70 -- qa/ata_adapter` (adapter.py, review.py, two test files; the launcher is unchanged). C2 controller digest `e79102a5…`; the frozen kit in `owner_dry_c2` bundles the same digest.
- Method: the aud1 harness was re-pointed at C2 (`harness2.py`) with 34 new C2-specific mutations added (`aud2_mutations.py`). Two full passes:
  1. **Restamped pass** (`results.json`, `raw/`, 151 runs): the C1 archives with their `controller_digest` re-stamped to C2's, so that semantic checks could run before fresh archives existed. Positives on the unmodified C1 archives are correctly rejected by C2 strict mode (digest changed).
  2. **Real pass** (`results_real.json`, `raw_real/`, 162 runs): fresh C2 archives — source `runs/candg_c2/…202516_18cc9960`, frozen dry run `owner_dry_c2/…/202738_c6505fea`, killed run `stress_c2/sr04_1/…202855_26704a2d` — reviewed with Python 3.11, 3.13 and the C2 frozen `ATA_Controller.exe`.

  Both passes agree on every mutation; the only differences are the expected digest rejections of unmodified C1 archives. Other artifacts: `unit_record_process.py` / `.out` (controller-side `record_process`, the not-started schema and `detail()`), `impl_tests_c2_full.txt` (implementer suite), `xver03_c1.txt`. Rules followed: no edits to the repository or originals; copies only; regenerated manifests for semantic tests.

## Verdict: GO-with-fixes

All six aud1 findings are closed for the reported vectors. Across 313 runs, no current strict replay produced a false all-pass, and legitimate evidence is preserved. The one required fix is small and in the tests: C2's own suite is red (AUD-W0D-10, one stale assertion). The other new findings are P3 and can be tracked.

## Status of the aud1 findings

| ID | Status | Evidence (harness IDs, real C2 archives unless stated) |
|---|---|---|
| AUD-W0D-01 (legacy/rescore relabel) | **CLOSED** for the reported vectors; residual tracked as AUD-W0D-08 | These are now rejected: a current archive relabelled 0.3.1 (`ID-031-LEG-*`: "adapter 0.3.1 archives have other run-manifest fields", including frozen exe `FRZ-AS-031-EXE`); a fabricated `process.json` in QA-ATA.3 (`ID-A3-FAKEPROC-WMISS`, `N-A3-FAKEPROC`: "have no process records"); one record left in, including a `PROCESS.JSON` case variant (`N-031-ONE-LEFT`, `N-031-UPPER-LEFT`); QA-ATA.3 relabelled 0.3.2 with the right keys and digest (`N-A3-AS-032-KEYS`); a 0.3.2 archive with an extra key or with every record deleted (`N-032-EXTRAKEY`, `N-032-ALLFILEDEL`). In rescore mode, a 0.3.0 relabel that keeps markers is now validated (`ID-031-RES-WMISS`, `N-RES-030-WMISS`, `N-RES-030-NODIG-WMISS`: EVIDENCE_INVALID, NOT all pass). |
| AUD-W0D-02 (status overwritten on claim mismatch) | **CLOSED** | `SRC-GMISS` / `FRZ-GMISS-EXE` / `SR04-GMISS-001` now report "A1 CONTRACT_PASS; A3 1 EVIDENCE_INVALID", rc 3. Before the fix these showed A1 FAIL. `all_cases_pass` is false whenever the replay is inconsistent. |
| AUD-W0D-03 (never-started worker or GUI) | **CLOSED** | With controller-shaped C2 records, every case replays CONSISTENT and NOT all pass, rc 2: `N-NS-WORKER` (BLOCKED), `N-NS-WORKER-R01` (BLOCKED), `N-NS-GUI` (A3 BLOCKED). Malformed not-started records are rejected: blank reason, no prefix, case variant, exit 0, KILLED status (`N-NS-BLANK/NOPREFIX/CASE/EXIT0/KILLEDSTATUS`). Unit checks agree. The old shape with no record (`SRC-NEVER-STARTED`) is still inconsistent, which is expected because C2 now always writes the record. |
| AUD-W0D-04 (path in failure detail) | **CLOSED** | `SRC-A1FAIL-NOGUI` (worker exit 0, no `result.json`) now replays CONSISTENT, NOT all pass. `detail()` normalises the plain, repr-escaped, POSIX and 8.3 short forms (`unit_record_process.out`). A case-changed path is not normalised; this is informational only, since Windows echoes paths as they were given. |
| AUD-W0D-05 (kill reason not cross-checked) | **CLOSED** | `SRC-K-REASON-LIE(-NOGUI)`, `N-KR-CASE` (letter case differs), `N-KR-STATUS-NOREASON`: EVIDENCE_INVALID or rejected. Matching reasons (`N-KR-MATCH-NOGUI`, `SRC-K-BOTH-NOGUI`) replay CONSISTENT with FAIL "worker timeout". |
| AUD-W0D-06a (RecursionError) | **CLOSED** | `SRC-FILE-DEEP`, `SRC-FILE-DEEPOBJ`: EVIDENCE_INVALID ("unreadable process record file"). Deep nesting in `worker_status.json` or `summary.json` is a clean ValueError (`N-DEEP-*`). |
| AUD-W0D-06b (unreadable status means "not killed") | **Accepted as designed; I agree** | A kill record needs a readable KILLED status with an equal reason. A non-killed record with an unreadable status still fails: `evaluate` requires COMPLETED, `evaluate_gui` the same, and the refusal requires REFUSED. `SRC-STATUS-LIST`, `SRC-STATUS-DUPKILL`, `N-DEEP-STATUS` never pass. |
| AUD-W0D-06c (worker pre-seeds `process.json`) | **CLOSED** | Unit checks against the C2 `record_process` raise ProcessEvidenceError "changed outside the controller" in each of these cases: a worker pre-seeds a record, the GUI worker pre-writes its own exit-0 record, the file is deleted between records, or the file is deeply nested. Semantically equal reformatting is accepted, which is benign. |

## New findings

| ID | Sev | Finding | Reproduction |
|---|---|---|---|
| AUD-W0D-10 | **P3, fix before release (red suite)** | **C2's own test suite fails one test.** `test_xver.SemanticTampering.test_xver03_native_scale_outside_tolerance` asserts the old message `'ATA-008: summary inconsistent with recomputed result'`. Because of the 02 fix, C2 now emits `'ATA-008: claimed result not verified: summary inconsistent …'`. The reviewer behaves correctly (it still rejects), but the suite is red. The test passes on C1 (`xver03_c1.txt`), so this is a regression in the test expectation, not in the controller. | Run `impl_tests_c2_full.bat` (with `ATA_CURRENT_ARCHIVE` = the C2 frozen dry run): 207 tests, **1 failure**, 92 skipped (`impl_tests_c2_full.txt`). Fix: update the assertion and re-run with the archive environment variables set. |
| AUD-W0D-07 | P3 | **Consistency is judged after the reviewer's own annotation.** The mismatch note is written into `actual['detail']` before `consistent = all(a == b …)`. A claim that differs from the recomputation only by carrying exactly that note is therefore reported CONSISTENT. On a passing case this yields STRICT_REPLAY CONSISTENT … **All cases pass** (rc 2, launcher PASS) although the claimed summary does not equal the honest recomputation. All statuses still equal the recomputation, so no failing evidence can pass. This is a self-consistency flaw only. | `N-SELFNOTE-PASS`: rc 2, all pass. `N-SELFNOTE-GMISS`: rc 2, NOT all pass. Fix: record `mismatch = actual != prior` before annotating, and compute `consistent` from those flags. |
| AUD-W0D-08 | P3 (residual of 01) | **Legacy mode still trusts the archive's own labels.** A current archive fully reshaped as 0.3.1 replays as LEGACY_STRICT_REPLAY … **All cases pass**. The reshape is: `adapter` set to 0.3.1, `controller_digest` removed, `controller_tree_sha256` added, every `process.json` deleted. This works even when a worker had exited 1 (`N-031-FORGED-EXIT1`). Rescore similarly gives exit 4 "All cases pass" for a 0.3.0 reshape with no markers. Impact is limited: the result is labelled legacy or diagnostic, the launcher never uses these modes, and forging requires deliberate tampering. | `N-031-FORGED`, `N-031-FORGED-EXIT1`: rc 2, all pass. `N-RES-030-FORGED`: rc 4, all pass. Fix: pin the SHA-256 of the historical archives (QA-ATA.3, QA-ATA.4 dry run, QA-ATA.4 forced termination) that `--legacy` exists to replay. |
| AUD-W0D-09 | P3 | **A not-started record combined with complete worker output is not flagged as contradictory.** A record saying `"not started: …"` beside a complete COMPLETED `raw/` tree is scored FAIL ("worker not started: …") rather than EVIDENCE_INVALID. It is never a pass. 3.2 asks for contradictory combinations to be rejected. | `N-NS-WITH-RESULT` (rejected); `N-NS-WITH-RESULT-CO`: rc 2 CONSISTENT, 1 FAIL. Fix: a not-started record requires `raw/` (or `gui/`) to be absent or empty. |

## Legitimate evidence (real C2 archives and originals; py311, py313 and frozen exe agree)

| Control | Result |
|---|---|
| QA-ATA.3 (0.3.1) `--legacy` | rc 2, LEGACY CONSISTENT, 8 CONTRACT_PASS, 1 REFUSAL_PASS, A3 8 GUI_PASS, 55/55, all pass (py311, py313, exe) |
| QA-ATA.4 dry run (0.3.2) `--legacy` | rc 2, LEGACY CONSISTENT, all pass, 55/55 (py311, py313) |
| QA-ATA.4 forced termination `--legacy` | rc 2, LEGACY CONSISTENT, **3 BLOCKED, 4 CONTRACT_PASS, 1 FAIL, 1 REFUSAL_PASS; A3 4 BLOCKED**, 40/40, NOT all pass (py311, py313, exe) |
| QA-ATA.4 dry run, strict | rejected: wrong adapter, no fallback |
| C2 source archive, strict | rc 2, CONSISTENT, all pass, 55/55 (py311, py313, exe) |
| C2 frozen dry run, strict | rc 2, CONSISTENT, all pass, 55/55 (py311, py313, exe). The kit launcher log says "PILOT OUTCOME: all cases pass …" |
| C2 killed run (sr04, 2 s timeout), strict | rc 2, CONSISTENT, 3 BLOCKED, 4 CONTRACT_PASS, 1 FAIL, 1 REFUSAL_PASS; A3 4 BLOCKED; NOT all pass (py311, exe) |
| AUD-ATA4-01 reproduction | The 0.3.2 reviewer still gives "All cases pass" on worker- or GUI-null mutations. C2 rejects them on the legacy, source, frozen and killed archives. |

## Regression scan of the C2 changes

- `has_records` is a casefolded basename match over file entries. A `PROCESS.JSON` case variant is caught. A *directory* named `process.json` is not counted, but strict mode then reports "missing process record file", so this is not a bypass.
- `detail()` replaces only the case-folder path. No over-replacement was seen: case IDs are fixed-width, so one case path is never a prefix of another.
- Inner GUI failure details are normalised and the outer detail via `detail(e,d)`. The "GUI record present although A1 did not complete" branch still uses `str(e)`. The controller never produces that state, so it is harmless.
- Every aud1 mutation keeps or improves its verdict. None regressed to all-pass. The only new all-pass outcomes are AUD-W0D-07 and AUD-W0D-08 above, plus the benign controls (`SRC-FILE-CASE`, `SRC-EXIT-NEG0`, `SRC-GUI-STRFALSE`, the re-pack control).
