# W0 closure — developer report (qa.ata.4, directive SX-REV4-W0W1-01)

**Scope.** This report covers Track 1 of the owner's directive SX-REV4-W0W1-01 (2026-11-30): the outstanding W0
audit corrections (AUD-ATA3-01, the W0-D10 re-audit) and the reconciled qualification records.

- It is not a release acceptance certificate and it is not adapter acceptance.
- **W0 is not accepted.** ATA-G5 needs the external independent review (R10) and ATA-G6 needs the owner's
  explicit acceptance (R11).
- Track 2 (W1, Alpha.3 A+B) is provisional and isolated on branch `dev/w1-ab-provisional`. It is not in this candidate.
- The previous reports are kept unchanged: [W0_REPORT_qa.ata.3.md](W0_REPORT_qa.ata.3.md) and
  [W0_REPORT_qa.ata.2.md](W0_REPORT_qa.ata.2.md).

**Developer recommendation: READY_FOR_EXTERNAL_REVIEW** (see section 7 for what remains open).

| Item | Value |
|---|---|
| Accepted baseline | v1.4.0-alpha.2 `1e6b38869cb3e84fd0d46c7458a770402efb8c8c` (unchanged) |
| Candidate (kit source, tag `v1.4.0-alpha.2-qa.ata.4`) | `6023e47368f05e24855328b44e884d9178f36bd6` on `qa/w0-closure`. Its controller and reference files are identical to `18656d4`, which produced the pilot, stress and suite evidence, so the controller digest is the same; `6023e47` changes only tests, the stress sampler and kit texts (FABLE-W0C-09/10/12) |
| Ancestry | `1e6b388` → `cd0fbfe` (QA exe build) → `5f77a74` (QA3 kit) → `ae3db11` (QA3 docs) → `b625857` → `18656d4` → `6023e47`. Every step was checked with `git merge-base --is-ancestor` |
| Application / QA executable | **UNCHANGED and reused:** QA `StatExplore.exe` `350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb`, QA portable `StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip` `c81ad4a89f083dc3e0253fb59d2a232ae96d064b30a491c9c0e840ebf7610e87`. No re-download is needed |
| Why the exe can be reused | `git diff cd0fbfe 6023e47 -- src r packaging pyproject.toml run.bat` is empty. The working-tree source digest is `5eda9118…` (89 files), equal to the exe's embedded `_build.json`. The changes since the exe build are `qa/`, `docs/`, `tasks/` and `README.md` only |
| QA build manifest (worker tree) | `48ff6601e84020537c182f56919de704feeb4a4b46a9633ab1f34cd789c1d8a0`, the SHA-256 of the kit's `QA_BUILD_SHA256SUMS.txt` (the controller computes `sha(--worker-tree)`) |
| New kit | `StatExplore-1.4.0-alpha.2-QA-ATA4-Pilot-Kit.zip` `fb7f902242cc696bef8c90bd6db6128f847e7cbbf05e07bff1cc0c438ec39acf`, built from `6023e47` (clean). It supersedes the internal build `63638e5e…` from `18656d4`, which was never published. Frozen controller digest `f94e7f115500122ca5e46cac82d2a48d3bfea4f38fc8ba0118ed6e72cdbe8ace`, equal to the source digest |
| Adapter / contract | adapter **0.3.2** with arithmetic ATA-ARITH-1; contract **ATA-CONTRACT-1.3** unchanged (SHA-256 `7d3f0337…04a8`, SUP-1 `139ddc0d…3ea4`) |
| Previous artifacts | QA-ATA.1/2/3 archives and tags are unchanged. The QA3 kit is superseded for owner runs by the QA4 kit and is not replaced in place |

## 1. AUD-ATA3-01 — cross-version strict replay (P2, fixed)

Full record: [closure/AUD-ATA3-01_cross_version_replay.md](closure/AUD-ATA3-01_cross_version_replay.md).

**Reproduction.** The original QA3 reviewer was run on the pinned archive (`03f9ddeb…`):

- CPython 3.11.1: 55/55, exit 2.
- CPython 3.13.9: `ValueError: claimed anchor checks inconsistent with raw evidence`.

All 62 differing fields were in the 30 ATA-008 PF034C records.

**Root cause.** CPython 3.12 changed `sum()` of floats to compensated summation.

**Fix.** Explicit left-to-right double summation (`_seqsum`) and `x * x` in place of `pow`. Nothing else changed:

- no tolerance;
- no rounding;
- exact `checks.json` and summary equality is kept;
- no claimed value is trusted.

**Review modes:**

- `STRICT_REPLAY` covers current archives.
- `--legacy` gives `LEGACY_STRICT_REPLAY` for adapter 0.3.1 archives under the identical contract.
- `--rescore` gives `DIAGNOSTIC_RESCORE`, with exit 4.

**Exit codes:** 2 = claims match, 3 = claims differ, 1 = rejected, 64 = usage. The `REVIEW:` line states whether all cases passed.

**Results:**

- The original QA3 archive replays as `LEGACY_STRICT_REPLAY CONSISTENT` (55/55) on 3.11.1, 3.13.9 and 3.14.4/Linux.
- The fresh 0.3.2 evidence replays `STRICT_REPLAY CONSISTENT` on 3.11.1, 3.13.9 and the frozen `ATA_Controller.exe`, with identical case outputs.

## 2. W0-D10 re-audit and W0-D11 (new)

**W0-D11 (P2, new, fixed)** concerns the QA3 reviewer replaying a real archive with workers killed at the time limit (SR04).

*Defect.* The reviewer reported the controller's correct `worker timeout` / `GUI worker timeout` details as "claimed result not verified". Because a killed GUI worker made the whole case look inconsistent, ATA-001's valid A1 CONTRACT_PASS was downgraded too. It failed closed, but it was not truthful.

*Fix:*

- The controller records each worker's exit code and kill in `cases/<c>/process.json`.
- One function (`process_failure`) derives the failure detail from that evidence for both the run and the replay.
- Strict replay requires the process record and the controller digest.
- `kill_tree` bounds the wait after `taskkill /F /T`.

**W0-D10 re-audit (directive §4.2).** Real workers were run with a 2 s limit, using the frozen QA4 kit controller and the unchanged QA exe on the real display (`stress/f1/sr04_1`):

- 3 A1 workers were killed (BLOCKED) and 4 GUI workers were killed (BLOCKED).
- The race occurred naturally on ATA-007: the worker wrote `result.json` and `COMPLETED`, then was killed. It is recorded `KILLED_BY_CONTROLLER` with `worker_reported: COMPLETED`, and the case is FAIL with detail `worker timeout`.
- 0 orphan processes after 10 s.
- The strict replay on 3.11, 3.13 and the frozen exe is CONSISTENT and says "NOT all cases pass".
- SR08 recovery is identical to SR02.

The fake-worker controls (crash, timeout, killed after COMPLETED, killed after writing its result, crashed after COMPLETED) each have a strict-replay assertion. Fable's independent verdict on D10 closure is in section 5.

## 3. Statistical decisions and corrective defects — preserved and requalified

Q01, Q03 and Q04 were not reopened. The application source is byte-identical to the qa.ata.3 build (`cd0fbfe`). These were rerun on the closure candidate:

| Item | Requirement | Evidence on `18656d4` (QA exe `350609a0…`) |
|---|---|---|
| Q01 / ATA-002 | paired d_z, exact noncentral-t CI | ATA-002 18/18 contract checks; `test_w0.py` Q01 / D08 / D09 regressions pass (51 impacted tests) |
| Q03 / ATA-007 | `deff = "replace"`, labelled | ATA-007 15/15; `test_w0_q03_*` pass |
| Q04 / ATA-008 | original PF034C, 30 keys, original tolerances; R1 supplemental | PF034C 30/30 (legacy and fresh); R1 34/34 inside ATA-008's 78 checks |
| D01 | launcher selection, retry, cancel, pins | launcher tests (15) in the 155-test adapter suite; wrong-pick messages now also name the QA-ATA3 portable, kit, evidence and source |
| D02–D04 | GEE extreme p, log tail, display | ATA-008 `coef.Time.log10_p` −91.4823…; ATA-006 underflow-consistent cells; NC21; `test_w0` |
| D05–D07 | GEE identity, robust Wald, JKn/Fay refusal | ATA-R01 REFUSAL_PASS; `test_w0` |
| D08–D09 | d_z inversion regressions | `test_w0_dec10_11_*` |
| D10 / D11 | killed-worker evidence | section 2 |

## 4. Results and reconciled denominators

The final owner-path dry run used a fresh extraction of the QA4 kit ZIP and the QA3 portable ZIP, with the pinned archives beside them, launched through `Run_ATA_Pilot.cmd`. Result: launcher exit 2, `REVIEW: STRICT_REPLAY CONSISTENT … 8 CONTRACT_PASS, 1 REFUSAL_PASS; A3 8 GUI_PASS. Anchors 55/55. All cases pass.`

| Denominator | Count | Notes |
|---|---|---|
| Contract checks (ATA-CONTRACT-1.3, A1 stored + native surfaces) | **634**: 631 PASS + 3 UNDERFLOW_CONSISTENT, 0 FAIL / MISSING / DECISION | per case 28 / 18 / 50 / 8 / 88 / 349 / 15 / 78 |
| Native-convention checks | 104 of the 634 (all pass) | `estimand_status = NATIVE_CONVENTION`. Each maps to its contract row's oracle (SUP-1 R + NumPy legs or archived PF keys), not to self-agreement |
| Supplemental PF034C-R1 | 34 (all pass) | counted **inside** ATA-008's 78 contract checks, never added to the 55 |
| Original anchors | **55** = 25 frozen + 30 original PF034C (55 PASS) | `checks.json`; PF034C keys are scored separately from the contract |
| GUI display observations | **573** = 473 PASS + 100 NOT_DISPLAYED_BY_DESIGN | all 100 are ATA-006 rows 31–50 × 5 columns beyond the documented 30-row on-screen limit (limit note shown). The same values pass on the stored result and GUI path. Traced in [closure/DISPLAY_NOT_DISPLAYED_qa.ata.4.csv](closure/DISPLAY_NOT_DISPLAYED_qa.ata.4.csv) |
| GUI-path stored checks | 578 = 575 PASS + 3 UNDERFLOW_CONSISTENT | |
| Cases | 8 pilots ATA-001..008 + refusal ATA-R01 | |

These categories are not summed into one number. A1 (fresh real-R pilot) and A3 (real Qt pages) are reported separately. A2 workflows and A4 offline/performance are not established by them.

**Test suites:**

- **Adapter suite: 155/155 on `18656d4`, and 156/156, 0 skipped, on the final `6023e47` with the rebuilt kit's frozen controller.** It includes NC01–22, the XVER-00..07 controls and the end-to-end crash / timeout / kill controls. The reviewer runs on 3.11.1, 3.13.9 and the frozen controller.
- **Impacted application tests** (`test_w0.py`, `test_ata_pilot.py`) on the pinned tree: 51/51.
- The full application suite was not rerun. The application source is identical to `cd0fbfe`, where it gave 1031 passed / 0 failed / 235 skipped.
- **Skip reconciliation, per test ID** ([closure/SKIP_RECONCILIATION_qa.ata.3.csv](closure/SKIP_RECONCILIATION_qa.ata.3.csv)). 235 tests were skipped on the bundled pandas 3.1.1:
  - 136 are pandas-2-only and were executed here under pandas 2.2.3: all PASS.
  - 98 are declared no-op mutation controls that cannot write on either runtime. They are never counted as passes.
  - 1 is the screenshot evidence capture.
  - 0 are unexplained.

**Stress and recovery** (plan [W0_stress_plan.md](W0_stress_plan.md), thresholds unchanged; frozen QA4 controller, QA exe, real display):

| ID | Result |
|---|---|
| SR04-W0 (2 s limit; repeated on the rebuilt `6023e47` kit with R.exe / Rterm.exe sampling: 0 orphans, ATA-007 race again, consistent replay) | **PASS.** No killed case passed. Every killed worker is `KILLED_BY_CONTROLLER` with a process record. The ATA-007 race occurred. 0 orphans after 10 s. Elapsed 38.5 s |
| SR02-W0 | **PASS.** 3 cycles with identical statuses and observations. 0 orphans. Peak working set 520.6 MB (limit 2.0 GB). Elapsed 71.9 / 71.7 / 71.6 s, ratio 1.004 (limit 1.5) |
| SR08-W0 | **PASS.** Identical to SR02 cycle 1. 0 orphans |

**Retained earlier attempts** (not final evidence):

- `src_c1`: source mode against the pinned *accepted alpha.2* source. It gave the expected FAILs on ATA-002/007/008 and R01, i.e. the pre-fix Q01, Q03, D02 and D05 behaviours. I also edited `pf034c.py` while this run was in progress.
- `cand_c1`, `frz_c1` and `stress/s1`: evidence from the intermediate controller `b625857`.
- `suite_dev1`: 16 failures from outdated expectations and a missing GUI layer, fixed in tests.

## 5. Independent audits (Fable)

- **FABLE-W0C-01** (design challenge plus D10 audit of `b625857`): **GO-with-fixes**; D10 HOLD pending real-worker evidence.
  - It confirmed the root cause independently: `_seqsum` is bit-identical to 3.11 `sum()` across 500k random lists.
  - It ran 31 adversarial tampered archives.
  - It found two P2 issues. FABLE-W0C-01: the process record was optional in strict replay, and the frozen kit recorded the digest of nothing. FABLE-W0C-02: permanent tests were missing.
  - It found five P3 issues (03–07).
  - All seven were fixed in `18656d4`; dispositions are in [ledger/REVIEW_FINDINGS.csv](ledger/REVIEW_FINDINGS.csv).
- **FABLE-W0C-02** (final exact-candidate audit R9 of `18656d4` and kit `63638e5e…`): **GO-with-fixes**.
  - D10 CLOSED, W0-D11 CLOSED, AUD-ATA3-01 CLOSED for the code.
  - The review JSON is byte-identical on 3.11, 3.13, the frozen exe and 3.14.
  - The private-data scan of the kit found 0 hits.
  - Its fixes: -08 (commit the records, P2) and -09..-12 (P3). They are applied in `6023e47` and in the docs commit; see the [dispositions](closure/FABLE_AUDITS.md).
  - The code changes since that audit are tests, the stress sampler and texts only. Per the owner's standing instruction, minor revisions get no further Fable pass.

## 6. Owner action (only after the external reviewer's intake approval)

1. Download `StatExplore-1.4.0-alpha.2-QA-ATA4-Pilot-Kit.zip` and check its SHA-256 against the release notes.
2. Keep the existing QA-ATA3 portable; there is no new download.
3. Extract both into one folder, with the three accepted archives in that folder, its parent folder or Downloads.
4. Disconnect the network and run `Run_ATA_Pilot.cmd`.
5. Expected: exit 2 and a last review line `REVIEW: STRICT_REPLAY CONSISTENT … All cases pass.`
6. Return `results\ATA_Pilot_*.zip`, `*.review.txt` and `launcher_*.log`, and state that the network was disconnected.

The QA-ATA.1 owner pilot is not repeated.

## 7. Open items and limitations

- External independent review (R10) and owner acceptance (R11) are pending. W0 is not accepted, and W1 integration and formal W1 qualification wait for both.
- The controller digest and the process records are labels, not attestations (FABLE-W0C-12). An archive relabelled consistently, for example a 0.3.1 archive given the public digest and fabricated process records, can replay as consistent. Trust rests on the hashes published outside the archive and on custody of the returned ZIP.
- The process outcome (exit code, kill) is a controller observation with no independent oracle. Consistent rewriting of both `process.json` and the worker status file cannot be detected; only one-sided edits can. `taskkill` return codes are not recorded; process cleanup is evidenced by the tasklist orphan count.
- `math.log10` (observed p on the log scale) is the only libm function on a scored path. It was identical on Windows UCRT (3.11, 3.13) and Linux glibc (3.14). A platform difference would fail strict replay; it would never pass.
- The legacy equivalence of `pow(x, 2)` (0.3.1) and `x * x` (0.3.2) is verified on the pinned archives and is not algebraic (FABLE-W0C-03).
- **Provenance:** `tools/sx_provenance.py` reports one FAIL, `source.commit_equals_build`, because the QA3 source ZIP (`5f77a74`) differs from the build commit (`cd0fbfe`). This split is by design: the kit is committed after the build. It is closed by the ancestry chain and the empty build-input diff above. It is labelled, not hidden.
- Not covered by W0: A2 workflows beyond the inherited suite, A4 performance beyond the acceptance-kit cases, clean machine / VM (QA4-05), and physical DPI.
