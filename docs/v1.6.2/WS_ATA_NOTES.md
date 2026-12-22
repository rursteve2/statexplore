# v1.6.2 workstream ATA: adapter 0.11.2 notes

Branch `v162/ata` (from dev/v162 ed166e1d). Template: 59d0d710 ("ATA adapter 0.11.1: candidate 1.6.1, contract 1.10.0
unchanged, 0.11.0 legacy"), reproduced one version further.

## What was done
- ATA adapter **0.11.2**, candidate **1.6.2** (`adapter.CANDIDATE_APP_VERSION`, `CANDIDATE_RULE['0.11.2']`).
- ATA-CONTRACT-1.10.0 byte-identical. `qa/ata_adapter/tests/test_v0112.py` pins the e23cff2 hashes: the 3 contract-1.10.0
  files (LF SHA-256, as test_v0111 pinned 3b4309b; unchanged) and the 12 scorer/contract modules (`contract.py`,
  `display.py`, `x14 ... x20`, gui modules; first 16 hex, computed from `git show e23cff2:...`). Only `adapter.py`,
  `review.py`, `runtime.py` change in `controller/` (version rule and comments); `git diff e23cff2 -- qa/ata_adapter/reference
  qa/ata_adapter/worker` is empty.
- Runtime rule `CANDIDATE_INVENTORY_1.6.0` unchanged (still `RULE_CURRENT`, same pins). Verified:
  `git diff e23cff2..HEAD -- src/statexplore/r/ r/` is empty (worker.R, console_worker.R, r/packages.lock.json,
  r/packages_v160_additions.lock.json); the seam modules `ata_pilot_x19/x20.py` are unchanged too.
- 0.11.1 moved to `--legacy`: `review.LEGACY['0.11.1']` (manifest keys `_M0111`, process records, contract 1.10.0,
  controller digest `50897e9d7bec6d7233ac0f66dfcf04134c3c67c20aa3fb53b923ce9ed7482cf5`) and `review.LEGACY_ARCHIVES` with the
  v1.6.1 release (e23cff2) pilots, SHA-256 taken from `E:\sx_v161_work\freeze\ata\pilots` (read-only; the run register of
  v1.6.1 cites these three):
  - source `ATA_Pilot_20261217_194738_5b07822b.zip` `941e8844b99edf2e661ea907e68c1078c82e94f70b69705fe2e8adba4ec1476d`
  - frozen `ATA_Pilot_20261217_195350_4baa32b9.zip` `26a465482dc28e8691643c3548ca8369afec7a60989ae3654076f8ec5a62b0e1`
  - killed (--timeout 3) `ATA_Pilot_20261217_200429_ffc61fad.zip` `ac2a27f63b954dcbe0646fc47b107b1b2c7320fc206a787fd303398bafdab324`
  The 0.11.1 controller digest equals both the digest in the three archives' run manifests and in the freeze's
  `digest.txt`, and the source digest of this branch before the change (controller/reference untouched since e23cff2).
- `review._M0112 = _M0111`; current planning/A3 plan/rescore lists extended to 0.11.1 as legacy (`gui_planned`, `ids`).
- **New controller digest (source, 0.11.2): `828d924cf5962908f3575b60d324ec8afc8e4b10ed8874062ee2a3bcfdbf52d5`**
  (`adapter.controller_digest()` algorithm over controller/*.py + reference/). The frozen kit digest is set at kit build.
- Kit texts: `StatExplore-1.6.2-ATA-Pilot-Kit`, QA program `StatExplore-1.6.2-portable.zip` (README_KIT, Run_ATA_Pilot.ps1,
  ata_controller.spec comments, build_kit.py). Kit NOT built (needs the frozen build).
- `tools/ata_configured`: env_template (0.11.2 / v1.6.2, new `ATA_LEGACY111_ZIPS`), run_configured_suite adds test_v0112.

## Files
qa/ata_adapter/README.md (0.11.2 section on top), controller/adapter.py, review.py, runtime.py,
launcher/README_KIT.txt, Run_ATA_Pilot.ps1, ata_controller.spec, build_kit.py, tests/test_v0112.py (new),
tools/ata_configured/env_template.bat, run_configured_suite.bat, docs/v1.6.2/WS_ATA_NOTES.md.

Inherited tests, successor edits only (version pins / CANDIDATE_RULE filters, as the template did):
qa/ata_adapter/tests/test_v090, test_v0100, test_v0101, test_x143, test_x144, test_x15 ... test_x19, test_v0111
(keeps 0.11.1 as history, exactly as the template treated test_v0110: current-version, kit-name and README-first-line
assertions moved to test_v0112); tests/test_a6_ata.py (only the ADAPTER_VERSION assert + a comment line; the V15 /
SX-ACC lines are left to the kit workstream); tests/test_b2_fix.py (`_fake_tree` modules + test_v0112).

## Tests (logs in E:\sx_v162_work\scr\ata\logs)
- `qa/ata_adapter/tests` (all): 242 passed, 221 skipped (env-gated) — qa_adapter_tests.log
- `test_v0112.py -k Legacy0111` with `ATA_LEGACY111_ZIPS` = the three v1.6.1 archives + `ATA_FIXTURES_ZIP`: 1 passed
  (LEGACY_STRICT_REPLAY consistent; source/frozen 49+2 / 32 GUI; killed recorded failures; refused as current) —
  legacy0111.log. Single interpreter (CPython 3.11); `ATA_XVER_PYTHONS` (3.13) not set.
- `test_v0111.py -k Legacy0110` with the v1.6.0 archives (regression of the old legacy path): 1 passed — legacy0110.log
- `tests/test_a6_ata.py tests/test_b2_fix.py tests/test_b2_ata.py`: 80 passed, 1 skipped (env-gated) — root_tests.log

## Open items
- `src/statexplore/__init__.py` still says `__version__ = "1.6.1"` on dev/v162 ed166e1d; the README section states the
  candidate reports 1.6.2. The version bump is outside this workstream; until it lands, a candidate-source pilot run of
  adapter 0.11.2 will be refused (`application version mismatch`), as intended.
- Kit build, frozen digest, configured suite (incl. 3.13 replay) and the 0.11.2 pilots: integration / freeze.
- Merge with the kit workstream: tests/test_a6_ata.py touches different lines (expected trivial).

## Owner questions
None.
