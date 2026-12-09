# Workstream KIT: v1.4.0-beta.2 acceptance kit SX-ACC-1.4.0b2-1 (case B2)

Branch `b2/kit`, based on `dev/beta2` 120cf45 (the merged ISO / VAL / STAT / HIST corrections).

The directive asks for frozen evidence of the corrections, not only source tests (§3: "execute actual frozen routes
where possible, demonstrate predecessor failure and corrected success, include positive controls"; §11: "use
deterministic GUI triggers for race defects"). Case B2 runs the corrections inside the application that runs the kit.
For a kit run that application is the frozen `StatExplore.exe`. The integrator builds the executable and runs the full
kit on the portable.

## Contract

`SX-ACC-1.4.0b2-1` keeps `SX-ACC-1.4.0b1-1` unchanged and adds case B2.

- Every b1-1 case, check id, measurement and pin is unchanged. The digest of the tables without B2 equals the b1-1
  digest at 120cf45 (`71e10036…`). Through it, the a7-1, a6-1 and a5-1 digests are unchanged too.
- B2 adds 31 checks and no measurement. The total is 307 checks and 12 measurements.
- B2 adds 10 generated synthetic fixtures (`b2_*.csv`), pinned in `GENERATED_FIXTURES`. `CASE_FIXTURES["B2"]` is empty.
  The ten official pinned fixtures are unchanged.
- No inherited check was changed or versioned. On this tree, cases A7, B1 and B2 pass together (see Evidence).

Files:

| File | Change |
|---|---|
| `src/statexplore/acceptance/cases_b2.py` | New: case B2, its deterministic GUI harness, fixture generators and oracles |
| `src/statexplore/acceptance/contract.py` | Contract version, B2 inventory, B2 generated pins, case order |
| `src/statexplore/acceptance/cases.py` | Registers B2 |
| `packaging/acceptance_kit/README.md`, `Run_Acceptance.cmd`, `Run_Acceptance.ps1` | Name the 1.4.0 / beta.2 candidate and the b2-1 contract |

## Deterministic replay technique (frozen-safe, in-process)

The harness lives in `cases_b2.py`; it needs no pytest and no test utilities.

1. `_Gate` wraps `gui.main_window.import_file` with a per-request barrier. This is the function the real `import_path`
   runs on the real `AppState.run_io` thread pool. It is the in-process equivalent of `tests/b2_iso_util.ImportGate`.
2. `_Script` runs its steps from a QTimer that keeps firing inside the real modal `exec()`. Inside the dialog a step
   releases the import, waits until the queued `_imported` completion has really replaced the project, and only then
   answers the dialog.
3. `_Watch` rejects and logs any dialog that no step expects, so a route fails instead of hanging.

What stays real and what is recorded:

- Real: the CSV options dialog, `QMessageBox.question`, `QFileDialog`, `CompareDialog` and the historical-view box.
- Recorded instead of shown: final notices (`information` / `warning`).
- Recorded, never executed silently: worker submissions (`AppState.run_r`) and search launches (`engine.execute`).
- Where a real fit is the positive control, the recorded request is executed on the case's real R session.
- Unhandled exceptions in slots are captured through `sys.excepthook`.

The R warm-up of the kit's windows is switched off, as in the ISO tests.

## Items covered (31 checks)

| ID | Check ids | What is checked (positive and negative) |
|---|---|---|
| BETA1-AUD-01 | `B2.aud01.switch_refused`, `.same_project_change_refused`, `.positive_real_fit`, `.delayed_dropped` | Import released inside the real Compare dialog (B with other values; A's own file again, same values, new identity), then Fit and compare. Expected: nothing submitted, nothing added, revision / dirty unchanged, "was not started". Also: same-project change refused; one real comparison recorded in A (control); a late completion is not recorded. |
| BETA1-AUD-02 | `B2.aud02.large_switch_refused`, `.restart_switch_refused`, `.positive` | Real "Large search" question with a real space of 1,149,016 models (32 candidates, default maximum of 6 predictors). Yes / No after a switch: nothing launched, nothing added. "New search from this one", Yes after a switch: nothing launched, parent fingerprint unchanged. Controls: launched once on A's data, with A's run as parent. |
| BETA1-AUD-03 | `B2.aud03.positive_export`, `.switch_refused`, `.no_retarget` | Real search plus two real holdout validations. Exports with consent Yes / No: exact record / search / data identity, no partial folder. Switch inside the folder dialog or the consent question: folder empty, "Nothing was exported", no unhandled error. A same-project record completing inside the dialog: the chosen record is still exported. |
| BETA1-AUD-04 | `B2.aud04.clean_import_opens`, `.edit_cancel_keeps`, `.edit_save_then_opens`, `.newest_wins` | Clean import opens without a prompt (control). Edits during the import (result + metadata; model) get the renewed "Import finished" prompt: Cancel keeps A with the edits and A.sxp is unchanged on disk; Save writes the edit (A.sxp reopened) and then opens B. With two imports in flight, the newest wins in both completion orders. |
| BETA1-AUD-06 | `B2.aud06.explicit_kept`, `.coding_cleared`, `.fitted_event_b` | Explicit event "No" in A: fitted, equals minus the "Yes" fit (independent NumPy ML; control). Invalid editor, then switch to B (same categories) or C (same outcome name, other categories): default coding, no origin; a multinomial reference of A is cleared. The fit in B models "Yes" (event null, `sx_lv[2]`, interaction = independent ML fit; the carried "No" would give the opposite sign). |
| Systemic audit (HIGH) | `B2.sys.console_import`, `B2.sys.discovery_candidate` | R Console "Import resulting dataset" after a switch: nothing imported, B unchanged, "Nothing was imported"; control: imported. Discovery "Refit the original" (historical-view question) and "Visualize Model" after a switch: nothing fitted, "Nothing was done"; control: one fit submitted. |
| BETA1-AUD-05 | `B2.aud05.record_status`, `.manifest_status`, `.replay_status`, `.status_tamper_fails`, `.binary_contrast` | Real multinomial validation (B = 5): disclosed before the run, record / draws / stability UNAVAILABLE, never n_coef 0, no NaN cells. Manifest / status file / no per-coefficient files. Fresh-Rscript replay: NOT APPLICABLE row, declaration PASS, no identity check, supported checks PASS. Status file altered: named FAIL. Binary logistic contrast: real per-coefficient rows, medians recomputed. |
| B2-STAT-D01 | `B2.stat.d01_label` | 2 x 2 with the Monte Carlo option: labelled exact, p = exact enumeration (own code). 3 x 3 control: labelled Monte Carlo (100,000, seed), within 5 SE of the exact p; the exact option equals enumeration. |
| B2-STAT-D02 | `B2.stat.d02_failed_draws` | Binary X with 3 ones in 20 rows, B = 300, seed 5: 10 failed / 290 valid. These equal matched draws: indices from a fresh R, own least squares, rank check. SD and CI agree (rel 1e-6); status warning; disclosed. Continuous-X control: 0 failed, status ok. |
| B2-STAT-D04 | `B2.stat.d04_fpc_runs`, `.d04_fpc_refused`, `.d04_coded_weight` | FPC as a categorical-coded count, a continuous count and a fraction: each runs and equals an own Taylor FPC variance and a fresh-R `survey` reference (atol 2e-9 / rtol 2e-6); design df = 9. FPC varying within a stratum, mixed, or zero: `survey.design.fpc_invalid` with 0 worker requests. A categorical-coded numeric weight equals the own and fresh-R values. |
| B2-HIST-D01 | `B2.hist.d01_stale_cleanup` | Real `Project.save`. A folder `tmp000.sxp.tmp` and a read-only stale temp do not stop the cleaning, and every other stale temp is removed. Fresh, 23.5 h old, other-named and other-folder files are kept. |

Not replayed in B2, to keep the runtime short (all are covered by source tests on the real window):

- **AUD-04:** import failure, close during import, a change inside the options dialog / renewed question.
- **AUD-06:** the Model Comparison reference-category route (unchanged code; it passes on beta.1).
- **Systemic audit:** the MED / LOW rows of `CONTEXT_AUDIT_INVENTORY`.

## Tests

| Test | Checks |
|---|---|
| New `tests/test_b2_kit.py` (9 nodes) | Candidate version 1.4.0 / beta.2 (successor of the beta.1 version test); b2-1 identity with the b1-1 / a7-1 / a6-1 / a5-1 digests unchanged and B2 additive; B2 inventory = case source; generated fixtures = pins, with their designed properties; independent Fisher enumeration vs SciPy; kit texts; red pin; the case passes on this tree; two monkeypatch red controls (beta.1 `clean_stale_temps`, no FPC check) that fail exactly their check |
| `tests/test_pb_acceptance.py` | `test_candidate_version_is_beta_1` keeps its historical meaning: the beta.1 identity is recorded in its guide, and the tree may report beta.1 or the 1.4.0 / beta.2 successor. b1 identity and texts tests exclude B2. |
| `tests/test_a5_acceptance.py`, `test_a6_ata.py`, `test_a7_acceptance.py`, `test_v140a1.py` | B2 excluded from the inherited digests and counts (307 total), same pattern as the earlier cycles |

Commands and results:

| Command | Result |
|---|---|
| `t_kit.bat b2kit tests\test_b2_kit.py -p no:randomly` | 9 passed (`E:\sx_b2_work\kit\t_b2_kit.out`) |
| `pt.bat` with `test_pb_acceptance`, `test_a5_acceptance`, `test_a7_acceptance`, `test_a6_ata`, `test_v140a1`, `-m "not r"` | 76 passed, 1 skipped (portable not set) (`t_kit_old.out`) |
| `test_v136.py -k acceptance` | 2 passed (`t_v136.out`) |

The R-marked B1 tests of `test_pb_acceptance.py` were not rerun: B1 is unchanged, and it passed in the A7 + B1 + B2 kit
run below.

## Evidence (scratch `E:\sx_b2_work\kit\`)

**Green from source, through the real harness.** `acc_b2.bat` runs
`python -m statexplore --acceptance --fixtures E:\sx_a5_work\ata\kitfx --out E:\sx_b2_work\kit\acc`.

| Run | Result | Evidence |
|---|---|---|
| `--only B2` | PASS 31 / 31, 46 s | `green_b2_source_harness.out`, `acc\StatExplore_v1.4.0_Acceptance_Results_20261209_035438_283.zip` |
| `--only A7,B1,B2 --quick` | PASS 75 / 75 (A7 14 s, B1 32 s, B2 43 s) | `acc_a7b1b2.out`, `acc\…_034434_417.zip` |

**Red on beta.1.** `redb2.bat` loads the identical `cases_b2.py` into the beta.1 tree's `statexplore.acceptance` with
`PYTHONPATH=E:\sx_pb_bld\src` (c311f9b). The SHA-256 of `red\cases_b2.py` equals the committed file. The step timeout is
12 s. Output: `red\red_b2_beta1.out` (first line `statexplore from E:\sx_pb_bld\src\statexplore 1.4.0-beta.1`) and
`red\run\run.log`.

Result: 24 FAIL, 7 PASS. The 7 that pass are the positive controls whose behaviour did not change: fixtures,
`aud01.positive_real_fit`, `aud01.delayed_dropped`, `aud02.positive`, `aud03.positive_export`,
`aud04.clean_import_opens`, `aud06.explicit_kept`. The failures:

| ID | Beta.1 behaviour |
|---|---|
| AUD-01 | A fit was submitted after the switch; same for the data change |
| AUD-02 | B received A's search / lineage, and it was launched |
| AUD-03 | Unhandled `AttributeError` in the slot, no refusal shown; the export was retargeted to the newly shown record |
| AUD-04 | No renewed prompt and A was replaced; "older finishes first" opened the stale older import |
| AUD-06 | "No" was carried into B and C, and the reference into B; the fit in B used `== "No"` |
| Console | A's x10 imported into the new project |
| Discovery | A refit submitted after the switch; Visualize went on into B's historical-view question |
| AUD-05 | n_coef 0, NaN cells, no disclosure, no status file; the replay credited the identity check over zero records |
| D01 | 2 x 2 labelled Monte Carlo |
| D02 | No failed-draw count; SD / CI differ from the matched draws |
| D04 | Categorical-coded FPC and weight failed; invalid FPC accepted |
| HIST-D01 | 4 stale temps left |

Two red results only show that the predecessor has no explicit declaration (a correctness part of AUD-05):
`aud05.binary_contrast` (its per-coefficient rows exist on beta.1) and `aud05.status_tamper_fails` (no status file to
alter).

Helper scripts: `scr\runb2.py` (runs B2 or selected steps directly; `SX_B2_CASE_FILE` / `SX_B2_PINS` for the red run),
`scr\fx.py`, `scr\dig.py` (contract digests), `runb2.bat`, `redb2.bat`, `acc_b2.bat`, `pt.bat`.

## Status

| Item | Status | Rationale |
|---|---|---|
| Case B2 / SX-ACC-1.4.0b2-1 | fixed pending verification | Green from source; red on beta.1. The frozen run is the integrator's. |
| Version test successor | fixed pending verification | `__version__` 1.4.0 / `__candidate__` beta.2 are pinned. `pyproject.toml` (1.4.0b1) and `packaging/statexplore.iss` (1.4.0-beta.1) are still beta.1 and are not asserted: they are the integrator's version files. |

## Functions touched outside this workstream's obvious area

None in application code. The test edits are limited to contract-version / count pins in `test_pb_acceptance.py`,
`test_a5_acceptance.py`, `test_a6_ata.py`, `test_a7_acceptance.py` and `test_v140a1.py`.

## For the integrator

- `tools/make_acceptance_kit.py` refuses to build without exactly one `docs/*/manual_acceptance_v1.4.0.md`. That guide
  is not written here. The kit README and `summary.md` refer to it (owner physical steps, directive §10.5 / §11).
- The kit name becomes `StatExplore-1.4.0-Acceptance-Kit`, and the evidence ZIP is
  `StatExplore_v1.4.0_Acceptance_Results_<stamp>.zip`.
- Version files `pyproject.toml` / `statexplore.iss` are still at beta.1. Add their pins to
  `test_candidate_version_is_1_4_0_candidate_beta_2` when they change.
- The harness needs no environment variable. `SX_B2_STEP_TIMEOUT` (default 45 s) only shortens red runs.
