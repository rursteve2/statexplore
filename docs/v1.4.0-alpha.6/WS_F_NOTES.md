# Alpha.6 workstream F (ata) — ATA adapter 0.6.0 and acceptance kit SX-ACC-1.4.0a6-1

Branch `a6/ata`. Scope: `qa/ata_adapter/` (adapter, contract, launcher), the seams `src/statexplore/ata_pilot.py` /
`ata_gui.py` (byte copies of `qa/ata_adapter/worker/pilot_worker.py` / `gui_worker.py`, enforced by tests), the acceptance
kit (`src/statexplore/acceptance/contract.py`, `packaging/acceptance_kit/`, `docs/v1.4.0-alpha.6/manual_acceptance_v1.4.0-alpha.6.md`).
No application statistics / GUI code was changed.

## EXT-A5-07 (P2, testing interface) — fixed pending verification

**Cause.** Adapter 0.5.0 accepted only the Alpha.2 R runtime file by file (`adapter.verify_runtime`; 144 packages). The
Alpha.5 candidate bundles 157 (the 144 byte-identical + 13 for flexplot 0.27.0), so the frozen run blocked before any case.
Measured on this machine: Alpha.5 portable R/ = Alpha.2 R/ minus the uninstall log; all 4987 Alpha.2 rlib files identical
except `packages.lock.json`; 13 extra package folders; `r/library` (the alpha.6 build source) = Alpha.5 rlib after the
build's ignore rules.

**Change.**
- `controller/runtime.py` (new): runtime rule `CANDIDATE_INVENTORY_1.4.0-alpha.6` next to the unchanged
  `ACCEPTED_ALPHA2_PORTABLE`. Pinned trust files (code constants): historical lock (unchanged, now pinned explicitly),
  `reference/runtime/Approved_R_Package_Additions_1.4.0-alpha.6.csv` (13 packages, exact versions, approval reference),
  `reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.6.json` (all 8844 R / rlib files with SHA-256; all 157
  packages with version, folder and tree fingerprint; R version, Rscript, candidate lock). `verify_candidate` proves, each
  independently: disk == inventory (no extra / missing file, every SHA-256); Rscript and every Alpha.2 R / baseline file
  byte-identical to the pinned Alpha.2 portable ZIP; every other file inside an approved addition folder or the lock;
  DESCRIPTION Package / Version of every package folder = historical lock + approved additions; candidate lock = the same
  set. `reference/runtime/build_inventory.py` writes an inventory from a build (refuses anything else); `python
  controller\runtime.py <Alpha.2 ZIP> <StatExplore folder>` is a preflight.
- `adapter.py` 0.6.0: `--candidate-runtime`; run manifest `runtime_rule`, `runtime_inventory_sha256`,
  `approved_additions_sha256`, `runtime_files_verified`; per-case package checks against the run's rule (`run_pins`:
  historical lock for every archive before 0.6.0, unchanged behaviour). `review.py`: exact 0.6.0 manifest fields, runtime
  fields validated against the pins, adapter 0.5.0 archives replay with `--legacy` (archive `eddbae60`, SHA-256
  `74ebb7b5…`, controller digest `defb444d…`). Launcher: alpha.6 texts, frozen run uses `--candidate-runtime`; spec bundles
  the new files.
- New identity **ATA-CONTRACT-1.6.0** (1.5.0 unchanged): ATA-207 flexplot raw routes (16 checks), ATA-208 flexplot scatter +
  class-specific refusal for every fitted payload + other-version refusal (13), ATA-209 strict binding (12); A3 routes for
  ATA-201..205 and ATA-207..209 (69 GUI checks, `controller/x16gui.py`, `worker/gui_worker.py`).
- Tests: `qa/ata_adapter/tests/test_x16.py` (pure, synthetic-runtime negative controls, real runtime, evidence + negative
  controls, killed worker, current-archive strict replay / runtime-field tampering / A3 negative controls, interrupted
  run, 0.5.0 legacy replay), updated `test_x15.py`, `test_x144.py`, `test_xver.py`; `tests/test_a6_ata.py`
  (`test_ext_a5_07_*`, red under the old rule / green under the new one), `tests/test_ata_pilot.py` (case list).

**Not GUI-scored** (stated in the README): ATA-206 (Discovery page; A1 only), the export dialog / consent prompt (A1 scores
the export API), the other-version flexplot refusal (no page route), the assistant's Open navigation, zoom / pan / tooltips.
Offscreen runs are not real-display runs.

## EXT-A4-07 (adapter / kit side) — adapter ready; application fix is workstream A

- New ATA-209 declares the corrected rule (missing / absent / empty script fingerprint -> unverifiable; changed script or
  fingerprint -> mismatch; incomplete binding -> unverifiable; Studio refusal; the result still loads) in A1 and A3. On this
  branch (old `core.binding`) ATA-209 FAILS on exactly those checks (6 A1 checks, A3 studio_refuses) — the defect, shown by
  the adapter. With workstream A's `binding.py` (copied from `a6/int` work in progress into a scratch tree) ATA-209 passes
  (`test_x16.Evidence16.test_01_strict_binding_passes`).
- ATA-205 (1.5.0) and acceptance A5 (`A5.binding.verdicts`) compare verdict STATUS and the check count of the verified call
  (5, unchanged by A's design: one entry per performed check); a valid complete result still verifies, historical stays
  unverifiable. No expected result had to change; nothing was weakened.

## REQ-07 (flexplot) — covered to the approved extent

Raw routes histogram / means / box / scatter drawn by the bundled flexplot are scored against independent values (A1 and A3).
Fitted routes: refused per class (line / band, diagnostic scatter, coefficient forest, …) by the Studio gate
`engines.resolve` and shown disabled with the class reason on the page; ggplot2 accepted as control. Status: fitted flexplot
routes "unsupported by approved contract" (no exact-fit route), refusal verified.

## Acceptance kit — SX-ACC-1.4.0a6-1 (phase 2: case A6 added)

Identity and texts (README, launchers, manual guide) for alpha.6. Every case, check id (209) and measurement (10) of
a5-1 unchanged (digest pinned in `tests/test_a6_ata.py`) + **case A6, 23 checks** (`acceptance/cases_a6.py`; total 232):
A6.fixtures, A6.binding.{valid, missing_script, changed_script, historical}, A6.typed.{round_trip, v09_reads},
A6.plot.{exposure_tenfold, nonpsd}, A6.drawn.extra_record, A6.compare.different_data, A6.grid.{overflow_before_r,
edited_output}, A6.split.roster, A6.anova.groups, A6.design.{invalid_numbers, prop_mde_domain}, A6.equiv.power,
A6.c56.supplement, A6.mixed.centred_default, A6.export.long_path, A6.amd.exposure, A6.flexplot.fitted_refused. Synthetic data
generated in the case (5 files, pinned in `GENERATED_FIXTURES`), reference data embedded in `acceptance/a6_data.py` (genuine
alpha.5 0.9 typed record; 10 rows of the A6-MEQ-1 PowerTOST / TOSTER campaign; verbatim copies checked by the tests), the
pinned project of fixture 50. A5.fixtures now compares only the four A5 files (the pin table also holds A6's). The
over-long-path check enforces the Windows path rule for the check (records the machine's own limit as evidence). Details:
`docs/v1.4.0-alpha.6/TESTING_INTERFACES.md`.

## Observations for other workstreams (not changed here)

- `viz.render.render` / `viz.export.export` called with engine `flexplot` on a FITTED payload raise `KeyError: 'formula'`
  (uncontrolled); only the Studio gate (`engines.resolve` / `compatibility`) refuses. Suggest the API refuses itself.
- The Studio panel title of the lm fitted line shows the internal alias: "Fitted relationship: v002" (should be the
  variable name).

## Owner decisions

- The 13 approved additions are recorded as "REQ-07 / D-02: flexplot 0.27.0 and its dependencies (AD-02)". If the owner wants
  a separate approval record for the 12 dependencies, the CSV takes it (new pin, new controller digest).

## Runs (developer, offscreen, this machine; not the frozen QA runs)

| Run | Result |
|---|---|
| Candidate-source pilot, `db14879` (pinned export), A1 + A3 offscreen, candidate runtime (Alpha.5 portable R / rlib, 8844 files verified) | 32 of 33 A1 pass (30 CONTRACT_PASS, 2 REFUSAL_PASS); ATA-209 FAIL (EXT-A4-07 not yet merged); A3 29 GUI_PASS + ATA-209 FAIL; anchors 55/55; archive `ATA_Pilot_20261207_054246_6b8b6ae8.zip` |
| Strict replay of that archive | STRICT_REPLAY CONSISTENT |
| Interrupted run (`--timeout 4`, same tree) | killed cases FAIL / BLOCKED with "worker timeout", GUI never started; replay CONSISTENT, never all-pass (`InterruptedRun16`) |
| 0.5.0 Alpha.5 archive `eddbae60` with `--legacy` | LEGACY_STRICT_REPLAY CONSISTENT, all 30 pass |
| Adapter suite (`unittest discover`, 335 tests, env incl. the two archives above, legacy 0.3.3 ... 0.5.0, candidate portable) | 331 pass, 36 skipped (frozen-only `ATA_CURRENT_*`); 4 stale version expectations then fixed and re-run (117 tests OK); remaining: `test_x16.Evidence16.test_01_strict_binding_passes` (needs workstream A; passes on a tree with A's `binding.py`) |
| Acceptance kit `--only A5` (SX-ACC-1.4.0a6-1) | PASS on this branch; PASS on a scratch tree with workstream A's `binding.py` |
| pytest `tests/test_a6_ata.py`, `tests/test_ata_pilot.py`, `tests/test_a5_acceptance.py` (pure parts) | pass (1 skip without `ATA_CANDIDATE_PORTABLE_DIR`) |

## Phase 2 runs (after merging dev/alpha6 0a4371a; nothing under qa/ata_adapter controller / reference / worker changed)

| Run | Result |
|---|---|
| Candidate-source pilot, pinned export of `db03617`, A1 + A3 offscreen, candidate runtime | 31 CONTRACT_PASS, 2 REFUSAL_PASS, A3 30 GUI_PASS (ATA-209 now passes), anchors 55/55; `ATA_Pilot_20261207_071816_64c6782c.zip` (SHA-256 `644afae5…`) |
| Strict replay | STRICT_REPLAY CONSISTENT, all cases pass |
| `test_x16` + `test_x15` with that archive | 62 tests OK (incl. `test_01_strict_binding_passes`) |
| `--acceptance --only A6` / `--only A5` from source | PASS 23/23 / PASS 24/24 |
