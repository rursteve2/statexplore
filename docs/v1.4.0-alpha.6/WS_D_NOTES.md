# Alpha.6 workstream D: Research Design, teaching, reporting

Branch `a6/teach`. Tests: `tests/test_a6_tch.py` (Research Design), `tests/test_a6_tch_mixed.py` (AUD19-04),
`tests/test_a6_tch_c56.py` (C56), `tests/test_a6_tch_report.py` (EXT-A5-04, reporting).

## Owner decision 1 / B-02: mean equivalence (TOST) and noninferiority power

- Changed: new `src/statexplore/design/equivalence.py`; `gui/pages/research_design.py` (six new designs in the design
  list, their own fields, results, summary and R code). `design.power.DesignSpec` is NOT changed: the accepted ATA-114
  case compares `asdict(DesignSpec)` with its frozen 12-key spec, so the new designs have their own `MeanEquivSpec`.
- Designs: one sample (SD of the observations), paired (n pairs, SD of the paired DIFFERENCES), two independent groups
  (pooled equal-variance t, common SD, n1 = n, n2 = ceil(ratio n)); each as TOST equivalence (raw lower < upper margins)
  and as noninferiority (margin m > 0, direction "higher is better" H0 theta <= -m or "lower is better" H0 theta >= m,
  fixed by the design). Inputs: expected true difference, SD, margins, allocation ratio, alpha (per one-sided test),
  target power, attrition, planned n.
- TOST power = P(both one-sided tests reject), integrated directly over the chi distribution of the SD estimate
  (Owen's Q form; not the product of marginal powers). Noninferiority = noncentral t tail against the shifted null.
  Minimal n = first n reaching the target (exhaustive below n = 200, where TOST power is not monotone at tiny df;
  gallop + bisection above), the preceding n is verified below the target. MDE is reported unavailable (not defined for
  these designs). Refused: theta on/outside a margin or on the null side of the NI margin (impossible target), target
  not reached below n = 100,000, lower >= upper, SD <= 0, unknown design/direction, non-finite/huge/boolean/text
  inputs, clusters (not offered). The page generates a base-R replay script with a self-check (as EXT-A4-20).
- Reference campaign A6-MEQ-1 (`tests/fixtures/a6/mean_equiv_power/`, README there): system R 4.6.2 with a separate
  library `E:\sx_a6_ref\rlib` (PowerTOST 1.5-7, TOSTER 0.8.6 + deps from CRAN; never `r/library`). Generator script,
  outputs, `r_session.tsv` and `manifest.json` (file hashes + SHA-256 of all 42 reference-library packages). Grid:
  1,640 TOST rows (PowerTOST `power.TOST(method="exact", logscale=FALSE)` and TOSTER `power_t_TOST`), 2,160
  noninferiority rows (`power.noninf(logscale=FALSE)`), 19 minimal-n specifications (exhaustive reference scan + PowerTOST
  `sampleN.TOST` where balanced). Conventions checked in the package sources: PowerTOST "paired" has bkni = 2, so the SD of
  differences enters as CV = sigma / sqrt(2); "parallel" with n = c(n1, n2) and CV = sigma; noninferiority sign of the
  raw margin sets the direction; all df < 5000 (PowerTOST approximates above). TOSTER 0.8.6 copies PowerTOST's Owen's Q
  code: it confirms conventions, it is not an algorithmically independent second oracle.
- Agreement: TOST max |difference| 4.2e-10 (tolerance 5e-8, from PowerTOST's integrate rel.tol 1e-8 per Owen's Q term);
  noninferiority 5.9e-13 (tolerance 1e-9); all 19 minimal n equal (and equal to sampleN.TOST). Negative controls (product
  of marginal powers; paired SD passed unscaled as CV) fail the tolerance by > 1e3 x. Monte Carlo check of the joint
  probability as well.
- Tests: `test_owner_decision_1_*` (manifest, whole grids, minimal n, negative controls, simulation, direction,
  17 refusals, n refusals, report shape, 6 native R replays, page, code views).
- Status: fixed pending verification. The external campaign is established, so the designs are offered; independent
  review of the campaign and a real-display GUI check are pending.

## EXT-A3-07 (P2 partial): Research Design input boundary

- Changed: `design/power.py`. New `_finite()` (bool, text, arrays, complex, non-finite and integers too large for a
  float such as 10**400 -> DesignError) for every real field; `sides` through `_whole()` before any comparison (an array
  raised "truth value ambiguous"); `_whole()` catches float overflow (huge Fractions); new `_n_at()` validates n in
  `power`, `recruitment`, `recruited_arms`, `prop_expected_counts`; `r_code` validates the spec and the planned n.
  Valid results unchanged (two_t d = 0.5 -> 64, one_t -> 34, anova f = 0.25 k = 4 -> 180; integral floats and numpy
  integers accepted).
- Red on alpha.5: effect 10**400 -> OverflowError from validate/solve_n/mde; power(n = nan) -> ValueError;
  recruitment(10**400) -> OverflowError; sides = array -> ValueError.
- Tests: `test_ext_a3_07_*` (every spec field x 13 invalid values x validate/solve_n/mde/report/curve/r_code for six
  designs; n entry points; huge-integer red test; preserved results).
- Status: fixed pending verification.

## Owner decision 5 / REQ-12: proportion MDE eligibility

- Changed: `design/power.py`, `gui/pages/research_design.py`. The 5 events / 5 non-events rule now covers every group at
  the null AND the alternative. One proportion: n p0, n (1 - p0), n p1, n (1 - p1). Two proportions: both groups at the
  pooled null proportion the power model uses, and group 1 at p1 / group 2 at p2 (alpha.5 did not check the group-2
  null cell: e.g. p1 = 0.02, ratio 0.1, n = 500 had 1.4 expected null events in group 2 and still gave an MDE). The
  refusal names each failing cell with its value; the report carries the actual expected counts at the MDE crossing
  (also when refused), at the minimal n and at the planned n (warning outside the domain; the approximate power is still
  reported, as decided in alpha.5), the directional convention and the selected calibration statement (one proportion
  75.79-84.08 %, two proportions pooled score 78.13-81.96 % for nominal 80 %) as a non-guarantee note. The R replay
  applies the same cells and prints the counts. The approximation itself and the MDE inversion are unchanged.
- Tests: `test_owner_decision_5_*` (both sides of the threshold on a scan of n, group-2 null cell case, report
  counts/notes, 4 native R replays on both sides, page display).
- Status: fixed pending verification.

## Owner decision 3 / REQ-04 (C56): survey rank teaching, versioned library revision

- Changed: new `analysis/teaching_supplement.py` (supplement `TRL-rev1-S1`, content SHA-256
  8de87456c46e9964dda1d652516a44592b9876ca0ad9fd5041005611ae48e498) and a 3-line hook at the end of
  `reporting.render()`. `analysis/teaching_cards.py` (rev1) is untouched; tests pin its source hash c649c3ab... and its
  card-content hash 3af510a6... (`REV1_CARDS_SHA256`); the rev1 C56 card still reads "Deferred".
- S1 teaches only eligible `survey::svyranktest` results (Wilcoxon/KW, van der Waerden, median scores; design weights and
  variance; full-design domain subset), checked against the stored rank table and the design df: two groups = mean
  rank-score difference (comparison - reference), design t on degf - 1, two-sided, no CI; k >= 3 = F = Chisq/(k-1) on
  (k-1, degf-k+1). States method, design, rows analysed, direction, limitations. Refuses the supplement (reason shown)
  for pairing, unordered outcome, JKn/Fay, ineligible scores, inconsistent df/F. No median-difference, weighted-row,
  pairwise or CI claim.
- Tests: `tests/test_a6_tch_c56.py` (15; native svyranktest at 3 levels x 4 styles for the three score types, 2 and 3
  groups, ordinal outcome, Taylor and JK1 designs).
- Status: fixed pending verification. The rank result carries no per-group counts (workstream C, survey.py), so the
  text gives rows analysed only.

## AUD19-04 (owner decision 4): centred polynomial time is the default for new quadratic fits

- Changed: `gui/pages/mixed.py`. A new, non-transferred Mixed-page model with numeric quadratic time defaults to "Centre
  time at its mean"; linear and categorical time stay raw. The default applies only until the setting is explicit (user
  click, or a loaded model: transfer, reload/restored form, return to origin, revert); raw time stays available.
  `MixedSpec.centre_time` (API, stored and frozen specs) still defaults to False. Saved centre, hierarchy,
  original-scale predictions, exact script and the coefficient-at-centre note are unchanged from alpha.5.
- Historical / frozen cases: ATA-006/008 (mixed) use linear time and are pinned through `load_spec` + exact spec
  equality; no contract or kit case fits quadratic time. Stored and transferred specs keep their recorded value
  (pre-alpha.5 forms load raw). Centring a transferred model shows as a lineage modification ("time centring").
- Tests: `tests/test_a6_tch_mixed.py::test_aud19_04_*` (6; 3 red on the alpha.5 page) + alpha.5 AUD19-04 tests.
  Algebraic equivalence checked only for identical random/residual structure (random intercept, time 0..10).
  Calendar-year raw REML fits differ in logLik by ~1.8e-4 from conditioning; checked against a hand-centred oracle.
- Status: fixed pending verification (real-display GUI check outstanding).

## EXT-A5-04 (P2): ANOVA group-level reporting

- Changed: `analysis/builders.py`, `analysis/effect_table.py`, `analysis/reporting.py`, `analysis/interpret.py`,
  `export/exporters.py`, `gui/result_view.py`. One-way ANOVA, factorial ANOVA (per factor + all cells) and ANCOVA report
  observed (raw) group n, mean, SD, SE = SD/sqrt(n) and each group's own t interval, computed in R from the analysed
  complete cases and their actual factor levels (nothing inferred from total n or df), stored as
  `values$group_descriptives`, shown as an unheaded block before the result tables, exported as its own xlsx sheet and
  docx section, in Copy tables and in the report (Key facts, first Results lines). Welch ANOVA's "Group descriptives"
  table gains `se`, `ci_low`, `ci_high` after the frozen columns. Labelled raw vs EMM / model SE (ANCOVA: unadjusted).
- Frozen inventories ATA-003, ATA-113, ATA-102, ATA-101 unchanged (asserted).
- Tests: `tests/test_a6_tch_report.py::test_ext_a5_04_*` (balanced, unequal, missing, unused levels, same-label codes,
  factorial unbalanced, Welch, ANCOVA, display/xlsx/docx/clipboard/report agreement, malformed block skipped).
- Status: fixed pending verification. Coverage gap: repeated-measures / mixed ANOVA get no observed cell descriptives.

## Reporting refinements (directive section 2)

- Effect table on screen keeps estimate/interval columns; definitions, interval methods and "not available" reasons
  move into numbered notes under the table, word for word; xlsx/docx keep every full column. Shorter title.
- Order: observed group descriptives first, effect table still before the headed result tables (the ATA display reader
  names tables by the preceding heading); no approved effect row dropped.
- Linear regression (`lm`, `lm_robust`) interpretation: overall model (R2, adjusted R2, F test, n), every predictor in
  model order with direction and interval (no ranking by p, capped at 6 with a pointer to the table), interaction
  caveat, limitations. Key facts gain an "Overall model test" line. Historical results keep stored text.
- Tests: `test_reporting_*`; two inherited tests that pinned the old presentation were updated
  (`test_a5_teach` AUD10_06 reason cell -> numbered note; `test_research_tools::test_brief_interpretation_and_tsv`).
- Status: fixed pending verification. Reviewer check: longer interpretation text on the result pane.

## Open issues / owner decisions

- None new for owner decisions 1, 3, 4, 5 beyond independent verification. Decision 1: TOSTER copies PowerTOST's
  Owen's Q code, so the campaign has one algorithmic reference lineage (two packages); StatExplore's implementation is
  independent of it.
- ATA candidate-source pilot (`candg.bat`) not run on a pinned commit of this branch (integrator).
- Merge-conflict risk: `export/exporters.py` (A), `gui/result_view.py`, `analysis/interpret.py`, end of
  `reporting.render()`.
