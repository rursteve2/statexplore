# v1.5.0 kit workstream — ATA adapter 0.10.0 / ATA-CONTRACT-1.9.0 (notes)

Scope: version the Application Testing Adapter (`qa/ata_adapter/`) for v1.5.0, add v1.5 cases, run its unit suite and the
configured source pilot, document. Files touched: `qa/ata_adapter/**`, `tools/ata_configured/{env_template.bat,
run_configured_suite.bat}`, this note. Nothing under `src/` or `tests/` was edited (the `src/` copy used for the pilot is a
scratch copy, see §5).

## 1. Versioning decision and rationale
- **New cases => new contract identity** (tasks/lessons.md "Contracts and tolerances": a contract CSV that changes needs a
  new identity; every scored claim must come from a run under the committed contract). ATA-CONTRACT-1.9.0 =
  ATA-CONTRACT-1.8.0 **byte-identical** + new files. Pinned in `qa/ata_adapter/tests/test_v0100.py`
  (`test_inherited_contract_files_byte_identical`): the 51 inherited `.csv` / `.json` reference files of adapter 0.9.0
  (contracts 1.3 ... 1.8.0, references, case maps, fixtures, runtime inventories / additions) have tree digest
  `e9079dcecd111012167a7cf3891579a0f8f15f8c5dfdbc3594d9c9209dbe05c3`, computed identically on the `fa919a9` files
  (`git archive fa919a9 qa/ata_adapter/reference`) and on this tree; plus the explicit SHA-256 of the twelve inherited contract
  CSVs. The inherited scorers `controller/x14.py ... x18.py`, `contract.py`, `display.py`, `pf034c.py` are unchanged files.
  Inherited case expectations did not change. `adapter.IDS` keeps naming the 39 cases of 1.8.0 (inherited pins); a current
  run plans `adapter.PLANNED = IDS_19 = IDS + IDS_V15` (the four new cases).
- **Adapter 0.10.0** (scoring code changed: new module `x19`, new runtime rule, new review version). Controller digest of this
  tree: see §5 (0.9.0 = `bba787b8…`, the v1.4.0 final kit).
- **Candidate version.** `CANDIDATE_APP_VERSION = '1.5.0'`; `CANDIDATE_RULE['0.9.0'] = '1.4.0'` keeps the v1.4 archives
  replayable under their own rule with `--legacy` (A4-L01 lesson: the adapter checks the reported application version). The
  integrator sets `__version__ = "1.5.0"` at integration; this tree still reports 1.4.0 (behaviour in §5).
- **Run-manifest compatibility** per the existing pattern: `review._M0100 = _M090 + x19.FILES` (`contract_x19_sha256`,
  `x19_case_map_sha256`), exact-field check for current archives; `LEGACY['0.9.0']` with `_M090`, controller digest
  `bba787b8890b33891fd0fa7e16a801d3581cc699feef8c76ead6aba39eb6d73e`, contract ATA-CONTRACT-1.8.0, process records required;
  `LEGACY_ARCHIVES` pins the three v1.4.0 final 0.9.0 archives (source `4a563e0d…` = `ATA_Pilot_20261211_105135_7e9fd253`,
  frozen `6f13d4f8…` = `…105501_139f4a0b`, frozen killed `5de6af98…` = `…105936_ad0f9af9`; the SHA-256 match the Final Acceptance
  Record v1.4.0 rows ATA-G1 / ATA-G2).
- **Worker pin.** `src/statexplore/r/worker.R` unchanged => `WORKER_R_PIN` holds. `worker/pilot_worker.py` must stay
  byte-identical to `src/statexplore/ata_pilot.py` (inherited pin; the first draft edited it, reverted on the kit developer's
  request): the v1.5 logic lives in the NEW `worker/pilot_worker_x19.py`.
- **Runtime rule** (delegated decision of the kit developer, recorded here): `r/packages.lock.json` unchanged (historical lock
  `812edbf6…`), but the shared R library holds mice 3.20.0 => the v1.5 portable inventory differs from
  `CANDIDATE_INVENTORY_1.4.0-alpha.7`. NEW rule `CANDIDATE_INVENTORY_1.5.0` = historical lock +
  `Approved_R_Package_Additions_1.5.0.csv` (the 13 alpha.6 rows byte-identical + `mice,3.20.0`, pin `757d5909…`) +
  `Candidate_Runtime_Inventory_1.5.0.json`, under the names `*_150`; `runtime.RULE_CURRENT` names the rule current runs use.
  No inventory JSON was overwritten; the alpha.7 rule keeps its generic names, file and pin `622b2490…` (inherited application
  tests `tests/test_a7_acceptance.py` / `test_a6_ata.py` pin them). The pin is **PROVISIONAL** (`runtime.INVENTORY_BOUND_150 =
  False`, pin `51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66`, 8866 files, 158 packages), built from an
  EMULATED v1.5 runtime (§4). A placeholder that fails every run would have made the pilot impossible; the provisional pin is
  verifiable and the kit builder refuses to build while it is not bound.

## 2. New cases (A1 only; A3 plan unchanged)
| Case | Requirement / fixture | Checks | Reference |
|---|---|---:|---|
| ATA-216 | M08 / M10 Rubin scalar / vector / D1 / D2 algebra (V15-PF06) | 10 | archived `expected.csv` (exact rational, native mice / mitml, 60-digit tails), predeclared statuses of `cases.json`; exact counts 210 / 264 / 75 / 62 / 28 |
| ATA-217 | MI-R01 ... MI-R05 pooled routes on fixed completions (V15-PF07: C01 mean, C04 paired, C05 OLS + contrast + D1, C07 logistic, C08 Poisson with exposure) + AD1 / AD3 / AD6 / AD8 | 9 | archived `expected.csv` (native plain R + mice 3.20.0 / mitml; classes fit / pool), `adverse.json` |
| ATA-218 | R01 / R02 / R04 / R05 / R06 educational R code in a fresh Rscript (V15-PF15 C01, C04, C05, C11, C40, C43) | 6 | `cases.json` compare lists and tolerances (20 probes) |
| ATA-219 | A11 adaptive display precision (PRECISION_POLICY, WS_PREC_NOTES §3) | 13 | accepted A3 display rule (`controller/display.py`), v1.4 golden from the v1.4.0 build tree |

Total 38 A1 checks (`reference/contracts/ATA_Contract_v1_9_0.csv`, SHA-256
`d203037548d6ab0133068558540609bd32ad0909b94cd3df78b84e1e04f520ab`; case map `f8a37ef6…`). The application's own route is driven
in every case (pooling / `mi.routes.run` / `edu_code.for_result` + `edu_data.export` / `gui.result_view.fmt_cell`); expected
values are never recomputed from app code. Reference files are byte copies (`qa/ata_adapter/reference/x19/fixtures/`, SHA-256 =
the fixtures' own SHA256SUMS); worker inputs are derived by declared rules and re-derived at every run; the worker never sees a
reference. A3 for these cases was not added (not simple: no single page route for pooled results in this tree; the A11 display
contract is already exercised by the 32 inherited A3 routes through the rendered pages).

## 3. Files changed / added (all under `qa/ata_adapter/` unless noted)
Changed: `controller/adapter.py`, `controller/review.py`, `controller/runtime.py`, `reference/runtime/build_inventory.py`,
`launcher/{build_kit.py, ata_controller.spec, README_KIT.txt, Run_ATA_Pilot.ps1}`, `README.md` (new top section), tests
(version / rule-name pins only): `test_v090.py`, `test_x143.py`, `test_x144.py`, `test_x15.py`, `test_x16.py`, `test_x17.py`,
`test_x18.py`, `test_negative_controls.py` / `test_x14.py` (case inventory + x19, the current plan in archive tests); `tools/ata_configured/env_template.bat` (`ATA_LEGACY90_ZIPS`,
1.5.0 names), `tools/ata_configured/run_configured_suite.bat` (second interpreter also runs `test_v0100`).
Added: `controller/x19.py`, `worker/pilot_worker_x19.py`, `reference/contracts/{build_contract_x19.py, ATA_Contract_v1_9_0.csv}`,
`reference/x19/{X19_Case_Map.csv, make_v14_golden.py, .gitattributes, fixtures/*}` (13 files),
`reference/runtime/{Approved_R_Package_Additions_1.5.0.csv, Candidate_Runtime_Inventory_1.5.0.json}`,
`tests/{test_v0100.py, test_x19.py}`.

## 4. Emulated v1.5 runtime and the integrator binding
Scratch `E:\sx_v150_work\kit\ata\mk_rt150.py` -> `E:\sx_v150_work\kit\ata\rt150\` = `R\` and `rlib\` of the published v1.4.0
portable (`E:\sx_v140f_work\portable5\StatExplore`) + `rlib\mice` copied from the shared `r\library` with build.py's ignore
patterns (doc / tests / help / html) + `rlib\packages.lock.json` regenerated by build.py's own R command (158 packages).
Verified beforehand: the shared library equals that rlib file for file (5416 files) except mice (22 files) and the lock.
`reference\runtime\build_inventory.py` on it: rule CANDIDATE_INVENTORY_1.5.0, 8866 files, 158 packages, SHA-256 `51e78a39…`; on
the v1.4.0 portable with `--rule CANDIDATE_INVENTORY_1.4.0-alpha.7` it reproduces the pinned `622b2490…` (builder change verified).
**Integrator binding items:** (1) runtime: `python qa\ata_adapter\reference\runtime\build_inventory.py <dist>\StatExplore` on the
real v1.5.0 build; equal to `INVENTORY_PIN_150` -> set `INVENTORY_BOUND_150 = True`; different -> review the JSON diff, commit the
file, set the pin and the flag (controller digest changes; rerun `qa/ata_adapter/tests/test_v0100.py`, `test_x16.py` ...
`test_x19.py`). `launcher/build_kit.py` refuses to build the kit until then. (2) version: `__version__ = "1.5.0"` (adapter
expects 1.5.0). (3) frozen seam: copy `qa/ata_adapter/worker/pilot_worker_x19.py` to `src/statexplore/ata_pilot_x19.py` and route
`StatExplore.exe --ata-pilot-x19` to its `main()` in `src/statexplore/__main__.py`; without it a frozen run cannot pass
ATA-216 ... ATA-219. (4) frozen kit runs (current, killed) and the qualification configured run after the build.

## 5. Evidence (2026-12-12)
Unit suite (sequential, targeted, offscreen; `E:\sx_v150_work\kit\ata\ut.bat` = `python -m pytest -q -p no:cacheprovider -rfEs
tests` in `qa\ata_adapter`, no ATA_* variables): **204 passed, 0 failed, 217 skipped** (the declared evidence skips: tests that need
archives / runtimes named by ATA_* variables). With evidence variables (`ut_ev.bat`: ATA_CANDIDATE_PORTABLE_DIR = the emulated
runtime, ATA_CANDIDATE_SRC = the 1.5.0 scratch src, ATA_FIXTURES_ZIP, ATA_LEGACY90_ZIPS = the three v1.4.0 final archives,
ATA_XVER_PYTHONS = CPython 3.11 + 3.13): `tests\test_x19.py tests\test_v0100.py tests\test_v090.py tests\test_x18.py
tests\test_x17.py tests\test_x16.py tests\test_x15.py tests\test_x144.py` -> **132 passed, 0 failed, 27 skipped** (skips = older
legacy archives / Alpha.2 runtime / GUI flags not set). Covered there: every ATA-216 ... ATA-219 case CONTRACT_PASS and a
negative control per check family (Evidence19), the 1.4.0 report refused (VersionGate19), the three 0.9.0 archives
LEGACY_STRICT_REPLAY CONSISTENT on both interpreters (source / frozen all pass, killed its recorded failures) and refused as
current evidence (Legacy090).
Inherited application tests (kit developer's request): `t_kit.bat ata_inh2 tests\test_a7_acceptance.py tests\test_a6_ata.py
tests\test_b2_ata.py tests\test_ata_pilot.py` -> **66 passed, 1 skipped** (after the kit developer moved the two pins that
cannot hold under the bump: `test_a6_ata.py` ADAPTER_VERSION "0.9.0" -> "0.10.0", `test_b2_ata.py` CONTRACT_VERSION 1.8.0 ->
1.9.0; before that 64 passed / 2 failed exactly there).
Source pilots (`E:\sx_v150_work\kit\ata\pilot.bat`; inputs: the accepted alpha.2 source / portable ZIPs and the fixtures v0.16.0;
`--candidate-runtime` against the emulated runtime; controller digest `491c2e17abe174880070ebab0242c1fc3b53c917b742c6720c8d45ddfadabd28`):
- src150 (this tree's src/ copied after the migui merge, only `__version__` = "1.5.0", tree digest `e655c57f…`; `--gui
  --gui-offscreen --timeout 600`): `E:\sx_v150_work\kit\ata\pilots\src150\ATA_Pilot_20261212_044729_efed6e3a.zip`, SHA-256
  `30016f40938cbf853aa4613b0dd4ee29ea8fbab61a7842f694b728c64db57393`: 41 CONTRACT_PASS + 2 REFUSAL_PASS (43 cases), A3 32
  GUI_PASS, anchors 55/55; `controller\review.py` STRICT_REPLAY CONSISTENT, all cases pass (exit 2).
- unmodified tree (reports 1.4.0, A1 only): `...\pilots\unmod\ATA_Pilot_20261212_045224_e9346ed7.zip`, SHA-256
  `6f74fac9066e998da26fb8588e8c0f71e554c2dbc274c458b4e3e896c67e8904`: all 43 cases `application version mismatch` (28 FAIL,
  15 BLOCKED), review STRICT_REPLAY CONSISTENT, not all pass: fail closed as intended.
- An earlier pilot pair on the pre-restructure controller (digest `605dacc9…`, same outcomes) is superseded (`pilots\old`).
Configured suite (`tools\ata_configured\run_configured_suite.bat`): started SOURCE-ONLY with a private env
(`E:\sx_v150_work\kit\ata\env_v150.bat`), stopped by me at 27 % after ~10 min (the end-to-end controls are heavy, and the
controller then changed for the inherited pins); NOT completed, no counts claimed. It cannot be a qualification run before
the v1.5.0 portable, the bound runtime, the frozen 0.10.0 kit and its current / killed frozen archives exist. Exact command
for the integrator (after building): copy `tools\ata_configured\env_template.bat`, fill it (ATA_REQUIRE_FROZEN=1,
ATA_LEGACY90_ZIPS as listed there), then
`tools\ata_configured\run_configured_suite.bat <env.bat> <out> <pinned tree>`. `skips.csv` stays empty: every new evidence
test runs when the template's variables are set.

## 6. Open items
- Runtime inventory provisional (binding item 1); frozen seam `--ata-pilot-x19` (item 3); kit build, frozen pilots and the
  qualification configured run (item 4).
- ATA-216 ... ATA-219 are A1 only; an A3 route for the pooled-analysis page (migui workspace) could be added in a later
  contract once that page is stable (not simple now; the kit's G15 case drives it through real widgets).
- Evidence19 skips when the candidate source still reports 1.4.0 (with a named reason); in a configured run with the 1.5.0
  candidate it runs.

