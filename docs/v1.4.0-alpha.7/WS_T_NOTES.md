# Alpha.7 workstream T: Research Design boundaries, RM / mixed ANOVA cell descriptives, REQ-12 / decision 1 preserve

Branch `a7/teach`. Tests: `tests/test_a7_teach.py` (400 tests; 327 fail on the alpha.6 source, all pass now).

## EXT-A3-07 (P2): checked public boundaries of the Research Design engines

- Cause: `design.power.power()` (and `recruitment`, `recruited_arms`, `cluster`, `n2_of`; in `design.equivalence`
  `power`, `curve`, `recruitment`, `df_se`, `n2_of`, `tost_power`, `noninf_power`) never checked the specification:
  effect inf -> 1.0, effect True -> 0.9986, effect "0.5" / None / complex -> TypeError, attrition True ->
  ZeroDivisionError, icc inf / 10**400 -> OverflowError, an explicit effect outside the domain (r = 2, p = 1.5) ->
  ValueError, an explicit effect 1e300 -> 1.0; equivalence diff inf -> 0.0 and sd nan -> a curve of zeros.
- Changed: `src/statexplore/design/power.py`, `src/statexplore/design/equivalence.py`.
  - One shared boundary per engine, `_checked(spec, plan=...)`, at the START of every public entry (before any
    arithmetic): wrong class refused; `plan=True` (solve_n, mde, curve, report, r_code) = `validate()`;
    `plan=False` (power, counts, cluster, n2_of, planned_n, prop_expected_counts / prop_domain_problem, equivalence
    labels / notes / df_se) = new `check_domain()`: types (bool, str, None, complex, arrays refused), finiteness,
    integers too large for a float, and the ranges where the model is computable.
  - `validate()` = `check_domain()` + "an effect to detect" (unchanged messages). The null effect (0 / p1 = p0; for
    mean designs a difference on or outside a margin) stays COMPUTABLE through `power()`, so null / type I error checks,
    curves and the MDE brackets are preserved; planning entries still refuse it.
  - An explicit `effect` argument of `power()` is checked against the design's domain and the public magnitude bound
    (EFFECT_MAX). Internal loops (solve_n, mde brackets, curve, report) use the private `_power_at()`, which keeps the
    alpha.6 MDE bracket growth (it may probe beyond EFFECT_MAX exactly as before).
  - `_controlled` decorator on every public entry: any remaining arithmetic exception becomes a DesignError with a
    reason (safety net; validation happens first).
  - Equivalence kernels `tost_power` / `noninf_power` check their numeric arguments (`_kernel_args`) and direction.
  - Null-case correctness found by the new tests: SciPy's `ncf.sf` returns -0.95 at noncentrality 0, so power at
    f = 0 / f^2 = 0 (ANOVA, regression) now uses the central F, and w = 0 (chi-square) the central chi-square (exact
    identity; only lambda = 0 is affected).
- Valid values unchanged: 108 reports / power values (all 10 designs + 5 mean designs; minimal n, power, MDE, curve,
  counts, clusters and the full generated R script) compared with the alpha.6 engine: 0 differences (repr / JSON
  equality). Pinned in `test_ext_a3_07_valid_reference_values_unchanged_bit_for_bit`; the A6-MEQ-1 PowerTOST / TOSTER
  grids and the kit checks `A6.design.*`, `A6.equiv.power` pass.
- Tests: `test_ext_a3_07_every_public_entry_refuses_invalid_spec_fields` (13 field cases x 12 invalid values x 12
  entries), `..._explicit_effect_checked_before_arithmetic`, `..._sizes_checked_on_every_entry`,
  `..._size_below_the_design_minimum_refused`, `..._non_spec_objects_and_wrong_spec_class_refused`,
  `..._null_effect_stays_computable_through_power_only`, `..._valid_reference_values_unchanged_bit_for_bit`,
  `..._mean_equivalence_*` (fields x entries, kernels, null side computable / planning refused),
  `..._generated_code_route_refuses_before_writing_a_script`, `..._ui_calculate_click_shows_controlled_refusal`
  (real `qtbot.mouseClick` on Calculate with 7 invalid specifications: "Not calculated", no stale result, R code /
  copy disabled).
- UI note: the page's spin boxes cannot produce these values; the UI route is tested by substituting the page's
  `spec()` and clicking the real button. The page's own handler already caught DesignError only; every engine failure
  now is one.
- Status: fixed pending verification.

## ANOVA-GROUPS gap (directive section 2): observed cell descriptives for repeated-measures / mixed ANOVA

- Changed: `analysis/builders.py` (`_rm_cell_desc_lines`, called at the end of `_anova_rm` for `anova_rm` and
  `anova_mixed`), `analysis/effect_table.py` (`group_tables` also reads `values$cell_descriptives`),
  `analysis/reporting.py` (`group_desc_lines` writes "n = k participants (m observations)" for cell blocks; the
  one-way / factorial / ANCOVA / Welch lines are unchanged).
- New supplementary block `values$cell_descriptives`: one table "Cell descriptives (observed): participants per cell",
  every cell of within x between factors (first factor slowest), columns
  `<factors>, n_participants, n_observations, mean, sd, se, ci_low, ci_high`, computed in R from the rows of the
  participants afex actually analysed (`sx_fit$data$wide` ids; participants missing a within cell are excluded).
  Cells without analysed participants are listed in the note, not shown.
- Rule (in the table note): each participant contributes ONE value per cell (their row, or the mean of their rows in
  that cell, as afex aggregates); mean and SD across participants, SE = SD / sqrt(n_participants), t interval with
  n_participants - 1 df. That is an ordinary one-sample interval for that cell's mean ON ITS OWN (participants are
  independent). The note states that the cells share participants, so the intervals ignore the within-participant
  correlation and must not be used to compare cells (use the within-subject tests / pairwise comparisons). Replicate
  rows are disclosed (n_observations > n_participants). Observed means are labelled as not model-based; EMMs and their
  model SEs stay in the existing "Estimated marginal means" tables.
- Shape: no inherited table changed or added to `result.tables` (no ATA contract / kit case covers RM / mixed ANOVA;
  checked `qa/ata_adapter/reference/contracts`, `src/statexplore/acceptance`). Typed records read only named
  supplement keys, so their layout is unchanged (layout-fingerprint tests pass). The block reaches the display
  (unheaded, before the headed tables), xlsx ("<id> groups" sheet), docx, Copy tables and the report (Key facts and
  Results, every level / style) through the EXT-A5-04 block path.
- Verification: fresh Rscript oracle (`aggregate` / `tapply` on the participants the ORACLE selects as complete) and
  pandas, rel 1e-10: one within factor with an excluded participant, two within factors with replicate rows, mixed
  design with unbalanced groups (5 / 7) and an exclusion; plus a direct SciPy t interval.
- Tests: `test_anova_rm_cells_one_within_factor_excluded_participant_matches_r`,
  `test_anova_rm_cells_two_within_factors_with_replicate_rows_matches_r`, `test_anova_mixed_cells_unbalanced_groups_match_r`,
  `test_anova_rm_cells_reach_display_export_clipboard_and_report`,
  `test_anova_cell_block_reader_keeps_oneway_group_block_and_skips_malformed`.
- Status: fixed pending verification. Not done: no per-factor marginal (averaged over the other factor) observed
  table for RM designs (cells only); results fitted before alpha.7 show no cell block (stored results are not refitted).

## REQ-12 (proportion MDE eligibility, approximation limits, native replay, refusals) and owner decision 1 (mean TOST / NI)

- Preserve check only. `tests/test_a6_tch.py` (owner decisions 1 and 5 incl. the native Rscript replays and the
  A6-MEQ-1 grids), `test_a6_tch_mixed.py`, `test_a6_tch_c56.py`, `test_a6_tch_report.py`, `tests/test_a5_teach.py`,
  `test_w1_07_design.py`, `test_w1_08_code_views.py`: all pass on this branch; no regression, no change needed.
- The proportion MDE / domain code path is unchanged except that its public helpers now check their arguments
  (`prop_expected_counts` refuses non-proportion designs and p outside (0, 1)). Report and R script bytes unchanged.
- Status: fixed pending verification (no new defect found).

## Test runs (Windows venv, R 4.6.2)

- `tests/test_a7_teach.py`: 400 passed (alpha.6 source: 327 failed, 73 passed).
- `test_w1_07_design, test_a6_tch, test_a6_tch_mixed, test_a6_tch_c56, test_a6_tch_report, test_a5_teach,
  test_w1_08_code_views`: 284 passed.
- `test_w1_02_anova, test_alpha3_audit10/12/13/15/16/18, test_alpha3_audit2_3`: 219 passed.
- `test_a4_assistant, test_a6_ata, test_alpha3_ata_x14_fixes, test_w1_02_stats, test_w1_06_effects,
  test_w1_07_assessment, test_w1_registry`: 236 passed, 1 skipped (ATA portable not set).
- `test_analyses, test_a6_int, test_research_tools`: 70 passed.
- Kit functions `cases_a6._design` / `_equiv` run directly: A6.design.invalid_numbers, A6.design.prop_mde_domain,
  A6.equiv.power PASS.

## Open issues / owner decisions

- None requiring an owner decision. Capability register row ANOVA-GROUPS ("Not for repeated-measures / mixed ANOVA")
  needs updating by the integrator.
- Merge-conflict risk: `analysis/reporting.py` (`group_desc_lines`), `analysis/effect_table.py` (`group_tables`),
  `analysis/builders.py` (end of `_anova_rm`).
- Real-display GUI check of the Research Design refusal and of the RM cell block is for the reviewer.
