# Alpha.4 testing interfaces and fixtures (for the independent testing environment)

All interfaces are plain Python (run with the application's venv or `PYTHONPATH=<checkout>\src`) and the bundled R.
None needs the GUI unless stated.

## Visualization Studio (Milestone D) — `statexplore.viz`
- `payload.raw_payload(dataset, RawSpec(...)) -> Payload` — descriptive payload from the current data view
  (types: scatter, histogram, box, means, bar). `Payload.payload_id` (statistical identity), `Payload.table()` (the
  long table of every drawn element), `payload.check(p)` (structural problems; [] = valid).
- `payload.fitted_payloads(result) -> [Payload]` — one payload per stored panel of an analysis result (stored numbers
  only; source = result id + plot-data binding).
- `engines.compatibility(p, engine, available)`, `engines.auto(...)`, `engines.resolve(p, requested, available)` —
  deterministic selection; an incompatible manual choice raises (no silent fallback).
- `render.script(p, style, engine, csv, out, fmt, dpi)` — the drawing script; `render.FORBIDDEN` lists calls a
  drawing script must never contain. `render.render(worker, p, style, engine, folder)` draws and returns the drawn
  coordinates; `render.verify_layers(p, style, drawn)` compares them with the payload ([] = equal).
- `style.effective(global, project, plot)` — precedence; `style.presentation_id(style, engine)`.
- `export.export(worker, p, style, engine, parent, fmt, dpi=, include_data=, consent=)` — new folder with figure,
  `draw_figure.R`, optional `plot_data.csv` (row-level requires consent) and `manifest.json` (SHA-256 of each file,
  pixel size, vector flag). `export.png_size` / `tiff_size` / `check_file` check the files.
- Negative controls used by the suite: tampered drawn coordinates (1e-6 relative), reversed / non-finite /
  out-of-category payload rows, duplicate layer ids, consent refusal.

## Screening and multiplicity (C-04 / C-05)
- `analysis.multiplicity.adjust(p, method, m=, keys=)` and `adjust_log(log_p, method, ...)`; methods BH (default),
  BY, holm, bonferroni, none.
- `analysis.screening.ScreeningSpec`, `plan(ds, spec)`, `run(session, ds, spec) -> (AnalysisResult kind "screening", {})`;
  the full record is `result.values["screening"]` (per-test n, missing, effect, CI, statistic, df, p, log p,
  adjusted p, family id / members / m / policy, exclusions).

## Guided Assistant (C-07)
- `analysis.assistant.next_questions(answers)`, `recommend(answers) -> Advice`, `iter_leaves()` (all 588 complete
  answer paths), `RULESET_VERSION`. No R, no network.

## AMD predictor order (C-02)
- `DiscoveryRun.candidate_order` and `DiscoveryRun.order_problem()` (called by `compatibility()`); resume with a different
  order raises `ResumeRefused`.

## Test files (pytest; R tests marked `r`)
`tests/test_a4_viz.py`, `tests/test_a4_screening.py`, `tests/test_a4_assistant.py`, `tests/test_a4_predictor_order.py`,
`tests/test_a4_dispositions.py`. Fixtures are generated inside the tests from seeded NumPy data (no new data files).
The inherited suite, acceptance kit (SX-ACC-1.4.0a3-1, unchanged) and ATA adapter 0.4.5 / contract 1.4.3 (unchanged;
see A4-L01 for the candidate-version rule) remain available.
