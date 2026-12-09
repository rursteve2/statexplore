# Workstream hist — historical regression and requirements reconciliation (directive 45C.2 section 7)

Branch `b2/hist`, base `dee7c24` (beta.1 evidence snapshot e0e96b7 + version change). Predecessor for red runs: beta.1
build tree c311f9b (`PYTHONPATH` = its `src`). Raw outputs are in the scratch folder `E:\sx_b2_work\hist\` (named
below); reproducible scripts are copied to `docs/v1.4.0-beta.2/hist_materials/`.

Deliverables in this tree:

- `tests/test_b2_hist.py` (80 nodes): controls for the section 7 IDs.
- `tests/test_b2_hist_partial.py` (16 nodes): partial historical references and surviving historical mutants.
- `docs/v1.4.0-beta.2/historical_dispositions.csv`: machine-readable individual dispositions. It has one row per
  evidence item (216 rows) and every field is quoted, so parameterized node ids with commas, spaces or dashes stay
  unambiguous. Columns: `id, source_register_row, disposition_class, evidence_kind, evidence, raw_outcome, notes`.
  Generator: `hist_materials/make_dispositions.py` + `disposition_data.py`. Every existing-node outcome is checked
  against `final_evidence/test_nodes_c311f9b.csv` (or `adapter_nodes_c311f9b.csv`); every new-node outcome is read
  from the green / red JUnit files.
- The beta.1 registers are **not** edited. The 321-row register update belongs to the integrator.

## Production defects found (all P3, each with a red-on-beta.1 test)

| ID | What | Fix | Red on beta.1 | Status |
|---|---|---|---|---|
| B2-HIST-D01 | `core/persistence.clean_stale_temps` stopped at the first stale entry it could not remove (an old folder named `tmp*.sxp.tmp`, a read-only or locked temp), so every other stale temp in that folder was kept forever (AUD4B-12(b) residual; the alpha.3 auditor saw the early exit and called it harmless). | Each entry is judged on its own: a folder is skipped, a failed unlink continues with the next entry. Age and name scope are unchanged. | `test_aud4b_12b_one_undeletable_entry_does_not_stop_the_cleaning`, `test_aud4b_12b_stale_temps_cleaned_only_within_their_age_and_name_scope` | fixed pending verification |
| B2-HIST-D02 | `core/registry.py` C44 (NB2) and C45 (quasi-Poisson) refuse an all-zero count level / cell (the separation pre-check `glm._preflight` runs for every count family), but only C43 declared it. C45 also did not declare "log link only". | One shared limitation `_ZERO_COUNT_REFUSAL` for C43 / C44 / C45; "log link only" added to C45. | `test_aud2_09_count_glm_limitations_name_the_refusals_they_perform[glm_nb2]`, `[glm_quasipoisson]` | fixed pending verification |
| B2-HIST-D03 | **The AUD2-09 correction never took effect.** `_build()` replaced every record's operations with the derived `_surfaces(spec)`, which never set `prediction`. So the GLM `prediction=True` added in 726ba79 was overwritten, and the registry said `prediction: False` for every analysis. That is the exact AUD2-09 finding. `tests/test_w1_01_contracts.py::test_plot_and_code_operations_match_the_builders` asserted `prediction` False for all SPECS (GLMs included), so it pinned the defect. The AUD4A / AUD5 closures read the record source, not the built registry. | `PREDICTION_KEYS` is the builder fact "the ordinary result carries a model-prediction table": the 4 GLMs (Predicted means), lm (Predictions at `predict_at`), logistic, ordinal_reg, multinom_reg and likert_sensitivity. `_surfaces` derives `prediction` from it, like `plot` from `n_plots`. `_build` now refuses a record whose declared prediction operation the builder lacks, so a declaration is never again silently overwritten. The contract test now asserts parity with `PREDICTION_KEYS`. | `test_aud2_09_glm_prediction_operation_is_the_predicted_means_table[*]` (4), `test_aud2_09_prediction_operation_is_exactly_where_a_prediction_table_is_produced[lm, logistic, ordinal_reg, multinom_reg, likert_sensitivity]` | fixed pending verification |

No surface consumes `allows(key, "prediction")`; only the registry and its tests read it. D03 therefore changes
metadata, not behaviour: no typed-record schema, ATA contract, table or number changes. `grep` of `qa/`, `tools/` and
`src/` for `.operations` / `allows(` finds only `core/registry.py`.

**Integrator decision:** `REGISTRY_VERSION` (`"alpha5-dev-5"`) is not bumped here. It is recorded in typed records and
assistant logs. Other workstreams (for example AUD-05 disclosure in C-08) may also change registry metadata, so bump it
once, after the merge, if you want metadata changes to be visible in records.

## Section 7 targeted IDs

Every node below passed on `b2/hist` (`E:\sx_b2_work\hist\green_head.txt` / `green_head.xml`, 96 passed). Beta.1 runs
are in `red_beta1_c311f9b.txt` / `red_beta1.xml`: 14 failed / 82 passed, and every failure is a D01 / D02 / D03 node or
the docstring control. The other controls pin behaviour that was already correct on beta.1. They prove that the
behaviour exists and that the tests discriminate, not that it was broken: each kills its named mutant (table below).

| ID | Change | Tests (`tests/test_b2_hist.py::…`) | Status | Rationale |
|---|---|---|---|---|
| AUD2-09 | registry D02 / D03 | `test_aud2_09_glm_prediction_operation_is_the_predicted_means_table[4]`, `test_aud2_09_prediction_operation_is_false_where_no_prediction_is_produced`, `test_aud2_09_prediction_operation_is_exactly_where_a_prediction_table_is_produced[8]`, `test_aud2_09_glm_estimator_wording_matches_the_likelihood_that_exists[4]`, `test_aud2_09_count_glm_limitations_name_the_refusals_they_perform[3]`, `test_aud2_09_nb2_boundary_limitation_is_the_refusal_rule`, `test_aud2_09_gamma_sample_policy_takes_no_exposure_and_counts_refuse_missing_exposure`, `test_aud2_09_count_outcome_must_be_whole_numbers`, `test_aud2_09_c13_orientation_is_every_pair_later_minus_earlier`, `test_aud2_09_c14_design_limitations_and_bca_scope` | fixed pending verification | Each metadata claim is executed: the prediction table and its "not a prediction interval" note; likelihood vs quasi-likelihood (logLik against statsmodels / an own NB2 formula, typed unavailable criteria, Pearson phi); the count limitations against the executed separation refusal; the C44 boundary rule; the Gamma no-exposure policy and the count missing-exposure refusal; the integer count role; C13 later-minus-earlier contrasts with HC3 SE against statsmodels; the C14 design, BCa scope and the B × n work bound at its exact edge (2000 × 1e5 accepted, 2001 × 1e5 refused before R). |
| AUD3-07 | none | `test_aud3_07_rank_roles_state_exactly_where_ordinal_is_refused[11 key-slot cases]`, `test_aud3_07_c28_reference_maps_to_its_category_position[5]` | verified no change needed | For every C28–C37 role, "ordinal refused" holds exactly where an ordinal variable is refused before R ("is ordinal: a signed-rank test …"): C30, C31 and C37 paired. Every "continuous or ordinal" role runs and states its positions table, and the same configuration treated as continuous always runs. C28 maps codes 0/2/5/9 to positions 1..4 and a between-codes reference to a half position; the counts and p match SciPy on the raw codes. |
| AUD3-06 (partial) | none | existing `tests/test_w1_03_margin.py::test_invalid_configurations_refused_before_r[noninferiority-vars_3-opts3-State which direction]` + `test_aud3_06_noninferiority_direction_has_no_default_and_the_registry_says_so` | verified no change needed | Registry limitation and option default "unstated"; `registry.configured` refuses the unstated variant and maps higher / lower to greater / less; refusal before R with and without the option; margin 0 refused; one-sided p matches SciPy for both directions; the recorded specification gap (no plot against the margins) is true. |
| AUD4A-07 | none | `test_aud4a_07_weak_theta_and_iteration_limit_messages[weak, limit_small_theta, limit_and_weak_large_theta, clean]` | verified no change needed | Four real NB2 fits found by a separate `MASS::glm.nb` search (`hist_materials/nbsearch.R`, output `nbsearch_out.txt`; literal vectors in the test). Weak-theta check present iff SE(θ) > θ, with the numbers it states; iteration-limit check present iff MASS hit the limit; "close to the Poisson limit" iff θ > 100; the clean fit is OK with no messages; all fits accepted (not refused). Theta / SE equal the independent MASS run (rel 1e-5). The historical static check `test_aud6_03_theta_limit_message_is_one_line` is retained. |
| AUD4B-12(b) | D01 | `test_aud4b_12b_stale_temps_cleaned_only_within_their_age_and_name_scope`, `test_aud4b_12b_one_undeletable_entry_does_not_stop_the_cleaning` | fixed pending verification | Through a real `Project.save`: temps older than 24 h are removed. Kept: fresh (in-progress) temps, a temp at 23.5 h, other names (`mytmp…`, `.tmp.keep`, `data.tmp`, `tmpq.sxp`), a sub-folder with the pattern and its content, and the same name in another folder. |
| AUD4B-12(a) / (c) | none | (a) retained `tests/test_w1_09_persistence.py::test_gui_recovery_opens_as_unsaved_and_saving_is_explicit`; (c) retained `tests/test_alpha3_audit2_3.py::test_aud5_04_failed_backup_copy_leaves_no_partial_backup` + new `test_aud4b_12c_a_file_occupying_the_backup_folder_never_blocks_the_save` (the outer branch, previously unexercised) | verified no change needed | (d) concurrent saves: unchanged as declared (ALPHA3_AUDIT5_REPORT.md:70). |
| AUD4B-14 | none | `test_aud4b_14_mixed_design_hf_is_the_lecoutre_epsilon_the_note_names` (+ retained `tests/test_w1_02_anova.py::test_c09_uncorrected_gg_and_hf_side_by_side` for one group) | verified no change needed | Independent NumPy oracle for a 2-group × 3-condition non-spherical design. GG comes from the pooled within-group error SSP on orthonormal contrasts. HF = Lecoutre ((N − g + 1)(k − 1)ε − 2) / ((k − 1)(N − g − (k − 1)ε)); here it differs from the original Huynh–Feldt by more than 0.02 and is below 1. p_HF uses min(ε, 1), for both the within term and the within × between term, and F matches. The display note and the typed-record note both name the Lecoutre-corrected value. With one group the two formulas coincide (retained test). |
| AUD5-07 | none | `test_aud5_07_ill_conditioned_nonconvergence_names_the_cause_and_is_not_refused`, `test_aud5_07_negative_controls_no_hint_without_both_conditions` | verified no change needed | Positive: x = 1e6 + N(0, 1e-3), cond > 1e14, not converged. The hint is shown, the status is WARNING (no refusal) and the estimate agrees with the centred statsmodels fit. Negatives: centred data give no message; an ill-conditioned fit that converged (x = 1e9 + N(0, 1)) is OK with no message; a well-conditioned Gamma fit that did not converge (`hist_materials/nonconv.R`) says "did not converge" without the hint. The criterion stays the existing kappa(qr) > 1e12 combined with non-convergence. |
| AUD6-04 | none | `test_aud6_04_separation_refusal_states_no_count[3]` | verified no change needed | The auditor's minimal A(3) + B(2) case gives exactly the designed sentence, with no count (adverse mutant N11, which restores "separate 30 zero count(s)", fails). `infinite_estimates` returns the flag 1. Decision unchanged: scattered zeros fit. |
| AUD23-03 | docstring only (`tests/test_alpha3_audit22.py:63`) | `test_aud23_03_an_unavailable_interval_keeps_no_limit[9]`, `test_aud23_03_unavailable_without_limits_is_accepted`, `test_aud23_03_invalid_stored_threshold_fails_closed_with_its_reason[11]`, `test_aud23_03_known_thresholds_are_not_reported_as_invalid[3]`, `test_aud23_03_evidence_docstring_states_the_true_red_set` | fixed pending verification (evidence text); controls re-created | **The reviewer's 11 controls (`AUD23_03_controls.json`, `Verify_AUD23_03.py`) were not supplied to the developer.** Equivalent controls are re-created from the AUD23-03 description: (a) mutant B1, "unavailable" keeping `ci_low`, on the genuine 0.9 boot_paired record; (b) mutant P3, the unit-path `cond_max` fail-closed message, for 11 invalid values: the original red set 1.0, 1e-300, True, −1e10; 0 and 1e9, which passed the old code; and 1e12, inf, nan, "1e10", [1e10]. Positive controls: 1e8, 1e10, absent, and unavailable with no limit. The docstring now states the true red set; historical logs are unchanged. The reviewer should re-run its own 11 controls on beta.2. |
| AUD23-05 | disposition text only | — | known open | Owned by the perf workstream (section 8). Disposition: the alpha.3 "now (8a31a62)" column is relabelled as an unpinned working-tree measurement (register_addendum_final.csv; the historical report is unchanged). It is context only, never the acceptance baseline, and stays open until the pinned A4 benchmark of frozen beta.1 against the final beta.2 artifact exists. |

## The 16 register rows without named tests and the historical partial references

All are in `historical_dispositions.csv`. The 16 rows are the 13 defect rows plus 42A-04 / 05 / 06 with crosswalk
`NO_TEST_NAMED`:

| Row | Disposition |
|---|---|
| AUD2-09, AUD3-07, AUD4B-14, AUD5-07, AUD6-04, AUD23-03 | executed regression (new controls above) |
| AUD23-05 | justified successor evidence (relabel) + remaining blocker (pinned A4, perf workstream) |
| W1-AUD-09, AUD4A-05, AUD22-05, 42A-06 | verified documentation / decision (inspected document and line cited) |
| AUD10-06, OWNER-DQ-01, OWNER-DQ-02 | executed regression: the register cell "none" is stale; named beta.1 nodes exist and passed |
| 42A-04 | executed regression (aud23_04 / aud23_02 nodes) + remaining blocker: fresh privacy scan of beta.2 artifacts (integrator) |
| 42A-05 | executed regression (`test_pb_perf` A7-P01 nodes) + remaining blocker: matched section 8 performance evidence (perf) |

Partial references (`historical_rows.csv` HIGH / MEDIUM / NONE):

| Row | Was missing | Disposition |
|---|---|---|
| W1-AUD-14 | C03 Welch record never asserted | `tests/test_b2_hist_partial.py::test_w1_aud_14_welch_record_carries_the_per_group_shapiro_screening` (SciPy Shapiro, C03 kept) |
| AUD2-10 | only absence of aliases | `test_aud2_10_alias_failures_name_the_users_variables[3]` (names present) |
| AUD3-05 | mapping values; C32 / C33 / C35 / C36 | `test_aud3_05_positions_table_states_the_exact_mapping[4]` + the C28 test above |
| AUD3-06, AUD4A-07, AUD4B-12 | see section 7 | above |
| AUD4B-03 | bounded search / fast refusal | `test_aud4b_03_sample_size_search_is_bounded_and_refuses_fast` (counts power evaluations; no wall clock; minimality vs SciPy noncentral t) |
| AUD23-02 | `--release-only` asserted by source order | `test_aud23_02_release_only_path_runs_the_privacy_check_before_zipping[2]` executes `release_artifacts()` on a synthetic dist (leak: stops before any zip; clean: zip produced and scanned; no installer) |
| AUD4B-15, AUD23-01, AUD23-04, A4-L01 | none (HIGH) | existing nodes, beta.1 passed; A4-L01's version table needs the beta.2 entry (ATA workstream) |

## REQ-01..REQ-12 (BETA1-AUD-07)

Exact positive and negative node ids (no globs, no whole-file references) are in `historical_dispositions.csv` (80
rows, ids `REQ-01` … `REQ-12`). They are expanded from the alpha.7 traceability by reading the test bodies; each is
collected at HEAD and passed at c311f9b. Counts (positive / negative): REQ-01 8/4, 02 3/3, 03 4/4, 04 4/5, 05 4/4,
06 4/3, 07 3/3, 08 2/2, 09 2/1, 10 3/2, 11 2/3, 12 4/3.

**Coverage remark:** REQ-09 (view-only zoom / pan / tooltips) has no separate refusal test. Its only negative is the
"nothing changes" assertion block inside `tests/test_a7_studio.py::test_req_08_09_same_payload_comparison_and_view_only_zoom_pan`:
render calls, generation, payload id, saved settings and dirty state are unchanged after zoom, pan and hover. That
block is a real adverse check, but it shares a node with the REQ-08 positive.

## BETA1-AUD-09 stale texts (corrected in the CSV; registers untouched)

- **A7-P01:** the 100k node `tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000` passed in
  29.369 s in the pinned beta.1 suite. The text "passes alone in 1553 s; timed out at 1800 s" is alpha.7 wording.
- **A7-D02:** the correct node is `…null_effect_stays_computable_through_power_only`.
- **WS_PERF_NOTES:9:** it says "~11 s"; the matched measurement is 7.77 / 7.81 / 7.89 s (median 7.81).

## Historical surviving mutants re-anchored on the current source (all killed)

Harness: `hist_materials/mutate.py`. It copies `src`, applies one textual change and runs the named test selection;
per-mutant logs are `E:\sx_b2_work\hist\mut\<name>.txt` and the summary is `hist_materials/mutants_summary.txt`. Two
first-run lines were unclear (a WSL vsock message captured as the last line; a MemoryError under machine memory
pressure); both were re-run and killed.

| Mutant (origin) | Change | Killed by |
|---|---|---|
| M07 (AUD5) | no stale-temp cleaning | `test_aud4b_12b_*` |
| M14 (AUD5) | weak-theta message never shown | `test_aud4a_07_*` |
| M20 (AUD6) | theta-limit message never shown | `test_aud4a_07_*` |
| N12 (AUD7 / AUD8) | "Poisson limit" wording always | `test_aud4a_07_*[limit_small_theta]` |
| M19 (AUD6) | ill-conditioning hint never shown | `test_aud5_07_ill_conditioned_*` |
| M19b (new) | hint always shown | `test_aud5_07_negative_controls_*` |
| N11 (AUD7 / AUD8) | count back in the separation message | `test_aud6_04_*` |
| B1 (AUD23) | "unavailable" may keep `ci_low` | `test_aud23_03_an_unavailable_interval_keeps_no_limit` |
| P3 (AUD23) | invalid `cond_max` falls back to 1e8 | `test_aud23_03_invalid_stored_threshold_*` |
| N05 (AUD7 / AUD8) | Gamma exposure guard off | `test_aud2_09_gamma_sample_policy_*` |
| N06 (AUD7 / AUD8) | non-integer count guard off | `test_aud2_09_count_outcome_must_be_whole_numbers` |
| N07 (AUD7 / AUD8) | LP without time limit | `test_aud7_n07_n08_*` |
| N08 (AUD7 / AUD8) | unsolved (time-limited) LP refuses | `test_aud7_n07_n08_*` |
| N14 (AUD7 / AUD8) | migration-backup `.partial` not unlinked | `test_aud7_n14_*` |
| N19 (AUD7 / AUD8) | one-letter query words dropped | `test_aud7_n19_*` |
| N08 (AUD3 / AUD4A) | between-codes reference mapped to the lower position | `test_aud3_07_c28_*` |
| AUD3-07 | signed-rank accepts ordinal | `test_aud3_07_rank_roles_*` |
| AUD3-05 | position = code | `test_aud3_05_*` |
| W1-AUD-14 | screening for Student only | `test_w1_aud_14_*` |
| AUD4B-03 | linear search | `test_aud4b_03_*` |
| C13 | contrast sign flipped | `test_aud2_09_c13_*` |
| C14 | work bound off | `test_aud2_09_c14_*` |
| D01 / D02 / D03 | each correction reverted | their own tests (and the beta.1 red run) |

Not re-anchored, with reasons:

- AUD8 M03 was killed by AUD8-04. AUD8 M07 is equivalent on Windows.
- AUD8 M09, M11, M12 and M13 / M14 are search and dialog-label mutants. AUD8-04 later added exact result sets for
  every η / ω / χ² spelling (ALPHA3_AUDIT22_REPORT.md:72, "search / recovery mutants killed").
- AUD23 S1 and V5 are equivalent per the AUD23 report.

## Test commands run (all from `E:\sx_b2_hist`, offscreen Qt, real R 4.6.2)

| Command | Result | Raw output |
|---|---|---|
| `tm.bat E:\sx_b2_hist\src … tests\test_b2_hist.py tests\test_b2_hist_partial.py --junitxml=…green_head.xml` | 96 passed | `green_head.txt` / `.xml` |
| same tests, `PYTHONPATH=E:\sx_pb_bld\src` (beta.1 c311f9b; tests run from a scratch copy with the beta.1 conftest / fixtures / build.py) | 14 failed, 82 passed (exactly D01 ×2, D02 ×2, D03 ×9, docstring ×1) | `red_beta1_c311f9b.txt` / `red_beta1.xml` |
| `t_hist.bat` test_w1_01_contracts, test_w1_registry, test_a4_assistant, test_w1_09_persistence, test_alpha3_audit22, test_alpha3_audit1, test_w1_06_effects | 234 passed, 6 skipped (declared "mu exists only for the one-sample test") | `regress1.txt` |
| `t_hist.bat` test_alpha3_audit2_3, test_a4_screening, test_w1_02_typed_more, test_w1_03_typed, test_w1_02_stats, test_w1_08_compare, test_alpha3_audit13, test_w1_05_glm | 230 passed (1 statsmodels FutureWarning in a test-side oracle, known) | `regress2.txt` |
| `t_hist.bat` test_w1_03_gui, test_w1_02_gui, test_a6_gui, test_pb_val, test_w1_02_anova, test_w1_03_margin, test_w1_03_rank, test_w1_04_robust_boot | 180 passed, 1 failed: `test_pb_val.py::test_42a_02_grouped_and_time_gaussian_longitudinal_paths_still_validate[lmm_participant]` raised `MemoryError` under shared-machine memory pressure; it passed when re-run alone (2 passed, `regress3_rerun.txt`). It does not touch the changed code paths. | `regress3.txt`, `regress3_rerun.txt` |
| mutation harness (25 mutants) | 25 / 25 killed | `mut\*.txt`, `hist_materials/mutants_summary.txt` |

The red run uses `STATEXPLORE_R_LIB` = this worktree's `r\library` junction (the same locked library).

## Files and functions touched outside the obvious area (merge risk)

- `src/statexplore/core/registry.py`: `_surfaces` (new `prediction=` argument), `_build` (new parity refusal), new
  `PREDICTION_KEYS` and `_ZERO_COUNT_REFUSAL`, and the C43 / C44 / C45 `limitations`. Other workstreams that edit the
  registry (for example AUD-05 C-08 disclosure) may conflict textually.
- `src/statexplore/core/persistence.py`: `clean_stale_temps` only.
- `tests/test_w1_01_contracts.py::test_plot_and_code_operations_match_the_builders`: the prediction assertion now
  checks parity with `PREDICTION_KEYS` (the old assertion pinned D03).
- `tests/test_alpha3_audit22.py`: one docstring (AUD23-03 evidence text).

## Open items for the integrator / owner

1. Bumping `REGISTRY_VERSION` after merge (metadata changed: D02 / D03): integrator decision.
2. AUD23-03: the reviewer's own 11 controls must be re-run by the reviewer. They were not supplied, and the controls
   here are re-creations.
3. AUD23-05 and 42A-05: perf workstream (section 8).
4. 42A-04: fresh privacy scan of the beta.2 public artifacts (integrator / build).
5. A4-L01: the adapter version table needs the beta.2 entry (ATA workstream).
6. REQ-09: the negative is an assertion block inside a shared node (adequate; listed for the reviewer).
7. Register update (321 rows): use `historical_dispositions.csv`. This workstream does not edit the beta.1 registers.
