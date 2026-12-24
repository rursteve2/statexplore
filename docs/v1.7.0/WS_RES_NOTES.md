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

## Review round 1 (review170/E/REVIEW_E.md, HOLD on 6dac57e3)
Red on 6dac57e3 (pre-fix source, same tests): `ev\res\review1_red_on_6dac57e3.log` — 8 failed. Green after:
`ev\res\review1_green.log` — all res tests + R05, **155 passed**. Reviewer probes rerun on this tree (copies retargeted
to E:\sx7_res, outputs in `ev\res\rv1_probes\`): bundle privacy hits 0 for all four exports (was 4 each); fit sentences
name every variant; stale export refused; E02 / E03 unchanged (200k fit, 10 fits no growth, cancel 0.46 s, no R
descendants). The probe's REPLAY / HAZARD lines replay the RAW `result.script` from a shared session: that is the
inherited infra design (P3-2, reported to infra); the in-app view and every exported copy are now guarded (below).

| Finding | Fix | Tests (tests/test_v170_res_review1.py unless named) |
|---|---|---|
| P1-1 exported script with absolute session path, no data check | `export_publication` writes `R/complete.R` and `R/visualization.R` through `exporters.portable_text` (relative `analysis_data.csv`, analysis columns only) with a data SHA-256 check that stops on mismatch; the data view is proven first (`historical.resolve`), otherwise no runnable copy and the reason in NOT_AVAILABLE.txt; `R/README.txt` gives the expected SHA-256. In-app exact view (`rviews.with_data_check`): the recorded input SHA-256 check inserted after the data-file line (replay unchanged). Narrative "Replay:" sentence now states it holds only on the analysed data file (SHA-256) and that copies stop otherwise. `sem/engine.py` NOT changed (the check needs the input SHA-256, known only after the session wrote the data; the view layer has it from the provenance). | test_RV1_P1_publication_bundle_has_no_host_paths_and_replays_only_on_its_data (absolute-path scan of every text file, fresh-R bit-identical replay, one changed value → stop); test_RV1_P1_in_app_exact_view_stops_on_other_session_data; updated test_v170_res_results::…publication_export_writes…, test_v170_res_rviews::…five_views_present… |
| P2-1 second-order loadings drawn through other ellipses | higher-order factors on their own row above, centred over their factors (`_levels`); first-order disturbances beside the ellipse, away from the incoming loading; blocked loadings fall back to arcs | test_RV1_P2_second_order_factor_on_its_own_row_and_no_loading_crosses_a_node; visual ev\res\rv1_second_order_*.png |
| P2-2 disturbance covariance called factor correlation | `section()` checks "both endogenous" first: "Disturbance covariances" (latent) / "Residual covariances"; narrative: "The disturbances (residuals) of X and Y correlated r = … : the association left after their predictors" | test_RV1_P2_disturbance_covariance_is_labelled_as_such |
| P2-3 robust fit sentence mixes variants | `fit_sentence`: scaled χ² with lavaan's test name + standard χ²; each index labelled robust / scaled / "standard, not robust"; reads group B's `fit_full` block (`measures`: `cfi.robust`, `rmsea.robust`, `rmsea.ci.lower.robust`, …, branch v170/cfa fit_blocks.py) when present, else `fit_basic` | test_RV1_P2_robust_fit_sentence_names_every_variant (MLR, WLSMV, fake fit_full) |
| P3-1 stale label caller-dependent | `rviews.views` prefixes every available view with "# PREVIOUS RESULT …" (or "Currentness not checked" without a project) — "Save R code" writes that text; `report.stale_banner` in `narrative()` and `explanation(result, level, project)`; `sem_diagram.render_result(result, project, fmt)` decides currentness itself (GUI should use it) | test_RV1_P3_stale_labels_inside_views_explanation_narrative_and_diagram |
| P3-2 in-app complete view replays on other data | see P1-1 (data check); the raw recorded `result.script` itself is infra's (reported) | test_RV1_P1_in_app_exact_view_stops_on_other_session_data |
| P3-3 worked example not labelled synthetic | diagram caption + footer, results_table.csv (comment line) / .html, manifest (`synthetic_example`, `notice`) | test_RV1_P3_worked_example_outputs_are_labelled_synthetic |
| P3-4 footer cut off | header / footer wrapped to the figure width, heights computed from the wrapped lines; legend wraps before an item that would not fit (and was drawn with a shifted margin: fixed) | test_RV1_P3_no_diagram_text_outside_the_figure (every text inside the figure, nothing over the footer; narrow paths figure incl.) |
| P4 | exogenous observed variance drawn ("var …"); fixed values "1.00 (fixed)"; legend "fixed parameter (incl. fixed exogenous variances)"; "Cases used" one "Sample flow" line; SEM01 inputs wording (two indicators identified through a factor correlation or constraints; manifest regenerated, problems: 0). Not changed: lavaan version printed as R reports it (0.7.4 = lock 0.7-4). | covered by the tests above / test_v170_res_results |

Remaining: the GUI (group A) must call `render_result`, `narrative(result, project)`, `explanation(result, level,
project)` and `result_views(…, project)` with the project. Infra: the recorded `result.script` reads the shared session
`data.csv` with no check (P3-2) — guarded in every SEM view / export here, not in the script itself.
