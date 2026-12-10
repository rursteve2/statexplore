# v1.4.0 final — workstream interp (B3-MAN-02; directive §3 multinomial prose format; §3 C23)

Branch `f/interp` (base b2ddb94). Scratch and raw outputs: `E:\sx_v140f_work\interp\`.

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
- `analysis/mixed.py::effective_terms` (fitted-vs-requested spec check, independent-audit lead): split by
  `re.split(r":(?![^()]*\))")`, which split `splines::ns(...)` at '::'. Now `model_terms.split_interaction`; identical
  for every label the app fits today (no namespace calls reach mixed models), red/green unit test added.

**Audited, not changed:** `viz/predict._canon` / R `sx_canon_names` (identity canonicalisation, same split on both
sides, no prose); `rbridge/codegen.py` STAT-26 `grepl(":", term)` (ordinal nominal test; terms are alias-only there,
no namespace calls reachable); `discovery/validate.py coef_display` + R `sx_coef_display` (validation display labels
split on ':' → a level '09:00' shows as "g [09] × 00": DISPLAY issue in the MAN-04/validation workstream's file —
reported, not fixed here); discovery engine 1607 (internal structure labels); `analysis/plots.py` (already name-aware,
AUD19-03); survey does not use `brief`; teaching `interpret()` uses the structured ModelSpec.
`builders.py::_likert_sensitivity` table note "gaussian_B = change in the mean numeric code per unit (or vs the
reference category)" (independent-audit lead): the analysis has no nonlinear slot and the AMD destination for ordinal
outcomes is not this kind, so no ns/poly term can reach it; the note is a frozen-shape table note of an inherited
analysis — verified, no change needed.
Found while testing (not this workstream's defect, reported): an ORTHOGONAL `poly(x, 2)` given through the internal
`rhs` option fails the lm run ("'degree' must be less than number of unique points", some single-point evaluation);
the UI only builds `poly(x, k, raw = TRUE)`, which works, so it is not reachable from the UI.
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

## Tests (tests/test_f140_interp.py, 19 tests)

- Green, whole file on this tree: **18 passed** (`green_all.out`) + the added mixed-terms test **1 passed**.
- Red on exact beta.3 (`PYTHONPATH=E:\sx_b3_fin\src`, beta.3 conftest, `red\red.bat`):
  - no-R tests: `red_pure_beta3.out` **9 failed, 2 passed** (the 2 = immutability control and fixture-row-count doc
    guard, no red by design; the positive-control parametrisations also fail there only because of the new `terms=`
    argument / exception sentence);
  - R/GUI tests: `red_r_beta3.out` **7 failed, 0 passed**, each for the defect: spline "contains interactions";
    namespace `ns` case "contains interactions"; level '10:00' lm "contains interactions"; mixed level '10:00'
    "contains interactions"; Teaching interaction table 0 rows (expected 2); RRR
    "3569526481968773072554667279955244804221173760.00"; C23 result text without the "Cell residuals" line;
  - mixed term split: `red_mixed_terms_beta3.out` **1 failed**.
- Two test-setup errors of the first R run (integrator log `E:\sx_v140f_work\logs\interp_r.txt`) were fixed in the
  tests: GEE needs `random="none"` (W0-D05 refusal is correct) and the poly case uses the app's raw form.

## Independent numerical checks (numbers unchanged)

`numeq.py` run under beta.3 (`numeq_b3\dump.json`) and this tree (`numeq_new\dump.json`), same inputs (b1_d10 spline
and poly lm, b3_d03_ill multinomial, b3_c23_3x4 chi-square, clock-level lm additive and two-way, lme4 mixed, Teaching
x by slot): status, n, every table (names, columns, row names, rows, notes), the stored prediction basis and plot data
are EXACTLY equal (Python `==` on the parsed JSON) for all 8 analyses; only the interpretation text differs (and is
equal for the genuine-interaction lm and the Teaching result). The single table difference is the intended one: the
Teaching "Interaction coefficient(s)" table was empty on beta.3 and now holds x:slot=10:00 / x:slot=11:30 (equal to
native `lm(y ~ x * slot)` rel 1e-10 in the test). Comparison: `numeq_compare.txt`. The spline coefficients also equal a
fresh native R `lm(y ~ g + splines::ns(x, df = 2))` (rel 1e-12, test). Generated Teaching script parses in R
(`tscript\parse.out`: PARSE OK).

## Regression runs (Windows venv, real R 4.6.2, one file at a time; raw outputs `E:\sx_v140f_work\interp\reg\`)

test_w1_08_reporting 10 passed; test_w1_08_key_facts 7; test_w1_07_assessment 14; test_w1_03_typed 9; test_b3_c23 30;
test_b3_d03 22; test_teaching 15; test_pb_teach 64; test_b2_iso_coding 13; test_research_tools 4 (first run 1 FAILED:
my missing `fmt_number` import in `teaching_finder` — fixed, rerun `test_research_tools_2.out` 4 passed);
test_a5_teach 82; test_a6_tch_report 13; test_a7_teach 400; test_alpha3_audit16 6; test_alpha3_audit18 10;
test_alpha3_audit11 15; test_alpha3_audit14 19; test_b2_hist 80; test_a5_integrity 41; test_v13 30; test_v133 63;
test_f140_interp 19. Total **966 passed, 0 failed, 0 skipped** (after the fix). Not run: test_b3_kit (kit cases;
no kit text is changed by this workstream — no kit check reads the interpretation text, grep), full suite, ATA.

## Status

| Item | Status | Rationale |
|---|---|---|
| B3-MAN-02 interaction narrative | fixed pending verification | red 7/7 R + 9 pure on beta.3, green; numbers bit-identical |
| B3-MAN-02 basis-coefficient wording | fixed pending verification | lm / lm_robust summary; generic brief makes no per-unit claim |
| Teaching interaction-coefficient table (same class) | fixed pending verification | red (0 rows) / green (= native lm) |
| RM ANOVA effect split, mixed fitted-term split (same class) | fixed pending verification | unit red/green; identical for names without ':' |
| Typed `coef.ols` estimand text on basis rows | needs owner decision | changing it is a typed-layout change (schema bump); proposed P3 |
| Historical stored interpretation | known open | immutable by rule; display-time erratum would be a new feature |
| Validation display labels split on ':' (`discovery/validate.py`) | known open (other workstream) | reported to MAN-04 owner |
| §3 RRR / OR prose format | fixed pending verification | `fmt_number`, red/green |
| §3 C23 Results line in result text | fixed pending verification | real-page red/green |
| §3 Cramér's V label | fixed pending verification | governed by Milestone A rev1 / A-06 |
| C23 fixture row counts | verified | 95 / 95 / 200 / 40 / 15 |

## Functions touched outside the obvious area (merge risk)
- `analysis/teaching.py`: generated R near line 200 (focal coefficients) and `_n` (~line 470) — MAN-01 edits the same
  file (~294-300, JN); hunks do not overlap.
- `analysis/mixed.py::run` (brief call) and `effective_terms` (splitter), `core/typed_adapters.py` (`_effect_factors`, `_within_df`, `_anova_rm`),
  `core/assessment.py` (anova_rm sphericity items), `analysis/teaching_finder.py`.

## Proposed kit (frozen) checks
- B1.d10 spline lm: `values.interpretation` has no "contains interactions" and names `splines::ns(x, df = 2)` as an
  exception to per-unit reading.
- B3.d03 ill-scaled: interpretation contains "3.570e+45" and no run of ≥12 digits.
- B3.c23.stdres_rxc: interpretation contains "largest in absolute value 2.644 (row r1, column c1" and no "small association".
