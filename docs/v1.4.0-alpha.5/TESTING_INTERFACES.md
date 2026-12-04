# StatExplore 1.4.0-alpha.5 — testing interfaces (WS-E)

For the independent testing environment. Covers the interfaces inherited from Alpha.3 / Alpha.4 and every Milestone C + D
interface as corrected in Alpha.5, the updated ATA adapter (0.5.0, ATA-CONTRACT-1.5.0) and the updated acceptance kit
(SX-ACC-1.4.0a5-1). All Python interfaces run with the application's venv (or `PYTHONPATH=<checkout>\src`) and the
bundled R; none needs the GUI unless stated. Fixtures are synthetic.

Directive item (section 6): "Updated, candidate-compatible testing adapter and usable test interfaces for inherited and
C+D workflows, including actual renderer/GUI outputs, exact statistical and sample identities, and synthetic fixture
bindings." What this delivery covers and what it does not is listed in section 6 below.

## 1. How to run

### 1.1 ATA adapter 0.5.0 (qa/ata_adapter)

Source pilot of a candidate tree (A1 + A3 offscreen, real R, the accepted alpha.2 runtime verified file by file):

```
cd <tree>\qa\ata_adapter
python -X utf8 controller\adapter.py --source statexplore-1.4.0-alpha.2-source.zip ^
  --portable StatExplore-1.4.0-alpha.2-portable.zip --fixtures StatExplore_Permanent_Fixtures_v0.16.0.zip ^
  --rscript <portable>\R\bin\x64\Rscript.exe --rlib <portable>\rlib --out <out> ^
  --candidate-src <tree>\src [--gui [--gui-offscreen]] [--timeout 600]
```

Frozen QA mode: `--worker-exe <QA build>\StatExplore.exe --worker-sha <SHA-256> --worker-tree QA_BUILD_SHA256SUMS.txt`
(the `--ata-pilot` / `--ata-gui` seams of the application; `src/statexplore/ata_pilot.py` is a byte copy of
`worker/pilot_worker.py`, `ata_gui.py` of `worker/gui_worker.py`, both enforced by `tests/test_ata_pilot.py`).
Exit 2 = evidence returned (a pilot never claims a gate). Replay: `python controller\review.py <archive.zip>
<fixtures.zip> [--worker-sha S --worker-tree-sha T] [--legacy | --rescore]` (exit 2 consistent, 3 inconsistent,
1 rejected). Owner kit: `launcher\build_kit.py` (the controller spec now bundles every ATA-CONTRACT-1.5.0 file).

Expected application version (`adapter.CANDIDATE_RULE`): a 0.5.0 candidate-source or frozen run must report
`1.4.0-alpha.5`; the baseline source mode `1.4.0-alpha.2`; archives of 0.4.4 / 0.4.5 keep `1.4.0-alpha.3`. A tree that
still reports another version fails every case with "application version mismatch" (fail closed).

Adapter suite: `python -X utf8 -m unittest discover -s tests -v` from `qa\ata_adapter`. Environment (each part skips
without it): `ATA_FIXTURES_ZIP`, `ATA_SOURCE_ZIP`, `ATA_PORTABLE_ZIP`, `ATA_PORTABLE_DIR` (extracted accepted portable:
R for the x15 evidence tests and the end-to-end controls), `ATA_CANDIDATE_SRC` (default: the checkout's `src`),
`ATA_EVIDENCE_ZIP` (a current 0.5.0 archive for the negative controls), `ATA_LEGACY33_ZIPS` ... `ATA_LEGACY44_ZIPS`,
`ATA_LEGACY45_ZIPS` (+ `ATA_LEGACY45_QA_SHA256` / `ATA_LEGACY45_TREE_SHA256` for the frozen ones), `ATA_CURRENT_ARCHIVE`
/ `ATA_CURRENT_KILLED` / `ATA_CURRENT_QA_SHA256` / `ATA_CURRENT_TREE_SHA256` / `ATA_FROZEN_CONTROLLER` (a frozen 0.5.0
owner-kit run; only after a QA build exists).

### 1.2 Acceptance kit (src/statexplore/acceptance, contract SX-ACC-1.4.0a5-1)

```
StatExplore.exe --acceptance [--fixtures DIR] [--out DIR] [--only A5] [--quick] [--expect-build ID] [--expect-sha256 HEX]
python -m statexplore --acceptance --fixtures <kit>\fixtures --out <out> [--only A5]      (source checkout)
```

`--fixtures` must hold the 10 pinned fixtures and `fixtures_SHA256SUMS.txt` (packaging/acceptance_kit). Exit 0 only when
every requested case ran, every declared check id was recorded once and PASSED and every measurement exists. A targeted
(`--only`) or quick run is labelled NOT a full release acceptance. Case A5 needs no pinned fixture file: it generates its
synthetic data and checks the bytes against `contract.GENERATED_FIXTURES` (check A5.fixtures).

### 1.3 Unit / regression tests (pytest; R tests marked `r`)

Alpha.5: `tests/test_a5_acceptance.py` (case A5 inventory, generated fixtures, red controls), `tests/test_a5_viz.py`,
`tests/test_a5_screen.py`, `tests/test_a5_integrity.py`, `tests/test_a5_integration.py`, `tests/test_ata_pilot.py`.
Alpha.4: `tests/test_a4_viz.py`, `tests/test_a4_screening.py`, `tests/test_a4_assistant.py`, `tests/test_a4_*`.
Adapter: `qa/ata_adapter/tests/test_x15.py` (ATA-CONTRACT-1.5.0; negative controls need `ATA_PORTABLE_DIR`).

## 2. ATA-CONTRACT-1.5.0 (adapter 0.5.0)

Additive: ATA-CONTRACT-1.4.3 (ATA-001 ... ATA-008, ATA-R01, ATA-101 ... ATA-114, ATA-R02) is unchanged — the same files,
rows, tolerances and scoring code (`contract.py`, `x14.py`). New: `controller/x15.py`,
`reference/contracts/ATA_Contract_v1_5_0.csv` (95 predeclared checks, built by `build_contract_x15.py`),
`reference/x15/X15_Case_Map.csv` (fixture, SHA-256 and declared request per case), `reference/x15/ATA_X15_expected.csv`
(66 dual-leg reference keys, built by `build_x15.py`), `reference/x15/fixtures/*.csv` (5 synthetic files, generated by
`make_fixtures.py`; regenerated byte for byte by the suite). Each run manifest records `contract_x15_sha256`,
`x15_expected_sha256`, `x15_case_map_sha256` and `contract = ATA-CONTRACT-1.5.0`.

| Case | Workflow | Checks | Independent oracle |
|---|---|---:|---|
| ATA-201 | Statistical Screening: outcome y; x1, x2, x3 Pearson (x2 / x3 with missing values), g Welch (reference ctl), const (refused); run under BH, BY, Holm, Bonferroni | 33 | R cor.test / t.test + SciPy (p, class P_TAIL rel 1e-10); R p.adjust(n = 4) + exact rational p.adjust (PADJ rel 1e-9); exact p.adjust of the APP's own raw p (rel 1e-12); hypothesis / family ids from the documented sx-screening/2 rule over the declared identities; per-test n counted from the fixture |
| ATA-202 | Guided Assistant c07-2: 8 fixed answer paths (survey paired and survey one-sample refused, ordinal paired -> sign test, skewed paired -> signed-rank, contradictory / unknown / survey-unsure clarifications, ordinal 3+ -> Friedman), whole tree | 12 | declared from the c07-2 rules (EXT-A4-10 / -11); tree: 614 leaves, 0 eligibility problems |
| ATA-203 | Studio raw: means of code (codes 1 and 2 share the label "Same"), histogram with observations on every edge (bins = 4); drawn by ggplot2 AND base R; export (PNG, plot_data.csv with consent); export without consent | 18 | R mean / qt / sd and exact means; R hist(right = TRUE, include.lowest = TRUE) and exact closure rule; drawn tuples (category, mean), (category, lo, hi), raw points (category, y), bins (xmin, xmax, count) read from the renderers' own records and compared as multisets (rel 1e-9); file SHA-256 and PNG IHDR read by the controller |
| ATA-204 | Studio fitted payload of a stored lm (y ~ x, n 40): fitted line and 95% band, drawn by ggplot2 and base R | 9 | exact OLS of the fixture (Fraction), qt(0.975, 38) from R and SciPy; R lm coefficients |
| ATA-205 | core.binding: verified; plot data bound to other rows; binding with another n; identity schema 3; one changed data value; Studio refusal | 8 | declared verdicts; binding fields vs the result's own id, rows, data identity and the SHA-256 of its script |
| ATA-206 | AMD Poisson search (x, z, g; combinations; BY) | 15 | family ids by the documented rule; exact BY of the returned log p; 9 likelihood-ratio statistics vs R glm (epsilon 1e-11) and statsmodels (GLM_LR abs 1e-7 + rel 1e-9) |

Every case also checks: worker exit and process record, `COMPLETED`, fixture SHA-256 = case map = input, the declared
request (kind, measurement levels, spec / roles / style / settings), the application version rule, the module root (the
verified tree), the pinned R worker script (R cases), and R / package versions against the accepted lock (check
`<case>.runtime`). Verdicts: PASS / FAIL / MISSING (absent evidence = coverage gap, never a pass); case status
CONTRACT_PASS / FAIL / INCOMPLETE. A3 (Qt page) is not planned for ATA-2xx (`adapter.gui_planned`).

Negative controls (`tests/test_x15.py`, each must fail its own check): tampered family id, hypothesis id, n, raw p,
adjusted p (1e-8 and 1e-11 relative: the second passes the reference class but fails the exact-arithmetic check),
adjusted p on a refused test, accepted duplicate row / record / transfer, package version; assistant target, status,
eligibility, ruleset, leaf count; drawn mean +1e-6, interval, two raw points of different codes swapped, bin count and
edge, pooled mean, merged labels, plot data file, payload id, app verification, identity sensitivity, bundle file and
extra file, manifest verification, pixels, consent leak (record and file); drawn line / band, payload band, binding rows,
coefficient, data SHA-256; binding verdicts and record; LR statistic, BY log p (1e-9), family id, family size, method
label, package version; environment (app version, input bytes, declared settings, worker script, worker status).

## 3. Acceptance case A5 (SX-ACC-1.4.0a5-1)

24 mandatory checks (`contract.INVENTORY["A5"]`; earlier cases unchanged, 185 + 24 = 209). Data: the same synthetic
bytes as the ATA 1.5.0 fixtures, generated in the case. Oracle: one fresh Rscript (`oracle-R`) and exact arithmetic.

| Check | What |
|---|---|
| A5.fixtures | generated bytes = pinned SHA-256 |
| A5.screen.n / .p / .adjusted | per-test n, raw p, BH / BY / Holm / Bonferroni adjusted p vs oracle-R (n exact, p rel 1e-10, adjusted rel 1e-9) |
| A5.screen.arith | adjusted p = exact rational p.adjust of the app's own raw p (rel 1e-12) |
| A5.screen.identity / .family | hypothesis and family ids (documented rule); m 4, 5 planned, const refused, sx-screening/2 |
| A5.screen.duplicate | duplicated R row rejects the run; duplicated stored hypothesis fails validate_record; transfer refused |
| A5.assist.paths / .tree | the 8 declared paths; 614 leaves with no eligibility problem (c07-2) |
| A5.studio.labels / .means / .hist | distinct labels for codes sharing a label; means and t intervals; edge-closed bin counts |
| A5.studio.drawn.ggplot2 / .base | the actually drawn means, intervals, raw points and bins vs oracle values; record payload id and data SHA-256; verify_layers |
| A5.studio.export / .consent | manifest SHA-256 of every file, verification block, PNG header; PermissionError without consent, nothing written |
| A5.fitted.band / .drawn | stored lm band vs oracle-R predict(interval = "confidence"), payload binding; drawn by ggplot2 and base R |
| A5.binding.verdicts / .studio_refuses | verified / mismatch / unverifiable / mismatch (changed data); Studio refusal |
| A5.amd.families / .by / .lr | BY family sizes, ids and labels; exact BY; 9 LR statistics vs oracle-R glm |

Red controls (`tests/test_a5_acceptance.py`): a base-R drawing 1e-6 off, BY adjusted as BH, a changed fixture pin.

## 4. Interfaces (Python), inherited and new

### 4.1 Visualization Studio (Milestone D) — `statexplore.viz`
- `payload.raw_payload(ds, RawSpec(plot_type, x=, y=, group=, panel=, conf=0.95, bins=None, trend=False, show_points=True,
  cap=10000, seed=20261203)) -> Payload` (types scatter, histogram, box, means, bar). `Payload.payload_id` (statistical
  identity: source, spec, layers; excludes display-only `xd`), `Payload.to_dict()`, `Payload.table()`,
  `Payload.layers[i].rows` (the numbers drawn), `payload.check(p)`, `payload.hist_counts(x, edges)` and `HIST_CLOSURE`
  (right-closed bins, first bin closed: EXT-A4-02), `payload.disclosure(p, engine)` (row-level layers, extreme values,
  flexplot data; `consent_needed`: EXT-A4-04), `payload.row_level_layers(p)`, `payload.extreme_value_layers(p)`.
  Category codes sharing a value label get distinct labels (EXT-A4-03; never pooled).
- `payload.fitted_payloads(result, verify=True) -> [Payload]` — stored plot data only; refuses (PayloadError) a result
  whose binding or stored values fail `viz.binding.verify_result` (EXT-A4-07 / EXT-A3-03).
- `render.render(worker, p, style, engine, folder, fmt="png", dpi=None, name="figure", viewports=False)` ->
  {file, script, drawn, warnings, versions, engine, fmt, dpi}; `drawn` = the renderer's own record (ggplot2: built geom
  data per layer / part, `payload` id, `data_sha256`; base: recorded calls). `render.verify_layers(p, style, drawn,
  tol=1e-9)` — complete coordinate tuples per layer / part as multisets, payload id and data SHA-256 (EXT-A4-01 / -18);
  `render.verify_flexplot` (REQ-07); `render.csv_bytes(p)` (exact replay input), `render.replay_script`,
  `render.panel_frames` / `render.locate` (tooltips without recomputation, REQ-09), `render.FORBIDDEN`.
- `export.export(worker, p, style, engine, parent, fmt, dpi=, include_data=, consent=, reason=, spreadsheet_copy=,
  cancel=, snapshot=)` — atomic new folder; manifest schema `sx-viz-export/2` with `files` (SHA-256 each),
  `verification` {status, payload_id, data_sha256, what, source_checks}, `figure` (pixels, vector), `plot_data`
  {included, row_level, consent}, `data_file_kinds`, `disclosure`. PermissionError before anything is written when
  row-level data lacks consent; ExportError on failed verification; ExportCancelled; `export.stale_staging(parent)`;
  `export.spreadsheet_csv(p)` (protected presentation copy, EXT-A4-19); `export.check_file`, `png_size`, `tiff_size`.
- `binding.verify_binding(result)`, `binding.verify_result(result) -> (problems, checks)`, `binding.rows_identity(result)`.
- `engines.compatibility / auto / resolve`, `engines.FLEXPLOT_VERSION` (0.27.0; other versions refused),
  `FLEXPLOT_FITTED_REFUSAL`.
- `predict.GridSpec`, `predict.eligibility(result)`, `predict.build(worker, result, spec)` (prediction grids, REQ-10);
  `multi.comparability(results)`, `multi.compare_payload(results)` (REQ-08); `tables.table_payloads(result)`,
  `tables.verify_table_payload(result, p)` (survey / validation routes, REQ-11); `style.effective / validate / preset /
  presentation_id / pixel_size / inches`; `teach.tailored(p)`, `teach.explain(p, engine)`.

### 4.2 Shared binding verifier — `statexplore.core.binding`
- `result_binding(result) -> dict` (fields binding_schema, result_id, result_kind, rows, fit_identity, content_id,
  view_id, identity_schema, script_sha256, n_used); `verify_result(result, *, binding=None, dataset=None,
  origin_identity=None) -> BindingVerdict` (status verified | mismatch | unverifiable, problems, checked, ok, text());
  `require_verified(...)` (BindingError); `analysed_rows(result)`.

### 4.3 Screening and multiplicity (C-04 / C-05)
- `analysis.multiplicity.adjust(p, method, m=, keys=)` = R `p.adjust(p, method, n = m)`; `adjust_log(log_p, method, m=,
  keys=)` (log domain, exact below the double range); methods BH, BY, holm, bonferroni, none; `by_factor(m)`.
- `analysis.screening.ScreeningSpec` (outcome, predictors, methods, event, references, alternative, conf,
  sample_policy, adjust, denominator, design independent | survey, survey, outcome_kind "" | count, rank_scores),
  `plan(ds, spec)`, `plan_identity(tests)`, `hypothesis_identity(spec, t)`, `family_id(spec, tests)` (fam-v2-...,
  EXT-A4-05), `legacy_family_id`, `run(session, ds, spec)` (record in `result.values["screening"]`, schema
  sx-screening/2: hypotheses with n, n_missing, effect, CI, statistic, df, p, log_p, p_adj, log_p_adj, hypothesis_id,
  identity; family id / members / member_ids / m / m_planned / m_valid / complete; counts; exclusions; run identity),
  `finalize(...)` (rejects duplicated / unknown R rows: ScreeningError, nothing adjusted; EXT-A4-06),
  `validate_record(rec) -> [problems]`, `transfer_payload(result, predictors)` (re-validates; refuses inconsistent
  records), `legacy_note(rec)`, `compatible_methods(pair_type, design)`, count (Poisson / NB2 / quasi-Poisson) and
  survey (svyglm, Rao-Scott, svyranktest) methods (REQ-02 / REQ-04).

### 4.4 Guided Assistant (C-07, ruleset c07-2)
- `analysis.assistant.next_questions(answers)`, `recommend(answers) -> Advice` (status incomplete | recommend | clarify |
  unsupported; recommendations with Target(page, key, estimator), alternatives), `record(answers, advice, chosen)`,
  `iter_leaves()` (614 complete paths in c07-2), `eligibility_problems(answers, advice)` (EXT-A4-10 / -11),
  `role_scales(text)`, `target_scales(t)`, `RULESET_VERSION`. No data, no R, no network.

### 4.5 Automated Model Discovery
- `discovery.space.SearchSettings(..., family="poisson" | "nb2" | "quasipoisson" | "gamma" | ..., correction="BH" |
  "holm" | "BY" | "bonferroni")`, `engine.create_run(ds, s)`, `engine.execute(run, ds, rscript=, workdir=)`,
  `engine.tests_frame(run)` (per test: test_id, test_type, statistic, df1, log_p, log_p_adj, p_adj, in_family,
  family_id, family_size, adj_method, test_method), `engine.family_id(run_id, test_type, correction, members)`
  (amdfam-...), `engine.CORRECTIONS`, `engine.headline(run)`, `engine.model_comparison(df, run)`;
  `DiscoveryRun.candidate_order` / `order_problem()` (C-02).
- `discovery.validate.METRIC_KINDS`, `metric_kind(run)` (count / Gamma deviance metrics, REQ-05), `ValidationConfig`
  (`time_var`, `time_cuts`: time-ordered forecast splits, forward chaining), `make_splits`, `time_folds`,
  `failure_accounting`, `ValidationRunner`, `export(v, folder, ...)`.

### 4.6 Integrity and privacy (Alpha.5 priority corrections)
- Sample flow of two-group selections records the chosen groups, excluded groups and analysed rows (EXT-A3-08,
  `result.values["sample_flow"]`); AIC / BIC deltas only for identical recorded response / rows / coding / likelihood /
  offset (EXT-A3-06); controlled worker protocol failures with nonce request ids (EXT-A4-15); verified removal of failed
  export stages (EXT-A4-14).
- `export.safe_text.csv_text(rows)`, `tsv_text`, `cell_text`, `frame_csv` — the one spreadsheet-safe writer for
  clipboard and presentation CSV (OWNER-DQ-01 / EXT-A3-02 / EXT-A4-19).

### 4.7 Inherited (Alpha.3 / earlier)
ATA-CONTRACT-1.3 / 1.4.x cases (Welch, paired t, ANOVA, Pearson, logistic, mixed ML, survey mean, GEE, W1 methods,
refusals) through `--ata-pilot` / `--ata-gui`; acceptance cases D, I, 55-61, A3; `analysis.framework.run_analysis`,
`analysis.mixed`, `analysis.survey`, `design.power`, `core.typed_result.typed_record`, `analysis.reporting.key_facts`.

## 5. Results of this delivery (developer runs on branch a5/ata, not the frozen QA runs)

| Run | Tree | Result |
|---|---|---|
| Candidate-source pilot, A1 + A3 offscreen, real R (accepted alpha.2 runtime, 8417 files verified) | export of `07b977e` with `__version__` = 1.4.0-alpha.5 | 28 CONTRACT_PASS (22 inherited + 6 ATA-2xx), 2 REFUSAL_PASS, A3 22 GUI_PASS, anchors 55/55; archive `ATA_Pilot_20261203_222021_eddbae60.zip` (SHA-256 `74ebb7b5…`) |
| Strict replay of that archive (`review.py`) | same export | STRICT_REPLAY CONSISTENT, all cases pass |
| Legacy replay, Alpha.3 release archives (0.4.5: `bdf75a9c`, `bc7846b6`, `db2338b7`; 0.4.4: `d14188da`) | `a5/ata` | LEGACY_STRICT_REPLAY CONSISTENT (db2338b7 = the forced-termination archive: its BLOCKED / FAIL outcome reproduced) |
| Adapter suite (`unittest discover`, 296 tests, env: fixtures, alpha.2 zips, portable R, `ATA_EVIDENCE_ZIP` = the archive above, legacy 0.3.3 ... 0.4.5 archives) | export of `07b977e` | 295 pass, 36 skipped (no frozen 0.5.0 archive / frozen controller: `ATA_CURRENT_*` unset), 1 failure in `test_xver` (a hard-coded 1.4.3 contract label in an assertion; fixed in `0fe5ad8`, that class re-run: OK) |
| `tests/test_x15.py` with R | `a5/ata` | 23 tests OK; every negative control fails its own check |
| Acceptance kit, FULL run from source (`python -m statexplore --acceptance`) | `0fe5ad8` (version string 1.4.0-alpha.4) | **Overall PASS, 209 / 209** (D 39, I 23, 55 33, 56 31, 57 10, 58 8, 59 13, 60 9, 61 7, A3 12, A5 24), all 10 measurements |
| pytest `test_a5_acceptance.py`, `test_ata_pilot.py`, `test_v140a1.py`, `test_acceptance_workflow.py` | `a5/ata` | all pass except `test_v140a1::test_review_bootstrap_on_100k_rows_keeps_row_100000`: its `validation_reproduce.R` exceeded the test's 1800 s limit twice on a machine shared with other R jobs (not investigated further; not touched by WS-E) |

## 6. Limitations (stated plainly)
- The ATA-2xx cases are A1 only: no `--ata-gui` route exists for the Studio, Screening, Assistant or Discovery pages, so
  the GUI display of the C+D workflows is not scored by the adapter (the actual renderer outputs ARE: the ggplot2 / base
  R drawing records and the exported PNG). flexplot is not exercised by the adapter: it is not in the accepted alpha.2
  R lock the adapter verifies (covered by `tests/test_a5_viz.py` with the development library).
- Frozen QA mode of 0.5.0, the owner kit and a frozen `--acceptance` run need the Alpha.5 QA build (integrator).
- The developer source pilot ran on an export of this branch with `__version__` set to `1.4.0-alpha.5` (the integrator's
  bump); unmodified, this branch still reports 1.4.0-alpha.4 and every case fails the version rule, by design.
- ATA-202's leaf count (614) and ATA-206's family sizes are pins of ruleset c07-2 / the combinations grammar on this
  fixture: a changed ruleset or grammar must come with a new contract identity.
