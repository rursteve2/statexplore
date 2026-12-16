# v1.6.0 workstream K (kit) — qualification tooling: ATA extension, acceptance kit SX-ACC-1.6.0-1, runner F160, matched performance, offline kit, identifier gate / release builder

Branch `v16/kit` from `dev/v160` 1bea439 (A–F, H and integration fixes merged; G mediation, I MI and V AMD not merged:
every tool below takes their cases / workloads / stages by DATA and lists them as reserved). Nothing here builds the
frozen application or runs a real-display / owner-attended round: those need the frozen candidate (section 7).

| # | Deliverable | Status | Commit(s) |
|---|---|---|---|
| 1 | ATA versioned extension: runtime rule `CANDIDATE_INVENTORY_1.6.0`, adapter 0.11.0, ATA-CONTRACT-1.10.0 (+ ATA-220..224) | DONE (inventory PROVISIONAL until bound to the real build, by design); source pilot 48/48 + 32 GUI + 55 anchors | 15a4dd3 |
| 2 | Acceptance kit SX-ACC-1.6.0-1 (408 / 12 inherited + V16 31; fixtures 50S / 52S; originals removed) | DONE for the merged workstreams (V16 31/31 PASS from source); GUI depth PARTIAL (2.5) | ea84658, c238826 |
| 3 | Runner F160 overlay: rules, bind / seal, Q1 / Q2 lists, roster freeze, suite-of-record generator, JUnit reconciliation, assembly | PARTIAL: tools DONE and tested; the inherited stage code still reads `f151` (port listed in 3.6) | 362736e |
| 4 | Matched performance harness SX-BENCH-FROZEN 1.1.0 + new-workload driver + `perf_block.bat` + dry run | DONE (dry run 3 baselines OK); new-workload sizing NEEDS-OWNER (4.9) | df7f539 |
| 5 | Offline kit (OWN-160-02) | DONE; elevated round never executed (owner); v1.6 kit cases pre-bound | 902a314 + follow-up |
| 6 | Identifier gate wired into `mk_release_v160.py` | DONE; real-derivative gate PASS (8 assets, 0 hits) | 9a6bd1c |

## 1. ATA versioned extension (adapter 0.11.0, ATA-CONTRACT-1.10.0)

**Contract pinned.** ATA-CONTRACT-1.10.0 = ATA-CONTRACT-1.9.0 byte-identical (every 1.3 … 1.9.0 contract file, row,
tolerance, reference, case map and fixture; scorers `x14 … x19`, `contract.py`, `display.py` unchanged — pinned by
`test_v0101.SCORER_PINS`, re-asserted in `test_v0110`) + five A1 cases. The 43 inherited cases, 2 refusals, 32 A3 routes
and 55 anchors keep their expectations; a current run plans `IDS_110` = 48 cases. `worker.R` (`WORKER_R_PIN`) and
`r/packages.lock.json` (`BASELINE_LOCK_PIN 812edbf6…`) unchanged. Adapter 0.10.1 archives (v1.5.1 2d8f5fd: source
`7f7b21fe` f71b4db8…, frozen `f317699e` 2a4dea95…, killed `41554466` 737d9ce0…; controller digest 24424b80…) replay with
`--legacy` (`review.LEGACY['0.10.1']`, `CANDIDATE_RULE['0.10.1'] = '1.5.1'`, `ATA_LEGACY101_ZIPS`).

**Runtime rule `CANDIDATE_INVENTORY_1.6.0`** (PACKAGES.md §5 / WS_INFRA_NOTES X04 spec, items 1–6 all done):
- `reference/runtime/Approved_R_Package_Additions_1.6.0.csv` = the 14 rows of 1.5.0 byte-identical + `GLMMadaptive,0.9-9,v1.6.0 S07/X04 (owner D1): AGHQ GLMM routes L04/L05/L10`; `ADDITIONS_PIN_160 = 498ebfa7…`.
- `CANDIDATE_160 = '1.6.0'`, `INVENTORY_160` (`Candidate_Runtime_Inventory_1.6.0.json`, 8882 files, 159 packages),
  `INVENTORY_PIN_160 = f1d7f1a1…`, `INVENTORY_BOUND_160 = False`, `RULE_CANDIDATE_160` in `RULES` / `CANDIDATE_RULES`,
  `rule_files()` branch, `RULE_CURRENT = RULE_CANDIDATE_160`. Every 1.5.0 / alpha.7 / alpha.6 rule, file and pin unchanged.
- PROVISIONAL inventory built by `reference/runtime/emulate_160.py` (new): the published v1.5.1 portable runtime
  (verified = the bound 1.5.0 inventory first) + `rlib/GLMMadaptive` merged with `packaging/build.py`'s own
  `merge_extra_library` + the lock regenerated with build.py's R command / JSON formatting. `verify_candidate` on the
  emulated runtime against the Alpha.2 anchor: **8882 files verified** (exit 0).
- `launcher/build_kit.py` refuses while `INVENTORY_BOUND_160` is False. INTEGRATOR (build time):
  `python reference/runtime/build_inventory.py <dist>/StatExplore`; equal to `INVENTORY_PIN_160` → set
  `INVENTORY_BOUND_160 = True`; otherwise review the JSON diff, commit, set the pin (rerun `test_v0110`). Expected
  difference risk: none if the build machine's `r/library` equals the v1.5.1 bundle (it was copied from it).
- The source pilot sets `R_LIBS=rl` (adapter L414); with `--rlib <emulated or real rlib>` GLMMadaptive is inside rlib,
  so the X04 item 6 concern is met for frozen and emulated runs.

**New cases (controller/x20.py, DATA-DRIVEN).** `reference/x20/build_x20.py` is the single source: case map
(sub-configurations), check table (`X20_Checks.csv`, 49 rows → 36 contract check ids), byte copies of the independent
campaign references (SHA-256 pinned twice: `X20_References.csv` and `x20.REFERENCES`), input bundles (byte copies of
the campaign CSVs). Tolerance tiers are the workstreams' binding ones (CF 1e-10, SF 1e-7, PAR 1e-4, rel 1e-3 for SE / df,
EXACT for counts / ids). Nothing expected comes from the application.

| Case | Route ids (exact) | Positive (oracle) | Refusal control |
|---|---|---|---|
| ATA-220 reliability | R01 typed, R04, R08 Feldt | alpha raw / std, Feldt CI, item-rest, alpha-if-deleted vs PF107 numpy + native psych::alpha | `r07.kr.non_binary` |
| ATA-221 agreement | `A01.cohen.unweighted`, `A05.icc.twoway_random.agreement.single` | kappa, SEs, p_o / p_e, CI, z vs PF109 numpy + irr; ICC(A,1), F, CI vs PF110 McGraw & Wong + psych::ICC | `a01.kappa.weights_nominal` |
| ATA-222 factor | F01 typed | % / cumulative % vs PF111 eigensystem; listwise n | `f02.efa.too_many_factors` |
| ATA-223 structured mixed | L01 typed (crossed REML), NB2 AGHQ engine `GLMMadaptive` | fixed effects / SEs vs PF113 direct likelihood; NB2 RI+offset AGHQ beta vs PF114 numpy quadrature optimum | `l01.editor.free_form` |
| ATA-224 longitudinal | typed kind L06 (as registered) | centred quadratic growth (ML) beta / SE vs PF115 analytic oracle; n = 358 | `l07.time.undeclared` |

Reserved, never planned (`x20.PENDING`): ATA-225 mediation (G), ATA-226 MI (I), ATA-227 AMD (V) — add a CASES entry +
CHECKS rows + references in `build_x20.py`, rerun it, add the id to `x20.IDS` / the worker's `X20`. Power (H) has no typed
kind (no ATA case); its GUI / cancel path is kit case V16. The 1.10.0 cases are A1 only (`GUI_2XX_110 = GUI_2XX_19`).
Worker `worker/pilot_worker_x20.py` = application seam `src/statexplore/ata_pilot_x20.py` (byte-identical, pinned in
`test_v0110`), routed `StatExplore.exe --ata-pilot-x20` in `__main__.py`, hidden import in `packaging/statexplore.spec`;
the only extra worker argument is the declared configuration (`--config`, re-checked against `raw/configuration.json`).

**Tests.** `qa/ata_adapter/tests` (no ATA_* env): **228 passed, 219 skipped** (env-gated, as before). New
`tests/test_v0110.py`: versions, inherited contract / scorers unchanged, 0.10.1 legacy declaration, A3 plan, seam
equality, kit texts, 1.6.0 rule (additions == pin and extend 1.5.0, inventory == lock + additions, baseline package as
addition refused, edited list refused, extra / missing runtime file refused, reviewer refuses a 1.5.0 run as current),
x20 scorer positive control + red controls for every check kind, check table / contract / references / build script
reproduce the committed files. App-side: `tests/test_a6_ata.py tests/test_b2_ata.py tests/test_ata_pilot.py
tests/test_a7_acceptance.py tests/test_b2_fix.py` → 108 passed, 1 skipped. Source smoke of the five x20 cases through the
production code (worker in-process, then the scorer): **36 / 36 checks PASS** (scratch `E:\sx_v160_work\kit\ata\smoke_x20`).

**Inherited tests revised for the version bump only** (precedent 4a095b2 / v1.5.0 kit): `test_v0100.py` (1.9.0 assertions
moved to `IDS_19`, 1.5.0 rule named explicitly, the 0.11.0 additions excluded from the inherited reference digest like
the 1.9.0 ones), `test_v0101.py` (0.10.1 is now legacy), `test_x143/x144/x15/x16/x17/x18/v090.py` (current adapter /
candidate version tables), `tests/test_a6_ata.py`, `tests/test_b2_ata.py`. No tolerance, reference, expectation or count of
an inherited case changed. Kit texts (`README_KIT.txt`, `Run_ATA_Pilot.ps1`, `build_kit.py`, spec), README section,
`tools/ata_configured/env_template.bat` (`ATA_LEGACY101_ZIPS`) updated.

**1.6 Source pilot.** See "ATA source pilot result" in section 8 (run on the pinned tree 15a4dd3 in a scratch copy whose
`__version__` was set to 1.6.0 there only — the integrator owns the version bump — with the emulated 1.6.0 runtime).

## 2. Acceptance kit SX-ACC-1.6.0-1

**Contract pinned.** `contract.CONTRACT_VERSION = "SX-ACC-1.6.0-1"` = SX-ACC-1.5.1-1 unchanged (408 checks, 12
measurements; every case, id, measurement, threshold, order) + case V16 (31 checks, no measurement) = **439 / 12**.
Identity proven: the digest of the contract tables without V16 and with the fixture substitution undone equals the
SX-ACC-1.5.1-1 digest at 1bea439 (`87a535b0…`, `test_v160_kit::test_KIT160_contract_identity_inherited_408_unchanged`).
Two documented content changes, both owner / precedent based:
1. **OWN-160-14 fixture set.** `PINNED_FIXTURES`: `StatExplore_Test50_Reproducibility.sxp` → `StatExplore_Test50S_Reproducibility.sxp`
   (120f3e93…), `StatExplore_Test52D_Persistence.sxp` → `StatExplore_Test52S_Persistence.sxp` (e2ed978d…); consumed by
   cases 57, 59, A6 under the SAME check ids (57.52D.*, 59.50.* name the historical lineage; asserted facts unchanged:
   only the stored import-path folder differs). `contract.SUPERSEDED_FIXTURES` + `inherited_pins()` /
   `inherited_case_fixtures()` give the tables with the substitution undone; every earlier kit test's lineage digest is
   computed over them. `packaging/acceptance_kit/fixtures_SHA256SUMS.txt` updated. The two originals are **removed
   from the tree** (`git rm`), ledger `docs/v1.6.0/closeout/privacy/REMOVED_FROM_TREE_FIXTURES.csv` (path, SHA-256,
   size, replacement, retrieval `git show 1bea439:<path>`), note `tests/fixtures/v134/FIXTURES_REMOVED_OWN-160-14.txt`,
   `tests/fixtures/v134/SHA256SUMS.txt` lists only present files. Tests switched: `test_v136.py` (kit runner run),
   `test_a6_ata.py` (A6), `test_v140a1.py` (repository copies incl. the sanitized folder), `test_v134.py` (the inherited
   privacy check runs on the private copy when `SX_OWN16014_PARENTS` names it, otherwise the sanitized check above it
   carries the assertion), `test_v160_infra2_privacy_gate.py` (residual list now EMPTY; parent comparisons read the
   private copies via `SX_OWN16014_PARENTS`, declared skip otherwise; positive control on the parents; new ledger test).
   Private copies of the parents: `E:\sx_v160_work\kit\private_parents\` (never committed).
2. **Shipped-content pin** `TEACHING_LIBRARY_MANIFEST` re-derived for the v1.6.0 teaching library (12006e90…; v1.5.1 pin
   3a05b2a6… recorded in the source) — the merged workstreams changed the library, so T15.library_loads would otherwise
   fail on any v1.6 build (it already failed on 1bea439: `test_v150_kit` / `test_v151_kit` teaching-pin tests). **Re-derive
   it again after G / I / V merge** (same as v1.5.0 note 4).

**Case V16** (`acceptance/cases_v160.py`, data `acceptance/v160_data.py` generated by `tools/make_v160_kit_data.py` =
the ATA 1.10.0 reference data byte for byte; ONE source for both tools):
`V16.fixtures`; per family rel / agree / fa / mixed / long: `.result` (every number / count / route / engine row of
`X20_Checks.csv`), `.typed` (typed 0.12 record + identical stored record after project save / reopen), `.refusal`,
`.report` (Word + Excel contain every result table), `.edu` (educational R code available, no unsafe call);
`V16.gui.workspaces` (the 7 new workspaces in a real MainWindow, no unexpected dialog / slot error), `V16.gui.fa_refusal`
(Factor Analysis page refuses too many ML factors before R, on the page), `V16.lineage.stale` (D01), `V16.power.cancel`
(P06 Cancel → PARTIAL, not final, no stray Rscript), `V16.runtime.glmmadaptive` (bundled GLMMadaptive loads, 0.9.9 =
package_version("0.9-9")). Reserved: `contract.PENDING_CASES` G16 / I16 / A16 (never in the inventory).
Kit texts: README (contract, 439, V16 row, 50S / 52S), launchers name SX-ACC-1.6.0-1.

**2.5 Residual / PARTIAL.** GUI coverage per route family is presence + one on-page refusal; driving every new page's
full workflow (reliability / agreement / structured editor / long builder / power page interactions, Studio plot export
from the new payloads, education copy / export through the code window) is not in V16 yet — the workstreams' own
`test_v160_*_gui.py` cover them offscreen; the kit-of-record would need per-page drivers (estimate 1 day). Native dialogs:
the inherited N1 (9 checks) is unchanged; no new native dialog was added by the merged workstreams (none found).
The MI / data-lineage-in-MI / AMD checks wait for I / V.

**Tests.** `tests/test_v160_kit.py` (7: identity, substitution, inventory = case source, embedded data = ATA data,
changed embedding refused, evaluator positive + red, kit texts), `tests/test_v160_kit_cases.py` (V16 from source + a red
control; marked `r`; result in section 8). Inherited kit tests revised (successor contract: accept SX-ACC-1.6.0-1,
exclude V16 like earlier successor cases, digest over `inherited_pins()`): `test_a5_acceptance, test_a6_ata,
test_a7_acceptance, test_b2_kit, test_b3_kit, test_f140_kit, test_pb_acceptance, test_v150_kit, test_v151_kit`; run:
`test_v160_kit + test_v151_kit + test_v150_kit + test_f140_kit + test_b3_kit + test_b2_kit + test_pb_acceptance +
test_a7_acceptance` → 73 passed before the pin re-derivation (3 failures: the teaching pin ×2 — pre-existing on 1bea439 —
and a docstring line break), then the affected files 12 + 1 passed; `test_v160_infra2_privacy_gate + test_a5_acceptance
+ test_a6_ata + test_v140a1 -k aud136_04` 11 passed.

**Kit builder (unchanged).** `tools/make_acceptance_kit.py <dist\StatExplore> <fixture folder> <out>`: the fixture
folder = the 8 unchanged fixtures of the official v1.5.1 kit (`StatExplore-1.5.1-Acceptance-Kit.zip` → `fixtures\`) +
`tests\fixtures\v160\OWN160_14_sanitized\StatExplore_Test50S_*.sxp / _Test52S_*.sxp`; the builder verifies all ten against
the compiled pin.

## 2.6 Workspace workflows (case W16)

**What.** `src/statexplore/acceptance/cases_v160_gui.py` (`W16_CHECKS`, 33 checks; `case_w16(ctx)`; `CASES = [("W16",
case_w16)]`) drives every new v1.6.0 workspace through its REAL widgets in a real `MainWindow` (`cases_b2._with_window`
/ `_Win`: isolated profile, real pages, AppState, R worker; one window per workspace, so a crash, an unexpected dialog
or a slot exception fails that workspace's checks only). Buttons are clicked after waiting until they are enabled
(lesson "offscreen is not the real display"); completions are awaited on the page state, then on an idle AppState.
Not wired into the contract yet (the parent adds W16 to `contract.INVENTORY`; no measurement).

**Oracles (never the app's output).** Embedded pinned module `acceptance/v160_gui_data.py`, generated by
`tools/make_v160_gui_kit_data.py` (`--check` mode; whole fixture files or canonical-JSON extracts, SHA-256 of each
entry AND of the source fixture file recorded in `SOURCES`): PF105 data / hand-scored expected scores / definitions,
PF112 cont12 rotations (numpy oracle), PF117 med111_opp data + expected (numpy oracle), PF120 designs + expected_p04
(native R), PF125 long_gauss + growth_ranking (native lme4). Reused from `v160_data` (case V16 / ATA 1.10.0, byte-identical
to the fixtures, verified): PF107 / PF109 / PF110 / PF111 / PF113 / PF115 datasets and references. Closed forms written
in the case: cross-tabulation, numpy design-matrix rank, Wilson / Clopper-Pearson (scipy), the exact recruitment rule
(`Fraction`), Tucker congruence + exhaustive order/sign alignment, Rubin's rules with Barnard-Rubin df (numpy OLS per
completion + scipy t). Fresh Rscript for the exported educational code.

**Display rule.** Numbers are read from the display (rendered `QTextDocument` tables found by their heading, table
widgets, canvas marks, path-diagram labels) and must equal the reference within half a unit of the last shown digit
plus the fixture tier; numfmt's honest bound text ("< 100" for 99.99999999999997) is read as a bound. Stored values are
compared at the fixture tier as well.

| Workspace | Checks | Oracle | Widgets driven |
|---|---|---|---|
| Scale Development (Score definition tab) | `W16.scale.score_confirm`, `W16.scale.refusal` | PF105 D3 (mean, >= 50 %, q03 reversed): all 240 audit scores on screen and the confirmed `A_v1` (CF 1e-10) = `oracle_pf105.py`; lineage node and definition v1 confirmed; a weight on one item -> `[d02.score.weights_implicit]`, Confirm disabled, nothing created | name, item list checks, item table (range / reverse / weight cells), rule / min kind / proportion / score / structural combos, Preview, Confirm |
| Reliability | `W16.rel.alpha`, `.refusal`, `.edu_fresh`, `.switch_discards` | PF107 numpy + native psych (alpha raw/std, Feldt CI, item-rest r, alpha if deleted) on screen and stored; typed R01; KR-20 on non-binary `[r07.kr.non_binary]` before R; the code window's "Your analysis in R" (default tab) copied (clipboard = code, no unsafe call) and exported WITH data -> fresh Rscript `rel$total$raw_alpha`, `std.alpha`, `alpha.drop` = PF107 native (CF 1e-10); Run then immediate project switch -> neither project gets the result, STALE note shown | route / option combos, ordered item selector, Run, `CodeDialog` (the app's code window) Copy / Export |
| Agreement | `W16.agree.kappa`, `.icc_plot`, `.refusal` | PF109 numpy + native: n, kappa, se, se0, po, pe, CI, z on screen and stored; confusion-matrix heat map (incl. Total margins) = cross-tabulation of the CSV; PF110: ICC(A,1) estimate / F / CI on screen and stored, the ICC-forms canvas draws a point-range at the reference estimate and interval; linear weights on nominal -> `[a01.kappa.weights_nominal]` + alternative, no positive result | route, rater selector, option combos, Run, Matrices tab, ICC-forms canvas (painted offscreen, marks read) |
| Factor Analysis | `W16.fa.pca`, `.efa_heatmap`, `.compare_select` | PF111 percent / cumulative (display, CF 1e-10), n, typed F01; PF112 ML m = 3 oblimin pattern and structure heat-map cells (display + 1e-4 after alignment), stored pattern / Phi 1e-4, criterion rel 1e-6; varimax 1e-4; Tucker congruence shown for varimax vs the oblimin reference = congruence of the two PF112 reference solutions (abs 1e-3 + display); reference line reads 1; selection not recorded unconfirmed, recorded with the reason when confirmed; auto-delete disabled `[f09.auto_delete]` | items, tabs, per-route option widgets, Run PCA / Run EFA, heat-map kind combo, result list checks, reference combo, Compare, reason / confirm, Record selection |
| Structured Mixed Models | `W16.mixed.guided_preview`, `.fit`, `.typed`, `.free_form` | guided builder writes `y ~ 1 + x + (1 \| rater) + (1 \| item)` + crossing `rater x item`; preview rank / row count = numpy on the CSV; visible defaults REML / Satterthwaite; PF113 crossed REML estimate CF 1e-4 / se rel 1e-3 on screen and stored; typed L01 (see open defect); `q(1)` -> `[l01.editor.free_form]` in Preview and Fit, nothing run | outcome / grouping / relation combos, predictor selector, Write the formula, formula editor, Preview, Fit |
| Longitudinal Growth & Covariance | `W16.long.fit`, `.typed`, `.refusal` | PF115 oracle G2 quadratic RI ML: c0..c2 estimate / se on screen and stored, n; plots pass `viz.payload.check`; fitted equation; typed L06 (see open defect); units blank -> `[l07.time.undeclared]`, nothing added | mode / outcome / subject / time / form / random / residual / method combos, units, times, Fit |
| Simulation Power | `W16.power.planning`, `.sim`, `.cancel`, `.refusal`, `.code` | PF120 native R: ICC width n 68 / Bonett 68 / width, ICC power n 39, alpha n 142 / Bonett 139, LoA n 74 (from the page text); recruitment table = exact rule (21 / 30 at 0.3, capacity 10 -> 30 / 43, 3 / 5 clusters); fixed 12-replicate run: attempts, power and MC interval on screen = Wilson (or Clopper-Pearson at 0 / all) of the shown counts, stored interval 1e-12; Cancel (4000 reps) -> "PARTIAL result — not final", status partial, flag p06.partial_result, whole batches, buttons reset; true variances -> `[p01.true_variance_in_analysis]`, nothing running; "Your analysis in R" shown = clipboard, no unsafe call, seed in code | planning spin boxes / combos and their buttons, recruitment fields, MC mode / reps / batch / arms / sizes, Run simulation, Cancel, Your analysis in R |
| Multilevel Mediation & Moderation | `W16.med.within_between`, `.refusal` | PF117 numpy oracle: path-diagram indirect labels (within 0.1689, between -0.3693) = ind_within / ind_between (display + 1e-4), stored 1e-4, "414 observations in 40 clusters" on the Estimands tab; decomposition none -> `[m01.conflated_levels]` in output and refusal line, nothing computed | route, slot / option widgets (via the page's form filler), Run, Path diagram tab (painted), Estimands tab |
| Structured Model Discovery | `W16.amd.search`, `.refusal`, `.transfer` | PF125 native lme4: logLik abs 1e-6, df, AIC / BIC abs 2e-6 per candidate, ranking order EXACT, AIC on screen; cross-engine roster -> `[v01.amd.incompatible_likelihood]` before any fit; Transfer: the confirmation question (answered Yes, text recorded, asked once) -> the Longitudinal builder holds the exact model (digest), provenance shown, workspace opened, search unchanged | roster / outcome / subject / time / method combos, units, covariate selector, form / random / residual checks, Run search, Transfer |
| Missing Data & Imputation (I07 contrast editor) | `W16.mi.contrast`, `.contrast_refusal`, `.contrast_switch` | real mice run (m 3, maxit 2) and pooled lm, then contrast 1 x g=b vs 0.2, greater: estimate / se / df / t / p rel 1e-8 = Rubin + Barnard-Rubin computed from the set's own completed data (numpy OLS + scipy); shown row of "Custom pooled contrasts" = oracle; schema 1.1, upper bound Inf, same set; empty editor `[UI-MI-CON-EMPTY]`, zero weights `[i07.contrast.invalid_spec]`; project switch clears basis / contrasts, `[UI-MI-CON-NO-BASE]` | freeze / plan / confirm / run, analysis / slot widgets, Pool, editor weight cells, name, null, alternative, Add contrast, Run pooled analysis with these contrasts |

**Fixtures check.** `W16.fixtures`: every `v160_gui_data` and `v160_data` entry verifies its pin; the generated MI data
(`cases_g15.write_fixtures`, `g15_mi.csv`) equals `contract.GENERATED_FIXTURES`.

**OPEN DEFECT found by W16 (reported).** A result fitted on the Structured Mixed Models or Longitudinal page has NO
typed record: `Project.add_result` -> `registry.configured` refuses `mixed_structured` / `mixed_longitudinal` because the
page path stores the `StructOptions` keys (`contrasts, diagnostics, influence, interval_label, long,
max_influence_clusters, nsim, plot_paths, plots, predict, seed, trajectory_x, vpc, vpc_at`) as result options, which the
AnalysisSpec does not declare ("undeclared option(s)"). `project.typed_status(res)` = ("refusal", ...). The V16 API path
passes only declared options and is typed, so V16 cannot see this. `W16.mixed.typed` / `W16.long.typed` state the
contract and FAIL on this tree; the test lists them in `OPEN` and asserts they fail for exactly that reason (remove
from `OPEN` when fixed). Owner of the fix: workstreams E / F (declare the options, or keep page-only options out of
the stored options) — integrator decision.

**Tests.** `tests/test_v160_kit_gui.py` (6): ids stable / unique / prefixed and = the group table; `v160_gui_data.py`
re-derived byte for byte from the fixtures (tool `render()`), each source SHA = the fixture file; a changed embedding is
refused; the display rounding reader (positive / negative / bound controls); W16 from source offscreen (every id once;
all PASS except the two OPEN checks, which fail with "undeclared option(s)"); red controls in one run of the med + power
windows: PF117 ind_within perturbed by 1e-3 -> `W16.med.within_between` FAIL, mediation refusal line disabled ->
`W16.med.refusal` FAIL, application recruitment rule off by one -> `W16.power.planning` FAIL, every other check PASS.
Run: `cmd.exe /c 'E:\sx_v160_work\t_kit.bat gui2 tests\test_v160_kit_gui.py -s'` -> 6 passed in 80.9 s (the W16 case
itself 62.8 s offscreen).

**What remains.** Not driven: the Scale Development "Development assistant" tab (R10), Agreement Bland-Altman /
Krippendorff / Kendall / SEM routes, FA retention / bootstrap / save scores, mixed GLMM / AGHQ via the page, long
within-between and nonlinear modes, power curve / factor recovery simulation, moderation route, AMD validation,
MI joint tests / margin decisions / complete-case sensitivity. The educational-code export is exercised through the
application's code window (`CodeDialog`, constructed for the page's result) because the new workspace pages have no
code button of their own (except Simulation Power); a Visualization Studio round-trip of the new payloads is not
driven (canvas marks and payload checks are). Not yet run on the REAL display: the kit run of record (frozen candidate,
real display) must do that; on a real display the clipboard checks can be disturbed by another application holding
the Windows clipboard.

## 3. Qualification runner 1.0.0-F160.0 (overlay `tools/fq160/`)

Design: the published v1.5.1 runner ZIP (official SHA-256 9a83d3fe…) stays the inherited body byte for byte;
`mk_runner.py` verifies and extracts it and adds the F160 overlay + `contracts/stage_inventory_f160.json` + an UNBOUND
`BINDING_F160.json` + `RUNNER_SHA256SUMS_F160.txt` (assembled once; a rebind starts from a fresh copy).

- `f160_rules.py`: predeclared F160 rules — stage rules (suite_g1..8 round-robin, v150 / v151 unchanged, NEW
  `v160_<ws>` for infra2, infra, rel, agree, efa, mixed, long, power, ifix, close, kit and the reserved med / mi / amd
  (empty until merged, not a refusal)); acceptance rule (sealed SX-ACC-1.5.1-1 unchanged + exactly V16 with V16_IDS, no
  measurement, fixtures equal after undoing exactly the OWN-160-14 substitution, sanitized pins, no reserved case);
  ATA / runtime references (0.11.0, 1.10.0, 48 / 2 / 32 / 55, CANDIDATE_INVENTORY_1.6.0, 159, inherited configured
  inventory 429); perf / offline dispositions REQUIRED (OWN-151-01 / -02 deferrals do not carry); declared-skip rule
  (F160-SKIPS/1: exact node id or pattern, category from a closed list, justification, max; OWNER_APPROVED must cite an
  OWN id); Q1 / Q2 additions.
- `roster_freeze.py`: regenerates the stage file lists from the pinned clean tree, collects EXACT node ids per stage
  (`pytest --collect-only` in the suite environment), validates the predeclared skips against them, writes the roster
  (tree digest, per-stage nodes, declared-skip SHA-256); collect error / empty mandatory stage / declaration matching
  nothing → refused.
- `mk_declared_skips.py`: proposes F160-SKIPS/1 rows from the developer JUnit + the inherited v1.5.x skip reasons
  (categories by predeclared reason prefixes); unclassified reasons are listed, never declared.
- `mk_suite_of_record.py`: clean extract of the source ZIP (comment = commit checked, root `statexplore-1.6.0`), stage
  lists regenerated from THAT tree and required equal to the frozen roster (+ tree digest + declared-skip SHA-256),
  `suite_of_record.bat` (setlocal, ATA env.bat called first, TEMP / profiles on E:, offscreen, OPENBLAS 1, one pytest per
  stage with JUnit, per-stage exit log, final `check_junit.py`), `suite_manifest.json`. Run detached.
- `check_junit.py`: per-stage / total reconciliation against the roster (never a hard-coded count): every node exactly
  once, nothing outside the roster, NOT_RUN / FAIL / ERROR / SKIP kept distinct, every SKIP predeclared within its max,
  JUnit header totals = counted testcases; `RECONCILED` only when everything passed or was a declared skip.
- `bind_f160.py`: subcommands coverage, hashes, provenance (ancestry 2d8f5fd / 241076d / fa919a9 via read-only git),
  acceptance, ata, groups, perf, offline, seal, evidence, status; write-once, rebind refused; `coverage`: **36
  placeholders, 0 without an owning subcommand**.
- `mk_runner.py` stage inventory: **Q1 60 stages** (42 inherited F151 + 18 new: 15 `v160_*`, `identity_g0`,
  `route_registry_crosswalk`, `pf018`), **Q2 37** (28 inherited + 9 new: `pf018`, six v1.6 method stages,
  `q2_v160_adversarial`, `q2_v160_independent_seeds`); rebound: frozen_acceptance, ata, ata_configured, matched_power;
  separate rounds PERF / PERFNEW / OFFLINE REQUIRED.

Tests `tests/test_v160_kit_fq160.py`: **11 passed** (stage rules on the current tree — no v1.6 file falls into
`v160_other`; v1.5.x files keep the exact F151 stages / round-robin (compared with the published runner's `f151.py`);
acceptance rule positive + 8 red; rule vs the SEALED `acceptance_f151.json` of the published runner; declared-skip
validation; JUnit reconciliation (pass, undeclared skip, FAIL, NOT_RUN, extra node, truncated header); roster freeze +
suite-of-record on a synthetic clean tree and source ZIP (changed tree and wrong commit refused); binding placeholders /
rebind / acceptance subcommand; Q1 / Q2 lists; inherited lists = the published F151 stage inventory; assembly from the
published ZIP + coverage in the assembled folder).

**3.6 Not done (PARTIAL).** The inherited stage code (`runner.py`, `combined.py`, `f151_stages.py`, `bind_f151.py`,
self-tests) still imports `f151` and reads `BINDING_F151.json`. Remaining port (mechanical, ~0.5–1 day, must be
self-tested before binding): route `runner.py` / `combined.py` / stages to `f160_rules` + `BINDING_F160.json`
(`acceptance_contract()` → `contracts/acceptance_f160.json`; PERF / PERFCAL / OFFLINE rounds call
`sx_bench_frozen.py 1.1.0` / `perf_newwl_v160.py` / `f160_offline.py` instead of refusing DEFERRED); implement the
stage bodies of `v160_*` (= the generic suite stage with the F160 rule), `pf018` (once PF v0.18.0 exists),
`identity_g0`, `route_registry_crosswalk`, the two Q2 v1.6 stages (seed table `contracts/q2_seeds_f160.json` to
predeclare); extend `selftest_f151.py` negative controls to F160.
## 4. Matched performance harness (SX-BENCH-FROZEN 1.1.0)

Binding protocol: `docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md` Part A (pre-registered 2026-12-14); owner decisions
OWN-160-03 (owner-attended idle, never unattended) and OWN-160-12 (~3 attended blocks of ~2 h + 1-2 short blocks for the
new workloads, whole randomized repetition sets, thresholds unchanged, 2 warm-ups + 20 repeats). Nothing in the
protocol was changed; deviations: none (open points are listed in 4.9).

### 4.1 Files

| File | What |
|---|---|
| `tools/sx_bench_frozen.py` | SX-BENCH-FROZEN **1.1.0** (was 1.0.0). All 1.0.0 commands unchanged (`prepare`, `fixture`, `selfcheck`, `run`, `matched`, `compare`, `inner`); new `init`, `block`, `status`, `verify`, `compare-session`. |
| `tools/perf_newwl_v160.py` | SX-PERF-NEWWL-V160 1.0.0: new-workload driver (A7): calibration / timing / SOURCE_SMOKE sessions. |
| `tools/perf_newwl_v160_config.json` | Stub configuration (MI-W11, AM-W01, ME-W01): enabled later by data only. |
| `tools/perf_block.bat` | The one thing the owner lets run while idle: verify identities, attestation + Enter, exactly one block, next command. |
| `tools/perf_new_block.bat` | Same for one new-workload calibration or timing block (attestation + `pause`, then one driver session). |
| `tests/test_v160_kit_perf.py` | Pure / synthetic tests (no portable, no R). |

### 4.2 Design (changes limited to protocol A2 / A4 / A5)

- **N >= 2 artifacts**: `init --artifact LABEL=PORTABLE[,kit=FIXTURES,zip=PORTABLE_ZIP,kitzip=KIT_ZIP,sha256=HEX]`
  (repeated) or `--spec FILE` (`{"artifacts": [...]}`); `--candidate` names the candidate, `--primary` the primary
  baseline (v1.5.1); the other baselines are secondary.
- **Order `random`**: per repetition slot a seeded permutation (`random.Random("20261214:rep:<slot>")`, seed 20261214).
  `init` writes ALL 30 slot permutations (= the A5 attempt cap) and the warm-up orders of every possible block into
  `session.json` before the first run. Every slot holds each artifact exactly once.
- **Warm-ups**: `--warmup 2` per artifact at the start of EVERY block invocation (also a resumed one), never measured
  (`k<block>i<invocation>w<n>` runs).
- **Blocks**: a block holds whole repetition slots (`--reps-per-block K` or `--block-minutes M --run-minutes 3.8`);
  `block --session S --block k` runs one block; blocks run in order. **Ledger** `ledger.jsonl` (append-only, fsync per
  event): `init`, `block_start` (slots, attestation, environment file), `run_start`, `run_end` (loaded + reasons,
  anomalies, survivors), `run_killed`, `block_end`, `block_refused`. **Resume**: re-invoking the same block skips every
  completed run; a run with `run_start` but no `run_end` (controller killed) is recorded `run_killed` at the next
  invocation and its repetition is INVALID — it is never silently retried; a later block takes the next unused slot.
  A repetition is VALID only when every artifact's run is complete, not LOADED, without anomaly and without survivor.
  New slots are taken until 20 are valid; at 30 attempted the session is BLOCKED (owner, never PASS).
- **Per-block idle record** (`blocks/blockNN_invM/block_env.json`): attestation text + how it was confirmed (Enter time
  or `NOT ATTESTED` in dry runs), CPU busy, available physical memory, full process-name snapshot, `powercfg
  /getactivescheme`, CPU count, OS build, Python, bundled R version of every artifact, harness SHA-256.
- **Identity at every block start** (`identity_check`, also `verify`): portable zip SHA-256 equals the OFFICIAL value
  (`--official-sums` = `References/Baseline_Assets.csv` + each `baseline/<tag>/SHA256SUMS.txt`; the candidate's value
  via `sha256=` from its binding), every extracted file equals its zip member (size + CRC-32), no extra files, the same
  for the acceptance-kit fixtures; exe / Rscript / worker.R SHA-256 equal those pinned at `init`. A failure refuses the
  block (`block_refused`, exit 2).
- **LOADED** (`load_reasons`): reviewer-fix1 semantics re-implemented with ctypes (the venv has no psutil): Toolhelp32
  snapshot; another R / Python / StatExplore process (other than this controller and its verified venv redirector:
  parent image == `SX_BENCH_LAUNCHER`, arguments name this file and equal ours, same pid + create time), an unreadable
  process, CPU busy unknown or > 25 % over 1 s — at start or end; **new**: available physical memory unknown or
  < 4096 MB at the run start. LOADED runs are kept raw and excluded; a sensitivity table includes them.
- **Per run** (in addition to 1.0.0): peak commit per scope (`app_peak_commit_mb`, `r_peak_commit_mb`) and per job
  (`peak_job_commit_mb`), `other_cpu_s`, `process_count`, `temp_disk_mb` (peak growth of the measured process's TEMP,
  sampled every 0.5 s), stray check at the end (`stray_survivors`: an Rscript / Rterm / R / StatExplore process new
  since the run start and descending from the measured tree = **FAIL** of that run). TEMP / TMP / TMPDIR of every
  measured process are inside the session on E: (reviewer fix: TMPDIR added).
- **`compare-session`**: candidate vs every baseline (primary first), unchanged 1.0.0 rule (`metric_flags`:
  REGRESSION_REL 0.20 with NOISE_FLOOR_S 0.05 / NOISE_FLOOR_MB 10, ABS_DELAY_S 1.0); median, IQR, range per artifact;
  paired per-repetition differences and their median; LOADED-included sensitivity table side by side; a metric present
  in only one artifact of a pair is listed under "not compared (absent, never imputed)"; result identity: candidate
  tables vs each baseline among the artifacts that have the analysis (IDENTICAL / SAME VALUES / MISMATCH), base-R
  oracle at rel 1e-9 (1.0.0 `oracle_match`). Every `run.json` must carry `SX-BENCH-FROZEN 1.1.0` and `block` refuses
  when the harness file's SHA-256 differs from the one recorded at `init` (lesson "check which code ran").
- Measured windows are NOT minimised (that would change the pinned GUI first-window metric); only the controller
  console is minimised after the attestation.

### 4.3 New-workload driver (A7)

- Inherited MI-W01..W10 / TE-W01..W03: the workload functions of the v1.5.1 runner's `perf_newwl_f151.py` are CALLED
  (loaded by path, SHA-256 pinned `2813b021…`), with the variants / parameters / metrics / per-variant protocol of the
  pinned `contracts/perf_f151.json` (`e7faced…`); only the session protocol counts are A7's (MI-W03 keeps its F151
  1-run protocol). `--f151-runner DIR` = the extracted v1.5.1 Qualification Runner.
- New (implemented against the v1.6 production APIs, data generated by the driver, seed 20261214): SC-W01
  (`core.scoring` register + `score_to_variable` total + 5 subscales, lineage status), SC-W02 (`core.structure`
  `wide_to_long` / `analysis.structure_checks.inspect` / `long_to_wide`), RE-W01 (`rel_alpha` + `rel_omega`, BCa,
  B = 2000), RE-W02 (`fa_matrix` polychoric + `rel_ordinal`), AG-W01 (`agree_kappa`, `agree_multi` Fleiss,
  `agree_kripp` with bootstrap, `agree_kendall`, `agree_icc`), FA-W01 (`fa_efa` ML + oblimin with the route's 50 seeded
  starts, `fa_retention` permutation PA B = 1000), FA-W02 (`fa_efa` bootstrap B = 500), LM-W01 (`mixed_struct.run`
  crossed REML + Satterthwaite, GUI defaults), LM-W02 (NB2, RI + RS, offset, AGHQ = GLMMadaptive), LM-W03 (Poisson RI + RS,
  200-point marginal prediction grid for a new group), PW-W01 (`design.simulate.run`: fixed R = 1000, adaptive to the
  cap 2000, Cancel probe), ED-W01 (`edu_code.for_result` + `edu_data.export` for every shipped extension route key with
  a recipe; uncovered keys listed).
- Gated workloads (enabled by data only, `perf_newwl_v160_config.json`; without a config entry the driver's default is
  to refuse): **MI-W11** ENABLED 2026-12-15 (`driver:wl_mi11`): `mi.multilevel.recommend` z by 2l.norm, y by 2l.lmer,
  clinic = cluster key, x auxiliary, m = 20, maxit 5, run by `mi.engine.run`; then the Pooled Analyses mixed-model job
  body exactly as `gui/pages/missing_data.py` calls it (`pooled_mixed.validate` + `pooled_mixed.run` on the session
  worker, `edu_binding.edu_values`, `results.pooled_result`), LMM y ~ x + z + (1 | clinic), REML, z inference;
  n = 10,000, 200 clusters. **AM-W01** ENABLED (`driver:wl_am01`): `discovery.amd16.run_search` growth roster of 12
  candidates in one engine group (nlme `lme`: forms linear / quadratic / piecewise x random intercept / linear x
  residual AR(1) / continuous-time AR(1); ML, AIC; 400 subjects x 6 visits), then `amd16_cv.run_validation` grouped
  (subject) 5-fold CV of the WHOLE pipeline (all 12 refitted, rule applied inside each training part). A
  12-candidate lme4 roster does not exist (growth forms linear / quadratic / piecewise, random intercept / linear /
  all = 9); the lme roster is the only comparable 12-candidate roster with a calibrated grouped CV (lme validation is
  the `mmrm` kind, calibration PASSED). **ME-W01** (workstream G, M01-M05) implemented (`driver:wl_me01`,
  `analysis.mlmed.run` KIND_MED, 1-1-1, fixed a / b paths; variants: cluster bootstrap B = 2000 and independent Monte
  Carlo R = 20,000, n = 5,000, 200 clusters) but GATED `PENDING_PROTOCOL_REVISION`: it is not in the A7 table, so
  calibration / timing refuse it until the config carries status ENABLED + a dated protocol revision id; only a
  SOURCE_SMOKE sizing run may execute it (records say so). Random a / b paths are refused by the app itself
  (`m01.random_slopes.unverified`, OWN-160-09) and are not a variant. Gated variants are never selected by default.
- Revision text the owner would need for ME-W01 (to be added to PERF_OFFLINE_PROTOCOL.md A7 before any candidate
  measurement, dated, recorded in the run manifest): *"Revision <date>: A7 table adds ME-W01 | Multilevel mediation
  1-1-1 (M01-M05; Multilevel Mediation & Moderation workspace, fixed a and b paths) | n = 5,000 in 200 clusters;
  (a) cluster bootstrap B = 2,000, (b) independent Monte Carlo R = 20,000. Same calibration (2 + 5) and timing
  (2 + 10) protocols, budget rule, absolute ceilings and 2.5 h session cap as the other new workloads. Random a / b
  paths are not offered (OWN-160-09) and are not part of the workload."* Then set `"status": "ENABLED",
  "protocol_revision": "<revision id/date>"` for ME-W01 in the config.
- Protocol: calibration 2 + 5, timing 2 + 10, rep-major round-robin, LOADED measured run rerun (max 3 attempts, F151
  rule); budget = round_up(max(1.5 x cal max, cal max + floor), 2 significant digits), floors 1 s / 50 ms / 50 MB;
  ceilings cancel <= 5 s, GUI p95 <= 250 ms, peak commit <= 4096 MB on every valid sample; a flagged calibration
  derives no budget; timing flags BUDGET_EXCEEDED / IDENTITY_DIFFERS_FROM_CALIBRATION. Estimate = host build 300 s +
  runs x (predeclared allowance + 15 s), printed; > 2.5 h refused before any run (split with `--ids`).
- Tiers: frozen tier B (candidate bytecode host, as perf_newwl_f151) for evidence; `--mode smoke --source-tree DIR`
  (SOURCE_SMOKE, tiny parameters, every record labelled, `evidence: false`) only proves execution.

### 4.4 Block plan (estimates; 4 artifacts, 2 warm-ups per artifact per block, 20 valid repetitions)

The protocol's 5.6 h is 4 x 22 runs at 3.8 min (v1.4.0 session). Because A4 also repeats the 2 warm-ups per artifact at
the start of EVERY block, each block adds 8 warm-up runs. Measured run time per artifact (E + B + K, this machine,
loaded) is in 4.8: 4.1-4.4 min per run (v1.4.0 session: 3.8). At 4.2 min/run:

| Choice | Blocks | Runs per block | Est. per block | Est. total attended |
|---|---|---|---|---|
| `--reps-per-block 7` (matches "~3 blocks") | 3 (7, 7, 6 repetitions) | 36 / 36 / 32 | ~2.5 h / 2.5 h / 2.2 h | ~7.3 h |
| `--block-minutes 120 --run-minutes 4.2` | 4 (5 each) | 28 | ~2.0 h | ~7.8 h |

Plus one short re-run block per invalid repetition (LOADED / killed / anomaly): 8 warm-ups + 4 runs ~ 50 min. Block
overhead: identity check + environment record ~0.5 min (dry run: `verify` 24 s for three portables + kits). The
protocol's "5.6 h / 3 blocks of ~2 h" does not count the per-block warm-ups that A4 also requires; neither choice
changes a threshold, workload or rule, but the owner should see the restated time (OWN-160-12 says "~2 h").

### 4.5 What needs the frozen candidate / the owner

- Frozen candidate (portable zip + its SHA-256 from the binding + its acceptance kit zip): `init` (identity pins, tier-B
  bytecode host via `prepare`, Python 3.11.1 equality), all candidate timing, the new-workload calibration and timing
  (tier B on the candidate). The SOURCE_SMOKE runs here are not evidence.
- Owner (OWN-160-03): every `perf_block.bat` / `perf_new_block.bat` invocation — closes heavy apps, presses Enter
  on the attestation, leaves the PC idle; checks the first run's load line before walking away (beta.3 lesson).
- Integrator: ratify the F151 runner path for the inherited workloads, and the open points in 4.9.

### 4.6 Qualification-day command sequence

Python = the existing Windows Python 3.11.1 venv (`SX_PERF_PYTHON`); everything on E:; nothing installed.

1. Extract the candidate portable and every acceptance kit into a NEW folder (never into `baseline\...`), e.g.
   `E:\sx_v160_work\perf\art\<tag>\` (portable) and `...\kits\<tag>\` (kit).
2. Create the session (once; writes the full randomized schedule before any run):
   ```
   %SX_PERF_PYTHON% -B tools\sx_bench_frozen.py init --session E:\sx_v160_work\perf\G4_<stamp>
     --artifact v140=E:\sx_v160_work\baseline\v1.4.0\portable\StatExplore,kit=<kits>\v1.4.0\StatExplore-1.4.0-Acceptance-Kit\fixtures,zip=E:\sx_v160_work\baseline\v1.4.0\StatExplore-1.4.0-portable.zip,kitzip=E:\sx_v160_work\baseline\v1.4.0\StatExplore-1.4.0-Acceptance-Kit.zip
     --artifact v150=... (same pattern)   --artifact v151=... (same pattern)
     --artifact v160=<cand>\StatExplore,kit=<cand kit>\fixtures,zip=<cand zip>,sha256=<bound SHA-256>,kitzip=<cand kit zip>,kitsha256=<bound>
     --candidate v160 --primary v151
     --official-sums E:\sx_v160_work\in\References\Baseline_Assets.csv --official-sums E:\sx_v160_work\baseline\v1.4.0\SHA256SUMS.txt
     --official-sums ...\v1.5.0\SHA256SUMS.txt --official-sums ...\v1.5.1\SHA256SUMS.txt
     --reps-per-block 7 --sx001 <PF v0.16.0>\datasets\SX001_Independent_Groups.csv
     --protocol-revision tools\perf_protocol_v160_rev1.json
   ```
   (`--protocol-revision` added at the freeze, PERF-REV-1 / OWN-160-20: `init` refuses a session that differs from the
   revision and records it in `session.json`.)
   (or `--spec FILE` with the same fields as JSON, as in the dry run.)
3. Owner: `tools\perf_block.bat E:\sx_v160_work\perf\G4_<stamp> 1` (verify -> attestation + Enter -> block 1). Check the
   first run's `loaded=` line. Then blocks 2 and 3 (one per idle window), each printing the next command;
   `sx_bench_frozen.py status --session ...` at any time.
4. If `status` reports fewer than 20 valid repetitions: further blocks (`perf_block.bat ... 4`, short) until 20 valid
   or 30 attempted (BLOCKED -> owner).
5. `sx_bench_frozen.py compare-session --session ...` -> `comparison_session.json/.md` (primary v160 vs v151, secondary
   vs v150 / v140, LOADED-included sensitivity, identity / oracle). Every flag -> root cause + owner disposition.
6. New workloads: calibration blocks first (on the frozen candidate, before any timing), then timing blocks, grouped
   as in 4.7 (each estimate <= 2.5 h), e.g.
   `tools\perf_new_block.bat calibration <cand portable> E:\sx_v160_work\perf\NW_cal_new SC-W01,SC-W02,RE-W01,RE-W02,AG-W01,FA-W01,FA-W02,LM-W01,LM-W02,LM-W03,PW-W01,ED-W01,MI-W11,AM-W01 <F151 runner dir>`;
   pin each calibration `summary.json` (budgets + identity); then
   `perf_new_block.bat timing <cand portable> E:\sx_v160_work\perf\NW_tim_1 LM-W02,MI-W11,PW-W01/adaptive_cap <runner> <NW_cal_new\summary.json>`
   and `... NW_tim_2 SC-W01,SC-W02,RE-W01,RE-W02,AG-W01,FA-W01,FA-W02,LM-W01,LM-W03,PW-W01/fixed_R1000,PW-W01/cancel,ED-W01,AM-W01 ...`;
   the inherited MI / TE ids in their own calibration and timing blocks. The driver prints each estimate and
   refuses > 2.5 h. `--estimate-only` prints an estimate without running.


### 4.7 New-workload session sizing (full-size SOURCE_SMOKE, 2026-12-15)

Measured with `perf_newwl_v160.py session --mode smoke --full-params --source-tree E:\sx_v16_kit\src` (SOURCE_SMOKE,
NOT evidence), every variant at its predeclared full size, 1 run each, BELOW_NORMAL priority (`start /belownormal`,
inherited by every child), at most 2 R processes (MI-W11: engine + pooling worker; all others 1), on the shared
developer machine (other agents' R / Python running, every run LOADED). Whole session 1,074 s for 20 variants.
Run wall = the measured process tree (start, imports, data generation, R start, workload); session minutes = runs x
(wall + 3 s load checks) + ~2 min host build / estimate.

| Variant | Status | Run wall s | Workload phase s | Peak commit MB | Calibration 2+5 min | Timing 2+10 min |
|---|---|---|---|---|---|---|
| SC-W01/n10k | ok | 2.8 | 0.9 | 617 | 0.7 | 1.2 |
| SC-W01/n100k | ok | 22.1 | 11.6 | 1138 | 2.9 | 5.0 |
| SC-W02/p100k_w10 | ok | 17.1 | 13.0 (to long 0.3, inspector 8.1, to wide 4.7) | 1193 | 2.3 | 4.0 |
| RE-W01/n2000_k10 | ok | 31.1 | 29.7 (alpha 9.6, omega 20.1) | 1272 | 4.0 | 6.8 |
| RE-W01/n2000_k30 | ok | 87.4 | 85.9 (alpha 28.9, omega 57.0) | 1264 | 10.5 | 18.1 |
| RE-W02/p20_n2000_c5 | ok | 11.5 | 10.1 | 1251 | 1.7 | 2.9 |
| AG-W01/s500_r6 | ok | 3.7 | 2.4 | 1209 | 0.8 | 1.3 |
| FA-W01/p60_n5000 | ok | 43.3 | 41.3 (EFA 2.0, PA 39.3) | 1302 | 5.4 | 9.3 |
| FA-W02/p24_n1000_B500 | ok | 19.2 | 17.8 | 1251 | 2.6 | 4.4 |
| LM-W01/n50k_500x200 | ok | 12.5 | 10.8 | 1224 | 1.8 | 3.1 |
| LM-W02/n20k_k1000_rirs | ok | 276.7 | 275.3 | 1486 | 32.6 | 55.9 |
| LM-W03/grid200 | ok | 9.6 | 3.3 (fit alone 4.9) | 995 | 1.5 | 2.5 |
| PW-W01/fixed_R1000 | ok | 54.6 | 54.2 | 952 | 6.7 | 11.5 |
| PW-W01/adaptive_cap | ok | 99.4 (2,000 reps, cap) | 99.0 | 960 | 12.0 | 20.5 |
| PW-W01/cancel | ok | 9.8 | 9.3 (cancel latency 1.09 s) | 957 | 1.5 | 2.6 |
| ED-W01/all | ok | 9.4 | 1.0 | 1086 | 1.4 | 2.5 |
| MI-W11/n10k_k200_m20 | ok | 134.0 | 131.7 (impute 127.2, pool 4.4) | 1618 | 16.0 | 27.4 |
| AM-W01/c12_f5 | ok | 29.8 | 28.5 (search 6.8 [12/12 fitted], CV 21.8 [5/5 parts]) | 796 | 3.8 | 6.6 |
| ME-W01/111_fixed_boot2000 (gated) | ok | 155.9 | 154.5 | 1468 | 18.5 | 31.8 |
| ME-W01/111_fixed_mc20000 (gated) | ok | 5.0 | 3.5 | 1425 | 0.9 | 1.6 |

Totals (measured basis): calibration 127.6 min, timing 219.0 min with ME-W01; 108.2 / 185.6 min without it.
No single variant exceeds the 2.5 h cap (largest: LM-W02 timing 55.9 min). Peak commit <= 1.62 GB everywhere
(ceiling 4,096 MB). Change made from this run (before any candidate exists): `PW-W01/adaptive_cap` stopped at 1,800
replicates by precision (half-width 0.02), i.e. it did NOT run to the cap the protocol names; half-width set to 0.015
(needs > 4,000 replicates for any power between 0.13 and 0.87), re-measured: 2,000 replicates = cap, 99.4 s.
The driver's per-run estimate inputs (`allowance_s`) are now 1.25 x these walls rounded up to 5 s, and the per-run
overhead constant 5 s (measured ~3 s), so the printed estimates and the 2.5 h refusal use measured sizes (they are not
budgets; budgets come only from the candidate calibration).

Inherited MI-W01..W10 / TE-W01..W03 (not run full-size here): the F151 estimate (application `mi.plan.estimate` +
F151 allowances, `--estimate-only`) gives ~147 min calibration (MI-W03 once) and ~246 min timing.

Proposed new-workload blocks (driver estimate / measured basis; each <= 2.5 h, calibration before timing):

| Block | Mode | Variants | Driver estimate | Measured basis |
|---|---|---|---|---|
| N1 | calibration | all 18 new + MI-W11 + AM-W01 variants | 146 min | 110 min |
| N2 | calibration | inherited MI-W01..W10, TE-W01..W03 (23 variants) | ~147 min (F151 estimate) | not measured |
| N3 | timing | LM-W02, MI-W11, PW-W01/adaptive_cap | 135 min | 106 min |
| N4 | timing | the other 15 new variants | 116 min | 84 min |
| N5, N6 | timing | inherited MI / TE, split in two (~123 min each) | ~246 min total | not measured |
| (N7) | calibration + timing | ME-W01, only after the dated revision | 27 + 45 min | 21 + 35 min |

So the new workloads need 6 attended blocks of 1.4-2.5 h (8 with ME-W01), not "1-2 short blocks" (OWN-160-12):
an owner point, not a harness change. N1 and N2 sit at the cap edge in the driver estimate (146 / 147 min of 150);
if the candidate is slower the driver refuses before starting, and the block is split by `--ids`.

### 4.8 Tests, smoke and dry run

Tests (pure / synthetic; `cmd.exe /c 'E:\sx_v160_work\t_kit.bat perf1 tests\test_v160_kit_perf.py'`):
`tests/test_v160_kit_perf.py` **31 passed** (round 2); `tests/test_b2_perf.py` (unchanged 1.0.0 tests) **6 passed**;
`sx_bench_frozen.py selfcheck --size 500,100000` **SELFCHECK PASS** (workload lists and fixture bytes identical to
sx_bench140a3). Node ids: `test_G4_A2_harness_version_and_seed_pinned`, `test_G4_A2_schedule_deterministic_from_seed`,
`test_G4_A4_every_repetition_holds_each_artifact_exactly_once`, `test_G4_A4_blocks_hold_whole_repetitions`,
`test_G4_A5_block_runs_warmups_then_whole_repetitions_in_schedule_order`,
`test_G4_A5_resume_skips_completed_runs_and_records_killed_run`,
`test_G4_A5_loaded_repetitions_rerun_until_cap_then_blocked`, `test_G4_A5_blocks_run_in_order_and_harness_change_refused`,
`test_G4_A5_loaded_rule_including_memory_below_4gb_at_start`, `test_G4_A5_controller_excluded_only_with_matching_create_time`,
`test_G4_A5_stray_survivor_descends_from_tree`, `test_G4_A5_recycled_parent_pid_is_not_a_survivor`,
`test_G4_A6_flag_constants_unchanged_from_1_0_0`, `test_G4_A3_metric_compared_only_among_artifacts_having_it`,
`test_G4_A6_compare_session_refuses_other_harness_versions`, `test_G4_A1_tree_verified_against_archive_crc`,
`test_G4_A1_official_sums_parsed_from_both_formats`, `test_G4_A7_budget_rule[7 cases]`,
`test_G4_A7_protocol_counts_and_ceilings_pinned`, `test_G4_A7_session_cap_refusal`,
`test_G4_A7_ceiling_flag_and_insufficient_reps`, `test_G4_A7_gated_workloads_refuse_without_config_entry`,
`test_G4_A7_shipped_config_enables_mi_amd_and_gates_mediation`, `test_G4_A7_gated_variants_predeclared`,
`test_G4_A7_roster_covers_protocol_table`.

SOURCE_SMOKE (`E:\sx_v16_kit\src`, tiny parameters, not evidence; scratch `E:\sx_v160_work\kit\perf\smoke_final`):
all 12 new workloads (16 variants) status ok, MI-W11 / AM-W01 refused `NOT_AVAILABLE_UNTIL_MERGED`, ME-W01 refused
`PENDING_PROTOCOL_REVISION`, inherited MI-W09/n10k and TE-W02/reps1000 ok through the pinned F151 driver. ED-W01
covered 22 of 30 shipped route keys; uncovered (listed in its identity): `mixed_longitudinal`, `sim_power`,
`plan_recruitment`, `plan_icc_precision`, `plan_icc_power`, `plan_alpha_precision`, `plan_loa_precision`,
`plan_kappa_precision` (open, 4.9).

Dry run (NOT acceptance evidence: developer machine, other agents' R / Python processes, CPU 32-40 % busy, no
attestation; every run LOADED as it should be): three official baseline portables, 1 repetition, 0 warm-ups, tiers
E + B + K (kit cases 60, 61, A3, B1 with each artifact's own kit), seeded order v140, v150, v151.

| Step | Wall |
|---|---|
| `init` (identity: zip SHA-256 + CRC of 10,555 / 10,726 / 10,726 portable files + kit fixtures; 3 bytecode hosts; fixture; base-R oracle) | 117 s cold cache, 44 s warm |
| block identity check + environment record | ~30 s |
| v1.4.0 run (E 14 s incl. GUI first window 5.8 s, B 102 s, K 128 s; load checks) | 253 s / 246 s |
| v1.5.0 run | 249 s / 247 s |
| v1.5.1 run | 262 s / 250 s |
| whole block (3 runs) | 791 s / 769 s |
| `verify` after the block (no portable or kit file changed) | 24 s |

(first / second dry run.) All tiers completed for all three artifacts: selftest OK, GUI window, 5 ATA cases, kit
verdict PASS, tier B all 13 analyses; base-R oracle matched (rel 1e-9) for the four A4 analyses in every artifact;
no result-table mismatch between artifacts. `compare-session` ran (valid set empty because every run was LOADED; the
LOADED-included sensitivity table had 312 metrics per pair; its flags are noise of one loaded repetition).
The first dry run found a harness defect, fixed before the second: the stray-process check counted another job's
Rscript processes as survivors through a recycled parent pid; ancestry is now creation-time aware
(`test_G4_A5_recycled_parent_pid_is_not_a_survivor`).

### 4.9 Open issues / for the integrator

1. **Block count (owner, OWN-160-12).** Matched session: 4 artifacts x (8 warm-ups + 4 per repetition) at the
   dry-run 4.1-4.4 min/run (4.2 used): `--reps-per-block 7` = 3 blocks of 36 / 36 / 32 runs, ~2.5 / 2.5 / 2.2 h
   (~7.3 h), or `--block-minutes 120 --run-minutes 4.2` = 4 blocks of ~2.0 h (~7.8 h); plus ~50 min per re-run block.
   New workloads (4.7): 6 blocks N1-N6 of 1.4-2.5 h (~13 h attended in total incl. the inherited MI / TE), 8 with
   ME-W01. Together ~20 h of owner-attended idle time, against OWN-160-12's "~3 x 2 h + 1-2 short blocks". No
   threshold or rule changes; the owner should see and accept the real block plan (or the integrator proposes a dated
   revision of variant sizes / repeat counts, which is not a harness decision).
2. **ME-W01** is implemented but gated `PENDING_PROTOCOL_REVISION`; the exact revision text is in 4.3.
3. **AM-W01 interpretation.** "12 candidates" is met with the nlme (`lme`) growth roster (4.3), because no
   12-candidate lme4 roster exists; MI-W11 fixes maxit 5, z by 2l.norm, y by 2l.lmer, a random-intercept pooled LMM.
   These variant choices are fixed now (before any candidate); integrator to confirm or replace them before binding.
4. **Inherited F151 CPU / commit metrics.** `perf_newwl_f151.Ctx` (called unchanged) measures with in-process Job
   Object accounting, which did not include the app's nested-job R worker in SOURCE_SMOKE; MI-W01..W07 / W10 `cpu_s` /
   `peak_tree_rss_mb` may understate R. Fixing it changes an inherited metric definition = dated revision (owner).
5. **ED-W01** covers 22 of 32 shipped route keys after the merge; uncovered: `mixed_longitudinal`, `mlmed_mediation`,
   `mlmed_moderation`, `sim_power` and six `plan_*` design routes (need recipes / design inputs).
6. Inherited MI / TE sizes are F151 estimates, not measurements (not run full-size here).
7. Candidate SHA-256 comes from the binding (`sha256=`); measured app windows are not minimised (pinned GUI metric).

## 5. Offline test kit (OWN-160-02)

**Scope.** This is deliverable 5 of workstream K. It implements protocol G4 Part B (`docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md`) exactly, plus 11 §Offline. The pair is derived from the F151 pair (`f151_offline.py`, `offline/SX151_Offline_Firewall.ps1`). It is self-contained (Python standard library only), so the verifier and the tests run without the F151 modules or psutil. The kit venv has no psutil.

**Files** (worktree `E:\sx_v16_kit`, not committed):
- `tools/fq160/f160_offline.py`
- `tools/fq160/offline/SX160_Offline_Firewall.ps1`
- `tools/fq160/Run_Offline_F160.cmd` (CRLF)
- `tools/fq160/contracts/offline_f160.json`
- `tests/test_v160_kit_offline.py`

### Design

| Piece | What it does |
|---|---|
| `Run_Offline_F160.cmd <portable zip> <kit zip>` | Started from a **normal** prompt. Calls `f160_offline.py round`. `-cleanup <stamp>` handles recovery. |
| `f160_offline.py round` (unprivileged) | 1. Refuses an unbound contract (`@@UNBOUND`) and a PS1 whose SHA-256 differs from `ps1_sha256`.<br>2. Copies the contract into the session folder.<br>3. Verifies the SHA-256 of both ZIPs and extracts them safely.<br>4. Takes the **disk inventory** and requires it to equal `programs` exactly (case-sensitive). Otherwise the result is INVENTORY_MISMATCH and BLOCKED.<br>5. Checks the exe SHA-256.<br>6. Starts **one** elevated PowerShell.<br>7. Re-verifies the whole evidence, packages `Results/SX_F160_OFFLINE_<stamp>.zip` with `SHA256SUMS.txt`, re-checks the ZIP, and deletes the work folder. |
| `SX160_Offline_Firewall.ps1 -Mode Round` (the single elevated process) | 1. Checks elevation first (exit 3, BLOCKED).<br>2. Takes its own disk inventory and requires it to equal the contract.<br>3. Refuses on stale `SX160-OFFLINE-*` rules.<br>4. Starts the monitor (phase PRE). **Control 1:** the bundled probe must be CONNECTED, else BLOCKED.<br>5. State **BEFORE**.<br>6. Creates one rule per program, `SX160-OFFLINE-<stamp>-<n>`, as `-Direction Outbound -Action Block -Program <path> -Profile Any -Enabled True` with nothing else.<br>7. Verifies every rule in **`-PolicyStore ActiveStore`** with all its filters (application, port incl. ICMP / dynamic target, address, interface type, interface alias, service, security user / machine / auth / encryption), with retries for up to 5 s. No other SX160 rule may be in the ActiveStore. Phase becomes BLOCKED.<br>8. State **DURING**.<br>9. **Control 2:** the bundled probe must give ERROR *and* the python control must be CONNECTED, otherwise the workload is not run.<br>10. The workload runs (`python f160_offline.py workload`).<br>11. Stray portable processes are recorded and killed.<br>12. **finally:** removes exactly the created names and verifies each one is absent from the Persistent *and* the Active store, with prefix count 0. Phase becomes POST. State **AFTER**. **Control 3:** the bundled probe must be CONNECTED. The monitor is stopped. |
| `-Mode Cleanup -Stamp S` | Removes only `SX160-OFFLINE-S-*` and verifies both stores. |
| `-Mode DryRun` | No rule (`New-NetFirewallRule -WhatIf` only). Runs the inventory, the state capture, the monitor and control 1. |
| `-Mode Monitor` | Child of Round / DryRun. Watches every process whose **image path is under the extracted portable**. Each poll (about 1 s) records that process's `Get-NetTCPConnection` / `Get-NetUDPEndpoint` rows, keyed by OwningProcess, in `netmon.csv`. The columns are time, phase, pid, image_rel, proto, local, remote, state and class. A process whose name matches a portable executable but whose path cannot be read is listed as unreadable (fail-closed). |
| Probe (5 lines of R) | `socketConnection("cloud.r-project.org", 443, timeout = 10)`, holds the socket 2.5 s so the monitor can see it, prints `SXPROBE\|host\|port\|CONNECTED or ERROR: msg\|s`, and exits 0 or 1. It runs with the **bundled** `R/bin/x64/Rscript.exe --vanilla`. An outcome of INVALID (R did not run or print its line) is never accepted as "blocked". |
| Unblocked control | The runner's own `python.exe`: `socket.create_connection((host, 443), 10)`. |

**Elevation choice.** I chose `Start-Process -Verb RunAs -Wait`, launched from the normal console through `-EncodedCommand`, giving exactly one UAC prompt. The reasons:
- The privileged surface is a single script whose hash is pinned and checked before the prompt.
- Extraction, packaging and verification run unprivileged.
- The owner does not need to open an admin console.
- That one elevated process owns every rule from creation to verified removal (try/finally).

If the console is already elevated, the same script runs directly: still one elevated process, with no prompt. A declined prompt (exit 1223) or `--no-elevate` gives **BLOCKED (NOT_ELEVATED)**, never PASS.

### Program list found (v1.5.1 official portable, 19 files, disk inventory 2026-12-15)

```
R/Tcl/bin/tclsh86.exe            R/bin/x64/Rgui.exe                 rlib/processx/bin/x64/interrupt.exe
R/Tcl/bin/wish86.exe             R/bin/x64/Rscript.exe              rlib/processx/bin/x64/px.exe
R/bin/R.exe                      R/bin/x64/Rterm.exe                rlib/processx/bin/x64/sock.exe
R/bin/Rscript.exe                R/bin/x64/open.exe                 rlib/processx/bin/x64/supervisor.exe
R/bin/x64/R.exe                  StatExplore.exe                    rlib/ps/bin/x64/interrupt.exe
R/bin/x64/RSetReg.exe                                               rlib/ps/bin/x64/px.exe
R/bin/x64/Rcmd.exe
R/bin/x64/Rfe.exe
```

- **Deviation from the protocol's informal expected list:** `R/Tcl/bin/tclsh86.exe` and `R/Tcl/bin/wish86.exe` (R's bundled Tcl/Tk) are present. The binding rule (an inventory of every `*.exe` / `*.com` from disk) covers them, so no protocol change is needed.
- There is no exe or com file in `_internal/`.
- GLMMadaptive is pure R and adds none.
- The list is stored as `reference_programs_v151` in the contract. `programs` stays `@@UNBOUND` until it is bound from the candidate with `f160_offline.py inventory --portable <extracted candidate>`.

### Evidence layout (session folder; ZIP `Results/SX_F160_OFFLINE_<stamp>.zip` + `SHA256SUMS.txt`)

- **Round records:** `session.json`, `contract_used.json`, `inventory.json` (Python reading), `offline_firewall.json` (stage record).
- **Stage record content:** the PowerShell inventory, rules_created, rules_activestore / rules_persistent with every filter, times of every event, removal checks, stray processes, and the three probes.
- **Probes:** `probe_step{1,2,3}.json/.R/_console.log`.
- **State, per tag:** `state_{before,during,after}.json` (per-command success and errors).
- **Rules:** `rules_{tag}_{PersistentStore,ActiveStore}.json` (all rules).
- **Profiles:** `profiles_{tag}_{store}.json` (18 fields including Enabled, DefaultOutboundAction, AllowLocalFirewallRules).
- **Network and connections:** `connection_profile_{tag}.json` (network name deliberately not recorded), `netsh_allprofiles_{tag}.txt`, `netstat_{tag}.txt`.
- **Monitor:** `netmon.csv`, `phase.txt`.
- **Workload:** `offline_workload.json`, `selftest.log/.txt`, `kit.log` + `kit/` results ZIP, `workload_console.log`.

### Pass rule (`verify_evidence()`, fail-closed)

The verifier recomputes everything from the raw records and never trusts the script's booleans. It collects every failure with a named reason:

| Reason | Meaning |
|---|---|
| NOT_ELEVATED | Not elevated or prompt declined |
| UNBOUND_PLACEHOLDER | Contract not bound |
| CONTRACT_MISMATCH | Inputs or PS1 differ from the contract |
| STALE_RULES | Rules from an earlier run exist |
| INVENTORY_MISMATCH | Python *or* PowerShell disk inventory differs from the contract |
| CONTROL1_HOST_OFFLINE | Control 1 did not connect |
| MONITOR_NOT_STARTED | Monitor did not start |
| RULE_MISSING / RULE_DUPLICATE / RULE_EXTRA | Wrong rule set. RULE_EXTRA also covers other SX160 rules in the ActiveStore and DURING snapshot ≠ BEFORE + created |
| RULE_NAME | Not `SX160-OFFLINE-<stamp>-<n>` |
| RULE_NOT_VERIFIED | Not present in the ActiveStore, not Outbound/Block/Enabled, or wrong program path |
| RULE_NARROWED | Any of the 16 filters ≠ Any / NotRequired, or a package is set |
| GPO_OVERRIDE | Effective AllowLocalFirewallRules = False |
| CONTROL_FAILED | Control 2 (bundled ≠ ERROR or control ≠ CONNECTED) or control 3 (≠ CONNECTED) |
| WORKLOAD_FAILED | Exit ≠ 0, a step not passed, kit cases ≠ contract, a workflow item uncovered, or a surviving process |
| MONITOR_INVALID | No END row, unreadable process, no BLOCKED sample covering workload start to end, or a gap > 30 s |
| MONITOR_CONNECTION | An EXTERNAL_CONNECTED row (Established / CloseWait / FinWait / Closing / LastAck to a non-loopback address) in the BLOCKED phase |
| RULE_NOT_REMOVED | A name not absent from both stores, prefix left, removal errors, or an SX160 rule in an AFTER snapshot |
| UNRELATED_STATE_CHANGED | Persistent rules, profiles (both stores) or netsh text differ between BEFORE and AFTER |
| EVIDENCE_INVALID | A missing or malformed record, events out of order, or a probe finishing after its stage time |

The status is set as follows:
- **PASS:** no failure at all.
- **BLOCKED:** every failure is a blocking reason and no rule was created.
- **FAIL:** anything else.

SYN_SENT rows in the blocked phase and probe connections in PRE / POST are recorded but are not failures.

### Workload and 11 §Offline coverage

`workload_steps = selftest_full, gui_launch, kit_subset`. The kit subset is the inherited `D,I,A5,B1,F1,C15,P15,R15,T15,M15,G15` plus `kit.v160_cases` (10 topics, placeholders). The kit invocation (`kit.command`, `qt_platform: offscreen`) is inherited from F151 and must be re-checked against the SX-ACC-1.6.0-1 CLI at binding. Coverage, as `contract.workflow_coverage`:

| Item | Executed by | Evidence |
|---|---|---|
| start | `--selftest --full`, plus real-display launch alive 20 s | selftest.txt last line OK; gui_launch.ok |
| import | selftest (CSV import), kit I | selftest.txt; kit verdict |
| model | selftest (lm/glm/lme4/nlme/mmrm/glmer/clmm/gee/survey/NB2); kit crossed_lmm, efa, reliability, agreement | same |
| plotting | selftest (Teaching Studio plot, exports); kit viz_plot_export | same |
| save / reopen | selftest; kit project_save_reopen_replay | same |
| **MI** | **kit only**: mi_2level | kit verdict |
| **education copy/export** | **kit only**: edu_code_copy_export | kit verdict |
| **cancellation** | **kit only**: simulation_power_cancel and inherited B1 | kit verdict |
| **replay** | **kit only**: project_save_reopen_replay | kit verdict |
| **new dependency (GLMMadaptive fit)** | **kit only**: nb2_glmm | kit verdict |

The parent must bind the v1.6 case ids so that these kit-only items are really exercised.

### Dry run (non-elevated parts; no firewall rule created, no elevation requested)

**Environment finding:** the agent WSL environment runs **elevated**: High integrity, Administrators enabled, IsUserAnAdmin = 1. `net session` fails here anyway, so it is not a reliable test. Consequences:
- Any agent here could create firewall rules.
- Round / Cleanup were therefore **never** run from this environment.
- For a genuine non-admin token, I launched the steps through the user's shell (`explorer.exe <bat>`), which gives Medium integrity with Administrators deny-only (verified with whoami before use).
- Afterwards, a read-only check found 0 `SX160-OFFLINE-*` rules in both stores.

| Step | Token | Time | Result |
|---|---|---|---|
| Disk inventory (`f160_offline.py inventory`, v1.5.1 portable) | High | 0.4 s wall (PS reading 0.9 s) | 19 files (above); equals `reference_programs_v151` |
| PS parser `[Parser]::ParseFile` | High | 0.6 s | PARSE OK, 0 errors (4105 tokens) |
| PS DryRun preflight (inventory, state, -WhatIf ×19, monitor, control 1) | **Medium** | 11.4 s total: inventory 0.9, state 0.9, WhatIf 0.4, probe 4.9 | inventory_equal True. **Without admin:** Get-NetFirewallProfile (Persistent + Active), Get-NetConnectionProfile, netsh show allprofiles and New-NetFirewallRule -WhatIf work. **`Get-NetFirewallRule` (rule snapshot, both stores) → "Access is denied": needs admin.** 0 SX160 rules before/after. |
| Same preflight | High | 18.5 s (state 2.3 s; 899 persistent / 900 active rules) | All captures OK; 0 SX160 rules before/after; WhatIf only |
| Positive control 1: bundled v1.5.1 Rscript probe + python control | Medium / High | 2.7–3.8 s probe | Bundled CONNECTED (`SXPROBE\|cloud.r-project.org\|443\|CONNECTED\|3.6`); control CONNECTED (0.03 s) |
| Monitor 30 s while v1.5.1 `--selftest` runs minimised, plus one probe | High (like the round's monitor) | 32.9 s; ready 1.5 s; 29 samples (~1.07 s each) | Selftest exit 0, last line OK. The monitor **saw the probe's Established :443 connection** of `R/bin/x64/Rscript.exe`. The phase was set to BLOCKED on purpose, so the verifier flags it: a positive control of the monitor. No problems; END row OK. |
| No-elevation path: `round --no-elevate` with a scratch contract bound to v1.5.1 (real 331 MB portable ZIP + kit ZIP) | **Medium** | 10 s total (hash + extract + inventory; PS stage 0.5 s) | **BLOCKED ['NOT_ELEVATED']**, exit 3. The stage wrote `elevated: false`, rules_created []. The evidence ZIP (5 members) re-verified with `f160_offline.py verify` → BLOCKED. Work folder removed. |
| Tests `tests/test_v160_kit_offline.py` | High | 0.74 s | **91 passed**, 0 skipped (R-parse test ran) |

Scratch evidence is in `E:\sx_v160_work\kit\offline\`: `d2` (High preflight), `d4` (Medium preflight), `d3` (monitor), `d5` (BLOCKED round + ZIP), `dry_contract.json`. It is kept private: it contains a LAN address and local paths.

### What needs the owner

- **One UAC prompt** on qualification day, plus the attended run: the GUI smoke opens a real window for 20 s.
- Nothing else is elevated.
- If a run is killed: `Run_Offline_F160.cmd -cleanup <stamp>` (one more prompt).

### Command sequence for qualification day

1. The integrator binds `contracts/offline_f160.json` for the frozen candidate:
   - `programs` = the output of `python f160_offline.py inventory --portable <extracted candidate>\StatExplore`;
   - `candidate.*` and `ps1_sha256` computed from the artifacts;
   - `kit.id`, `kit.kit_dir` and `kit.v160_cases`;
   - re-check `kit.command` and `qt_platform`;
   - seal the contract (status BOUND).
2. Optional preflight from a normal console: `python f160_offline.py preflight --portable <extracted candidate>\StatExplore --out <scratch>`.
3. Close StatExplore, R and RStudio (the runner refuses otherwise), then from a **normal** console in the runner folder: `Run_Offline_F160.cmd <StatExplore-1.6.0-portable.zip> <StatExplore-1.6.0-Acceptance-Kit.zip>` → accept the **one** UAC prompt.
4. Result: `Status: PASS / FAIL / BLOCKED` and `Results\SX_F160_OFFLINE_<stamp>.zip`. Independent re-check: `python f160_offline.py verify Results\SX_F160_OFFLINE_<stamp>.zip`.
5. If interrupted: `Run_Offline_F160.cmd -cleanup <stamp>`, then confirm 0 `SX160-OFFLINE-*` rules.

### Known limitations

- The workload is started from the elevated stage, as in F151. Program-path rules apply regardless of integrity level; this is recorded in every session (`known_limitation`).
- **Round mode was never executed**, because that would create firewall rules. Its rule-creation, ActiveStore and removal code paths are tested only statically and on synthetic evidence. The filter string forms (`Any`, `NotRequired`, empty package) were confirmed read-only on existing rules. Recommendation: one rehearsal round on the v1.5.1 portable with the scratch contract (one owner UAC prompt) before the candidate. The kit-only coverage items would FAIL in that rehearsal because v1.5.1 has no v1.6 cases, but every firewall step would be exercised.
- Unrelated-state equality is checked on the **PersistentStore** rule snapshot, both profile stores and the netsh text. ActiveStore rule snapshots are recorded but only checked for SX160 names, because dynamic service rules change on their own. The protocol does not name the store; this choice needs reviewer acknowledgement.
- The monitor polls about once per second (supplementary evidence only). A connection shorter than about 1 s can be missed; that is why the probe holds its socket 2.5 s.
- DNS resolution is done by the Windows DNS Client service, not by the blocked process, so it is not blocked. Name lookups are therefore possible while blocked; TCP/UDP from the bundled programs is not.
- `Get-NetFirewallRule` needs admin, so a non-elevated preflight cannot take the rule snapshot. It records "Access is denied" per command.
- The selftest and kit run offscreen as in F151. If a bound v1.6 case needs native dialogs, set `kit.qt_platform` to `real` at binding.
## 6. Identifier gate and release builder

**Files:** `tools/release/mk_release_v160.py` (builder 1.0.0), `tools/release/release_synth.py` (synthetic stand-ins
for tests and `--synthetic-dry-run` only), `tests/test_v160_kit_release.py`. Uses, unchanged:
`tools/v160_closeout/identifier_gate.py` 1.0.0 (+ `scan_identifier.py`), `tools/make_public_fixtures.py`.

### Design
- **Protocol 11 / OWN-160-01, same exact bytes:** portable, source ZIP, Acceptance Kit, ATA Pilot Kit and the runner
  ZIP are copied byte-for-byte; the SHA-256 of input and copy must equal the entry in a bound *qualified manifest*
  (`<sha>  <name>`, canonical asset names). Nothing qualified is rebuilt or repacked. The source ZIP's archive comment
  must be the 40-hex build commit and every member must sit under `statexplore-1.6.0/`. The PF v0.18.0 private parent
  must also be pinned in the qualified manifest (it is an input; never published).
- **Built here, deterministic** (sorted members, fixed timestamp `--epoch`, default 2026-01-01 00:00:00,
  `create_system` 3, attributes 0100644, deflate level 9, nested ZIPs stored, no comments / extra fields):
  - Evidence ZIP `StatExplore-1.6.0-Evidence.zip` from an evidence folder (root `StatExplore-1.6.0-Evidence/`,
    inner `SHA256SUMS_EVIDENCE.txt` over every member, copy in `ledgers/`). Before building, every `evidence/...` path
    cited by the record files (`--records`, regex) or a `--cited-list` must be a member (a folder citation needs at
    least one member under it; `a.zip!inner` checks `a.zip`). No citation found -> refusal unless
    `--allow-no-citations`. Symbolic links refused.
  - Runner ZIP only when `--runner` is a folder (skips Results/Q1/Q2/Perf/OfflineRuns/W/work/Inputs/.venv/
    __pycache__/*.pyc); if the qualified manifest pins the runner ZIP the rebuilt bytes must match (else refusal).
  - PF public derivative `StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip` via `make_public_fixtures.make_public`
    (member-preserving, e-mail identifiers -> equal-length placeholders; identifiers = `emails` of the private identity
    file + optional `--private-ids`; complete manifest `SHA256SUMS_v0180.txt`), then `make_public_fixtures.verify`
    AND an independent exactness check: member set = parent + note; the top-level members that differ (+ the note) =
    exactly the ledger's top-level rows; ledger hashes = bytes; every other member byte-identical. Ledger
    `ledgers/PF_v0.18.0_public-1_LEDGER.csv` (member, change, replacements, private/public SHA-256; nested rows with
    `!`) + `PF_v0.18.0_public-1_VERIFY.json`. If no identifier is found the public archive equals the parent (recorded).
- **INT-151-11 derivatives (OWN-160-13):** the 8 archives are attached as-is after three hash sources agree with the
  bytes: `<derivatives>/DERIVATIVES_SHA256SUMS.txt` = `docs/v1.6.0/closeout/privacy/ledgers/DERIVATIVES_SHA256SUMS.txt`
  = the table of `PRIVACY_DERIVATIVES.md`; exactly 8 (`--expect-derivatives`).
- **Identifier gate (OWN-160-14):** `identifier_gate.py --self-test` first (positive control; any failure refuses),
  then `--identity-file <private> --list <every staged asset> --report` with **no** `--expect-residual`; anything but
  exit 0, a verdict other than PASS, or a report that does not cover exactly the staged asset set refuses. The masked
  report is kept as `ledgers/IDENTIFIER_GATE_REPORT.json`. Opaque compressed members the byte-level scanner cannot
  read (Parquet / zstd, counted by the gate) are decoded here with pyarrow (Parquet -> Arrow IPC, scanned with the same
  `scan_identifier.Scanner`); remaining undecoded members must equal `--opaque-declared` (default 0) -> the v1.5.1
  manual pyarrow check of the 4 portable Parquet members is now automatic.
- **Outputs only after every check:** `assets/` (published set + `SHA256SUMS.txt`, sorted, `<sha>  <name>` LF),
  `RELEASE_MANIFEST.json` (asset, size, sha256, source class, detail; gate version/verdict/opaque counts; epoch;
  python / zlib version of the build environment), `RELEASE_BODY_DRAFT.md` (asset table with hashes, no names),
  `ledgers/`. Any refusal (exit 1, `REFUSED: <reason>`) removes the staging folder: no `assets/`, no SHA256SUMS. The
  output folder must be empty. Identity file: read by the gate (and here for `emails` / the opaque scan); never printed,
  copied or recorded (its path is not written either). `--dry-run`: every check + the gate, then the staging is
  discarded.
- **Determinism:** same inputs + same interpreter -> byte-identical output tree (tested). Across interpreters the
  deflate stream depends on the zlib build (recorded in the manifest); the published copies are unaffected.

### Asset table (name -> source class)
| Asset | Source class |
|---|---|
| `StatExplore-1.6.0-portable.zip` | copied-qualified |
| `statexplore-1.6.0-source.zip` | copied-qualified (comment = commit) |
| `StatExplore-1.6.0-Acceptance-Kit.zip` | copied-qualified |
| `StatExplore-1.6.0-ATA-Pilot-Kit.zip` | copied-qualified |
| `StatExplore-1.6.0-Qualification-Runner.zip` | copied-qualified (ZIP) or built-deterministic (folder) |
| `StatExplore-1.6.0-Evidence.zip` | built-deterministic |
| `StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip` | built-deterministic (public derivative of the pinned private parent) |
| 8 x `StatExplore-1.4.0/1.5.0/1.5.1-*.public-N.zip` | derivative (INT-151-11, as-is) |
| `SHA256SUMS.txt` | over the 15 assets above |

### Needed on release day
- From the frozen candidate / qualification: the five qualified ZIPs and the PF v0.18.0 private ZIP with their names
  and hashes in one qualified manifest (G0 identity manifest), the full build commit, the evidence folder (final
  records, registers, Q1/Q2, perf/offline, red/green) and the record files whose `evidence/...` citations are checked.
- Owner: OWN-160-01 publication approval (gates green). Open: whether the runner is published as the qualified ZIP
  (preferred) or packed from the bound folder; `--opaque-declared` stays 0 unless a member type appears that pyarrow
  cannot decode (then an owner-visible declaration).
- The gate covers the `allowed_folders` identifier only (as specified); owner names / e-mail / computer name in the
  copied qualified assets are covered by `packaging/build.py privacy_check` and the evidence sanitizer, not by this
  builder.

### Tests (`tests/test_v160_kit_release.py`, 18 passed in ~6 s; `tests/test_v160_infra2_privacy_gate.py` 6 passed, 1 declared skip without the identity env)
`test_K06_determinism_byte_identical_rebuild`, `test_K06_fixed_timestamps_attributes_and_inner_manifest`,
`test_K06_copied_assets_byte_identical_zip_comment_kept`, `test_K06_refuses_hash_mismatch_of_a_qualified_asset`,
`test_K06_refuses_source_zip_without_commit_comment_and_unlisted_input`, `test_K06_refuses_derivative_pin_mismatch`,
`test_K06_gate_refuses_planted_synthetic_identifier[nested_zip]`, `[sqlite]`,
`test_K06_gate_self_test_failure_refuses`, `test_K06_gate_clean_run_covers_exactly_the_published_set_without_residual`,
`test_K06_opaque_parquet_decoded_and_scanned`, `test_K06_undecodable_opaque_member_needs_exact_declaration`,
`test_K06_refuses_when_a_cited_evidence_path_is_not_a_member`, `test_K06_refuses_records_without_citations_unless_allowed`,
`test_K06_pf_public_derivative_ledger_exact`, `test_K06_pf_private_must_be_qualified`,
`test_K06_sha256sums_exact_and_manifest`, `test_K06_dry_run_writes_no_assets_and_out_must_be_empty`.

### Dry run
`--synthetic-dry-run E:\sx_v160_work\kit\release\synth` (venv Python 3.11.1, zlib 1.2.13): 15 assets, gate PASS,
0.46 s / 0.27 s for two full builds, byte-identical rebuild True. Read-only gate over the 8 real INT-151-11
derivatives (2026-12-15, after the perf lock cleared): **PASS, 8 assets, 0 hits, 0 errors, 59 s**.

### Release-day command (after OWN-160-01 approval; output on E:)
```
cmd.exe /c 'E:\sx_v160_work\py_kit.bat -I tools\release\mk_release_v160.py --version 1.6.0 --commit <40-hex> ^
  --qualified-manifest <G0 qualified SHA256SUMS> --portable <...\StatExplore-1.6.0-portable.zip> ^
  --source <...\statexplore-1.6.0-source.zip> --kit <...\StatExplore-1.6.0-Acceptance-Kit.zip> ^
  --ata-kit <...\StatExplore-1.6.0-ATA-Pilot-Kit.zip> --runner <...\StatExplore-1.6.0-Qualification-Runner.zip> ^
  --pf-private <...\StatExplore_Permanent_Fixtures_v0.18.0.zip> --evidence-dir <evidence folder> ^
  --records <Final_Acceptance_Record_v1.6.0.md> <registers ...> --derivatives-dir E:\sx_v160_work\close\derivatives ^
  --identity-file <private identity file> --out E:\sx_v160_work\release\v160'
```
Run once with `--dry-run` first, then without; then publish exactly `assets\*` and verify the public SHA256SUMS.

## 7. What is ready, what needs the frozen candidate, what needs the owner

| Item | Ready now | Needs the frozen candidate | Needs the owner |
|---|---|---|---|
| ATA 0.11.0 / 1.10.0 | adapter, cases, tests, source pilot | `build_inventory.py` on the build → bind `INVENTORY_BOUND_160`; ATA kit build (`launcher/build_kit.py`); frozen pilot + killed pilot via the kit controller; configured suite with `ATA_REQUIRE_FROZEN=1` | – |
| Kit SX-ACC-1.6.0-1 | contract, V16, fixtures, tests | kit build; full real-display run (`Run_Acceptance.cmd <exe> -RealDisplay`; N1 + V16 window) | attended real-display run (native dialogs) |
| Runner F160 | rules, roster freeze, suite of record, JUnit reconciliation, bind, assembly | stage-code port (3.6), bind all 36 placeholders, Q1 / Q2 | Q1 review before Q2 (protocol) |
| Matched perf | harness 1.1.0, driver, launchers, dry run | `init` with the candidate (`sha256=` from the binding), 3–4 blocks, new-workload sessions | **idle attended blocks** (OWN-160-03 / -12); decisions 4.9 (1) new-workload sizing vs the 2.5 h cap, (2) block count, (3) inherited F151 CPU / memory scope |
| Offline | kit, verifier, non-elevated dry run, v1.6 kit cases pre-bound | bind `programs` / candidate / ps1 hash; workload kit = the v1.6 kit | **one UAC prompt** + attended 20 s GUI smoke; optional rehearsal on v1.5.1 first (recommended) |
| Release | builder + gate; real-derivative gate PASS | qualified manifest of the frozen assets, evidence folder, PF v0.18.0 | OWN-160-01 publication after green gates |

## 8. Results of this session (dry runs; not acceptance evidence)

- **ATA source pilot** (adapter 0.11.0, pinned tree 15a4dd3 in a scratch copy with `__version__ = "1.6.0"` there only,
  emulated 1.6.0 runtime, A1 + A3 offscreen): `Verified bundled R runtime/library files (CANDIDATE_INVENTORY_1.6.0):
  8882`; **46 CONTRACT_PASS + 2 REFUSAL_PASS, A3 32 GUI_PASS, anchors 55/55**; review `STRICT_REPLAY CONSISTENT, all
  cases pass` (archive `E:\sx_v160_work\kit\ata\pilots\source\ATA_Pilot_20261215_103807_d2a03cab.zip`, SHA-256
  4ce0d236…); 5 min 38 s. The v1.5.1 source pilot (0.10.1) replays `LEGACY_STRICT_REPLAY CONSISTENT` (41 + 2, 32, 55/55)
  under the 0.11.0 reviewer. Interpretation texts (WS_INFRA X01 note): no accepted inherited case changed outcome.
- **Kit case V16 from source** (`tests/test_v160_kit_cases.py`, offscreen): **31 / 31 PASS** + red control (a
  perturbed reference fails only its family's result check); 2 passed in 23 s. First run found 3 false FAILs in my own
  education check (a commented "install once" hint counted as a call) → fixed to the accepted ATA-218 executable-line
  rule (c238826, unit test added).
- **Perf dry run** (3 official baselines, 1 repetition, 0 warm-ups, tiers E + B + K; machine NOT idle → every run
  LOADED as designed): `init` 117 s cold / 44 s warm; per artifact ≈ 246–262 s (v1.4.0 split E 14 s / B 102 s / K 128 s);
  whole block **791 s (first) / 769 s (second)**; `verify` 24 s; all tiers passed, result tables identical across the
  three, R oracle rel 1e-9. One harness defect found and fixed in the dry run (stray-process ancestry with a recycled
  parent PID → creation-time check, regression test).
- **Offline dry run**: inventory of the v1.5.1 portable = 19 executables (incl. `R/Tcl/bin/tclsh86.exe`,
  `wish86.exe`, covered by the disk-inventory rule); probe CONNECTED (2.7–3.8 s); monitor saw the probe's connection
  (positive control of the monitor); `round --no-elevate` → BLOCKED [NOT_ELEVATED] in 10 s, evidence ZIP re-verified.
  Note: this agent environment runs ELEVATED (High integrity); the elevated round was deliberately never run.
- **Identifier gate over the 8 real INT-151-11 derivatives** (read-only): **PASS, 8 assets, 0 hits, 0 errors**, 59 s.
- **Release builder synthetic dry run**: 15 assets, gate PASS, byte-identical rebuild, 0.46 s / 0.27 s.

Test counts (all run in this worktree): `qa/ata_adapter/tests` 228 passed / 219 skipped (env-gated); app ATA tests 108
passed / 1 skipped + `test_b2_ata` 23; `test_v160_kit` 8, `test_v160_kit_cases` 2, `test_v160_kit_fq160` 11,
`test_v160_kit_offline` 91, `test_v160_kit_release` 18, `test_v160_kit_perf` 29, `test_b2_perf` 6; inherited kit tests
(test_v150_kit / test_v151_kit / test_f140_kit / test_b3_kit / test_b2_kit / test_pb_acceptance / test_a7_acceptance /
test_a5_acceptance / test_a6_ata / test_v134 / test_v160_infra2_privacy_gate / test_v140a1 -k aud136_04) pass after the
revisions (73 + 12 + 1 + 44 + 11; 4 declared skips in test_v134 / privacy gate without the private env).

## 9. Exact command sequence for the qualification day

Prerequisites: G / I / V merged (or a recorded owner decision); integrator version bump to 1.6.0 and records; ATA
`build_inventory.py` binding; re-derive `TEACHING_LIBRARY_MANIFEST` (`tests/test_v150_kit.py`) and
`tools/make_v160_kit_data.py` if references changed; build commit frozen.

1. Build (integrator): build tree made by Windows git with `core.autocrlf=false`; `packaging\build.py`; check
   `_build.json` (commit, clean, version 1.6.0); `python qa\ata_adapter\reference\runtime\build_inventory.py
   <dist>\StatExplore` → bind `INVENTORY_BOUND_160` (commit), rebuild if the commit changed.
2. Kits: `python tools\make_acceptance_kit.py <dist>\StatExplore <fixture folder: v1.5.1 kit fixtures + 50S / 52S> <out>`;
   `python qa\ata_adapter\launcher\build_kit.py --qa-dir <dist>\StatExplore --out <out>`; source ZIP `git archive
   --prefix=statexplore-1.6.0/` (comment = commit).
3. Runner: `python tools\fq160\mk_runner.py StatExplore-1.5.1-Qualification-Runner.zip E:\sx_v160_work\fq160` (after the
   3.6 port and its self-tests); in the runner folder `python bind_f160.py coverage`.
4. Roster freeze (clean extract): `python tools\fq160\mk_declared_skips.py <declared.json> <dev junit folder>
   --inherited <dev_skips.json>` → review → `python tools\fq160\roster_freeze.py <extract>\statexplore-1.6.0
   <declared.json> <roster.json> --python <venv python> --env-bat <private ATA env.bat>`;
   `python bind_f160.py groups --roster <roster.json> --declared <declared.json>`.
5. Bind: `bind_f160.py hashes …`, `provenance … --repo <repo>`, `acceptance --contract <extract>\…\contract.py
   --inherited contracts\acceptance_f151.json`, ATA frozen + killed pilots via the kit controller (pattern of
   `E:\sx_v151_work\atarun\pilots.bat`), configured suite (`tools\ata_configured\run_configured_suite.bat`,
   `ATA_REQUIRE_FROZEN=1`, `ATA_LEGACY101_ZIPS`), `bind_f160.py ata …`; `offline` (after binding `offline_f160.json`:
   `python tools\fq160\f160_offline.py inventory --portable <extracted>\StatExplore`), `seal`, `status`.
6. Suite of record (detached): `python tools\fq160\mk_suite_of_record.py statexplore-1.6.0-source.zip <roster.json>
   <declared.json> E:\sx_v160_work\sor160 --python <venv python> --env-bat <env.bat> --expect-commit <sha>` →
   `start /min E:\sx_v160_work\sor160\suite_of_record.bat` → `reconciliation.json` must be RECONCILED.
7. Kit of record on the REAL display: `Run_Acceptance.cmd <exe> -RealDisplay` (owner attended for N1).
8. Q1 (real display) → independent review → `bind_f160.py evidence --q1 <SX_F160_Q1_*.zip> --after-review` → Q2.
9. **Owner, idle blocks** (message the owner first; heavy apps closed): `sx_bench_frozen.py init --session
   E:\sx_v160_work\perf160 --artifact v140=… --artifact v150=… --artifact v151=… --artifact v160=…,sha256=<bound>
   --candidate v160 --primary v151 --seed 20261214 --warmup 2 --reps 20 --reps-per-block 7
   --protocol-revision tools\perf_protocol_v160_rev1.json` (PERF-REV-1 fixes 7 per block; labels per the revision), then per block `tools\perf_block.bat <session> <k>` (k = 1..3/4); `compare-session`. New workloads:
   `tools\perf_new_block.bat` calibration then timing (after the 4.9 (1) decision).
10. **Owner, one elevation**: `tools\fq160\Run_Offline_F160.cmd <portable zip> <kit zip>` from a normal console (one UAC
    prompt); if killed: `Run_Offline_F160.cmd -cleanup <stamp>`; evidence `Results\SX_F160_OFFLINE_<stamp>.zip`.
11. Release (after G0–G6 green, OWN-160-01): `mk_release_v160.py … --dry-run`, then without `--dry-run` (full command in
    section 6); publish exactly `assets\*`, verify the public SHA256SUMS.

## 10. Files touched outside the kit / qa area (merge risk)

`src/statexplore/__main__.py` (one `--ata-pilot-x20` branch), `packaging/statexplore.spec` (hidden import),
`src/statexplore/ata_pilot_x20.py` (new seam), `src/statexplore/acceptance/{contract,cases,cases_a6}.py`,
`packaging/acceptance_kit/*`, `tests/fixtures/v134/` (two files removed, SHA256SUMS, note),
`docs/v1.6.0/closeout/privacy/REMOVED_FROM_TREE_FIXTURES.csv` (new), inherited tests revised as listed in 1 / 2,
`tools/sx_bench_frozen.py` (1.1.0, 1.0.0 behaviour kept, `test_b2_perf` unchanged and passing),
`tools/ata_configured/env_template.bat`. Not touched: worker.R, `r/packages.lock.json`, `__init__.py` version,
README, release notes, registers, `tasks/todo.md`, `tools/v160_closeout/*`.

## 11. Open issues / decisions

1. NEEDS-OWNER (perf 4.9): the predeclared new-workload set does not fit the 2.5 h session cap / "1–2 short blocks"
   (PW-W01 adaptive cap ≈ 4.1 h, LM-W02 ≈ 3.1 h on estimates); first measure with a full-size source smoke, then a dated
   protocol revision if still needed. Block count for the matched session (3 × ~2.4 h or 4 × ~2 h; warm-ups per block
   were not in the 5.6 h estimate). Inherited F151 CPU / memory scope of MI-W01..W07 (understates R) kept unchanged.
2. Integrator: runner stage-code port (3.6); `INVENTORY_BOUND_160` at build time; version bump; re-derive the teaching
   pin and `v160_data` after G / I / V; add G / I / V cases by data (x20 CASES + checks, contract.PENDING_CASES →
   inventory with a contract revision, perf stubs → config, offline `mi_2level`).
3. Offline: one owner-attended rehearsal on the v1.5.1 portable (`dry_contract.json`) is recommended before the
   candidate round; "unrelated state unchanged" is compared on the persistent store (active-store snapshots recorded).
4. Release: PF v0.18.0 private archive does not exist yet (tested with a synthetic stand-in; manifest name assumed
   `SHA256SUMS_v0180.txt` — PF owner to confirm).
5. Kit GUI depth (2.5): per-page drivers for the new workspaces are not in V16.

## 12. Round 2 (2026-12-15, after dev/v160 merged G mediation, I MI, V AMD)

`v16/kit` fast-forwarded to dev/v160 f460973 (kit round 1 + all feature workstreams). Coordinator items:

### 12.1 ATA-225 / 226 / 227 by data (adapter 0.11.0, ATA-CONTRACT-1.10.0, 51 planned cases)

New worker entries (`pilot_worker_x20.ENTRIES`): `mlmed` (analysis.mlmed.run, the Multilevel Mediation & Moderation
route), `mi_pooled` (mi.routes.run on declared FIXED completions; the record is sealed and verified with the 1.1 reader),
`amd_partitions` / `amd_check` (discovery.amd16_cv unit_frame / partitions / verify_parts / check_config). New check kind
`value` (a path into the result values or the returned record; `key=value` selects a list element), row slices `a:b`,
and two more CSV reference layouts (`key,expected`; filtered column lists). All case definitions in `build_x20.py`.

| Case | Positive (oracle) | Refusal |
|---|---|---|
| ATA-225 mediation (PF117 `med111_opp`, MC intervals) | typed M01; routes `M01.med111.fixed.within` / `.between`; M and Y path estimates (PAR) and SEs (rel 1e-3); level-specific indirect effects (PAR); n = 414 | `m01.conflated_levels` |
| ATA-226 MI custom contrasts (PF124, 8 fixed completions, lm + C1-C4 + joint tests, Holm) | record schema `sx-mi-pooled-result/1.1` + the reader verifies it; qbar / ubar / b / t / se / df / fmi / riv / lambda / stat of C1-C4 (CF 1e-10) and Holm p vs the native-R oracle | `i07.contrast.route` (t_independent has no coefficient vector) |
| ATA-227 structured AMD validation (PF125 `binary_cluster`, k = 5, seed 125) | test rows of all 5 parts = the committed independent partition (EXACT) | `v02.cv.leakage` (row split of clustered data) |

Source smoke through the production code + scorer: 8 + 4 + 2 contract checks PASS (113 check rows / 50 contract ids in
total). `x20.PENDING` is empty. Tests: `qa/ata_adapter/tests` 228 passed / 219 skipped; `test_v0110` 17 passed incl. red
controls for every new kind (contrast value, schema, refusal id, partition, route id, indirect effect).
**Round-2 source pilot** (pinned tree 60d7175, scratch copy with `__version__` 1.6.0 there only, emulated 1.6.0 runtime,
A1 + A3 offscreen): 8882 runtime files verified; **49 CONTRACT_PASS + 2 REFUSAL_PASS, A3 32 GUI_PASS, anchors 55/55**;
review `STRICT_REPLAY CONSISTENT, all cases pass` (`E:\sx_v160_work\kit\ata\pilots2\source\ATA_Pilot_20261215_111659_b1a77d47.zip`,
SHA-256 7a2bee21…).

### 12.2 Acceptance kit: G16 / I16 / A16 (+ W16)

Same data source as ATA-225/226/227 (embedded `v160_data`, regenerated). `G16.result / typed / refusal / report / edu`
(the V16 family pattern on the mediation route), `I16.result` (contrasts + schema), `I16.reader` (the 1.1 record verifies;
the v1.5.1 reader — READABLE = 1.0 only — answers "preserved, not interpreted"), `I16.display` (custom-contrast table
shows exactly the declared contrasts, no p shown as 0), `I16.refusal`, `A16.partitions`, `A16.refusal`.
`contract.PENDING_CASES` is empty. From source: G16 / I16 / A16 all PASS + red control (an old reader that accepts 1.1
fails only `I16.reader`). Teaching-library pin re-derived again (0b74b935…; **re-derive at freeze**: ifix3 is changing
lessons concurrently). W16 (workspace workflows through real widgets) — section 12.4.

### 12.3 Runner F160 port (notes §3.6 → DONE for the run path; self-test port open)

`tools/fq160/port_f160.py` ports the F151 modules the way F151 was made from F150 (renamed copy + declared patches),
deterministically, with the review diff `binding_F160.diff` written into the runner (2193 lines):
- token renames (f151 → f160 modules, BINDING_F160, `_f160.json` contracts, version, run label SX_F160) for `f160.py`,
  `f160_stages.py`, `runner.py`, `combined.py`, `q2_extra.py`, `b3_extra.py`, `tools/collect_groups_f160.py`, the two
  launchers; exact-match patches (each must match exactly once, else the port refuses);
- `f160.py` appendix: the F160 stage rules (v160_*), the SX-ACC-1.6.0-1 acceptance rule (+ the OWN-160-14 substitution,
  NEW_CASE_IDS), INHERITED_CONTRACT_FILE = the sealed `acceptance_f151.json`; perf / offline deferral in an F160 binding
  is `BINDING_MALFORMED` (REQUIRED);
- `f160_stages.py`: v160_* source stages (the inherited pinned-suite review code), Q2 v1.6 stages, and new bodies
  `identity_g0` (exe / runtime / _build.json / source pins), `route_registry_crosswalk` (every ROUTE_ROSTER route has a
  disposition and an evidence reference in the candidate tests / PF campaign / refusal id; every inherited row a v1.6
  disposition; missing → REVIEW_REQUIRED, listed), `pf018` (BLOCKED until PF v0.18.0 is bound);
- `BINDING_F160.json` generated from the sealed F151 binding in the F151 layout (every inherited stage reads it
  unchanged): candidate values → placeholders, v1.6.0 values predeclared (51 ATA cases from this adapter, 32 GUI routes,
  159 packages, 1.6.0 rule, 408 + new-case checks, ancestry 2d8f5fd + 241076d + fa919a9), PF v0.17.0 stays bound, the
  sealed v1.5.1 values kept as `v151_reference`, no perf / offline disposition;
- `bind_f160.py` rewritten for that layout (hashes, provenance, inventory, acceptance, ata, groups — generates
  `b3_source_groups_f160.json` / `source_suites_f160.json` incl. the two Q2 selections from `collect_groups_f160.py`
  output and the F160-SKIPS/1 declarations —, recovery, perf, offline, seal, evidence): 45 placeholders, 0 orphans;
  `acceptance` binds against this tree's contract;
- PERF round: `perf_round_f160.py` / `Run_Performance_F160.bat` (binding + candidate + harness / driver hashes, then the
  owner-attended `perf_block.bat` blocks); OFFLINE round: `f160_offline.py` (already F160).
Assembled from the published ZIP: Q1 60 stages, Q2 40; `combined.Q1 / Q2` equal `stage_inventory_f160.json`.
Tests `tests/test_v160_kit_fq160.py` 14 passed (port modules / stage lists, refusals on an unbound binding and on a
perf deferral, binding layout + coverage + acceptance subcommand, groups contracts from a collection, earlier tests).
**Still open:** `selftest_f151.py` / `tools/selftest_bind_f151.py` are not ported (their ~1800 lines of negative controls
target the F151 offline / perf-deferral / X151 design); the F160-specific negative controls live in the repo tests above
and in `test_v160_kit_offline.py`. `tools/bind_f151.py` stays as history (bind with `bind_f160.py`).

### 12.4 Workspace workflows (case W16)

See the inserted section 2.6 (from the GUI sub-agent's notes).

### 12.5 Perf: G / I / V stubs enabled; full-size source smoke

See the updated section 4.9 (measured durations and the proposed block plan).

### 12.6 Offline contract

`mi_2level` bound to `I16,G15` (MI pooled routes + the inherited MI workspace with real mice imputations); new topics
`mediation` = G16, `structured_amd` = A16. Limitation recorded in the contract: no kit case imputes with a two-level
method itself (covered only by workstream I's source suite of record).

### 12.7 Round-2 results and open items

- Kit from source: V16 + G16 + I16 + A16 pass (`test_v160_kit_cases.py` 6 passed); W16 31 / 33 PASS, the 2 FAILs are a
  real application defect found by W16 (below); `test_v160_kit_gui.py` 6 passed (80.9 s; W16 alone 62.8 s offscreen).
- Inherited kit / ATA tests after round 2: `test_v160_kit` 8, `test_v160_kit_fq160` 14, `test_v151_kit`, `test_b3_kit`,
  `test_b2_kit`, `test_pb_acceptance`, `test_a5_acceptance`, `test_a7_acceptance` (73 + 8 passed), `test_v150_kit`,
  `test_f140_kit`, `test_a6_ata` + fq160 again (54 passed, 1 declared skip); `test_v160_kit_offline` 91;
  `test_v160_kit_perf` 31 + `test_b2_perf` 6; `qa/ata_adapter/tests` 228 / 219 skipped.
- **DEFECT (integrator / workstreams E, F):** a fit made on the Structured Mixed Models or Longitudinal page stores the
  page's `StructOptions` keys as result options; `registry.configured` refuses them ("undeclared option(s)"), so the
  result has NO typed 0.12 record (`project.typed_status` = refusal). The API path (V16, ATA) is typed. `W16.mixed.typed`
  and `W16.long.typed` encode the correct behaviour and FAIL until fixed (listed as OPEN in `test_v160_kit_gui.py`; remove
  from OPEN when fixed). Either declare those options in the AnalysisSpecs or keep page-only options out of the stored
  options.
- Perf PW-W01 adaptive_cap: the driver's precision half-width was set to 0.015 (was 0.02, which stopped at 1,800 < the
  2,000 cap the protocol names); a driver parameter fixed before any candidate measurement — confirm with the binding.
- NEEDS-OWNER: total owner-attended idle time ≈ 20 h in 9–10 blocks (matched 7.3–7.8 h + new workloads incl. inherited
  MI / TE ≈ 12 h) vs OWN-160-12 "~3 × 2 h + 1–2 short blocks"; ME-W01 needs the dated A7 revision quoted in 4.9.

