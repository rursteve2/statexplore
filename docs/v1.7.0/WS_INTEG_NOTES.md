# Workstream integ (v170/integ) — CFA / SEM integration notes

Branch `v170/integ` from 7dbfed26 (groups A–E + v1.6.4 corrections merged); worktree E:\sx7_integ. Merged
v170/cfa 58fe12db (group B review round 1) on integrator instruction (4c7305ef). Scope: tracker E01–E03 integration
side, A01 GUI side, the cross-group carry-forward items of LATER.md, review B P1-1 (blocker) and P2-3.

## 1. Engine (analysis/sem/engine.py, delimited "v170/integ" blocks)
- **Data-edit race**: `engine.snapshot(ds)` (deep copy sharing only the frozen raw frame) is taken on the GUI thread
  before dispatch; `SemController.fit` / `run_invariance` / `run_nested` hand the snapshot (and its identity) to the R
  thread. Later live edits cannot reach the fit; an unbound "data changed while the fit ran" still follows (G-6).
- **Input check in result.script**: `engine.input_check(session, view)` synchronizes the worker and prepends a
  delimited block (`# ---- StatExplore: input check ...` / `# ---- end of input check ----`) to the body: it stops
  unless `tools::sha256sum(sx_data_file)` equals the analysed CSV's SHA-256. Applied to engine.fit, invariance.run and
  nested.compare. The recorded script is still exactly what the worker evaluated (provenance `script_sha256`
  matches); replay on the same data is bit-identical (est / SE), on other data it stops. `exporters.portable_text`
  strips the block (portable copies carry their own check of the exported file); `rviews.with_data_check` no longer
  adds a second check.
- **p display**: GUI p columns (`pvalue`, `pvalue.scaled`, numfmt p names) show `<1e-16` for p < 1e-16 (lavaan's
  `2 * (1 - pnorm(|z|))` floor, including 0), other p through `numfmt.fmt_p`.

## 2. Review C leftovers
- seed outside R's integer range (|seed| > 2147483647) refused before R (`sem.options.unsupported`, model options
  check; every seeded route).
- `sem.paths.disturbance_on_path` reason: "not supported in this version (a covariance beside a direct path, a 'bow',
  is not identified; other forms may be identified but are not validated here)" — no longer claims
  non-identification for bow-free models (`m ~ x; y ~ m; x ~~ y`).
- latent-interaction id for lowercase / mixed-case `xwith`, `A^2`, `I(A*B)` (syntax and stored names) and
  `int := A*B` with factors; observed powers (`x^2`) -> `sem.model.observed_interaction`.
- C08 test asserts the id (strengthening of group C's test, not a weakening).
- committed tests: covariate-adjusted parallel mediation with correlated mediator residuals vs NumPy ML algebra
  (incl. std_all and the cov(a1, a2) term of the ind_total SE, negative control), bootstrap RNG restore in fresh R.
- `_effects_parse`: a defined effect whose component lavaan did not return is unverified (row error), never a
  KeyError.

## 3. Review B P1-1 (blocker): NOT INTERPRETABLE on every surface
`report.not_interpretable(c)` reads group B's `admissibility.interpretable` + `reasons` (SEM_API §10; falls back to
convergence / post-check / df < 0 only for contracts without the verdict). Narrative (banner, no estimate
sentences, no fit indices, "admissibility: NOT INTERPRETABLE (...)" instead of "admissibility check passed"),
limitations, all three explanations, `fit_sentence` (df < 0: no indices), compact table title + notes, exported
results_table.html / .csv, block CSVs, manifest (`interpretable`, `not_interpretable_reasons`), diagram caption,
the five R views (header comment) and the GUI header (red banner; "lavaan post-check" and "admissibility" shown
separately). Tests with the reviewer's four cases + an interpretable control.

## 4. GUI wiring (gui/sem/)
- `report_panel.ReportTabs` in the results panel: Diagram (render_result WITH the project; unstandardized /
  standardized; per group), Explanation (Beginner / Intermediate default / Advanced; `explanation(result, level,
  project)`), Narrative (`narrative(result, project)`), R code (five views via `result_views(result, dataset,
  project)`, Save R code). "Export publication…" (`export_publication`; enabled only for a current result; a previous
  result is refused before writing).
- Block names reconciled: `report.EXPECTED_BLOCKS` now lists the registered names; `RENAMED_BLOCKS` records what group E
  expected vs actual (effects -> defined_effects; reliability / htmt -> measurement_quality; nested / invariance =
  separate result kinds; multigroup = table builder). `report.group_renderers()` maps every group block to the group's
  own table builder (admissibility, fit_full, rsquare, modindices, defined_effects, bootstrap, path_summary,
  measurement_quality); exports and the GUI use them (generic rendering when a block has no table); admissibility is
  shown first.
- Group B: ModificationBox (rows of the shown CURRENT fit; explicit confirmation checkbox; `controller.apply_modification`
  -> NEW model version named "<version> + <parameter>", the fitted version kept); NestedBox in the Compare tab
  (first = restricted; both current fits required; group B's table).
- Group C: "Mediation & bootstrap" tab — MediationBox (X, ordered mediators, Y, covariates, serial / parallel,
  mediator covariances; factors keep their indicators) -> `mediation.build` -> `controller.apply`; BootstrapBox
  (resamples + seed, both explicit; disabled with the reason outside ML / listwise / one group / continuous); a
  bootstrapped fit runs through `bootstrap.fit` with a cancel event (Cancel fit ends the worker).
- Group D: measurement-quality tables via the block renderer; Invariance tab (family, steps, ordinal
  parameterization, partial releases from the model's parameters; `invariance.run` on a snapshot; group D's tables
  incl. the latent-means gate result); multigroup fits show "Multigroup parameter listing … not a comparison of latent
  means (use the Invariance tab)".
- A01: Factor Analysis page "Copy to CFA / SEM…" -> `EfaCopyDialog` (every item: a factor or "exclude"; the suggestion
  is shown and filled only by "Use the suggestion"; editable factor names) -> `cfa_copy.copy_efa_to_cfa` ->
  `open_preconfigured("CFA / SEM", {"sem_model": …})` -> `SemPage.receive` -> `controller.new_version` (validated
  path, new model version).
- Builder: treatment selector for observed variables that appear only in regressions / covariances.

## 5. Registration
- Guided Assistant: new rule set **v170-1** (`analysis/assistant_v170.py`), its own tab "CFA / SEM (v1.7.0)"
  (`V170AssistantPanel`, a subclass of the v1.6.0 panel parameterized by its rule-set module; v160-1 and c07-2
  unchanged, their tests unchanged). 18 leaves; refused neighbours with declared SEM ids; opening records v170-1.
- Teaching: `integration.SURFACE_ROUTES["CFA / SEM"] = sem:cfa, sem:latent, sem:path` ("Learn about this" without a
  result); result requests use res's `routes_for_result` SEM branch.
- Worked example: `ex.SEM01` in `examples.EXAMPLES` (surface "sem", checks on the "Model fit" table: npar, chisq, df,
  cfi, tli, rmsea, srmr, logl) and `ds.sem_nursing_attitudes` in `datasets.DATASETS` (registered by datasets_sem at
  its end, so either import order works). Native-R reference: `tools/integ170/sem_example_reference.R` (plain
  lavaan, predeclared ML options + DEV-170-01 pin) -> `tests/fixtures/v170/integ/examples_expected_v170.json`, shipped
  byte copy `teaching_library/data/examples_expected_v170.json`, registry `tests/fixtures/v170/integ/REGISTRY_v170.json`
  (SHA-256). Teaching manifest regenerated: 213 files, 170 lessons, problems 0.
- Route roster: `docs/v1.7.0/binding/ROUTES_v1.7.0.csv` from `make_routes.py` (24 IMPLEMENT / CONDITIONAL rows +
  one REFUSE_WITH_REASON row per declared SEM id = 84 rows; refusal rows from the live registry with the tests that
  assert each id). The v1.6.0 roster / capability register are unchanged (SEM ids are not in the v1.6.0 REFUSALS hook).
  A v1.7.0 capability register is a records-stage item (not produced here).

## 6. Successor edits to inherited / other groups' tests (allowed type: set / count grows; documented)
| Test | Edit |
|---|---|
| test_v160_ifix_teach::test_T06_v160_registry_lists_exactly_the_new_datasets | datasets minus the v1.7.0 registry datasets (set grows) |
| test_v160_ifix_teach::test_T06_v160_shipped_expected_equals_v15_plus_registry_references | v1.6 part compared without the v1.7.0 keys; total = v15 + v16 + v170 (count grows) |
| test_v150_teach_examples::test_T06_example_checks_reference_expected_values | accepted surfaces + "sem" (set grows) |
| test_v170_res_teach::test_RES_teach_example_dataset_is_pinned_synthetic_and_never_a_validated_measure | the dataset is now in DATASETS (registered at integration, as the res notes anticipated) |
| test_v170_res_results::test_RES_E01_defined_effects_and_unknown_blocks_render_generically | fit_full now has group B's renderer; generic rendering checked on an unregistered block name; override check kept |
| test_v170_path_models::test_C08_latent_mediation_and_group_comparison_remain_available | asserts the refusal id (strengthened, review C P4-2) |

## 7. Tracker
`verification_tracker_v1.7.0.csv` "Test ID mapping" filled for all 33 rows (no statuses / passes);
`test_v170_register` (15) passes on it.

## 8. Tests run
(see section 9, filled after the broad run)

## 9. Open items / owner questions
(see final section)
