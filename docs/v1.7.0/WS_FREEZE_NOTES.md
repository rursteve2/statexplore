# Workstream freeze — v1.7.0 freeze and qualification (developer side)

Branch `v170/freeze` from `dev/v170` d5a6570c (every v1.7.0 workstream and the internal v1.6.4 corrections merged:
fix / run / rec, infra, oracle, cfa, path, meas, gui, res, integ, kit, rec7), worktree `<drive>/sx7_frz`. Recipe:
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
- ATA runtime inventory bound: pre-build `<v1.7.0 work folder>/build_pre1` (from d5a6570c; same R runtime: no R library or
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

## 3. Merge of v170/fix2 (final-review fixes) and the build commit

The final independent review of d5a6570c was HOLD (F-1, F-2, F-7, F-8, F-9 P1; F-3, F-10 P2; P3 items); workstream
fix2 corrected them (`docs/v1.7.0/WS_FIX2_NOTES.md`). v170/fix2 1c133d76 merged into v170/freeze without conflicts.
After the merge:
- registers `--check`: all up to date / 0 errors (fix2 regenerated the route roster and capability register for the
  new refusal id `sem.cfa.modification_not_interpretable`); the final-review findings are new defect rows
  R170F-F-1 … R170F-F-11 and R170F-H-1 (CORRECTED with the fix2 commits and their tests); owner question
  **OWN-FX2-01** (FIML row rule disclosure) added to `DECISIONS_v1.7.0.md` (decision register row OPEN_PENDING_OWNER).
- fix2's append-only provenance re-pin of the oracle fixtures changed their bytes (values unchanged), so the ATA x21
  byte copies were stale again: `build_x21.py` regenerated the four reference copies, `x21.REFERENCES` re-pinned,
  `X21_Checks.csv` / contract unchanged (`--check` reproduces); controller digest `2d9f1d7c…` (f170_rules).
- Tests after the merge (worktree): ATA adapter + runner 372 passed / 225 env-gated skips; records / docs 100 passed,
  3 historical-binding skips; kit files each in their own process: kit 10, kit_cases 6, kit_fq170 24, kit_owner_bundle 4,
  kit_release 12 passed (kit_fq170 / owner bundle first failed only because a long basetemp label pushed the assembled
  runner / bundle paths past their measured limits; rerun with short labels green).
- Two more fix2 rounds after the re-reviews were merged: d49f52d2 (merge ac060dd5; F-13 P2 MLR robust vcov check with
  refusal id `sem.cfa.se_unreliable`, F-14 scale-free preflight, F-6 / F-12 hygiene incl. the DEV-170-D02 allowance
  removed) and b7375719 (F-15 SEs withheld in every block, F-16 numerical-conditioning reason, line-break names, PLAN P4
  clarification). Rows R170F-F-13, F-14, F-6-12, F-15, F-16, LB-1 added (CORRECTED with the fix2 commits and tests).
  Every register `--check` up to date, `build_x21 --check` reproduces, controller digest unchanged (`2d9f1d7c…`), Excel
  checklist `--check` equal. Records / kit tests on the final merge: see section 4.
- This commit is the build commit (records + notes only on top of the final fix2 merge).

## 4. Pre-build checks on the final merge

On the merge of b7375719 (worktree, offscreen; logs `pd_*.txt` in the private freeze folder): records / docs + routes +
fx2 stats 100 passed, 3 historical-binding skips; kit files each in their own process: kit 10, kit_fq170 24,
kit_owner_bundle 4, kit_release 12, kit_cases (S170 from source) 6 passed. Earlier on this branch: ATA adapter + runner
tests 372 passed / 225 env-gated skips, `test_v0120` + `test_a6_ata` 37 passed / 3 skipped, LiveSource 1 passed.

## 5. Attempt 1 (build 32f51bde, superseded before the roster)

Build 32f51bde (portable `e81b11f3…`): self-test 38 OK, inventory = pin, ATA pilots source / frozen 55 + 2 + 32 GUI,
killed 36 + time-limit failures. The declared-skip probe on the clean source extract (suite-of-record environment)
stopped the chain: (1) 154 undeclared skips: the v1.7.0 SEM test guards looked for the developer checkout's
`r/library_v170` junction, which a `git archive` extract never has, so every SEM oracle / route test and the S170 kit
case would have skipped; (2) `test_f140_docs_readme_and_notes_state_the_private_candidate_honestly` failed on the
README phrase "not published yet" (FAUD-08: the shipped README stays state-neutral; the draft wording was applied
verbatim). Fixes (integrator decision, option a): one shared guard `tests/v170_rlib.py` (lavaan + semTools in the
libraries the app uses: `locate.r_library_extras()` honouring `STATEXPLORE_R_LIB_EXTRA`, then `locate.r_library()`,
i.e. the portable's merged rlib) used by every SEM test; the true source-layout test
`test_v170_sem_infra.py::test_INFRA_worker_loads_lavaan_and_semtools_from_library_v170` keeps its junction guard and is a
declared skip with the X04 justification (declarations 266 + 1). README phrase removed. Worktree counts unchanged
(cfa_oracle 31 + 1x, cfa_routes 38 + 3x, meas_invariance 37 + 1x, meas_quality 12, path_models 33, path_bootstrap 16,
sem_infra 86, res 5 files 41). Attempt-1 outputs kept in the private freeze folder `superseded_32f51bd`; nothing carried.

## 6. Attempt 2 (build adf7b7d5, superseded at the configured ATA run)

Build adf7b7d5 (portable `c4e82e5b…`, src_digest `b7c5ce98…` = attempt 1): self-test OK, inventory = pin, pilots
55 + 2 + 32 GUI; skip probe on the clean extract: **0 undeclared** after 6 more declarations (273 in total): the
source-layout test above and the five strict history xfails (DEV-170-03 / DEV-170-D01; pytest reports an expected
failure as skipped; category SUPERSEDED, the corrected-variant tests named). The one-process 62-file probe also showed
`test_v170_res_stress` orphan-check failures (six Rscript workers of other modules' session fixtures alive in that
process); the real `v170_res` stage composition (the six res files in one process) passes 44 / 44 incl. the 1M-row and
cancel tests: a probe-composition artifact, not a defect. Q1 runner environment reproduced before Q1
(`STATEXPLORE_R_LIB` = the portable's merged rlib, `STATEXPLORE_R_LIB_EXTRA` unset): the shared guard finds lavaan /
semTools there; path_models + meas_quality + sem_infra 130 passed, 1 skipped (the declared one).

The configured ATA qualification run was **REJECTED** (492 testcases, 488 passed, 4 failed; 3.13 unittest failed):
test-side gaps of the adapter 0.12.0 successor (the configured suite had never run in qualification mode before).
Fixed in `qa/ata_adapter/tests` only (successor edits mirroring 0.11.0 for x20; controller unchanged, digest `2d9f1d7c…`):
- `test_negative_controls.py` `CASES`: + `x21.case_map()` (ATA-228 … 233 were missing from the inventory).
- `test_v090.py::Legacy080::test_080_identity_and_manifest_controls` and
  `test_xver.py::LegacyReplay::test_xver01_relabelled_legacy_archive_is_not_current_evidence`: the relabel helpers
  add `**x21.FILES` and use the current manifest field set `review._M0120` (was `_M0110`).
- `test_v0120.py::LiveSource`: the x21 worker and the ATA-233 red control run in a subprocess with the candidate source
  alone on `PYTHONPATH` (in the configured suite an earlier test had imported an older `statexplore`: "No module
  named 'statexplore.analysis.sem'"), on the candidate's bundled R (`ATA_CANDIDATE_PORTABLE_DIR`: R + merged rlib) when
  set; no `r\library` junction in the extract is needed any more.
  The subprocess uses the application's interpreter (`ATA_SUITE_PYTHON`, the project venv), so the stdlib-only second
  interpreter (3.13) of the configured suite runs the live check too (it failed there in-process before as well).
Red: `ata\out_q` (adf7b7d5, 4 failed + 3.13 failed), `ata\out_q_fix1` (after the first two edits: 2 failed, the
manifest-shape part), `ata\out_q_fix2` (3.13: LiveSource ran under the stdlib interpreter); green: `ata\out_q_fix`
(worktree tree, same frozen archives): ACCOUNTED QUALIFICATION RUN 492 / 492 + 15 subtests, 3.13 unittest 181 ok,
RUNNER_RC=0. **P4 (disclosed, not changed: controller pinned)**:
`review.py` line 213 prints only the adapter / contract version strings when the contract-FILE digests differ, so the
refusal reads "written by adapter 0.12.0 / ATA-CONTRACT-1.11.0, not 0.12.0 / ATA-CONTRACT-1.11.0" (misleading; the
digests are the cause).

## 7. Attempt 3 (build 70b39c49, superseded after the suite of record)

Build 70b39c49: pilots 55 + 2 + 32 GUI, skip probe 0 undeclared / 0 failed (general, kit and res processes), runner
F170 bound + PREFLIGHT CLEAN (409 files), configured ATA ACCOUNTED 492 / 492 + 15 subtests (RUNNER_RC=0). Suite of
record NOT_RECONCILED: 10690 PASS, 2 FAIL, 5 ERROR, 271 declared skips, 0 undeclared:
(1) `test_v170_integ_fx2_stats.py::test_FX2_privacy_lock_notes_and_tests_have_no_host_work_paths`: these freeze notes
named two drive paths (my error); replaced by neutral labels. (2) `test_v170_kit_fq170.py` (1 FAIL + 5 setup ERRORs
of the real runner assemblies): the suite-of-record root `<drive>/sx170sor` (10 characters) put the v170_kit stage's
assembly at `...\tmp\bt_v170_kit\fq1700\` + the measured 227 characters = 260 > 259 (FileNotFoundError while
extracting the F151 runner): the FREEZE163-02 path class for the suite-of-record root; the root is now 5 characters
(`<drive>/s7`: 255). The known `tests/test_gui.py::test_analysis_builder_runs_regression` timeout did not occur in
this suite of record (PASS). No application byte changed (src_digest `b7c5ce98…` in every attempt).

## 8. Attempt 4 (build 94b87fd2, stopped before the suite of record)

Build 94b87fd2 (portable `3bce8a8f…`): pilots 55 + 2 + 32 GUI; stopped during the skip probe on the integrator's
request: the independent acceptance run on the BUILT portable found a P1 (matplotlib excluded in
`packaging/statexplore.spec` while `viz/sem_diagram.py` imports it: the SEM diagram and kit S170 A03 / E01 fail in the
frozen exe). The self-test `--full` does not touch the SEM diagram, and the S170 case had run only from source in the
freeze so far; from the next build the S170 kit case runs on the built exe right after the build, before any long run.
Fix on v170/fix2 f8844083 (spec, frozen self-test renders a SEM diagram, `tests/test_v170_integ_fx2_spec.py`,
matplotlib notice), merged; defect row R170F-ACC-1. The next commit is the build commit of attempt 5. Native-R check on this build's bundled R:
`tools/integ170/sem_example_reference.R` reproduced `examples_expected_v170.json` exactly (max relative difference 0).

Records (independent evidence review, E-1 / E-2):
- Offline G4: the runner rules of F170 keep offline as a REQUIRED round (REQUIRED, never DEFERRED; PENDING_OWNER until
  run); the owner deferred it (OWN-170-10). Both describe the same open item; offline is NOT passed.
- Declared skips: "predeclared" means declared before THIS attempt's suite of record, not before any run. The v1.6.3
  list (266 rows) was extended during the attempts by 6 rows, each justified: the source-layout test
  `test_v170_sem_infra.py::test_INFRA_worker_loads_lavaan_and_semtools_from_library_v170` (X04 justification) and the
  five strict history xfails (DEV-170-03 / DEV-170-D01: `test_v170_cfa_oracle.py::test_B02_mlr_scaled_test_vs_predeclared_variant`,
  `test_v170_cfa_routes.py::test_B07_mlr_sb2001_vs_predeclared_oracle_variant` x 3,
  `test_v170_meas_invariance.py::test_D02_mlr_scaled_difference_vs_oracle_predeclared_variant`; category SUPERSEDED,
  pytest reports an expected failure as skipped): 272 rows.

## 9. Attempt 5 (build da12531a, superseded by the kit E03 fix)

Build da12531a (merge of fix2 132ea7ee; portable `aad3c16a…`, src_digest `e7bf57f8…` = the tree digest: `build.bat`
sets `PYTHONPATH=<tree>\src`, so the venv's installed statexplore is never packaged): self-test OK incl. the new SEM
diagram check (svg / pdf / png); **S170 on the built exe right after the build: 23 / 23 PASS**; pilots 55 + 2 + 32
GUI; skip probe 0 undeclared / 0 failed; native-R check: `sem_example_reference.R` on the bundled R reproduced
`examples_expected_v170.json` byte for byte. Real-display kit (run in parallel with the chain): 530 / 532 PASS
(-NativeDialogs 9 / 9): (1) `S170.E03.stress_cancel_no_orphans`: an Rscript descendant of the kit process from an
earlier case was alive at the orphan check (S170 alone passes). Root cause found by fix2: a real race,
`AppState.r_session()` started two R workers for two concurrent callers and leaked one; fixed with a lock (c0ddc9ac,
`tests/test_v170_integ_fx2_rleak.py`), the E03 and kit-end checks are baseline-relative; defect row R170F-ACC-2; (2) `V16.power.cancel` stray R: V16 diffs the MACHINE-WIDE `tasklist` Rscript list, and the
parallel chain started Rscripts at that moment (concurrency artifact). **Rule from here: the real-display kit runs
alone (no job that starts R alongside: no suite of record, ATA, probe or pilots).** No suite of record or Q1 / Q2 was
run on da12531a (every pass must be on the final bytes); the configured ATA dry run was stopped when the E03 fix arrived (no result kept).

## 10. Attempt 6: frozen candidate 3d2316f9 (results)

Build `3d2316f9c3df75801374d7aa395372003e86a318` (fix2 c2167776: R-worker race fix, R170F-ACC-2); `_build.json` 1.7.0,
candidate null, clean, src_digest `dd5a0e33…` (= the tree digest; `build.bat` sets `PYTHONPATH=<tree>\src`).
Hashes: portable `7850e9094d9d2570feeeef426c93d3c070045716ee20ac6e1eaf10e672213ecf`, exe
`f76fc4a23d24d88f6faf480ef56cddc0f2f879a5c61ddde9a96e6bd8580fba19`, source (git archive) `fa49daa0…`, kit `20953966…`,
ATA kit `ed8517c5…`, Setup.exe (not an asset) `24c61468…`. Recipe order (kept for the next version): build ->
self-test -> **S170 on the built exe** -> full real-display kit **alone** -> acceptance slot (another agent, no R job of
mine) -> pilots / skip probe / runner / configured ATA -> suite of record (`SOR_RUNNING`) -> Q1 / Q2 alone
(`Q_RUNNING`) -> interrupt demonstration (alone) -> records.

| Step | Result | Evidence (private freeze folder / release folder) |
|---|---|---|
| `--selftest --full` | OK (incl. SEM diagram SVG / PDF / PNG) | `logs\selftest.txt` |
| Runtime inventory | CANDIDATE_INVENTORY_1.7.0, 8957 files, 163 packages, `cfffa717…` = pin | `Candidate_Runtime_Inventory_1.7.0.json` |
| Tree diff vs v1.6.3 portable | 10803 -> 10881 files; 78 new; 9 changed (README, exe, THIRD-PARTY-NOTICES, base_library, `_build.*`, teaching manifest / SEM lessons, rlib lock) | `treediff_v163_v170.json` |
| S170 on the built exe | 23 / 23 PASS | `kitx_s170\…\results` |
| Kit SX-ACC-1.7.0-1, real display, alone | **532 / 532 PASS**, 0 FAIL / BLOCKED; `-NativeDialogs` 9 / 9 | `kitx\…\results` (`8c20624f…`) |
| ATA 0.12.0 pilots | source / frozen 55 CONTRACT_PASS + 2 REFUSAL_PASS + 32 GUI_PASS; killed 35 + genuine time-limit failures | `ata\pilots` (frozen `7cd47618…`) |
| Skip probe (clean extract, SoR env; general / kit / res processes) | 1292 + 56 + 44 testcases, 14 skips all declared, 0 failed | `skipprobe` |
| Runner F170 | assembled from the frozen source, root `<drive>\q7` (5 characters); hashes / provenance / acceptance / recovery / offline (19 programs) / collect / groups / inventory / ata / seal; PREFLIGHT CLEAN (409 files) | `fq\*.log` |
| Configured ATA (qualification mode) | ACCOUNTED 492 / 492 + 15 subtests, RECONCILED; 3.13 unittest green | `ata\out_q` (recon `47e7de29…`) |
| Roster / suite of record (root `<drive>\s7`, both addition libraries) | 10973 nodes / 70 stages; **RECONCILED: 10702 PASS, 0 FAIL / ERROR / NOT_RUN, 271 declared skips, 0 undeclared** (1 declaration unused: `test_REL161_privacy_derivative_on_the_f161_runner`); the known `test_gui.py::test_analysis_builder_runs_regression` timeout did not occur (PASS, 3.7 s) | reconciliation `075fc9da…` |
| Q1 | **91 stages: 70 PASS_WITHIN_SCOPE + 21 REVIEW_REQUIRED, 0 FAIL / BLOCKED**; every v170 SEM stage's skips are exactly the declared ones (skip_reconciliation reconciled) | `SX_F170_Q1_20261225_045328_1ef95870.zip` (`c19373fa…`) |
| Q2 | **45 stages: 36 PASS_WITHIN_SCOPE + 9 REVIEW_REQUIRED, 0 FAIL / BLOCKED** | `SX_F170_Q2_20261225_063135_1ca51a64.zip` (`089de6b2…`) |
| FREEZE163-02 root check (bound runner) | 5-character root accepted; 9 characters refused (v170_kit 262 > 259), 10 refused (v163_kit 260 > 259) | `logs\rootcheck.txt` |
| FREEZE163-03 demonstration (frozen runner modules = bound runner's, frozen source) | 14 / 14 checks OK (interrupt by STOP_F170, tree dead, attempt sealed append-only, resume refused while the stop file exists, retry 16 / 16, both seals verify, no late writes, control alive) | `DEMO_F170.json` (`e6c785b3…`) |
| Native R | worked-example reference on the bundled R byte-identical to `examples_expected_v170.json` | `logs\native_r.txt` |
| Excel checklist `--check` | equal to its regeneration (worktree; no dialog wording change since) | `logs\excel_check_pre.txt` |
| Owner bundle SX170OB | 37 files, `SHA256SUMS.txt` `f59af2298a85ea648362e7b64e0be7f4150ffa00b47dfb69f8d48a6e08519d5f`; relocated preflight READY; `G4_offline = OWNER_DEFERRED` | `bundle\out\SX170OB`, `bundle\preflight_relocated.txt` |

Tool fixes after the build (application bytes unchanged; disclosed deviations):
- Evidence sanitizer false positive on R S4 slot syntax: the generic e-mail check read `sx_fit@Model@ceq.JAC` (emitted
  by `analysis/sem/fit_blocks.py` into every executed SEM script) as an address; exactly that token is exempt inside a
  slot chain, identity checks first (f4805f96; `tests/test_v170_register_sanitizer.py`, red on the old tool).
- Release assembler on its first real portable: base / recommended packages of the historical lock live in
  `R/library`, not `rlib` (3c916918; `tests/test_v170_kit_release.py`, red on the old tool).
- P4 (not changed, controller pinned): `review.py` line 213 prints only version strings when contract-file digests
  differ (see section 6).

Records: FREEZE163-02 / -03 and R164-04 CORRECTED with the frozen Q1 and the interrupt demonstration (`make_registers.FROZEN`
= `make_register.FROZEN` = 3d2316f9); register rows F001 – F007 PASS (raw; Disposition PENDING_REVIEW), F008
OWNER_DEFERRED (OWN-170-10), F009 / F010 PENDING (owner), F011 PASS (section 11); OWNER_ATTENDED_STEPS FINAL with the
frozen values; release notes finalized for the frozen candidate (no placeholder, register statuses current);
`test_REC170_documents` successor edit for the finalized heading (RP-1).

## 11. Evidence, privacy and release assets (private; nothing pushed, tagged or published)

- Raw private ZIPs (release work folder `private\`): runner `runner_bound_raw.zip` `5d0b9ce5…` (the bound F170 runner,
  run outputs excluded), evidence `evidence_raw.zip` `9099b29e…` (suite of record, ATA pilots + configured suite,
  real-display kit, S170 on the built exe, Q1 / Q2 sealed packages, binding, identity / tree diff / inventory,
  FREEZE163-03 demonstration, skip probe, declared skips, freeze logs, rehearsal contract).
- Sanitized derivatives: evidence `sanitize_evidence_v151` (after the slot-chain fix, section 10) -> `evidence_s1.zip`;
  runner `sanitize_evidence_v151` + `privacy_derivative` -> VERIFIED (positive control 6 -> 0).
- Release assembly `tools/release/mk_release_v170.py --check` then `--out` (release work folder `out\`):
  **8 assets, both privacy gates PASS**, `assets\SHA256SUMS.txt` `1219fd29223978caa7a5c2de6f9eeba42843004287360c9ae7f68787b4a35052`
  (copy: `qualification/ASSETS_SHA256SUMS_v1.7.0.txt`): portable `7850e909…`, source `fa49daa0…`, kit `20953966…`, ATA kit
  `ed8517c5…`, runner (public derivative) `945049f0…`, evidence `d95bf6d6…`, PF v0.19.0 / v0.19.1 public `f706523e…` /
  `c6ed26c9…` (preserved, pinned). Spec `allow_no_citations = true`: the records cite register rows and archive
  hashes, not evidence member paths, so no member-path citation was checked.
- Gate changes made at the freeze (integrator decisions, tools only, red / green tests in `tests/test_v170_kit_release.py`;
  application bytes unchanged): (1) the gate accepts the evidence sanitizer's own tokens exactly (`REDACTED-USER` as a
  user segment, the junit host attribute value `REDACTED-COMPUTER`); (2) reviewed residuals are declared by **exact member + exact value**
  (`CATEGORY|member|value`), identity categories (runtime host / user, the identity file's e-mails / computers / names)
  can never be declared, every line must be used; (3) the private identity file gained a `probes` key: the synthetic
  test address moved there from `emails` (backup of the old file kept beside it); a probe may only be declared by exact
  member + value and must never equal or contain a real identity value (refused otherwise). USER_PATH_ANY and
  HOSTNAME_ATTR keep their full scope.
- Reviewed residuals `qualification/release_allow_v170.txt` (287 lines; 0 identity values, checked against the
  identity file): **third-party binaries / data in the portable** 71 (build paths of upstream builders inside Qt,
  pyarrow, scipy, R package binaries and data, and the PYZ of StatExplore.exe that bundles them), **synthetic fixtures,
  test values and regex / template fragments** 213 (source tree tests / docs / tools, ATA kit tests, runner components,
  test ids inside the evidence), **synthetic probe** 1 (`tests/test_v151_evid_sanitizer.py`), **PF public archives** 2
  (already published with v1.6.3). The sanitizer tokens need no line after change (1).

- History privacy gate (RP-4): `tools/v161_privacy/host_gate.py --git --range 2f3a4ec9..<records head>` with the
  identity file: **PASS** (739 items, 0 hit rows; 6 allowed by the private history allow file = the committed
  `allow_synthetic.txt` minus its two lines without a blob in this range, plus three reviewed synthetic junit host
  values in `tests/test_v170_kit_release.py`, `tools/sanitize_evidence_v151.py`, `tests/test_b2_ata.py`). Re-run on the
  final head after this note; the report is kept with the private evidence.

## 12. Open items and owner decisions

- G4 (owner): offline OWNER_DEFERRED (OWN-170-10; the F170 runner rule keeps it REQUIRED: the same open item, not a
  pass); matched timing PERF170-REV-1 and real Excel §2.23 PENDING_OWNER; owner bundle SX170OB ready.
- Owner questions: INT-170-01 … -12 ratification (incl. INT-170-09 FREEZE163-02 / -03 re-record as corrected in F170 —
  now verified on the frozen build), OWN-164-01, OWN-164-02, OWN-FX2-01 (FIML row rule), OQ170-01, OQ170-02,
  PERF170-C1 / -C2, carried OWN-TIME-01 … -04 and PERF163-C1 / -C2.
- Disclosed P3 / P4 (not changed): R164-05, R164-10, R170E-P3-5, R170E-P4-3, R170G-7-LABELS; R164-11 owner decision;
  `review.py:213` message (P4); runner POSIX branch untested; the declared-skip list grew by 6 justified rows during the
  attempts (section 8).
- Independent final review (Fable) sign-off of attempt 6 and of the post-build tool commits pending.

## 13. Status

Frozen candidate 3d2316f9 qualified on its frozen bytes (raw results above; verdicts are the independent final review's). This records commit and the tool commits after the build change no application byte (`src/statexplore/**`, `packaging/**`).
