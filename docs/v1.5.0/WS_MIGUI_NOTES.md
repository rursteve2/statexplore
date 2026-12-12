# Workstream `migui` — Missing Data & Imputation workspace (GUI) and MI integration glue (v1.5.0)

Branch `v15/migui` from `dev/v150` 9f0f681 (first wave merged: rcode, pool, carry, teach, prec, mi). Developer-side
evidence; not independent certification. Every statistic shown comes from `statexplore.mi` (missingness, mcar, plan,
engine, store, diagnostics, mnar, routes, sensitivity, records); the GUI only collects choices, shows and stores.

## 1. Status per item

| Item | Status | Main tests |
|---|---|---|
| 1 Workspace "Missing Data & Imputation" (9 tabs) | implemented+tested | `test_v150_migui_gui.py`, `test_v150_migui_sens.py`, `test_v150_migui_plan_gui.py`, `test_v150_migui_persist.py` |
| 2 Registry hook `mi_pool` | implemented+tested | `test_v150_migui_gui.py::test_A08_registry_mi_pool_operation_matches_the_route_registry` |
| 3 Educational MI code binding + PF15 MI cases (MI-R01..R05) | implemented+tested | `test_v150_migui_pf15.py` (8 cases) |
| 4 Teaching links + MI lesson statuses | implemented+tested | `test_v150_migui_gui.py::test_M01_M13_full_flow...` (link), `test_v150_teach_library.py::test_T02_mi_lessons...`, `test_v150_migui_sens.py` (sensitivity routes) |
| 5 Dataset Explorer `0.0%` (prec open item) | implemented+tested, red on v1.4.0 | `test_v150_migui_explorer.py` (red output `tests/fixtures/v150/migui/red_v140_explorer.txt`) |
| 6 Persistence (format 3, save / reopen / autosave / recovery / migration-on-copy; old projects unchanged) | implemented+tested | `test_v150_migui_persist.py` |
| extra: defect in `mi/store.py` (sets with a non-alphabetical visit order unreadable) | fixed + red/green | `test_v150_migui_store.py` (red output `tests/fixtures/v150/migui/red_mi_d79018e_store.txt`) |

## 2. Design

### 2.1 Workspace (`gui/pages/missing_data.py`, `gui/widgets/payload_canvas.py`)
Registered in `gui/main_window.py` `SECTIONS` after "Analysis Builder" (19 sections; `tests/test_gui.py` and
`tests/test_acceptance_workflow.py` counts updated with a comment).
* **Overview**: variable selector + declared missing codes (`y = 999, -1`) + structural rules (`preg: sex == 1`,
  FilterSpec operators) -> `missingness.freeze_view`. Tables: per variable with BOTH denominators (all rows / eligible),
  rows, missing-per-row distribution, sample flow, observed-vs-missing comparisons (raw + Holm p, number of
  comparisons). Bold caveat: exploratory, not a mechanism classifier; MAR / MNAR not identifiable; no test proves MCAR.
* **Patterns**: pattern table, co-missingness, missingness map (`heatmap_payload` drawn by `PayloadCanvas`, labelled
  display sample above 2,000 rows) + text alternative (payload table).
* **Diagnostics / MCAR**: continuous variables of the view; `mcar.little_mcar` result (d², df, p with log10 p, patterns,
  EM iterations / convergence, convention) or the refusal line `Refused: <reason> [mi.mcar.*]`; "nonsignificant does
  not prove MCAR" always shown.
* **Imputation Plan** (OD11): targets, auxiliaries, purpose, outcome, passive variables (closed grammar parsed with
  `ast` into `mi.plan.Expr`; never R text), seed, maxit, donors, configurable resource limit max m (OD23) ->
  `plan.recommend`. Editors: m, maxit, seed, per-target method (eligible methods only), donors, lower / upper bounds,
  predictor matrix (check grid), visit order (earlier / later). "Apply changes" re-assesses (`plan.assess`); the view
  shows the exact plan (`describe`), estimand note, size / time estimate (`plan.estimate`), adaptive-m rule, flags and
  rationale, user overrides. "Confirm this plan" is the only way to enable Run; any change withdraws the confirmation.
  m = 1 -> `[mi.plan.m_one]`, plan unchanged. Budget: blocking `[mi.plan.budget_exceeded]` + button "Use the smaller
  plan (m = limit)" which sets m as a recorded override and still needs confirmation (never a silent reduction). Any
  hard refusal of `assess` blocks confirmation with its id.
* **Run & Diagnostics**: `engine.run` on the I/O pool (its own dedicated R worker), progress via a Qt signal, Cancel ->
  `threading.Event` (engine kills the worker; set explicitly incomplete, `[mi.store.incomplete]` shown). Context token
  captured at request (`gui.isolation.capture`); completion wrapped in `isolation.bound`; a project switch also sets the
  cancel event, and the completion is dropped (`STALE_NOTE`). Completed sets are attached with `store.attach` (project
  dirty). Diagnostics: trace / density / ECDF / histogram / boxes / categories payloads (`mi.diagnostics`), text
  alternatives, donors (`donor_plausibility`), events / failures / logged events, review acknowledgement
  (`store.acknowledge_review`, replaces the stored set with its new trust root).
* **Imputation Sets**: table (status, m, plan, dependents, replay status / tombstone). Inspect one completed dataset only
  with the consent box (`[mi.store.export_consent]` otherwise). Export only with consent through
  `export.bundle.export_transaction` (staged folder + `bundle_inventory.json`, data registered as data; long format
  `.imp` / `.id`, or individual files; `.imp = 0` / original only when "Include the original data" is ticked). Add
  imputations (`engine.extend`, new streams, new set with lineage; refused `[mi.store.incomplete]` for incomplete sets).
  Delete: explicit confirmation box; with dependents the refusal `[mi.store.delete_dependents]` names the count;
  deletion keeps a tombstone; dependent results remain viewable with "Replay unavailable [mi.store.deleted]".
* **Pooled Analyses**: set, analysis (every production key; enabled ones labelled with their MI route, others
  `[refused]`), slot widgets reused from the Analysis Builder (`SlotWidget`, `framework.eligible`) restricted to the
  set's plan variables, options (choice / bool / int / float / level), optional MI-R17 prediction grid
  (`x = 0, g = b; ...`). `routes.run` on the R thread (session worker, isolated requests). Result sealed
  (`records.seal`) and stored as an `AnalysisResult` kind `mi_pooled` (`mi/results.py`). Display from the sealed record
  (`records.verify` + `records.display`, numbers via numfmt): pooled default view, variance components (ubar, b, t,
  riv, lambda, FMI), per-imputation estimates (OD24), joint / term tests, sample flow, predictions, Monte Carlo
  precision (`plan.monte_carlo_precision` from the stored Q_i / SE_i), metric refusals with ids, provenance, replay
  availability. Refused routes MI-R12..R16, R18..R20, R22 are listed with their ids and reasons (MI-R12/13/14/20 kept
  refused, pending the owner decision). "Learn about this" is bound to the shown stored result.
* **Sensitivity**: complete-case comparator (`routes.complete_case` + `sensitivity.with_complete_case`, table title
  states "different samples" with both n), alternative plan (second complete set, same analysis,
  `sensitivity.compare_plans`), MNAR delta grid: target (continuous -> outcome units, binary -> log-odds), grid,
  estimand term, rationale -> "Lock scenario set" validates every scenario first (`mnar.mnar_plan`,
  `sensitivity.validate_plan`) and shows the `SensitivityPlan` hash BEFORE any result; "Run delta scenarios" is refused
  `[UI-MI-SENS-UNLOCKED]` until locked; runs `mnar.run_scenarios` (common random numbers) + `delta_sensitivity`
  (tipping table, sign reversal, disclaimer). Static refusal lines: ordinal / nominal `[mi.mnar.unsupported_type]`,
  multilevel `[mi.mnar.multilevel]`, bounds `[mi.mnar.constraint]`. Results stored as kind `mi_sensitivity`
  (SHA-256 sealed body, `results.verify_sensitivity`).
* **Code & Audit**: confirmed plan JSON (plan id), the set's exact R code (manifest setup script + chain function +
  per-stream calls), the pooled analysis' exact R script, the manifest; the educational code of the shown pooled
  result (`EduCodePanel`, copy / save only; no run button).
* Refusals: every disabled action has a `RefusalNote` line with a stable id. New GUI ids in
  `core/registry.UI_REFUSALS`: `UI-MI-NO-DATA`, `UI-MI-NO-VIEW`, `UI-MI-NO-PLAN`, `UI-MI-UNCONFIRMED`, `UI-MI-RUNNING`,
  `UI-MI-NO-SET`, `UI-MI-NO-RESULT`, `UI-MI-NO-ANALYSIS`, `UI-MI-SENS-UNLOCKED`; MI capability / route ids are accepted
  by `refusal_note.refusal_text` through the new `registry.refusal_id` (fail closed for anything else).
* Keyboard / accessibility: all actions are buttons with accessible names; refusal notes are Tab-focusable; plot
  canvases carry an accessible description and a visible text alternative.
* Numbers: `core.numfmt` everywhere on screen; stored result tables are produced under `numfmt.v14_profile()`
  (`mi/results.py`), never the user's display setting.

### 2.2 Registry hook (`core/registry.py`, minimal)
`OPERATIONS` += `"mi_pool"`, derived in `_surfaces` from `mi.routes.mi_pool_allowed(key)`; `refusal(key, "mi_pool")`
returns `"<reason> [<id>]"`; new `mi_pool_refusal(key) -> (id, reason)` (from `routes.refusal_text`) and
`refusal_id(id)` (GUI id or MI capability / route / metric id). No existing operation changed.

### 2.3 Educational MI code binding (`mi/edu_binding.py`, `export/edu_code_routes/mi.py`, `export/edu_code.py`)
`edu_values(plan, set, spec, ds, record)` -> `values["mi_edu"] = {"plan", "analysis", "columns", "app"}`: the confirmed
plan transcribed (methods as requested, passive `~I(...)`, predictor matrix, structural cells excluded from `where`,
visit order, donors, m / maxit / seed, levels in the long export's text, reference level first, logistic event last).
Concise models: t one-sample / paired (lm on 1 / on the difference), t independent (lm with the second group as
reference = first - second), lm, logistic and Poisson (+offset) with `pool(dfcom = Inf)` as the app's routes. With
`app` bound, `for_plan` reads the consented long export (`imputations_long.csv`, `.imp = 0` included), runs mice on
the `.imp = 0` rows (illustrative draws) AND a section "Pool StatExplore's own imputations" (`as.mids` -> `with` ->
`pool`). Status `EQUIVALENT_ESTIMAND_DIFFERENT_METHOD`, differences = "The imputation draws differ ... (per-chain
L'Ecuyer streams) ... the section ... reproduces the app's pooled estimates, standard errors and df ... exact replay
= full reproduction code". Welch t, interactions / polynomial terms, per-target donors and other keys: NOT_AVAILABLE
with the exact-code pointer. The unbound rcode contract (EXACT for a plain plan record) is unchanged.

### 2.4 Teaching (`teaching_library/render.py`, lessons)
`routes_for_result`: kind `mi_pooled` -> `mi:<route id>` + `mi:MI09` (`mi:MI14` for MI-R17) + `mi:MI08`;
`mi_sensitivity` delta -> `mi:MI-R21`, `mi:MI11`; complete case / alternative plan -> `mi:MI10`. Lessons MI01–MI11,
MI14, MI15: status `supported` (vocabulary: supported / generic / conditional / unsupported), version +1, reviewed
2026-12-12, the availability paragraph / section rewritten to state where it is in the workspace (MI08 says D3 is not
implemented; MI14 lists the R17 limits and refusals). MI12 (design-aware multilevel / survey MI) and MI13 (MI + AMD /
validation) stay `conditional` (their routes are refused). Manifest regenerated with `tools/teach_library_manifest.py`
(0 problems). `test_T02_mi_lessons_are_conditional_and_unsupported_claim_nothing` updated (comment in the test).

### 2.5 Store defect (`mi/store.py::_assemble`)
`where.json` is written with sorted keys but the layout is in visit order; the reader compared the orders, so any set
whose visit order was not alphabetical failed `from_bytes` (journal write, atomic save read-back, every project
reopen) with `mi.store.integrity`. Now names / counts are compared as sets and the visit order restored from the
layout. Red on the mi code (d79018e), green here.

## 3. Files touched outside my area (merge risk)
* `core/registry.py` (OPERATIONS + `_surfaces` + two functions + UI ids) — merge carefully with any registry change.
* `gui/widgets/refusal_note.py` (one call: `ui_refusal` -> `refusal_id`).
* `gui/main_window.py` (import, SECTIONS entry, pages dict entry).
* `gui/pages/dataset_explorer.py` (A11 percent text; prec's file).
* `export/edu_code_routes/mi.py`, `export/edu_code.py` (rcode's files).
* `mi/store.py` (mi's file; 6 lines in `_assemble`).
* `teaching_library/render.py`, 13 lesson JSONs, `manifest.json`, `tests/test_v150_teach_library.py` (teach's files).
* `tests/test_gui.py`, `tests/test_acceptance_workflow.py` (section count 18 -> 19 with comments).

## 4. Tests (exact commands; all real R / mice 3.20.0 runs, no skips)
```
cmd.exe /c 'E:\sx_v150_work\t_migui.bat ... tests\test_v150_migui_explorer.py tests\test_v150_migui_pf15.py tests\test_v150_migui_store.py tests\test_v150_migui_gui.py tests\test_v150_migui_sens.py tests\test_v150_migui_persist.py tests\test_v150_migui_plan_gui.py'
```
Final run: 24 passed (0 failed, 0 skipped). Regression of touched areas (same helper, labels x1..x4 / fin2):
`test_gui, test_acceptance_workflow, test_v150_carry_a08, test_v150_carry_a09, test_b3_iso` 40 passed;
`test_a6_gui, test_a4_assistant, test_a5_teach, test_v134_gui, test_v150_teach_gui, test_w1_08_reporting,
test_a6_tch_c56, test_pb_iso` 281 passed; `test_a7_acceptance, test_v150_prec_gui, test_v150_rcode_gui,
test_w1_09_persistence, test_project, test_backward_compat, test_f140_iso` 65 passed + `test_a7_studio` 26 passed (after
fixing a real defect it found: Export's clicked(bool) reached `export_set(folder)`); `test_v150_mi_store, _engine,
_diagnostics, _mnar, test_v150_pool_records, _refusals, test_v150_teach_library, test_w1_registry` 902 passed;
`test_v150_rcode_static, _adverse` 123 passed, `test_v150_rcode_routes -k MI` 12 passed; registry group
(`test_w1_registry, test_alpha3_audit1, test_b2_hist, test_w1_01_contracts`) passed (6 skips are pre-existing
parametrization skips "mu exists only for the one-sample test").

## 5. Independent references
* V15-PF15 MI cases (`tests/fixtures/v150/V15-PF15/mi_cases.json`, pinned in eb9fb21 before the binding 1717f30):
  oracle A = app pooled record; oracle B = the shown educational script run in a fresh `Rscript --vanilla` with only
  the pinned library, pooling the app's consented long export with `mice::as.mids` / `with` / `mice::pool` (mice's own
  `barnard.rubin`). Tolerance pinned: closed form rel 1e-9, glm rel 1e-6 (IRLS class). Generator
  `tests/v150_migui_data.py` (seed 1555, n 80, synthetic). Positive: 6 routes agree (estimates, SE, df, m). Adverse:
  Welch -> NOT_AVAILABLE; bound status never EXACT.
* GUI tests compare drawn marks with the payload rows (map, traces) and stored values with `records.verify`.

## 6. Matrix rows (fill-in proposals)
07: M01 / M02 / M03 — GUI part IMPLEMENTED_TESTED (`gui/pages/missing_data.py`; `test_v150_migui_gui.py::test_M01_M13_*`,
`test_v150_migui_plan_gui.py::test_M01_M04_*`). M04 / M05 — confirmation, adjustments, budget alternative, m = 1,
extension: `test_v150_migui_gui.py::test_A08_M05_*`, `test_v150_migui_plan_gui.py::*`. M06 — sets list / inspect /
export / delete / persistence: `test_v150_migui_gui.py::test_M06_*`, `test_v150_migui_persist.py::*`,
`test_v150_migui_store.py`. M07 — diagnostics + cancel: `::test_M07_*`, full flow. M11 — `test_v150_migui_sens.py`.
M13 — sealed stored records, default pooled view + per-imputation, replay status: full flow + delete test.
R02 (MI binding): `test_v150_migui_pf15.py`. T01 (MI result links): full flow, sens test. A11 open item: explorer test.
08: MI-R01..R05 educational code column: EQUIVALENT_ESTIMAND_DIFFERENT_METHOD (pooled algebra verified, draws differ),
evidence V15-PF15 MI cases; MI-R17 GUI route: `test_v150_migui_plan_gui.py::test_M05_..._MI_R17_prediction_grid`.

## 7. Known open / owner decisions / limitations
1. **Privacy of the set manifest (depends on mi)**: the merged `mi/engine.py` records the setup script with the real
   work folder path (`inputs.setup_script`); the GUI uses the session work folder (under TEMP, which can be a profile
   path). The mi workstream has an uncommitted fix (`DATA_DIR_PLACEHOLDER`) in its worktree; it must be merged before
   release, otherwise project files with sets embed a local path.
2. Custom linear contrasts / joint tests (`MIAnalysisSpec.contrasts / joint_tests`) are not editable in the GUI (route
   term tests produced by the routes are shown). Known gap; API exists.
3. MI-R12/13/14/20 kept refused (owner question open); MI12 / MI13 lessons stay conditional.
4. Real-display (non-offscreen) GUI run not done; PF17 long run is mi's open item.
5. The Analysis Builder's own results cannot be "sent" to the MI workspace; the analysis is specified in the Pooled tab
   (reusing the builder's slot widgets).

## 8. Proposed kit checks (for `kit`)
* MIGUI-K01 (M04/OD11): open workspace on the PF15 MI dataset, freeze, recommend -> Run disabled with
  `[UI-MI-UNCONFIRMED]`; confirm -> Run enabled. Assert the plan id shown == `plan_id` stored in the resulting manifest.
* MIGUI-K02 (M05): max m 20 -> `[mi.plan.budget_exceeded]` visible, confirm disabled; "Use the smaller plan" -> m 20
  recorded in `user_overrides` (`["m", 58, 20]`), unconfirmed until confirmed; m = 1 -> `[mi.plan.m_one]`.
* MIGUI-K03 (M07): cancel mid-run (m 8, maxit 40) -> set status `incomplete`, Pooled button disabled with
  `[mi.store.incomplete]`.
* MIGUI-K04 (EXT-A7-03): project switch during a run -> no set in either project, status text contains the stale note.
* MIGUI-K05 (M06): delete a set with one dependent pooled result -> `[mi.store.delete_dependents]` until confirmed;
  after deletion the result is in the project and its view says `Replay unavailable [mi.store.deleted]`.
* MIGUI-K06 (M06 export): export without consent refused `[mi.store.export_consent]`; with consent the folder has
  `bundle_inventory.json` (data_consent true) and `imputations_long.csv` with `.imp`/`.id` first and no `.imp = 0`
  unless "Include the original data" was ticked.
* MIGUI-K07 (M13): pooled MI-R03 record `records.verify` passes; per-imputation rows = m; stored table name
  "Pooled estimates (Rubin's rules)"; reopen the saved project (format 3) and the record digest is unchanged.
* MIGUI-K08 (R02 / PF15): for PF15-MI-R01a..R05 the educational script + consented long export run in fresh R agree
  with the record (tolerances in `mi_cases.json`); status EQUIVALENT_ESTIMAND_DIFFERENT_METHOD.
* MIGUI-K09 (M11): delta grid lock shows the SensitivityPlan hash before results; the stored sensitivity record's
  `plan.plan_hash` equals it; three scenario hashes distinct.
* MIGUI-K10 (A08): refused analysis `mann_whitney` -> `[mi.route.r22.refused]`; refused-route panel lists r12, r13,
  r14, r18, r19, r20 ids.
