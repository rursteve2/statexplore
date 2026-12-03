# StatExplore 1.4.0-alpha.4 — release notes (pre-release)

**Date:** 2026-12-03. **Scope:** Milestones C (advanced workflows) and D (Visualization Studio), authorized by the owner
on 2026-12-03 without formal Alpha.3 acceptance. **Status:** developer pre-release for independent verification. The
independent reviewer and test environment own comprehensive statistical, regression, GUI and performance testing and
the source audit; the developer ran unit, build and smoke tests (below). Not a stable release: zero unresolved P0–P2
remains mandatory before stable. The last stable release is 1.3.6.

## New

### Visualization Studio (new sidebar page)
- **Three modes:** raw-data plots, plots of a stored analysis result, and the same plot drawn by two renderers side by side.
- **Raw plots:** scatter (optional descriptive linear trend per group), histogram, box plot, means with t intervals and bar
  chart of counts. Each can take a colour/series variable and a panel variable. The summaries are computed once and
  every renderer draws those same numbers. A trend line is clearly labelled as a new descriptive fit (y on x only).
- **Result plots:** every result with stored plot data (t tests, linear / logistic / GLM regression, ANOVAs, mixed and
  GEE models) opens from **Plots… → Open in Visualization Studio**. The plot is drawn from the stored numbers and
  nothing is refitted.
- **Renderers:**
  - ggplot2 and Base R draw exactly the same plot data.
  - **flexplot 0.27.0 is now bundled** (offline, pinned to GitHub commit `15aae1b8`, GPL-2). It is offered only for
    raw exploratory plots, labelled as drawing its own summaries.
  - Automatic selection shows its reason. An incompatible choice is greyed out with the reason, and a failed choice
    never falls back silently.
- **Style:**
  - Settings: title, subtitle, caption, axis labels, theme (minimal / classic / monochrome / publication presets),
    colour-blind-safe palettes, font, text, point and line sizes, opacity, interval visibility, legend, grid, zoom
    ranges (view only) and figure size.
  - Style changes redraw the same numbers.
  - Defaults can be saved for you (all projects) or for the project. A plot's own settings override both.
- **Display cap:** above 10,000 raw points (adjustable), a deterministic random sample is drawn for display only. The
  number of points drawn and the full n are always shown, and summaries always use every row.
- **Tabs:**
  - Preview.
  - Plot data: the exact drawn numbers; copy selected rows.
  - Teaching: what the plot shows, how to read it, what it does not show, pitfalls, and the plot's own scale, interval
    and sample facts.
  - R code: an exact replay that draws the plot from the plot data and fits nothing.
  - Audit: payload and presentation identities, renderer, versions, and the layer check.
- **Layer check:** after every drawing, the coordinates actually drawn (ggplot2 layer data / Base R drawing calls) are
  compared with the plot data. A mismatch is shown as CHECK FAILED.
- **Export:** PNG or TIFF (300 dpi default, 600 optional; pixel size checked), SVG and PDF (vector). Each export goes
  into a new folder with the figure, the R replay script, an optional plot-data table and a manifest with SHA-256
  checksums. Plot data containing individual rows needs an explicit consent tick.
- **Saved plots:** plots can be saved in the project and reopened. If the data have changed since saving, you are told.

### Advanced workflows
- **Statistical Screening (new page):** one-predictor association tests for one outcome:
  - Methods: Pearson / Spearman / Kendall, Welch / Student t, Mann–Whitney, one-way / Welch ANOVA, Kruskal–Wallis,
    chi-square / Fisher, unadjusted logistic regression.
  - You preview and confirm the planned tests before running.
  - Per test: n, missing, effect, interval where standard, statistic, df, p and log p.
  - Multiplicity adjustment in the log domain: Benjamini–Hochberg (default), Benjamini–Yekutieli, Holm, Bonferroni or
    none. The family and denominator are declared, and failed tests are counted, not set to 1.
  - Chosen predictors can be sent to Automated Model Discovery as a candidate list (nothing is fitted).
- **Guided Assistant (new page):** a deterministic, offline question flow (objective, outcome type, design,
  dependence, survey). It recommends compatible analyses with reasons, estimands, limitations and alternatives. It asks
  for clarification on contradictions or unknown answers and says when a combination is unsupported. After you confirm,
  it opens the analysis preselected; it never fits anything itself. Rule set `c07-1`.
- **Automated Model Discovery:**
  - **Visualize Model** opens the selected candidate's stored full analysis in the Studio. If there is none, you are
    asked before an explicit, identity-checked full analysis is created.
  - The predictor order is now recorded with each search. Resuming with a changed order is refused, because a new
    order is a new search.

### Approved Alpha.3 recommendations (owner, 2026-12-03)
See [OWNER_DECISIONS_ALPHA3.md](v1.4.0-alpha.4/OWNER_DECISIONS_ALPHA3.md). Two need code:
- the one-way ANOVA η² interval is shown with the result (AUD10-06);
- a mixed-model result warns when a text time variable is in its default alphabetical order.

The other six keep the current behaviour.

## Verification by the developer (unit, build, smoke)
- New tests:
  - `test_a4_viz.py`, 27: raw summaries against SciPy / statsmodels; drawn layers equal to the payload in ggplot2 and
    Base R, with negative controls; drawing scripts fit nothing; exports, consent and replay in a fresh Rscript; GUI.
  - `test_a4_screening.py`, 28: against R `p.adjust` and direct R tests.
  - `test_a4_assistant.py`, 78: all 588 answer paths and registry parity.
  - `test_a4_predictor_order.py`, 12.
  - `test_a4_dispositions.py`, 3: η² interval against an independent SciPy inversion.
- Full suite, frozen build and self-test: see [evidence](v1.4.0-alpha.4/EVIDENCE.md).

## Known limitations and unresolved items
- **Deferred to a later alpha:**
  - new GLM families inside Automated Model Discovery (C-01);
  - BY / Bonferroni inside Discovery (screening has them);
  - survey screening;
  - validation changes (C-08 retained as is);
  - multi-model overlay comparison;
  - mouse zoom / pan and tooltips;
  - a prediction-grid editor (D-10: result plots use the grids stored by each analysis);
  - integration of Studio with survey and validation plots.
  See the [capability register](v1.4.0-alpha.4/capability_register_v1.4.0-alpha.4.csv).
- **flexplot:** only its raw `flexplot()` route is used. `visualize()`, `compare.fits()` and `added.plot()` are not used,
  because fitted plots are drawn from the stored payload.
- **ATA adapter:** 0.4.5 / contract 1.4.3 is unchanged and still expects candidate version 1.4.0-alpha.3 (register
  A4-L01). The independent test environment owns ATA.
- **Acceptance kit:** SX-ACC-1.4.0a3-1 is unchanged and has no Studio / screening / assistant cases yet.
- **Open P3 findings:** AUD23-01..05 are consolidated for correction before beta.
- **Not run:**
  - Clean-machine installation: owner-approved deferral.
  - Physical display scaling.
  - pandas 2.x runtimes.
  - Performance benchmarks: now owned by the test environment.
- **Statistical choices for review:**
  - Screening uses asymptotic p-values for Spearman, Kendall and Mann–Whitney, so that a log tail exists.
  - Screening effect measures and intervals are listed in the Testing Interfaces notes and the screening record.
  - The assistant's method recommendations (e.g. Welch as default) should get a statistical review.

## Registers and interfaces
- [Defect register](v1.4.0-alpha.4/defect_register_v1.4.0-alpha.4.csv): 200 rows, no unresolved P0–P2.
- [Capability register](v1.4.0-alpha.4/capability_register_v1.4.0-alpha.4.csv).
- [Testing interfaces and fixtures](v1.4.0-alpha.4/TESTING_INTERFACES.md).
