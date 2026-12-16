# Workstream freeze — v1.6.0 freeze and qualification (developer side)

Branch `v16/freeze` from `dev/v160` 19c44f2. Worktree `E:\sx_v16_freeze`. Integrator-delegate for build metadata,
registers, release notes, README, kit contract docs and ATA binding files. Scratch / evidence: `E:\sx_v160_work\freeze\`
(logs also in `E:\sx_v160_work\logs\freeze_*`). Nothing pushed, merged or published.

## 1. Freeze blockers closed

| Item | Result | Commit |
|---|---|---|
| `docs/v1.6.0/manual_acceptance_v1.6.0.md` (the kit builder refuses a 1.6.0 kit without it) | written on the v1.5.1 pattern: §0 identity, §1 kit SX-ACC-1.6.0-1 483 / 12 (V16 31, G16 5, I16 4, A16 2, W16 33 + inherited 408), ATA 0.11.0 / 1.10.0, PF v0.18.0 + runner F160, §2 real-display operator steps 2.1-2.19, §3 offline (mandatory, OWN-160-02), §4 matched performance (mandatory, PERF-REV-1), §5 deferrals, §6 recording sheet | 0cbd895 |
| WS_KIT_NOTES §4.6 / §9: `--protocol-revision tools\perf_protocol_v160_rev1.json` on the matched `init` (labels v160 per the revision) | done | 0cbd895 |
| Teaching-library pin `TEACHING_LIBRARY_MANIFEST` stale (ifix3 / prefreeze changed lessons after the round-2 pin; `test_v151_kit::test_KIT151_teaching_manifest_pin_is_the_shipped_library` failed, the kit check T15.library_loads would FAIL on any build) | re-derived 84c3c78c…; previous pin kept in the comment | 0cbd895 |
| PF121 / PF128 / PF130 | **disclosed gap, not filled** (below) | — |

**PF121 / PF128 / PF130 (protocol 10).** Protocol 10 asks, per campaign, for README, contract JSON, synthetic datasets,
independent expected values, reference scripts, verifier, native results, raw warnings, acceptance addendum and
manifest, frozen independently of the implementation. None of the three has such a folder, and building one now would
mean generating new independent references at the freeze, not packaging existing ones:
- PF121 (questionnaire / multilevel MI plans): the related evidence exists elsewhere (C1 / C2 calibration of I01 / I03 in
  `tests/fixtures/v160/PF123_mi_calibration/`, source tests `test_v160_mi_pmm / _multilevel / _items`), but no
  frozen PF121 campaign (native mice replay fixtures with expected values) exists.
- PF128 (R education): fresh-Rscript verification of every shipped route runs in the source suite
  (`test_v150_rcode_*`, `test_v160_prefreeze_educode`, `test_v160_*_educode`), with no archived campaign folder.
- PF130 (integrated candidate qualification): by design candidate-specific; protocol 10 says to keep candidate-specific
  application evidence outside the immutable reference library. It is the FQ160 gate evidence (G0-G6) of this candidate.

They stay ABSENT in `CAMPAIGN_INVENTORY_v0180.csv` (PF v0.18.0 unchanged, no rebuild / re-pin) and are listed as
`SX160-KL-PF018-GAPS` in the defect register and the release notes. Owner decision if they must be filled before
publication (option: build PF121 / PF128 campaigns from the existing tests' generators with native references, then
rebuild + re-pin PF v0.18.0 → a new PF hash, no candidate rebuild needed because PF is not in the portable).

## 2. Freeze attempts (all evidence kept)

| Attempt | Commit | Portable SHA-256 | Outcome |
|---|---|---|---|
| build 1 | 0cbd895 | (`E:\sx_v160_build_pre1`) | used only to bind the ATA runtime inventory: the real build reproduced `INVENTORY_PIN_160` f1d7f1a1… exactly → `INVENTORY_BOUND_160 = True` (13857de) |
| attempt 1 | 13857de | 6e112014… (exe b15b8c3f…) | **rejected**: frozen ATA pilot ATA-222..227 FAIL (`KeyError 'fa_pca'`), every frozen A3 GUI case BLOCKED (GUI worker exit 0xC0000409). Root cause: PyInstaller only collected statically imported modules; `statexplore.extensions.ws_*` (pkgutil discovery) and the pages they register by "module:callable" strings were missing (only ws_agreement / ws_reliability were in the build). Also found by the binding dry run: 4 runner binding defects (section 3). Evidence `E:\sx_v160_work\freeze\attempt1_13857de\` (portable, kit, ATA kit, pilots, source extract) and `E:\sx_v160_build_13857de` |
| attempt 2 | 71197dc | c789cd19… (exe 2c38ad58…) | spec fixed; frozen pilots all pass (49 + 2, 32 GUI); **suite of record NOT_RECONCILED**: 9682 pass, 8 FAIL, 264 skips of which 4 undeclared (section 5). Evidence `E:\sx_v160_work\freeze\attempt2_71197dc\` (incl. `sor\run\junit`, `sor\run\reconciliation.json`) and `E:\sx_v160_build_71197dc` |
| **frozen candidate (attempt 4)** | **3b4309b** | **92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647** | the suite-of-record generator puts the portable `rlib` on `R_LIBS_USER/SITE` for the source stages and clears them before ata_configured (3b4309b, test in `test_v160_kit_fq160_bind.py`); full configured ATA suite checked beforehand with that environment: 447 passed + 15 subtests (`attempt3_4c76cfd\ata_full_check.txt`). `src_digest` d1530477… identical in all four builds: no application source changed after attempt 1 |
| attempt 3 | 4c76cfd | b0079d71… (exe 627f4d51…) | test successor rules, ATA 0.11.0 fixes, FQ160 tool fixes (section 5); frozen pilots 49 + 2 / 32 GUI pass; suite of record stopped after suite_g1: 24 FAIL, all fresh-Rscript replays ("there is no package called 'jsonlite'", "Missing R packages"): the generated suite environment no longer put the portable `rlib` on `R_LIBS_USER/SITE` (the portable R has no site library). Root cause: one environment cannot serve both the source stages (need R_LIBS for fresh Rscript) and the ata_configured stage (its empty-library negative controls must not find packages through R_LIBS) - exactly the F151 split (suite stages with R_LIBS, configured suite without). Evidence `attempt3_4c76cfd\` |

Fix for attempt 1: `packaging/statexplore.spec` (+ `tests/test_v160_kit_frozen_collect.py`: static check of the spec and
of every dynamically reachable module; with `SX_BUILD_XREF` it checks a real build's PyInstaller xref — red on the
13857de build `redgreen\frozen_collect_red_13857de_build.txt`, green on the 71197dc build
`redgreen\frozen_collect_green_71197dc_build.txt`). Selftest `--selftest --full` had passed on the broken build: it does
not touch v1.6.0 routes; the frozen ATA pilot and kit are the frozen checks.

## 3. Runner F160 binding defects (found by the first real binding; fixed in edab4c9, red 13857de / green)

1. `bind_f160.put()` split every path on '.', so `runtime.StatExplore.exe`, `runtime._internal/statexplore/_build.json`,
   `contract_files.contracts/*.json` became nested garbage keys (hashes "bound" while the real keys stayed unbound).
2. The offline contract's `binding_rule` sentence mentions the placeholder marker: `offline` and `seal` refused a fully
   bound contract, and the rebind guard treated it as a skeleton → `open_placeholders()` (values only; `reference_*`
   exempt, as f160_offline's rule).
3. Every round required `contracts/perf_f160.json` sealed, but `perf` binds it from the owner-attended calibration and
   matched session → Q1 / Q2 could never run first (the binding's own comment says "'perf' only before the PERF round").
   Now only the PERF round requires it (port patch of `require_bound`); `seal` leaves it a placeholder and is run again
   after `perf`. Protocol 11 allows performance as a distinct run on the same bytes.
4. `mk_runner` wrote `contracts/stage_inventory_f160.json` with CRLF on Windows; `seal` compares it byte for byte with
   the LF inventory and always refused.
Tests `tests/test_v160_kit_fq160_bind.py` (4): red on 13857de (4 failed, `redgreen\runner_bind_red_13857de.txt`), green
(`redgreen\runner_bind_green.txt`); `test_v160_kit_fq160.py` 14 passed.

Runner defects found while running the suite of record of attempt 2 (71197dc); tooling only (not in the portable). In
that run they were worked around without changing the frozen tools; the fixes (19f3b22, 7477fa5, d1269de, 5c6fa59,
3b4309b; tests in `tests/test_v160_kit_fq160_bind.py`) are part of the final freeze 3b4309b, whose suite of record used the
generated files unchanged (no wrapper):
5. `roster_freeze.py` treated any declaration containing '[' as an fnmatch pattern, so the 242 exact parametrized node
   ids of the declared-skip roster "matched nothing" and the roster was refused. Kept in the final roster: the same ids written as
   escaped patterns (`[` -> `[[]`, `max 1` each; equivalent under the F160-SKIPS/1 rule; `skips\declared_f160.json`).
6. `mk_suite_of_record.py` generated no R runtime: the clean extract has no `r/library`, so the R worker could not start
   (first launch: suite_g1 171 errors; evidence `attempt2_71197dc\sor\aborted_noR\`). In that run: the unchanged generated
   `suite_of_record.bat` called from `sor\sor_wrapper.bat`, which sets the frozen portable's runtime exactly as the F151
   suite stages / collect_groups do (`STATEXPLORE_RSCRIPT`, `STATEXPLORE_R_LIB(_EXTRA)`, `R_LIBS_USER/SITE` = the portable's
   `R` / `rlib`, `R_PROFILE_USER` / `R_ENVIRON_USER` to non-existent files; the private HRS test file stays the locally authorized
   default as in every developer run - a second launch that pointed `STATEXPLORE_HRS` at a non-existent file produced 11
   undeclared skips in suite_g1 and was stopped, evidence `attempt2_71197dc\sor\aborted_hrs\`). Fix: `--app` /
   `--extra-lib`; 7. (3b4309b) R_LIBS for the source stages, cleared before ata_configured (attempt 3 evidence).
Two more runner defects surfaced while binding / starting Q1 on the frozen candidate (tooling only; fixed on the branch
after the freeze commit and applied to the bound runner copy as documented, the candidate bytes are untouched):
8. `bind_f160.py ata` crashed (`int(dict)`): `run_configured_suite`'s `recon.json` states subtests as a dict of counts.
   Fix d662610; the bound runner's `bind_f160.py` was replaced by that version (diff
   `freeze\fq\bind_f160_postfreeze.diff`, 17 lines; frozen copy kept as `fq\bind_f160_frozen_3b4309b.py`, SHA-256
   3f3f79a1… -> eabfe3b1…).
9. The first Q1 was BLOCKED at once (`Runner file changed: Run_Combined_Qualification.bat`, archive
   `Results\SX_F160_Q1_20261216_014647_8c77c654.zip`, session moved to `Q1_blocked_1`): `runner.local_manifest()`
   checks the inherited F151 `SHA256SUMS.txt`, which lists the modules the port rewrites. Fix 86168db (`mk_runner`
   restates the hashes of the same file list, history copy `SHA256SUMS_F151.txt`); applied to the bound copy with the
   same function (`fq\reseal.py`; previous file kept as `fq\SHA256SUMS_bound_before_reseal.txt`). No binding value
   changed (the list holds no binding output).
Owner / integrator decision (open): the shipped runner ZIP should be assembled from the fixed tools; the candidate
source ZIP (3b4309b) contains the pre-fix `tools/fq160` for defects 8 and 9 (5-7 are in it). Options: (a) accept
(the runner is its own qualified artifact with its own hashes; no product byte depends on it), or (b) re-freeze once
more (product bytes would differ only in `_build.json` commit) and rerun every stage.
An earlier detached launch was stopped after 2 minutes (wrong launcher), evidence `attempt2_71197dc\sor\aborted_launch1\`.

## 5. Suite of record of attempt 2 (71197dc): failures and their fixes (red = the 71197dc run, green = 4c76cfd)

| Node / item | Root cause | Fix (commit) |
|---|---|---|
| `tests/test_alpha3_audit2_3.py::test_aud8_03_effect_size_spellings_find_exactly_the_anova_family[omega]` | inherited assertion "the word omega finds exactly the ANOVA family" predates the v1.6.0 McDonald's omega reliability routes, which the search now also (correctly) finds | successor rule in the same test: for the plain word "omega" the expected set is the ANOVA family + `rel_omega`, `rel_omega_h`, `rel_ordinal`; every other spelling unchanged (76d79fa) |
| `tests/test_v140a1.py::test_aud136_03_inventory_is_static_unique_and_matches_case_source` | pinned 345 + 51 + 12 = 408 kit checks; SX-ACC-1.6.0-1 has 483 (the kit workstream revised the other inherited kit tests, not this one) | successor rule: + the checks of V16 / G16 / I16 / A16 / W16 (75); the inherited subset assertion unchanged (76d79fa) |
| `qa/.../test_negative_controls.py::EvidenceControls::test_baseline_unmodified` | the configured (env-gated) test's case map stopped at x19; adapter 0.11.0 plans ATA-220..227 | + `x20.case_map()` (f255841) |
| `qa/.../test_negative_controls.py::EndToEndControls::test_w0d03_worker_that_cannot_start` | **controller defect**: for an x20 case the controller writes `x20_config.json` before starting the worker; the "never started but has output" evidence check did not know this controller input, so a worker that cannot start gave EVIDENCE_INVALID instead of BLOCKED | `adapter.py` allow-list += `x20_config.json` (f255841; controller digest d45dae40… -> d4fda1f6…) |
| `qa/.../test_negative_controls.py::GuiSeamFailFast` (2) | environment of my suite-of-record wrapper: `STATEXPLORE_R_LIB_EXTRA` pointed at the whole portable `rlib`, so the empty-library negative control still found every package | extra library = the approved-additions library only (`E:\sx_v160_work\rlib_v160`, GLMMadaptive), `R_LIBS_*` unset (`mk_suite_of_record --app --extra-lib`, 5c6fa59); both pass |
| `qa/.../test_v090.py::Legacy080::test_080_identity_and_manifest_controls`, `qa/.../test_xver.py::LegacyReplay::test_xver01_relabelled_legacy_archive_is_not_current_evidence` | the relabelling controls built a "current" manifest from the 0.10.0 digests (x14..x19, `_M0100`); 0.11.0 adds the x20 digests, so an earlier safeguard fired with another message | the controls use the 0.11.0 digests and `_M0110` (f255841) |
| 4 undeclared skips (`test_v160_infra_hooks::test_SCHEMA012_v151_app_cannot_read_012`, 3 × `test_v160_infra_x04` source-layout tests) | they need a git checkout / the developer `r/library_v160` junction; a clean extract has neither | declared (RUNTIME_CONDITION, max 1 each, justification in `skips\declared_f160.json`); they ran and passed in the developer broad runs |
| ata_configured "JUnit header totals differ (truncated?)" | pytest-subtests adds 15 passed subtests to the header without testcase elements | `check_junit.py` takes the number from the stage log (5c6fa59) |

Red evidence: `attempt2_71197dc\sor\run\logs\suite_g2.log`, `suite_g5.log`, `ata_configured.log`, `reconciliation.json`;
targeted green runs before the re-freeze: the two successor tests 14 + 19 passed, the 6 ATA controls passed with the
configured env (`ata_env_t.bat`), `qa/ata_adapter/tests` 228 passed / 219 env-gated skipped, `test_v160_kit_fq160_bind`
8 passed.

## 4. Results (frozen candidate 3b4309b)

### 4.1 Identity (G0)

| Artifact | SHA-256 |
|---|---|
| `StatExplore-1.6.0-portable.zip` | `92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647` |
| `StatExplore.exe` | `5066ef9837fd266c8868e7cd1d446da342b28b727076dcff70af185609dddf15` |
| `statexplore-1.6.0-source.zip` (comment = 3b4309b47641b6deb65977f7d58f5e85f158ab63) | `b6f3f2be14b7e87c09c4ddd1e606926e948712d20a1991cadf971568280b525e` |
| `StatExplore-1.6.0-Setup.exe` (not a v1.6.0 asset; installer publication deferred) | `49f8aae6b1a4b8add615679c03fe6ab013a844fec8b7c42ac8ce7c86ac692444` |
| `StatExplore-1.6.0-Acceptance-Kit.zip` (SX-ACC-1.6.0-1) | `9aa72e7a559eec840ed4b30f4964017f1b5145b0e606ce7f1933d28255148e5c` |
| `StatExplore-1.6.0-ATA-Pilot-Kit.zip` (adapter 0.11.0, controller digest d4fda1f6…) | `e15a8ca34e9cb2e07107b1fba765b0e932636741b9773f15299ee069f6acc2d5` |
| PF v0.18.0 private / public-1 (unchanged, pinned in f160_rules) | `606117b2…ad6ba4d2` / `0b954b22…0238c21e` |

`_build.json`: version 1.6.0, candidate null, clean, commit 3b4309b, src_digest d1530477… (536 files), Python 3.11.1,
PyInstaller 6.22.3. `--selftest --full`: OK. ATA runtime inventory of the build = `INVENTORY_PIN_160` (8882 files, 159
packages). Runner binding (`E:\sx_v160_work\freeze\fq\FQ160\…\BINDING_F160.json`): hashes, provenance (ancestry
2d8f5fd + 241076d + fa919a9), inventory, acceptance (483 / 12), recovery, offline (19 programs), groups bound.

### 4.2 ATA pilots (G2)

Source (clean extract, offscreen GUI) and frozen (kit controller, real display): **49 CONTRACT_PASS + 2 REFUSAL_PASS, 32
A3 GUI_PASS**, runtime 8882 files verified; killed pilot (`--timeout 3`): genuine BLOCKED cases (evidence for the
configured suite). Archives in `E:\sx_v160_work\freeze\ata\pilots\`.

### 4.3 Suite of record (G3)

Clean extract of the source ZIP, roster frozen before the run (9957 node ids in 41 stages, 264 predeclared skips,
`skips\declared_f160.json` SHA-256 7798cea1…), ATA env, candidate runtime: **RECONCILED — 9693 PASS, 0 FAIL, 0 ERROR,
264 declared skips, 0 NOT_RUN** (22:17–00:32). Evidence `E:\sx_v160_work\freeze\sor\run\` (JUnit per stage, logs,
`reconciliation.json`, `suite_manifest.json`). Skips by category (all 264 declarations hit, 0 unused, 0 undeclared): 244 RUNTIME_CONDITION (240 pandas-3
copy-on-write parametrizations / no-op controls + the 4 source-layout tests), 11 HISTORICAL_BINDING, 6 ENV_PRIVATE, 2
SUPERSEDED, 1 REAL_DISPLAY. Compared with the inherited v1.5.1 roster (251 declared skips): the same inherited skips
plus the v1.6.0 ENV_PRIVATE / source-layout ones; nothing hard-coded, every row in the declared roster with its reason.

### 4.4 Q1 attempts (runner 1.0.0-F160.0, operator agent, network monitored)

- Q1 attempt 1: BLOCKED at start (`Runner file changed`, runner defect 9 above).
- Q1 attempt 2: stopped after `frozen_acceptance` = BLOCKED_OR_INTERRUPTED: inside the runner's work folder the kit had
  481 / 483 PASS; B3.c23.replay and F1.man01.fresh_equal were refused by the application with `PathTooLongError`
  ("the destination folder path is too long for Windows ... at most 259 (long paths are not enabled)"). Root cause: host
  path depth, not the product - the bound runner lived at
  `E:\sx_v160_work\freeze\fq\FQ160\StatExplore-1.6.0-Qualification-Runner\` (F151 used a short root); the refusal
  itself is the correct inherited long-path behaviour. The bound runner was moved unchanged to `E:\sx160fq\` (binding
  and manifests path-independent; `local_manifest()` 172 files OK, status unchanged); sessions kept as `Q1_blocked_1`,
  `Q1_blocked_2_longpath`. The standalone real-display kit run (4.5) used a short enough path and passed 483 / 483.
- Q1 attempt 3 (`E:\sx160fq`, 01:5x–05:30): 62 stages, raw **45 PASS_WITHIN_SCOPE, 15 REVIEW_REQUIRED, 2
  BLOCKED_OR_INTERRUPTED** (`SX_F160_Q1_20261216_053010_80b0b202.zip`). The two BLOCKED were runner stage-body defects
  (defect 10, fixed c15635e, applied to the bound runner: `f160_stages.py`, diff `fq\f160_stages_postfreeze.diff`;
  frozen copies in `fq\bound_frozen_copies\`): `v160_other` (an empty predeclared stage) ran pytest without file
  arguments and collected the whole tree (ROSTER_EXTRA_ROW); `pf018` read `c['inputs']` (KeyError) instead of the
  discovered archive. Retried with the runner's own `--retry-blocked` in the same session (original stage folders kept;
  retry in `retry_<id>`): `v160_other` PASS_WITHIN_SCOPE (0 nodes, stated as "nothing to run, not a test result"),
  `pf018` REVIEW_REQUIRED (archive identity verified against the pin; per-campaign comparator re-execution is not
  implemented - PF v0.18.0 gap).
- **Q1 of record: `SX_F160_Q1_20261216_053307_7eb35a02.zip` (SHA-256 20ebb6c6…3cee6): 46 PASS_WITHIN_SCOPE, 16
  REVIEW_REQUIRED, 0 FAIL / BLOCKED / NOT_RUN stages.** Developer triage of every REVIEW_REQUIRED (not the G5
  independent review): 13 source-suite stages are REVIEW only because of skips (NOT_RUN rows: suite_g1 6, g3 1,
  g4 12 (11 HRS-data-absent skips of the runner's real-data exclusion + 1 declared; label corrected after G5 P4-2), g6 234, g7 4, v150_rcode / carry / migui 1 each, v150_other 3, v151_other 3, v160_infra2 4, v160_infra 4,
  v160_prefreeze 1; 0 FAIL, every skip reconciled, as F151); `matched_power`: 12 / 12 matched exact pins PASS
  (MATCHED_IDENTICAL), Q2-POWER-ENV FAIL because the inherited anchor is the owner's historical Q1 host (Python 3.14 /
  Windows 11) - same disposition as F151; `pf017`: 6 predeclared NOT_RUN campaigns + 2 REVIEW (inherited F151
  disposition); `pf018`: above. Evidence pinned with `bind_f160.py evidence --after-review` on this developer triage so
  that Q2 could run on the same bytes; the G5 fresh-context review must still examine Q1 and Q2.

### 4.5 Acceptance kit on the real display (G2)

`Run_Acceptance.cmd <portable>\StatExplore.exe -RealDisplay` (kit SX-ACC-1.6.0-1 from the frozen build): **483 / 483 PASS,
0 FAIL, 0 BLOCKED**, 12 measurements recorded (e.g. cancel latency 2.69 s / 1.22 s, 54B search 48.6 s, peak working set
342.6 MB), 16 native dialog interactions from the UI Automation process, **0 Qt widget dialogs**; results ZIP
`StatExplore_v1.6.0_Acceptance_Results_20261216_012825_072.zip` (SHA-256 999d9ccb…). Standalone `-NativeDialogs`: N1
**9 / 9 PASS**. Automated real-display evidence, not a person's session. The §2 operator steps of the manual plan were
not performed by hand (their automated counterparts are the kit cases listed there).

### 4.6 Configured ATA (G2)

`run_configured_suite.bat` with the private env (`ATA_REQUIRE_FROZEN=1`, frozen controller of this kit, frozen + killed
archives of 4.2, legacy 0.3.3–0.10.1 archives): **ACCOUNTED (QUALIFICATION RUN): 447 testcases passed + 15 subtests**,
CPython 3.11 and 3.13; bound with `bind_f160.py ata`.

### 4.7 Q2 (same bytes, after the Q1 evidence pin)

`SX_F160_Q2_20261216_071603_4fad25b9.zip` (SHA-256 803bf2cb…d0bb035): 40 stages, **32 PASS_WITHIN_SCOPE, 8
REVIEW_REQUIRED, 0 FAIL / BLOCKED / NOT_RUN**. Developer triage: `path_long` = the inherited long-path refusal under a
152-character TEMP (the application refuses with the stated limit; same disposition as F151); `matched_power` = host
anchor (as Q1); `suite_g1`, `suite_g4`, `suite_g6` and `q2_v160_adversarial` = declared skips only (q2_v160_adversarial:
80 PASS, 4 declared privacy-env skips, reconciled); `pf017` (inherited) and `pf018` (identity only) as in Q1. Q2 passed
`ata`, `ata_adverse`, `ata_timeout`, `portable_relocated`, `q2_recovery`, `frozen_acceptance`, `native_dialogs` and every
v1.6 method stage incl. `q2_v160_independent_seeds`.

### 4.8 Owner-attended G4 — prepared, not run

- Offline: contract bound in the runner (19 programs of the candidate, candidate hashes, ps1 af27d407…); rehearsal
  contract for the v1.5.1 portable `freeze\offline\rehearsal_contract_v151.json` (ps1 hash equal). Commands:
  [OWNER_ATTENDED_STEPS.md](OWNER_ATTENDED_STEPS.md) A1 / A2.
- Matched performance: session `E:\sx_v160_work\perf\G4_v160` initialised with PERF-REV-1 (4 artifacts verified
  against the official sums, 3 planned blocks ~2.3 h each, ~6.6 h). New workloads: driver estimates at the freeze give
  2.85 h for all new ids (> 2.5 h cap, split into two groups), 2.45 h for the inherited MI / TE ids; calibration + timing
  ≈ 10.6 h. **Total ≈ 17 h in ~8 owner windows vs OWN-160-20's ~11–12 h** (owner decision; nothing changed).
- `bind_f160.py perf` accepts one calibration summary; three calibration sessions need a merge step (tooling).

### 4.9 Open items / owner decisions

1. G4 offline and matched performance (owner-attended) - PENDING. Block plan decided: OWN-160-21 / PERF-REV-2 (e3a8be3,
   committed before any candidate measurement): B1–B3 matched + calibration / timing A of the four heaviest new-only
   workloads ≈ 10.5 h; the other new-only workloads get a developer-run functional smoke (not run yet).
2. G5 fresh-context AI review of Q1 / Q2 and the evidence - PENDING (Q1 evidence was pinned on developer triage so Q2
   could run on the same bytes).
3. Runner tool fixes after the freeze commit (defects 8, 9, 10) applied to the bound runner copy: accepted and disclosed
   (OWN-160-22), no re-freeze.
4. PF v0.18.0: PF121 / PF128 / PF130 absent; per-campaign comparator re-execution not implemented (`pf018` = identity).
5. The JUnit / runner evidence contains the host name (`hostname=` in pytest JUnit); the evidence ZIP must pass the
   sanitizer / identifier gate before publication (G6).
6. The §2 operator steps of the manual plan were not performed by hand; automated real-display kit evidence only.

## 6. Publication bundle (OWN-160-23; assembled, NOT published)

`tools/release/mk_release_v160.py` (no rebuild) wrote `E:\sx_v160_work\publish\` (`assets\` + `SHA256SUMS.txt`,
`RELEASE_MANIFEST.json`, `RELEASE_BODY_DRAFT.md`, `ledgers\`) and the hand-finished body `RELEASE_BODY.md` (G4 deferral
stated plainly). Assets: the exact frozen portable, source, acceptance kit and ATA pilot kit; PF v0.18.0 public-1
(rebuilt deterministically = the pinned 0b954b22…); the 8 INT-151-11 derivatives (OWN-160-13); two privacy derivatives:
- `StatExplore-1.6.0-Evidence.zip`: built from a raw evidence folder (suite of record JUnit / logs / reconciliation,
  kit results, ATA pilots + configured recon, Q1 / Q2 archives incl. the blocked attempts, binding, post-freeze runner
  diffs, red / green logs) passed through `tools/sanitize_evidence_v151.py sanitize` (157 members changed: host / user
  redacted, manifests re-issued; ledger `publish_work\evidence_public.LEDGER.csv`); its `verify` reports 0 privacy hits,
  0 parse errors and only pre-existing manifest notes (the intentional `ata_adverse/bad_checksum.zip` adverse control;
  `candidate_SHA256SUMS.txt` lists files that are separate assets). The Q1 / Q2 archives inside are therefore
  derivatives: their SHA-256 differ from the pinned private originals (BINDING_F160 quotes the originals).
- `StatExplore-1.6.0-Qualification-Runner.zip`: the bound runner (run outputs excluded) through
  `tools/v160_closeout/privacy_derivative.py` (VERIFIED; 6 members redacted - the inherited F151 capture
  `a6/capture5.zip` carries the withheld folder identifier, as the 1.5.1 runner did; ledger `publish_work\runner_pub\`).
First builder run refused (identifier gate: that runner capture), kept as `publish_work\refused_run1`. Second run: 15
assets, identifier gate PASS. Extra scans over all 15 assets (scratch scripts in `freeze\gate\`): computer name, the
Windows account name in path form (`Users\<name>`, `home/<name>`; positive control: 14 hits in the raw evidence), the
second user identifier and the withheld folder: 0 hits. Bare first-name and e-mail scans: only public, intended or
third-party occurrences (LICENSE copyright holder / `AppPublisher`, third-party citations in R / SciPy texts, the
GitHub account in URLs, a synthetic test address) plus ONE pre-existing real e-mail occurrence in
`docs/release-audit-v1.0.0.md` (the commit author address, in every source ZIP since 1.0.0 and in public git metadata) -
inside the frozen source ZIP, so it cannot change without a re-freeze (owner / coordinator decision).

### 6.1 Bundle after the G5 review (GO, f6cee02)

Rebuilt into `E:\sx_v160_work\publish\` (previous bundle kept as `publish_work\bundle_v1`): the evidence now also
holds the raw calibration replicates of the OWN-160-09 refusals (folder `calibration`: `m01_med`, `v02_amd`,
`mi_c1_c5`; 0 identity hits in them) and `ledgers/DERIVATIVE_LEDGER_v1.6.0.csv` (= the committed
`docs/v1.6.0/qualification/DERIVATIVE_LEDGER_v1.6.0.csv`: every changed member of the two privacy derivatives with
original / derivative SHA-256 and redaction counts; runner 8955941… → 2e8dbd7f…, Q1 20ebb6c6… → eedfce1c…, Q2
803bf2cb… → 392f086c…; the sanitizer is deterministic - the same derivative hashes as in bundle v1). New
`StatExplore-1.6.0-Evidence.zip` 9f608f596a3444fcb9701d919f479bfa8a741ef97da6412d7741279321b1a71c; every other asset
unchanged. `RELEASE_MANIFEST.json` / `RELEASE_BODY.md` label the runner a privacy derivative of `runner_bound_raw.zip`;
`publish_work\QUALIFIED_SHA256SUMS.txt` lists the qualified raw runner, `BUILDER_INPUT_SHA256SUMS.txt` is the
builder's input list (it needs the copied asset's hash). One builder run was refused on a directory-style citation in
the release notes (reworded; `publish_work\refused_run3`).
Scans on the final bundle (15 assets + body + manifest): identifier gate (withheld folder) PASS; computer name, second
user identifier and the account name in path form 0 hits; e-mail scan: only the accepted commit address (OWN-160-24) and
a synthetic test address in the source ZIP.
