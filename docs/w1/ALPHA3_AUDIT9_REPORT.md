# ALPHA3-AUD9: independent first audit of W1.08 / W1.09 (a7eb040)

Target: `a3/ui` @ `a7eb040` (pinned read-only at `E:\sx_a3_aud9b`), base `7d4353e`; diff = 25 files, +5118 / −46.
Scope: B-09 (builder interface), B-06 (code views / replay), B-05 (teaching / reporting text), B-03 (compare
approaches, Model Comparison same-rows fix), B-07 (standard plots), plus the additive hooks in `analysis/framework.py`,
the registry change, preference / identity separation and old projects / exports. Auditor: independent; no code under
review was written or changed by the auditor. Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit9\`
(`test_aud9_probes.py` / `probes.out` / `r*.out`, `mutants9.py` / `mutants9.out`, `cards_check.py`, runners `pt.bat`,
`pta.bat`, `py.bat`, `ptbase.bat`). Scratch in `E:\sx_tmp\aud9\` (base source snapshot `base\`, fresh-R folders
`fresh_viz\`, `fresh_bundle\`, `fresh_counts\`). Oracles: SciPy, statsmodels, independent `Rscript --vanilla` scripts in
separate folders, the approved library text; never the application's own output.

Note: the machine was shared with other agents' runs (an ATA adapter run, other audits). `E:\sx_a3_aud9` was not touched.

## 1. Verdict per item

| Item | Verdict | Evidence |
|---|---|---|
| B-09 favourites / recents / drafts | **PASS** | QSettings JSON (`sx-builder-prefs/1`), recents bounded (M17 killed), drafts in `project.settings` only; `core/identity.py` reads no settings; unknown keys kept. |
| B-09 result actions / disabled reasons | **PASS** (P3 notes) | `ResultActions.set_state` refuses a reasonless disable (M09 killed). Comparison results: see AUD9-05. |
| B-09 sorting / copy / export | **PASS with AUD9-08 (P3)** | Export writes the stored cells exactly; Copy goes through a pandas frame and loses integer precision (`p18`). |
| B-09 keyboard | **PASS** | One `KEYS` table drives shortcuts and F1; no conflict with `main_window.py:181-189` shortcuts. |
| B-09 stale late updates / repeated signals / cancel | **PASS** | Developer tests use a recorder. I reran them with **real R and a real AppState** (`p17`): a 60 000-draw bootstrap cancelled with Esc is released in 0.4 s, no modal, nothing recorded, and the next run works. A run whose project was replaced mid-run is not recorded, and the note is shown. M06 / M07 / M19 killed. |
| B-06 five views / replay | **PASS with AUD9-05, AUD9-09 (P3)** | Visualization view replayed in a fresh Rscript in a separate folder: the 60 grid lower bounds are **bit-identical** to the stored plot data (`p15`). A comparison fit's portable bundle (with data, explicit not-missing filters) replays in a fresh folder: "Model identity reproduced". There are no install calls. M08 killed. |
| B-05 teaching / reporting text | **FAIL: AUD9-01 (P1), AUD9-03 (P2)** | The cards are verbatim (68 cards, 0 mismatching fields, document SHA-256 equal: `cards_check.py`). Deterministic and offline by code inspection and test. **The interpretation sentence judges intervals against the wrong null value / scale.** |
| B-03 compare approaches | **GO-with-fixes: AUD9-02 (P2), AUD9-06 (P3)** | Common sample / roster / overlap are correct. AIC/BIC for Poisson and NB2 equal an independent `MASS::glm.nb` Rscript to ≤5e-12 (`p16`). Quasi-likelihood is refused with its reason. There is no "best" field. **The source's group levels and orientation are not carried.** |
| B-03 Model Comparison same-rows fix | **CLOSED (verified red/green)** | The developer test **fails on base `7d4353e`** (a nested test was computed; `red_mc_base.out`) and passes on the pin (`red_mc_pin.out`). Independent probe `p9`: n = 87 / 87 with different rows gives no nested table, NA deltas, the "same n but different rows" check and no plot. |
| B-07 plots: coordinates / intervals | **PASS for values; AUD9-04 (P2) verifier** | Quasi-Poisson band vs statsmodels (Pearson φ, t on df_resid): fit 1.7e-12, bounds 2.3e-7. NB2 band (conditional on θ): ≤6.8e-7 (`p8`). The developer's oracles cover lm / HC3 / Poisson-offset / logistic / t. |
| B-07 no refit on styling / opening | **PASS** | Panels are pure data; the worker-instrumented test passes. Code: `plot_view.py` never calls R. |
| B-07 old projects | **PASS** | `v1_0_project.sxp` (anova, lm, logistic, mixed): every report level × style, the five views, panels / unavailable / verify all run without error (`p14`). There is no plot data, the reason is stated, and nothing is refitted. |
| framework.py hooks / registry | **PASS (coverage gap: ATA)** | The hooks are additive (payload appended to the body; `values["plot_data"]` stored). The R side is wrapped in `tryCatch`. Regression run: **618 passed, 6 skipped, 0 failed** (`regression.out` / `regression.xml`; backward_compat, gui, export, codegen, analyses, project, teaching, v134/v136 gui, gui_v11, acceptance_workflow, all `test_alpha3_*` and `test_w1_*`). New tests: 111 passed, 6 skipped (`new_tests.out`). |
| Preferences vs statistical identity | **PASS** | Favourites, recents and report level / style are in QSettings. Drafts are in `project.settings`, which no identity, typed record or result reads. |
| Old projects and exports | **PASS with AUD9-05 (P3)** | A project holding a comparison saves and reopens. A multi-result export (xlsx, docx, R) writes runnable bundles for every fit and REPRODUCTION_UNAVAILABLE for the comparison, but with a false reason. |

## 2. Findings

### AUD9-01 (P1, CONFIRMED): the report's Interpretation compares intervals with the wrong null value or on the wrong scale, and states a wrong direction or a wrong "includes / excludes no effect"
`analysis/reporting.py:291-298` (`_null_of`) and `:300-321` (`interpretation_line`). The null is chosen from the column
**name**:
- 1.0 whenever the row has any ratio column;
- 0 for `estimate` / `B` / ….

The interval used is always `ci_low` / `ci_high`. Reproductions are in `probes.out` (real R; oracles statsmodels / direct):
- **Count / Gamma GLMs (C43–C46).** The Coefficients table carries the log-scale `ci_low` / `ci_high` and a ratio
  column, so the log-scale CI is compared with 1. `p1`: Poisson, x has B = 0.471, rate ratio CI [1.426, 1.798]
  (statsmodels agrees). The report says *"x: the 95% interval [0.355, 0.587] excludes the null value 1; the direction
  of the estimate is **negative (below 1)**"*. The true association is positive. A coefficient with a log CI that
  contains 1, e.g. [0.5, 1.5], would be reported as "compatible with no effect" while its ratio CI excludes 1.
- **Two proportions (C20) and the 2×2 effect measures (C27).** Risk ratio and odds ratio rows sit in an `estimate`
  column, so their null is 0. `p2`: RR = 1.2 with CI [0.763, 1.887], which **includes 1**. The report says *"excludes
  the null value 0; the direction of the estimate is positive"*. The odds ratio gets the same text.
- **Comparison results.** The "Estimates side by side" table has a `ratio` column, so its null is 1 for every row.
  `p10`: the Welch difference −2.373 with CI [−3.294, −1.452] is compared with 1. The approach labels are lost (every
  row is labelled "Estimates side by side") and the text reads "the the interval".
- (Minor) Intercepts are interpreted as effects.

Impact: user-facing statistical conclusions that are false, in every level and style, for whole method families. This
breaks B-05 ("include direction, …, no invented conclusions"). Mutant M20 (ratio null → 0) **survives**: no test checks
the Interpretation for a ratio or GLM result.
Fix: take the null and the interval from the same scale (the ratio CI for ratio rows; a typed per-measure null for the
effect tables; no log-scale interval against 1). Skip intercepts. Refuse or neutralise the comparison table in the
renderer. Add tests on Poisson, prop_two and assoc_2x2 with independent oracles, including a CI that includes 1.

### AUD9-02 (P2, CONFIRMED): Compare approaches does not carry the source's two chosen groups or its orientation
`analysis/compare_approaches.py:138-152`. `group1` / `group2` are not in `CARRY`. For members with level options the
plan assigns the categories present in the analysed rows in level order (`:147`). The t-tests have no level option, so
they follow the treatment's level order. Consequences:
- (a) `p4`: a Mann-Whitney source "b vs a" is refitted as "a vs b". The whole comparison is oriented opposite to the
  source.
- (b) `p5`: with a reference-level treatment (b first), Student / Welch / bootstrap report **b − a = +2.37**, while the
  Mann-Whitney fit in the same comparison reports U for **a** (157 of 900). "Estimates side by side" mixes orientations
  without a note, while the estimand text says "first minus second group".
- (c) `p19`: a valid Mann-Whitney on 2 of 3 levels. The plan refuses MW but sends Student, Welch and bootstrap to R on
  3 levels. Three FAILED results are added to the history, and the comparison has nothing comparable. This contradicts
  the report's "refused before R when impossible".

Fix: carry `group1` / `group2` and use them as an explicit level filter and the orientation for every member. Refuse in
Python when a member cannot honour them. Add tests for a reversed source, a treatment-reversed source and a 2-of-k source.

### AUD9-03 (P2, CONFIRMED): a one-sided interval is reported as "interval not available"
`reporting.py:210-213`. An infinite bound arrives as `None`, so any CI with one missing bound is listed as unavailable.
`p3` (one-sample t, alternative "greater"): Results correctly shows "95% CI [5.246, ∞]", but Results and Limitations
also state *"One-sample t-test — interval not available (no interval returned)"*. This is a false narrative fact for
every one-sided t, rank or proportion test. Fix: distinguish an open bound (by the `alternative` / table note) from a
missing interval, and add a test.

### AUD9-04 (P2, CONFIRMED): the plot-data verifier checks only n, the test estimate / CI and the coefficients it can match
`analysis/plots.py:275-301`. `p7`: none of the following is flagged; the Plots window says "The coordinates were checked
against the result's tables":
- a +5 tamper of a group mean and its interval;
- a +3 shift of the whole fitted line;
- sign-flipped fitted values;
- coefficient names replaced by unknown keys (missing / extra keys are silently skipped, `:299`).

There is no fit identity (result ID / identity hash) inside `plot_data`. B-07 requires "coordinate / interval
verification independently of renderer", and the B annex requires verifiers to reject missing / extra keys. Mutant M21
(verify ignores n) **survives**. Fix:
- check the group means / n against "Group descriptives";
- recompute the grid fit from the stored coef and the grid X;
- require the coefficient key sets to be equal;
- bind the plot data to the result identity.

### AUD9-05 (P3, CONFIRMED): comparison results in code views and exports
- `export/code_views.py:131`: the "Exact reproducible script (exact; self-checking)" view of an `approach_comparison` is
  a two-line comment. The Educational view is "generated" from it (`p6`). B-06: an inapplicable view must show a reason.
- `registry.refusal` returns "" for this kind, so `historical.resolve` refuses it with *"produced by StatExplore 1.3.5
  or earlier"* (`historical.py:65`). That text appears in `REPRODUCTION_UNAVAILABLE.txt` and
  `recorded_code_not_runnable.R`, and it is false.
- The Report action is enabled for comparisons and produces AUD9-01's text.

### AUD9-06 (P3): Compare approaches details
- `_criteria` lists non-likelihood rows first, not in roster order.
- The sensitivity view shows only the latest comparison of a source (`code_views.py:80`).
- With the current registry every member of a group shares the same roles, so "common" equals each approach's own
  complete cases. Mutant M16 (original = common) **survives**; the mode difference is labelling only.
- M02 (AIC deltas across different rows) **survives**: no test fits likelihood members to different rows.
- M18 (a comparison can be compared again) **survives**.

### AUD9-07 (P3, CONFIRMED): plot-window defects
- (a) `plot_view.py:272`: "Export plot data (CSV)" of the **estimate** panel writes an empty file (`'\n'`, `p12`): its
  y / lo / hi are scalars.
- (b) `plot_view.py:128-130`: a finite 0 bound on a log (ratio) axis reaches `math.log(0)` → `ValueError` in
  `paintEvent`. An offscreen grab of such a panel ended in a Windows access violation (`r11.out`). This is latent: no
  shipped panel reaches it today, because logistic has no forest panel.
- (c) `plots.py:219`: with an offset and n > 20 000, `exposure` is "omitted", so the fitted-line scale loses "rate per
  ONE unit of exposure" although the grid is still per unit.
- (d) `plots.py:258`: logistic results have **no** coefficient / odds-ratio forest (there is no `ci_low` column), and
  `unavailable()` gives no reason. The report claims ratio forests for the GLMs and logistic.
- (e) `plots.py:100`: the offset loop is dead code. `model.matrix` ignores the offset, so the band is always at
  offset 0. The result is correct, but the comment misleads (M13 is an equivalent mutant).
- M11 (quasi-Poisson band with z) **survives**: no developer test covers the quasi or NB2 bands. My `p8` covers them,
  and the app is correct.

### AUD9-08 (P3, CONFIRMED): Copy does not copy the stored values exactly
`result_actions.py:177` reads the pandas frame. An int column with a missing value becomes float:
- "3" is copied as "3.0";
- 2**60+1 is copied as "1.152921504606847e+18".

Export writes them exactly (`p18`). Neither escapes a leading "=" (CSV/TSV formula injection from labels; design
question, inherited pattern).

### AUD9-09 (P3): the visualization view replays only while the session's temp data exists
The view embeds the exact script, which reads `sx_data_file <- "<session temp>/data.csv"`. "Save reproducibility bundle"
is enabled only for the Exact view. A saved visualization `.R` stops working after the app exits. Fix: offer the bundle
for the visualization view, or rewrite its data path like `portable_text`.

### Coverage gaps (not defects found; HOLD items per QA policy)
- **ATA candidate pilot not re-run.** `executed.R` / `result.json` / `gui_result.json` (`ata_gui.py:196`) now carry the
  plot payload and `plot_data`. The integrator must run `candg.bat` on a pin.
- **B-03 mixed-model REML / mixed vs GEE caution** is not implemented (developer-declared).
- **B-07 ANOVA means / interaction, mixed trajectories, GEE marginal predictions and power curves in result tabs** are
  not implemented (developer-declared).
- The full 59-file suite was not run, by the developer or by me. I ran 32 files (618 tests).

## 3. Mutants (`mutants9.py`, `mutants9.out`; the 5 new test files)

KILLED (13): M01, M04, M05, M06, M07, M08, M09, M10, M12, M14, M15, M17, M19.
SURVIVED (9):
- 6 real gaps:
  - M02 AIC deltas across rows;
  - M11 quasi band z;
  - M16 original = common;
  - M18 re-compare a comparison;
  - M20 ratio null 0 (AUD9-01);
  - M21 verify ignores n.
- 2 equivalent:
  - M03 quasi as a likelihood (the quasi Model fit table has no AIC);
  - M13 offset value (dead code).
- 1 control: M22 (no-op).

## 4. Verdict

- B-09: **GO** (P3s only).
- B-06: **GO-with-fixes** (AUD9-05 / -09, P3).
- B-07: **GO-with-fixes** (AUD9-04 P2, AUD9-07 P3).
- B-03: **GO-with-fixes** (AUD9-02 P2). The same-rows fix is verified.
- B-05: **NO-GO** until AUD9-01 (P1) is fixed. AUD9-03 (P2) also open.

**Overall: NO-GO.** AUD9-01 makes the teaching / report text state false statistical conclusions (wrong direction,
wrong "includes / excludes no effect") for count / Gamma GLMs, two-proportion / 2×2 ratio measures and comparison
results. After AUD9-01 and the P2s AUD9-02 / -03 / -04 are fixed with tests shown red on `a7eb040`, I expect
GO-with-fixes (P3s), subject to the ATA candidate re-run. Inspected scope: the whole diff plus affected callers
(`ata_gui.py`, `state.py`, `worker.R`, `historical.py`, `exporters.py`, builders for the plotted kinds). This audit is
a recommendation, not gate acceptance, and is not a guarantee of zero defects.
