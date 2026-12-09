# Executed by make_dispositions.py (functions new_nodes / old_node / doc in scope).
DR = "docs/v1.4.0-beta.1/defect_register_v1.4.0-beta.1.csv"
XW = "final_evidence/register_crosswalk_c311f9b.csv"
HR = "final_evidence/historical_rows.csv"
EX = "executed regression"
DOCD = "verified documentation/decision"
SUCC = "justified successor evidence"
BLOCK = "remaining blocker"
MUT = "docs/v1.4.0-beta.2/WS_HIST_NOTES.md (mutant table)"


def src(i, status, xw, extra=""):
    return f"{DR} {i} ({status}; regression_tests not individually named); {XW} {xw}" + (f"; {HR} {extra}" if extra else "")


# ------------------------------------------------------------------ directive section 7 targeted IDs (16-row set too)
s = src("AUD2-09", "CLOSED", "NO_TEST_NAMED", "confidence NONE")
new_nodes("AUD2-09", s, EX, "test_aud2_09_glm_prediction_operation_is_the_predicted_means_table",
          "GLM prediction operation = Predicted means table (mean-response interval, not a PI); B2-HIST-D03 red on beta.1")
new_nodes("AUD2-09", s, EX, "test_aud2_09_prediction_operation_is_false_where_no_prediction",
          "negative control: lm_robust declares and produces no prediction")
new_nodes("AUD2-09", s, EX, "test_aud2_09_prediction_operation_is_exactly_where",
          "B2-HIST-D03: prediction operation derived from builder prediction tables; executed per key")
new_nodes("AUD2-09", s, EX, "test_aud2_09_glm_estimator_wording",
          "per-family estimator vs likelihood availability (statsmodels / own NB2 formula; unavailable criteria typed)")
new_nodes("AUD2-09", s, EX, "test_aud2_09_count_glm_limitations",
          "C43 / C44 / C45 limitations vs executed separation refusal; B2-HIST-D02 red on beta.1 for C44 / C45")
new_nodes("AUD2-09", s, EX, "test_aud2_09_nb2_boundary_limitation", "C44 boundary rule executed")
new_nodes("AUD2-09", s, EX, "test_aud2_09_gamma_sample_policy", "Gamma sample policy (no exposure) and count missing-exposure refusal; kills AUD7 N05")
new_nodes("AUD2-09", s, EX, "test_aud2_09_count_outcome_must_be_whole_numbers", "count role enforced; kills AUD7 N06")
new_nodes("AUD2-09", s, EX, "test_aud2_09_c13_orientation", "C13 orientation: every pair, later minus earlier, HC3 SE vs statsmodels")
new_nodes("AUD2-09", s, EX, "test_aud2_09_c14_design_limitations", "C14 design, BCa scope, B x n work bound (refused at 2001 x 1e5, accepted at 2000 x 1e5)")

s = src("AUD3-07", "CLOSED", "NO_TEST_NAMED", "confidence NONE")
new_nodes("AUD3-07", s, EX, "test_aud3_07_rank_roles_state_exactly_where_ordinal_is_refused",
          "every C28-C37 role checked against the executed refusal / acceptance of an ordinal variable")
new_nodes("AUD3-07", s, EX, "test_aud3_07_c28_reference_maps", "C28 mapping (codes 0/2/5/9 -> 1..4; between codes -> half positions) vs SciPy binomtest; kills AUD3 N08")

doc("AUD3-06", src("AUD3-06", "CLOSED", "RESOLVED_HIST", "HIGH (direction); NONE (registry limitations)"), EX,
    "node (existing, unchanged)",
    "tests/test_w1_03_margin.py::test_invalid_configurations_refused_before_r[noninferiority-vars_3-opts3-State which direction]",
    "beta.1 c311f9b full suite: passed", "direction half (pre-existing)")
new_nodes("AUD3-06", src("AUD3-06", "CLOSED", "RESOLVED_HIST"), EX, "test_aud3_06_noninferiority_direction",
          "registry limitation 'direction must be stated', unstated variant refused by registry.configured and before R, "
          "margin 0 refused, one-sided p vs SciPy for both directions, recorded spec gap (no plot) true")

s = src("AUD4A-07", "CLOSED", "RESOLVED_HIST", "NONE (SE > theta); MEDIUM-low (iteration limit: static source check only)")
new_nodes("AUD4A-07", s, EX, "test_aud4a_07_weak_theta_and_iteration_limit_messages",
          "real NB2 fits (MASS search): weak theta only, iteration limit at small theta, both at large theta, clean; "
          "kills AUD5 M14, AUD6 M20, AUD7 N12")
old_node("AUD4A-07", s, EX, "tests/test_alpha3_audit2_3.py::test_aud6_03_theta_limit_message_is_one_line",
         "historical static R-source layout check, retained")

s = src("AUD4B-12", "CLOSED", "RESOLVED_HIST", "HIGH (a); MEDIUM (c); NONE (b)")
old_node("AUD4B-12(a)", s, EX, "tests/test_w1_09_persistence.py::test_gui_recovery_opens_as_unsaved_and_saving_is_explicit",
         "(a) recovery copy kept until the recovered work is saved / autosaved (retained control)")
new_nodes("AUD4B-12(b)", s, EX, "test_aud4b_12b_stale_temps", "(b) age (24 h) and name / folder scope; fresh (in-progress) temps, other names, sub-folders, other folders preserved; kills AUD5 M07")
new_nodes("AUD4B-12(b)", s, EX, "test_aud4b_12b_one_undeletable", "B2-HIST-D01 (red on beta.1): one undeletable entry no longer stops the cleaning")
old_node("AUD4B-12(c)", s, EX, "tests/test_alpha3_audit2_3.py::test_aud5_04_failed_backup_copy_leaves_no_partial_backup",
         "(c) inner branch (copy failure) retained")
new_nodes("AUD4B-12(c)", s, EX, "test_aud4b_12c_a_file_occupying", "(c) outer branch: a file occupying the backups folder never blocks the save")
doc("AUD4B-12(d)", s, DOCD, "document", "docs/w1/ALPHA3_AUDIT5_REPORT.md:70 ('(d) unchanged as declared'; 4 threads x 5 saves: final file and all backups valid)",
    "n/a", "concurrent saves: declared behaviour, no correction was made; no executable control added")

s = src("AUD4B-14", "CLOSED", "NO_TEST_NAMED", "confidence NONE")
new_nodes("AUD4B-14", s, EX, "test_aud4b_14_mixed_design_hf",
          "independent NumPy oracle: GG from pooled within-group SSP, HF = Lecoutre (differs from original HF by > 0.02 here), p_HF with min(eps, 1); note and typed record name Lecoutre")
old_node("AUD4B-14", s, EX, "tests/test_w1_02_anova.py::test_c09_uncorrected_gg_and_hf_side_by_side",
         "pure-within design (one group): Lecoutre = original HF; retained")

s = src("AUD5-07", "CLOSED", "NO_TEST_NAMED", "confidence NONE")
new_nodes("AUD5-07", s, EX, "test_aud5_07_ill_conditioned_nonconvergence", "positive: kappa >> 1e12 and not converged -> hint; WARNING not FAILED; estimate vs centred oracle; kills AUD6 M19")
new_nodes("AUD5-07", s, EX, "test_aud5_07_negative_controls", "negatives: centred (no message), ill-conditioned but converged (OK, no message), well-conditioned Gamma non-convergence (no hint)")

s = src("AUD6-04", "CLOSED", "NO_TEST_NAMED", "confidence NONE")
new_nodes("AUD6-04", s, EX, "test_aud6_04_separation_refusal_states_no_count",
          "auditor's minimal case; exact designed sentence, no count; infinite_estimates == 1 (flag); decision unchanged; kills AUD7/AUD8 N11")

s = f"{DR} AUD23-03 (OPEN, regression_tests empty); {XW} NO_TEST_NAMED; register_addendum_final.csv AUD23-03 (reviewer's 11 controls)"
new_nodes("AUD23-03", s, EX, "test_aud23_03_an_unavailable_interval_keeps_no_limit", "mutant B1 re-created (3 rows x ci_low / ci_high / both)")
new_nodes("AUD23-03", s, EX, "test_aud23_03_unavailable_without_limits_is_accepted", "positive control")
new_nodes("AUD23-03", s, EX, "test_aud23_03_invalid_stored_threshold", "mutant P3 re-created: 11 invalid stored cond_max values incl. the original red set 1.0, 1e-300, True, -1e10 and 0, 1e9")
new_nodes("AUD23-03", s, EX, "test_aud23_03_known_thresholds", "positive controls 1e8, 1e10, absent")
new_nodes("AUD23-03", s, DOCD, "test_aud23_03_evidence_docstring", "docstring of tests/test_alpha3_audit22.py::test_aud22_01_a_tampered_threshold_cannot_excuse_a_missing_band corrected (red set 1.0 / 1e-300 / True / -1e10; 0 and 1e9 passed on 07d7365); historical logs unchanged")
doc("AUD23-03", s, BLOCK, "missing external material", "AUD23_03_controls.json / Verify_AUD23_03.py (Priority 45C audit)",
    "not supplied to the developer", "controls re-created from the AUD23-03 description; the reviewer's own 11 controls must be re-run by the reviewer against beta.2 for exact integration")

s = f"{DR} AUD23-05 (OPEN, regression_tests empty); {XW} NO_TEST_NAMED; register_addendum_final.csv AUD23-05 (relabelled)"
doc("AUD23-05", s, SUCC, "document", "docs/v1.4.0-beta.1/final_evidence/register_addendum_final.csv AUD23-05; BETA1_FINAL_EVIDENCE_RECONCILIATION.md section 6",
    "relabel recorded; historical docs/v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md:76 unchanged (immutable)",
    "the alpha.3 column is context only (unpinned working tree), never the acceptance baseline")
doc("AUD23-05", s, BLOCK, "pending measurement", "directive section 8 pinned A4 benchmark (tools/sx_bench140a3.py), frozen beta.1 vs final beta.2 artifact",
    "owned by the perf workstream (not executed here)", "stays OPEN until the matched pinned measurement exists")

# ------------------------------------------------------------------ the rest of the 16 rows without named tests
doc("W1-AUD-09", f"{DR} W1-AUD-09 (CLOSED, 'none (documentation / decision item)'); {XW} NO_TEST_NAMED", DOCD, "document",
    "src/statexplore/core/typed_result.py:417-418 (verify_stored docstring: origin is a recorded claim, not tamper-proof evidence); docs/w1/ALPHA3_LEDGER.md:49; docs/w1/ALPHA3_AUDIT2_REPORT.md:92",
    "inspected at dee7c24 (unchanged in beta.2)", "documentation of a limit of verification; no behaviour to test")
doc("AUD4A-05", f"{DR} AUD4A-05 (CLOSED, 'none (documentation / decision item)'); {XW} NO_TEST_NAMED", DOCD, "document",
    "tests/test_w1_05_glm.py:292 comment (2e-6 is this dataset's bound, not a general accuracy claim); docs/w1/ALPHA3_LEDGER.md:288; docs/w1/ALPHA3_AUDIT5_REPORT.md:64 (CLOSED)",
    "inspected at dee7c24", "wording of a test comment and the ledger; the bound itself is executed by tests/test_w1_05_glm.py")
for n in ("tests/test_a5_teach.py::test_AUD10_06_separate_effect_size_table_displayed_and_exported_without_changing_the_frozen_inventory",
          "tests/test_a5_teach.py::test_AUD10_06_results_without_typed_effects_have_no_effect_table",
          "tests/test_a4_dispositions.py::test_oneway_eta2_interval_is_displayed"):
    old_node("AUD10-06", f"{DR} AUD10-06 (CORRECTED_PENDING_VERIFICATION, 'none (documentation / decision item)'); {XW} NO_TEST_NAMED", EX, n,
             "the register cell is stale: named tests exist (BETA1-AUD-09 class)")
for n in ("tests/test_a5_viz.py::test_ext_a4_19_replay_csv_is_exact_and_the_spreadsheet_copy_is_protected",
          "tests/test_alpha3_audit14.py::test_aud14_03_numbers_and_numeric_labels_untouched_headers_neutralised",
          "tests/test_alpha3_audit14.py::test_aud14_03_plots_csv_labels_neutralised",
          "tests/test_alpha3_audit14.py::test_aud14_03_z27_history_csv_neutralised"):
    old_node("OWNER-DQ-01", f"{DR} OWNER-DQ-01 (CORRECTED_PENDING_VERIFICATION, 'none (documentation / decision item)'); {XW} NO_TEST_NAMED", EX, n,
             "register cell stale: named tests exist")
for n in ("tests/test_a4_dispositions.py::test_text_time_order_warning",):
    old_node("OWNER-DQ-02", f"{DR} OWNER-DQ-02 (CORRECTED_PENDING_VERIFICATION, 'none (documentation / decision item)'); {XW} NO_TEST_NAMED", EX, n,
             "register cell stale: named tests exist (also tests/test_a5_teach.py::test_OWNER_DQ_02_* nodes)")
doc("AUD22-05", f"{DR} AUD22-05 (CLOSED, 'kit KIT_SHA256SUMS / adapter suite 273 OK'); {XW} NO_TEST_NAMED", DOCD, "document",
    "docs/w1/ALPHA3_AUDIT23_REPORT.md:23 (AUD22-05 ATA kit rebuilt: PASS), :102, :242",
    "independent re-audit AUD23: PASS (alpha.3 kit)", "packaging / kit identity item verified by audit; the beta.2 kit is rebuilt and re-verified by the integrator")
doc("42A-04", "docs/v1.4.0-beta.1/requirements_traceability_v1.4.0-beta.1.csv 42A-04 (positive / negative empty); crosswalk NO_TEST_NAMED", EX,
    "node (existing, unchanged)", "tests/test_a6_int.py::test_aud23_04_public_derivatives_are_pinned_and_documented",
    "beta.1 c311f9b full suite: passed", "privacy mapping acknowledged (decision 42A-04); also tests/test_a5_integrity.py::test_aud23_02_* (scan forms)")
doc("42A-04", "docs/v1.4.0-beta.1/requirements_traceability_v1.4.0-beta.1.csv 42A-04", BLOCK, "pending artifact check",
    "fresh privacy scan of the beta.2 public artifacts (directive 42A-04)", "integrator / release step", "cannot be executed before the beta.2 build exists")
doc("42A-05", "docs/v1.4.0-beta.1/requirements_traceability_v1.4.0-beta.1.csv 42A-05 (empty)", EX, "node (existing, unchanged)",
    "tests/test_pb_perf.py::test_a7_p01_direct_rscript_runs_through_source_exactly_once", "beta.1 c311f9b full suite: passed",
    "A7-P01 remediation (no automatic exception); other tests/test_pb_perf.py::test_a7_p01_* nodes passed")
doc("42A-05", "docs/v1.4.0-beta.1/requirements_traceability_v1.4.0-beta.1.csv 42A-05", BLOCK, "pending measurement",
    "directive section 8 matched A4 / performance evidence", "owned by the perf workstream", "no automatic performance exception")
doc("42A-06", "docs/v1.4.0-beta.1/requirements_traceability_v1.4.0-beta.1.csv 42A-06 (empty)", DOCD, "document",
    "docs/RELEASE_NOTES_v1.4.0-beta.1.md:1 (pre-release candidate); directive 45C.2 sections 1 and 10 (Beta.1 HOLD; one consolidated beta.2 candidate)",
    "inspected", "process decision (one candidate for independent qualification); no behaviour to test")

# ------------------------------------------------------------------ historical partial references
s = src("W1-AUD-14", "CLOSED", "RESOLVED_HIST", "HIGH (C02); C03 not separately asserted")
old_node("W1-AUD-14", s, EX, "tests/test_w1_02_ttests.py::test_diagnostics_are_typed_as_screening_not_proof", "C02 half")
new_nodes("W1-AUD-14", s, EX, "test_w1_aud_14_welch_record", "C03 half added; kills a Student-only _group_screening mutant")
s = src("AUD2-10", "CLOSED", "RESOLVED_HIST", "HIGH (absence of aliases only)")
old_node("AUD2-10", s, EX, "tests/test_alpha3_audit2_3.py::test_aud2_02_all_zero_count_level_is_refused", "aliases absent")
new_nodes("AUD2-10", s, EX, "test_aud2_10_alias_failures_name_the_users_variables", "display names present (GLM covariate, GLM factor dummy, lm_robust)")
s = src("AUD3-05", "CLOSED", "RESOLVED_HIST", "MEDIUM (table present; mapping values unchecked)")
old_node("AUD3-05", s, EX, "tests/test_alpha3_audit2_3.py::test_aud3_01_ordinal_sign_test_uses_the_reference_category", "table present")
old_node("AUD3-05", s, EX, "tests/test_alpha3_audit2_3.py::test_aud4a_06_labelled_ordinal_grouping_variable", "grouping variable not ranked")
new_nodes("AUD3-05", s, EX, "test_aud3_05_positions_table_states_the_exact_mapping", "exact code -> position rows for C32 / C33 / C35 / C36; kills a position = code mutant")
s = src("AUD4B-03", "CLOSED", "RESOLVED_HIST", "MEDIUM (minimality only)")
old_node("AUD4B-03", s, EX, "tests/test_w1_07_design.py::test_pf007_every_archived_key", "minimal n preserved")
new_nodes("AUD4B-03", s, EX, "test_aud4b_03_sample_size_search", "bounded evaluations (<= 2 log2(MAX_N) + 6) for the unreachable refusal and an ordinary solve; minimality vs SciPy noncentral t; kills a linear-search mutant")
old_node("AUD4B-15", src("AUD4B-15", "CLOSED", "RESOLVED_HIST", "HIGH"), EX,
         "tests/test_backward_compat.py::test_P_existing_models_are_not_silently_changed", "the correction is this assertion itself")
for n in ("tests/test_a5_integrity.py::test_aud23_01_shipped_evidence_xml_parses_and_manifests_verify",
          "tests/test_a5_integrity.py::test_aud23_01_sanitizer_makes_valid_derivatives_and_keeps_original_hashes"):
    old_node("AUD23-01", f"{DR} AUD23-01 (CORRECTED_PENDING_VERIFICATION, regression_tests empty); {XW} RESOLVED_HIST (HIGH)", EX, n)
s = f"{DR} AUD23-02 (CORRECTED_PENDING_VERIFICATION, regression_tests empty); {XW} RESOLVED_HIST (HIGH scan forms; MEDIUM --release-only: source-text assertion)"
old_node("AUD23-02", s, EX, "tests/test_a5_integrity.py::test_aud23_02_privacy_check_clean_tree_and_release_only_runs_it", "source-order assertion (retained)")
new_nodes("AUD23-02", s, EX, "test_aud23_02_release_only_path_runs_the_privacy_check", "release_artifacts() executed on a synthetic dist: leak stops before any zip; clean dist zipped and the zip scanned")
for n in ("tests/test_a6_int.py::test_aud23_04_public_derivatives_are_pinned_and_documented",
          "tests/test_a6_int.py::test_aud23_04_no_user_folder_name_remains_in_any_form",
          "tests/test_a6_int.py::test_aud23_04_archive_derivative_keeps_structure_and_its_checksums_verify",
          "tests/test_a6_int.py::test_aud23_04_sanitizer_is_equal_length_and_refuses_other_forms"):
    old_node("AUD23-04", f"{DR} AUD23-04 (CORRECTED_PENDING_VERIFICATION, regression_tests empty); {XW} RESOLVED_HIST (HIGH)", EX, n)
doc("A4-L01", f"{DR} A4-L01 (CLOSED, regression_tests empty); {XW} RESOLVED_HIST (HIGH)", EX, "node (adapter suite)",
    "qa/ata_adapter/tests/test_x18.py::Pure18::test_versions", "beta.1 configured adapter run: passed",
    "also ::Pure18::test_expected_version_table (passed); the version table needs the beta.2 entry (ATA workstream)")

# ------------------------------------------------------------------ BETA1-AUD-09 stale texts (corrected here, registers untouched)
doc("A7-P01", f"{DR} A7-P01 regression_tests ('passes alone in 1553 s; timed out at 1800 s in the pinned full suite')", DOCD,
    "node (existing, unchanged)", "tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000",
    "beta.1 c311f9b full suite: passed (29.369 s)", "stale alpha.7 wording; corrected text: passed in 29.369 s in the pinned beta.1 suite (with the A7-P01 launcher); tests/test_pb_perf.py::test_a7_p01_* passed")
doc("A7-D02", f"{DR} A7-D02 regression_tests (cites ...through_power, truncated)", DOCD, "node (existing, unchanged)",
    "tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_through_power_only", "beta.1 c311f9b full suite: passed",
    "corrected node name")
doc("WS_PERF_NOTES", "docs/v1.4.0-beta.1/WS_PERF_NOTES.md:9 ('~11 s')", DOCD, "document",
    "docs/v1.4.0-beta.1/WS_PERF_NOTES.md:51,57; docs/RELEASE_NOTES_v1.4.0-beta.1.md:72; docs/v1.4.0-beta.1/EVIDENCE.md:49",
    "matched measurement 7.77 / 7.81 / 7.89 s (median 7.81)", "corrected value; the historical file stays unchanged")

# ------------------------------------------------------------------ new beta.2 defects found by this workstream
doc("B2-HIST-D01", "new (beta.2 hist); residual of AUD4B-12(b)", EX, "node (new beta.2 control)",
    "tests/test_b2_hist.py::test_aud4b_12b_one_undeletable_entry_does_not_stop_the_cleaning",
    "beta.1 c311f9b src: failed; beta.2: passed", "P3 recovery hygiene: one undeletable stale entry stopped all cleaning; fixed in core/persistence.py")
doc("B2-HIST-D02", "new (beta.2 hist); residual of AUD2-09", EX, "node (new beta.2 control)",
    "tests/test_b2_hist.py::test_aud2_09_count_glm_limitations_name_the_refusals_they_perform[glm_nb2]",
    "beta.1 c311f9b src: failed; beta.2: passed", "P3 registry honesty: C44 / C45 refused all-zero levels without declaring it; core/registry.py limitations")
doc("B2-HIST-D03", "new (beta.2 hist); AUD2-09 correction never effective", EX, "node (new beta.2 control)",
    "tests/test_b2_hist.py::test_aud2_09_glm_prediction_operation_is_the_predicted_means_table[glm_poisson]",
    "beta.1 c311f9b src: failed; beta.2: passed", "P3 registry honesty: _surfaces overwrote every declared prediction operation with False; tests/test_w1_01_contracts.py had pinned the defect and is updated")
