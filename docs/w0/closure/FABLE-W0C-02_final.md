# FABLE-W0C-02 — Final exact-candidate audit (Rev4 R9) of W0 closure candidate 18656d4 + kit 63638e5e

Auditor: Fable (independent), directive SX-REV4-W0W1-01 §4.1/§4.2/§7 Delivery 1. Date 2026-11-30.
Candidate: `18656d492da53afc2371732186178badd2abfd1e` (worktree E:\sx_w0c_ctl, HEAD confirmed, `status --porcelain` empty). Predecessors audited: b625857 (FABLE-W0C-01), 5f77a74 (QA3 kit).
Kit: `StatExplore-1.4.0-alpha.2-QA-ATA4-Pilot-Kit.zip` SHA-256 `63638e5e4a43b6a989c243c3d5a267c5f059c2e52b19a58e19ca07ac5c72fee8` (recomputed). QA exe `350609a0…afdcb`, QA tree manifest `48ff6601…` (unchanged, reused).
Runtimes used: Windows CPython 3.11.1 (MSC v.1934), 3.13.9 (MSC v.1944), frozen `ATA_Controller.exe` from the fresh-extracted kit, WSL CPython 3.14 (glibc). Scratch: E:\sx_w0c_work\audits\fable_final\ (replay/*.out, exits.txt, tamper/*.zip + *.review.txt, tamper2.py, tamper3.py, tamper_log.txt). No worktree or checkout was modified (PYTHONDONTWRITEBYTECODE=1, TEMP E:\sx_tmp). No R pilots or app launches (RAM); replay/review/probe only.

## A. Identity and provenance (independently recomputed)
- Build inputs: `git diff cd0fbfe 18656d4 --stat -- src r packaging pyproject.toml run.bat` is empty (my run, main repo object store). Ancestry log provenance_ancestry.txt consistent. `sx_provenance` FAIL `source.commit_equals_build` (5f77a74 vs cd0fbfe) is labelled and explained; accepted.
- Controller digest: `f94e7f115500122ca5e46cac82d2a48d3bfea4f38fc8ba0118ed6e72cdbe8ace` recomputed (a) from the worktree files and (b) from the git blobs of 18656d4 (31 files, CRLF→LF) = bundled `controller_digest.txt` in kitbuild/dist, in the kit zip and in the fresh-extracted kit = `run_manifest.controller_digest` of every 18656d4 archive (owner dry run, sr04_1, sr02_1..3, sr08_1, candg_c2). Real, not the digest of nothing (FABLE-W0C-01 (b) closed).
- Kit zip: 128 entries, KIT_SHA256SUMS.txt covers all 127 others, 0 mismatches, 0 unlisted. `adapter_source/` (55 files) byte-identical to the worktree; not shipped: Run_Source_Pilot.cmd, Select_Source_Pilot.ps1, stress/stress_w0.py. README.txt == launcher/README_KIT.txt; Run_ATA_Pilot.ps1 identical. QA_EXE_SHA256.txt = 350609a0…, sha(QA_BUILD_SHA256SUMS.txt) = 48ff6601…. Private-data scan over every entry incl. the frozen bundle (`C:\Users`, `<host>`, `E:\sx_`, `.sxp`, `rursteve`, case-insensitive): 0 hits. README/ps1 text truthful: "replaces only the controller", "QA-ATA3 portable unchanged, do not download again", exit 2 ≠ pass, REVIEW line decides.

## B. Verification of FABLE-W0C-01..07 at 18656d4 (own reproduction)
| ID | Disposition | Evidence |
|---|---|---|
| 01 process record optional / digest of nothing | FIXED, verified | S00b (QA3 0.3.1 archive relabelled 0.3.2 with the correct public digest, no process.json): exit 1 `…(cases whose evidence did not verify: ATA-001: missing process record; …)`. S03b (0.3.2 archive, worker exit 3, process.json deleted, PASS claims restored): exit 1, 52 vs 55 records, `ATA-002: missing process record`. N1b (gui key removed): exit 3. N2 (`killed:"false"`): exit 1 `malformed process record`. N3c (digest key removed): exit 1 `other controller code (controller digest None…)`. test_xver05_controller_digest / process_record_tampering / xver01_relabelled run (not skipped). Residual: inherent label limit, see -12. |
| 02 no permanent tests | FIXED, verified | tests/test_xver.py (24 tests, XVER-00..07) + NC11 variants; suite_final1.txt: `Ran 155 tests … OK`, 0 skipped, on the kit interpreter 3.11.1 with ATA_XVER_PYTHONS = 3.11.1;3.13.9 and ATA_FROZEN_CONTROLLER = fresh-extracted exe; archives = owner dry run (ATA_CURRENT_ARCHIVE), f1 sr04_1 (ATA_CURRENT_KILLED), pinned QA3, QA3 SR04. Weak spots: -09. |
| 03 legacy equivalence wording | FIXED, verified | review.py:14-18 and LEGACY text now say "verified on the pinned archives", pow-vs-multiply explained; test_xver01_pinned_initialised_scale pins `11.95413584854234`. |
| 04 masked rejection reason | FIXED, verified | S00b/S03b/N1b/N2 messages name the case and the cause (review.py:85 `case_errors`). |
| 05 classes after `__main__` guard | FIXED, verified | guard now last line; discover collected KilledWorkerStatus ×3 and LegacyRescore (suite log). |
| 06 NC11 depth | FIXED, verified | `run_with_fake_worker` now asserts FAIL iff result.json present, `review.audit` STRICT_REPLAY consistent, details equal, process.json per case; new `test_nc11_killed_after_writing_its_result` (FAIL path) and `test_nc11_crash_after_reporting_completed` (`worker exit 5`); all executed on Windows (log). |
| 07 rescore exit / header / D11 unregistered | FIXED (code), verified; ledger part uncommitted | `--rescore` exit 4 on py313 and on the frozen exe (QA3_rescore_*.out); strict on QA3 exit 1 with `use --legacy`; `--legacy` on a 0.3.2 archive exit 1; ps1 header v0.3.2, maps 4→1. W0-D11 and AUD-ATA3-01 rows exist only as uncommitted edits in the main checkout → FABLE-W0C-08. |

## C. W0-D10 closure — §C list of FABLE-W0C-01 against the real evidence (frozen kit controller, QA exe, real display, 2 s limit; stress/f1/sr04_1, archive `ATA_Pilot_20261130_151413_ac407210.zip`, adapter 0.3.2, digest f94e7f11…, gui true, timeout 2)
1. Killed A1 workers ATA-003/005/006/007: `raw/worker_status.json` = `KILLED_BY_CONTROLLER, reason 'timeout after 2 s'`; `process.json.worker` = `{exit_code: null, killed: true, reason: 'timeout after 2 s'}`; summary BLOCKED (no result.json) ×3 / FAIL ×1, detail `worker timeout`; checks.json carries records for ATA-001/002/004/008 only (40), none for any killed case. **Met.**
2. Race: ATA-007 `worker_reported = {"status":"COMPLETED"}`, raw/result.json present, case FAIL `worker timeout`, 0 anchor records, no GUI launched. **Met (real occurrence, not forced).**
3. Killed GUI workers ATA-001/002/004/008: `gui/gui_status.json` KILLED_BY_CONTROLLER, `process.json.gui` killed record, A1 stays CONTRACT_PASS, A3 BLOCKED `GUI worker timeout`, gui_result absent. **Met.**
4. Cleanup: samples.csv (1.6 s cadence) new StatExplore.exe/Rscript.exe count ≤2 during the run, 0 at the end; `orphans_after_10s: 0`; sr02 ×3 and sr08 also 0. taskkill return codes not recorded (accepted by the caller). Gap: the sampler watches only StatExplore.exe and Rscript.exe; Rterm.exe (the process Rscript.exe starts on Windows; present in the portable R/bin/x64) and R.exe are not sampled → **Met for the sampled images; evidence incomplete for Rterm.exe (FABLE-W0C-10, record-only fix, not a re-open).**
5. Replay of that archive by me on 3.11.1, 3.13.9, frozen exe, 3.14-Linux: all exit 2 STRICT_REPLAY CONSISTENT, `all_cases_pass:false`, 40/40 anchors, full JSON identical across the four runtimes; killed-case details identical to the run's summary (no `claimed result not verified`). **Met.**
6. SR08 after SR04 on the same frozen controller: rc 2, statuses and every observation identical to sr02 cycle 1, 0 orphans, elapsed ratio 1.0; sr02 ×3 identical, ratio 1.004. **Met.**
7. Fake-worker E2E incl. the -06 variants executed (not skipped) on the final controller source with strict-replay assertions; verbose log suite_final1.txt. **Met.**
8. XVER-02 fresh evidence: owner dry run (fresh extraction, launcher path, exit 2, launcher log + .review.txt + zip retained) replayed by me on 4 runtimes: identical JSON, 55/55, 8 CONTRACT_PASS + 1 REFUSAL_PASS, A3 8 GUI_PASS. **Met.**
Tampers on the SR04 archive: N4 (kill erased in status + process record, claims recomputed) → exit 3 (GUI record missing, cannot pass without a real GUI run); N5b (killed-GUI evidence and gui key removed, summary without gui) → exit 3; N6 (killed case claimed CONTRACT_PASS) → exit 3; N7 (`gui:false` to hide killed GUI) → exit 3; N9 (race case ATA-007 claimed PASS with recomputed checks) → exit 3. No path from a killed worker to a pass was found.
**W0-D10: CLOSED (independently verified) with one recorded evidence limitation (item 4, Rterm.exe). W0-D11: CLOSED (fixed b625857, verified on the real SR04 archive on 4 runtimes; registration pending commit, -08).**

## D. New findings (continue from 08)
### FABLE-W0C-08 — P2 — Closure records are not in the candidate commit; kit not registered; stop report pre-cites this audit
Requirement: §4.4.1 "candidate-specific reconciled records", §7 Delivery 1 "updated scorecard, gate ledger, defect register, stress register, findings, stop report … with exact candidate identity", §8 ledgers.
Location: main checkout `qa/w0-closure` at 18656d4, `git status`: M README.md, DEFECT_REGISTER.csv, QA_ROUND_LEDGER.csv, REVIEW_FINDINGS.csv, STRESS_RUN_REGISTER.csv, RELEASE_GATES.md, DECISION_LOG.md, DEVELOPMENT_STATE.md, CONTEXT_HANDOFF.md, IMPLEMENTATION_TASKS.csv; R W0_REPORT.md→W0_REPORT_qa.ata.3.md; ?? W0_REPORT.md, RELEASE_NOTES_v1.4.0-alpha.2-qa.ata.4.md, RELEASE_CONFIDENCE_SCORECARD_qa.ata.4.md, STOP_REPORT_qa.ata.4.md, docs/w0/closure/.
Observed: `git show 18656d4:docs/w0/ledger/*` has 0 hits for AUD-ATA3-01, W0-D11, 0.3.2, qa.ata.4; the last docs commit is ae3db11. `RELEASE_ARTIFACTS.csv` is unmodified: no row for kit 63638e5e / controller digest f94e7f11 / tag qa.ata.4. STOP_REPORT_qa.ata.4.md:12 states "final audit FABLE-W0C-02 (closure/FABLE_AUDITS.md)" and :16 READY_FOR_EXTERNAL_REVIEW before this audit existed; closure/FABLE_AUDITS.md does not exist. Expected: a committed, tagged, docs-only closure commit whose code/kit identity is provably 18656d4.
Fix: commit the records as one docs-only commit on qa/w0-closure (tag `v1.4.0-alpha.2-qa.ata.4`); prove `git diff 18656d4 <docs-commit> -- qa src r packaging pyproject.toml run.bat` empty and record it; add the RELEASE_ARTIFACTS row (kit zip, sha, controller digest, QA3 portable reused); make W0_REPORT §5 / STOP_REPORT cite this report's actual verdict and open items; copy this report to closure/FABLE_AUDITS.md unchanged.

### FABLE-W0C-09 — P3 — XVER-06 test is partly tautological; one test exercises no production code
Location: tests/test_xver.py:126-148 and :151-156.
Observed: the boundary case's expected verdict is `want[0] = abs(c[0][0]-e) <= at+rt*abs(e)` evaluated in the test process — the same expression as `contract._numeric`; it is not predetermined (docstring "predetermined verdicts") and the comment "PASS when err <= allowed" is wrong: edge = 11.954160756814034, err = 2.4908271697654527e-05 > allowed 2.490827169708467e-05 → the verdict is FAIL on every runtime. `test_pf034c_records_fail_for_nonfinite_or_outside` computes `v` locally and asserts it against itself; no pf034c call.
Expected: literal expected verdicts; every test calls the code under test. Fix: `want[0] = False` with the two values in the comment; replace the second test by a call to `pf034c.evaluate` (or `contract._numeric`) with NaN/Inf/outside inputs, or delete it. Note: editing tests changes `adapter_source/` in the kit → rebuild and re-hash the kit (controller digest unchanged) or defer to the next kit; both acceptable if recorded.

### FABLE-W0C-10 — P3 — Orphan evidence does not watch Rterm.exe / R.exe
Location: qa/ata_adapter/stress/stress_w0.py:10 `IMAGES = ('StatExplore.exe', 'Rscript.exe')`.
Observed: on Windows Rscript.exe runs Rterm.exe (both in the portable R/bin/x64); an orphaned Rterm.exe after `taskkill /F /T` would not be counted, and taskkill rc is not logged. Expected: §4.2 "process-tree cleanup" evidence covers the whole tree. Fix: `IMAGES += ('Rterm.exe', 'R.exe')`, log taskkill output to cases/<c>/kill.log; one SR04 cycle for the record (does not re-open D10).

### FABLE-W0C-11 — P3 — Unlabelled failed attempt of the impacted application tests
Location: E:\sx_w0c_work\logs\app_w0_main.txt (15:27): `27 passed, 24 errors`, every error `REngineError: R worker exited unexpectedly` at setup (startup `ready` not received; "Discarding stale R response startup"); E:\sx_w0c_work\logs\app_w0.txt (15:28): `51 passed`. app.bat and app_main.bat differ only in basetemp.
Observed: no record (W0_REPORT, QA_ROUND_LEDGER W0C-R0005 "51/51", release notes) mentions the failed attempt or its cause; it ran concurrently with the frozen stress cycles (stressf.bat 15:14-15:22) on a RAM-limited host, which is the likely cause but unproven. Expected: §4.4.3/§8 "preserve failed attempts … no unexplained flake". Fix: register the attempt with the R stderr tail and cause (or rerun the 51 tests in isolation twice).

### FABLE-W0C-12 — P3 (inherent; documentation) — `controller_digest` and process records are labels, not attestations
Reproduction: S00c (tamper/S00c.zip): the 0.3.1 QA3 archive relabelled `adapter 0.3.2` with the public digest f94e7f11… **and** a fabricated `process.json` (`exit_code 0, killed false`, plus `gui`) in every case → exit 2 STRICT_REPLAY CONSISTENT, all cases pass; S04 (worker exit 3 rewritten to 0 consistently) likewise. Both are N-2 of FABLE-W0C-01: the raw evidence is a genuine passing run and the reviewer has no oracle for provenance or process outcome. Not a defect of 18656d4 and not a false pass of invalid evidence, but the report must not describe the digest as proof of origin.
Fix: say in review `scope` text, README_KIT and W0_REPORT §7 that archive provenance rests on the owner's channel + launcher transcript (which the launcher writes next to the zip) and that the digest/process record detect inconsistency, not forgery. Optional hardening later: controller writes a per-run nonce into run_manifest and the launcher log.

### Notes (no action beyond documentation)
N-5 launcher/build_kit.py:7 docstring still names `…QA-ATA3-Pilot-Kit`. N-6 The returned launcher_*.log is a PowerShell transcript carrying the owner's Windows user and machine name (`<host>\<user>` in the dry run); tell the owner in README what the log contains (not in the kit; not a kit defect). N-7 Non-semantic manifest fields (`timeout_seconds`, N8) are not checked; acceptable. N-8 Frozen-exe self-review (kit path) trivially passes the digest check; the independent check is the developer's source replay (done, §C.5/8). N-9 With `--gui`, a killed A1 worker legitimately has no `gui` process record; the reviewer only requires it when A1 evaluated, mirroring run() — consistent (SR04 replay).

## E. Cross-version replay (Task 3) — summary
| archive | 3.11.1 | 3.13.9 | frozen exe | 3.14 Linux | identical JSON |
|---|---|---|---|---|---|
| owner dry run `…60f937ae.zip` | 2, consistent, 55/55, all pass | same | same | same | yes (full output) |
| f1 SR04 `…ac407210.zip` | 2, consistent, 40/40, NOT all pass (3 BLOCKED, 1 FAIL, 4 A3 BLOCKED, details `worker timeout`/`GUI worker timeout`) | same | same | same | yes |
| QA3 0.3.1 strict (exe) | — | — | 1 `use --legacy` | — | — |
| QA3 `--legacy` (exe) / `--rescore` (py313, exe) | — | 4 | 2 / 4 | — | — |

## F. Disposition table
| Item | Status |
|---|---|
| FABLE-W0C-01..06 | FIXED and independently verified at 18656d4 |
| FABLE-W0C-07 | code FIXED/verified; ledger registration uncommitted (→ -08) |
| W0-D10 | CLOSED, independently verified with real workers (race, killed GUI, replay on 4 runtimes, recovery); limitation: Rterm.exe not in the orphan sampler (-10) |
| W0-D11 | CLOSED (fixed b625857; verified on real SR04 archives on 4 runtimes) |
| AUD-ATA3-01 | CLOSED for the code: XVER-01..07 met with real evidence on 3.11/3.13/frozen (+3.14 by me) |
| FABLE-W0C-08 | OPEN P2 — blocks READY_FOR_EXTERNAL_REVIEW until the docs-only commit exists |
| FABLE-W0C-09/10/11/12 | OPEN P3 — fix or record before the external package; none requires a controller change |

## G. Verdict for 18656d4 + kit 63638e5e: **GO-with-fixes**
The controller code, the frozen kit, its identity (digest f94e7f11… verified from git blobs), the reuse of QA exe 350609a0…, the kit text and the real-worker evidence are sound; every earlier finding is fixed and re-verified by my own tampers and replays, and D10/D11 are closed. The candidate is not yet READY_FOR_EXTERNAL_REVIEW as a *package*: the reconciled records exist only uncommitted and the kit is unregistered (-08); the test-wording (-09), orphan-sampler (-10), failed-attempt labelling (-11) and provenance-limit wording (-12) are small and need no controller rebuild (a test edit does change `adapter_source/` and therefore the kit hash if the kit is rebuilt — record whichever is chosen). After -08 is committed as docs-only with the empty code diff proven, and -09..-12 are applied or recorded as open P3 with owner-visible wording, the package may be marked READY_FOR_EXTERNAL_REVIEW. Not an acceptance verdict; R10/R11 remain pending.
