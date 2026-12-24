# Workstream res (group E: results and integration) — notes

Branch `v170/res` from dev/v170 9d976a9d; worktree E:\sx7_res. Spec: 02 section E (and A's "five existing R views").
Tracker rows E01–E03. Everything reads the result contract `sx-sem-result/1` only (SEM_API §6); no contract field
was changed or added (schema stays `/1`).

## Done
1. **Publication path diagrams** `src/statexplore/viz/sem_diagram.py`: unstandardized (est (SE), "fixed" for fixed
   parameters, dashed) and standardized (std.all) diagrams per group; ellipses = factors, rectangles = observed,
   explicit residual / disturbance circles with their variance, double-headed arcs for covariances (residual
   covariances between residual circles), factor variances inside exogenous ellipses, legend of every mark and a
   footer stating the scale. Deterministic layout: CFA = factor row over indicator rows over residuals; SEM / path =
   structural columns by depth left to right (first-column indicators left, last-column right, middle below); a
   regression that would cross a node is drawn as an arc. One matplotlib drawing (no pyplot) exported as SVG (text as
   text), PDF (TrueType embedded) and PNG 200 dpi; bytes deterministic (fixed hash salt, no dates). Stale caption
   "PREVIOUS RESULT, NOT CURRENT (...)" when asked.
2. **Compact table, narrative, generic blocks** `src/statexplore/analysis/sem/report.py`: sectioned compact table
   (raw numbers + publication text), fit sentence (variant named; df = 0 suppresses fit judgments), publication
   narrative (Method + syntax, Cases used incl. case-row SHA-256 vs engine rows, Results with SE / CI / p /
   standardized, Assumptions by estimator / missing rule / treat_continuous, Limitations incl. no-causal statement
   for paths and the synthetic-data notice, Reproducibility: R / lavaan / package versions, model hash, data
   identity, seed, lavaan options, warnings, script SHA-256). Currentness via `state.result_current`;
   `require_current` raises `sem.state.stale`. Unknown blocks render generically (`block_tables`; failed blocks shown
   with their error); `BLOCK_RENDERERS` is the hook for dedicated renderers.
3. **Teaching levels**: lessons `method.SEM01` (CFA) and `method.SEM02` (path / latent SEM) with Beginner,
   Intermediate (default), Advanced (+ the schema's Mathematical) levels, R-checked numeric examples (RMSEA / CFI /
   TLI from lavaan's chi-squares; delta-method SE of a·b), exercises `exr.sem01.choice` / `exr.sem02.choice`
   (data/exercises/groupSEM.json). `unsupported.sem` v2 now covers only what stays deferred (latent moderation, ordinal
   FIML, clustered / weighted / survey SEM, pooled-MI SEM). Teaching routes `sem:cfa|latent|path|multigroup|ordered|
   defined` (extensions/ws_sem_res.py TEACHING_ROUTES; `teaching_library/render.routes_for_result` branch for kind
   "sem"). `report.explanation(result, level)` = lesson text at that level + "Your result" numbers.
   `tools/teach_library_manifest.py`: **212 files; 170 lessons; problems: 0**.
4. **Worked example** (SYNTHETIC psychiatric nursing attitudes): `teaching_library/datasets_sem.py`
   (`ds.sem_nursing_attitudes`, seed 170501, 450 simulated nurses, 12 invented 5-point items, 3 factors, one structural
   equation; own registry `SEM_DATASETS`, CSV byte-pinned at `tests/fixtures/v170/res/`) and
   `teaching_library/examples_sem.py` (CFA and SEM models, steps, interpretation). Every text says the items are
   invented and do not form a validated clinical measure; the narrative / explanations of a fit on these data repeat it.
5. **Five R views** `src/statexplore/analysis/sem/rviews.py` (hooked in `export/code_views.result_views` for kind
   "sem"): complete = recorded script; educational = new route `edu.sem` (`export/sem_edu.py`, EXACT_EQUIVALENT,
   registered via EDU_CODE_ROUTES in extensions/ws_sem_res.py; same model emit + same `engine.lavaan_args`);
   visualization = exact script + base-R drawing of both diagrams from `sx_fit` of the same run (same layout
   coordinates); sensitivity = exact scripts of other fitted SEM results on the same data (compare copies), else the
   reason; design = reason. Refused / failed fits: reasons only.
6. **Publication export** `src/statexplore/export/sem_export.py` (`export_publication`): staged bundle (diagrams ×
   groups × svg/pdf/png, results_table.csv/html, block CSVs, narrative.md, three explanation files, R views,
   NOT_AVAILABLE.txt, manifest with SHA-256 of every file, model hash, data identity, case-row digest, engine
   versions, seed, warnings). Stale / failed results refused before anything is written. No raw records.
7. **Projects / stress** tests (E02, E03), see table.

## Successor edit to an inherited test (allowed type)
- `tests/test_v150_rcode_static.py::test_R05_tested_package_versions_match_the_pinned_library`: also reads
  `r/packages_v170_additions.lock.json` (as v1.6.0 did for GLMMadaptive), because `writer.TESTED` gained
  `lavaan 0.7-4`. Every earlier package is checked exactly as before.

## Shared files touched (small, delimited, additive)
`export/code_views.py` (SEM branch), `export/edu_code_routes/writer.py` (TESTED lavaan), `teaching_library/render.py`
(SEM routes branch), `teaching_library/data/manifest.json` (regenerated), `.gitattributes` (`tests/fixtures/v170/res/**
-text`).

## Tracker mapping
| Row | Test ids | Reference | Tolerance | Result |
|---|---|---|---|---|
| E01 diagrams | test_v170_res_results.py::test_RES_E01_cfa_layout…, _sem_layout…, _svg_is_vector…, _renders_are_deterministic…, _multigroup_one_diagram…, _stale_caption… | stored contract values; layout rules; byte equality of repeated renders | exact (2-decimal text of the stored value) | pass |
| E01 table / narrative | …_compact_table…, _narrative_reports…, _zero_df…, _defined_effects_and_unknown_blocks… | stored contract | exact | pass |
| E01 export / stale | …_publication_export_writes…, _stale_or_failed_result_refuses… | SEM_API §8 rule; manifest SHA-256 | exact | pass |
| E01 five R views | test_v170_res_rviews.py (10 incl. params): complete replay [nurse_sem, mg], educational [nurse_sem, paths, mg], visualization, sensitivity, refused, tampered record | stored contract; fresh `Rscript --vanilla` | complete: bit-identical est/SE; educational: rel 1e-8 (est, SE, chisq, df, cfi, rmsea, srmr) | pass — R-replay verified only |
| E01 teaching | test_v170_res_teach.py (4): library validates, dataset pinned / never "validated", worked example structure, three levels | validator; pinned CSV; generator truth (orientation: signs / ordering only) | — | pass |
| E02 | test_v170_res_project.py (7): save/reopen current + exportable, autosave recovery copy, 3 older fixtures + SEM fit + backup, interrupted save atomic, offline replay of exported bundle | stored contract JSON; persistence contract; fresh offline Rscript | bit-identical est/SE | pass |
| E03 | test_v170_res_stress.py (3): 1,000,000 × 6, 20 repeated fits, cancellation mid-request; module check of no R descendants | generator truth (|std − truth| < .01 at N = 1e6); ceilings in module docstring | ceilings | pass |

Measurements (E:\sx_v170_work\ev\res\stress_*.json): 1M rows — CSV write + import 15.9 s, fit 19.4 s, R worker
working set 358 MB; 20 fits — R working set 134.1 → 135.9 MB, Python heap 0.07 → 0.14 MB; cancellation — worker
killed 1 s into an R request, request ended in 0.49 s (`REngineError`), no R process left, previous fit kept, refit OK.

## Tests run (Windows venv, R 4.6.2, logs in E:\sx_v170_work\ev\res\)
- `final_res_tests.log`: all test_v170_res_*.py + test_v150_rcode_static.py — **150 passed**.
- `inherited_teach.log`: test_v150_teach_library, test_v151_teach_content, test_v160_ifix_teach, test_v160_infra_hooks,
  test_v160_integ2_teaching, test_v150_teach_examples — **1477 passed** (incl. native-R check of every numeric example).
- `inherited_infra_docs.log`: test_v170_res_results, test_v170_sem_infra, test_w1_08_code_views,
  test_v160_integ2_rrepro, test_v150_rcode_routes, test_v150_docs, test_v151_docs, test_f140_iso — **245 passed, 7
  skipped** (historical-build-bound skips).
- `inherited_gui_teach.log`: test_v150_teach_gui, test_v150_rcode_gui, test_teaching, test_v151_teach_content,
  test_v160_efa_teach + res teach / rviews — **108 passed**.
- Rendered diagrams checked visually: ev\res\{nurse_cfa,nurse_sem,paths,mg}_{raw,std}.png; worked-example bundle
  ev\res\statexplore_sem_publication_<stamp>\.

## Block names expected from B / C / D (rendered generically until a renderer is registered)
fit_full, modindices, residuals, rsquare, std_solution, admissibility, nested (B); bootstrap, effects (C);
reliability, htmt, invariance, multigroup (D) — `report.EXPECTED_BLOCKS`. Standardized SEs: the diagram / table show
std.all without SE until B's `std_solution` exists; narrative says so.

## Open items
- The worked example is not registered in `teaching_library.examples.EXAMPLES` (that registry needs a registry /
  mixed / survey / power surface with native-R expected values) nor in `datasets.DATASETS` (the v1.6.0 register
  test pins that set); integ may register both with the corresponding successor edits.
- GUI (group A) has to call `report.status` / `require_current` and `export_publication`, show the three levels and
  the five views; no GUI code was written here.
- Observation (not a defect of this workstream): `RWorker.kill()` before a request starts is followed by an automatic
  restart in the next `request()`; the GUI's `cancel_r` relies on `_cancel_requested` for that case. The E03 test
  therefore cancels while an R request is in flight.
- Fit indices in the narrative are lavaan's (`fit_basic`); the information / variant pinning of PLAN.md is B's.

## Owner questions
- None blocking. Confirm the synthetic item wording ("invented statements") and the not-validated notice are wanted
  verbatim in exported narratives.
