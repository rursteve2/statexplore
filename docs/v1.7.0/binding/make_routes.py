"""Builds docs/v1.7.0/binding/ROUTES_v1.7.0.csv - the v1.7.0 CFA / SEM route roster (the v1.6.0 binding pattern:
route id, family, configuration, estimand, implementation, reference, disposition, refusal id, GUI surface, tracker
rows, test ids), written from the LIVE code for its refusal rows (never hand-edited). The v1.6.0 ROUTE_ROSTER.csv and
capability register are historical records and do not grow; SEM refusal ids live in analysis/sem/refusals.py.

Rows:
* IMPLEMENT: a supported route (positive case + negative control in the named tests);
* CONDITIONAL: offered only under stated conditions (gate), refused otherwise with the named id;
* REFUSE_WITH_REASON: one row per declared SEM refusal id (analysis.sem.refusals.definitions()), with its reason,
  supported alternative and the tests that assert the id (found by searching tests/test_v170_*.py for the literal id).
Run with the application's Python from the repository root:  python docs/v1.7.0/binding/make_routes.py [--check]
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent / "ROUTES_v1.7.0.csv"
COLUMNS = ["route_id", "family", "configuration", "estimand", "implementation", "reference", "disposition",
           "refusal_id", "gui_surface", "tracker_rows", "test_ids"]
PAGE = "CFA / SEM workspace (gui/sem/page.py)"

# (route_id, family, configuration, estimand, implementation, reference, disposition, refusal_id, gui, tracker, tests)
ROUTES = [
    ("sem.cfa.ml", "CFA", "continuous indicators, ML, listwise or FIML, marker or unit-variance scaling",
     "loadings, factor (co)variances, residual variances, intercepts; fit with named variants",
     "analysis/sem/engine.py + estimators.py (PLAN predeclared ML options, DEV-170-01 optimizer pin)",
     "independent oracle b02 (1e-6 / 1e-6 rel)", "IMPLEMENT", "", PAGE, "B02",
     "test_v170_cfa_oracle::test_B02_ml_estimates_se_ci_std_fit; test_v170_cfa_oracle::test_B02_two_group_ml_fits; "
     "test_v170_cfa_routes::test_B02_reporting_variants_likelihood_and_specification"),
    ("sem.cfa.mlr", "CFA", "continuous indicators, MLR (robust Huber-White SE, Yuan-Bentler mplus scaled test)",
     "as ML with robust SE and scaled fit", "estimators.py MLR", "independent oracle b02 lavaan_yb_mplus (DEV-170-03)",
     "IMPLEMENT", "", PAGE, "B02",
     "test_v170_cfa_oracle::test_B02_mlr_robust_se_and_standard_fit; "
     "test_v170_cfa_oracle::test_B02_mlr_scaled_test_vs_corrected_oracle_variant"),
    ("sem.cfa.fiml", "CFA", "ML / MLR with missing = fiml (MAR; fixed.x rule of the preflight)",
     "as ML on all usable rows", "estimators.py missing map, preflight.py FIML rule",
     "independent oracle b03 (N 1080 listwise, 1200 FIML)", "IMPLEMENT", "", PAGE, "B03",
     "test_v170_cfa_oracle::test_B03_missing_listwise_1080_and_fiml_1200; test_v170_cfa_oracle::test_B03_mlr_fiml_robust_se; "
     "test_v170_sem_infra::test_PRE_missing_fixture_counts_listwise_and_fiml"),
    ("sem.cfa.wlsmv", "CFA", "ordered indicators, WLSMV (DWLS, robust.sem, scaled.shifted), delta or theta",
     "thresholds, loadings, latent-response correlations", "estimators.py WLSMV, cfa.py ordinal report",
     "independent oracle b04 (outer NACOV variant, 1e-5); SE convention DEV-170-B02", "IMPLEMENT", "", PAGE,
     "B04; B05", "test_v170_cfa_oracle::test_B04_ordinal_five_levels_thresholds_and_dwls_estimates; "
     "test_v170_cfa_oracle::test_B04_lavaan_nacov_equals_outer_variant; "
     "test_v170_cfa_routes::test_B04_theta_parameterization_route_and_equivalence; "
     "test_v170_cfa_routes::test_B05_binary_indicator_handled_distinctly_without_recoding"),
    ("sem.cfa.admissibility", "CFA", "every fit: convergence, identification, Heywood, |r| >= 1, PD checks",
     "admissibility.interpretable + reasons; NOT INTERPRETABLE on every surface",
     "cfa.py admissibility; report / export / diagram / GUI read it", "independent oracle b06 designed failures",
     "IMPLEMENT", "", PAGE, "B06", "test_v170_cfa_oracle::test_B06_heywood_flagged_and_matches_closed_form; "
     "test_v170_cfa_oracle::test_B06_underidentified_flagged_before_interpretation; "
     "test_v170_cfa_oracle::test_B06_designed_nonconvergence_flagged; "
     "test_v170_cfa_routes::test_B06_factor_correlation_out_of_range_flagged; "
     "test_v170_integ_admissibility::test_INTEG_B06_tables_exports_diagram_views_and_gui_header; "
     "test_v170_integ_admissibility::test_INTEG_B06_narrative_and_explanations_flag_and_do_not_interpret"),
    ("sem.cfa.additional", "CFA", "second-order factors, cross-loadings, residual covariances",
     "as ML", "engine.py (allowlist syntax)", "independent oracle b08", "IMPLEMENT", "", PAGE, "B08",
     "test_v170_cfa_oracle::test_B08_additional_models; test_v170_cfa_oracle::test_B08_without_the_extra_parameter"),
    ("sem.cfa.implied", "CFA", "population covariance algebra", "model-implied covariance matrix",
     "fit_blocks.py implied", "exact (b01: .56, .272)", "IMPLEMENT", "", PAGE, "B01",
     "test_v170_cfa_oracle::test_B01_implied_matrix_all_entries"),
    ("sem.nested.difference", "Nested tests", "two current fits of versions on the same rows; ML LR, MLR SB2001, "
     "WLSMV DIFFTEST", "chi-square difference with its method", "nested.py; GUI Compare tab (NestedBox)",
     "independent oracle b07 (ML, MLR); WLSMV R-replay verified only", "CONDITIONAL", "sem.nested.incompatible",
     PAGE + " > Compare", "B07", "test_v170_cfa_routes::test_B07_ml_lr_difference_vs_oracle; "
     "test_v170_cfa_routes::test_B07_mlr_sb2001_vs_corrected_oracle_variant; "
     "test_v170_cfa_routes::test_B07_incompatible_samples_and_non_nested_models_blocked; "
     "test_v170_integ_gui::test_INTEG_B_modification_needs_confirmation_and_creates_a_version_then_nested_test; "
     "test_v170_integ_gui::test_INTEG_B07_nested_needs_two_current_fits"),
    ("sem.cfa.modindices", "CFA", "modification indices (exploratory); applied only after explicit confirmation as a "
     "new model version", "MI, EPC, sEPC", "modindex.py; GUI ModificationBox", "R-replay verified only",
     "CONDITIONAL", "sem.cfa.modification_unconfirmed", PAGE + " > Results", "B06; A03",
     "test_v170_cfa_routes::test_MI_exploratory_only_and_apply_requires_confirmation; "
     "test_v170_integ_gui::test_INTEG_B_modification_needs_confirmation_and_creates_a_version_then_nested_test"),
    ("sem.cfa.efa_copy", "CFA", "explicit EFA -> CFA copy (every item assigned or excluded), overlap warning",
     "a new CFA model version with its EFA provenance", "cfa_copy.py; Factor Analysis page 'Copy to CFA / SEM…'",
     "own data identity / case rows", "IMPLEMENT", "", "Factor Analysis page > CFA / SEM", "A01",
     "test_v170_cfa_routes::test_A01_efa_copy_is_explicit_recorded_and_warns_on_same_cases; "
     "test_v170_cfa_routes::test_A01_disjoint_exploration_and_confirmation_cases_no_warning; "
     "test_v170_integ_gui::test_INTEG_A01_efa_copy_from_the_factor_page_through_the_controller"),
    ("sem.path.recursive", "Paths / SEM", "recursive observed and latent path models, covariates, covariances",
     "regression paths (associations)", "paths.py structure checks + engine", "independent oracle c05 / c06",
     "IMPLEMENT", "", PAGE, "C05; C06", "test_v170_path_models::test_PATH_recursive_models_with_covariances_are_accepted; "
     "test_v170_path_models::test_C05_fitted_values_and_ml_se_vs_oracle; test_v170_path_models::test_C06_latent_mediation_vs_oracle"),
    ("sem.mediation.defined", "Mediation", "parallel / serial mediation, observed or latent, covariates; := effects",
     "indirect, direct, total effects (delta-method SE)", "mediation.py; GUI MediationBox",
     "independent oracle c05 / c06; NumPy algebra", "IMPLEMENT", "", PAGE + " > Mediation & bootstrap", "C05; C06",
     "test_v170_path_models::test_C05_algebra_products_and_sums_exact; test_v170_path_models::test_C06_latent_mediation_vs_oracle; "
     "test_v170_integ_paths::test_INTEG_C05_covariate_adjusted_parallel_mediation_and_std_all_vs_numpy; "
     "test_v170_integ_gui::test_INTEG_C_mediation_builder_and_bootstrap_gate"),
    ("sem.bootstrap.percentile", "Bootstrap", "seeded percentile bootstrap: ML, listwise, one group, continuous",
     "bootstrap SE and percentile intervals; attempted / failed / retained", "bootstrap.py; GUI BootstrapBox",
     "R-replay verified only (NumPy recomputation of limits)", "CONDITIONAL", "sem.bootstrap.unsupported_route",
     PAGE + " > Mediation & bootstrap", "C07", "test_v170_path_bootstrap::test_C07_seed_replay_is_identical_and_counts_recorded; "
     "test_v170_path_bootstrap::test_C07_percentile_limits_and_se_recomputed; "
     "test_v170_path_bootstrap::test_C07_failed_resamples_are_counted_not_redrawn; "
     "test_v170_integ_paths::test_INTEG_C07_bootstrap_restores_the_callers_rng_state_in_fresh_r; "
     "test_v170_integ_engine::test_INTEG_seed_outside_r_integer_range_refused_before_r"),
    ("sem.quality.reliability", "Measurement quality", "CFA models: omega (implied / observed), AVE, HTMT / HTMT2",
     "measurement-quality coefficients (no cut-offs)", "quality.py (semTools + Python recomputation)",
     "independent oracle b01 / d01 (exact)", "IMPLEMENT", "", PAGE + " > Results", "D01",
     "test_v170_meas_quality::test_D01_ave_omega_exact_from_population_parameters; "
     "test_v170_meas_quality::test_D01_htmt_exact_parts_and_htmt2_from_population_matrix; "
     "test_v170_meas_quality::test_D01_negative_control_mutated_loading_changes_ave"),
    ("sem.invariance.continuous", "Invariance", "configural / metric / scalar / strict, partial releases",
     "step fits and nested comparisons", "invariance.py; GUI InvariancePanel", "independent oracle b02 / d02",
     "IMPLEMENT", "", PAGE + " > Invariance", "D02", "test_v170_meas_invariance::test_D02_ml_sequence_fit_vs_oracle; "
     "test_v170_meas_invariance::test_D02_partial_releases_vs_independent_reference; "
     "test_v170_integ_gui::test_INTEG_D_invariance_runner_partial_release_and_multigroup_listing"),
    ("sem.invariance.ordered", "Invariance", "ordered items, Wu & Estabrook (2016), delta / theta",
     "threshold / loading / intercept invariance", "invariance.py (semTools measEq.syntax)",
     "independent oracle d03 (configural thresholds); later steps R-replay verified only", "IMPLEMENT", "",
     PAGE + " > Invariance", "D03", "test_v170_meas_invariance::test_D03_configural_thresholds_vs_oracle_both_files; "
     "test_v170_meas_invariance::test_D03_shift_appears_in_a2_intercept_of_group_B_not_in_other_items"),
    ("sem.invariance.latent_means", "Invariance", "after the gate: equal intercepts / thresholds, >= 2 anchors, "
     "exogenous factors only", "latent mean differences vs the reference group", "invariance.latent_means",
     "independent oracle d02", "CONDITIONAL", "sem.invariance.latent_means_not_comparable", PAGE + " > Invariance",
     "D02; D04", "test_v170_meas_invariance::test_D02_latent_means_after_scalar_vs_oracle; "
     "test_v170_meas_invariance::test_D04_latent_means_guard; "
     "test_v170_meas_invariance::test_D04_endogenous_factor_intercept_is_never_a_latent_mean"),
    ("sem.invariance.structural", "Invariance", "structural paths equal across groups (base: equal loadings)",
     "LR / scaled difference + Wald per path", "invariance.py structural family", "independent oracle d04",
     "CONDITIONAL", "sem.invariance.structural_needs_metric", PAGE + " > Invariance", "D04",
     "test_v170_meas_invariance::test_D04_structural_path_equality_vs_oracle; "
     "test_v170_meas_invariance::test_D04_structural_family_refusals"),
    ("sem.multigroup.listing", "Multigroup", "plain multigroup fit", "where parameters are equal / free; NOT a "
     "comparison of latent means", "multigroup.py tables; GUI labelled listing", "fitted parameter table",
     "IMPLEMENT", "", PAGE + " > Results", "D02", "test_v170_meas_invariance::test_D02_multigroup_overview_and_per_group_tables; "
     "test_v170_integ_gui::test_INTEG_D_invariance_runner_partial_release_and_multigroup_listing"),
    ("sem.results.publication", "Results", "current fits: diagrams, compact table, narrative, three explanation levels, "
     "five R views, publication bundle", "presentation of the stored contract", "report.py, viz/sem_diagram.py, "
     "rviews.py, export/sem_export.py; GUI ReportTabs", "stored contract; fresh Rscript replay", "IMPLEMENT", "",
     PAGE + " > Results", "E01", "test_v170_res_results::test_RES_E01_publication_export_writes_everything_for_a_current_result; "
     "test_v170_res_rviews::test_RES_E01_complete_view_replays_bit_identically_in_fresh_r; "
     "test_v170_integ_gui::test_INTEG_E01_result_views_levels_rviews_diagram_and_publication; "
     "test_v170_integ_engine::test_INTEG_recorded_script_checks_its_input_and_replays_bit_identically"),
    ("sem.project.persistence", "Projects", "project format 5, older projects, recovery, interrupted save",
     "saved SEM slots and fits", "state.py, core/project.py", "persistence contract", "IMPLEMENT", "", PAGE, "E02",
     "test_v170_res_project::test_RES_E02_save_reopen_keeps_sem_results_current_and_exportable; "
     "test_v170_res_project::test_RES_E02_older_projects_open_take_a_sem_fit_and_keep_their_results"),
    ("sem.stress", "Stress", "1,000,000 rows; repeated fits; cancellation", "time / memory ceilings",
     "engine + worker", "generator truth; ceilings", "IMPLEMENT", "", PAGE, "E03",
     "test_v170_res_stress::test_RES_E03_one_million_rows_fit_time_and_memory; "
     "test_v170_res_stress::test_RES_E03_cancellation_mid_fit_kills_r_keeps_previous_fit_and_recovers"),
    ("sem.assistant.v170", "Guided Assistant", "rule set v170-1 (separate tab); confirmation before opening",
     "routing only (nothing fitted)", "analysis/assistant_v170.py; gui/pages/assistant_v160.py V170AssistantPanel",
     "rule leaves", "IMPLEMENT", "", "Guided Assistant > CFA / SEM (v1.7.0)", "A01; E01",
     "test_v170_integ_assistant::test_INTEG_GA_every_leaf_recommends_a_registered_explained_target; "
     "test_v170_integ_assistant::test_INTEG_GA_gui_v170_tab_opens_cfa_sem_only_after_confirmation"),
    ("sem.teaching.example", "Teaching", "worked example ex.SEM01 (synthetic nursing attitudes), lessons SEM01 / SEM02",
     "fit of the worked example", "teaching_library/examples_sem.py registered in examples.EXAMPLES",
     "native R reference tests/fixtures/v170/integ/examples_expected_v170.json (1e-6 rel)", "IMPLEMENT", "",
     "Teaching Studio 2.0; CFA / SEM 'Learn about this'", "E01",
     "test_v170_integ_teach::test_INTEG_T_worked_example_matches_native_R; "
     "test_v170_integ_assistant::test_INTEG_GA_learn_and_surface_routes_reach_the_sem_lessons"),
]


def _test_index() -> dict[str, str]:
    """{literal refusal id: '; '.join(file::test)} from the v1.7.0 test files."""
    hits: dict[str, list[str]] = {}
    for f in sorted((ROOT / "tests").glob("test_v170_*.py")):
        text = f.read_text(encoding="utf-8")
        parts = re.split(r"(?m)^(?=def test_|async def test_)", text)
        for part in parts[1:]:
            name = re.match(r"(?:async )?def (test_\w+)", part).group(1)
            for rid in set(re.findall(r"sem\.[a-z_]+\.[a-z_0-9]+", part)):
                hits.setdefault(rid, []).append(f"{f.stem}::{name}")
    return {k: "; ".join(v) for k, v in hits.items()}


def rows() -> list[list[str]]:
    sys.path.insert(0, str(ROOT / "src"))
    from statexplore.analysis.sem import refusals as SR
    from statexplore.analysis.sem import (bootstrap, cfa, cfa_copy, engine, invariance, mediation, modindex,  # noqa
                                          multigroup, nested, paths, quality, state)

    idx = _test_index()
    out = [list(r) for r in ROUTES]
    for rid, d in sorted(SR.definitions().items()):
        fam = rid.split(".")[1]
        out.append([f"refuse:{rid}", fam, d.reason, "-", "analysis/sem (declared via refusals.declare)",
                    "typed refusal id; alternative: " + d.alternative, "REFUSE_WITH_REASON", rid, PAGE, "",
                    idx.get(rid, "")])
    return out


def render() -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    w.writerows(rows())
    return buf.getvalue()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = render()
    if a.check:
        sys.exit(0 if OUT.read_bytes() == text.encode("utf-8") else 1)
    OUT.write_bytes(text.encode("utf-8"))
    n = text.count("\n") - 1
    print(f"{OUT.name}: {n} rows; refusal ids without a direct test: "
          + ", ".join(r[7] for r in rows() if r[6] == "REFUSE_WITH_REASON" and not r[10]))
