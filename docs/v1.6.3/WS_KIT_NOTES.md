# v1.6.3 workstream KIT — case X163, version 1.6.3, kit contract SX-ACC-1.6.3-1, ATA adapter 0.11.3

Branch `v163/kit` from dev/v163 `9486eefb`. Templates reproduced one version further: `ed166e1d` (kit case X162),
`f9c918e7` (version 1.6.2 + SX-ACC-1.6.2-1 + successor test rules), `59c46317` (ATA adapter 0.11.2). Application
behaviour is unchanged: the only `src/` edits are the new case module, its registration, the contract tables and the
version metadata.

## What was done

- **Kit case X163** `src/statexplore/acceptance/cases_v163.py` (no fixture files, no R, no GUI check), registered in
  `cases.py` like X162. Exactly the 7 ids the runner workstream hard-codes:
  `X163.date.relative_text_refused`, `X163.date.origin_fixed`, `X163.date.fixed_duplicate_control`,
  `X163.date.excel_blank_control`, `X163.reshape.numeric_schedule_refused`, `X163.reshape.iso_replay`,
  `X163.preflight.ar1_date_note`. Inputs are genuine openpyxl workbooks with TEXT date cells read by `import_xlsx`
  (relative "now"/"now"/"today", fixed "2020-01-01" twice), the AUD161-001 workbook of `cases_v162`, wide data for the
  four AUD162-002 schedules, and the INT-162-10 date / numeric preflight data of `tests/test_v163_aud162.py`. Each step
  runs under `_guarded`; clock-sensitive calls are repeated with a pause.
- **Version 1.6.3** (`__candidate__ = None`): `src/statexplore/__init__.py`, `pyproject.toml`, `packaging/statexplore.iss`.
- **Contract** `contract.py`: `CONTRACT_VERSION = "SX-ACC-1.6.3-1"`, docstring lineage + "(509 checks, 12 measurements)",
  `INVENTORY["X163"]`, `"X163"` last in `CASE_ORDER`, `CASE_FIXTURES["X163"] = []`; pins, measurements,
  `REAL_DISPLAY_CASES`, `PENDING_CASES` unchanged.
- **Identity**: `tests/fixtures/v163/contract_SX-ACC-1.6.2-1.py` = byte copy of `dc386fb:src/statexplore/acceptance/contract.py`
  (SHA-256 `88830892…bc8f`, identical to the baseline tree E:\sx_v163_base). Digest of its tables
  `ACC_162_1_DIGEST = 441eed6b…20e4e9`; the live contract minus X163 reproduces it; the copy minus X162 reproduces the
  pinned SX-ACC-1.6.1-1 digest `7582015f…` (lineage).
- **Kit texts** `packaging/acceptance_kit/README.md` (title 1.6.3, X163 paragraph, 509 lineage, `| X163 |` row,
  `StatExplore-1.6.3-portable.zip`, `StatExplore_v1.6.3_Acceptance_Results`), `Run_Acceptance.cmd/.ps1` header lines;
  `docs/v1.4.0-beta.3/make_registers.py` `SUCCESSOR_READMES` + 1.6.3.
- **New tests** `tests/test_v163_kit.py` (digest pin, identity 502 + 7 = 509, X163 inventory = case source = registry,
  review pins vs plain datetime arithmetic, kit texts, version metadata, manual-guide existence) and
  `tests/test_v163_kit_cases.py` (X163 from source all PASS + 3 red controls with exact failing sets + id pin):
  - `structure._FIXED_DATETIME` -> `.*` (any text to pandas) fails `{relative_text_refused, origin_fixed}`;
  - `wide_to_long` with the coding stripped but recorded (v1.6.2-like) fails `{reshape.numeric_schedule_refused}`;
  - `structure._temporal_type` -> None (AR(1) reads storage ticks) fails `{preflight.ar1_date_note}`.
- **ATA adapter 0.11.3** (only because the candidate reports 1.6.3): `controller/adapter.py` (version, candidate 1.6.3,
  `CANDIDATE_RULE['0.11.2']='1.6.2'`, A3 plan tuple), `review.py` (`_M0113=_M0112`, `LEGACY['0.11.2']` with digest
  `828d924c…52d5`, `LEGACY_ARCHIVES` + the three v1.6.2 pilots, rescore / plan lists), `runtime.py` (docstring /
  comments), launcher texts (`StatExplore-1.6.3-ATA-Pilot-Kit`, `StatExplore-1.6.3-portable`), README 0.11.3 section,
  `tests/test_v0113.py` (new), `tools/ata_configured` (env_template + `ATA_LEGACY112_ZIPS`, run_configured_suite +
  test_v0113). New source controller digest: `09fc05e20fcb9d21dcb13d95965a206d8774abc4a12c7bbc000414af364221a0`.
  - ATA-CONTRACT-1.10.0 byte-identical: the 3 contract files and the 12 scorer modules hashed from `git show dc386fb:`
    equal the pins carried over from test_v0112 (unchanged since e23cff2).
  - `git diff dc386fb HEAD -- src/statexplore/r/ r/packages.lock.json r/packages_v160_additions.lock.json qa/ata_adapter
    src/statexplore/ata_pilot_x19.py src/statexplore/ata_pilot_x20.py` was EMPTY before this work (worker.R,
    console_worker.R and both R lock files byte-identical), so `CANDIDATE_INVENTORY_1.6.0` stays `RULE_CURRENT` unchanged.
  - v1.6.2 0.11.2 pilots (E:\sx_v162_work\freeze\ata\pilots; run manifests: adapter 0.11.2, controller digest
    828d924c…, rule CANDIDATE_INVENTORY_1.6.0): source `ATA_Pilot_20261222_031411_c910c339.zip` `34ef52e3…086d`,
    frozen `…031944_6fa56a3f.zip` `0ae1f8d4…3e95`, killed `…032844_95702fd8.zip` `a056e861…116b`.

## Successor edits to inherited tests (accepted set + 1.6.3 / SX-ACC-1.6.3-1, X163 excluded like X162)

- `test_a5_acceptance`, `test_a7_acceptance`, `test_pb_acceptance`, `test_b2_kit`, `test_b3_kit`, `test_f140_kit`,
  `test_a6_ata`: V15 + X163, contract set + SX-ACC-1.6.3-1, version tuples + ("1.6.3", None) where present.
  `test_a6_ata` also ADAPTER_VERSION 0.11.3 (+ comment), as 59c46317 did.
- `test_f140_docs`, `test_b3_docs`: V15 / SUCCESSOR_CASES + X163, version / README sets + 1.6.3.
- `test_v140a1`: v16 set + X163, length set + (… + 7 + 7).
- `test_v150_docs`: `cur` + 1.6.3, private-candidate map + `1.6.3: 1.6.2`.
- `test_v150_kit`, `test_v151_kit`, `test_v160_kit`: excluded tuples + X163, contract sets + 1.6.3-1 (v151 kit-text `or`).
- `test_v160_kit_fq160`: `succ` + X163, contract set + 1.6.3-1.
- `test_v160_prefreeze_release`, `test_v161_records`: version / README sets + 1.6.3.
- `test_v161_kit`: V162 = (X162, X163), contract set + 1.6.3-1, results-ZIP name + 1.6.3.
- `test_v162_kit`: the f9c918e7 pattern for test_v161_kit (contract in 1.6.2-1 / 1.6.3-1, V163 excluded from digest,
  counts, CASE_ORDER tail and inherited case fixtures; results name / README title accept 1.6.3).
- `test_v162_records`: REL162 version test -> `v in (1.6.2, 1.6.3)` keyed checks (as REL161 in f9c918e7).
- `test_b2_fix`: `_fake_tree` modules + test_v0113.
- ATA: `test_v090`, `test_v0100`, `test_v0101`, `test_x15 … x18` (CANDIDATE_RULE filters + 0.11.2), `test_x143`, `test_x144`,
  `test_x19` (current 0.11.3 / 1.6.3), `test_v0111` (filter + 0.11.2), `test_v0112` becomes history exactly as
  test_v0111 did in 59c46317 (current-version / kit-name / README-first-line assertions moved to test_v0113).
- Not edited (not needed): `test_v161_kit_fq161` (already binds the v162 fixture copy), `test_v162_kit_fq162`
  (`_contract_162_module` falls back to the pinned e23cff2 contract + X162 when live is not 1.6.2-1; passes).

## Red / green (scripts `E:\sx_v163_work\scr\kit\`, logs `E:\sx_v163_work\ev\kit\`)

- `x163_red_dc386fb.txt`: `run_x163.py` on E:\sx_v163_base (dc386fb, unmodified; case module loaded from this branch):
  4 / 7 FAIL — relative_text_refused ("now" NOT REFUSED, long->wide `duplicate_cell`), origin_fixed (now / today /
  2020-01 / 2020 accepted), numeric_schedule_refused ([0,1], [1,2], [0,86400000000000] NOT REFUSED; [datetime,1] raw
  ERROR), ar1_date_note (note "Unequal spacing … (8.64e+10, 1.728e+11)"). fixed_duplicate_control, excel_blank_control,
  iso_replay PASS on dc386fb: they are controls (v1.6.2 behaviour kept), not defect detectors.
- `x163_green_kit.txt`: this branch, 7 / 7 PASS.

## Tests run (targeted)

| log | files | result |
|---|---|---|
| g1_v163_v162_v161_kit_records.log | test_v163_kit, test_v163_kit_cases, test_v162_kit, test_v162_kit_cases, test_v161_kit, test_v162_records, test_v161_records | 39 passed (before the guide test was added) |
| g2_inherited_kit.log | test_a5, test_a6_ata, test_a7, test_b2_kit, test_b3_kit, test_pb_acceptance, test_f140_kit | 76 passed, 1 skipped (ATA portable not set) |
| g3_inherited_docs_kit.log | test_v150_kit, test_v151_kit, test_v160_kit, test_b3_docs, test_f140_docs, test_v150_docs, test_v160_prefreeze_release | 60 passed, 8 skipped (declared) |
| g4_fq_b2fix.log | test_v160_kit_fq160, test_v161_kit_fq161, test_v162_kit_fq162, test_v161_kit_cases, test_b2_fix, test_v163_kit | 100 passed, 1 failed (`test_KIT163_manual_acceptance_guide_exists`, record-dependent) |
| g5_v140a1_aud136_03.log | test_v140a1 -k aud136_03 | 19 passed |
| g6_b2_ata.log | test_b2_ata | 23 passed |
| ata/qa_adapter_tests.log | qa/ata_adapter/tests (source mode) | 249 passed, 222 skipped (env-gated) |
| ata/legacy0112.log | test_v0113 -k Legacy0112, ATA_LEGACY112_ZIPS = the 3 v1.6.2 pilots + fixtures v0.16.0 | 1 passed (LEGACY_STRICT_REPLAY consistent; refused as current) |
| ata/legacy0111.log | test_v0112 -k Legacy0111 (old legacy path regression) | 1 passed |

## Open items

1. `test_KIT163_manual_acceptance_guide_exists` is red until the records workstream writes
   `docs/v1.6.3/manual_acceptance_v1.6.3.md` (needed by `tools/make_acceptance_kit.py`), as in v1.6.2.
2. README.md untouched (brief); README-dependent tests accept 1.6.3 once records moves it.
3. ATA kit build, frozen controller digest, configured suite (3.13 replay) and the 0.11.3 pilots: integration / freeze.
   Legacy replay ran on one interpreter (CPython of the venv); `ATA_XVER_PYTHONS` not set.
4. Merge: `tests/test_v162_kit_fq162.py` was deliberately not edited (FQ workstream area).

## Owner questions

None.
