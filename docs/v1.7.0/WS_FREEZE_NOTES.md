# Workstream freeze — v1.7.0 freeze and qualification (developer side)

Branch `v170/freeze` from `dev/v170` d5a6570c (every v1.7.0 workstream and the internal v1.6.4 corrections merged:
fix / run / rec, infra, oracle, cfa, path, meas, gui, res, integ, kit, rec7), worktree `E:\sx7_frz`. Recipe:
`docs/v1.6.3/WS_FREEZE_NOTES.md` one version further. Scripts: a private freeze folder (ported from the v1.6.3 freeze
scripts; every path, name and commit id reviewed before use). Nothing is pushed, tagged, merged or published.

## 1. Pre-build state (freeze prep commit; the build commit follows the merge of the Fable-review fixes v170/fix2)

- `f170_rules.PENDING_WS170 = ()` (integ merged).
- Version 1.7.0 (`__init__.py`, `pyproject.toml`, `packaging/statexplore.iss`, kit texts) was already set by the kit
  workstream (f187950e); `__candidate__ = None`.
- README.md: `docs/v1.7.0/README_v1.7.0_draft.md` applied ("New in 1.7.0" above "New in 1.6.3", "Current version: 1.7.0",
  "Download (1.7.0): not available yet" above the 1.6.3 downloads; the 1.6.3 tagged downloads stay the published ones).
  Successor edits for the applied README (v1.7.0 private-candidate branch, the established pattern):
  `tests/test_v161_records.py::test_REL161_readme_private_candidate_section`,
  `tests/test_v162_records.py::test_REL162_readme_private_candidate_section` (current version may be 1.7.0),
  `tests/test_v170_register_records.py::test_REC170_documents` (the draft is now applied).
- Teaching pin re-derived: the shipped library still equals `TEACHING_LIBRARY_MANIFEST` `ed2cd861…a27285`
  (integ left the manifest byte-identical); no change (`test_KIT151_teaching_manifest_pin_is_the_shipped_library` passes).
- Registers regenerated (`make_registers.py`, `make_capability_register.py --check`, `make_register.py --check`: up to
  date / 0 errors). Dispositions: REC7-01 CORRECTED (a6b69294, integ option a: `V170_EDU_CODE_ROUTES`); the rows
  assigned to integration CORRECTED with the integ commits and tests: R170B-P1-1 (23794ba5), R170B-P2-3 (83e9b23e),
  R170C-P3-1 / -P3-2 / -P4-1 / -P4-2 / -P4-3 / -P4-4, R170E-P3-2, R170G-6-ENG, R170G-9-PVAL (8011466d; 412e3a6b);
  R170D-P4-3 and R170E-P3-1 name their GUI part (83e9b23e). FREEZE163-02 / -03 and R164-04 stay OPEN until the
  frozen Q1 (INT-170-09).
- OWN-170-10: `OWNER_ATTENDED_STEPS_v1.7.0.md` and the owner bundle builder record the offline round as
  **OWNER_DEFERRED** (never as passed); `BUNDLE.json` `owner_checks.G4_offline = "OWNER_DEFERRED"` (successor edit of
  `tests/test_v170_kit_owner_bundle.py`); timing and real Excel stay PENDING.
- Excel checklist: `make_excel_checklist_v170.py --check` equals its regeneration.
- Records preset (lesson FREEZE162-06, tests only): `make_register.FROZEN` / `make_registers.FROZEN` = None; with a
  frozen commit set, `test_V170REG_no_inherited_runtime_pass_and_no_fresh_rows_yet` accepts fresh rows carrying a
  result of exactly that build, and `test_REC170_defects` accepts FREEZE163-02 / -03 / R164-04 CORRECTED only with the
  frozen commit and Q1 evidence. With `FROZEN = None` every pre-build assertion is unchanged.
- ATA runtime inventory bound: pre-build `E:\sx_v170_build_pre1` (from d5a6570c; same R runtime: no R library or
  lock changed since) -> `build_inventory.py`: CANDIDATE_INVENTORY_1.7.0, 8957 files, 163 packages,
  `cfffa717…f126` = `INVENTORY_PIN_170` exactly -> `INVENTORY_BOUND_170 = True` (successor edits in
  `qa/ata_adapter/tests/test_v0120.py`, the 13857de2 pattern). The real frozen build is re-checked by the chain.
- Defect found and fixed (inherited from the merge order, ATA data only): `test_v0120.py::X21Scorer::
  test_build_script_reproduces_the_committed_files` and `::test_contract_case_map_checks_references` failed on
  d5a6570c: the x21 reference copy `reference/x21/refs/b04_ordinal.json` predated the append-only oracle growth of
  58fe12db (variant `lavaan_wlsmv_observed_bread` + notes + provenance). `build_x21.py` regenerated it (byte copy of
  the current oracle file); `X21_Checks.csv` and the 1.11.0 contract are unchanged (the x21 checks read only the
  `outer` variant); `x21.REFERENCES` pin updated. Controller source digest `db08516e…` (f170_rules
  `controller_source_digest`, informational; was `01de5ee8…`). `qa/ata_adapter/tests` + kit / ATA runner tests:
  386 passed, 225 env-gated skips; `LiveSource` (ATA_X21_LIVE=1) 1 passed.

## 2. Pre-build test runs (worktree, offscreen)

| Run | Result | Log (private freeze folder `logs\`) |
|---|---|---|
| records / docs / kit (v170_register*, v170_kit, owner bundle, v161-v163 records, v150_docs) | 2 failed (README successor branches, then edited), rerun of the edited files 58 passed | `pre1_tests.txt`, `pre1b_tests.txt` |
| owner bundle, registers, v163 kit cases / owner bundle, v164_runner | 54 passed | `pre2_tests.txt` |
| kit fq170 / kit / kit release | 46 passed | `pre3_tests.txt` |
| ATA adapter + runner tests after binding + x21 refresh | 386 passed, 225 skipped | `ata1_tests.txt` |
| Excel checklist `--check` | equal to its regeneration | `excel_check_pre.txt` |

## 3. Status

HOLD by the coordinator (Fable final review: P1 / P2 findings in SEM code, fix branch v170/fix2). No candidate build,
no suite of record, no Q1 / Q2 until v170/fix2 is merged; the freeze chain scripts are ported and ready.
