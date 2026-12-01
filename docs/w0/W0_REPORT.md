# W0 closure — consolidated developer submission (qa.ata.5, directive SX-REV4-W0W1-02 rev 1.1)

**Scope.** Track 1 of the owner's directive SX-REV4-W0W1-02 (2026-11-30): correct the outstanding controller finding
AUD-ATA4-01, re-audit every correction independently, and complete the qualification records for one consolidated
candidate. Track 2 (W1, Alpha.3 A+B) is provisional and isolated; its snapshot is in section 8.

- This is not a release acceptance certificate and not adapter acceptance. **W0 is not accepted.** ATA-G5 needs the
  external independent review and ATA-G6 the owner's explicit acceptance; both are **PENDING**.
- Earlier reports are kept unchanged: [W0_REPORT_qa.ata.4.md](W0_REPORT_qa.ata.4.md),
  [W0_REPORT_qa.ata.3.md](W0_REPORT_qa.ata.3.md), [W0_REPORT_qa.ata.2.md](W0_REPORT_qa.ata.2.md).
- Standing policies DP-01..DP-04 are recorded with their precedence in
  [ledger/STANDING_POLICIES.md](ledger/STANDING_POLICIES.md).

**Internal verdict: GO for external review of the W0 controller candidate (internally qualified).** Every known
controller finding is closed after four independent audit rounds; no P0–P2 and no non-cosmetic P3 is open in the W0
controller / kit. This is not an acceptance verdict.

**Owner decision needed before W0 acceptance (section 9):** W1 work found three **inherited application defects of the
accepted alpha.2 baseline** (P2; W0-D12..D14), independently reproduced on the W0 line. They are in the reused QA
application, not in the controller, and none is reached by a W0 pilot case. Rev4 requires zero unresolved P0–P2 at
acceptance, so each needs a disposition: a corrective QA application build on the W0 line, or a recorded transfer to
Alpha.3 (developer recommendation: transfer to Alpha.3).

| Item | Value |
|---|---|
| Accepted baseline | v1.4.0-alpha.2 `1e6b38869cb3e84fd0d46c7458a770402efb8c8c` (unchanged) |
| Candidate (kit source) | `1907845ce41abd5a4baf9b67b989c063c681bf88` on `qa/w0-closure` |
| Tag `v1.4.0-alpha.2-qa.ata.5` / source ZIP | the records commit directly on top of `1907845`; it changes only `docs/`, `tasks/` and `README.md` (`git diff 1907845 <tag> -- qa src r packaging pyproject.toml run.bat` is empty), so the source ZIP carries the code of the candidate **and** these records |
| Ancestry | `1e6b388` → `cd0fbfe` (QA exe build) → `5f77a74` → `ae3db11` → `b625857` → `18656d4` → `6023e47` (qa.ata.4 kit) → `ff0f5ff` (qa.ata.4 docs) → `4a91fb6` (C1) → `fc29f70` (C2) → `fb965be` (C3) → `1907845` (C4). Each checked with `git merge-base --is-ancestor` |
| Application / QA executable | **UNCHANGED and reused:** QA `StatExplore.exe` `350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb` in `StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip` `c81ad4a89f083dc3e0253fb59d2a232ae96d064b30a491c9c0e840ebf7610e87`. No replacement application ZIP |
| Why the exe is reused | `git diff cd0fbfe 1907845 -- src r packaging pyproject.toml run.bat` is empty (0 lines). Changes since the exe build: `qa/`, `docs/`, `tasks/`, `README.md` only |
| QA build manifest (worker tree) | `48ff6601e84020537c182f56919de704feeb4a4b46a9633ab1f34cd789c1d8a0` (unchanged) |
| New kit | `StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip` `8b54a3c382af4c5b4161f956c0372a9a1c4758361b507c9ab0627d707e17dab6`, built from `1907845` (clean worktree, LF checkout). Frozen controller digest `3d8e8bb027c9a831d20da1054dae81f8695638d72e30b1c7a3abaffabd7b8eb0` = source digest. Supersedes the QA-ATA4 kit `fb7f9022…` (not replaced in place) |
| Adapter / contract | adapter **0.3.3**; contract **ATA-CONTRACT-1.3** unchanged (`7d3f0337…04a8`, SUP-1 `139ddc0d…3ea4`); arithmetic ATA-ARITH-1 unchanged; reference values, tolerances and fixtures unchanged |
| Superseded internal candidates | C1 `4a91fb6` (kit `0ca7c4b4…`), C2 `fc29f70`, C3 `fb965be` (kit `4c0ed0aa…`): audited and corrected internally, never published |

## 1. AUD-ATA4-01 — process records fail closed (P2, fixed)

**Reproduction (red).** The untouched QA-ATA.4 final dry-run archive (`1d797ce5…`, the original, whose hash matches the
redaction index) was copied, `cases/ATA-001/process.json` → `worker` (then `gui`) set to JSON null and the test copy's
`RESULT_SHA256SUMS.txt` regenerated. The QA-ATA.4 reviewer (pinned worktree at `6023e47`, CPython 3.11.1, frozen args
`--worker-sha 350609a0… --worker-tree-sha 48ff6601…`, no `--legacy` / `--rescore`):

| Copy | Exit | Verdict |
|---|---|---|
| positive control (re-packed, unchanged) | 2 | STRICT_REPLAY CONSISTENT … 55/55. All cases pass |
| worker null | 2 | STRICT_REPLAY CONSISTENT … **All cases pass** (defect) |
| gui null | 2 | STRICT_REPLAY CONSISTENT … **All cases pass** (defect) |

Raw logs: `logs/red_032_py311_*` (summary with test-copy hashes `red_032_py311_summary.json`).

**Root cause.** Strict replay checked only that the keys existed (`'worker' in pr`), and `process_failure` read
`load(...).get(kind)`, so a null record was indistinguishable from an absent legacy record and meant "no failure".

**Correction (adapter 0.3.3).**

- `process_records` validates the whole file for current evidence: a JSON object holding only `worker` / `gui`; the
  worker record mandatory; a GUI record only where the GUI is planned (never for the refusal case or a run without
  `--gui`), mandatory once the A1 evaluation completed, and absent when it did not.
- `_valid_record`: exactly `exit_code`, `killed`, `reason`. Killed → `exit_code` null and a non-empty reason equal to the
  status file's reason. Exited → integer `exit_code` (a boolean is not an integer here) and `reason` null. Not started
  (Popen failed) → `exit_code` null, `killed` false, reason `not started: <error>`, and no output folder content.
  The kill flag must equal the status file.
- Invalid or missing process evidence raises `ProcessEvidenceError` and is reported as **`EVIDENCE_INVALID`**, distinct
  from a worker that really failed (`FAIL` / `BLOCKED`), and never a pass. A killed or nonzero-exit worker stays a
  failure whatever it wrote.
- The controller owns `process.json` exclusively (refuses a file changed by anything else), records a worker it could
  not start, and states failure details relative to the case folder, so honest failures replay consistently.
- Historical replay: `--legacy` accepts only the four archives it exists for, pinned by SHA-256 (QA-ATA.3 dry run and
  SR04, QA-ATA.4 dry run and forced termination), and each must also have its version's exact manifest fields and
  process-record presence. QA-ATA.4 (0.3.2) archives are validated by the 0.3.3 rules and the pinned 0.3.2 controller
  digest. A legacy replay never qualifies the current candidate; current qualification uses fresh 0.3.3 evidence only.
  `--rescore` stays diagnostic (exit 4) and its verdict line never says "All cases pass".
- On a claim mismatch the reviewer reports the **recomputed** outcome (e.g. A1 CONTRACT_PASS, A3 EVIDENCE_INVALID), marks
  the claim "not verified", decides consistency before annotating, and never reports an inconsistent replay as all-pass.
- The kit launcher prints `PILOT OUTCOME:` — green only for review exit 2 whose final REVIEW line ends
  ". All cases pass. Not an acceptance verdict."

**Green.** With the 0.3.3 reviewer both null mutations are rejected (exit 1) on the original QA-ATA.4 archive (legacy
mode), on fresh source and frozen 0.3.3 archives, under 3.11, 3.13 and the frozen controller. Logs `green_033dev_*` and
the test suite below.

## 2. Independent audits of every correction (DP-01)

Implementation and audit were separate agents; the auditor worked from the exact candidate commit in a separate pinned
checkout, with the original archives and contracts, and wrote its own harness. Full reports are in
[closure/](closure/): `AUD-W0D_aud1_C1.md`, `AUD-W0D_aud2_C2.md`, `AUD-W0D_aud3_C3.md`, `AUD-W0D_aud4_C4.md`.

| Round | Candidate | Runs | Verdict | Findings |
|---|---|---|---|---|
| aud1 | C1 `4a91fb6` | 131 | GO (for AUD-ATA4-01) | AUD-W0D-01..06, all P3 |
| aud2 (corrective) | C2 `fc29f70` | 313 | GO-with-fixes | 01–06 CLOSED (06b accepted as designed); new 07, 08, 09, 10 (P3) |
| aud3 (corrective) | C3 `fb965be` | 180 | GO-with-fixes | 07–10 CLOSED; new 11 (not-started check limited to raw/ gui/), 12 (stale test assertion) |
| aud4 (final corrective) | C4 `1907845` | 181 + 193 | **GO** | 11, 12 CLOSED; 01–10 remain closed; **no open findings** |

Dispositions are in [ledger/REVIEW_FINDINGS.csv](ledger/REVIEW_FINDINGS.csv) and
[ledger/DEFECT_REGISTER.csv](ledger/DEFECT_REGISTER.csv). Each fix has a permanent red/green regression; red evidence
for the end-to-end controls (W0D-03 not-started worker, W0D-04 exit 0 without result) was run against C1
(`logs/red_w0d_c1.txt`: both FAIL) and is green from C2 on; W0D-11 red on C3 (`logs/red_w0d11_c3.txt`), green on C4.

## 3. W0-PROC-01..14 (directive 3.3)

Executed on the exact controller source (CPython 3.11.1 and 3.13.9 reviewers) **and** the frozen controller of the new
kit, on test copies of fresh 0.3.3 evidence and of the original QA-ATA.3 / QA-ATA.4 archives. Tests:
`qa/ata_adapter/tests/test_process_records.py` (plus the end-to-end controls in `test_negative_controls.py` and
XVER controls in `test_xver.py`). Independent adversarial tests: the auditor's harnesses (about 1,000 runs over four rounds).

| ID | Scenario | Outcome |
|---|---|---|
| W0-PROC-01 | unmodified current run | STRICT CONSISTENT, 8 CONTRACT_PASS + 1 REFUSAL_PASS, A3 8 GUI_PASS, 55/55, all pass (3.11, 3.13, frozen) |
| W0-PROC-02/03 | worker null; gui null (every case) | rejected / EVIDENCE_INVALID; never all-pass |
| W0-PROC-04/05 | missing worker key; missing GUI key | rejected; GUI case reports A1 CONTRACT_PASS + A3 EVIDENCE_INVALID, exit 3 |
| W0-PROC-06 | missing / unreadable / non-object / empty file or record, unknown keys, deep nesting | EVIDENCE_INVALID or rejected |
| W0-PROC-07 | bool / string / null exit codes, missing fields, contradictory kill / reason / status | EVIDENCE_INVALID or rejected |
| W0-PROC-08 | nonzero exit after COMPLETED / a result | FAIL `worker exit 5`, consistent replay, not a pass |
| W0-PROC-09 | real kill after COMPLETED (SR04, 2 s limit, frozen) | killed cases BLOCKED/FAIL `worker timeout`, `KILLED_BY_CONTROLLER`; later SR02/SR08 runs clean and identical |
| W0-PROC-10 | A1 failure prevents GUI | no GUI record, no GUI result; a fabricated GUI record → EVIDENCE_INVALID |
| W0-PROC-11 | refusal ATA-R01 | REFUSAL_PASS without GUI evidence; a fabricated GUI record → EVIDENCE_INVALID |
| W0-PROC-12 | original QA-ATA.3 (0.3.1) | LEGACY_STRICT_REPLAY CONSISTENT, 55/55, all pass (3.11, 3.13, frozen) |
| W0-PROC-13 | original QA-ATA.4 forced termination | LEGACY CONSISTENT: 4 CONTRACT_PASS, 3 BLOCKED, 1 FAIL, 1 REFUSAL_PASS; A3 4 BLOCKED; NOT all pass |
| W0-PROC-14 | digest / identity / manifest / checksum tampering; relabelled versions | rejected (exit 1); no fallback to legacy or rescore |

## 4. Preserved W0 fixes, decisions and reconciled denominators

Q01, Q03 and Q04 were not reopened; D01–D11 preserved. The application is byte-identical to the qa.ata.3 build, so the
statistical evidence is reused by identity and re-executed through the new controller on the same QA exe:

| Denominator | Count (fresh C4 frozen evidence `ATA_Pilot_20261130_214939_1ed31d1a.zip`, SHA-256 `a40cecf0…`) |
|---|---|
| Contract checks ATA-CONTRACT-1.3 | **634** = 631 PASS + 3 UNDERFLOW_CONSISTENT; per case 28 / 18 / 50 / 8 / 88 / 349 / 15 / 78 |
| Native-convention checks | 104 of the 634 (all pass; each maps to its contract oracle) |
| PF034C-R1 supplemental | 34 / 34, inside ATA-008's 78 (never added to the 55) |
| Original anchors | **55** = 25 frozen + 30 original PF034C, 55 PASS |
| GUI display observations | **573** = 473 PASS + 100 NOT_DISPLAYED_BY_DESIGN (ATA-006 rows 31–50 × 5 columns; not rendered-cell passes; traced in closure/DISPLAY_NOT_DISPLAYED_qa.ata.4.csv, unchanged) |
| GUI-path stored checks | 578 = 575 PASS + 3 UNDERFLOW_CONSISTENT |
| Cases | 8 statistical/GUI pilots + refusal ATA-R01 |

Categories overlap and are not summed. A1 (real R, frozen exe) and A3 (real Qt pages, real display) are separate.

**Test suites.**

- Adapter suite on the pinned C4 worktree with the fresh C4 archives and the C4 kit's frozen controller:
  **211 / 211 passed, 0 skipped, 0 failed** (`logs/suite_c4.txt`) (reviewer runtimes CPython 3.11.1, 3.13.9 and the frozen controller). Includes NC01–NC22, XVER-00..07,
  W0-PROC-01..14, AUD-W0D regressions, launcher selection and the end-to-end crash / timeout / kill / not-started controls.
- Application: source identical to `cd0fbfe` (1031 passed / 0 failed / 235 skipped there; 136 pandas-2-only skips
  executed and passed on pandas 2.2.3; 98 declared no-op mutation controls never counted; 1 screenshot capture; 0
  unexplained — [closure/SKIP_RECONCILIATION_qa.ata.3.csv](closure/SKIP_RECONCILIATION_qa.ata.3.csv)). Not rerun: no
  application input changed.
- Failed attempts retained: `suite_c2` (2 stale assertions after the AUD-W0D-02 change; AUD-W0D-10), `suite_c3` (1 stale
  assertion after the archive pin; AUD-W0D-12), `dev_c3a/b` (test helper placement; stale frozen exe in the runtime
  list), C1/C2 stress (see 5). Per-ID results of all four rounds: [ledger/TEST_INVENTORY.csv](ledger/TEST_INVENTORY.csv).

## 5. Forced termination, recovery and stress (frozen C4 kit controller, unchanged QA exe, real display)

| ID | Result |
|---|---|
| SR04 (2 s limit) | **PASS.** 3 A1 and 5 GUI workers killed: all BLOCKED, never a pass; refusal unaffected; 0 orphans after 10 s; 39.1 s. Strict replay consistent and identical on 3.11, 3.13 and the frozen controller (NOT all pass). The result.json/COMPLETED race did not occur in this run (it did in the QA-ATA.3/.4 SR04 runs; the NC11 end-to-end controls cover it deterministically) |
| SR02 ×2 | **PASS.** Identical statuses and every observation; 0 orphans; 70.4 / 69.5 s (ratio 1.013, limit 1.5); peak working set 470.6 MB (limit 2.0 GB) |
| SR08 | **PASS.** Identical to SR02 cycle 1; 0 orphans; 78.6 s |

Orphans are sampled 10 s after each cycle by image name (StatExplore.exe, Rscript.exe, Rterm.exe, R.exe), with a full
process listing before and after the window (`logs/procs_before_c4.txt`, `procs_after_c4.txt`). The C3 window was also
clean (0 orphans in all cycles). The C1 and C2 stress runs each showed one Rscript.exe "orphan": a parallel W1 test run on the same machine was launching system-R workers
(`C:\Program Files\R\R-4.6.2\…`, not the QA portable R) during that window. Those runs are retained but INVALIDATED for
the orphan criterion; the C3 and C4 windows ran with every other R job stopped.

## 6. Evidence, originals and privacy

- Public evidence ZIP: the fresh C4 frozen and source archives (privacy-safe originals: run with a neutral TEMP; scan 0 hits for
  user / host / email strings, including nested ZIPs), their review outputs, red/green logs, audit reports and
  harness outputs. No redaction was needed, so their manifests and hashes are the originals.
- The kit-launcher dry runs on the developer PC embed the developer's Windows user name in generated R code (the GUI
  uses `%TEMP%`); they are retained privately with their hashes listed, not published.
- The original QA-ATA.4 dry-run and forced-termination archives (hashes `1d797ce5…`, `01957c2d…`, equal to the
  redaction index) are retained privately for the external reviewer on request; the published QA-ATA.4 derivatives
  remain unsuitable for strict claims, as stated then.

## 7. Owner action (only after the external reviewer's GO)

One consolidated offline run on the existing machine, existing QA-ATA3 portable, new kit:

1. Download `StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip` and check
   `certutil -hashfile StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit.zip SHA256` = `8b54a3c382af4c5b4161f956c0372a9a1c4758361b507c9ab0627d707e17dab6`.
2. Keep the existing `StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip` (`c81ad4a8…`); no new download. Extract both into
   one folder; keep the three accepted archives (alpha.2 source, alpha.2 portable, Permanent Fixtures v0.16.0) in that
   folder, its parent or Downloads. Wrong picks (for example the QA-ATA4 kit, evidence or source ZIPs) are named and
   you can choose again.
3. Disconnect the network; double-click `Run_ATA_Pilot.cmd`; do not use mouse/keyboard while windows open and close.
4. Expected: exit 2, last review line `REVIEW: STRICT_REPLAY CONSISTENT … 8 CONTRACT_PASS, 1 REFUSAL_PASS; A3 8 GUI_PASS.
   Anchors 55/55. All cases pass. …`, then `PILOT OUTCOME: all cases pass …` in green.
5. Return `results\ATA_Pilot_*.zip`, `*.review.txt`, `launcher_*.log`, and say the network was disconnected.

No new Python or R installation; no repeat of unchanged manual tests; no clean-machine claim.

## 8. W1 provisional snapshot (DP-04 checkpoint)

See [../w1/W1_SNAPSHOT_qa.ata.5.md](../w1/W1_SNAPSHOT_qa.ata.5.md) (branch `dev/w1-ab-provisional`, not merged, not
qualified).

## 9. Open items and limitations

**Owner decision — inherited application defects (W0-D12..D14, P2, found by W1 work, reproduced on the W0 line).**
Evidence: `E:\sx_w0d_work\appdef\repro_w0line.txt`, `readcheck_w0line.txt`; W1 audit `W1_AUDIT1_REPORT.md` (W1-AUD-01).

| ID | Defect | Reach |
|---|---|---|
| W0-D12 (W1-DEF-01) | One-column dataset with missing values: the worker CSV writes `""` lines; R fails for a numeric column and **silently drops** the missing rows of a text column (4 rows → 2 read) | any one-variable analysis of a dataset that has exactly one column with missing values, and portable bundles pruned to one such column |
| W0-D13 (W1-DEF-02) | `mu` = NaN / ±inf and `conf` = NaN pass option validation and reach R (`mu = inf` gives t = −Inf, p = 0) | t-test options reaching `framework.validate` (whether the GUI widgets can produce them was not verified) |
| W0-D14 (W1-AUD-01) | One-sample / two-sample Cohen's d and Hedges' g CIs (effectsize, R `pt(ncp=)`) are inaccurate when a bound's noncentrality exceeds ~37.6 (e.g. t = 66.6: app [8.110, 12.827], exact [8.184, 12.881]) — the W0-Q01 class, fixed then only for paired d_z | very large standardized effects only |

Options: **(A)** a corrective QA application build on the W0 line (new QA exe; full application suite, all pilots, kit
and stress re-run; owner downloads a new portable), or **(B)** record them as known baseline defects outside the W0
verification scope and fix + re-verify them in Alpha.3 (W0-D12/D13 already have provisional fixes on the W1 branch, under
correction after its audit; W0-D14 to adopt the exact noncentral-t inversion used for Q01). Developer recommendation:
**(B)** — none affects a W0 pilot case or the controller, and (A) would invalidate the reused-exe evidence that the
external review is about to check. Until the owner decides, these three stay OPEN in the defect register.

- External independent review (ATA-G5) and owner acceptance (ATA-G6): PENDING. W1 integration, formal W1
  qualification and any Alpha.3 release wait for both plus continuation authorization. No C+D.
- Evidence is not authenticated: a party able to regenerate the manifest can forge a fully self-consistent current
  archive (labels such as the controller digest and process records are controller-written, not signed). Trust rests
  on hashes published outside the archive and custody of the returned ZIP (FABLE-W0C-12, AUD-W0D-08 residual).
- `--legacy` is limited to the four pinned historical archives; any other old archive needs a fresh current run.
- Process cleanup is evidenced by the orphan sample and process listings; `taskkill` return codes are not recorded.
- Not covered by W0: A2 workflows beyond the inherited suite, A4 performance beyond the acceptance-kit cases, clean
  machine / VM, physical DPI.
