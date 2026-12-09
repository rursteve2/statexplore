# StatExplore v1.4.0 Beta.2 — re-audit of the internal-audit corrections (ee01adb..b1898e1)

**Auditor:** independent internal re-audit (fresh context). The auditor did not write this code.
**Subject:** the merge `b1898e1` ("Merge b2/fix: internal audit findings BETA2-AUD-01..10, B2-INT-01"); 8 commits, 18 files. Pinned read-only checkout `E:\sx_b2_aud2` (created with `mkpin.bat`). Predecessor for comparison: `E:\sx_b2_aud` (ee01adb).
**Inputs:** `audit\BETA2_INTERNAL_AUDIT_REPORT.md` (AUD-01..11), `docs/v1.4.0-beta.2/WS_FIX_NOTES.md`, and the full source diff `ee01adb..b1898e1`, read in full.
**Date:** 2026-12-09.

## Verdict: **GO-with-fixes**

- **AUD-01, 02, 04, 05, 06, 07, 08, 09, 10 and B2-INT-01 hold up.** Every special point in the brief checks out, with one exception:
  - **Survey R code is byte-identical** over 630 builds (210 designs × 3 analyses). Screening code changes only by the numeric-code lines.
  - **`fpc_replicate` does not over-refuse.**
  - **The recovery copy is kept on cancel or failure and is cleared after success.**
  - **The kit check ids are unchanged, and there is no false PASS.**
  - **`ATA_REQUIRE_FROZEN` cannot be bypassed** into a qualifying result, and the reviewer is unchanged.
  - **Genuine XMLs are not newly rejected.** The Beta.1 XMLs get exactly the same reasons as before; run2 is ACCOUNTED as source-only.
  - **The B2-INT-01 fixture is genuine.** I regenerated it from ee01adb, and only volatile fields differ.
- **The exception is AUD-03.** That fix introduced one new P2 regression, BETA2-RA-01: a typed Fisher Monte Carlo record is refused for some valid seeds, with a false reason. It is a one-line fix plus a test.
- **Three P3 items** follow (RA-02..04). None of them produces a wrong number.
- **Freeze:** do not freeze the qualification candidate until RA-01 is fixed and its red/green test exists. RA-02..04 may be fixed or dispositioned.

## Method

- **Full read** of the source, tool and test diff, and of `WS_FIX_NOTES.md`.
- **Developer tests**, run one file at a time on `E:\sx_b2_aud2` (raw output in `audit2\raw\`):

  | File | Result | Output |
  |---|---|---|
  | `test_b2_fix` | 29 passed | `test_b2_fix_green.out` |
  | `test_b2_ata` | 23 passed | |
  | `test_alpha3_audit18` | 10 passed | |
  | `test_b2_kit` | 9 passed, including the full case B2 run | |

- **The developer's red evidence**, checked for its failure reasons, not only its counts (`fix\red_ee01adb.out`, `red_beta1.out`). The failures are the intended ones; there are no import errors masquerading as red. One exception: `aud_05_reconciler_positive_controls` fails on ee01adb only through a TypeError on the new keyword. It is a positive control, so that is acceptable.
- **Design-code differential** (`probes\ra_design.py`). Survey `build` and Screening `build`/`plan` plus `check_design` were run under both trees over 210 designs:
  - weight: none / coded / numeric;
  - PSU and strata;
  - FPC: none / coded counts / numeric counts / coded fractions;
  - lonely PSU: fail / adjust;
  - nest;
  - JK1 / bootstrap / BRR replicate weights, numeric and coded;
  - analyses: mean, total, and a categorical mean.

  Outputs: `probes\design_ee01adb.txt` and `design_b1898e1.txt`.
- **Mutation runs** on a scratch copy of `src` (`audit2\mut\`, runner `t_mut.bat`).
- **Probe tests** (`probes\test_ra_probes.py`), run on both trees: Fisher MC seeds and a noise-level FPC.
- **Reconciler** run on the genuine Beta.1 and run2 evidence with the old and the new tool (`probes\recon.bat`, `recon_old.bat`, `raw\recon_genuine*.out`).
- **B2-INT-01 generator** re-run with PYTHONPATH set to the ee01adb source (`int01\`), with a structural comparison against the committed fixture.
- **Privacy grep** of every added line in the range.

## Findings

### BETA2-RA-01 — P2 — CONFIRMED (executed) — the AUD-03 fix refuses typed Fisher Monte Carlo records for valid seeds, with a false reason

- **Where:**
  - `src/statexplore/core/typed_adapters.py:1198`: `_FISHER_MC_LABEL = ... seed [0-9]+\)`.
  - The refusal is raised at `:1239`.
  - The label is produced at `src/statexplore/analysis/builders.py:1650`, which pastes the seed as an R double literal: `paste0("... seed ", <seed>, ")")`.
- **Cause:** R formats a double with trailing zeros in scientific notation. For example, `paste0(100000)` gives `"1e+05"`, and `1e9` gives `"1e+09"`. The seed option allows 1..1e9 (`builders.py:1888`). So seeds such as 100000, 200000, 1000000 and 1e9 produce the label `"Fisher's exact test (Monte Carlo p, 100,000 tables, seed 1e+05)"`. That label does not fullmatch the regex.
- **Observed** (`raw\fisher_seed_b1898e1.out`):
  - With `assoc_table` `fisher_mc` on a 3×3 table, seeds 7 and 10000 are typed.
  - Seeds 100000 and 1e9 get no typed record. `typed_status` reports `('refusal', 'assoc_table: Fisher label "...seed 1e+05)" contradicts the request')`.
  - On ee01adb the same four cases are all typed (`raw\fisher_seed_ee01adb.out`: 4 passed). **This is a regression introduced by the fix.**
  - The historical (Beta.1) 2×2 label with such a seed is now refused too, where ee01adb gave it the provenance note.
- **Impact:**
  - A supported configuration loses its typed record, along with the assessment and typed evidence derived from it.
  - The project and page carry a false refusal statement: the label does not contradict the request.
  - This is the same class as AUD-03: a false statement in typed provenance. No number is wrong.
- **Why the test did not catch it:** `test_beta2_aud_03` uses seeds 7 and 11 only.
- **Fix:**
  - Accept R's rendering of the integer seed, e.g. `seed ([0-9]+|[0-9](\.[0-9]+)?e\+[0-9]+)`, optionally cross-checked against `int(float(x)) == opts["seed"]`.
  - Add red/green cases with seeds 100000 and 1e9, both for a fresh r×c record and for the historical 2×2 label.
  - Optional, as a separate owner decision because it changes new labels: render the seed with `format(..., scientific = FALSE)` going forward.

### BETA2-RA-02 — P3 — CONFIRMED (executed) — an FPC accepted by the new tolerance still yields survey's "fpc varies within strata" warning

- **Where:** `analysis/survey.py:235-262` (`FPC_REL_TOL`, `varies`) and `design_r_lines` (`:288-312`). The values reach `svydesign` unchanged.
- **Observed** (`raw\noise_fpc_messages.out`): with a stratum FPC of 0.3 / `0.1*3`, which the AUD-09 tolerance accepts as one value, the Survey run returns `Status.WARNING` with `"R warning: `fpc' varies within strata: stratum A at stage 1"`. survey's own check is `length(unique(x)) > 1` (`survey:::as.fpc`).
- **Impact:**
  - The numbers are correct; mean and SE agree with the exact FPC within 1e-12, as the developer's test shows.
  - The user sees the warning that B2-STAT-D04 was meant to replace with a pre-check, and it contradicts the app's acceptance of the declaration.
  - The Screening route is the same.
- **Fix:** in `design_r_lines`, once a declaration has passed the tolerance check, make the FPC exactly constant per stratum before `svydesign`. For example: `frame$fpc <- stats::ave(frame$fpc, frame$strata, FUN = function(v) v[1])`, or the whole sample without strata. Note in WS_FIX that Survey code is then no longer byte-identical. Alternatively, document the warning as expected.

### BETA2-RA-03 — P3 — CONFIRMED (mutation) — no test pins "the discarded copy is still cleared after a successful recover"

- **Where:** `gui/main_window.py:735-736` (`recover_dialog`: `if discard is not None: self._clear_autosave(discard[0])`).
- **Mutation M1:** I deleted that clear. All 3 AUD-10 tests still pass (`raw\mut_m1_recover_noclear.out`), and so do the `recover` tests in `test_w1_09_persistence` and `test_alpha3_audit2_3` (`raw\mut_m1_recover_noclear_others.out`). Their one failure is an unrelated fixture path in my scratch copy.
- **Mutation M2:** the equivalent mutation in `open_dialog` is caught by the positive control (`raw\mut_m2_open_noclear.out`).
- **By code reading:**
  - The current code is correct.
  - `open_project(...) -> bool` is used only by `open_dialog`. Every other caller (startup argument, kit, tests) ignores the return value, as before.
  - A failed open keeps the copy.
  - The second question after an in-dialog change is handled; an earlier discard is covered by the import's own clear or by a save.
- **Fix:** add a positive control to `test_beta2_aud_10_recover_dialog_*`: Discard A, then a good recovery copy opens, so A's copy is gone. Also add a negative control for `open_dialog` with a damaged `.sxp`: Discard, then the open fails, so A's copy is kept.

### BETA2-RA-04 — P3 — CONFIRMED (code) — "two interpreters" in qualification mode is satisfied by one interpreter listed twice

- **Where:**
  - `qa/ata_adapter/tests/test_xver.py:36` (`PYTHONS`), and the checks at `:65` and `:138` (`len(PYTHONS) < 2`);
  - `tools/ata_configured/run_configured_suite.bat:27,36` (`PY2` only has to exist).
- **Scenario:** `ATA_XVER_PYTHONS=C:\py311\python.exe;C:\py311\python.exe` passes the pre-check and `QualificationEvidence`. The cross-version claim (3.11 + 3.13) would then rest on one runtime.
- **Mitigation:** `archives_sha256.txt` and `ata_env.txt` record the paths, so a reviewer can see the duplicate. The reviewer verdicts themselves are unaffected.
- **Fix:** in `qualification_problems()`, require distinct resolved paths and distinct `sys.version_info[:2]` (run `py -c "import sys;print(sys.version_info[:2])"`).

## Per original finding

| Finding | Re-audit result |
|---|---|
| AUD-01 | **Fixed.** `design_r_lines` is the one producer. See note 1. |
| AUD-02 | **Fixed.** See note 2. |
| AUD-03 | **The false note is gone, but the fix introduced RA-01.** Label history verified: the MC label format is unchanged since ebc1622 (v1.1), and assoc_table emits no other Fisher label. |
| AUD-04 | **Fixed; not bypassable to a qualifying result.** See note 3. |
| AUD-05 | **Fixed.** See note 4. |
| AUD-06 | **Fixed** (code and the developer's real-.bat test, which passed). Collect-only exit path: code reading only, as the developer states. |
| AUD-07 | **Fixed.** See note 5. |
| AUD-08 | **Fixed.** See note 6. |
| AUD-09 | **Fixed. Rationale for 1e-12 accepted.** See note 7. |
| AUD-10 | **Fixed; test gap RA-03.** Nothing is lost on Cancel, on a cancelled dialog or on a failed open/recover. The copy is cleared after an open, recover or close succeeds. In `closeEvent` the clear now follows `wait_idle` / `cleanup`, so an autosave can no longer resurrect the copy during shutdown. |
| AUD-11 | **No change; owner decision recorded.** See note 8. |
| B2-INT-01 | **Genuine.** See note 9. |

**Notes to the table:**

1. **AUD-01.**
   - The Survey-page code is byte-identical over all 630 Survey builds.
   - Screening differs from ee01adb in exactly 84 of 210 builds, and only by the added `sx_sc_base$<col> <- c(..)[match(as.character(..), c(..))]` lines. These cover a coded weight, a coded FPC and coded replicate weights.
   - The negative-weight stop now follows the numeric restoration. That is the intended order, the same as Survey.
   - The R test requires coded = continuous at rel 1e-12, and it is red on ee01adb and Beta.1 for the intended reason.
   - Design and predictor clashes are still refused in `_survey_design`.
2. **AUD-02.**
   - The refusal fires only when replicate weights and an FPC are both declared. `check_design` results are unchanged for every design without an FPC: all replicate designs, coded or numeric, of every type.
   - Survey-page and Screening routes are covered, and no R request is made for a refused design.
   - Historical records: the Methods text says "fpc = N (recorded, but NOT applied: replicate-weight design)". Re-running such a record is now refused, with the reason, which is honest. Text stored inside the old result at fit time is immutable, as before.
3. **AUD-04.**
   - The pre-check exits 65 when an input is missing.
   - A source-mode current archive raises in `qa_sha_for` / `frozen_args`.
   - `QualificationEvidence` checks `run_manifest.json` mode = `FROZEN_QA_PILOT_UNACCEPTED_HOST`; the reviewer then verifies that claim against the QA pins.
   - `--mode qualification` requires that node to be PASSED, and `--require-pass` also applies. `skips.csv` is empty, so any skip in a qualification run is rejected.
   - run2 is REJECTED as a qualification run and ACCOUNTED (SOURCE-ONLY, NON-QUALIFYING) as source-only.
   - `qa/ata_adapter` changed only in tests, so the reviewer and controller are unchanged. Residual: RA-04.
4. **AUD-05.**
   - The new rejections do not affect genuine evidence. Beta.1 `adapter_env` and `adapter_noenv` give exactly the same output with the ee01adb tool and the b1898e1 tool: only the declared-subtest and skip reasons.
   - run2 is ACCOUNTED with `--require-verbose`.
   - The P4 residual (declared subtests) remains open, as declared by the developer.
5. **AUD-07.**
   - Contract and check ids are unchanged; `contract.py` is not in the diff.
   - Every window check goes through `check` (no direct `ctx.check` / `close` / `blocked` inside window functions), so all are held.
   - `_guarded` tracks its own `done` set, so there are no duplicate rows.
   - Problems are collected even when `close()` raises.
   - `test_b2_kit` passes (9), including the real case B2.
   - Minor: held checks keep `actual` by reference until the flush, so a mutable value mutated later would be rendered in its later state. Not observed; no finding.
6. **AUD-08.**
   - (a) The writer writes a file iff `expected_files` marks it applicable (`validate.py:2668-2672`), so the new R FAIL cannot fire on an app-written bundle.
   - (b) Records were first written with schema 2 (b8e18dd). Beta.1 records (c311f9b) carry no `evidence_schema`, `coef_status` or `estimate_status` in the record (`evidence_schema` went only into the export manifest), so genuine historical records are not newly invalid.
   - (c) Export now fails closed before anything is written.
7. **AUD-09.**
   - The check now runs on the design-complete rows.
   - The tolerance claim holds: a one-unit difference is ≥ 1e-10 relative at survey's bound, and representation noise is ≤ 1e-15 in my checks.
   - Genuine differences are still refused (developer controls, green).
   - Residual: RA-02.
8. **AUD-11.**
   - The decision is recorded in `tasks/todo.md:1028-1032` of the candidate tree and in the project memory, as the developer states. It is not an independent written owner instrument that I could verify; owner confirmation still applies.
   - The ATA version check still cannot tell candidates apart by version; only `candidate_src_digest` can.
9. **B2-INT-01.**
   - The SHA-256 of `ee01adb_assoc_records.json` equals the pin `8d0ba573…`.
   - I re-ran the committed generator under the ee01adb source. All result values and all typed records are identical. The only differences are the volatile fields: id, created_at, result_id, the temp data path inside the script, and the two script SHA-256 values that depend on that path.
   - `test_alpha3_audit18` passes (10). The fingerprint additions are additive only.

## Privacy

- No user name, computer name, profile path or host name appears in any added line of the range.
- Paths present:
  - work paths: `E:\sx_b2_work\…`, `E:\sx_w0c_work\py\py313\python.exe` (default for `B2FIX_PY313`), `E:\sx_tmp\…` in the fixture's stored script;
  - the JUnit `hostname="h"`.

  These are not personal, but the hard-coded work paths in `tests/test_b2_fix.py` are machine-specific; the dependent tests skip when the paths are absent.
- The uncommitted run2 outputs still contain the profile and machine names, as noted by the developer. Do not publish them unredacted.

## What I did NOT check

- **The full source suite and the full configured ATA suite:** not run. RAM was limited, and another full run was in progress on `E:\sx_b2_final`.
- **The developer's regression list:** not re-run. Only `test_b2_fix`, `test_b2_ata`, `test_alpha3_audit18` and `test_b2_kit` were run.
- **A qualification-mode configured run with real frozen inputs:** not run; no frozen kit exists. RA-04 and the bypass analysis are by code reading plus the developer's synthetic-manifest tests.
- **AUD-06 collect-only failure path:** code reading only.
- **AUD-08 (a) under a real replay with planted files:** relied on the developer's passing R-backed test; not re-run independently. The same applies to the (b)/(c) tests beyond code reading.
- **The 27 crafted JUnit inputs of the first audit:** not re-run (the developer's `junit_crafted_green.out` was not re-verified).
- **The GUI display of RA-01 and RA-02 messages:** observed at the API level (`typed_status`, `result.messages`), not on screen.
- **Mutation testing:** done for AUD-10 only (M1, M2). Other findings rely on the developer's red runs against ee01adb, whose failure reasons I checked.
- **Pre-build items, unchanged from the first audit:** frozen exe, kit on the frozen exe, frozen ATA pilot, A4 benchmark, runtime inventory, long-path and offline behaviour, SHA256SUMS.

## Housekeeping

- The checkout `E:\sx_b2_aud2` was left in place, as instructed. Its `r\library` junction was removed first (`rmdir`). The git worktree entry must be removed from Windows: `git worktree remove --force E:\sx_b2_aud2`.
- The scratch mutation copy `audit2\mut\` contains a copy of `src`. It can be deleted.
