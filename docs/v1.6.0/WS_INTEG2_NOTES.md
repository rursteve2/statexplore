# Workstream J — cross-workspace integration and reporting (ws `integ2`) — notes for the integrator

Branch `v16/integ2` from `dev/v160` aa8e211 (all feature workstreams merged). Scope: 02 "User experience and
integration" + "Full scientific reporting", 07 integration paragraph; roster rows T01 (D_scoring lesson) and the
J-owned integration surfaces. Not in scope (concurrent ws `ifix3`): roster / registry / lesson-routing / typed-record
fixes and the a6_gui window-fit fix.

## Per-item status

| Item | Status | One line |
|---|---|---|
| 1 Guided Assistant | DONE | Second, separately versioned rule set `v160-1` (tab "Measurement, planning & multilevel (v1.6.0)") routes to all 10 new families with estimand / assumptions / limitations / alternatives / refused neighbours; Open only SHOWS the workspace after confirmation (D19); inherited c07-2 tree (614 leaves, ATA-202) unchanged; v1.6.0 GLMM supplement for inherited "unsupported" clustered / repeated counts and skewed outcomes. |
| 2 Visualization Studio | DONE (1 kind refused, see open issues) | Every v1.6.0 kind is listed in the Studio result picker and drawn from its VERIFIED typed record with exact ids (result, kind, schema, config_id, test_id); 24 of 25 registry kinds draw every panel through the ggplot2 renderer with mark verification; `agree_ba_repeated` is listed and refused with its typed-record reason (ifix defect). Power curves: stored as a project result on user request. |
| 3 Reports | DONE | "Scientific report (v1.6.0)" block (Method, Estimand, Sample, Missing data, Uncertainty, Estimation and variance convention, Model, Results, Warnings and flags, Interpretation) in Word, PDF / on-screen HTML and the report text (Methods / Results / Interpretation / Limitations / Key facts) for every v1.6.0 kind, X01 report profile; publication tables for EFA / PCA; pooled MI reports state m, methods, pooling rule. Golden-style independent text oracle (X01 oracle) + statistical oracles. |
| 4 Screening / Research Design / AMD entry points | DONE | Research Design -> Simulation Power, Automated Model Discovery -> Structured Model Discovery, Statistical Screening -> Structured Mixed Models (show only; inherited controls / outputs unchanged). |
| 5 Teaching Studio | DONE | Every family reachable at four levels with its simulation (SIM12-SIM17), opened through the real page; new lesson `method.D02` (T01.lessons.D_scoring, append-only, manifest "problems: 0"); "Learn about this…" on every v1.6.0 workspace bound to the exact shown result, no stale lesson after a project change (test). |
| 6 Exact R reproduction | DONE (sample per family) | The full reproduction bundle (Reports, format R, data with consent) of 11 results (reliability x2, agreement x3, factor x2, structured mixed, longitudinal, mediation, moderation) reruns in fresh native Rscript and reproduces every stored table number (rtol 1e-9); the concise "Your analysis in R" is a separate view. |

## 1. Guided Assistant (02 UX; 07 integration; D19)

**Contract pinned.** The inherited rule set c07-2 (`analysis/assistant.py`) is NOT edited: `RULESET_VERSION == "c07-2"`
and 614 leaves are pinned by `tests/test_a4_assistant.py`, `tests/test_a5_screen.py` and ATA-202 (x15 / x16gui read
`page.boxes`, `page.open_buttons`, `page.status_label`, `page.advice`). A new module `analysis/assistant_v160.py`
(rule set `v160-1`) asks only the necessary questions (goal; then items / dimension, measure / raters / incomplete /
replicates, purpose / items, outcome, mediation type, planning target) and returns recommendations whose targets are
registered workspaces (validated against `extensions.pages()` + Missing Data) and registry keys (validated against
`core.registry.capability`). Explanations: estimand, design / sample policy, limitations and feature status from the
capability registry; refused neighbours with their refusal id, reason and alternative (`core.refusals.definitions`);
teaching route per recommendation (each has a lesson). Never reads data, never fits, never preselects (D19): "Open"
asks for confirmation, logs `{ruleset_version: v160-1, answers, rationale, recommended, chosen}` into
`project.settings["assistant_log"]` and emits `open_preconfigured(page, key="")` (the main window only shows the page).
`supplements(answers, advice)` adds, on the inherited tab only, a "Available since v1.6.0" card (Structured Mixed Models,
`mixed_structured`) for inherited leaves whose advice is "unsupported" for clustered / repeated count or skewed
outcomes; the inherited `Advice` object, `open_buttons` and cards are unchanged (supplement buttons are kept apart).
**Implementation.** `analysis/assistant_v160.py`; `gui/pages/assistant_v160.py` (`V160AssistantPanel`, `card`,
`open_target`, `learn`); `gui/pages/assistant.py` (tab widget + `_supplements`; a box layout, not a splitter, in the new
tab so `main_splitter` keeps finding the inherited splitter, EXT-A5-05).
**Tests** `tests/test_v160_integ2_assistant.py` (6): every leaf (>= 25) recommends a registered, explained target whose
route has a lesson and whose refusals resolve; pages cover all 10 families and the 20 family keys; only necessary
questions; unsure dimensionality routes to retention first (no coefficient chosen); supplements never change the
inherited advice (and none for survey / decided leaves); real MainWindow: declined Open opens / records nothing,
confirmed Open shows Reliability with no result added and logs v160-1; "Learn about this method" opens a method.M*
lesson labelled "Recommendation from Guided Assistant"; inherited tab GLMM supplement navigates to Structured Mixed
Models. Inherited: `test_a4_assistant.py`, `test_a5_screen.py`, `test_v150_teach_gui.py` pass.

## 2. Visualization Studio (02 UX "Visualizations consume verified typed results with exact selected IDs")

**Contract pinned.** A v1.6.0 result is drawn only from its verified typed record (`Project.typed_record`: the stored
0.12 record verified by `verify_stored`, or derived and labelled "migrated"); no record -> nothing drawn, reason shown
("Not drawn: … typed record is unavailable (…)"); an edited stored record -> refused ("edited or stale record").
Each payload's `source` carries `result_id`, `result_kind`, `panel`, `typed.{schema, config_id, test_id, how}`;
`verification[0]` states the check. Nothing is refitted; every interval is the stored one and its definition is in
`payload.interval`; displays that are not inferences say so (scree: no retention rule drawn; conditional modes: not a CI
of the variance component; residual plots: evidence, not a test; mediation: association unless identification is
declared). The editable prediction grid keeps the inherited `viz.predict.assess` refusal (reason + capability id
shown in `pred_note`).
**Panels.** reliability: coefficients with their intervals (point layer when no interval exists); agreement: estimate
with interval (kappa, Krippendorff, Fleiss, ICC_vc, CCC, Kendall), SEM / MDC, Fleiss category kappa, the agreement
matrix (rater A category x rater B category counts), plus the workstream's Bland-Altman / ICC forms / pairwise kappa
payloads; factor: eigenvalues (descriptive scree, PCA / EFA / matrix), PATTERN and STRUCTURE loadings as faceted bar
charts (one payload each; PCA: component loadings), plus the workstream's scree + parallel analysis and biplot (explicit
scaling note); mixed / longitudinal / moderation: fixed effects with CIs, conditional modes +/- 1.96 conditional SD per
random-effect column (caterpillar), Pearson residuals vs fitted, stored slope / curve / contrast tables, plus the
workstream's trajectories / curve / within-between payloads; mediation: level-specific indirect associations with
their MC intervals; moderation: conditional effects (simple slopes) at the declared W values; power: the stored curve
with MC intervals.
**Deviation (documented).** Loading HEAT MAPS stay in the Factor Analysis workspace (heat-map table); the Studio payload
vocabulary has no tile geometry, so the Studio draws the same stored coefficients as faceted loading bar charts, one
for pattern and one for structure (adding a geometry would change the renderer / ATA drawing records).
**Power curves (decision).** WS_POWER_NOTES: simulation results are not project results. Clean route chosen: the
Simulation Power page has "Store curve in project" (enabled when a curve exists). `analysis/power_store.py` makes an
untyped project result `sim_power_curve` (no new typed kind / registry key): `values.power_curve = {curve (verbatim),
sha256 (canonical JSON), schema sx-power-curve/1}`, tables "Power curve" and "Decision", status WARNING when a point is
PARTIAL / has excess failures, the design / settings / grid the curve was RUN with in `inputs`, no R script (stated:
engine batch scripts; re-run in the workspace). The Studio verifies the SHA-256 before drawing (an edited curve is
refused); Reports export the tables and the scientific block; "Learn about this" reaches `simpower:curve` lessons.
**Implementation.** `viz/typed_viz.py` (new), `gui/pages/studio.py` (`_results`, `_source_payloads`, `_fill_panels`, note
text), `analysis/power_store.py` (new), `gui/pages/sim_power.py` (store button, `_curve_req`), `teaching_library/render.py`
(`routes_for_result`: `sim_power_curve` -> simpower routes).
**Tests** `tests/test_v160_integ2_studio.py` (28): every v1.6.0 key except agree_ba_repeated listed in the real Studio and
EVERY panel drawn by ggplot2 with `last["problems"] == [[]]`, identities equal the stored record's; numbers equal the
stored TABLES (independent path) and conditional-mode bounds equal mode -/+ `scipy.stats.norm.ppf(.975)` x cond SD; EFA
pattern columns = stored "Pattern loadings"; agreement matrix = stored table, total = n; edited typed record refused;
prediction grid refusal stated; agree_ba_repeated listed and refused with its reason. `tests/test_v160_integ2_power.py`
(2): real page run -> Store -> Studio draws (mark verification) -> save / reopen keeps the same payload id; MC bounds =
statsmodels Wilson interval of the stored counts (fixed mode); edited curve refused (SHA-256); Word has the tables;
lesson link specific. Inherited: `test_a7_studio.py`, `test_f140_studio.py`, `test_a4_viz.py`, `test_a5_viz.py` (86 pass),
`test_v160_power_gui.py` (11 pass).

## 3. Reports (02 "Full scientific reporting"; 07 reports content; X01)

**Contract pinned.** For the v1.6.0 kinds only (inherited kinds' bytes are pinned by the X01 golden and older goldens),
one authority `analysis/report_v160.py` renders, under `numfmt.report_profile()` (X01: never p = 0, never a malformed
bound, digits added until the shown value is on the correct side of the recorded alpha / conventional levels, interval
ends expanded until distinct, level from the record): Method (capability label, route, options as run, software and
packages), Estimand (typed record), Sample (n analysed, excluded, clusters / grouping levels with sizes, raters /
methods, items, matrix type, sample rule), Missing data (rule + sample-flow exclusions; "nothing was imputed"),
Uncertainty (level and interval method per family), Estimation and variance convention (e.g. BA: SD of differences with
denominator n - 1; reliability ratios; ICC mean squares / REML components; mixed: engine, family / link, REML / ML,
convergence, singularity), Model (stored equation, `MB.equation` of the stored structured specification, the mlmed
equations, or the R formula as fitted), Results (family-specific, all numbers from the typed record / stored tables),
Warnings and flags (flags with ids, typed warnings, messages, method limitations), Interpretation (statistical vs
practical significance, no causal claim from the design alone, reliability is not validity, factor rotation / sign
non-uniqueness, power is a design property). Publication tables (EFA): PATTERN coefficients with communality and
uniqueness, STRUCTURE coefficients, factor correlations, each noting matrix type, n and solution; PCA: component
loadings with h2. Surfaces: Word (`write_docx`, block after the tables), PDF / on-screen result view (`build_html`),
report text / Teaching report (`analysis/reporting.render`: Methods, Results, Interpretation, Limitations and Key facts
replaced for the v1.6.0 kinds — the generic table-fact sentences produced "statistic = not available" filler for
these tables). The Reports export passes the project, so the STORED typed record is used. Pooled MI results (inherited
kind `mi_pooled`): Word and HTML now add the existing `teaching_library.render.mi_disclosure` line (m and planned m,
imputation methods, Rubin's rules with the df convention) — additive paragraph, no ATA display pin on it.
**Correction (red / green).** The Analysis Builder route of `mixed_longitudinal` (and `mixed_structured`) stored the
framework's independence check "rows are not independent … use a mixed model (Phase 5)" for a MIXED MODEL (status
WARNING). `analysis/mixed_struct.py` / `long_struct.py` now add their kind to `framework.HANDLES_REPEATED` (as agreement
and mlmed already did). Red: `E:\sx_v160_work\integ2\redgreen\independence_red.txt` (baseline membership: warning
present, status warning); green: `independence_green.txt` (absent, status ok); script `independence_redgreen.py`.
**Tests** `tests/test_v160_integ2_reports.py` (31): for all 25 keys the Reports export (Word + PDF) contains the block with
exactly the expected sections, the X01 oracle (`tests/fixtures/v160/X01_EXPORT/oracle_x01.py`, no app import) finds no
malformed text and every "p = x" is the exact oracle text of a stored p; every "L% CI a to b" has a recorded level,
a <= b, estimate inside; no None / nan / filler / false independence claim; the stored typed record was used; the HTML has
the block; the report text passes the same oracles. Statistical oracles: BA SD = numpy std(ddof = 1) (and differs from
ddof = 0); raw alpha from the item covariance (numpy); EFA S = P Phi, h2 = diag(P Phi P'), uniqueness = 1 - h2, Word cells
honest (oracle `number_ok`); model / no-causal statements; pooled MI line in Word and HTML (and absent for other kinds).
Inherited: `test_export.py`, `test_v160_infra2_x01_export.py`, `test_v150_prec_v14_profile.py`, `test_v150_prec_policy.py`,
`test_a6_tch_report.py`, `test_v151_teach_report.py`, `test_a5_teach.py` (256 pass), `test_v160_ifix_report.py` (25 pass),
`test_v160_long_*`, `test_v160_mixed_*` GUI / fit / teach (163 pass).

## 4. Entry points (Screening, Research Design, AMD)

`gui/integration.py` `RELATED` + `attach_related`, attached by the main window below each inherited page's own widgets
(no inherited page file edited): Research Design -> Simulation Power; Automated Model Discovery -> Structured Model
Discovery; Statistical Screening -> Structured Mixed Models (clustered / repeated outcomes). A click emits
`open_preconfigured(title, key="")` — shows the page only. ATA: ATA-201 (Screening form / results) and ATA-202 (assistant
boxes / open_buttons / status_label) read widgets that are unchanged. **Tests** `tests/test_v160_integ2_entry.py` (4): each
link shows its workspace and changes no result, setting or dirty flag; the bar is the last widget; the assistant's
inherited surfaces are intact. Inherited: `test_a5_screen.py`, `test_research_tools.py`, `test_pb_iso.py`,
`test_acceptance_workflow.py`, `test_gui.py` (104 pass); `test_a6_gui.py` (see open issues).

## 5. Teaching Studio 2.0

**T01.lessons.D_scoring (new, append-only).** `teaching_library/data/lessons/method.D02.json` (four levels, numeric
example, assumptions, mistakes, reporting in apa7 / clinical / general, 2 exercises in `exercises/groupJ.json`, 2 new
references in `references/groupJ.json`: Downey & King 1998; Mazza, Enders & Ruehlman 2015); routes registered by the new
module `extensions/ws_integ2.py` (`TEACHING_ROUTES`, derived from `core.scoring` RULES / AGGREGATES / STRUCTURAL_RULES).
Numbers: `E:\sx_v160_work\integ2\teach\d02_check.R` in native R 4.6.2 (identical r_check in the lesson, re-run by
`test_v150_teach_library.py::test_T03_V15_PF14…`), and equal to `core.scoring.score` (test). Authoring script
`E:\sx_v160_work\integ2\teach\make_d02.py` (refuses to overwrite). Manifest regenerated with
`tools/teach_library_manifest.py`: "209 files; 168 lessons; problems: 0" (manifest diff: 3 added lines only; no existing
file touched; LF like the sibling files).
**"Learn about this…" for every v1.6.0 workspace.** `gui/integration.py` `ResultLinks` (attached by the main window to
every GUI_PAGES workspace): Learn binds to the page's shown `current` result and its `_ctx` (`teach_link.result_request`;
a result of a project that is no longer open -> general lesson, labelled); "Open in Visualization Studio" opens the shown
result (refused with a visible reason when nothing live is shown). The Teaching Studio drops the link on every project
change (inherited `_project_changed`, `STALE_LINK`).
**Tests** `tests/test_v160_integ2_teaching.py` (6): D02 lesson = production scoring (mean, prorated sum, scored count,
refusal of inferred direction); every family's lessons at four levels with its SIM (SIM12-SIM17 in the catalog); the real
Teaching Studio page renders the lessons at all four levels without placeholders; every registered workspace has the
bar; Learn from Reliability links the exact stored result (lesson method.R02 for rel_omega), a project change shows
STALE_LINK with no link, a later click from the old page gives the labelled general lesson and the Studio button
refuses; Agreement -> Studio selects the exact result with its panels. Inherited: `test_v150_teach_library.py`,
`test_v150_teach_gui.py` (pass, incl. r_check of the new lesson and "every lesson has an exercise").

## 6. Exact R reproduction

The full reproduction script is the result's recorded script (`code_views.result_views['complete']`), separate from the
concise educational view. **Tests** `tests/test_v160_integ2_rrepro.py` (11): rel_alpha, rel_omega, agree_kappa, agree_icc,
agree_ba, fa_efa, fa_pca, mixed_structured (GLMM, Laplace), mixed_longitudinal (piecewise growth), mlmed_mediation (MC
interval, seeded), mlmed_moderation: Reports export format "R" with data consent, `Rscript --vanilla` in a fresh process
(R_LIBS = baseline + additions library), every number of every stored table reproduced (rtol 1e-9); the mlmed tables
that are labelled after the fit in Python ("Level-specific indirect estimates", "Conditional effects of X (simple
slopes)", design rows) must consist of numbers the fresh R run produced (w = the declared moderator values, checked
against the options). Gap: not every
v1.6.0 key is run here (sample per family as specified); the power curve has no replayable R script (stated in the
result; the engine replay is the Simulation Power workspace).

## New-result-kind x surface coverage

Studio = listed + every panel drawn with renderer verification; Reports = Word + PDF/HTML scientific block (X01 oracle);
Text = report text sections; Learn = result-bound lesson (`lessons_for_result` specific); R = fresh-R reproduction test;
GA = Guided Assistant recommendation / alternative.

| Kind | Studio | Reports | Text | Learn | R | GA |
|---|---|---|---|---|---|---|
| rel_alpha | yes | yes | yes | yes | yes | yes (alt.) |
| rel_omega | yes | yes | yes | yes | yes | yes |
| rel_omega_h | yes | yes | yes | yes | – | yes |
| rel_split_half | yes | yes | yes | yes | – | yes (alt.) |
| rel_kr | yes | yes | yes | yes | – | yes |
| rel_ordinal | yes | yes | yes | yes | – | yes |
| rel_compare | yes | yes | yes | yes | – | – |
| agree_kappa | yes | yes | yes | yes | yes | yes |
| agree_multi | yes | yes | yes | yes | – | yes |
| agree_kripp | yes | yes | yes | yes | – | yes |
| agree_kendall | yes | yes | yes | yes | – | yes |
| agree_icc | yes | yes | yes | yes | yes | yes |
| agree_icc_vc | yes | yes | yes | yes | – | yes |
| agree_ba | yes | yes | yes | yes | yes | yes |
| agree_ba_repeated | listed, REFUSED (typed record defect) | partial (block without typed facts; tables in report) | yes | yes | – | yes |
| agree_ccc | yes | yes | yes | yes | – | yes (alt.) |
| agree_sem | yes | yes | yes | yes | – | yes (alt.) |
| fa_matrix | yes | yes | yes | yes | – | yes (alt.) |
| fa_pca | yes | yes (+ pub. table) | yes | yes | yes | yes |
| fa_retention | yes | yes | yes | yes | – | yes |
| fa_efa | yes | yes (+ pub. tables) | yes | yes | yes | yes |
| mixed_structured | yes | yes | yes | yes | yes | yes |
| mixed_longitudinal | yes | yes | yes | yes | yes | yes |
| mlmed_mediation | yes | yes | yes | yes | yes | yes |
| mlmed_moderation | yes | yes | yes | yes | yes | yes |
| sim_power_curve (new, on request) | yes | yes (tables + block) | – | yes | n/a (no R script) | yes (workspace) |
| mi_pooled (inherited kind) | inherited | + m / methods / rule line | inherited | inherited | inherited | yes (workspace) |

## Residual limitations / open issues

1. `agree_ba_repeated`: `core.typed_result.typed_record` raises `TypedResultError("agree_ba_repeated: non-numeric value
   'interval_method'")` (adapter reads a text column as a number) -> no typed record at fit time, Studio refuses (stated),
   report block has no typed facts. Typed-record fix belongs to ws `ifix3`; nothing to change here once fixed (the
   Studio test then expects panels: `test_J_V_every_kind_drawn_or_refused_with_its_typed_reason` accepts both).
2. Analysis Builder route of `mixed_longitudinal`: the stored "Fixed effects" `term` column and the random-effect names
   show internal spline-basis column names (`sx_B_3d5226b74d(week)`); the workspace route renames them. Reported for
   workstream F; the reports / Studio print the stored labels (the slope / curve tables carry readable labels).
3. `tests/test_a6_gui.py::…[1093-614-1.25]` fails with window width 1100 > 1093 on the BASELINE aa8e211 as well (same
   number with my changes; checked on a `git archive` copy) — the a6 window-fit fix is ws `ifix3`'s scope. All other a6
   geometries pass with the new bars / tab.
4. Baseline failures seen in `test_v160_ifix_registry.py` (roster / mlmed lesson / SIM table / edu ids) and
   `test_v160_ifix_teach.py` (dataset list, shipped expected, examples) are identical on aa8e211 (ifix3 scope).
5. Studio loading heat maps: faceted bar charts instead (deviation above); a tile geometry would be a renderer / ATA
   drawing-record change.
6. The report block is style-independent (APA / biomedical / technical / plain styles of the inherited report differ
   only outside it).

## Owner decisions needed

None. (The power-curve-as-project-result route is an additive, user-initiated store; recorded here as an integrator
decision.)

## Proposed kit / ATA / PF checks

- Kit: Studio result picker lists a v1.6.0 result and draws its panels; tampered typed record refused; Store curve in
  project -> Studio draws -> reopen; Word report of a v1.6.0 result has the scientific block (X01 oracle on its text);
  Guided Assistant v1.6.0 tab: Open shows the workspace only (log v160-1); Research Design -> Simulation Power link;
  Learn about this from a workspace, then a project switch -> STALE_LINK.
- ATA: no accepted contract output changed (ATA-201 / ATA-202 surfaces untouched; no inherited table / label changed;
  the only inherited-kind addition is the MI disclosure paragraph in Word / HTML, which no contract pins). Re-run the
  A3 GUI pilot (ATA-202 reads `page.boxes[...].isVisible()` — the inherited questions are the default tab, visible).
- PF: PF127 teaching addendum: method.D02 numeric example (5 x 4 items, d02_check.R).

## Files touched outside new modules (merge risk)

`gui/pages/studio.py` (3 small hooks + note text), `gui/pages/assistant.py` (tab widget, supplements), `gui/pages/sim_power.py`
(store button), `gui/main_window.py` (attach bars after page creation), `gui/result_view.py` (`build_html(project=)`,
v1.6.0 block, MI line), `export/exporters.py` (`write_docx/write_pdf(project=)`, v1.6.0 block, MI line),
`analysis/reporting.py` (v1.6.0 sections in `render`), `analysis/mixed_struct.py`, `analysis/long_struct.py` (appended
HANDLES_REPEATED lines), `teaching_library/render.py` (`routes_for_result` for sim_power_curve),
`teaching_library/data/manifest.json` (regenerated, +3 lines). New: `viz/typed_viz.py`, `analysis/report_v160.py`,
`analysis/assistant_v160.py`, `analysis/power_store.py`, `gui/integration.py`, `gui/pages/assistant_v160.py`,
`extensions/ws_integ2.py`, lesson / exercises / references groupJ, tests `tests/test_v160_integ2_*.py`.
Not touched: worker.R, lock files, ATA contracts, kit, registers, `__init__.py`, README, release notes, `tasks/todo.md`.
