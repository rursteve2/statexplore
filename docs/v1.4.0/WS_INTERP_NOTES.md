# v1.4.0 final — workstream interp (B3-MAN-02; directive §3 multinomial prose format; §3 C23)

Branch `f/interp` (base b2ddb94). Stopped at the integrator's time box: code and the pure (no-R) tests are done and
run; the R-backed / GUI tests are WRITTEN but NOT YET RUN (see "Next steps"). Scratch: `E:\sx_v140f_work\interp\`.

## B3-MAN-02 — additive spline reported as interaction (P2 kept)

**Root cause.** `analysis/interpret.py` (`brief` and `linear_summary`) said "The model contains interactions" whenever
any coefficient label contained ':' — true for the namespace operator (`splines::ns(x, df = 2)1`), for factor level
labels (`slot=10:00`, reproduced: additive lm with clock-time levels said "interactions") and for display names with
':'. `linear_summary` also said every coefficient is "per unit of the predictor", including spline/poly basis columns.
Reproduced on this tree before the fix (`explore1.py` output: spline lm on b1_d10 → "contains interactions").

**Fix.** New `analysis/model_terms.py`: the term structure comes from R's own `terms()` of the fit stored with the
result (`pred_basis.term_vars`, else `plot_data.design.term_vars` = rows of `attr(terms,"factors")`), or from fitted
term labels passed by the caller (mixed: `raw.effective.fixed`), last resort the coefficient labels parsed with an
R-aware splitter (':' only at top level, not in `::`/`:::`, calls, quotes, backquotes). Interaction = a term with ≥2
variables. Transformed/basis columns (a variable that is a call) are listed as exceptions to the per-unit sentence
and their rows say "a basis / transformed-column coefficient, not an effect per unit of the predictor" (no direction
verdict). Numbers untouched (builders/R unchanged).
Known limit: the last-resort label fallback (no stored structure, e.g. lm_hierarchical which has no interactions)
still splits a level label containing ':' — documented, not reachable for current kinds with interactions.

**Same class, also fixed:**
- `analysis/teaching.py` (generated R, ~line 200): Teaching "Interaction coefficient(s)" picked coefficients with a regex
  over names; a level containing ':' gave an EMPTY table (reproduced, `explore4.py`). Now by `attr(model.matrix,"assign")`
  of the focal term label. After fix: x:slot=10:00 −0.0630, x:slot=11:30 0.4916 = lm two-way estimates.
- `core/typed_adapters.py` (`_effect_factors`, `_within_df`, `wterms`) and `core/assessment.py` (sphericity items): RM
  ANOVA effect labels split on ':' lost a within factor whose display name contains ':'; now decomposed by known
  within/between names (`model_terms.effect_parts`), identical result for names without ':'.
- `analysis/mixed.py::run`: passes the fitted term labels to `brief` (pred_basis is attached after brief there).

**Audited, not changed:** `viz/predict._canon` / R `sx_canon_names` (identity canonicalisation, same split on both
sides, no prose); `rbridge/codegen.py` STAT-26 `grepl(":", term)` (ordinal nominal test; terms are alias-only there,
no namespace calls reachable); `discovery/validate.py coef_display` + R `sx_coef_display` (validation display labels
split on ':' → a level '09:00' shows as "g [09] × 00": DISPLAY issue in the MAN-04/validation workstream's file —
reported, not fixed here); discovery engine 1607 (internal structure labels); `analysis/plots.py` (already name-aware,
AUD19-03); survey does not use `brief`; teaching `interpret()` uses the structured ModelSpec.
**Typed records:** make no interaction claim. The generic `coef.ols` estimand text ("per unit / vs the reference
level") is applied to every lm coefficient row including basis columns; changing it is a typed-layout change (schema
bump) → **needs owner decision** (proposed P3).
**Historical records:** stored `values.interpretation` is immutable and returned as stored (e.g. beta.3 result
66ab5d97fbba keeps its wrong sentence); proposal for owner: display-time erratum, not implemented.

## §3 — multinomial RRR 3.57e45 as fixed-point prose

Root cause: `brief` used `f"{rrr:.2f}"` / `f"{or:.2f}"`. Fix: `fmt_number` (the result-table formatter, same rules as
`gui.result_view.fmt_cell`): "relative risk ratio 3.570e+45". Ordinary ratios now show the table's 3 decimals.
Siblings fixed: `teaching._n` (≥1e6 → scientific), `teaching_finder` GLMM-vs-GEE OR text (`fmt_number`). Report
(`reporting.py`) already used `fmt_number`. Stored values unchanged.

## §3 — C23 Results line and Cramér's V wording

- The report's Results section already has "Cell residuals: … largest in absolute value 2.644 (row r1, column c1 …"
  when the typed record is passed (verified `explore2.py`, Report dialog path passes it). The result page's
  Interpretation text (shown under the result, exported, the likely "pasted report") did not. Fix: `brief` adds the
  same line (built by `reporting.adjusted_residual_lines` from the stored residual table).
- Cramér's V: governing contract = Milestone A Statistical Implementation Draft rev1 §(effects) "No universal
  small/medium/large labels" (A-06, approved 2026-11-29), implemented in `core/effects.py` (`_NO_THRESHOLDS`) and the
  effect boilerplate. `brief`'s fixed 0.1/0.3/0.5 labels contradicted it → now "Cramér's V = 0.27 (no universal small /
  medium / large label; judge its size in context)". Not ambiguous → fixed, not an owner decision.
- Fixture rows (from `acceptance/cases_b3.py` generators; data rows excluding header): b3_c23_3x4.csv **95**,
  b3_c23_3x4_named.csv **95**, b3_c23_2x2.csv **200**, b3_c23_2x2_zero.csv **40**, b3_c23_margin.csv **15** (12 complete
  cases + 2 rows r3 with missing column + 1 row with missing row). Manual's "120 rows" must read 95.

## Tests (tests/test_f140_interp.py)

Run (green, this tree): the 6 no-R tests (11 items) — `E:\sx_v140f_work\interp\green_pure.out`: **11 passed**.
Red on exact beta.3 (`PYTHONPATH=E:\sx_b3_fin\src`, `-m "not r"`): `E:\sx_v140f_work\interp\red_pure_beta3.out`:
**9 failed, 2 passed** (passed = `stored_interpretation_is_never_rewritten` immutability control and
`fixture_row_counts` doc guard, both no-red by design; note the positive-control parametrisations also fail on beta.3
because of the new `terms=` argument / exception sentence, not because beta.3 misses genuine interactions).
NOT RUN yet (written): `test_b3_man_02_additive_spline_with_categorical_covariate_b1_d10`,
`..._namespace_functions_poly_log_and_transformed_interactions`, `..._factor_level_labels_with_colon_across_families`,
`..._mixed_and_gee_use_the_fitted_terms`, `..._teaching_interaction_coefficients_with_colon_level_labels`,
`test_f140_s3_multinomial_ill_scaled_rrr_in_interpretation`,
`test_f140_c23_results_text_names_the_largest_residual_through_the_real_page`.

## Status

| Item | Status |
|---|---|
| B3-MAN-02 interaction narrative | fixed pending verification (pure tests red/green; R tests not run) |
| B3-MAN-02 basis-coefficient wording | fixed pending verification |
| Teaching interaction-coefficient selection (same class) | fixed pending verification (manual repro only) |
| Typed `coef.ols` estimand text for basis rows | needs owner decision (schema bump) |
| Historical stored interpretation | known open (immutable by rule; erratum proposal) |
| §3 RRR / OR prose format | fixed pending verification |
| §3 C23 Results line in result text | fixed pending verification |
| §3 Cramér's V label | fixed pending verification |
| C23 fixture row counts | verified (95/95/200/40/15) |

## Next steps to resume
1. Run each R test of `tests/test_f140_interp.py` one at a time (`t_interp.bat <label> tests\test_f140_interp.py::<name>`);
   fix test expectations if needed (e.g. glm_gamma/multinom two-way fits converge; mixed GEE spec).
2. Red on beta.3: `E:\sx_v140f_work\interp\red\red.bat` with `-m r` instead of `-m "not r"` (copy current test file).
3. Numerical-unchanged evidence: dump result tables / pred_basis / plot_data JSON for the same inputs with
   PYTHONPATH beta.3 vs this tree (`explore1.py`/`explore3.py` pattern) and compare exactly.
4. Regression runs: tests/test_w1_08_reporting.py, test_w1_08_key_facts.py, test_b3_c23.py, test_b3_d03.py,
   test_b3_kit.py (pure parts), test_teaching.py, test_pb_teach.py, test_b2_iso_coding.py, test_research_tools.py,
   test_w1_07_assessment.py, test_w1_03_typed.py, test_alpha3_audit16/18.py, test_a5_teach.py, test_a6_tch_report.py.
5. Generated teaching R: parse a generated focal script in R (`parse(file=)`).

## Functions touched outside the obvious area (merge risk)
- `analysis/teaching.py`: generated R near line 200 (focal coefficients) and `_n` (~line 470) — MAN-01 edits the same
  file (~294-300, JN); hunks do not overlap.
- `analysis/mixed.py::run` (brief call), `core/typed_adapters.py` (`_effect_factors`, `_within_df`, `_anova_rm`),
  `core/assessment.py` (anova_rm sphericity items), `analysis/teaching_finder.py`.

## Proposed kit (frozen) checks
- B1.d10 spline lm: `values.interpretation` has no "contains interactions" and names `splines::ns(x, df = 2)` as an
  exception to per-unit reading.
- B3.d03 ill-scaled: interpretation contains "3.570e+45" and no run of ≥12 digits.
- B3.c23.stdres_rxc: interpretation contains "largest in absolute value 2.644 (row r1, column c1" and no "small association".
