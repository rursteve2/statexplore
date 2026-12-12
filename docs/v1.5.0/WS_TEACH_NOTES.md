# Workstream `teach`: Teaching Studio 2.0 (T01-T09, SIM01-SIM11, V15-PF14)

Branch `v15/teach` (from `dev/v150` 0c911c2). Developer-side evidence only (offscreen Qt, pinned R 4.6.2 library);
not candidate-bound, not a qualification run.

## 1. Design

- **Structured library** `src/statexplore/teaching_library/` (package code) with JSON content in `data/`:
  `manifest.json` (schema `sx-teaching-library/2`, library 2.0.0, SHA-256 of every content file, CRLF-normalised),
  `lessons/<id>.json` (126 lessons, one per file), `references/*.json` (≈340 references), `exercises/*.json`
  (220 exercises), `glossary.json` (140 terms), `formula.json` (22 operator entries, every expansion verified in R),
  `overlay_rev1.json` (34 read-time corrections of rev1 cards), `examples_expected.json` (pinned native-R values of
  the worked examples). `schema.py` validates every field (explicit Python, all problems listed); `load()` refuses a
  library whose files differ from the manifest or fail validation (fail closed, reason shown in the page).
- **Lesson model**: stable id (`method.C03`, `power.P07`, `crosscutting.X08`, `mi.MI08`, `concept.pvalue`,
  `unsupported.survival`), version, kind, status (supported / conditional / generic / unsupported), matrix ids, rev1
  card, `routes` (production route ids), `options` (one explanation per claimed option value), synonyms, browse facets
  (objective / variable type / design / family), shared `facts` (estimand, null, statistic, interval — rendered at the
  top of EVERY level), four levels of sections, `numeric_example` (data + `r_check` + values + kinds; text uses
  `{{name}}` placeholders, never typed numbers), assumptions, alternatives (lesson links), mistakes ("what not to
  write"), limitations, inputs / outputs, code method id, example / simulation / exercise links, reporting (checklist,
  examples in APA 7 / clinical / general with identical placeholder sets, not-to-write), valid / invalid cases,
  references, reviewed date, notes. Mathematical level of method / power / MI lessons must contain `notation`,
  `estimand` and `formulas` or `algorithm` (iterative estimators: likelihood / estimating equations, no fake closed form).
- **Rev1 / rev2 preserved**: `analysis/teaching_cards.py` and `teaching_supplement.py` unchanged (rev1 content hash
  test still holds); lessons name their rev1 card, the page shows it verbatim on "expanded detail", and
  `overlay_rev1.json` gives versioned corrections quoting the rev1 text exactly (validator enforces equality).
  Existing reporting (`analysis/reporting.py`, Report dialog), Teaching Studio interaction plots / JN / slopes,
  plot education (`viz/teach.py`), five R views, Example Finder and assistant are unchanged.
- **Route enumeration** `teaching_library/routes.py`: 469 production routes derived from the live definitions
  (builders SPECS keys + every choice / bool option value; mixed engines / families / estimators / random /
  residual / GEE correlation / df method / time coding / interactions; survey kinds / replicate types / lonely-PSU /
  rank scores; EDA kinds and plot kinds; power designs incl. attrition, cluster, equivalence / noninferiority designs;
  screening methods; AMD families / structures / strategies / model types; validation schemes / targets / AMD
  validation; comparisons and approach groups; Studio raw types / fitted / engines; teaching features; X01-X14;
  MI01-MI15 and MI-R01..R22). Coverage gate `teaching_library.uncovered_routes()` (EXCEPTIONS is empty).
- **Rendering** `render.py`: levels with shared facts, numbers only through `core.numfmt` (`fmt_value`), APA p
  convention (`p = .031`, `p < .001`, never 0); `lessons_for_result()` maps a STORED result (kind + stored options /
  spec) to its lessons (most specific first) and labels a fallback GENERIC; `result_report()` writes "your result" in
  three styles from the result's numeric table cells (`analysis.reporting.gather` column vocabularies; no free-text
  parsing), keeps one-sided open bounds, refuses failed / invalid / cancelled results with the reason;
  `lesson_markdown()` self-contained export with provenance and citations, no row-level data.
- **Simulations** `simulate.py` (numpy PCG64, scipy): SIM01-SIM11 per spec §3, validated controls (finite, integer,
  ranges, SD > 0, |rho| < 1, m0 <= m, PD covariance for SIM07, work budget 6e6 draws), cancel between chunks of 250
  replications (`SimCancelled`, nothing partial returned), record (seed, RNG + numpy version, params, completed /
  failed replications), Monte Carlo SE / exact Clopper-Pearson bands, analytic / known-truth references, payload
  layers + alt text. SIM10 uses proper Bayesian normal-regression imputation (mice "norm" algorithm, exact for one
  incomplete variable, no iterations needed) and Rubin / Barnard-Rubin pooling, verified against `mice::pool.scalar`.
- **Synthetic datasets** `datasets.py` (12, nursing / clinical / general, incl. 4 intentionally invalid: sparse group,
  undeclared 999 code, target leakage, structural missingness) with dictionary, units, roles, design, ground truth,
  seed; byte-pinned CSVs. `to_dataset()` imports into a NEW Dataset and declares measurement levels / roles.
- **Worked examples** `examples.py`: 73 examples — every registry analysis (53, incl. option variants), every power
  design P01-P12, mixed (lme4 / glmer / GEE), survey (mean / linear / crosstab / rank), EDA describe — each with steps,
  narrative, checked result cells; `run_example()` runs the production route on a fresh synthetic dataset.
- **Exercises** `exercises.py`: choice (per-option feedback) and numeric (absolute tolerance; text, NaN, inf, comma
  decimals refused as invalid, never correct); reveal / reset; no score stored.
- **GUI**: new section **"Teaching Studio 2.0"** (`gui/pages/teaching_studio.py`), inserted before the inherited
  "Teaching Studio" (interaction plots), which is unchanged and linked. Library sidebar (search, browse facet tree,
  favourites, recents), level selector (per-user QSettings `teaching2/level`), favourite toggle, tabs: Lesson
  (compact; "Show expanded detail" adds section details and the verbatim rev1 card), Example / your result (sandbox
  button), Assumptions & alternatives, Code, Simulation (generated controls, seed, Run / Cancel / Reset / Replay,
  QPainter plot with alt text + results table), Exercises, Reporting (style per user), Glossary & formulas.
  Copy / export Markdown, copy reporting text.
- **Code tab**: calls ONLY `export.edu_code.template_for_method(method_id)` (standalone) and `for_result(result)`
  (linked); renders status, reason, explanations, packages, data note, differences; Copy / Save copy `code` only; no
  run button. Existing exact views (`export.code_views.result_views`) shown unchanged below for a linked result.
- **Analysis-linked entry** `gui/teach_link.py`: "Learn about this…" button on Analysis Builder (ResultActions key
  `learn`), EDA, Survey, Mixed, Screening, Validation & Uncertainty, Model Comparison, Visualization Studio (a drawing
  of a stored result links to that result), AMD (search-level), AMD validation panel, Research Design (route
  `power:<design>`), inherited Teaching Studio; Guided Assistant cards get "Learn about this method…" (labelled as a
  recommendation, nothing run). Requests carry the result object and the `gui.isolation` context; the Studio refuses
  to bind a result from a previous project, clears the binding on `project_changed`, and "Back" returns to the origin.
  MI results: `routes_for_result` maps kinds `mi_*` / `pooled*` to `mi:MI09` (to be reconciled with the mi / pool
  workstreams' final kinds).
- **Sandbox**: "Open this example's data as a synthetic sandbox project" asks the normal Save / Discard / Cancel
  (`MainWindow._discard_answer`), then `state.set_project(Project(new synthetic Dataset))` (unsaved, `path is None`,
  `settings["teaching_sandbox"]`). The previous project's file and objects are not modified.

## 2. Status per item

| Item | Status | Evidence |
|---|---|---|
| T01 standalone + result-linked | implemented+tested | test_v150_teach_gui.py (standalone, every surface button, exact result binding, back, stale project switch, stale request refused, assistant recommendation) |
| T02 versioned inventory / coverage | implemented+tested | 469 routes, 0 uncovered, 97/97 matrix-06 rows; test_T02_* |
| T03 four levels, shared facts | implemented+tested | test_T03_four_levels_render_with_shared_facts[126 lessons], test_T03_every_filled_number_is_the_verified_value |
| T04 navigation, glossary, formula, concepts | implemented+tested | test_T04_* (synonym search, browse, glossary, formula operators, concept topics) |
| T05 SIM01-SIM11 | implemented+tested | test_v150_teach_sim.py (94 tests) + GUI run / cancel / replay / invalid / reset |
| T06 synthetic datasets, worked examples | implemented+tested | test_v150_teach_examples.py (174 tests: byte-pinned data, app route = native R for 73 examples) |
| T07 exercises | implemented+tested | test_T07_* (every lesson, every answer / wrong option / invalid input), GUI click test |
| T08 reporting APA 7 / clinical / general | implemented+tested | test_T08_* (same numbers in all styles, stored cells, one-sided, failed result, APA p) |
| T09 versioned content, export, privacy | implemented+tested | manifest / tamper tests, rev1 hash, Markdown export without rows, copy = export bytes |
| SIM01-SIM11 references | implemented+tested | V15-PF14 sim_reference.R / .json pinned before implementation |
| V15-PF14 | implemented+tested | tests/fixtures/v150/V15-PF14 (sim refs, 12 CSVs, examples_reference.R, expected JSON) |
| MI lessons (MI01-MI15, MI-R01..R22) | conditional (lesson written) | status "conditional"; availability depends on mi / pool routes |
| Educational code content | dependency | edu_code is the API stub in this branch (NOT_AVAILABLE rendered with reason); rcode workstream implements it |

## 3. Tests (exact commands, this branch, developer machine)

    cmd.exe /c 'E:\sx_v150_work\t_teach.bat s tests\test_v150_teach_sim.py'        -> 94 passed
    cmd.exe /c 'E:\sx_v150_work\t_teach.bat e tests\test_v150_teach_examples.py'   -> 174 passed
    cmd.exe /c 'E:\sx_v150_work\t_teach.bat l tests\test_v150_teach_library.py'    -> see final report (all passed)
    cmd.exe /c 'E:\sx_v150_work\t_teach.bat g tests\test_v150_teach_gui.py'        -> 30 passed

Key node ids: `test_v150_teach_library.py::test_T02_every_production_route_has_a_lesson`,
`::test_T02_unmapped_route_fails_coverage` (adverse), `::test_T09_tampered_or_unlisted_file_is_refused` (adverse),
`::test_T09_validator_rejects_defective_lessons[...]` (adverse), `::test_T03_V15_PF14_numeric_examples_and_exercises_match_native_R`
(all ~190 lesson / exercise R checks in one native R session, rel 1e-9),
`test_v150_teach_examples.py::test_T06_V15_PF14_worked_example_matches_native_R[ex.*]`,
`::test_T06_V15_PF14_power_example_matches_native_R[ex.P*]`, `test_v150_teach_sim.py::test_T05_SIM*`,
`test_v150_teach_gui.py::test_T01_learn_about_this_binds_exact_result_back_and_stale`,
`::test_T06_sandbox_never_mutates_user_project`, `::test_R06_code_tab_copy_save_no_run_button`.
Regression runs of inherited files: see the final report (groups listed there).

## 4. Independent references and tolerances

- Simulations: native R (`power.t.test` strict, TOST power by 1-D integration, analytic moments, design effect,
  FWER) pinned in `sim_reference.json`; native R `lm` / `vcov` refits of single simulated samples; `p.adjust` for
  Holm / BH; `mice::pool.scalar` for Rubin pooling; analytic CC bias by quadrature. MC acceptance: exact binomial
  two-sided 1e-4 region, 4.5 MC SE for means (README of the fixture); seeds fixed in the tests.
- Worked examples: `examples_reference.R` uses base R / car / sandwich / MASS / nnet / lmerTest / lme4 / geepack /
  survey directly (not the app worker). Tolerance rel 1e-7 (closed-form / replayed computations); documented
  exceptions: `ex.C42` multinom rel 1e-5 (app's nnet reltol 1e-8 vs reference 1e-12), `ex.C49` glmer rel 1e-5
  (optimiser precision). Two independent implementations agree for C41 (`MASS::polr` vs app `ordinal::clm`, 1e-7),
  C17 (residual method vs ppcor), C26 (closed-form Q), C36 (hand Dunn), C38 / C39 (hand Welch TOST / NI).
- Lesson numbers: each `numeric_example.r_check` and numeric exercise reproduces its stored values in native R.

## 5. Findings for the integrator / other workstreams

1. **Packaging (integrator-owned, not changed here)**: the JSON content must ship. Needed: `pyproject.toml`
   `[tool.setuptools.package-data] statexplore = ["r/*.R", "teaching_library/data/*.json",
   "teaching_library/data/*/*.json"]` and in `packaging/statexplore.spec` `datas += [(str(root / "src" /
   "statexplore" / "teaching_library" / "data"), "statexplore/teaching_library/data")]`. Without it the frozen page
   shows "The teaching library could not be loaded" (fail closed). Proposed kit check: frozen exe loads
   `teaching_library.load()` and the manifest digests match.
2. **edu_code method ids**: lessons pass `code.method_id` = the production key for registry methods (e.g.
   `t_welch`) and the coverage-matrix id otherwise (`C48`, `C53`, `P03`, `MI08`, ...), which the merged rcode API
   (dev/v150 718052a, templates keyed by matrix id, routes by production key) accepts. `power.EQ` (`power:equiv_two`)
   and `crosscutting.VAL` (`validation:kfold`) have no rcode template: the Code tab shows NOT_AVAILABLE with its
   reason. Recheck after merge that each lesson's template resolves (suggested kit check).
3. **MI result kinds**: `render.routes_for_result` assumes kinds starting `mi_` / `pooled`; reconcile with the mi /
   pool workstreams so MI results map to the specific MI lessons (currently MI09).
4. **Sidebar**: new section "Teaching Studio 2.0" (18 sections; `tests/test_gui.py` count updated 17 -> 18). Kit /
   ATA seams address pages by name; check any by-index use.
5. **Authoring findings recorded as lesson notes (reviewer)**: rev1 corrections now in `overlay_rev1.json`; the
   alleged Johnson-Neyman defect reported by an author was analysed and is NOT a defect (a negative discriminant
   implies A < 0 because the slope estimate crosses zero at m = -b_x / b_int); the X05 lesson text was corrected
   accordingly. Other code observations (not fixed, outside teaching scope): `viz/predict.py` docstring says "No
   prediction intervals" though an opt-in PI exists; unreachable `bar` branch in `eda.py` ~402; `screening.py`
   comment names a non-existent `SURVEY_CONFIG`; p-value display formats differ across inherited surfaces (prec
   workstream).
6. **Citations to spot-check** (authors flagged uncertainty): Fisher 1921 / 1924 page ranges, Yates 1934, Kerby 2014,
   Dixon & Mood 1946, lecoutre_1991, delacre_2017 / kramer_1956 DOIs, Johnson & Neyman 1936, Morris et al. 2014/15,
   Little 1988 covariance-equality remark, Reiter 2007 D1 small-sample df (mitml not installed: D1 / model-based D2
   are taught as requiring an independently verified implementation).
7. **mice facts relied on** (checked in pinned mice 3.20.0): `mice::mcar()` is the Jamshidian-Jalal test, not
   Little's; no package in the pinned library implements Little's test; `polr` imputation silently falls back to
   `multinom` unless `polr.to.loggedEvents = TRUE`; `mnar.norm` / `mnar.logreg` present; `2l.pmm` and `smc` absent.

## 6. Files touched outside the teaching modules (merge risk)

`gui/state.py` (+ `show_lesson` signal), `gui/main_window.py` (section, page, two slots), `gui/pages/
{analysis_builder, eda, survey, research_design, mixed, discovery, screening, validation, studio, comparison,
teaching, assistant}.py` (one Learn button / helper each; no behaviour change of existing actions),
`gui/widgets/validation_panel.py` (Learn button), `tests/test_gui.py` (section count). No change to worker.R,
packages.lock.json, numfmt.py, edu_code.py, registry, typed results, builders or inherited table shapes.

## 7. Matrix 06

Filled copy: `docs/v1.5.0/WS_TEACH_06_coverage.csv` (actual route ids, lesson ids, test ids, evidence, disposition)
for all 97 rows; status `PASS_DEV` = developer-run on this branch, not candidate-bound.

## 8. Regression runs on this branch (developer machine, 2026-12-12)

| Files | Result |
|---|---|
| test_v150_teach_sim.py | 94 passed |
| test_v150_teach_examples.py | 174 passed |
| test_v150_teach_library.py + test_v150_teach_gui.py + test_acceptance_workflow.py + test_gui.py | 871 passed |
| test_pb_teach, test_a6_tch, test_a7_teach, test_a5_teach | 669 passed |
| test_gui_v11, test_v12_gui, test_w1_09_interface | 27 passed |
| test_a6_gui (geometry at 6 screen sizes) | 22 passed (after making the Studio tabs / sidebar scrollable; it first failed: the new page raised the window minimum height to 861 px) |
| test_f140_iso_gui, test_b2_iso_coding, test_b2_iso_audit, test_pb_iso, test_b3_iso | 78 passed |
| test_a7_studio, test_f140_studio, test_a4_screening, test_a5_screen | 116 passed |
| test_v132_gui, test_v133_gui, test_v134_gui, test_v136_gui | 25 passed, 1 skipped (pre-existing skip) |
| test_w1_02_gui, test_w1_03_gui, test_w1_07_design, test_b2_iso_validation, test_pb_val | 71 passed |
| test_a7_acceptance, test_f140_audit | passed (in the acceptance group, 13 passed) |

Inherited tests changed: `tests/test_gui.py` and `tests/test_acceptance_workflow.py` section count 17 -> 18 (new
"Teaching Studio 2.0" section). Not run here (whole suite / kit / ATA pilot): integrator.
