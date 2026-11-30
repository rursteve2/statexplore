# FABLE-W0C-01 — Independent audit of W0 closure candidate b625857 (AUD-ATA3-01 design, W0-D11, W0-D10)

Auditor: Fable (Rev4 R2/R6), directive SX-REV4-W0W1-01 §4.1/§4.2. Date 2026-11-30.
Audited SHA: b6258572198aa62697cf64139b36870ec1ad9617 (read-only worktree E:\sx_w0c_ctl). Baseline: 5f77a74 (E:\sx_w0c_qa3).
Interpreters: Windows CPython 3.11.1 (the kit/.venv interpreter, pyvenv.cfg version = 3.11.1), Windows CPython 3.13.9, WSL CPython 3.14.4/glibc 2.43.
Scratch and raw logs: E:\sx_w0c_work\audits\fable_design\ (logs/*.out|err per run, tamper/*.zip + *.review.json, tamper_log.txt, arith_probe.py, phi0_probe.py, tamper.py).
Scope limits: no R pilots, no app, no real workers (RAM); replay/review and unit-level probes only. Neither worktree was modified (PYTHONDONTWRITEBYTECODE=1).

## A. AUD-ATA3-01 — reproduction and root cause (independent)

A-1 Original failure reproduced with the 5f77a74 reviewer on the pinned QA3 archive (sha256 03f9ddeb…3324a, adapter 0.3.1):
  - py311: exit 2, 55/55 anchors, consistent (logs/A1_qa3rev_py311.out).
  - py313: exit 1, `ValueError: claimed anchor checks inconsistent with raw evidence` (logs/A1_qa3rev_py313.err).
A-2 Root cause verified, not trusted: arith_probe.py, 200 000 random float lists incl. -0.0, subnormals, huge magnitudes, generators, int start 0:
  - py311: `_seqsum` vs built-in `sum()` — 0 bit mismatches on non-empty lists (second probe 300 000 lists, 0); cancellation-heavy lists ([1e16, 1, -1e16, …]) 0 mismatches.
  - py313 and py314: 178 240 / 200 000 cancellation lists differ (Neumaier). The developer's diagnosis is correct and `_seqsum` is bit-identical to CPython ≤3.11 `sum()` for the input class used (start int 0, all floats, -0.0: `0 + -0.0 == 0.0 + -0.0 == 0.0`).
  - Only divergence: empty input (`sum([]) -> 0` int, `_seqsum([]) -> 0.0`). Unreachable here (N ≥ 1, p = 3). Note only.
A-3 Candidate reviewer on the same archive: strict (no flag) rejects with a correct message naming `--legacy`/`--rescore` (exit 1); `--legacy` gives LEGACY_STRICT_REPLAY CONSISTENT, 55/55, all cases pass, exit 2 on py311, py313 and py314-Linux (logs/A2_ctl_legacy_py311|py313.out, tamper/L00). XVER-01 satisfied for the pinned archive on both runtimes.
A-4 Remaining version/platform-dependent arithmetic feeding checks.json/summary: none found in pf034c.py (every reduction is `_seqsum`, products, divisions, abs, `repr`); compare_frozen_anchors uses Decimal strings; contract `_numeric` single IEEE ops. `math.log10` (contract.py:16, :208) is libm-dependent (UCRT vs glibc may differ by 1 ulp): it affects only PASS/FAIL at a tolerance boundary and the per-case `contract_checks.json` (which is NOT compared by the reviewer; only counts enter the summary). Negligible; note only. Float parse/repr are correctly rounded in CPython; dict order is insertion order; `json.dumps(allow_nan=False)`.
A-5 Design choice challenged: exact sequential summation is the right choice over `math.fsum` (fsum would change every historical expected value and is not what 0.3.1 computed) and over a semantic replay allowance (which would need a second tolerance the directive explicitly discourages and would weaken "every record matches"). Exact replay keeps the whole record set, manifest and verdict logic byte-comparable. Accepted.
A-6 Legacy path scope: `--legacy` is restricted to adapter 0.3.1 with identical contract and SUP-1 hashes (review.py:14, :54), rejects 0.3.2 and 0.2.1 archives (tamper S01b, S07), is mutually exclusive with `--rescore` (exit 64), labels output `LEGACY_STRICT_REPLAY` + `legacy_basis`, and the kit launcher never passes it. It cannot relabel historical evidence as current by itself. Scoring differences 0.3.1→0.3.2 other than arithmetic: `_num` type strictness (stricter, can only turn a historical PASS into "claimed result not verified", never the reverse) and process_failure (0.3.1 archives have no process.json; kill detection unchanged). Safe. Caveat in FABLE-W0C-03.

## B. Adversarial reviewer attacks (tamper.py; recomputed RESULT_SHA256SUMS.txt in every case; candidate reviewer, py314-Linux, key cases cross-checked on Windows 3.13/3.11)

| tag | tamper | result |
|---|---|---|
| T01a | ATA-008 native coef[1] ×1.5, manifest only | exit 1, `…inconsistent: ATA-008 score_zero.1 abs_error claimed 6.89e-13, recomputed 1410.49` (XVER-03 detected as invalid result, not just checksum) |
| T01b | same + summary/checks recomputed consistently (NC08) | exit 2 CONSISTENT, ATA-008 FAIL 13/30, `all_cases_pass:false`, 38/55 (truthful; same on Win 3.13) |
| T02 | T01b + anchor_verdict FAIL→PASS, status→CONTRACT_PASS | exit 1 `anchor_verdict claimed 'PASS', recomputed 'FAIL'` |
| T03/T04 | case dirs swapped / input.csv row edited | exit 1 `fixture mismatch ATA-001` |
| T05/T06/T06b/T07 | reference_key renamed / atol / allowed_error / abs_error edited | exit 1, field named by `_first_diff` |
| T08a-d | record removed / duplicated in place / reordered / summary reordered | exit 1 (count, field, field, `case summary inventory mismatch`) |
| T09a-d | native scale → `NaN` literal / string / `true` / `1e999` | exit 1 but reason reported as "55 claimed records, 25 recomputed" (see FABLE-W0C-04) |
| T10 | SR04 killed case ATA-005 claimed CONTRACT_PASS in summary | exit 3, `claimed result not verified: worker timeout` |
| T11 | one manifest digest edited | exit 1 `tampered artifact …` |
| S00 | QA3 0.3.1 archive relabelled adapter "0.3.2", no process.json, strict mode | **exit 2 STRICT_REPLAY CONSISTENT, all pass** (Win 3.11 too) → FABLE-W0C-01 |
| S01 | synthetic 0.3.2 archive with process.json for every case | exit 2, all pass (shape accepted); `--legacy` on it → exit 1 (scope ok) |
| S02 | ATA-002 process.json worker exit_code 3, summary/checks as the controller writes them | exit 2 CONSISTENT, ATA-002 FAIL `worker exit 3`, not all pass (truthful) |
| S03 | S02, then cases/ATA-002/process.json **deleted**, PASS claims restored | **exit 2 STRICT_REPLAY CONSISTENT, all_cases_pass TRUE, 55/55** (also Win 3.13: logs/B_S03_win313.out) → FABLE-W0C-01 |
| S04 | exit_code 3 rewritten to 0 | exit 2, all pass — inherent (no oracle for a controller observation), see note N-2 |
| S04b | exit 3 kept, PASS claims kept | exit 1 (checks count mismatch) |
| S05b/c/d | killed status + process record killed:false / consistent / malformed keys | disagreement and malformation detected per case (`process record and status file disagree about the kill`, `malformed process record`), exit 3 |
| S06 | SR04: kill evidence in worker_status.json erased, claims recomputed | exit 3 only because the archive is a --gui run and ATA-005 has no gui/ (GUI BLOCKED detail differs). Without --gui this erasure would pass: inherent, N-2 |
| L03 | untouched sr04_post_d10 `--legacy` (py313 Win, py314 Linux) | exit 2 CONSISTENT, 2 BLOCKED/1 FAIL `worker timeout`, 5 GUI BLOCKED `GUI worker timeout`, 43/43 — W0-D11 fixed (5f77a74 reviewer on the same archive: `claimed result not verified` ×5, `worker incomplete`, Errno temp paths; logs/A3_sr04_qa3rev_py311.out) |

## Findings

### FABLE-W0C-01 — P2 — process.json is optional in STRICT_REPLAY: a crashed (nonzero-exit) worker's case can be laundered into PASS; adapter label unverifiable
Requirement: §4.1 "never let a claimed … verdict decide the result", XVER-07 "never turn failed … evidence into a pass"; §4.2 "no committed result from a killed worker".
Location: b625857 qa/ata_adapter/controller/adapter.py:61-70 `process_failure` (`rec=load(d/PROCESS_FILE).get(kind) if (d/PROCESS_FILE).is_file() else None` → absence treated as "ended normally"); review.py:52-56 (adapter version checked only as a string in run_manifest.json).
Reproduction: tamper S03 (E:\sx_w0c_work\audits\fable_design\tamper\S03.zip): 0.3.2 archive whose ATA-002 worker exited 3 (controller would write FAIL `worker exit 3`); delete cases/ATA-002/process.json, restore the PASS summary/checks records, recompute manifest. `review.py S03.zip fixtures --worker-sha … --worker-tree-sha …` → exit 2, `STRICT_REPLAY CONSISTENT … All cases pass`, all_cases_pass true (py314 Linux and py313 Windows). Also S00: the 0.3.1 QA3 archive with `"adapter": "0.3.2"` and no process.json at all is accepted as a current STRICT_REPLAY (relabels historical evidence as current).
Expected: for an archive claiming the current adapter, every case must carry a controller process record (the 0.3.2 controller always writes one, adapter.py:287, :297), so its absence is tampering/corruption → reject or `BLOCKED: missing process record`. Observed: silent acceptance.
Dependencies: review.py strict path; launcher exit 2 would be reported to the owner; XVER-07 permanent test.
Fix: (a) in `process_failure`, take the archive adapter (or a `current=True` flag from review/run) and `require(rec is not None, 'missing process record')` when the archive is ≥0.3.2; in review.audit, before the case loop, `require` that every planned case has `process.json` with a `worker` key, and a `gui` key for every non-refusal case whose claimed summary carries `gui` (the controller launches the GUI worker only after A1 evaluated). (b) Record the controller identity in a verifiable way: `controller_tree_sha256` is useless for the frozen kit (first component `e3b0c442…` = SHA-256 of nothing, because the exe has no controller/*.py; see QA3 run_manifest), so build_kit should embed the reviewed source digest as a constant and the reviewer should pin LEGACY['0.3.1'] and the current version to known digests. (c) Add XVER-07b permanent test: S03 scenario must not pass.

### FABLE-W0C-02 — P2 — No permanent acceptance tests for ATA-ARITH-1, legacy mode or W0-D11 at b625857
Requirement: §4.1 "Acceptance controls (permanent tests)" XVER-01…07 + Fable adversarial expansion; §4.3 every corrective defect requalified.
Location: qa/ata_adapter/tests/ at b625857 — grep for `legacy|seqsum|XVER|process_failure|record_process|process.json|kill_tree` finds only the pre-existing `LegacyRescore` (0.2.1 rescore, line 818-831). `test_string_or_bool_typed_native_values_refused` (line 572) predates the change. No test asserts: `_seqsum` ≡ 3.11 sum; `--legacy` accepts the pinned QA3 archive on the running interpreter; `--legacy` rejects 0.3.2/0.2.1; strict rejects 0.3.1; process record disagreement/malformation; review of a killed-worker archive is CONSISTENT (the W0-D11 regression); exit codes 2/3/1/64 of `review.cli`.
Fix: add the tests (they can reuse ATA_EVIDENCE_ZIP / a new ATA_QA3_ARCHIVE env var for the pinned archive; the `_seqsum`, cli and process_failure tests need no evidence and must not be skipped). Include the table in §B as fixtures (tamper.py can be adapted). W0 closure must run them on the final controller, not an intermediate patch.

### FABLE-W0C-03 — P3 — Legacy equivalence claim is empirical for the pinned fixture, not algebraic as documented
Requirement: §4.1 "document a supported legacy replay path"; honesty of `legacy_basis`.
Location: pf034c.py:21-26 docstring ("remaining operations are single correctly rounded IEEE operations"), review.py:14 `LEGACY` text "(same arithmetic)".
Evidence: 0.3.1 computed `(y - fit) ** 2` = libm `pow(x, 2.0)`; 0.3.2 computes `v * v`. On Windows UCRT (3.11 and 3.13 alike) `x**2 != x*x` for 1304 of 10^6 random normal-range doubles; on glibc 568/10^6. For the real ATA-008 residuals (N=1440, pinned fixture) exactly one residual differs by 1 ulp (1.298888227081136**2 → …767 vs …764), but the sequential sum absorbs it: phi0 old-expression == new-expression == `11.95413584854234` on 3.11 (phi0_probe.py, both archives). Because the dataset is the pinned fixture and phi0 depends only on the data, this holds for every 0.3.1 archive of this contract — so the legacy path is sound, but by verification, not by the stated reasoning.
Fix: correct the docstring/`legacy_basis` ("verified bit-identical for the pinned ATA-008 fixture: pow-vs-multiply checked"), and pin `initialized_scale.1 expected == '11.95413584854234'` for the fixture in a permanent test on the kit interpreter.

### FABLE-W0C-04 — P3 — Rejection masks the semantic reason when a case evaluation raises
Requirement: XVER-04/05 "reject for the intended semantic reason".
Location: review.py:77 (`require(load(p/'checks.json')==allchecks …)` fires before the per-case results are printed).
Reproduction: T09a-d (NaN literal / string / bool / 1e999 for native scale): exit 1 with "55 claimed records, 25 recomputed"; the real causes (`nonstandard JSON NaN`, `PF034C: native scale is not a JSON number (str)`) were computed into `results[…].detail` but never shown.
Fix: when the checks comparison fails, append the non-passing case details (or print the structured results) to the rejection message, keeping exit 1.

### FABLE-W0C-05 — P3 — `KilledWorkerStatus` is defined after the `if __name__ == '__main__': unittest.main()` guard
Location: tests/test_negative_controls.py:722-726. Running the module as a script collects 82 tests, `-m unittest` 89 (the 3 KilledWorkerStatus tests silently absent). all.bat uses `-m unittest discover`, so the ledger's "124/124" is plausible, but the layout is fragile and the register cites these tests as D10 evidence.
Fix: move the class (and the `LegacyRescore` class, line 822) above the guard.

### FABLE-W0C-06 — P3 — D10 test coverage does not exercise the real SR04 race path or the replay of its evidence
Location: tests/test_negative_controls.py:706-716 `test_nc11_killed_after_reporting_completed` (E2E, skipped unless ATA_* env vars on Windows). The fake worker writes only worker_status.json COMPLETED then hangs → BLOCKED path. The real SR04 race (sr04_post_d10 ATA-005) is COMPLETED + full result.json present → FAIL `worker timeout`. Neither path asserts process.json content, nor that `review.audit` of the produced archive is CONSISTENT (the W0-D11 defect was exactly that gap).
Fix: fake-worker variant that copies a minimal result.json before hanging; assert `cases/<c>/process.json == {'worker': {'exit_code': None, 'killed': True, 'reason': 'timeout after N s'}}`, summary FAIL/BLOCKED `worker timeout`, no checks records for the case, and `review.audit(archive)` → consistent True, all_cases_pass False.

### FABLE-W0C-07 — P3 — Exit semantics: DIAGNOSTIC_RESCORE exits 2 like a strict consistent replay; W0-D11 unregistered
Location: review.py:102 (`return 2 if consistent is not False else 3`; rescore → consistent None → 2). Launcher (Run_ATA_Pilot.ps1:116) maps 2→2, 3→3, other (incl. 64 usage)→1; README_KIT/.cmd text matches ("2 never an acceptance verdict"); the REVIEW verdict line is echoed and saved to *.review.txt. Truthful for the launcher (it never passes --rescore/--legacy), consistent with review.cli. Residual: an operator calling the exe with `--rescore` cannot distinguish a diagnostic from a strict consistent replay by exit code; ps1 header still says "ATA v0.3.0". docs/w0/ledger/DEFECT_REGISTER.csv at b625857 has no W0-D11 row (0 hits) although the commit fixes it; D10 row still says "not re-reviewed".
Fix: return a distinct code (e.g. 4) for DIAGNOSTIC_RESCORE and map it to 1 in the launcher; register W0-D11 (P3 evidence-labelling defect, found by SR04 replay) with this audit as its review; update D10 row with this audit ID.

### Notes (no action required beyond documentation)
N-1 `kill_tree` (adapter.py:71-77): taskkill /F /T, bounded 60 s wait, then `p.kill()`+wait. On non-Windows only the direct child is killed (R grandchild survives) — owner is Windows; document. If the worker exits between the timeout and taskkill, it is still recorded killed with exit_code None (conservative, never a pass). taskkill's output/rc is discarded (capture_output) — log it to cases/<c>/kill.log for SR04 evidence.
N-2 Process outcome (exit code, kill) is a controller observation with no independent oracle; consistent rewriting of process.json + status files (S04) is undetectable by replay. State this in the reviewer scope text. Not a defect of the change.
N-3 Old review.py `__main__` always exited 2 regardless of consistency (5f77a74:56); the new `cli()` fixes this and ata_controller.py now shares it (launcher/ata_controller.py:118).
N-4 BLOCKED details for missing files leak the reviewer's temp path (`[Errno 2] … E:\sx_tmp\tmp…`), making such a record never equal to the run's record; harmless but noisy.

## C. W0-D10 audit of the fixed controller (static; real workers not runnable here)
Verified in code at b625857: timeout → `kill_tree` → `mark_killed` overwrites COMPLETED with KILLED_BY_CONTROLLER keeping `worker_reported` (adapter.py:38-45, tests KilledWorkerStatus ×3 pass under py314) → `record_process` → `process_failure` raises `worker timeout` before `evaluate()` is ever called (adapter.py:287-289), so no anchor/contract record from a killed worker reaches checks.json/summary; summary FAIL (result.json present) or BLOCKED; GUI path identical (`GUI worker timeout`, A1 result of that case legitimately stays CONTRACT_PASS). `evaluate`/`evaluate_gui`/`evaluate_refusal` all start with `process_failure` (adapter.py:138, :154, :191), so the reviewer derives the same detail (verified on the real killed-worker archive sr04_post_d10: CONSISTENT on py313 Windows and py314 Linux). Clean recovery: loop continues; log handles closed by `with`. Residual gaps: FABLE-W0C-01 (missing record accepted), -06 (test depth), N-1.

Real-worker evidence required to close D10 (developer, frozen kit built from the corrected SHA, QA exe 350609a0…, real display, retain failed attempts):
1. SR04 cycle with a short limit (2-20 s): evidence zip + launcher log + *.review.txt. For every timed-out case: `raw/worker_status.json` (or `gui/gui_status.json`) status KILLED_BY_CONTROLLER with `worker_reported` captured; `cases/<c>/process.json` `{exit_code: null, killed: true, reason: 'timeout after N s'}`; summary FAIL/BLOCKED with detail `worker timeout`/`GUI worker timeout`; zero checks.json records for a killed A1 case.
2. At least one occurrence of the race itself (worker_reported == {"status":"COMPLETED"} with result.json present → FAIL path), forced if it does not occur (limit just above the R fit time, repeated cycles).
3. At least one killed GUI (A3) worker with gui_status KILLED and a `gui` process record.
4. Process-tree cleanup: tasklist samples (stress_w0.py) showing StatExplore.exe/Rscript.exe/children gone ≤10 s after each kill; 0 orphans 10 s after the cycle; taskkill return codes.
5. Replay of that archive with the frozen kit controller (`ATA_Controller.exe review`) and with source reviewers on Python 3.11 and 3.13: exit 2 CONSISTENT (not 3), `all_cases_pass:false`, killed-case details identical in summary and review.
6. SR08 recovery cycle immediately after: normal limit, all cases pass, observations identical to a baseline cycle, 0 orphans.
7. Fake-worker E2E suite (test_nc11_crash/timeout/killed_after_reporting_completed plus the FABLE-W0C-06 variant) executed with ATA_* env vars on the final controller; verbose log retained.
8. XVER-02: fresh real evidence from the 0.3.2 controller, strict-reviewed on 3.11, 3.13 and the frozen controller with identical roster, statuses and numerical verdicts.

## D. Exit semantics and launcher
review.cli: 2 = completed and claims match (or diagnostic completed), 3 = claims differ, 1 = rejected, 64 = usage; verdict line always printed. Run_ATA_Pilot.ps1:107 requires controller exit 2 + "Returned evidence:" line; :116 forwards 2/3, else 1. Consistent and truthful as documented; see FABLE-W0C-07 for the rescore ambiguity and stale header.

## Verdict on the DESIGN: GO-with-fixes
The arithmetic root cause is correctly identified and the fix (`_seqsum`, `x*x`, `_num`) is correct and version-independent; legacy/strict/rescore separation is sound and correctly labelled; W0-D11 is fixed for the real killed-worker archive; semantic tampering of observations, claims, identities, tolerances, errors and record sets is rejected with the right reasons. Before W0 closure: fix FABLE-W0C-01 (mandatory process record for current archives, controller identity pin) and FABLE-W0C-02 (permanent XVER/D11 tests incl. the S03 scenario); apply -03…-07 (small). D10 stays HOLD until the real-worker evidence list in §C is delivered and re-audited; the code path is correct by inspection and by replay of the existing SR04 evidence.
