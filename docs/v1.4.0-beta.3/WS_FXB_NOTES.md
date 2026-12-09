# Workstream FXB — corrections for the beta.3 internal audit

Branch `b3/fxb` (base ad0010f, the audited commit). Audit report: `E:\sx_b3_work\aud\BETA3_INTERNAL_AUDIT_REPORT.md`.
Scope: BETA3-AUD-03, -04, -05, -07, -08, -09, -10, -11, -13. BETA3-AUD-01 / -02 / -06 / -12 belong to workstream FXA; in
the registers they are rows `BETA3-AUD-*` with status OPEN until the integrator merges FXA and sets their status.
Raw outputs are in `E:\sx_b3_work\fxb\` (private scratch). "Red" = the new test run against the audited code (ad0010f
extracted to `E:\sx_b3_work\fxb\base` / `base_full`), or, for the GUI guards, against a mutant without the guard.

## BETA3-AUD-03 (P3) — current-run per-parent subtest split not verified

- **Red.** Auditor's `adv_reconcile.py` cases 02 / 03 / 09 (ACCOUNTED with a re-attributed record). Mine:
  `red_evid_ad0010f.out` — with the options the audited runner passes, a real pytest run whose record puts all 5
  subtests under one parent, under the parent without a loop, or swaps the split is ACCOUNTED; the real beta.2 run2
  (as a current run) with all 15 under nc18, or 4 / 11, is ACCOUNTED.
- **Fix.**
  - `tools/ata_configured/subtest_declaration.py` (new): derives the expected per-parent split from the TESTED tree's
    source with `ast` (each `self.subTest` / `subtests.test` times the literal iterations of its enclosing `for` loops;
    a non-literal loop is refused, never guessed). Current adapter source: nc18 = 11, x14 = 4.
  - `run_configured_suite.bat`: writes `subtests_expected.csv` for `%TREE%` and passes
    `--subtests ... --require-subtest-declaration` (a declaration that cannot be derived rejects the run).
  - `tools/ata_junit_reconcile.py`: `require_declaration`; the split is compared parent by parent ("per-parent split
    does not match the declaration"); a passed parent must match exactly, a failed / error parent may have fewer, a
    skipped / xfailed parent none; record / log / declaration node ids are matched to testcases by FULL path (`Roster`),
    never by file name (auditor case 05); a record with duplicate JSON keys is rejected (case 30).
- **Green.** `tests/test_b3_fxb.py::test_beta3_aud_03_*` (5 tests) — `green_evid.out`; `tests/test_b3_evid.py` 22 passed
  (the end-to-end runner test now also asserts `expected_subtests_per_parent` and `subtests_expected.csv`).
- **Status:** fixed pending verification. The final configured run (integrator) uses the new runner.

## BETA3-AUD-04 (P3) — crosswalk rows "executed and passed at PENDING", every row COVERED while PENDING

- **Red.** `red_docs_ad0010f.out`: `test_b3_docs_no_row_is_covered_before_its_final_evidence` fails on the audited
  outputs (COVERED rows; 21 rows "executed and passed at PENDING").
- **Fix** (`docs/v1.4.0-beta.3/make_registers.py`, outputs regenerated): `Evidence.pending()` — while FINAL_COMMIT or
  the suite / kit / ATA node files are not imported, a row that would be COVERED is `PENDING_FINAL_EVIDENCE` with the
  reason "COVERED only once the named evidence is executed and passes at the final commit"; adapter ids
  (`qa/ata_adapter/...`) are checked against the configured ATA node list once imported; a row with nothing checkable
  reads "PENDING: no checkable named evidence". Integrator constants untouched (all PENDING). Now: 213
  PENDING_FINAL_EVIDENCE, 3 NOT_IN_V1_4_SCOPE, 2 PENDING (G25 / G27 integrator parameters) of 218 rows.
- **Green.** `tests/test_b3_docs.py` 8 passed (`green_test_b3_docs.out`).
- **Status:** fixed pending verification.

## BETA3-AUD-05 (P3) — stale / premature register rows; no gate row

- **Fix.** README state derived from README.md (`readme_state()`; the integrator constant README_STATUS still wins when
  "done"): B3-DOC-README is now CORRECTED_PENDING_VERIFICATION with a past-tense summary ("at c87f3f9 README named
  beta.2"); B3-REQ-E2 is OPEN while `final_evidence/`, `audit/`, suite counts or the ATA run are missing (named);
  B3-REQ-E5 is OPEN until FINAL_COMMIT exists (was PRESERVED); new derived row **B3-REQ-G1** "No material open P0-P2, no
  unapproved P3, no mandatory coverage gaps", computed from the defect register (OPEN rows by severity;
  ACCEPTED_DECISION = owner-approved) and the crosswalks — currently OPEN: open P3 = AUD23-05, BETA3-AUD-01, -02, -06;
  213 rows pending final evidence. The STALE_PLACEHOLDER_REVIEW scan commit (c87f3f9) is recorded in every B3-DOC row
  and in B3-REQ-E4 (the CSV itself, an EVID input, is unchanged). The beta.3 internal-audit findings are register rows
  BETA3-AUD-01 … -13 (FXA's four OPEN).
- **Red / green.** `test_b3_docs_gate_row_is_derived_from_the_registers`: red (no B3-REQ-G1) / green.
- **Status:** fixed pending verification.

## BETA3-AUD-08 (P3) — "COVERED only with named evidence" checked 4 rows

- **Fix.** `test_b3_docs_every_cited_id_exists` replaces the 4-row guard: every test node (tests/ and
  qa/ata_adapter/tests/, file + every `::` part, `*` as prefix), every kit check / measurement id (contract INVENTORY +
  MEASUREMENTS, `*` as prefix) and every repository path in all eight CSVs must exist (non-vacuous: > 1,500 nodes,
  > 300 kit ids, > 200 paths). A carried historical field may cite a missing item only with an erratum (`ERRATA` in
  the generator, text in `beta3_rationale`; historical fields stay byte for byte) whose replacement exists. Errata:
  W1-AUD-11 (`docs/v1.4.0-alpha.3/evidence/full_suite_fc01c93_summary.txt` -> `.../superseded_fc01c93/...`) and A7-D02
  (`..._through_power` -> `..._through_power_only`; found by the new guard, missed by the audit's prefix match).
- **Red.** On ad0010f the new guard fails with exactly those two citations (`red_docs_ad0010f.out`). **Green:** 8 passed.
- **Status:** fixed pending verification.

## BETA3-AUD-07 (P3) — two B3-ISO-01 guards never fired

- **Tests.** `tests/test_b3_iso.py::test_beta3_aud_07_code_window_guards_before_dialog_and_after_question`
  `[save_r_switch_while_window_open]` (switch while the code window is open, then "Save as .R": withdrawn note, the
  file dialog is NOT opened, nothing written) and `[bundle_switch_inside_data_question]` (folder chosen, the real
  background import released inside "Include the data?", Yes answered after the switch: nothing written). Real
  MainWindow, real Welch fit, real CodeDialog.exec(), ImportGate, `click()`; positive controls write the files.
- **Mutation evidence:** see "Mutation results" below.
- **Status:** fixed pending verification (tests only; no product change).

## BETA3-AUD-09 (P4) — S-13 guard halves not distinguished

- **Test.** `tests/test_b3_iso.py::test_beta3_aud_09_s13_context_half_stops_the_drawing_with_generation_unchanged`:
  Generate in A (versions request), the real background import opens B, the page's `generation` is then held at the
  request's value (as a page whose own invalidation did not run), the late completion draws nothing. Positive control:
  `tests/test_b3_iso.py::test_s13_studio_versions_completion_positive_control_draws_once`.
- **Mutation evidence:** see below.
- **Status:** fixed pending verification (test only).

## Mutation results (BETA3-AUD-07 / -09)

Each guard removed in place in the worktree (restored with `git checkout` after each run; script
`E:\sx_b3_work\fxb\mutrun.sh`), then the whole `tests/test_b3_iso.py` (13 tests) run:

| Mutant | Guard removed | Result | Raw |
|---|---|---|---|
| m1 | `eda.py` `_save_r`: `if self._withdrawn(): return` before the file dialog | 1 failed (`aud_07[save_r_switch_while_window_open]`: "the file dialog was opened for a withdrawn code window"), 12 passed | `mut_m1.out` |
| m2 | `eda.py` `_save`: `or self._withdrawn()` after the include-data question | 1 failed (`aud_07[bundle_switch_inside_data_question]`: the previous project's script / data written), 12 passed | `mut_m2.out` |
| m3 | `studio.py` `_got_versions`: `or not self.state.is_current(ctx)` | 1 failed (`aud_09`: a drawing submitted for the previous project), 12 passed | `mut_m3.out` |

Each mutant is caught by exactly the new test and by no earlier one (confirming the audit). Unmodified tree: 13 passed
(`green_test_b3_iso.out`); repeated 7x for the B3-ISO-01 / AUD-07 subset: 5/5 each (`rep2_iso_*.out`).

**Harness flake found and fixed (tests only).** The bundle positive controls (the existing
`test_b3_iso_01...[bundle_*]` and the new route) failed intermittently (about 1 in 3 runs on a loaded machine;
`rep_iso_*.out`): between the folder dialog and the include-data question the code window is briefly the active modal
widget again, the script's "close" step fired there, and the question returned without the scripted Yes (bundle
written without data, then a 50 s watchdog). The close step now waits until the responder has answered every
expected dialog (`_closable`). The new tests live in `tests/test_b3_iso.py` (same fixtures; a separate module that
imported them showed the same flake before the cause was found).

## BETA3-AUD-10 (P4) — validation verifier gaps

- **Red.** `red_val_ad0010f.out` (4 failed): cap raised so that denied = 1 with used 5 < cap 50 verified;
  `verify_boot_roster` with denied NaN / -1 / 0.5 gave no finding.
- **Fix** (`src/statexplore/discovery/partition.py`): `_verify_ledger_and_budget` — refused fits require `used == cap`;
  per committed chunk, a refused fit requires the chunk to have used its whole `remaining_before`; a budget-stopped
  part without the fit-budget block is a finding. `verify_boot_roster` — a budget draw needs an exact positive refused
  count (`_count`). A fully consistent relabelling (every place edited) stays the replay's to detect (as disclosed;
  unchanged).
- **Green / no false refusal.** `test_b3_fxb.py -k aud_10` 6 passed; test_b3_val 27, test_b2_val 27, test_a6_val 62,
  test_a7_valid 50, test_pb_val 23, test_v136 64 passed (genuine and historical records verify).
- **Status:** fixed pending verification.

## BETA3-AUD-11 (P4) — tool gaps

| Item | Fix | Test |
|---|---|---|
| verbose beta.2 archives got the unnamed status "TOTAL VERIFIED, PER-PARENT UNVERIFIABLE" | status `UNVERIFIABLE` (the request's term) + `subtest_unverifiable_scope` = per-parent split; total still verified | test_b3_evid (updated) |
| zero-testcase XML ACCOUNTED | REJECTED "no testcase" | `test_beta3_aud_11_zero_test_run_is_not_evidence` |
| xfailed testcase refused; plugin writes `xfailed`, which the reconciler rejected | outcome `xfailed` (console "xfailed" / XFAIL, header skipped), justified by its reason or skips.csv; subtest xfail accounted | `test_beta3_aud_11_valid_real_runs_are_accounted` (real pytest 9) |
| repeated subTest descriptions refused | plugin numbers repeats `#2`, `#3` (ids unique; a duplicated record row is still rejected) | same |
| `)` / `[msg]` in a failed description | SUBFAILED patterns take any description | same |
| same file name in two folders | node ids keep sub-folders; matching by full path | `test_beta3_aud_11_same_file_name_in_two_folders` |
| sanitizer missed the bare user name (pytest-of-, /home/, e-mail, Documents and Settings, 8.3 short name) | USERNAME from the environment replaced as a whole word + its 8.3 form; the scanner fails on any remaining whole-word USERNAME / COMPUTERNAME | `test_beta3_aud_11_sanitizer_removes_the_user_name_outside_profile_paths` (synthetic identity) |
| aud23_03 SHA256SUMS omitted `beta2_source_rerun_results.json` | line added; test asserts the list equals the folder | `test_beta3_aud_11_sha256sums_cover_every_aud23_03_input` |
| `run_aud23_03.py` documented `--probe` / `--self-check` | docstring corrected | `test_beta3_aud_11_runner_hygiene_and_documented_options` |
| runner: PYTHONPATH = whole tools folder; stale subtests.json kept | earlier outputs deleted before the run; only a private copy of the plugin on PYTHONPATH | same |

The auditor's reproductions rerun on the fixed tools: `adv_reconcile_after.out` and `san2_after` (via
`adv_sanitize2_fxb.py`): no silent leak remains (non-ASCII / other users' names / URL-encoded paths still fail loudly,
exit 1). Red: `red_evid_ad0010f.out`. The published sanitized files were not regenerated (the audit found them clean).
**Status:** fixed pending verification.

## BETA3-AUD-13 (P4) — stale statements

- Fixed: README.md:44 (AUD23-03: beta.2 source 11/11; the final-source rerun is release evidence);
  `qa/ata_adapter/README.md:3-5` (current candidate beta.3) and its beta.3 paragraph (new status / declaration);
  `qa/ata_adapter/launcher/README_KIT.txt` lines 1, 4-5, 31, 41 (Beta.3 candidate); `packaging/acceptance_kit/README.md`
  B3 row (`kind script-R`, the kind case B3 records); release notes: summary row "AUD23-03 kept and rerun", §6 (new
  reconciler rules) and "Registers and crosswalks" (no longer claims COVERED). `{{PENDING}}` placeholders left.
- Not changed (reasons): `core/registry.py:688` (`car` as a C42 package) — D03 area next to FXA's AUD-02 registry
  text, left to FXA / integrator to avoid a conflict; `WS_KIT_NOTES.md:166-173` (historical workstream notes) and
  `tasks/todo.md` (integrator); `defect_register:281` BETA2-AUD-05 severity "P3" is a carried beta.2 field kept byte
  for byte — its beta3_rationale states the P4 reclassification; `Run_ATA_Pilot.ps1:1` comment still says "Beta.2 kit"
  (not cited by the audit; left for the integrator's kit rebuild).
- **Status:** fixed pending verification (listed exceptions: known open, integrator / FXA).

## Functions touched outside the obvious area (merge risk)

- `tools/ata_junit_reconcile.py`: `node_id`, `parse_console`, `read_subtest_record`, the body of `reconcile` after the
  integrity checks (new `Roster`), `main` (new flag). Output: `subtest_status` of registered verbose archives is now
  `UNVERIFIABLE`; new keys `subtest_unverifiable_scope`, `expected_subtests_per_parent`.
- `tools/ata_configured/run_configured_suite.bat`, `sx_subtest_record.py` (ids of repeated descriptions).
- `src/statexplore/discovery/partition.py`: `verify_boot_roster`, `_verify_ledger_and_budget`.
- `docs/v1.4.0-beta.3/make_registers.py`: `Evidence`, `build_crosswalks`, `build_trace` (signature), `main` order, new
  `ERRATA`, `B3_AUDIT`, `gate_row`, `readme_state`. FXA's status changes for BETA3-AUD-01/02/06/12 go in `B3_AUDIT`.

## Kit (frozen portable checks) suggestions for the integrator

- B3.val: a record with `fit_budget.cap` raised (denied 1, used < cap) must fail verification.
- B3.iso01: the two new routes (Save as .R after a switch with the window open: no file dialog; a switch inside the
  include-data question: nothing written).
