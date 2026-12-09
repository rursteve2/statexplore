# Beta.3 workstream c23 — request decision 3, C23 standardized residuals

Branch `b3/c23` (base `dev/beta3` c87f3f9). Commits: `78eeac9` (code + tests), `da55f0e` (genuine 0.11 fixture,
fingerprints, schema tests), followed by this note. Scratch evidence: `E:\sx_b3_work\c23\`.

## Requirement

Owner request, decision 3: "implement the original standardized residual requirement. Explicitly label adjusted
standardized Pearson residuals and distinguish them from ordinary Pearson residuals; verify against native R
chisq.test()$stdres and independent formula, 2x2/r×c, category orientation, sparse/zero cells and margins. Preserve
existing statistics, typed legacy adapters, export/replay and historical records."
Source: Rev4 Milestone A draft L77 (C23 outputs: "Observed/expected counts, standardized residuals, V…") and the
Teaching and Reporting Library rev1 C23 card ("Cramér V/Phi, justified CI; standardized residuals"). Beta.2 recorded
this as the "Remaining C23 gap" (`docs/v1.4.0-beta.2/WS_STAT_NOTES.md`).

## Contract check before changing an inherited analysis

- Accepted ATA contracts (`qa/ata_adapter/reference/contracts/*.csv`, builders, x14 expected files): no case for
  `assoc_table` / chi-square independence / Cramer's V. The only "pearson_chisq" rows are GLM model-fit rows
  (ATA-110/111). No frozen `table_inventory` covers this analysis.
- Acceptance kit (`src/statexplore/acceptance/cases_b2.py::_d01`): looks the assoc tables up by NAME ("Test of
  independence"); an appended table does not affect it. No other kit case uses `assoc_table`.
- Tests that look up assoc tables by name (`test_b2_stat`, `test_association`, `test_b2_fix`, key facts): unaffected.
- The typed-record layout IS frozen by the versioning rule (ALPHA3-AUD18-01: `layout_fingerprints.json`,
  `test_alpha3_audit16/18`): adding residuals to the C23 record (and an explicit "not recorded" to historical C23
  records) is a layout change, so it got a new schema version (0.11) per that rule, never an edit of the 0.10 entry.

## What changed (files)

1. `src/statexplore/analysis/builders.py` — `ADJ_RESID_TABLE`, `ADJ_RESID_R`; `_assoc_table` appends ONE table
   "Adjusted standardized residuals (Pearson)" AFTER the four existing tables (names, order, columns and values of the
   existing tables unchanged — proven against the genuine beta.2 records). Values: `stats::chisq.test(sx_tab,
   correct = FALSE)$stdres` on the same observed-categories table as the test; every run checks them against the closed
   form (O - E) / sqrt(E (1 - row_i/n)(1 - col_j/n)) (rel 1e-10, else `stop()`); a non-finite cell becomes NA with a
   counted note ("undefined … shown as missing, not 0"). Rows / columns = the contingency table's. Table note names the
   quantity, the R call, states they are NOT the ordinary Pearson residuals (O - E)/sqrt(E) (not shown), that the
   continuity correction does not change them, and that cell-wise values are not multiplicity-adjusted.
2. `src/statexplore/core/typed_adapters.py` — `_adjusted_residuals` + `_assoc_table`: the record gets
   `descriptives.adjusted_residuals` {quantity, formula, native_call, distinct_from, continuity_correction, rows,
   columns, status, values, unavailable, reason}. Status `recorded` (values typed from the stored table; orientation
   must equal the contingency table's; each value must match the stored counts' closed form within rel 1e-9, else
   TypedResultError; an undefined cell must be stored missing and is listed in `unavailable` with a reason; a stored 0 /
   number there is refused) or `not_recorded` for a result without the table: values None, reason "not recorded in this
   historical result (computed before StatExplore 1.4.0-beta.3); not recomputed". Nothing is recomputed into a record.
3. `src/statexplore/core/typed_result.py` — `TYPED_SCHEMA = 0.11-provisional`, `SCHEMA_010` readable with an explicit
   reader `_as_schema_010` (drops only `descriptives.adjusted_residuals` of assoc_table records); `verify_stored`
   refuses (a) a non-0.11 record for a result that has the residual table ("that version had no reader for them (C23)"),
   (b) an assoc_table / assoc_2x2 record labelled older than 0.10 (those versions had no adapter); 0.10 records are
   derived platform-independently like 0.11 (not with the libm path of ≤ 0.9) and keep the 0.10 PI-screen rule.
   `_METADATA`: the residual block's descriptive texts are metadata (current wording shown), status / values /
   orientation / undefined cells are compared facts.
4. `src/statexplore/analysis/reporting.py` — `adjusted_residual_lines(typed)`: the Results section states, from the
   TYPED RECORD (not the formatted table), "Cell residuals: adjusted standardized Pearson residuals … not the ordinary
   Pearson residuals …; largest in absolute value X (row, column; cell-wise, not adjusted for multiplicity)", or, for a
   historical result, "Cell residuals: not recorded in this historical result …". Numbers via `fmt_number`.
5. Tests / fixtures: `tests/test_b3_c23.py` (new); `tests/fixtures/a3/r78eeac9/` (generator + genuine 0.11 records of
   every typed kind written at fit time by a `git archive 78eeac9` export: 48 fde7ec8 jobs + the 5 ee01adb association
   jobs + a sparse 3 x 4; SHA-256 `5cb1183f…21b3`); `layout_fingerprints.json` + 0.11 entry (recorded with the export by
   `make_layout_fingerprints.py`; vs 0.10 exactly the four assoc_table cases changed, one case added); version tables
   in `test_alpha3_audit16.py` (0.11 fingerprint of its corpus = the 0.10 value, no assoc cases there),
   `test_alpha3_audit18.py` (0.10 → fde7ec8 + ee01adb fixtures, 0.11 → 78eeac9), `test_a6_int.py` (the EXT-A5-03 tests
   now name `SCHEMA_010` where they meant the 0.10 version). No historical fixture byte changed (SHA-pinned).

Not changed: registry entries / REGISTRY_VERSION (config ids and test identities of stored records unchanged), the EDA
cross-tabulation (`analysis/eda.py::crosstab`, not the C23 production key; it shows no residuals), teaching cards
(Rev4 text, already says "standardized residuals"), assoc_2x2 (C27), the exporter.

## Decisions taken (documented, within the request)

- Shown: adjusted standardized residuals only. Ordinary Pearson residuals are NOT shown; the label, the table note, the
  typed record (`distinct_from`) and the report line name the difference explicitly. Showing both side by side was
  judged a discretionary addition and a source of confusion; the tests prove the values are the adjusted ones (they
  differ from (O - E)/sqrt(E) and equal R's `$stdres`).
- Every assoc_table request (chisq, chisq_yates, fisher, fisher_mc) reports them: they describe the table, not the
  test. Yates: R's `$stdres` is computed from E only — identical with `correct = TRUE` (fresh-R check in every
  parametrised case and app equality chisq vs chisq_yates vs fisher_mc on a 2 x 2).
- Zero margins: the existing rule omits categories with no complete rows, so with ≥ 2 rows and ≥ 2 columns every shown
  residual is defined (1 - row/n > 0, E > 0). Native R on an unreduced table with an empty row gives NaN (positive
  control in the tests); the app never shows that row. Defensive path (builder + adapter): undefined → missing with a
  stated reason, never 0, never silent NaN.
- Weights: the analysis has no weight role/option (survey-weighted association is C46 `svychisq`); missing values:
  complete cases on both variables (existing rule), residuals are those of the complete-case table.
- Export / replay: the exported bundle is the stored builder script, which recomputes and self-checks the residuals
  (closed form vs `$stdres`); the replay test runs the exported bundle in fresh R and compares with the stored table.
  The exporter's generic `results_check` (n / logLik / AIC / BIC) does not apply to this analysis and was not extended.

## Tests (exact node ids) and evidence

`tests/test_b3_c23.py` (30 tests):
- `test_c23_adjusted_residuals_vs_native_r_and_formula[{2x2,3x4,2x2_zero_cell,3x4_sparse_zero_cells}-{chisq,chisq_yates,fisher}]`
  (12): app vs fresh `Rscript` `chisq.test(correct=FALSE)$stdres` rel 1e-12, vs numpy closed form rel 1e-10, R stdres
  with default correction identical, distinct from Pearson residuals, label/note, table inventory = existing four + new.
- `test_c23_yates_request_gives_the_same_residuals_as_pearson`, `test_c23_fisher_mc_rxc_reports_the_residuals_of_the_table`
- `test_c23_category_orientation_permutes_and_transposes` (renamed / reordered categories → permuted matrix; swapped
  roles → transpose; typed rows/columns follow)
- `test_c23_zero_margin_category_is_omitted_and_never_a_zero_or_nan_residual`,
  `test_c23_builder_guard_turns_an_undefined_cell_into_a_stated_missing_value`,
  `test_c23_typed_undefined_cells_are_unavailable_with_reason_and_a_stored_zero_is_refused`,
  `test_c23_no_weights_option_and_complete_cases`
- `test_c23_typed_record_equals_table_and_reads_as_stored` (exact equality, edited record refused, 0.10 relabel
  refused, report line)
- `test_c23_export_bundle_replays_the_residuals_in_fresh_r` (project export {"R"} with data consent, fresh Rscript,
  rel 1e-12; `typed_results.json` carries the values)
- `test_c23_generated_script_parses_in_r[chisq|chisq_yates|fisher|fisher_mc]`
- `test_c23_historical_beta2_records_unchanged_read_as_not_recorded` (genuine ee01adb 0.10 records, SHA-pinned:
  stored record not rewritten, other facts identical, `not_recorded` + reason, report says so, forged 0.10 residuals
  refused), `test_c23_every_other_historical_record_reads_as_stored` (fde7ec8), `test_c23_older_schema_cannot_claim_an_association_kind`
- `test_c23_schema_011_changes_only_the_assoc_table_layout`,
  `test_c23_existing_statistics_identical_to_genuine_beta2_results` (same data as ee01adb: every beta.2 table
  identical in all four request variants, including the seeded Monte Carlo p)

Red on beta.2 (`E:\sx_b2_bld`, PYTHONPATH = beta.2 src + beta.2 tests helpers): **30 failed, 0 passed**
(`E:\sx_b3_work\c23\red\red_on_beta2.out`, the same 30 tests; the residual tests fail on the missing table / `ADJ_RESID_R`; the historical-reader
tests fail on the missing 0.10 reader `SCHEMA_010`, i.e. they are guards of the new version, not of a beta.2 defect).
Green: `E:\sx_b3_work\c23\run2.out` (`test_b3_c23` + audit16 + audit18 + a6_int: 91 passed) and the regression runs
below. Fresh-R probe of R behaviour (Yates independence, NaN on a zero margin): `E:\sx_b3_work\c23\probe.out`.
Fixture generation log: `E:\sx_b3_work\c23\gen.out` (imports from the export `exp78e\src`).

Regression runs (existing files covering the changed modules): see the final section.

## Status

| Item | Status | Rationale |
|---|---|---|
| C23 adjusted standardized Pearson residuals | fixed pending verification | Table + typed record (0.11) + report line; verified vs fresh native R and closed form, 2x2 / r x c, orientation, sparse / zero cells, zero margins, missing values, export replay; historical records read as "not recorded" without recomputation. |
| Typed schema bump 0.10 → 0.11 | fixed pending verification | Required by the enforced versioning rule; explicit 0.10 reader; genuine 0.11 fixture; only assoc_table layouts changed. |

## Functions touched outside the obvious area (merge risk)

- `core/typed_result.py`: `TYPED_SCHEMA`, `READABLE_SCHEMAS`, `verify_stored`, `schema_projections`, `_METADATA`
  (+ `SCHEMA_010`, `_KINDS_010`, `_has_adjusted_residuals`, `_as_schema_010`). **Any other workstream that changes a
  typed-record layout (e.g. d03 adding convergence fields to multinom records) must build on 0.11 and bump to 0.12
  with its own reader, fixture and fingerprints — not reuse 0.11.** Two parallel bumps to 0.11 would conflict.
- `tests/fixtures/a3/layout_fingerprints.json` (0.11 entry), `tests/test_alpha3_audit16.py`, `test_alpha3_audit18.py`,
  `test_a6_int.py` (version tables only).
- `analysis/reporting.py::_results` (one extra line source; other kinds unaffected: no `adjusted_residuals`).
- The genuine 0.11 fixture contains multinom / every other kind as fitted by 78eeac9 (= beta.2 fitting). If d03
  changes multinom fitting but not the typed layout, the stored records still verify (verification derives from the
  stored result, it does not refit).

## Suggested frozen-portable acceptance kit checks (integrator writes them)

1. `B3.c23.stdres_rxc`: assoc_table chisq on a fixed 3 x 4 table (e.g. [[12,5,9,4],[7,11,6,10],[3,8,14,6]]): table
   "Adjusted standardized residuals (Pearson)" equals fresh-R `chisq.test(m, correct = FALSE)$stdres` (rel 1e-12) and
   an exact-rational / Python closed form (rel 1e-10); label and note contain "NOT the ordinary Pearson residuals".
2. `B3.c23.stdres_2x2_yates`: 2 x 2 with chisq_yates and fisher_mc: residuals identical to chisq; zero-cell 2 x 2
   [[0,20],[6,14]] vs fresh R.
3. `B3.c23.orientation`: swapped row/column roles give the transposed matrix; renamed categories the permuted one.
4. `B3.c23.zero_margin`: a category present only with a missing partner is omitted; no NA / 0 residual is shown.
5. `B3.c23.typed`: new result's typed record (schema 0.11) carries `adjusted_residuals.status = recorded` with values
   identical to the table and reads back after save / reopen; an embedded genuine beta.2 (0.10) assoc_table record
   reads as stored with `status = not_recorded`, values None.
6. `B3.c23.replay`: export bundle of an assoc_table result run in the frozen R: residual table reproduced (rel 1e-12).
7. Note: kit text `A6.typed.round_trip` says "schema 0.10" in its description while comparing with `tr.TYPED_SCHEMA`
   (now 0.11): the check still passes; its wording is stale (integrator).

## Regression runs on b3/c23 (Windows venv, real R 4.6.2, one pytest at a time; raw outputs in `E:\sx_b3_work\c23\`)

- `regA.out`: test_w1_01_contracts, w1_02_stats, w1_02_ttests, w1_02_typed_more, w1_03_typed, w1_06_effects,
  w1_07_assessment, w1_08_key_facts, w1_08_reporting, w1_registry, alpha3_audit1/9/10/11/12/13/14/15/16/17/18/22/2_3,
  a6_int, b2_hist, b2_hist_partial, alpha3_ata_x14_fixes: **712 passed, 6 skipped** (the 6 = declared W1 design skips).
- `regB.out`: test_b3_c23, association, b2_stat, b2_fix, a4_assistant, a5_teach, a6_tch_c56, a6_tch_report, a7_teach,
  research_tools, pb_iso, a5_integrity, export, backward_compat, eda_categorical: **804 passed**.
- `regC.out`: test_b2_stat_multinom, a7_acceptance, v13, v132: **87 passed, 1 xfailed** (the strict D03 xfail, owned by d03).
- Full suite, configured ATA and the acceptance kit were not run here (integrator).
