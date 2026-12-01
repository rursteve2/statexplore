# AUD-W0D aud4: final re-audit of the W0 controller candidate C4 (1907845)

- **Candidate:** commit `1907845ce41abd5a4baf9b67b989c063c681bf88`, pinned checkout `E:\sx_w0d_c4`, not modified. Diff reviewed: `fb965be..1907845 -- qa/ata_adapter` — `adapter.py` `process_failure` (the not-started allow-list) and `tests/test_process_records.py`. `review.py`, the launcher and the reference files are unchanged. C4 controller digest `3d8e8bb0…`; the frozen kit in `owner_dry_c4` bundles the same digest.
- **Harness:** `harness4.py`, which loads the aud2, aud3 and new aud4 mutation files (`aud4_mutations.py`, 13 new mutations aimed at the allow-list).
  - **Restamped pass** (`results.json`, 181 runs): earlier archives with the digest re-stamped to C4's.
  - **Real pass** (`results_real.json`, `raw_real/`, 193 runs): fresh C4 archives — source `runs/candg_c4/…214505_cc885940`, frozen kit dry run `owner_dry_c4/…/214731_22135fdd`, killed run `stress_c4/sr04_1/…214848_dfec12bf` — reviewed with Python 3.11, 3.13 and the C4 frozen `ATA_Controller.exe`.
- **R safety:** until `logs\stress_c4.done` existed, only reviewer runs were made. The implementer suite and the end-to-end controller controls (fake workers; no R and no StatExplore) ran only after that file appeared.
- **Rules followed:** no edits to the repository or originals; copies only; regenerated manifests for semantic tests.

## Final verdict: GO

AUD-W0D-11 and AUD-W0D-12 are closed. With every archive environment variable set, the candidate's suite is green: 211 tests OK, 92 skipped. The end-to-end controls are green (7/7), including the real controller's not-started run. In the C4 real pass, every all-pass outcome is a positive control, the re-pack control, the 0.3.2-reviewer reproduction, or a benign control. No mutated current archive was announced as a pass. The new allow-list cannot be used to reach a pass. There are no open findings at P0–P3; one informational residual is listed below.

## Status of the C3 findings

| ID | Status | Evidence |
|---|---|---|
| AUD-W0D-11 (not-started check looked only inside `raw/`/`gui/`) | **CLOSED** | **Worker:** the case folder may now hold only `input.csv`, `process.json`, `worker.log` and `review_error.txt`. Each of these is EVIDENCE_INVALID ("process record says not started, but the case folder holds output (…)"), never BLOCKED-consistent: `raw` as a file (`N4-NSW-RAW-FILE`, `N3-NS-RAW-IS-FILE`), output in a sibling folder (`N4-NSW-OUTPUT-ELSEWHERE`, `N3-NS-OUTPUT-ELSEWHERE`), a stray `gui.log` (`N4-NSW-GUILOG`), a case-variant `Worker.log` (`N4-NSW-CASEVARIANT`), and leftover A1 artifacts (`N3-NS-RAW-EMPTYDIR`). **GUI:** `gui` as a file or as a non-empty folder is EVIDENCE_INVALID (`N4-NSG-GUI-FILE`, `N4-NSG-GUI-NONEMPTY`, `N3-NS-GUI-WITH-OUTPUT`). Results are identical on py311, py313 and the frozen exe. |
| AUD-W0D-12 (stale `test_proc14` assertion) | **CLOSED** | `test_proc14_identity_tampering_no_fallback` passes in the full suite with all archive environment variables (`impl_tests_c4_full.txt`: Ran 211, **OK**, skipped 92). The test asserts the pin message and checks the 0.3.2 digest layer behind the pin in-process. My aud3 in-process check of that layer (`ID-032-LEG-BADDIG`: "pinned controller digest") agrees. |
| AUD-W0D-01..10 | **Remain CLOSED** | All 180 aud3 real-pass mutations were re-run on C4. The rc, all-pass value and A1/A3 counts are identical, except for the three intended AUD-W0D-11 reclassifications from BLOCKED to EVIDENCE_INVALID. All three are still NOT all pass. |

## The two regression questions

1. **Does a genuine not-started run, as the controller writes it, still replay consistently?** Yes.
   - **End to end:** `test_negative_controls.EndToEndControls` ran against the real C4 controller with the pinned source, portable and fixtures (`e2e_c4.txt`): 7/7 OK. `test_w0d03_worker_that_cannot_start` (Popen fails) asserts BLOCKED with "worker not started: OSError…", a process record in every case, and an independent strict replay that is CONSISTENT and NOT all pass with identical details. The other six (crash, timeout, killed after COMPLETED, killed after writing its result, exit 0 without a result, crash after COMPLETED) also replay consistently.
   - **Archive level:** controller-shaped not-started evidence replays CONSISTENT and BLOCKED for a worker case (`N4-NSW-CTRL-SHAPE`), the refusal case (`N4-NSW-CTRL-SHAPE-R01`), without `review_error.txt` (`N4-NSW-NO-REVIEWERR`), and for a GUI not started after an A1 pass (`N4-NSG-CTRL-SHAPE`: `gui.log` and `gui_error.txt` present, no `gui/`).
   - **From the code:** when `process_failure` runs inside `run()`, the case folder holds exactly `input.csv`, `worker.log` and `process.json`. `review_error.txt` is written afterwards, and nothing else is created before Popen; the worker's `--out raw` folder is never created when Popen fails. The GUI's `gui/` folder is likewise never created before its Popen.
2. **Can the allow-list be abused toward a pass?** No.
   - A not-started record always returns a failure string ("… not started: …"), so the case can only be BLOCKED or EVIDENCE_INVALID. The allow-list can only turn BLOCKED into EVIDENCE_INVALID, never the other way.
   - Hiding data in an allowed file while claiming the original CONTRACT_PASS (`N4-NSW-ABUSE-CLAIMPASS`) gives rc 3, INCONSISTENT, recomputed BLOCKED.
   - Claiming GUI_PASS for a GUI that was not started (`N4-NSG-CLAIM-GUIPASS`) gives rc 3, INCONSISTENT.

## Residual (informational, no severity)

- A not-started **GUI** record is still accepted as BLOCKED when GUI-looking output sits in a differently named sibling folder (`N4-NSG-OUTPUT-ELSEWHERE`). A GUI allow-list cannot be as strict as the worker one, because the case folder legitimately holds A1 output. The outcome is never a pass, and the controller never writes that layout. I accept it as is.
- Residuals from earlier rounds still apply. Archives are not authenticated, so evidence can be forged by anyone who regenerates the manifest. The rescore JSON field `all_cases_pass` can be `true`, though its verdict line makes no claim and the exit code is 4. The legacy pin hash is computed before the ZIP is opened, a negligible swap window.

## Legitimate evidence (C4)

| Control | Result |
|---|---|
| QA-ATA.3 (0.3.1, pinned) `--legacy` | rc 2, LEGACY CONSISTENT, all pass, 55/55 (py311, py313, exe) |
| QA-ATA.3 SR04 (0.3.1, pinned) `--legacy` | rc 2, LEGACY CONSISTENT, 2 BLOCKED, 5 CONTRACT_PASS, 1 FAIL, 1 REFUSAL_PASS; A3 5 BLOCKED, NOT all pass (py311, py313, exe) |
| QA-ATA.4 dry run (0.3.2, pinned) `--legacy` | rc 2, LEGACY CONSISTENT, all pass, 55/55 (py311, py313, exe) |
| QA-ATA.4 forced termination (pinned) `--legacy` | rc 2, LEGACY CONSISTENT, **3 BLOCKED, 4 CONTRACT_PASS, 1 FAIL, 1 REFUSAL_PASS; A3 4 BLOCKED**, NOT all pass (py311, py313, exe) |
| C4 source, strict | rc 2, CONSISTENT, all pass, 55/55 (py311, py313, exe) |
| C4 frozen kit dry run, strict | rc 2, CONSISTENT, all pass, 55/55 (py311, py313, exe). The kit launcher log says "PILOT OUTCOME: all cases pass …" |
| C4 killed run (sr04, 2 s timeout), strict | rc 2, CONSISTENT, 3 BLOCKED, 5 CONTRACT_PASS, 1 REFUSAL_PASS; A3 5 BLOCKED; NOT all pass (py311, py313, exe) |
| AUD-ATA4-01 | The 0.3.2 reviewer still reports "All cases pass" for worker- or GUI-null mutations. C4 rejects them on the frozen, source and killed archives in every runtime. |

## History of the audit series

| Round | Candidate | Verdict |
|---|---|---|
| aud1 | C1 `4a91fb6` | GO (AUD-ATA4-01 fixed; 6 P3) |
| aud2 | C2 `fc29f70` | GO-with-fixes (01–06 closed; 07–10 new, 10 = red test) |
| aud3 | C3 `fb965be` | GO-with-fixes (07–10 closed; 11 new, 12 = red test) |
| **aud4** | **C4 `1907845`** | **GO** (11–12 closed; no open findings; suite green) |
