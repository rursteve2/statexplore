# v1.6.2 workstream KIT — version 1.6.2 and kit contract SX-ACC-1.6.2-1 (case X162)

Branch `v162/kit` from dev/v162 `ed166e1d`. This reproduces template commit `7a7af2b5` ("Version 1.6.1 and kit
SX-ACC-1.6.1-1 (case X161); successor test rules") one version further. The application behaviour is unchanged: the only
`src/` edits are the version metadata, the contract tables and the case registration.

## What was done

- **Version 1.6.2** (stable-label rule, `__candidate__ = None`): `src/statexplore/__init__.py`, `pyproject.toml`,
  `packaging/statexplore.iss` (AppVersion, OutputBaseFilename).
- **Contract** `src/statexplore/acceptance/contract.py`: `CONTRACT_VERSION = "SX-ACC-1.6.2-1"`. The docstring now reads
  SX-ACC-1.6.1-1 unchanged (495 checks, 12 measurements) + X162 (7 checks, no measurement, no fixture, no R) = 502
  checks, 12 measurements. Also added: `INVENTORY["X162"]` (= `cases_v162.X162_CHECKS` ids, in order), `"X162"` as the
  last entry of `CASE_ORDER`, and `CASE_FIXTURES["X162"] = []`. Unchanged: `REAL_DISPLAY_CASES` (`["N1"]`; the template
  kept it unchanged for X161, whose GUI check also needs a real window), `PENDING_CASES`, the pins and the measurements.
  `cases.py` registers `cases_v162.CASES`.
- **Kit texts** `packaging/acceptance_kit/README.md`, `Run_Acceptance.cmd`, `Run_Acceptance.ps1`: version 1.6.2, contract
  SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 + X162, 502 checks (the lineage text of 495 / 483 / ... is kept), a `| X162 |` row,
  and the names `StatExplore-1.6.2-portable.zip` and `StatExplore_v1.6.2_Acceptance_Results_*`.
- **Fixture** `tests/fixtures/v162/contract_SX-ACC-1.6.1-1.py`: a byte copy of `e23cff2:src/statexplore/acceptance/contract.py`
  (SHA-256 `6e21f2cc2b206fee36b72819ad6849467dc22730082d6f9d3cbcbcc9c082f7f7`).
- **New tests**
  - `tests/test_v162_kit.py`:
    - Pins `ACC_161_1_DIGEST = 7582015f...a7c7a9f27d`, computed from the e23cff2 copy with the `_digest` of
      `test_v161_kit.py`. The test also re-derives the X161-less digest of that copy, which equals the pinned
      SX-ACC-1.6.0-1 digest `4fa01f9a...` (lineage check).
    - Live contract minus X162 = that digest; 495 + 7 = 502; pins, fixture set, manual fixtures and inherited
      pins / case fixtures are unchanged.
    - The X162 inventory equals the case source and the registry.
    - The audit pins equal literal handoff values. A second test checks them against the audit files themselves
      (`StatExplore_161_Developer_Handoff.md`, `results/gui.log`, `dates311.log`, `probes311.log`). It looks for them under
      `SX_AUD161_DIR` (default `E:\sx_v162_work\in\audit`) and makes a declared skip if they are absent; it ran, and passed.
    - Kit texts.
    - `test_KIT162_manual_acceptance_guide_exists` (the kit builder needs `docs/v1.6.2/manual_acceptance_v1.6.2.md`;
      see Open items).
  - `tests/test_v162_kit_cases.py`:
    - X162 run from source: every check exactly once, all PASS, `contract.verify` satisfied, no measurements.
    - Three red controls put a v1.6.1 defect back. Each asserts the exact failing set:
      - `structure._refuse_temporal` -> no-op fails `{excel_blank_refused, type_safety, gui.inspector_dates}`.
      - `wide_to_long` called with the declared `time_coding` stripped (v1.6.1: coding not validated) fails
        `{reshape.declared_coding}`.
      - `structure.equally_spaced` -> exact equality (the v1.6.1 `len(set(gaps)) > 1`) fails
        `{inspect.decimal_spacing}`. Note: the shared helper is also used by the occasion index; no other X162 check
        changes.

## Successor edits to inherited tests

These are the established rules only: an accepted-version set grows by 1.6.2 / SX-ACC-1.6.2-1, a count grows by X162
(7), and X162 is named and excluded like X161.

- Edits identical in kind to the template:
  - `test_a5_acceptance`, `test_a7_acceptance`, `test_b2_kit`, `test_b3_kit`, `test_pb_acceptance`, `test_f140_kit`,
    `test_f140_docs`, `test_b3_docs`: V15 / SUCCESSOR_CASES + `"X162"`, version / contract sets + 1.6.2.
  - `test_v150_kit` (V151 + X162), `test_v151_kit` (V160 + X162, contract set, kit-text `or`), `test_v160_kit`
    (V161 = X161 + X162, contract set).
  - `test_v140a1` (v16 set + X162, length set + 345+51+12+75+12+7).
  - `test_v160_kit_fq160` (`_contracts` drops X161 and X162 for both SX-ACC-1.6.1-1 and -1.6.2-1).
  - `test_v160_prefreeze_release` (version / README sets + 1.6.2).
  - `test_v150_docs`: `cur` + 1.6.2. The private-candidate fallback now generalises to `{1.6.1: 1.6.0, 1.6.2: 1.6.1}`.
  - `docs/v1.4.0-beta.3/make_registers.py`: `SUCCESSOR_READMES` + `**Current version: 1.6.2**`.
- Further inherited tests that failed only because of the successor:
  - `tests/test_a6_ata.py`: V15 + X162, contract set + 1.6.2-1 (the same rule; it was not in the template commit).
  - `tests/test_v161_kit.py`: the v1.6.0-kit pattern of the template. Contract in (1.6.1-1, 1.6.2-1), V162 excluded from
    the digest / counts / CASE_ORDER tail, and the results-ZIP name accepts 1.6.1 or 1.6.2.
  - `tests/test_v161_kit_fq161.py`: the template's `_f160_contract_module` pattern. A new `_f161_contract_module()` binds
    the e23cff2 copy, pinned by SHA-256, when the live contract is not SX-ACC-1.6.1-1. It is used by the live-contract
    rule test and by `bind_f161.py acceptance`. The `v161_other` assertion was not touched.
  - `tests/test_v161_records.py`: the version test, the template's REL160 pattern (`v in (1.6.1, 1.6.2)`, file checks
    keyed on `v`); README `Current version` in (1.6.1, 1.6.2).

## Red / green evidence (case X162, `E:\sx_v162_work\scr\run_x162.py`)

- `E:\sx_v162_work\ev\redgreen\x162_red_v161src.txt`: the v1.6.1 source (a scratch copy of `base161\src` at
  `E:\sx_tmp\x162red\src` + `cases_v162.py`, SHA-256 `1dce55b8...51c89`; base161 untouched). Result: 5 / 7 FAIL
  (`excel_blank_refused`, `type_safety` (step error: periods refused as not dates), `reshape.declared_coding`,
  `inspect.decimal_spacing`, `gui.inspector_dates`). `positive_control` and `oracle_grid` PASS on v1.6.1: both use
  Date / time coding, which v1.6.1 already handled correctly (audit dates311.log). They are controls, not defect
  detectors.
- `E:\sx_v162_work\ev\redgreen\x162_green_src.txt`: this worktree's source, 7 / 7 PASS.

## Tests run (targeted; logs copied to `E:\sx_v162_work\ev\kit\`)

| log | files | result |
|---|---|---|
| kit_b1.log | test_b2_kit, test_b3_kit, test_f140_kit, test_v150_kit, test_v151_kit, test_v160_kit, test_v161_kit, test_v162_kit | 65 passed, 1 failed (`test_KIT162_manual_acceptance_guide_exists`, record-dependent) |
| kit_b2.log | test_a5_acceptance, test_a6_ata, test_a7_acceptance, test_pb_acceptance, test_b3_docs, test_f140_docs, test_v150_docs, test_v160_prefreeze_release | 81 passed, 9 skipped (declared: historical-record bindings, ATA portable not set), 1 failed (`test_Q08_docs_readme_names_the_version_and_tagged_downloads`, see below) |
| kit_b3.log + kit_b4.log | test_v160_kit_fq160, test_v160_kit_fq160_bind, test_v161_kit_fq161, test_v161_kit_cases, test_v161_records | after the fq161 successor edit: test_v161_kit_fq161 16 passed, 1 failed (`v161_other` = `tests/test_v161_pf0191.py` only); the others all passed |
| kit_b5.log | test_v140a1 -k aud136_03 | 19 passed |
| kit_b6.log | test_v162_kit_cases, test_v162_aud161, test_v161_kit_cases | 27 passed |

## Open items

1. `test_KIT162_manual_acceptance_guide_exists` is red until the records workstream writes
   `docs/v1.6.2/manual_acceptance_v1.6.2.md`, which `tools/make_acceptance_kit.py` requires for version 1.6.2.
2. `test_v161_kit_fq161.py::test_F161_stage_rules_new_and_inherited_unchanged`: the only failure is
   `v161_other == ['tests/test_v161_pf0191.py']`, which another workstream handles.
3. `test_v150_docs.py::test_Q08_docs_readme_names_the_version_and_tagged_downloads` fails on the README unchanged from
   ed166e1d. The published 1.6.1 download section says "the acceptance kit" without the file name
   `StatExplore-1.6.1-Acceptance-Kit.zip`. The successor edit does not change the result for `cur == 1.6.1` (the README is
   not a private-candidate README), so this is pre-existing and a README / records matter.
4. Record-dependent, when the README moves to 1.6.2 (records later):
   - `test_v161_records.py::test_REL161_readme_private_candidate_section`: `("private candidate" in readme) !=
     ("releases/tag/v1.6.1" in readme)` will fail for a private 1.6.2 README that links v1.6.1.
   - The v1.6.2 exact version pins belong to the coming v1.6.2 records tests.

## Owner questions

None.
