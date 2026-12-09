# Beta.2 workstream ATA — notes (directive 45C.2 §5)

Branch `b2/ata` from `dev/beta2` dee7c24. Scratch / raw outputs: `E:\sx_b2_work\ata\` (private; paths below are
relative to it unless stated). Adapter **0.9.0**, contract **ATA-CONTRACT-1.8.0 unchanged**, controller digest
`bba787b8890b33891fd0fa7e16a801d3581cc699feef8c76ead6aba39eb6d73e`.

## 1. BETA1-ATA-01 — float `sum()` in the ATA-214 contrast-SE recomputation

**Status: fixed pending verification.**

- Cause (confirmed): `qa/ata_adapter/controller/x18.py` `_contrast_se` summed the 25 terms of the delta-method quadratic
  form J'VJ with the built-in `sum()`. CPython ≥ 3.12 sums floats with compensation (Neumaier), CPython 3.11 left to right,
  so the recomputed `ATA-214.contrast_se` expectations differed in the last digit for two of the three classes
  (`0.04742054065673414` vs `…136`, `0.03605899693286196` vs `…195`) and the strict replay of the same archive was
  CONSISTENT on 3.11 and INCONSISTENT on 3.13. This breaks ATA-ARITH-1, which the adapter README declares for all scoring
  arithmetic ("the verdict is identical under Python 3.11 and 3.13").
- Existing convention evaluated first: `pf034c._seqsum` (ATA-ARITH-1: explicit left-to-right IEEE double summation,
  = CPython ≤ 3.11 `sum()`, version independent; already pinned by XVER-00 tests). Adopted unchanged: `_contrast_se` now
  calls `_seqsum` over the same generator in the same order (i outer, j inner), so every 0.8.0 claim written under 3.11
  (venv source pilot and the frozen controller's 3.11.1) is reproduced bit for bit, now on every interpreter. Contract
  file, reference values and tolerance (rel 2e-3, abs 1e-7) unchanged; no 45A-06 waiver of ATA-ARITH-1 is claimed.
- Independent computation (`ata01\probe.py`, stdlib only, run under 3.11.1 system, 3.11.1 venv and 3.13.9): exact rational
  quadratic form (`fractions.Fraction` of the same double J, V) + 60-digit square root. Left-to-right form vs exact:
  ≤ 2.5e-16 relative; compensated form vs exact: ≤ 1.4e-16; the application's SEs vs the exact recomputation:
  7.6e-10, 7.7e-10, 1.6e-9 relative — ~10^6 inside the contract tolerance. The convention does not change any verdict;
  it only makes the serialized expectation interpreter independent.
- Red / green (raw: `ata01\red_*_py313.json` — beta.1 code under 3.13: `code_equals_claim: false`;
  `ata01\green_*_py3{11,13}.json`, `*_venv.json` — 0.9.0 code: `true` for both Beta.1 archives `62e3453d` (source) and
  `f7421e21` (frozen) under all three interpreters). Beta.1 diag `final_evidence/adapter/diag/rev_py313.txt` is the
  original red (exit 3).
- Tests: `tests/test_b2_ata.py::test_beta1_ata_01_*` (4; red on beta.1: `red\red_beta1.txt`, 3 of them fail there,
  the exact-rational one passes on 3.11 by construction); `qa/ata_adapter/tests/test_v090.py::Arith090::*` (5: every
  built-in `sum()` in the controller is a reviewed integer count or exact-rational sum, `_contrast_se` calls `_seqsum`,
  bitwise loop and exact-rational accuracy, positive control seqsum ≠ compensated, identical on every
  `ATA_XVER_PYTHONS` interpreter); `test_v090.py::Legacy080::*` (replay of both Beta.1 archives CONSISTENT all-pass under
  3.11 and 3.13; **mutated-SE controls**: a compensated reviewer summation reproduces the Beta.1 symptom (INCONSISTENT,
  only ATA-214's `contract_checks.json`), a claimed SE one ulp off → INCONSISTENT with the recomputed verdict kept,
  the application SE ×1.01 → ATA-214 FAIL; **identity / manifest controls**: unpinned re-pack refused, tampered manifest
  digest refused, the 0.8.0 archive relabelled 0.9.0 with the current digest → application version mismatch, no pass);
  `test_xver.py::CurrentReplay::test_xver02_*`, `test_process_records.py::CurrentMutations::test_proc01_*` (the two
  original failures) on the fresh 0.9.0 archive.
- Frozen controller: must be rebuilt by the integrator (§8). It bundles CPython 3.11.1, where `sum()` = `_seqsum`
  anyway; the fix matters for source replays on ≥ 3.12 and for any future frozen runtime.

## 2. BETA1-ATA-02 — four stale tests

**Status: fixed pending verification.** Each adverse mutation now reaches its intended safeguard and asserts its named
reason (not an earlier, unrelated manifest check):

| Test | Beta.1 failure | Correction |
|---|---|---|
| `test_negative_controls.py::EvidenceControls::test_baseline_unmodified` | KeyError ATA-210: case inventory stopped at x16 | `CASES` = every case map incl. x17 / x18; asserts the inventory equals `IDS` (39) and the claimed summary order |
| `test_x16.py::CurrentArchive16::test_gui_cases_pass` | KeyError ATA-210: `x16gui.EVALUATORS` ends at ATA-209 | scores every `GUI_2XX` route through `adapter.evaluate_gui` (x16gui / x17gui ATA-210 / x18gui ATA-215); asserts each GUI_PASS with all checks PASS; ATA-209 no longer excluded |
| `test_xver.py::LegacyReplay::test_xver01_relabelled_legacy_archive_is_not_current_evidence` | expected the 1.6.0 label | three steps, each with its named reason, labels from `review.CONTRACT_VERSION`: adapter label only → contract-identity check; + current contract label / file digests → manifest-shape check (`run manifest fields differ`); + exact current manifest fields and digest → plan check (`run contract mismatch`), asserting the earlier checks did not fire |
| `test_process_records.py::CurrentMutations::test_w0d01_relabelled_as_older_adapter` | stopped at the manifest-shape check, never reached the process-record check | writes EXACTLY the 0.3.2 / 0.3.1 run-manifest fields (`review._M032`, `_M031`): (a) 0.3.2 shape labelled 0.3.1 → `other run-manifest fields`; (b) exact 0.3.1 shape → `have no process records` (and not the shape message); (c) positive control: same shape without process records → passes both and stops at the plan check |

`tests/test_b2_ata.py::test_beta1_ata_02_case_inventory_and_gui_dispatch_cover_the_plan` pins the inventories /
dispatch the four tests rely on (red on beta.1: `red\red_beta1.txt`). The other version-pinned adapter tests were
updated for 0.9.0 (`test_x143`, `test_x144`, `test_x15`, `test_x16`, `test_x17`, `test_x18`; legacy label lists).

## 3. Adapter 0.9.0 for the Beta.2 candidate

**Status: fixed pending verification.**

- `adapter.ADAPTER_VERSION = '0.9.0'`, `CANDIDATE_APP_VERSION = '1.4.0'`, `CANDIDATE_RULE['0.8.0'] = '1.4.0-beta.1'`
  (0.8.0 archives keep their historical rule), `IDS_18`, `GUI_2XX_18`, `gui_planned(c, '0.8.0')`.
- ATA-CONTRACT stays **1.8.0**: no contract file, row, tolerance or case map changed (pins in `test_v090.py`); the 39
  contract / refusal cases, 32 A3 routes, 55 anchors and the run-manifest fields (`_M090 = _M080`) are preserved. The only
  scoring-code change is the ATA-ARITH-1 summation (§1), which leaves every 0.8.0 recomputation bit-identical on 3.11.
  Mapping: adapter 0.9.0 / ATA-CONTRACT-1.8.0 = adapter 0.8.0 / ATA-CONTRACT-1.8.0 + ATA-ARITH-1 in x18 + candidate 1.4.0.
- `review.py`: `LEGACY['0.8.0']` (manifest `_M080`, digest `15df60b2…`, contract 1.8.0), `LEGACY_ARCHIVES` + the two Beta.1
  archives (`af64af26…` source `62e3453d`, `733162f5…` frozen `f7421e21`) + the genuine 0.6.0 interruption archive
  (`447a4cc0…`, §4), `_legacy_contract_ok` for 1.8.0, `CONTRACT_VERSION`, `_M090`.
- Runtime rule **unchanged and verified**: `CANDIDATE_INVENTORY_1.4.0-alpha.7`, pin `622b2490…`, 8844 files / 157
  packages (`test_v090.py::Pure090::test_runtime_rule_unchanged`), `r/packages.lock.json` = `BASELINE_LOCK_PIN` and
  byte-identical to c311f9b (`git diff c311f9b -- r/` empty); every 0.9.0 pilot verified 8844 runtime files of the
  Beta.1 portable runtime before any case. The pinned JSON is not relabelled.
- Kit: `StatExplore-1.4.0-ATA-Pilot-Kit`, QA program `StatExplore-1.4.0-portable.zip` (`build_kit.py`,
  `Run_ATA_Pilot.ps1`, `README_KIT.txt`, spec comment), adapter README v0.9.0 section.

## 4. Killed-worker evidence (both contracts)

**Status: fixed pending verification** (current contract: source-candidate archive now; frozen SR04 of the final build
by the integrator, §8). Archives, SHA-256 and how each was produced: `killed\README.md`, `killed\SHA256SUMS.txt`.

- **0.6.0 historical source-pilot contract (`ATA_KILLED_SOURCE_ZIP`)**: genuine run of the 0.6.0 controller at
  db03617 (digest `875d93c6…` printed before the run = `LEGACY['0.6.0']`), pinned worktree `wt060` made by `git.exe`
  (`mkpin.bat`, autocrlf=false, `r\library` junction), its own alpha.6 source as candidate, `--timeout 4`:
  `ATA_Pilot_20261209_021920_c7d24f2a.zip` (`447a4cc0…`), 9 A1 + 13 GUI workers killed. Pinned in
  `review.LEGACY_ARCHIVES`; `test_x16.py::InterruptedRun16` was rewritten for this contract: `--legacy` replay
  CONSISTENT, never all-pass, every killed case FAIL/BLOCKED "worker timeout" with no GUI; never current evidence;
  erasing the kill → refused by the pin, and behind the pin (in-process) INCONSISTENT with every erased case flagged.
  (The former skip condition `_current(KILLED)` required a *current* archive, so a 0.6.0 archive could never run.)
  An older genuine alpha.6 killed archive exists (`E:\sx_a6_work\ata\runs\killed_db14879`, `26fb217e…`); not used.
- **Current 0.9.0 contract (`ATA_CURRENT_KILLED`)**: genuine run of the 0.9.0 controller at f6694aa (pinned `wt090`)
  against the dee7c24 source (reports 1.4.0), `--timeout 3`: `ATA_Pilot_20261209_024715_ca263237.zip` (`c9cb2aab…`),
  12 A1 + 6 GUI workers killed, every non-pass a `timeout after 3 s` (checked: no MemoryError). Source mode: the tests
  that wanted a frozen archive (`test_xver.frozen_args` / `qa_sha_for`) now choose no QA pins for a SOURCE-mode archive
  of this adapter (the reviewer requires SOURCE mode exactly when no pins are given, so this does not weaken the review).
- Three earlier attempts were invalidated by Windows commit exhaustion (62/64 GB committed by other processes:
  MemoryError in controller / workers); kept as `runs\memfail*`, not used. Nothing was relabelled or edited.

## 5. JUnit consistency (393 vs 378) and evidence accounting

**Status: fixed pending verification** (cause established, validator added; original raw XML unchanged).

- Cause (inspection + controlled reproduction, not a guess): pytest 9.2 runs unittest `subTest` blocks as subtests;
  `_pytest/junitxml.py` `LogXML.pytest_runtest_logreport` counts every passing subtest "call" report through
  `append_pass` → `add_stats('passed')` but keeps ONE `<testcase>` per node id; the suite header is
  `tests = passed + failure + skipped + error`; the non-verbose console prints no subtest count. The Beta.1 configured
  run executed exactly two nodes with subTest loops, both passed: `test_negative_controls.py::EvidenceControls::
  test_nc18_unsafe_archive_entries` (11 names) and `test_x14.py::ArchiveControls::test_claimed_check_files_are_compared`
  (4 cases) = 15 = 393 − 378. Controls: in the no-env XML both nodes skipped and `tests=378` = elements; a synthetic
  reproduction (`junit_repro\`: 4 testcases, 3 passing subtests → `tests=7`, console "3 subtests passed" only with -v);
  a controlled re-execution of the two Beta.1 nodes from the read-only c311f9b tree (`junit\rerun_beta1_subtests.bat`)
  gave `tests=17` over 2 testcases with 11 + 4 SUBPASSED lines (one attempt hit a MemoryError in one subtest; kept as
  `junit\memfail_*`; see §7 for the clean rerun).
- Raw XML preserved unchanged (`docs/v1.4.0-beta.1/final_evidence/adapter/adapter_env.xml`, manifest row unchanged).
  The Beta.1 generator `make_adapter_evidence.py` (historical, not edited) copied the header without reconciling it and
  collapsed duplicate node ids silently in a dict.
- New validator `tools/ata_junit_reconcile.py` (stdlib; exit 0 ACCOUNTED / 1 REJECTED with named reasons): XML
  integrity and truncation, nested suite totals, unique per-node roster, one outcome per testcase, rerun records,
  header = console outcomes + accounted subtests (console "N subtests passed" or, for an archived non-verbose run, a
  declaration file with evidence), failed subtests (each needs a SUBFAILED line), collected count and optional
  `--collect-only` roster equality, EXIT= consistency, an individual justification for every skip and none for a
  non-skip, `--require-pass`. Per-node CSV + JSON outputs. Adverse evidence-accounting controls:
  `tests/test_b2_ata.py::test_beta1_junit_01_*` (positive control, failing-subtest accounting, 14 adverse mutations —
  doctored header tests / failures, removed / duplicate testcase, erased failure, truncated XML / console, edited
  console counts, unaccounted subtests, EXIT contradiction, rerun record, two outcomes, unjustified skip, nested
  totals — plus collection / stale-skip controls and the Beta.1 XML itself: REJECTED with "unaccounted difference 15"
  without the declaration; header reconciles with it; its six skips remain unjustified, as the Beta.1 HOLD said).
- New runner `tools/ata_configured/run_configured_suite.bat` (+ `env_template.bat`, `archive_hashes.py`, `skips.csv`,
  `frozen_pilots.bat`): ATA_* inventory with SHA-256, `--collect-only`, `pytest -v -rfEs` with JUnit and EXIT=, the
  stdlib reviewer modules directly under the second interpreter, reconciliation with `--require-pass`.

### Register rows citing failing adapter tests (for the integrator; I did not edit the register)

| Row | Beta.1 crosswalk | Beta.2 disposition |
|---|---|---|
| QUAL-03 (P3, CLOSED) | RESOLVED_WITH_FAILURE: 4 failed (xver02, proc01 = ATA-01; xver01_relabelled, w0d01 = ATA-02), 4 skipped (current killed) | failures corrected (§1, §2); the 4 killed tests run on the genuine 0.9.0 killed archive (§4); configured-run outcome §6. Recommend: map to BETA1-ATA-01/-02 and the 0.9.0 configured nodes; frozen re-confirmation after the integrator's kit run |
| EXT-A5-07 (P2, CORRECTED_PENDING_VERIFICATION) | RESOLVED_WITH_FAILURE: 6 failed, 7 skipped of 392 (adapter suite + test_a6_ata) | the 6 failures were not runtime-rule defects (ATA-01 / ATA-02); runtime rule verified unchanged (§3); `tests/test_a6_ata.py::test_ext_a5_07_*` updated for 0.9.0 and pass; skips now covered (§4, §6) |
| ATA-0.6.0 (capability) | whole suite cited: 6 failed / 6 skipped | 0.6.0 archives replay `--legacy` (incl. the new genuine 0.6.0 interruption archive, `test_x16.py::InterruptedRun16`, `test_x17.py::Legacy060`) |
| ATA-0.8.0 (capability) | whole suite cited: 6 failed / 6 skipped | superseded as current by ATA-0.9.0 (new capability row needed: "Testing adapter for beta.2 (ATA-CONTRACT-1.8.0 unchanged, candidate 1.4.0, ATA-ARITH-1 in x18)"); 0.8.0 archives replay `--legacy` (`test_v090.py::Legacy080`) |

## 6. Complete configured adapter suite (developer run against the current SOURCE candidate)

**Status: verified on the source candidate; frozen re-run pending (integrator, §8).**

Run `configured\run2\` = `tools\ata_configured\run_configured_suite.bat env_b2_source.bat configured\run2 wt090d`
(pinned tree 455302c, controller digest `bba787b8…`, candidate source dee7c24 `src` reporting 1.4.0, candidate R runtime =
Beta.1 portable runtime, every ATA_* variable set incl. both killed contracts and `ATA_LEGACY80_ZIPS`; inputs and their
SHA-256 in `archives_sha256.txt`):

- pytest (CPython 3.11.1 venv, `-v`): **394 collected, 394 passed, 0 failed, 0 skipped, 15 subtests passed**, EXIT=0,
  29 min. Reviewer subprocesses on CPython 3.11.1 and 3.13.9 (`ATA_XVER_PYTHONS`). All 378 Beta.1 nodes retained (none
  missing; + 16 `test_v090.py` nodes); 62 / 62 `test_nc*` nodes passed. JUnit header `tests=409` = 394 + 15 subtests:
  **ACCOUNTED** by `tools/ata_junit_reconcile.py --require-pass` with the collection list (no skip to justify;
  `tools/ata_configured/skips.csv` is empty). Per-node outcomes: `configured\run2\nodes.csv`; `recon.json`.
- CPython 3.13.9 directly (stdlib-only reviewer modules `test_adapter`, `test_xver`, `test_process_records`,
  `test_v090` under `unittest`): **114 run, 114 OK, 0 skipped** (`py313_unittest.txt`). The other modules need
  numpy / PySide6 / the worker modules, which the embeddable 3.13 runtime does not have (no dependency was installed);
  their reviewer arithmetic is exercised on 3.13 through the spawned reviewer.
- Not covered by this developer run (the inputs do not exist yet): the frozen controller as a further runtime
  (`ATA_FROZEN_CONTROLLER` unset: the 0.8.0 kit controller cannot review 0.9.0 archives), a FROZEN current archive and
  frozen SR04 archive (`ATA_CURRENT_ARCHIVE` / `ATA_CURRENT_KILLED` are source-mode archives here). These are not
  skips (the tests ran on the source archives); they are the frozen re-run of §8.
- First attempt `configured\py311_run1\` (pinned a327524): 391 passed, 3 failed — all three test defects of my own new
  code (pin choice for source-mode archives in `test_xver.review` / `frozen_args`; the tampered-manifest control hit the
  archive pin first; the relabelled-0.8.0 control expected a return instead of the checks.json refusal); corrected in
  455302c, re-run above. Its 3.13 step failed to import (embeddable `._pth` ignores the cwd) — runner fixed.
- NC14 dedicated workflow tests (`tests/test_v136.py::test_partial_bootstrap_chunks_and_budget_inside_a_chunk`,
  `::test_cancelled_validation_replays_committed_scope…`) are in the source suite and untouched by this workstream.

## 7. Other runs

- `tests/test_b2_ata.py` + `test_a6_ata.py` + `test_a7_acceptance.py` + `test_ata_pilot.py` +
  `test_alpha3_ata_x14_fixes.py`: 117 passed, 1 skipped (`test_a6_ata.py:72` needs ATA_CANDIDATE_PORTABLE_DIR /
  ATA_PORTABLE_ZIP; its content is covered by the configured run) (`main1.txt`); `test_pb_acceptance.py -k ata`: 1 passed.
- Red on beta.1 (`red\red_beta1.txt`, beta.1 adapter via `ATA_ADAPTER_ROOT=E:\sx_pb_bld\qa\ata_adapter`): 4 failed
  (the three BETA1-ATA-01 tests that can fail on beta.1 + the ATA-02 inventory/dispatch test), 17 passed, 1 skipped.
- JUnit controlled re-execution of the two Beta.1 subTest nodes from c311f9b (`junit\beta1_subtest_rerun.*`): 2 passed,
  15 subtests passed (11 + 4 SUBPASSED lines), header `tests=17`; ACCOUNTED by the validator.

## 8. Integrator: rebuild and rerun against the final frozen candidate

1. In the pinned final build tree: `python qa\ata_adapter\launcher\build_kit.py --qa-dir <dist>\StatExplore --out <kitdir>`
   (frozen ATA_Controller.exe bundles the 0.9.0 controller digest; check `Controller digest:` = the tree's
   `controller_digest()`; `RELEASE_HASHES.txt` gives the QA pins). Then `python qa\ata_adapter\reference\runtime\
   build_inventory.py <dist>\StatExplore` must print `622b2490…` (else: new rule, never overwrite the alpha.7 JSON).
2. `tools\ata_configured\frozen_pilots.bat <tree> <dist>\StatExplore <kitdir> <out> <venv python>`: frozen normal pilot
   (real display) and the frozen SR04 killed pilot (`--timeout 3`); check every killed-run non-pass is a timeout.
3. Also a candidate-source pilot of the final tree (as `E:\sx_b2_work\ata\runpilot.bat <tree> <out> 600`) for
   `ATA_EVIDENCE_ZIP` (tests x14–x18 and the negative controls use a source archive).
4. Copy `tools\ata_configured\env_template.bat`, fill in (frozen archive + QA pins, frozen killed, kit controller as
   `ATA_FROZEN_CONTROLLER`, final portable / src, `ATA_KILLED_SOURCE_ZIP` = `447a4cc0…` archive), then
   `tools\ata_configured\run_configured_suite.bat <env.bat> <out> <tree>`; it exits 0 only when the reconciliation is
   ACCOUNTED with no failure and every skip justified (`skips.csv`).

## Functions / files touched outside the obvious area (merge risk)

- `tests/test_a6_ata.py::test_ext_a5_07_new_contract_identity_and_versions` (adapter version pin 0.8.0 → 0.9.0).
- `tests/test_a7_acceptance.py::test_ata_080_identity_preserves_070` (current pins moved to 0.9.0 / test_v090).
- New: `tests/test_b2_ata.py`, `tools/ata_junit_reconcile.py`, `tools/ata_configured/*`.
- No application source changed (`src/` untouched; worker copies `src/statexplore/ata_pilot.py` / `ata_gui.py` unchanged).

## Noticed in other workstreams' areas (not changed)

- `tests/test_pb_acceptance.py:36` asserts `__version__ == "1.4.0-beta.1"` and line 39 the beta.1 installer names; stale
  since dee7c24 (version 1.4.0). Owner: integrator / kit workstream.
