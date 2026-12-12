# Workstream `rcode` — practical educational R code (R01–R06, V15-PF15)

Branch `v15/rcode` (from `dev/v150` 0c911c2). Contract: handoff 05 (all of it), matrix 06 column
`educational_code_template_and_analysis`, requirements R01–R06 (07), fixture V15-PF15 (09).

## 1. Design

### API (`src/statexplore/export/edu_code.py`, signatures of the committed contract kept)
- `EduCode` (unchanged fields) now enforces its invariants: NOT_AVAILABLE carries no code; an available status carries
  code; EQUIVALENT_ESTIMAND_DIFFERENT_METHOD must disclose `differences`. Added helpers `available`,
  `packages_text()` (the "copy required packages" text: install line as TEXT + tested versions) and
  `explanation_text()` (status, differences, data precondition, omitted outputs, brief line explanations).
- `template_for_method(method_id)` accepts coverage-matrix ids (C01…C56, P01…P12, MI01…MI15, X01/X03/X04/X11) and
  production keys (`"lm"` → the route's template). Status ILLUSTRATIVE_TEMPLATE.
- `for_result(record, *, design=None)` (keyword added with a default): stored result → its route; a Research Design
  report (`design=` or a dict with `spec` + `r_code`) → the design route; a stored pooled-MI result carrying an
  `mi_edu` plan record → the MI route (see §5). Every generated script passes the static scan before it is returned
  (fail closed: offending code is never shown; NOT_AVAILABLE with the problems).

### Generator architecture (`src/statexplore/export/edu_code_routes/`)
| module | role |
|---|---|
| `__init__.py` | `Route` table (route key → method ids, status, generator, template, reason, supported configurations) and `route_key(result)` (builder key, `mixed.<engine>`, `survey.<kind>`, `eda.<kind>`, `design.<d>`, `other.<kind>`) |
| `record.py` | reads the IMMUTABLE record only: `result.inputs` (roles, options, filters, treatments), the provenance snapshot (names, storage, measures) and the recorded script's data-preparation section (factor codes / labels / relevel = the levels R actually used; derived-variable descriptions). The script SHA-256 is verified first: a tampered record is refused. Current GUI controls / project metadata / free text are never read. |
| `rsafe.py` | safe names: syntactic → bare; printable ASCII without `` ` `` / `\` → backticks (`` `log(x)` ``, `` `grp:a` `` are NAMES); anything else (Unicode, backtick, backslash, quotes+backtick, newline, control chars) → an explicit alias column renamed from the exact original name written as an escaped string literal. `comment_text` cannot end a comment (newlines / line separators / control chars escaped). |
| `writer.py` | `Script` (setup with package check + text-only install line + tested versions, sections, explanations) and `data_block` (the explicit data precondition, see below); `TESTED` versions (checked against `r/packages.lock.json` / DESCRIPTION by a test) |
| `basic.py` | t-tests, correlations, proportions, rank tests, bootstrap, equivalence / noninferiority |
| `models.py` | ANOVA family, ANCOVA, RM / mixed ANOVA, OLS / robust / hierarchical, logistic, ordinal, Likert sensitivity, multinomial, GLMs, mediation, alpha, r×c and 2×2 tables |
| `mixed.py` | lme4 / nlme / mmrm / glmer / clmm / geepack |
| `survey.py` | svydesign / svrepdesign + `subset()` domain; mean, proportion, crosstab, linear, logistic, rank |
| `design.py` | Research Design P01–P12 with `power.t.test(strict = TRUE)`, `power.anova.test` or the declared base-R power formula and the explicit rounding rule (first whole n reaching the target), attrition and cluster design effect |
| `eda.py` | describe / frequencies / crosstab; NOT_AVAILABLE routes with reasons for results that are not one model |
| `mi.py` | MI analysis-specific code from a plan record (mice plan → `with()` → `pool()`) |
| `templates.py` | 82 general templates with simulated, labelled example data (each runs as is) |
| `static.py` | static safety scan |

### Data precondition (every analysis route)
`your_data` is read from `analysis_data.csv` (relative path; `file.exists` check with a clear message), with the
exact column names (`check.names = FALSE`), explicit `colClasses`, alias renames when needed, every categorical
variable re-created with the recorded level order (`factor(levels = …)`, reference first), ordinal positions where
the app ranks categories, the recorded missing-data policy (`droplevels(na.omit(...))` on the analysis variables, or
pairwise / available-case / design-domain as recorded) and `stopifnot(nrow(...) == n_used)` (participants for RM).
The header comment states the recorded view: source file, filters, derived variables, holdout, treatments.

### Prepared data export (`src/statexplore/export/edu_data.py`, reuses `export/bundle.py`)
New staged folder per export: `analysis.R` (bytes identical to the shown code), `input_manifest.json` (route, status,
data file, rows, columns with types / levels, recorded view, packages, consent, SHA-256) and — only with explicit
consent (`include_data` must be a bool) — `analysis_data.csv` (+ `row_in_view` row identity column). Rows come from
the RECORDED view: content identity must match (`discovery.history.rebuild` of the snapshot), treatments re-applied,
and the rebuilt worker input must reproduce the recorded input SHA-256; otherwise `PreparedDataError` (old project,
wrong project). Large export (`MAX_CELLS`), cancellation (`cancelled` callable) and consent refusals leave no folder.

### GUI (`src/statexplore/gui/edu_code_panel.py`; 7 lines in `gui/pages/eda.py`, 1 in `gui/pages/research_design.py`)
`CodeDialog` (every result's code window) gets three tabs: **Your analysis in R** (default), **General template**,
**Full reproducibility code** (the existing combo of the five views and its buttons, moved unchanged into this tab).
Each educational tab shows status / differences / data precondition / omitted outputs ABOVE the code and offers
Copy code, Save .R… (writes exactly the visible bytes), Copy required packages, Explanation; the analysis tab adds
Export code + data… (consent question, default = code only). No Run button, no R Console route. Every action
re-checks the window's project context (the existing `CodeDialog._withdrawn`, B3-ISO-01) and refuses after a switch.
The teach workstream's "Learn" link can be added to the same dialog without touching this panel.

## 2. Routes, statuses and tests

Test ids: `R` = `tests/test_v150_rcode_routes.py::test_R04_V15_PF15_route_agrees_in_fresh_R[<case>]`,
`D` = `…::test_R04_V15_PF15_design_route_minimal_n_and_power[...]`, `T` = template run
`tests/test_v150_rcode_static.py::test_R05_V15_PF15_template_runs_in_fresh_R[<id>]`.

| route id | method ids | status | verification (case) |
|---|---|---|---|
| edu.t_one_sample | C01 | EXACT | R[V15-PF15-C01] |
| edu.t_independent / edu.t_welch | C02 / C03 | EXACT | R[V15-PF15-t_independent], R[V15-PF15-t_welch] |
| edu.t_paired | C04 | EXACT | R[V15-PF15-C04] |
| edu.anova_oneway | C05, C10 | EXACT | R[V15-PF15-C05] |
| edu.anova_welch | C06 | EXACT | R[V15-PF15-C06] |
| edu.anova_factorial | C07, C10 | EXACT (Type I, II, III) | R[V15-PF15-C07], R[V15-PF15-C07b] |
| edu.ancova | C08 | EXACT (equal and proportional EMM weights) | R[V15-PF15-C08], R[V15-PF15-C08b] |
| edu.anova_rm / edu.anova_mixed | C09 | EXACT (rel 1e-7; app uses centred refits) | R[V15-PF15-C09], R[V15-PF15-C09b] |
| edu.lm | C11 | EXACT | R[V15-PF15-C11], R[V15-PF15-C11b] (two-way + poly) |
| edu.lm_hierarchical | C12 | EXACT | R[V15-PF15-C12] |
| edu.lm_robust | C13 | EXACT (sandwich::vcovHC + residual-df t) | R[V15-PF15-C13] |
| edu.boot_mean / boot_paired / boot_two_group | C14 | EXACT (same RNG stream, type-7 percentile) | R[V15-PF15-boot_*] |
| edu.cor_pair | C15, C16, C18 | EXACT | R[cor-pearson / -spearman / -kendall / -ord] |
| edu.cor_partial | C17 | EXACT | R[V15-PF15-C17] |
| edu.cor_matrix | C15/16/18 | EXACT | R[V15-PF15-cor_matrix] |
| edu.prop_one / edu.binom_exact / edu.prop_two | C19 / C21 / C20 | EXACT | R[C19], R[C21], R[C20] |
| edu.gof_chisq | C22 | EXACT | R[C22] |
| edu.assoc_table | C23, C24 | EXACT | R[C23], R[C24] |
| edu.mcnemar / edu.cochran_q | C25 / C26 | EXACT | R[C25], R[C26] |
| edu.assoc_2x2 | C27 | EXACT (Haldane option: DIFFERENT_METHOD, disclosed) | R[C27] |
| edu.sign_one_sample / sign_paired | C28 / C29 | EXACT (ordinal one-sample: NOT_AVAILABLE) | R[C28], R[C29] |
| edu.wilcoxon_one_sample / _paired | C30 / C31 | EXACT (forced exact with ties: DIFFERENT_METHOD) | R[C30], R[C31] |
| edu.mann_whitney | C32 | EXACT (forced exact with ties: DIFFERENT_METHOD) | R[C32] |
| edu.kruskal_wallis / edu.dunn | C33 / C36 | EXACT | R[C33], R[C36] |
| edu.friedman / edu.ks_two_sample | C34 / C35 | EXACT | R[C34], R[C35] |
| edu.pairwise_wilcoxon | C37 | EXACT (auto / asymptotic; forced exact: NOT_AVAILABLE) | R[C37] |
| edu.equivalence_tost / edu.noninferiority | C38 / C39 | EXACT | R[C38], R[C39] |
| edu.logistic | C40 | EXACT (profile CI) | R[C40] |
| edu.ordinal_reg / edu.likert_sensitivity | C41 | EXACT (rel 1e-6) | R[C41], R[C41b] |
| edu.multinom_reg | C42 | EXACT (rel 1e-5; nnet with reltol 1e-14 + convergence check vs the app's NR-polished MLE) | R[C42] |
| edu.glm_poisson / glm_nb2 / glm_quasipoisson / glm_gamma | C43–C46 | EXACT (offset once; Pearson dispersion) | R[C43]…R[C46] |
| edu.mediation | C47 | EXACT (same bootstrap stream) | R[C47], R[C47b] (with covariate) |
| edu.alpha | C52 | EXACT | R[C52] |
| edu.mixed.lme4 | C48 | EXACT (rel 1e-6) | R[C48] |
| edu.mixed.nlme | C48 | EXACT (AR(1) / CAR(1); uncorrelated slope or nested cluster: NOT_AVAILABLE) | R[C48b] |
| edu.mixed.mmrm | C48 | EXACT (unstructured, categorical time) | R[V15-PF15-C48c] |
| edu.mixed.glmer | C49 | EXACT (rel 1e-5) | R[C49] |
| edu.mixed.clmm | C49 | EXACT (rel 1e-5) | R[V15-PF15-C49b] |
| edu.mixed.geepack | C50 | EXACT | R[C50] |
| edu.mixed.mblogit | C49 | NOT_AVAILABLE (owner review) | static coverage test |
| edu.survey.mean / proportion | C53 | EXACT | R[C53], R[C53b] |
| edu.survey.linear / logistic | C54 | EXACT (Taylor and JK1 replicate) | R[C54], R[C54b], R[C54r] |
| edu.survey.crosstab | C55 | EXACT | R[C55] |
| edu.survey.rank | C56 | EXACT | R[C56] |
| edu.eda.describe / frequencies / crosstab | C51 | EXACT | R[C51], R[C51b], R[C51c] |
| edu.design.* | P01–P12 | EXACT (min n, power at n; attrition / cluster lines) | D[11 configurations] |
| edu.mi.lm (plan route) | MI03–MI09 | EXACT pooling (Rubin vs manual) | `test_R04_MI_plan_code_fits_per_imputation_and_pools_by_rubin` |
| template.* (82) | all C, P, MI, X04 | ILLUSTRATIVE_TEMPLATE | T[<id>] |
| other.* / eda.eda_plot / mixed comparison | X02, X05, X06, X08, X09, X11 | NOT_AVAILABLE with reason | static coverage test |

## 3. Verification harness (developer tests; not shipped)
`tests/v150_rcode_harness.py` + pinned `tests/fixtures/v150/V15-PF15/` (README = data dictionary, oracles and
tolerance rule; `cases.json` = route manifest: endpoint, inputs, compared outputs, tolerance) committed BEFORE the
implementation (e8165d3, then 69ccd60). Each case: synthetic seeded data with Unicode / non-syntactic names → the
production analysis in the app worker → `for_result` → `edu_data.export(include_data=True)` (the GUI function) →
fresh `Rscript --vanilla` in the export folder (only the pinned library on `.libPaths()`, not the worker) → probes →
comparison with the typed result tables.

## 4. Adverse controls (`tests/test_v150_rcode_adverse.py`, `tests/test_v150_rcode_gui.py`)
malicious names (`x"); system("calc"); #`, ``g`r\p``) stay data; `log(x)` is a variable; missing input file →
clear stop; relabelled category → `stopifnot` failure (no silent sample change); offset once; changed project filter
→ export still the recorded view; wrong project / old project (no provenance) → PreparedDataError; no consent → no
data file (code-only bundle); non-bool consent refused; large export and cancellation leave no folder; ordinal
one-sample rank route, tampered record, failed result → NOT_AVAILABLE with reasons; missing package → stop with
install instructions (no fallback). GUI: real button clicks (copy, save = visible bytes, packages, explanation,
export default code-only, consented export runs in fresh R), no Run / Console button, actions refused after a real
`AppState.set_project` switch.

## 5. MI binding status
General MI templates MI01–MI15 (mice plan → `with()` → `pool()`, delta-adjusted MNAR, passive variables, joint D1
written out, long-format export, pooled prediction via `pool.scalar`) run in fresh R. The analysis-specific generator
`edu_code_routes.mi.for_plan(plan, analysis, columns)` implements the handoff-03 plan fields (methods incl. passive
`~` formulas, predictorMatrix, where/structural mask, visitSequence, donors, m, maxit, seed, levels/ordered) and is
verified for pooling (Rubin vs manual). REMAINING at integration: `plan_from_record()` reads `values["mi_edu"] =
{"plan", "analysis", "columns"}`; the `mi` / `pool` workstreams' record layout was not available on this branch, so
the adapter from their stored plan / pooled result to that dict (and analysis models beyond lm / logistic / Poisson)
must be bound when their API lands; then add a PF15 case per MI route (MI-R01…R05) comparing with their pooled typed
result.

## 6. Open items / owner review
- NOT_AVAILABLE (material inability, owner review): `mixed.mblogit` (PQL multinomial mixed model), nlme with
  uncorrelated slope or nested cluster, mixed models with locally numbered IDs (`id_policy = local`), forced-exact
  pairwise Wilcoxon, ordinal one-sample sign / signed-rank (category-position reference), categorical-coded survey
  weight / FPC columns, `eda.eda_plot`, Screening / AMD validation / comparisons (multi-fit pipelines; the selected
  models have their own routes; exact search remains in Full reproducibility code).
- Generators without a PF15 numerical case yet: survey rank with an ordinal outcome, AMD-transferred formulas
  (`rhs` / `complete_on`), lme4 with a nested cluster, Kenward-Roger inference, GEE AR(1), logistic with interactions —
  code paths exist; cases to add (coverage gap, not a claim).
- AMD: an AMD-transferred model opens as its production analysis (lm / logistic / GLM / mixed); its educational code
  shows the selected model (`rhs` rewritten alias-by-alias, shared-sample `complete_on` honoured) with the note that
  search and selection are not reproduced here.

## 7. Files touched outside `export/edu_code*`
`gui/pages/eda.py` (CodeDialog: `design=` kwarg + `install()` call at the end of `__init__`),
`gui/pages/research_design.py` (passes `design=self.last`), new `gui/edu_code_panel.py`, new `export/edu_data.py`.
Merge risk: the teach workstream adds a "Learn" link in the same dialog — `install()` only re-parents the widgets
after the header label; a link added to the header row or below the tabs does not conflict.

## 8. Proposed kit / ATA checks
None of the accepted ATA output shapes change (no inherited table touched). Proposed kit checks: (1) every
production key resolves to a route (`test_R01_every_production_builder_key_has_a_route_with_a_status`); (2) the
PF15 fresh-R suite; (3) CodeDialog default tab = "Your analysis in R" and no execution control.

## 9. Test runs (this branch, Windows venv, R 4.6.2, pinned library)
- New tests: `E:\sx_v150_work\t_rcode.bat fin1 tests\test_v150_rcode_routes.py tests\test_v150_rcode_adverse.py
  tests\test_v150_rcode_gui.py tests\test_v150_rcode_static.py` → **213 passed, 0 failed, 0 skipped** (190 s):
  73 PF15 route cases + 11 design configurations + MI pooling (routes), 9 adverse, 5 GUI, 114 static / template
  (82 templates run in fresh R).
- Existing tests of the modules touched (CodeDialog, Research Design, code views, isolation, kit):
  `test_w1_08_code_views, test_w1_08_missing, test_v134_gui, test_v136_gui` 31 passed;
  `test_b3_iso, test_pb_iso, test_alpha3_audit1, test_alpha3_audit9` 95 passed;
  `test_w1_07_design, test_pb_teach, test_b3_kit` 112 passed; `test_a7_teach, test_w1_09_interface` 414 passed.
  Full suite not run (shared machine rule); the integrator's full run should include these files.

## 10. Requirement status
| id | status | evidence |
|---|---|---|
| R01 three modes, other views retained | implemented+tested | test_v150_rcode_gui::test_R01_three_modes…, static coverage tests |
| R02 runnable workflow from the recorded spec | implemented+tested (MI record binding: known open, §5) | PF15 route cases, adverse changed coding / filter / project |
| R03 brief explanations | implemented+tested | test_R03_templates_and_routes_explain_major_lines_briefly; Explanation button |
| R04 numerical equivalence / disclosure | implemented+tested for 73 PF15 cases + 11 designs; DIFFERENT_METHOD routes disclose differences (EduCode invariant) | test_R04_* |
| R05 standard packages, safe code | implemented+tested | static scanner, safe-name and injection tests, missing-package test, tested-version check |
| R06 copy / export only | implemented+tested | GUI tests (no Run / Console control, visible == saved bytes, consent default code-only, switch refusal) |
| V15-PF15 | implemented+tested (coverage gaps listed in §6) | tests/fixtures/v150/V15-PF15 + harness |
