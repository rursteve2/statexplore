"""Rev4 requirements-coverage crosswalk for StatExplore v1.4.0-beta.1, candidate c311f9b5bd32128470344320356ce0e248466e3b.

Read-only. Inputs (never modified):
  pinned tree            /mnt/e/sx_pb_full2 (tests/, src/, qa/ata_adapter/ at c311f9b) -> test_index.json (build_index.py)
  executed pytest nodes  /mnt/e/sx_pb_integ/docs/v1.4.0-beta.1/final_evidence/test_nodes_c311f9b.csv
  frozen kit results     .../StatExplore_v1.4.0-beta.1_Acceptance_Results_20261208_180714_144.zip -> kit_results.csv (copy)
  frozen ATA pilot       /mnt/e/sx_pb_work/logs/frozenpilot.txt (+ ATA_frozen_review.txt)
  adapter no-env run     /mnt/e/sx_pb_work/final_evid/adapter/adapter_noenv.xml (preliminary; the env run is pending)
  Rev4 registers         /mnt/e/sx_rev4_handoff/{testing,approved_specifications}/*.csv

Every cited pytest node is validated against the executed-node CSV (a parametrized function is cited as `node[*]` with
the count of its executed parametrizations). Every adapter node is validated against the pinned tree (outcome
"adapter-suite (pending)"). Every kit check id / prefix is validated against the frozen results.csv, every ATA case
against the frozen pilot. An unknown reference aborts the run.

Run: python3 map_crosswalk.py   (writes the five CSVs next to this script)
"""
import collections
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "c311f9b5bd32128470344320356ce0e248466e3b"
NODES = "/mnt/e/sx_pb_integ/docs/v1.4.0-beta.1/final_evidence/test_nodes_c311f9b.csv"
KITZIP = ("/mnt/e/sx_pb_work/evid/StatExplore-1.4.0-beta.1-Evidence/"
          "StatExplore_v1.4.0-beta.1_Acceptance_Results_20261208_180714_144.zip")
PILOT = "/mnt/e/sx_pb_work/logs/frozenpilot.txt"
NOENV = "/mnt/e/sx_pb_work/final_evid/adapter/adapter_noenv.xml"
REV4 = Path("/mnt/e/sx_rev4_handoff")

# ----------------------------------------------------------------------------------------------------------- evidence
node_out = {r["node_id"]: r["outcome"] for r in csv.DictReader(open(NODES, encoding="utf-8"))}
by_base = collections.defaultdict(list)
for n, o in node_out.items():
    by_base[re.sub(r"\[.*\]$", "", n)].append(o)
index = {t["node"]: t for t in json.load(open(HERE / "test_index.json"))}
with zipfile.ZipFile(KITZIP) as z:
    kit = list(csv.DictReader(z.read("results.csv").decode("utf-8-sig").splitlines()))
kit_status = {r["check_id"]: r["status"] for r in kit}
pilot = {}
for line in open(PILOT, encoding="utf-8"):
    m = re.match(r"(ATA-[0-9R]\d+)\s+(\S+)(?:\s+A3\s+(\S+))?", line.strip())
    if m:
        pilot[m.group(1)] = m.group(2) + ("+" + m.group(3) if m.group(3) else "")
noenv = {}
for tc in ET.parse(NOENV).iter("testcase"):
    parts = tc.get("classname").split(".")          # qa.ata_adapter.tests.<file>.<Class>
    nid = f"qa/ata_adapter/tests/{parts[3]}.py::{parts[4]}::{tc.get('name')}"
    noenv[nid] = ("skipped" if tc.find("skipped") is not None else
                  "failed" if tc.find("failure") is not None or tc.find("error") is not None else "passed")


def resolve_test(ref):
    """'w1_02_stats::test_x' -> tests/test_w1_02_stats.py::test_x ; 'qa:test_negative_controls::C::t' -> adapter."""
    if ref.startswith("qa:"):
        f, rest = ref[3:].split("::", 1)
        nid = f"qa/ata_adapter/tests/{f}.py::{rest}"
        if nid not in index:
            sys.exit(f"unknown adapter node {nid}")
        return nid, "adapter", noenv.get(nid, "not run")
    f, rest = ref.split("::", 1)
    nid = f"tests/test_{f}.py::{rest}"
    if nid in node_out:
        return nid, "pytest", collections.Counter([node_out[nid]])
    if nid in by_base:
        return nid + "[*]", "pytest", collections.Counter(by_base[nid])
    sys.exit(f"pytest node not executed at c311f9b: {nid}")


def resolve_kit(ref):
    if ref.endswith("*"):
        hits = [k for k in kit_status if k.startswith(ref[:-1])]
    else:
        hits = [ref] if ref in kit_status else []
    if not hits:
        sys.exit(f"unknown kit check {ref}")
    bad = [h for h in hits if kit_status[h] != "PASS"]
    return ref, len(hits), len(hits) - len(bad)


def resolve_ata(ref):
    if ref not in pilot:
        sys.exit(f"unknown ATA case {ref}")
    return f"{ref} {pilot[ref]}"


def fmt(row):
    tests, outs, adapter, noenv_s = [], collections.Counter(), [], collections.Counter()
    for ref in row.get("tests", []):
        nid, kind, o = resolve_test(ref)
        tests.append(nid)
        if kind == "pytest":
            outs.update(o)
        else:
            adapter.append(nid)
            noenv_s[o] += 1
    out = []
    if outs:
        out.append(f"pytest@c311f9b: {sum(outs.values())} nodes: " + ", ".join(f"{v} {k}" for k, v in sorted(outs.items())))
    if adapter:
        out.append(f"{len(adapter)} adapter-suite (pending)")
    kits = []
    for k in row.get("kit", []):
        ref, n, ok = resolve_kit(k)
        kits.append(f"{ref} ({ok}/{n} PASS)")
    atas = [resolve_ata(a) for a in row.get("ata", [])]
    return dict(exact_tests="; ".join(tests), test_outcomes="; ".join(out),
                adapter_noenv_prelim=(", ".join(f"{v} {k}" for k, v in sorted(noenv_s.items())) if adapter else ""),
                kit_checks="; ".join(kits) + (" [frozen build, results.csv 276/276 PASS]" if kits else ""),
                ata_cases="; ".join(atas) + (" [frozen pilot ATA-CONTRACT-1.8.0, STRICT_REPLAY consistent]" if atas else ""))


# ---------------------------------------------------------------------------------------------------- decision refs
D42A02 = ("owner decision 42A-02 (Alpha7 PreBeta directive rev2 §42A-02, approved v1.4 scope amendment 2026-12-08): "
          "AMD validation of GLMM / CLMM / MMRM / survey-design-aware configurations DEFERRED; "
          "src/statexplore/core/registry.py AMD_VALIDATION_DEFERRED (amd.validation.family.glmm/.clmm, amd.validation.mmrm, "
          "amd.validation.survey); refusal tested by test_pb_val.py::test_42a_02_*")
DEC2 = ("owner decision 2 (Alpha6 PreBeta directive rev3 §3.2): no Gamma exposure and no longitudinal count-search "
        "exposure in v1.4; refused with amd.exposure.gamma / amd.exposure.longitudinal / amd.exposure.family "
        "(test_a7_valid.py::test_owner_decision_2_gamma_and_longitudinal_exposure_refused_with_capability)")
DEC4 = ("owner decision 4 (Alpha6 PreBeta directive rev3 §3.4, REQ-07): fitted flexplot refused per class where the exact "
        "fitted payload cannot be reproduced; ggplot2 / base offered; no refit mode before stable")
DEC5 = ("owner decision 5 (Alpha6 PreBeta directive rev3 §3.5): different-data overlays / ranking stay refused; no "
        "different-data comparison mode required before stable")
V18 = ("owner deferral 2026-12-08: physical display scaling, accessibility, installation, upgrade, installer rollback and "
       "uninstall qualification deferred to v1.8; stable distribution portable-only")
INH = "Rev4 Capability_Contract_Register action 'Retain inherited / later milestone as scoped'"
ROADMAP = "Rev4 reference_mappings/Reference_Campaign_Index_rev5.csv"
NOT_VERIFIED_NOTE = ("registry feature status stays IMPLEMENTED_UNVERIFIED until the formal W1/Fable/external gate "
                     "(core/registry.py docstring); the evidence below is developer-executed")
PEND = "PENDING adapter env-run JUnit at c311f9b (being produced separately)"

# ======================================================================================== Capability_Contract_Register
CAP = {
 "C01": dict(disp="PARTIAL",
   tests=["w1_02_ttests::test_one_sample_boundary_n3_and_n2", "w1_02_ttests::test_one_sample_constant_is_refused_before_fitting",
          "w1_registry::test_typed_paired_and_one_sample_against_scipy",
          "alpha3_audit1::test_aud02_one_sample_raw_mean_and_mean_minus_mu_are_separate",
          "alpha3_audit1::test_aud02_one_sided_difference_keeps_the_unbounded_side",
          "w1_06_effects::test_missing_estimate_is_nonestimable_with_reason", "v136::test_historical_one_sample_t_real_r_seed_change"],
   kit=["59.t.oracle", "59.fit.seed*"],
   reason="Mean vs null, SD/CI, one/two-sided bounds and small-n boundary (n=3 ok, n=2 invalid) asserted vs SciPy.",
   missing="One-sample standardized effects: the declared smd.d.one_sample / smd.g.one_sample noncentral-t intervals "
           "(core/effects.py, NCT exact, df n-1) and the Hedges g value are not asserted against an independent oracle in "
           "any executed test (only point d at n=3); no ATA case for C01."),
 "C02": dict(disp="COVERED",
   tests=["w1_02_ttests::test_welch_unequal_n_and_variance_and_explicit_orientation", "w1_02_ttests::test_student_one_sided_with_missing_rows",
          "w1_registry::test_typed_welch_and_student_against_scipy", "w1_06_effects::test_d_and_g_sign_follow_the_group_order",
          "w1_06_effects::test_pooled_g_at_df_one_is_not_estimable_with_reason", "alpha3_audit1::test_aud_a3_01_student_d_g_with_a_one_observation_group",
          "w1_02_ttests::test_three_groups_is_invalid_input"],
   ata=["ATA-112"], reason="Pooled t/df/CI, d/g exact noncentral-t CIs (ATA-112, 44 checks), unequal n, orientation, df=1 g refusal."),
 "C03": dict(disp="COVERED",
   tests=["w1_02_ttests::test_welch_unequal_n_and_variance_and_explicit_orientation", "w1_02_ttests::test_level_order_decides_the_sign_not_row_order",
          "w1_02_ttests::test_welch_with_one_constant_group_is_estimable", "w1_02_ttests::test_both_groups_constant_is_nonestimable_without_numbers",
          "w1_registry::test_welch_effect_interval_not_advertised_as_established", "w1_06_effects::test_welch_and_repeated_effects_are_not_a_universal_d_from_t"],
   ata=["ATA-001"], reason="Welch mean CI/df vs SciPy and PF001B; the unpooled d/g interval is deliberately typed PROPOSED/not "
                         "established (Rev4 itself lists it as an unresolved contract; registry C03 limitation) and that is asserted."),
 "C04": dict(disp="COVERED",
   tests=["w1_02_ttests::test_paired_missing_in_either_column_and_orientation", "w1_02_ttests::test_paired_constant_difference_is_nonestimable",
          "w1_registry::test_typed_paired_and_one_sample_against_scipy", "w0::test_w0_q01_dz_noncentral_t_interval",
          "w0::test_w0_q01_reversed_pair_order_flips_sign", "w0::test_w0_q01_incomplete_pairs_use_complete_pairs_only",
          "w0::test_w0_q01_zero_variance_differences_fail_explicitly"],
   ata=["ATA-002"], reason="Complete pairs, dz exact nct CI, sign, missingness. g_z not offered (registry C04: optional, not implemented)."),
 "C05": dict(disp="COVERED",
   tests=["w1_02_stats::test_c05_eta2_omega2_and_eta2_interval_match_pf026_and_pf037", "w1_02_stats::test_c05_eta2_interval_against_scipy_noncentral_f",
          "w1_02_stats::test_c05_negative_omega2_is_retained_and_labelled", "w1_02_stats::test_c05_zero_residual_variance_is_not_estimable_never_p_zero",
          "a4_dispositions::test_oneway_eta2_interval_is_displayed"],
   kit=["A6.anova.groups"], ata=["ATA-003", "ATA-113"], reason="F/SS effects vs PF026/PF037 + SciPy; ATA-113 Holm contrasts + Bonferroni-simultaneous CIs."),
 "C06": dict(disp="COVERED",
   tests=["w1_02_stats::test_c06_welch_omnibus_matches_pf021_and_is_typed", "w1_02_stats::test_c06_welch_group_without_variance_is_not_estimable",
          "w1_02_anova::test_c06_welch_anova_pairwise_welch_tests", "w1_08_plots_more::test_welch_anova_group_intervals_vs_scipy"],
   ata=["ATA-101"], reason="Fractional df vs PF021, zero-variance group nonestimable, pairwise Welch + Holm (ATA-101 40 checks)."),
 "C07": dict(disp="COVERED",
   tests=["w1_02_stats::test_c07_ss_types_match_pf021", "w1_02_stats::test_c07_type1_is_order_sensitive_pf021_reverse",
          "w1_02_stats::test_c07_three_factor_unbalanced_against_statsmodels", "w1_02_stats::test_c07_empty_cell_is_refused_as_not_estimable",
          "w1_02_stats::test_c07_perfect_fit_is_not_estimable", "w1_02_stats::test_c07_undeclared_ss_type_is_refused_everywhere"],
   ata=["ATA-102"], reason="Type I/II/III vs PF021, 3-factor unbalanced vs statsmodels, empty cell / undeclared SS refused."),
 "C08": dict(disp="COVERED",
   tests=["w1_02_stats::test_c08_adjusted_means_and_contrast_match_pf032", "analyses::test_ancova",
          "a6_tch_report::test_ext_a5_04_ancova_raw_descriptives_are_labelled_unadjusted", "w1_02_gui::test_w102_options_in_the_form_with_registry_defaults"],
   reason="Adjusted means/SE/CI and contrast vs PF032 (equal and proportional weights), covariate centring and homogeneity-of-slopes F vs statsmodels."),
 "C09": dict(disp="COVERED",
   tests=["w1_02_stats::test_c09_repeated_measures_match_pf021_and_type_the_corrections", "w1_02_anova::test_c09_uncorrected_gg_and_hf_side_by_side",
          "alpha3_audit12::test_aud12_01_mixed_unbalanced_genuine_data", "alpha3_audit16::test_aud16_01_k05_mixed_mauchly_uses_n_minus_groups",
          "alpha3_audit10::test_aud10_01_zero_residual_variance_rm_is_not_estimable", "analyses::test_repeated_ids_flagged",
          "w1_07_assessment::test_repeated_measures_sphericity_pf021_and_two_levels_not_applicable", "a7_teach::test_anova_mixed_cells_unbalanced_groups_match_r"],
   kit=["A7.rm.cells"], reason="GG/HF vs PF021 and own epsilon; mixed design strata (unbalanced), duplicate IDs flagged, zero residual nonestimable."),
 "C10": dict(disp="COVERED",
   tests=["w1_02_stats::test_c10_pairwise_contrasts_typed_against_pooled_t_oracle", "w1_02_anova::test_c10_pairwise_notes_state_the_interval_adjustment_separately",
          "alpha3_ata_x14_fixes::test_f02_emmeans_interaction_note_is_shown_with_its_table"],
   ata=["ATA-113", "ATA-102"], reason="Contrast estimate/SE vs pooled-t oracle; Holm vs Bonferroni-simultaneous interval adjustment stated separately (ATA-113)."),
 "C11": dict(disp="COVERED",
   tests=["w1_02_stats::test_c11_mean_ci_and_prediction_interval_match_pf020", "w1_02_stats::test_c11_typed_coefficients_and_intervals_against_statsmodels",
          "w1_02_stats::test_c11_malformed_prediction_points_are_refused_before_r", "w1_02_stats::test_c11_perfect_fit_is_not_estimable_never_a_fake_p",
          "w1_02_stats::test_c11_aliased_design_is_typed_nonestimable", "a7_pred::test_req_10_lm_prediction_interval_is_opt_in_matches_statsmodels_and_needs_a_variance_source"],
   reason="OLS, rank-deficient refusal, predictions/PI vs PF020 + statsmodels."),
 "C12": dict(disp="COVERED",
   tests=["w1_02_anova::test_c12_hierarchical_step_matches_pf018_nested_keys", "w1_02_stats::test_c12_typed_steps_against_statsmodels",
          "w1_02_stats::test_c12_aliased_step_is_not_estimable", "analyses::test_hierarchical"],
   ata=["ATA-103"], reason="Same-sample nested F / R2 change vs PF018 + statsmodels; aliased step refused. Non-nested steps cannot be built (cumulative blocks)."),
 "C13": dict(disp="COVERED",
   tests=["w1_04_robust_boot::test_pf010_every_archived_key", "w1_04_robust_boot::test_pf010_refusal_policies",
          "w1_04_robust_boot::test_pf010_classical_se_column_is_the_ols_standard_error", "alpha3_ata_x14_fixes::test_w101_lm_robust_typed_record_against_pf010",
          "alpha3_ata_x14_fixes::test_w101_lm_robust_refuses_tables_of_another_covariance"],
   kit=["A3.robust.hc3", "A7.band.fresh_robust"], ata=["ATA-108", "ATA-213"],
   reason="All 7 HC types, full covariance, high-leverage variant (PF010); unit-leverage / rank-deficient refusal; wrong covariance refused."),
 "C14": dict(disp="COVERED",
   tests=["w1_04_robust_boot::test_pf017_paired_mean_bca_with_the_frozen_draw_manifest", "w1_04_robust_boot::test_boot_paired_intervals_recomputed_from_recorded_draws",
          "w1_04_robust_boot::test_boot_two_group_resamples_within_groups", "w1_04_robust_boot::test_boot_degenerate_data_refused_and_bca_unavailable_when_undefined",
          "alpha3_ata_x14_fixes::test_w101_boot_mean_and_two_group_against_an_independent_rng", "alpha3_audit22::test_aud22_03_failed_draws_are_refused",
          "w1_08_code_views::test_seeded_bootstrap_exact_script_replays_the_recorded_interval"],
   kit=["A3.cancel.*"], ata=["ATA-109"],
   reason="Frozen draw roster (PF017, ATA-109 all 2000 draws), mean/paired/two-group estimands, failed draws refused, RNG replay in fresh R."),
 "C15": dict(disp="COVERED",
   tests=["w1_02_stats::test_c15_c16_c18_typed_against_pf023", "w1_02_stats::test_c15_perfect_correlation_has_no_interval_and_a_reason",
          "w1_02_anova::test_c15_perfect_correlation_is_stated", "w1_02_typed_more::test_cor_matrix_pairs_typed_against_scipy_with_pairwise_n",
          "w1_06_effects::test_fisher_z_interval_and_perfect_correlation_reason"],
   ata=["ATA-004"], reason="Complete-pair n, Fisher-z CI vs PF023, |r|=1 boundary, matrix family with per-pair n."),
 "C16": dict(disp="COVERED",
   tests=["w1_02_anova::test_c15_c16_p_method_is_recorded", "w1_02_stats::test_c15_c16_c18_typed_against_pf023",
          "alpha3_audit10::test_aud10_05_m12_spearman_guard_uses_ranks", "eda_categorical::test_spearman_uses_category_order"],
   reason="Native exact/asymptotic p route recorded per result, ties vs PF023. Rank CI not offered (registry: no validated rank interval)."),
 "C17": dict(disp="COVERED",
   tests=["w1_02_stats::test_c17_partial_typed_against_pf023_with_df", "w1_02_anova::test_c17_partial_pearson_ci_and_small_sample_refusal",
          "w1_02_stats::test_c17_degenerate_controls_are_not_estimable"],
   reason="Control df / common sample vs PF023; partial Spearman typed with CI unavailable+reason; collinear controls / no df refused."),
 "C18": dict(disp="COVERED",
   tests=["w1_02_anova::test_c18_kendall_pf023_tied_asymptotic", "w1_02_anova::test_c18_kendall_exact_without_ties", "w1_02_stats::test_c15_c16_c18_typed_against_pf023"],
   reason="tau-b tied asymptotic vs PF023 and exact untied. CI not offered; matrix mode offers Pearson/Spearman only (registry cor_matrix variants)."),
 "C19": dict(disp="COVERED",
   tests=["w1_03_categorical::test_one_proportion_score_vs_independent_formula", "w1_03_categorical::test_pf022_binomial_and_wilson_every_key",
          "w1_03_categorical::test_one_proportion_small_counts_warn_without_substitution", "w1_03_categorical::test_multicategory_outcome_pools_non_events_explicitly",
          "w1_03_typed::test_one_proportion_has_no_effect_by_the_annex"],
   reason="Score test / Wilson CI vs independent formula and PF022; small counts warn without substitution."),
 "C20": dict(disp="COVERED",
   tests=["w1_03_categorical::test_pf022_two_proportions_rd_rr", "w1_03_categorical::test_two_proportions_vs_statsmodels",
          "w1_03_categorical::test_two_proportions_zero_cell_and_no_variation", "w1_03_categorical::test_two_proportions_group_choice_required_for_three_groups",
          "w1_02_typed_more::test_two_proportion_effects_match_pf022_and_zero_cell_reason"],
   reason="Pooled null chi-square/p vs PF022; Wald RD vs Newcombe RD labelled separately vs statsmodels; zero cells typed unavailable."),
 "C21": dict(disp="COVERED",
   tests=["w1_03_categorical::test_pf022_binomial_and_wilson_every_key", "w1_03_categorical::test_pf002_binomial_boundary",
          "w1_03_categorical::test_binomial_vs_scipy_all_alternatives"],
   ata=["ATA-104"], reason="Exact p and Clopper-Pearson vs PF022/PF002 and SciPy for every sidedness; endpoints."),
 "C22": dict(disp="COVERED",
   tests=["w1_03_categorical::test_pf022_goodness_of_fit", "w1_03_categorical::test_goodness_of_fit_vs_scipy_and_sparse_warning",
          "w1_03_categorical::test_goodness_of_fit_counts_labelled_unobserved_category", "w1_03_categorical::test_goodness_of_fit_invalid_probabilities_refused",
          "w1_02_typed_more::test_goodness_of_fit_cohen_w"],
   reason="Prespecified probabilities / expected counts vs PF022 and SciPy; sparse warning; invalid probabilities refused; Cohen w."),
 "C23": dict(disp="COVERED",
   tests=["association::test_G_chisq_options_are_reported", "association::test_G_rxc_table_cramers_v", "eda_categorical::test_F_crosstab_matches_scipy",
          "eda_categorical::test_F_crosstab_sparse_suggests_fisher", "w1_08_key_facts::test_chi_square_facts_vs_scipy"],
   reason="Pearson (no correction) and user-selected Yates vs SciPy, r x c with Cramer's V, sparse warning. Note: assoc_table remains "
          "RETAINED_LEGACY in the registry (no CON-C23 typed configuration record)."),
 "C24": dict(disp="PARTIAL",
   tests=["association::test_G_fisher_rxc", "association::test_G_estimates_and_cis_match_references", "association::test_G_zero_cells"],
   reason="2x2 Fisher p vs SciPy, conditional MLE OR and exact CI vs SciPy, zero-margin exact CI.",
   missing="UNCOVERED configuration: assoc_table test='fisher_mc' (Monte Carlo p, B=1e5, user seed; analysis/builders.py) has no executed "
           "test (no seed-replay or reference check); exact r x c Fisher p is only range-checked (0<=p<=1), no independent reference value."),
 "C25": dict(disp="COVERED",
   tests=["w1_03_categorical::test_pf002_mcnemar_exact_and_no_discordance", "w1_03_categorical::test_mcnemar_vs_statsmodels_and_paired_effects",
          "w1_03_categorical::test_mcnemar_refusals", "w1_03_typed::test_mcnemar_paired_effects_and_zero_discordance"],
   reason="Exact discordant-pair p vs PF002, asymptotic/correction vs statsmodels, b+c=0 status; paired effect CI typed unavailable (registry)."),
 "C26": dict(disp="COVERED",
   tests=["w1_03_categorical::test_pf022_cochran_q", "w1_03_categorical::test_cochran_vs_statsmodels_with_missing_blocks_and_pairwise",
          "w1_03_categorical::test_cochran_no_informative_blocks_and_mismatched_coding", "w1_03_typed::test_cochran_q_with_pairwise_family"],
   reason="Q/df vs PF022 + statsmodels with incomplete blocks; no-variation status; pairwise family."),
 "C27": dict(disp="COVERED",
   tests=["association::test_G_estimates_and_cis_match_references", "association::test_G_zero_cells", "association::test_G_reversing_event_and_groups",
          "association::test_G_unadjusted_vs_adjusted_are_separate", "alpha3_audit9::test_aud9_01_risk_and_odds_ratios_include_one"],
   reason="Signed RD (Newcombe), OR (Woolf), RR (Katz), conditional vs sample OR, zero cells (Haldane only on request), reversal."),
 "C28": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf002_sign_test_and_all_zero_status", "w1_03_rank::test_one_sample_sign_and_signed_rank_vs_scipy",
          "w1_03_typed::test_sign_test_typed_with_positive_sign_effect"],
   reason="Exact binomial after excluding zeros vs PF002/SciPy; all-zero status."),
 "C29": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf002_sign_test_and_all_zero_status", "w1_03_typed::test_sign_test_typed_with_positive_sign_effect",
          "w1_03_rank::test_ordinal_scale_policy_for_within_case_designs"],
   reason="Complete pairs, all-zero noninformative status, direction."),
 "C30": dict(disp="COVERED",
   tests=["w1_03_rank::test_one_sample_sign_and_signed_rank_vs_scipy", "w1_03_rank::test_exact_conditional_signed_rank_vs_enumeration",
          "w1_03_rank::test_pf002_signed_rank", "w1_03_rank::test_ordinal_scale_policy_for_within_case_designs"],
   reason="V, exact/tie/zero conventions vs enumeration and SciPy; ordinal refused. Pseudomedian (Hodges-Lehmann) CI not offered (registry)."),
 "C31": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf002_signed_rank", "w1_03_rank::test_signed_rank_and_mann_whitney_vs_scipy", "w1_03_rank::test_pf011_rank_effects",
          "w1_03_rank::test_forced_exact_beyond_limit_is_refused_not_switched", "w1_03_rank::test_exact_conditional_signed_rank_vs_enumeration"],
   reason="Complete pairs, rank-biserial (PF011), zeros, conditional exact with ties vs enumeration; forced exact beyond limit refused."),
 "C32": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf002_mann_whitney", "w1_03_rank::test_exact_conditional_rank_sum_vs_enumeration", "w1_03_rank::test_signed_rank_and_mann_whitney_vs_scipy",
          "w1_03_rank::test_pf011_rank_effects", "w1_02_typed_more::test_rank_effects_typed_against_scipy"],
   ata=["ATA-105"], reason="U orientation, tied ranks, exact/asymptotic vs PF002, Cliff delta vs PF011. Effect intervals not offered (typed unavailable, ATA-105)."),
 "C33": dict(disp="COVERED",
   tests=["w1_03_rank::test_kruskal_friedman_vs_scipy_with_missing_and_unbalanced", "w1_03_rank::test_kruskal_negative_epsilon_is_not_truncated",
          "w1_03_rank::test_pf011_rank_effects", "w1_03_rank::test_pf012_statuses"],
   ata=["ATA-106"], reason="H and epsilon^2 vs SciPy/PF011; negative epsilon retained; degenerate statuses (PF012)."),
 "C34": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf002_friedman_ties", "w1_03_rank::test_kruskal_friedman_vs_scipy_with_missing_and_unbalanced",
          "w1_03_rank::test_pf011_rank_effects", "w1_03_rank::test_pairwise_paired_family_untested_pair_and_design_checks"],
   reason="Tie-corrected Q / Kendall W vs PF002/PF011, complete blocks, paired post-hoc family."),
 "C35": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf023_kolmogorov_smirnov", "w1_03_rank::test_ks_vs_scipy_and_ties_policy", "w1_03_typed::test_ks_dunn_typed"],
   reason="Exact small-sample continuous null vs PF023/SciPy; ties flagged conservative, no exact tied KS (registry)."),
 "C36": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf012_dunn", "w1_03_rank::test_dunn_vs_independent_formula", "w1_03_typed::test_ks_dunn_typed"],
   reason="Global ranks, tie correction, z, Holm/BH vs PF012 and an independent formula."),
 "C37": dict(disp="COVERED",
   tests=["w1_03_rank::test_pf012_pairwise_mann_whitney", "w1_03_rank::test_pf012_pairwise_signed_rank",
          "w1_03_rank::test_pairwise_paired_family_untested_pair_and_design_checks", "w1_03_typed::test_pairwise_wilcoxon_pair_effects"],
   reason="Independent reranks and paired ranks, complete-block sample, Holm/BH vs PF012."),
 "C38": dict(disp="COVERED",
   tests=["w1_03_margin::test_pf005_valid_cases_every_archived_key", "w1_03_margin::test_pf005_boundary_estimate_on_margin_is_p_half_and_not_equivalent",
          "w1_03_margin::test_pf037_toster_raw_paired", "w1_03_margin::test_tost_asymmetric_margins_and_designs_vs_scipy",
          "w1_03_margin::test_pf005_bad_margin_refused_before_r", "w1_03_margin::test_invalid_configurations_refused_before_r", "w1_03_margin::test_pf005_nonestimable_statuses"],
   ata=["ATA-107", "ATA-R02"], reason="Two p values + CI vs PF005/PF037/SciPy for one-sample/paired/Welch and asymmetric margins; invalid margin refused (ATA-R02)."),
 "C39": dict(disp="COVERED",
   tests=["w1_03_margin::test_pf027_noninferiority_both_directions", "w1_03_margin::test_noninferiority_every_design_and_direction_vs_scipy",
          "w1_03_margin::test_pf027_boundary_margins_at_the_ci_limits", "w1_03_margin::test_invalid_configurations_refused_before_r",
          "w1_03_margin::test_effect_sign_follows_the_stated_orientation"],
   reason="Direction, one-sided bound, paired and one-sample variants vs PF027 and SciPy; margin 0 / unstated direction refused."),
 "C40": dict(disp="COVERED",
   tests=["w1_02_stats::test_c40_binary_logit_typed_against_pf024", "w1_02_stats::test_c40_separated_term_is_typed_not_estimable",
          "analyses::test_logistic_separation_flagged", "w1_07_assessment::test_logistic_separation_influence_and_native_warning", "w1_08_plots::test_logistic_probabilities_vs_statsmodels"],
   ata=["ATA-005"], reason="Event coding and probabilities vs PF024; separation typed not estimable (PF040), no bias reduction."),
 "C41": dict(disp="COVERED",
   tests=["w1_02_stats::test_c41_ordinal_typed_against_pf024_and_probabilities", "v131::test_26_po_check_matches_nominal_test_main_and_interaction",
          "discovery_families::test_ordinal_and_multinomial_regressions_vs_statsmodels", "a7_pred::test_req_10_ordinal_and_multinomial_class_probabilities_sum_to_one_and_match_emmeans"],
   ata=["ATA-214"], reason="clm threshold convention logit P(Y<=j)=theta_j - x'B vs PF024; PO diagnostic vs ordinal::nominal_test; class probabilities."),
 "C42": dict(disp="PARTIAL",
   tests=["w1_02_stats::test_c42_multinomial_typed_against_pf024_and_reference_orientation", "alpha3_audit11::test_aud11_01_multinomial_regression_rrr_interval_vs_mnlogit",
          "v131::test_28_multinomial_full_analysis_and_comparison_keep_reference", "discovery_families::test_ordinal_and_multinomial_regressions_vs_statsmodels"],
   reason="Reference category and coefficients/probabilities vs PF024 and mnlogit; reference switch.",
   missing="No executed adverse control for the registry's declared refusals: sparse category / singular information matrix "
           "refused as not estimable, or nonconvergence of nnet::multinom (Rev4: 'convergence, sparse categories')."),
 "C43": dict(disp="COVERED",
   tests=["w1_05_glm::test_pf009_every_archived_key", "w1_05_glm::test_pf009_prediction_table_matches_the_fit",
          "w1_05_glm::test_pf009_invalid_inputs_are_refused_before_fitting", "w1_05_glm::test_pf009_valid_zero_count_and_all_zero_not_estimable",
          "w1_05_glm::test_no_offset_factor_predictor_and_missing_rows_vs_statsmodels", "w1_05_glm::test_term_test_respects_marginality_and_uses_same_rows",
          "alpha3_ata_x14_fixes::test_f01_gui_poisson_with_exposure_shows_the_result_and_stores_its_typed_record"],
   kit=["A3.glm.poisson"], ata=["ATA-110"], reason="Offset, ratios, full/reduced LL, predictions vs PF009 (archived tolerances); invalid counts/exposure refused."),
 "C44": dict(disp="COVERED",
   tests=["w1_05_glm::test_pf009_every_archived_key", "w1_05_glm::test_nb2_at_the_poisson_boundary_is_refused_with_a_reason",
          "w1_05_glm::test_pf009_valid_zero_count_and_all_zero_not_estimable", "a6_val::test_req_01_nb2_exposure_matches_statsmodels"],
   reason="theta, conditional covariance, separate LL refits vs PF009; Poisson boundary refused; zero-only not estimable."),
 "C45": dict(disp="COVERED",
   tests=["w1_05_glm::test_pf009_every_archived_key", "w1_05_glm::test_pf009_likelihood_criteria_unavailable_for_quasi_and_gamma",
          "a5_screen::test_req_05_quasi_families_refuse_the_aic_rule"],
   reason="Pearson dispersion, t/F vs PF009; no likelihood criteria (typed unavailable)."),
 "C46": dict(disp="COVERED",
   tests=["w1_05_glm::test_pf009_every_archived_key", "w1_05_glm::test_gamma_refuses_an_exposure_before_r",
          "w1_05_glm::test_pf009_likelihood_criteria_unavailable_for_quasi_and_gamma", "w1_02_typed_more::test_glm_ratio_effects_on_the_log_scale_against_statsmodels"],
   ata=["ATA-111"], reason="Positive Y log link, t and approximate F, mean ratio vs PF009; exposure refused; likelihood criteria unavailable."),
 "C47": dict(disp="PARTIAL", tests=["analyses::test_mediation"],
   reason=INH + " ('Retain inherited bootstrap/identification; no new causal mediation'). Paths a, c', a*b vs statsmodels OLS, seeded "
          "bootstrap reproducible, causal caveat asserted. New path/indirect-effect methods (PF063/PF065) are 1.9.0 roadmap (" + ROADMAP + ").",
   missing="Only one positive inherited regression test: no adverse/negative control (invalid roles, missing rows, failed draws) and the "
           "percentile bootstrap CI is only bracket-checked, not compared to an independent reference."),
 "C48": dict(disp="COVERED",
   tests=["mixed::test_F_random_intercept_matches_statsmodels", "mixed::test_G_random_slope_matches_statsmodels", "mixed::test_I_ar1_likelihood_matches_independent_computation",
          "v12_longitudinal::test_F_gaussian_structures_match_direct_R_fits", "v12_longitudinal::test_F_unestimable_random_slope_is_rejected",
          "mixed::test_ar1_duplicate_occasions_rejected", "w1_08_plots_more::test_mixed_trajectory_vs_gls_oracle"],
   ata=["ATA-006"], reason=INH + "; baseline retained, verified vs statsmodels / direct R / PF025 (ATA-006)."),
 "C49": dict(disp="COVERED",
   tests=["mixed_families::test_J_glmer_matches_independent_ghq", "mixed_families::test_K_clmm_matches_independent_ghq",
          "mixed_families::test_K_unsupported_specifications_rejected", "v12_longitudinal::test_multinomial_repeated_outcome_is_refused",
          "w1_07_assessment_mixed::test_glmer_singular_fit_is_a_serious_concern"],
   reason=INH + "; no new count mixed families (PF052 is 1.7.0 roadmap)."),
 "C50": dict(disp="COVERED",
   tests=["mixed_families::test_gee_matches_statsmodels", "w0::test_w0_d02_gee_coefficient_p_is_upper_tail_not_one_minus",
          "w0::test_w0_d05_gee_with_random_or_residual_structure_is_refused", "w1_08_plots_more::test_gee_marginal_predictions_vs_statsmodels",
          "qa:test_negative_controls::EvidenceControls::test_nc16_gee_scale_convention_mismatch_fails"],
   kit=["56.*"], ata=["ATA-008", "ATA-R01"], reason="GEE retained; scale / working correlation reconciled (ATA-008 PF034C-R1, kit 56 QIC vs geepack); GEE+random refused (ATA-R01)."),
 "C51": dict(disp="COVERED",
   tests=["eda_categorical::test_F_frequencies_match_pandas", "eda_categorical::test_F_crosstab_matches_scipy", "eda_categorical::test_F_plot_validation",
          "w1_08_missing::test_sequential_flow_reconciles_and_matches_masks", "w1_08_missing::test_participants_and_rows_are_kept_apart"],
   reason=INH + "; shared sample records (A) and missingness workspace (B)."),
 "C52": dict(disp="COVERED",
   tests=["analyses::test_cronbach_alpha", "a5_integration::test_a5_d02_cronbach_alpha_scores_ordinal_items_by_their_codes_and_refuses_nominal",
          "measurement::test_A_invalid_string_to_continuous_rejected", "measurement::test_D_recorded_script_reproduces"],
   reason=INH + " ('Retain reliability existing; no EFA/agreement expansion'; PF045-048 are 1.6.0 roadmap)."),
 "C53": dict(disp="COVERED",
   tests=["survey::test_M_weighted_mean_and_se", "survey::test_M_weighted_proportions", "survey::test_M_invalid_weights_and_design_checks",
          "w0::test_w0_q03_design_effect_is_with_replacement_and_labelled", "w0::test_w0_dec04_unsupported_replicate_types_refused_before_r"],
   ata=["ATA-007"], reason=INH + "; weighted mean/SE vs linearisation formula and PF019 (ATA-007); invalid weights, single-PSU policy."),
 "C54": dict(disp="COVERED",
   tests=["survey::test_M_survey_regression_matches_closed_form", "a7_pred::test_req_10_survey_predictions_use_the_design_covariance_and_design_df",
          "pb_d10::test_req_10_survey_standardized_predictions_match_svypredmeans_coefficient_part_and_design_df", "a5_screen::test_req_02_survey_refusals"],
   reason=INH + "; svyglm coefficients/SE vs closed-form sandwich; ordinary method under a survey design refused."),
 "C55": dict(disp="PARTIAL",
   tests=["survey::test_M_crosstab_and_logistic_run", "a5_screen::test_req_02_survey_binary_count_and_rank_screening"],
   reason="Milestone C conditional scope. Rao-Scott F of the screening route equals a direct R svychisq on the same design.",
   missing="Survey-page design-adjusted crosstab p is only range-checked (0<=p<=1); no independent (non-'survey'-package) reference for "
           "the Rao-Scott statistic/df; no adverse control (wrong design / sparse cells) for the design-adjusted test."),
 "C56": dict(disp="COVERED",
   tests=["a6_val::test_req_04_rank_record_matches_native_svyranktest", "a5_screen::test_req_04_survey_rank_workspace_matches_independent_formula",
          "a5_screen::test_req_04_survey_rank_refusals", "a6_val::test_req_04_rank_refusals_carry_stable_capability_ids",
          "a6_tch_c56::test_c56_unsupported_configurations_refuse_the_supplement"],
   kit=["A6.c56.supplement"], reason="REQ-04 / owner decision 3: Taylor and replicate (bootstrap) designs vs native svyranktest + independent formula; JKn/Fay refused."),
}
# P01-P12: PF007 (10 designs x 9 metrics: one_t, paired_t, two_t, unequal_t, correlation, anova, incremental_r2, chi_square,
# one_prop, two_prop; attrition 0.15 on every case) and PF015 (overall regression k = 3 / 6, signed one-sample, clusters)
_DES = ["w1_07_design::test_pf007_every_archived_key", "w1_07_design::test_invalid_designs_are_refused",
        "w1_07_design::test_minimal_n_and_mde_invariants"]
CAP.update({
 "P01": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_pf015_regression_signed_t_and_clusters", "w1_07_design::test_one_sided_wrong_direction_has_power_below_alpha",
            "w1_07_design::test_cross_language_r_native_power_functions"], kit=["A7.power.*"], reason="PF007 one_t + PF015 signed lower/upper one-sample t; R power.t.test."),
 "P02": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_cross_language_r_native_power_functions", "w1_07_design::test_aud4b_02_04_previous_n_and_planned_n_and_mde_failure"],
            reason="PF007 paired_t (one-sided); R power.t.test(type='paired')."),
 "P03": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_report_is_one_consistent_calculation", "w1_07_design::test_generated_r_design_script_reproduces_n_and_recruitment"],
            kit=["A3.design.two_t"], ata=["ATA-114"], reason="PF007 two_t / unequal_t (ratio 1.5); planning is explicitly pooled-variance, labelled 'NOT a Welch planning model' (design/power.py)."),
 "P04": dict(disp="COVERED", tests=_DES + ["a5_teach::test_REQ_12_proportion_mde_inverts_the_app_power_in_the_entered_direction",
            "a5_teach::test_REQ_12_proportion_mde_is_refused_outside_the_validated_domain_with_a_reason", "a6_tch::test_owner_decision_5_one_proportion_both_sides_of_the_threshold"],
            kit=["A6.design.prop_mde_domain"], reason="PF007 one_prop; MDE inversion within owner decision 5 domain (REQ-12), refused outside."),
 "P05": dict(disp="COVERED", tests=_DES + ["a6_tch::test_owner_decision_5_two_proportions_check_every_group_at_the_null_too",
            "a6_tch::test_owner_decision_5_r_replay_agrees_on_both_sides_of_the_threshold"], kit=["A6.design.prop_mde_domain"],
            reason="PF007 two_prop (ratio 1.5, pooled null SD); MDE per decision 5."),
 "P06": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_large_noncentrality_never_returns_nan"], reason="PF007 correlation (Fisher-z)."),
 "P07": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_cross_language_r_native_power_functions"],
            reason="PF007 anova (k=4, noncentral F); R power.anova.test."),
 "P08": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_pf015_regression_signed_t_and_clusters"], reason="PF015 overall regression k=3/6 (noncentrality convention, MDE)."),
 "P09": dict(disp="COVERED", tests=_DES, reason="PF007 incremental_r2 (k=5, u=2: tested/full df, minimal integer n)."),
 "P10": dict(disp="COVERED", tests=_DES, reason="PF007 chi_square (u=3, noncentral chi-square)."),
 "P11": dict(disp="COVERED", tests=_DES + ["w1_07_design::test_generated_r_design_script_reproduces_n_and_recruitment"],
            reason="Attrition 0.15 on all 10 PF007 cases; allocation ratio 1.5; recruitment counts reproduced by generated R."),
 "P12": dict(disp="COVERED", tests=["w1_07_design::test_pf015_regression_signed_t_and_clusters", "w1_07_design::test_aud4b_01_clusters_are_whole_per_arm"],
            reason="PF015 three cluster design-effect cases; whole clusters per arm."),
})
CAP.update({
 "X01": dict(disp="COVERED", tests=["w1_07_assessment::test_paired_t_assesses_the_differences_and_states_design_knowledge",
            "w1_07_assessment::test_lm_breusch_pagan_outliers_leverage_against_own_formulas", "w1_07_assessment::test_count_and_gamma_assessment_rows",
            "w1_07_assessment::test_unavailable_not_applicable_and_design_knowledge_are_distinct", "w1_07_assessment::test_a_tampered_assessment_status_is_refused",
            "w1_07_assessment_mixed::test_project_assessment_for_typed_and_untyped_kinds"], ata=["ATA-102", "ATA-110"],
            reason="Diagnostic variants vs own formulas, status vocabulary, no automatic substitution, tampered status refused."),
 "X02": dict(disp="COVERED", tests=["w1_08_compare::test_common_sample_refits_keep_the_original_and_report_overlap",
            "w1_08_compare::test_model_comparison_needs_the_same_rows_not_the_same_n", "w1_08_compare::test_count_models_aic_only_between_ordinary_likelihoods",
            "w1_08_compare::test_sources_that_cannot_be_compared_are_refused_before_r", "w1_08_compare_mixed::test_gaussian_mixed_vs_gee_explicit_refits_vs_statsmodels",
            "a6_viz::test_ext_a5_01_same_row_numbers_of_different_data_are_never_overlaid"], kit=["A6.compare.different_data"],
            reason="Common sample and valid comparisons; different-data comparison refused (" + DEC5 + ")."),
 "X03": dict(disp="COVERED", tests=["w1_06_effects::test_every_registry_effect_is_a_library_entry_with_complete_contract",
            "w1_06_effects::test_d_and_g_sign_follow_the_group_order", "w1_06_effects::test_ratio_interval_on_log_scale_reproduces_pf026_woolf_odds_ratio",
            "w1_06_effects::test_unsupported_interval_without_reason_cannot_be_declared", "w1_06_effects::test_historical_reader_keeps_the_old_definition",
            "a5_teach::test_AUD10_06_separate_effect_size_table_displayed_and_exported_without_changing_the_frozen_inventory"],
            ata=["ATA-105", "ATA-106", "ATA-112", "ATA-113"], reason="Exact definitions, denominators, CI variants and reasons for unavailable intervals."),
 "X04": dict(disp="COVERED", tests=["w1_08_missing::test_sequential_flow_reconciles_and_matches_masks", "w1_08_missing::test_every_ordinary_result_carries_its_flow",
            "a5_integrity::test_ext_a3_08_two_group_results_record_analysed_rows", "v140a1::test_aud136_01_probe_same_nominal_spec_different_realized_mask_both_orders"],
            kit=["I.realR.sample_ids"], reason="Exact membership, sequential exclusions, same-n-different-rows control."),
 "X05": dict(disp="COVERED", tests=["w1_08_reporting::test_welch_text_states_the_scipy_values_at_every_level_and_style",
            "w1_08_reporting::test_failed_fit_is_not_interpreted", "w1_08_key_facts::test_no_padding_facts_follow_the_tables",
            "a5_teach::test_EXT_A4_08_every_level_and_style_renders_for_every_analysis_kind", "pb_teach::test_ext_a7_01_held_values_refused",
            "pb_teach::test_ext_a7_02_finder_uses_saved_diagnostics"], kit=["B1.teach.*", "B1.finder.*"], ata=["ATA-112", "ATA-215"],
            reason="Deterministic facts traced to the result, warnings at every level; Teaching Studio isolation/validation (EXT-A7-01..03)."),
 "X06": dict(disp="COVERED", tests=["w1_08_code_views::test_every_result_has_the_five_views_or_their_reasons",
            "w1_08_code_views::test_code_dialog_lists_five_views_and_refuses_unavailable_ones", "w1_08_code_views::test_no_view_calls_an_installer_or_downloader",
            "w1_08_code_views::test_seeded_bootstrap_exact_script_replays_the_recorded_interval", "v136_gui::test_code_dialog_refuses_unprovable_history_and_saves_provable",
            "a6_int::test_ext_a4_07_export_writes_no_reproduction_for_an_unverifiable_result"], kit=["59.bundle.*", "59.reports.noconsent"],
            reason="Real fresh-R replay, identity binding, consent; unprovable history refused."),
 "X07": dict(disp="COVERED", tests=["w1_registry::test_registry_parity_with_production_specs", "w1_registry::test_unknown_key_and_configuration_fail_closed",
            "w1_01_contracts::test_option_perturbation_refused_by_builder_and_registry_alike", "w1_01_contracts::test_plot_and_code_operations_match_the_builders",
            "a4_assistant::test_registry_parity", "pb_val::test_42a_02_registry_is_the_single_source_of_scope_and_text"],
            reason="Consistent support/refusal across surfaces (6 of 32 perturbation nodes skipped by design: 'mu exists only for the one-sample test'). " + NOT_VERIFIED_NOTE + "."),
 "X08": dict(disp="COVERED", tests=["a4_screening::test_end_to_end_matches_direct_r", "a4_screening::test_common_vs_per_test_sample",
            "a4_screening::test_failures_are_disclosed_and_excluded", "a5_screen::test_ext_a4_06_duplicate_or_unknown_rows_reject_the_run",
            "a5_screen::test_ext_a4_05_gui_refuses_a_plan_changed_after_confirmation", "a4_screening::test_gui_page_runs_and_transfers"],
            kit=["A5.screen.*"], ata=["ATA-201"], reason="Explicit families, per-test n, effect/sample, explicit transfer."),
 "X09": dict(disp="COVERED", tests=["a5_screen::test_req_01_poisson_and_quasipoisson_families_match_statsmodels", "a5_screen::test_req_01_nb2_and_gamma_families",
            "a5_screen::test_req_01_family_qualification_refusals", "a5_screen::test_req_01_glm_candidate_opens_as_the_exact_full_analysis",
            "a7_valid::test_owner_decision_2_offset_exactly_once_in_fit", "pb_val::test_42a_02_deferred_configurations_refused_through_the_real_api_nothing_fitted",
            "v135::test_counts_and_enumeration_match_bruteforce_oracle"], kit=["A5.amd.*", "A6.amd.exposure", "A7.amd.*", "55.*"], ata=["ATA-206"],
            reason="Actual new GLM family fits, hierarchy, LR inference. Deferred/refused parts: " + D42A02 + "; " + DEC2 + "."),
 "X10": dict(disp="COVERED", tests=["a4_assistant::test_every_leaf_is_decided_and_every_target_exists", "a4_assistant::test_contradictions_lead_to_clarification_not_a_fit",
            "a4_assistant::test_unsupported_combinations_are_explicit_with_manual_access", "a5_screen::test_ext_a4_10_ordinal_never_gets_a_signed_rank_test",
            "a5_screen::test_ext_a4_11_survey_paired_and_one_sample_are_refused", "a4_assistant::test_gui_contradiction_unsupported_and_manual_access"],
            kit=["A5.assist.*"], ata=["ATA-202"], reason="Contradictions and unsupported designs; ruleset c07-2 614 paths."),
 "X11": dict(disp="COVERED", tests=["w1_08_plots::test_two_group_means_intervals_and_estimate_vs_scipy", "w1_08_plots::test_robust_band_uses_the_results_hc3_covariance",
            "w1_08_plots::test_poisson_with_exposure_rates_and_band_vs_statsmodels", "w1_08_plots::test_tampered_plot_data_is_flagged_and_legacy_results_are_not_refitted",
            "w1_08_plots_more::test_factorial_cell_means_and_pooled_intervals_vs_statsmodels", "a7_studio::test_ext_a3_03_impossible_changed_and_missing_bounds_are_refused"],
            kit=["A6.plot.*", "A7.band.*"], ata=["ATA-108", "ATA-211", "ATA-213"], reason="Same fit, actual plot values; tampered / historical bands withheld."),
 "X12": dict(disp="COVERED", tests=["a4_viz::test_engines_compatibility_and_no_silent_fallback", "a4_viz::test_ggplot_and_base_draw_exactly_the_payload",
            "a4_viz::test_export_formats_sizes_and_manifest", "a7_studio::test_ext_a6_01_favourites_keyboard_recent_and_restart_restore_the_saved_plot",
            "a4_viz::test_check_rejects_tampered_payloads", "a6_gui::test_req_06_studio_saved_favourites_and_recents_survive_save_and_reopen_per_project"],
            kit=["A5.studio.*", "A7.studio.*", "A7.d8.metadata_prompt"], ata=["ATA-203", "ATA-204", "ATA-205", "ATA-209", "ATA-210"],
            reason="Renderer compatibility, history, exports. Physical-display/accessibility qualification: " + V18 + "."),
 "X13": dict(disp="COVERED", tests=["a4_viz::test_flexplot_route_is_labelled_and_draws", "a5_viz::test_req_07_flexplot_routes_are_numerically_verified",
            "a5_viz::test_req_07_fitted_flexplot_is_refused_per_class_and_version_is_pinned", "a6_viz::test_req_07_fitted_routes_of_new_payload_types_are_refused_for_flexplot",
            "a7_studio::test_req_07_decision_4_fitted_flexplot_refusal_is_class_specific_and_raw_flexplot_is_offered", "teaching::test_flexplot_backend_degrades_gracefully"],
            kit=["A6.flexplot.fitted_refused"], ata=["ATA-207", "ATA-208"],
            reason="Raw flexplot exact values and pinned version verified; native-fitted flexplot REFUSED_BY_DESIGN: " + DEC4 + "."),
 "X14": dict(disp="COVERED", tests=["backward_compat::test_P_existing_models_are_not_silently_changed", "v136::test_legacy_identity_is_unverified_everywhere",
            "v140a1::test_aud136_01_schema3_records_are_unverified_everywhere", "a6_int::test_ext_a4_07_historical_project_loads_displays_and_is_unverifiable",
            "w1_01_contracts::test_project_with_newer_result_schema_fails_gracefully_and_is_not_touched", "qa:test_xver::CurrentReplay::test_xver02_strict_replay_identical_on_every_runtime"],
            kit=["D.*", "I.*", "59.*"], ata=["ATA-211"], reason="Baseline/adapter gate (ATA 39/39 frozen), inherited regression, historical records immutable/unverified."),
})

# ======================================================================================== acceptance groups (A-01 ..)
GRP = {
 "A-01": dict(disp="COVERED", ref="C01-C12", tests=["w1_02_stats::test_c07_type1_is_order_sensitive_pf021_reverse", "w1_02_stats::test_c07_undeclared_ss_type_is_refused_everywhere",
     "w1_02_ttests::test_welch_unequal_n_and_variance_and_explicit_orientation", "w0::test_w0_q01_incomplete_pairs_use_complete_pairs_only",
     "w1_02_stats::test_c09_repeated_measures_match_pf021_and_type_the_corrections", "w1_02_stats::test_c10_pairwise_contrasts_typed_against_pooled_t_oracle"],
     ata=["ATA-001", "ATA-002", "ATA-003", "ATA-101", "ATA-102", "ATA-103", "ATA-112", "ATA-113"],
     reason="Positive (mean differences, df, SS, GG, adjusted post-hoc) and negative (SS coding, unequal variance, incomplete pairs) executed; "
            "row-level gap C01 one-sample d/g CI (see capability crosswalk) does not touch the A-01 acceptance/negative list.",
     missing=""),
 "A-02": dict(disp="PARTIAL", ref="C18-C39", tests=["w1_03_rank::test_pf002_mann_whitney", "w1_03_rank::test_pf002_sign_test_and_all_zero_status",
     "w1_03_rank::test_exact_conditional_signed_rank_vs_enumeration", "w1_03_margin::test_pf005_bad_margin_refused_before_r",
     "w1_03_margin::test_noninferiority_every_design_and_direction_vs_scipy", "w1_03_rank::test_dunn_vs_independent_formula"],
     ata=["ATA-104", "ATA-105", "ATA-106", "ATA-107", "ATA-R02"],
     reason="Exact/asymptotic statistic and tail, margins, direction and family; ties/zeros, invalid margins, all-zero differences executed.",
     missing="Within C18-C39: C24 Fisher Monte Carlo (fisher_mc) unexecuted and r x c exact p only range-checked; C55-type design-adjusted not in group. "
             "(C23 / C27 verified only by inherited legacy tests, no typed CON record.)"),
 "A-03": dict(disp="COVERED", ref="C13", tests=["w1_04_robust_boot::test_pf010_every_archived_key", "w1_04_robust_boot::test_pf010_refusal_policies",
     "alpha3_ata_x14_fixes::test_w101_lm_robust_refuses_tables_of_another_covariance", "qa:test_x14::Scoring::test_typed_record_error_is_not_a_pass"],
     kit=["A3.robust.hc3"], ata=["ATA-108", "ATA-213"], reason="All covariance entries / t / df / CI; high leverage (PF010 variant), aliased design, wrong HC refused."),
 "A-04": dict(disp="COVERED", ref="C14", tests=["w1_04_robust_boot::test_pf017_paired_mean_bca_with_the_frozen_draw_manifest",
     "alpha3_audit22::test_aud22_03_failed_draws_are_refused", "w1_04_robust_boot::test_boot_two_group_resamples_within_groups",
     "w1_04_robust_boot::test_boot_degenerate_data_refused_and_bca_unavailable_when_undefined", "w1_04_robust_boot::test_boot_seed_reproducibility_and_change"],
     ata=["ATA-109"], reason="Resampling unit, seed, draw roster, intervals; failed draws, paired splitting, degenerate BCa."),
 "A-05": dict(disp="COVERED", ref="C43-C46", tests=["w1_05_glm::test_pf009_every_archived_key", "w1_05_glm::test_pf009_invalid_inputs_are_refused_before_fitting",
     "w1_05_glm::test_gamma_refuses_an_exposure_before_r", "w1_05_glm::test_pf009_likelihood_criteria_unavailable_for_quasi_and_gamma",
     "w1_05_glm::test_nb2_at_the_poisson_boundary_is_refused_with_a_reason"], kit=["A3.glm.poisson"], ata=["ATA-110", "ATA-111"],
     reason="Coefficients, dispersion, covariance, offset, predictions; invalid count/exposure/Gamma outcome, quasi AIC, NB boundary."),
 "A-06": dict(disp="COVERED", ref="X03; X07", tests=["w1_06_effects::test_d_and_g_sign_follow_the_group_order", "w1_06_effects::test_unsupported_interval_without_reason_cannot_be_declared",
     "w1_registry::test_unknown_key_and_configuration_fail_closed", "w1_01_contracts::test_nothing_advertised_as_verified_and_legacy_stays_legacy",
     "w1_registry::test_test_identity_same_request_same_id_other_rows_other_id"], ata=["ATA-112", "ATA-113"],
     reason="Effect/denominator/null/units, typed identity, registry parity; reversed reference, wrong CI, unsupported advertised configuration. " + NOT_VERIFIED_NOTE + "."),
 "B-01": dict(disp="COVERED", ref="X01", tests=CAP["X01"]["tests"], ata=["ATA-102", "ATA-110"], reason=CAP["X01"]["reason"]),
 "B-02": dict(disp="COVERED", ref="P01-P12; C38-C39", tests=["w1_07_design::test_pf007_every_archived_key", "w1_07_design::test_invalid_designs_are_refused",
     "w1_07_design::test_unreachable_target_is_refused_not_truncated", "a6_tch::test_owner_decision_1_tost_power_matches_powertost_and_toster_on_the_whole_grid",
     "a6_tch::test_owner_decision_1_unsupported_designs_and_impossible_targets_are_refused", "a6_tch::test_owner_decision_1_noninferiority_direction_is_fixed_by_the_design",
     "w1_07_design::test_aud4b_01_clusters_are_whole_per_arm"], kit=["A3.design.two_t", "A6.equiv.power", "A6.design.*", "A7.power.*"], ata=["ATA-114"],
     reason="Scalar/curve agreement, integer boundary, direction, recruitment; invalid input, unsupported power, wrong allocation/margin. TOST/NI power per owner decision 1 (conditional)."),
 "B-03": dict(disp="COVERED", ref="X02", tests=CAP["X02"]["tests"] + ["w1_08_compare_mixed::test_registered_approaches_and_refusals"],
     kit=["A6.compare.different_data"], reason="Same rows, compatible estimands; different samples, REML fixed-effect LRT, quasi AIC refused. " + DEC5 + "."),
 "B-04": dict(disp="COVERED", ref="X04; C51", tests=CAP["X04"]["tests"] + ["w1_08_missing::test_participants_and_rows_are_kept_apart"],
     kit=["I.view.*", "I.realR.sample_ids"], reason="Row roster, overlapping missingness, sequential counts; same n different rows, pair split, no imputation."),
 "B-05": dict(disp="COVERED", ref="X05", tests=CAP["X05"]["tests"] + ["w1_08_reporting::test_unavailable_interval_is_named_not_zero"],
     kit=["B1.teach.*", "B1.finder.*"], ata=["ATA-112", "ATA-215"], reason="Facts trace to actual result; omitted warnings / invented statements controlled."),
 "B-06": dict(disp="COVERED", ref="X06", tests=CAP["X06"]["tests"], kit=["59.bundle.*", "A6.binding.*"], reason="Exact fresh R replay; tampered identity and historical unsupported replay refused."),
 "B-07": dict(disp="COVERED", ref="X11", tests=CAP["X11"]["tests"] + ["w1_08_plots::test_drawn_marks_are_the_stored_data_and_styling_never_runs_r"],
     kit=["A6.plot.*", "A7.band.*"], ata=["ATA-108", "ATA-211", "ATA-213"], reason="Plotted coordinates/interval type match fit; wrong grid/scale, no silent refit."),
 "B-08": dict(disp="COVERED", ref="X14", tests=["w1_09_persistence::test_failed_save_leaves_previous_file_untouched", "w1_09_persistence::test_validation_detects_a_truncated_write",
     "w1_09_persistence::test_autosave_recovery_cycle", "w1_09_persistence::test_aud4b_11_damaged_sidecars_are_skipped",
     "w1_01_contracts::test_old_project_is_migrated_on_demand_never_written", "backward_compat::test_P_save_creates_backup_then_v2",
     "a6_gui::test_profile_settings_recovery_snapshots_and_user_library_stay_in_the_profile"],
     kit=["A3.save.*", "A3.recovery", "A3.reopen.cycles", "A3.large.project"],
     reason="Atomic save, recovery, immutable history, settings; interrupted save, old schema, corrupted backup. Installer upgrade/rollback: " + V18 + "."),
 "B-09": dict(disp="COVERED", ref="X07; X05-X06", tests=["w1_09_interface::test_draft_roundtrip_through_a_saved_project", "w1_09_interface::test_disabled_actions_state_their_reason",
     "w1_09_interface::test_late_result_of_a_closed_project_is_not_recorded_in_the_new_one", "w1_09_interface::test_cancel_is_reported_without_a_modal_and_releases_the_page",
     "w1_08_missing::test_analysis_search_filters_the_tree", "a6_gui::test_ext_a5_05_every_page_fits_and_results_keep_their_width", "pb_iso::test_ext_a7_03_result_pages_withdraw_output_and_drop_late_completions"],
     kit=["B1.iso.*"], reason="Search, favourites/drafts, tab parity, responsive (offscreen) panels; lost drafts, unavailable methods, blocked UI. "
                              "Physical display scaling / accessibility qualification: " + V18 + "."),
 "C-01": dict(disp="COVERED", ref="X09; C43-C50; C54", tests=["a5_screen::test_req_01_poisson_and_quasipoisson_families_match_statsmodels", "a5_screen::test_req_01_nb2_and_gamma_families",
     "a5_screen::test_req_05_quasi_families_refuse_the_aic_rule", "a7_valid::test_owner_decision_2_offset_exactly_once_in_transfer_and_native_replay",
     "a7_valid::test_owner_decision_2_gamma_and_longitudinal_exposure_refused_with_capability", "a5_screen::test_req_01_family_qualification_refusals",
     "w1_01_contracts::test_amd_transfer_refusal_for_longitudinal_families_is_unchanged"],
     kit=["A5.amd.*", "A6.amd.exposure", "A7.amd.offset_once", "A7.amd.exposure_refused"], ata=["ATA-206"],
     reason="Ordinary fits precede AMD; invalid quasi likelihood, wrong offset, unsupported mixed family refused. " + DEC2 + "."),
 "C-02": dict(disp="COVERED", ref="X09", tests=["v135::test_counts_and_enumeration_match_bruteforce_oracle", "v12_discovery::test_H_equivalent_formulas_share_one_canonical_spec",
     "a4_predictor_order::test_budgeted_prefix_is_deterministic", "v135::test_cancel_mid_cache_stops_at_exact_cursor", "v135::test_large_counts_preserved_without_materializing",
     "a4_predictor_order::test_candidate_set_invariant_to_order_but_evaluation_order_differs"], kit=["58.*", "60.count", "60.cap.*"],
     reason="Exact small space, budget prefix, invariant set; duplicate model, wrong cursor, silent truncation."),
 "C-03": dict(disp="COVERED", ref="X09; X14", tests=["v135::test_adjusted_ranking_uses_log_tails", "v135::test_shared_selector_orders_underflowed_tails_and_ties",
     "a5_integrity::test_ext_a3_06_amd_ranking_requires_same_outcome_values", "a5_screen::test_req_01_glm_candidate_opens_as_the_exact_full_analysis",
     "a4_viz::test_visualize_model_uses_the_stored_full_analysis", "v135::test_historical_fixed_candidate_is_the_saved_model_not_the_current_index"],
     kit=["55.L.ranking", "55.L.underflow", "61.sort.*"], reason="Log ordering, family scores, same fit/sample transfer; wrong order, stale transfer, incompatible AIC."),
 "C-04": dict(disp="COVERED", ref="X08", tests=CAP["X08"]["tests"] + ["a5_screen::test_req_02_count_screening_matches_direct_glm"],
     kit=["A5.screen.*"], ata=["ATA-201"], reason="Per-test n, method/estimand, declared family, explicit transfer (screening never auto-selects; candidate list is not a fitted model)."),
 "C-05": dict(disp="COVERED", ref="X09; X08", tests=["a4_screening::test_matches_r_p_adjust", "a4_screening::test_extreme_log_values_match_independent_reference",
     "a5_screen::test_req_03_by_and_bonferroni_in_amd", "a5_screen::test_ext_a4_06_incomplete_rows_fail_and_are_not_adjusted",
     "v140a1::test_aud136_03_independent_multiplicity_oracle_and_family_check", "v135::test_adjusted_ranking_is_within_family"],
     kit=["A5.screen.adjusted", "A5.screen.arith", "A5.screen.family", "A5.screen.duplicate", "A5.amd.by", "55.C.family.*", "61.adj.oracle", "57.resume"],
     reason="Raw/adjusted log tails, counts, resume; missing/duplicate keys, wrong denominator, partial-as-full."),
 "C-06": dict(disp="PARTIAL", ref="C53-C56", tests=["survey::test_M_weighted_mean_and_se", "survey::test_M_survey_regression_matches_closed_form",
     "survey::test_M_invalid_weights_and_design_checks", "a6_val::test_req_04_rank_record_matches_native_svyranktest", "a5_screen::test_req_02_survey_refusals",
     "a5_screen::test_req_02_survey_binary_count_and_rank_screening"], kit=["A6.c56.supplement"], ata=["ATA-007"],
     reason="Design df/variance/domain/weights for means, svyglm, rank tests; invalid weights and ordinary method under a design refused.",
     missing="No executed adverse control for a wrong PSU or wrong strata declaration (design mis-specification); FPC designs (SurveyDesign.fpc, "
             "offered) never executed; survey-page design-adjusted crosstab (C55) only range-checked."),
 "C-07": dict(disp="COVERED", ref="X10", tests=CAP["X10"]["tests"] + ["a4_assistant::test_rules_are_deterministic", "a4_assistant::test_no_network_no_r_no_data"],
     kit=["A5.assist.*"], ata=["ATA-202"], reason="Deterministic eligible recommendations; contradictory input, unsupported suggestion, no automatic fit."),
 "C-08": dict(disp="COVERED", ref="X09; X14", tests=["a6_val::test_ext_a4_21_each_manifest_mutation_fails_on_its_own_check",
     "a6_val::test_ext_a4_21_participant_overlap_fails_on_unit_overlap", "a7_valid::test_owner_decision_1_ordinal_validation_metrics_match_independent_refits",
     "a5_screen::test_req_05_single_level_forecast_trains_on_earlier_rows_only", "pb_val::test_42a_02_refusal_matrix_defers_only_the_four_configurations",
     "pb_val::test_42a_02_grouped_and_time_gaussian_longitudinal_paths_still_validate"],
     kit=["55.L.*", "A6.split.roster", "A7.partition.*", "A7.amd.ordinal_metrics", "A7.amd.multinomial_metrics", "B1.val.*"], ata=["ATA-212"],
     reason="Exact partitions, training-only discovery, metrics; group/time leakage, invalid folds. GLMM/CLMM/MMRM/survey validation DEFERRED_APPROVED: " + D42A02 + "."),
 "C-09": dict(disp="COVERED", ref="X09; X14", tests=["v135::test_hard_fit_budget_counts_and_stops", "v135::test_resume_compatibility_matrix",
     "v135::test_cancel_with_inflight_batch_kills_and_records_nothing", "v136::test_budget_exactly_exhausted_with_work_remaining_is_partial_not_dispatched",
     "a4_predictor_order::test_changed_order_refuses_resume_even_when_retained_keys_still_match", "v135::test_resume_refused_on_changed_data_and_coding"],
     kit=["57.*", "60.*", "61.fingerprint_budget"], reason="Bounded enumeration, cancel/ack, exact resume, matched performance; stale cache, changed-order resume, late results."),
 "C-10": dict(disp="COVERED", ref="X07; X09", tests=["a5_integrity::test_ext_a4_07_visualize_model_skips_a_stored_analysis_of_another_fit",
     "a6_int::test_ext_a4_07_changed_data_is_a_mismatch_and_data_without_identity_unverifiable", "a5_viz::test_ext_a4_04_outliers_and_flexplot_data_need_consent",
     "a5_screen::test_req_01_glm_candidate_opens_as_the_exact_full_analysis", "pb_iso::test_ext_a7_03_discovery_late_full_analysis_code_and_search"],
     kit=["A6.binding.*", "A5.binding.*"], ata=["ATA-205", "ATA-209"], reason="Same fit and sample across reports/plots/code, consent; silent refit, data export leak, wrong transfer."),
 "D-01": dict(disp="COVERED", ref="X12", tests=["a4_viz::test_studio_page_builds_and_style_does_not_rebuild_payload", "a4_viz::test_studio_generate_stale_rejection_and_open_result",
     "a7_studio::test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save", "a7_studio::test_d8_plot_metadata_only_changes_prompt_transparently_and_stay_per_project"],
     kit=["A7.studio.*"], ata=["ATA-203", "ATA-210"], reason="Standalone and fitted entry points; wrong historical fit / auto-refit controlled."),
 "D-02": dict(disp="COVERED", ref="X13", tests=CAP["X13"]["tests"], kit=["A6.flexplot.fitted_refused"], ata=["ATA-207", "ATA-208"],
     reason="Raw layer values and pinned version verified; missing dependency degrades gracefully. Fitted flexplot REFUSED_BY_DESIGN: " + DEC4 + "."),
 "D-03": dict(disp="COVERED", ref="X12", tests=["a4_viz::test_ggplot_and_base_draw_exactly_the_payload", "a4_viz::test_drawing_scripts_fit_nothing",
     "a5_viz::test_ext_a4_18_export_verifies_the_drawn_layers_and_identity"], kit=["A5.studio.drawn.*", "A5.fitted.drawn"], ata=["ATA-203", "ATA-204"],
     reason="Canonical data drawn without recomputation; no geom_smooth replacement, wrong ribbon detected."),
 "D-04": dict(disp="COVERED", ref="X12; X07", tests=["a4_viz::test_engines_compatibility_and_no_silent_fallback"], reason="Deterministic compatible selection with reason; no estimand-changing fallback (flexplot never auto-selected)."),
 "D-05": dict(disp="COVERED", ref="X12", tests=["a4_viz::test_engines_compatibility_and_no_silent_fallback", "a4_viz::test_engine_or_style_change_keeps_payload_and_layers"],
     reason="Compatible override keeps fit/grid/interval; failed override does not silently change renderer."),
 "D-06": dict(disp="COVERED", ref="X12", tests=["a4_viz::test_fitted_payloads_equal_stored_panels_and_render", "a5_viz::test_req_10_prediction_grid_matches_an_independent_oracle",
     "pb_d10::test_req_10_mixed_gee_and_mmrm_standardized_slopes_contrasts_match_refits_with_42a_01_labels"], ata=["ATA-204"],
     reason="Explicit estimand, sample, prediction scale; fixed-part-only (zero random effects) labelled per 42A-01."),
 "D-07": dict(disp="COVERED", ref="X12; X02", tests=["a7_studio::test_req_08_09_same_payload_comparison_and_view_only_zoom_pan", "a5_viz::test_req_08_only_comparable_models_are_overlaid",
     "a6_viz::test_ext_a5_01_same_row_numbers_of_different_data_are_never_overlaid", "a6_viz::test_req_08_estimates_and_group_means_of_different_methods_are_compared"],
     kit=["A6.compare.different_data"], reason="Same payload for engines, comparable targets for models; different-data mode refused: " + DEC5 + "."),
 "D-08": dict(disp="COVERED", ref="X12", tests=["a4_viz::test_style_precedence_and_validation", "a4_viz::test_payload_id_tracks_statistics_not_style",
     "a4_viz::test_display_cap_is_deterministic_and_summaries_use_all_rows"], reason="Style-only changes leave payload invariant; no silent clipping."),
 "D-09": dict(disp="COVERED", ref="X12", tests=["a4_viz::test_display_cap_is_deterministic_and_summaries_use_all_rows", "a5_viz::test_req_09_tooltip_lookup_finds_the_drawn_row_without_recomputing",
     "a7_studio::test_req_08_09_same_payload_comparison_and_view_only_zoom_pan", "a4_viz::test_studio_generate_stale_rejection_and_open_result"],
     reason="Display-only cap, full-data analysis, stale plot rejected (offscreen Qt). Real-display check: " + V18 + "."),
 "D-10": dict(disp="COVERED", ref="X12; X03", tests=["a6_viz::test_req_10_conditional_standardized_factor_contrasts_and_exposure_match_independent_oracles",
     "a7_pred::test_req_10_spline_basis_predictions_and_prediction_interval_match_r_predict_on_a_refit", "pb_d10::test_req_10_class_probabilities_standardized_contrasts_and_slopes_match_refits_with_joint_covariance",
     "pb_d10::test_42a_03_remaining_refusals_are_individual_with_stable_ids_and_no_hidden_fit", "a6_viz::test_ext_a5_02_nonfinite_overflow_and_invalid_requests_are_refused_before_r"],
     kit=["B1.d10.*", "A7.pred.*", "A6.grid.*"], ata=["ATA-214"], reason="Grid, covariate policy, scale, contrasts, intervals (42A-03); wrong event/offset/weights refused."),
 "D-11": dict(disp="COVERED", ref="X12; X14", tests=["a4_viz::test_export_formats_sizes_and_manifest", "a5_viz::test_ext_a4_14_failed_or_cancelled_export_leaves_no_staging_or_bundle",
     "a6_int::test_ext_a5_06_too_long_destination_is_refused_before_anything_is_written", "a5_viz::test_ext_a4_04_outliers_and_flexplot_data_need_consent"],
     kit=["A5.studio.export", "A5.studio.consent", "A6.export.long_path"], reason="Dimensions, manifests, separate consent; raw point disclosure, unlisted file, overwritten folder."),
 "D-12": dict(disp="COVERED", ref="X06; X12", tests=["a4_viz::test_replay_script_runs_in_fresh_rscript", "a5_viz::test_ext_a3_04_visualization_code_draws_every_displayed_panel",
     "w1_08_plots::test_visualization_view_replays_in_fresh_r", "w1_08_code_views::test_no_view_calls_an_installer_or_downloader",
     "pb_d10::test_req_10_standardized_contrast_and_slope_code_replays_in_a_fresh_rscript"], reason="Plotted coordinates reproduced in fresh R; no silent package install."),
 "D-13": dict(disp="COVERED", ref="X12; X14", tests=["a4_viz::test_style_precedence_and_validation", "a7_studio::test_ext_a6_01_favourites_keyboard_recent_and_restart_restore_the_saved_plot",
     "a6_gui::test_req_06_studio_saved_favourites_and_recents_survive_save_and_reopen_per_project"], kit=["A7.studio.reopen"], ata=["ATA-210"],
     reason="Global/project/plot precedence; saved figures immutable, reopen without refit."),
 "D-14": dict(disp="COVERED", ref="X12; X13", tests=["a4_viz::test_check_rejects_tampered_payloads", "a5_viz::test_ext_a4_01_swapped_duplicated_and_relabelled_values_are_detected",
     "a6_viz::test_ext_a4_01_extra_incomplete_duplicate_missing_field_and_ragged_records", "a6_viz::test_ext_a5_02_malformed_or_edited_outputs_are_refused"],
     kit=["A6.drawn.extra_record", "A5.binding.*"], ata=["ATA-204", "ATA-205", "ATA-209"], reason="Actual renderer layer coordinates; tampered grid/CI, missing/extra keys, wrong scale."),
 "D-15": dict(disp="COVERED", ref="X07; X12", tests=["a4_viz::test_visualize_model_uses_the_stored_full_analysis", "a5_viz::test_req_11_validation_result_opens_in_the_studio",
     "a5_viz::test_req_11_survey_tables_are_drawn_exactly_and_bound_to_the_table", "a6_viz::test_req_11_metrics_and_per_row_values_are_labelled_distinctly",
     "a6_viz::test_ext_a4_07_missing_or_changed_script_fingerprint_is_refused_in_the_studio"], ata=["ATA-205", "ATA-209"],
     reason="AMD exact fit, separate actions, surfaces agree; duplicate refit, stale history, unsupported route refused."),
}

# ======================================================================================== Inherited gaps G01..G27
GAP = {
 "G01": dict(disp="COVERED", tests=["w1_02_anova::test_c12_hierarchical_step_matches_pf018_nested_keys", "w1_02_stats::test_c05_eta2_omega2_and_eta2_interval_match_pf026_and_pf037",
     "w1_03_margin::test_pf037_toster_raw_paired", "w1_registry::test_typed_welch_and_student_against_scipy"], ata=["ATA-112", "ATA-113", "ATA-001"],
     reason="Mean/effect inference by method, in the application (A1 + GUI)."),
 "G02": dict(disp="COVERED", tests=["w1_02_stats::test_c07_ss_types_match_pf021", "w1_02_stats::test_c07_empty_cell_is_refused_as_not_estimable",
     "w1_02_stats::test_c09_repeated_measures_match_pf021_and_type_the_corrections", "alpha3_audit12::test_aud12_01_mixed_unbalanced_genuine_data"], ata=["ATA-102"],
     reason="Estimability and repeated / mixed design variants (PF021; PF033 engines)."),
 "G03": dict(disp="COVERED", tests=["w1_02_stats::test_c11_aliased_design_is_typed_nonestimable", "w1_02_stats::test_c12_aliased_step_is_not_estimable",
     "w1_02_stats::test_c08_adjusted_means_and_contrast_match_pf032", "w1_02_stats::test_c11_mean_ci_and_prediction_interval_match_pf020"],
     reason="Aliasing, coding, sample (PF014B/016/018/032 configurations in the app)."),
 "G04": dict(disp="COVERED", tests=["w1_04_robust_boot::test_pf010_every_archived_key", "w1_04_robust_boot::test_pf010_refusal_policies"], ata=["ATA-108"],
     reason="HC0-HC5 approved (A-03); other covariance (cluster/survey/GLM robust) not approved and not offered (registry C13 limitations)."),
 "G05": dict(disp="COVERED", tests=["alpha3_audit22::test_aud22_03_failed_draws_are_refused", "w1_04_robust_boot::test_boot_degenerate_data_refused_and_bca_unavailable_when_undefined",
     "w1_04_robust_boot::test_pf017_paired_mean_bca_with_the_frozen_draw_manifest", "alpha3_audit22::test_aud22_03_bca_parameters_and_interval_must_agree"], ata=["ATA-109"],
     reason="Failed draws and statistic-specific BCa (BCa only for mean / paired mean)."),
 "G06": dict(disp="COVERED", tests=["w1_03_rank::test_exact_conditional_signed_rank_vs_enumeration", "w1_03_rank::test_exact_conditional_rank_sum_vs_enumeration",
     "w1_02_anova::test_c18_kendall_pf023_tied_asymptotic", "w1_03_rank::test_forced_exact_beyond_limit_is_refused_not_switched"],
     reason="Exact ties and interval variants (unavailable intervals typed with reasons)."),
 "G07": dict(disp="COVERED", tests=["w1_08_plots::test_linear_model_fitted_values_and_band_vs_statsmodels", "w1_08_plots::test_poisson_with_exposure_rates_and_band_vs_statsmodels",
     "a7_pred::test_req_10_lm_prediction_interval_is_opt_in_matches_statsmodels_and_needs_a_variance_source", "a4_viz::test_fitted_payloads_equal_stored_panels_and_render"],
     kit=["A5.fitted.*"], ata=["ATA-108", "ATA-204"], reason="Actual plot values and prediction uncertainty (PF053 conditional/marginal is 1.7.0 roadmap: " + ROADMAP + ")."),
 "G08": dict(disp="PARTIAL", tests=["w1_03_categorical::test_goodness_of_fit_vs_scipy_and_sparse_warning", "w1_03_categorical::test_two_proportions_zero_cell_and_no_variation",
     "association::test_G_zero_cells", "eda_categorical::test_F_crosstab_sparse_suggests_fisher"],
     reason="PF022 sparse cells and interval variants verified; PF060 (diagnostic accuracy) is 1.8.0 roadmap (" + ROADMAP + ").",
     missing="Sparse-table remedy Fisher Monte Carlo (assoc_table fisher_mc) unexecuted; r x c exact Fisher p has no reference value."),
 "G09": dict(disp="COVERED", tests=["w1_03_rank::test_pf002_signed_rank", "w1_03_rank::test_pf002_sign_test_and_all_zero_status", "w1_03_rank::test_pf012_statuses",
     "w1_03_categorical::test_pf002_binomial_boundary"], reason="Discrete / zero / exact conventions (PF002/012/023)."),
 "G10": dict(disp="COVERED", tests=["w1_03_margin::test_pf027_noninferiority_both_directions", "w1_03_margin::test_pf027_boundary_margins_at_the_ci_limits",
     "w1_03_margin::test_rationale_recorded_and_context_test_labelled"], ata=["ATA-107", "ATA-R02"], reason="Prespecified margin (rationale recorded) and direction."),
 "G11": dict(disp="COVERED", tests=["w1_02_stats::test_c40_separated_term_is_typed_not_estimable", "w1_02_stats::test_c40_binary_logit_typed_against_pf024"], ata=["ATA-005"],
     reason="Separation flagged, actual estimator (no bias reduction)."),
 "G12": dict(disp="COVERED", tests=["w1_05_glm::test_pf009_every_archived_key", "a7_valid::test_owner_decision_2_gamma_and_longitudinal_exposure_refused_with_capability"],
     reason="Native GLM conventions (PF014B/028/029B). Count mixed (PF052, 1.7.0) and ZIP/hurdle (PF059, 1.8.0) are roadmap-only (" + ROADMAP + "); not offered (registry C43); " + DEC2 + "."),
 "G13": dict(disp="COVERED", tests=["w1_05_glm::test_pf009_likelihood_criteria_unavailable_for_quasi_and_gamma", "a5_screen::test_req_05_quasi_families_refuse_the_aic_rule",
     "w1_08_compare::test_count_models_aic_only_between_ordinary_likelihoods"], reason="Quasi criteria refusal and eligibility."),
 "G14": dict(disp="COVERED", tests=["a7_valid::test_owner_decision_2_offset_exactly_once_in_fit", "w1_05_glm::test_no_offset_factor_predictor_and_missing_rows_vs_statsmodels",
     "a6_val::test_req_01_exposure_offset_matches_statsmodels"], kit=["A7.amd.offset_once", "A6.plot.exposure_tenfold"], ata=["ATA-110"],
     reason="Link, exposure, covariance convention."),
 "G15": dict(disp="NOT_IN_V1_4_SCOPE", tests=["analyses::test_mediation"],
     reason="PF063 (OLS path) and PF065 (linear indirect effect) are 1.9.0 'Future roadmap only' (" + ROADMAP + "); Rev4 C47 'Retain inherited ... "
            "no new causal mediation'. Inherited mediation retained (see C47, PARTIAL for missing adverse control)."),
 "G16": dict(disp="COVERED", tests=["mixed_families::test_gee_matches_statsmodels", "qa:test_negative_controls::EvidenceControls::test_pf025_gee_binding_detects_wrong_cluster_sandwich",
     "mixed_families::test_I_kr_matches_pbkrtest_directly", "v13::test_P0_01_gee_keeps_working_correlation_and_reports_qic"], kit=["56.*"], ata=["ATA-006", "ATA-008"],
     reason="QIC and baseline (PF025/034C/035). PF049-PF054 advanced/refit mixed scope are 1.7.0 roadmap (" + ROADMAP + ")."),
 "G17": dict(disp="COVERED", tests=["v136::test_workbook_sheets_have_distinct_identities_everywhere", "v140a1::test_aud136_01_raw_values_are_immutable_or_reidentified",
     "a6_val::test_ext_a4_21_participant_overlap_fails_on_unit_overlap", "w1_08_missing::test_sequential_flow_reconciles_and_matches_masks"],
     kit=["I.*", "57.wb.*"], ata=["ATA-212"], reason="Imported identity, missingness, leakage (PF013/031). PF042-044 (MI) are 1.5.0 roadmap."),
 "G18": dict(disp="NOT_IN_V1_4_SCOPE", tests=["analyses::test_cronbach_alpha"],
     reason="PF045-048 (1.6.0), PF062-067 (1.9.0), PF080-085 (1.12.0) are 'Future roadmap only' (" + ROADMAP + "); Rev4 C52 'no EFA/agreement expansion'. Existing Cronbach alpha retained."),
 "G19": dict(disp="PARTIAL", tests=["survey::test_M_invalid_weights_and_design_checks", "a6_val::test_req_04_rank_record_matches_native_svyranktest",
     "a5_screen::test_req_02_survey_screening_matches_direct_survey_calls"], ata=["ATA-007"],
     reason="Lonely-PSU policy (error unless explicit 'adjust') and domain = subset() of the full design verified.",
     missing="FPC (finite population correction) designs are offered (analysis/survey.py SurveyDesign.fpc) but no executed test or reference uses them."),
 "G20": dict(disp="COVERED", tests=["w1_07_design::test_minimal_n_and_mde_invariants", "w1_07_design::test_pf015_regression_signed_t_and_clusters",
     "w1_07_design::test_aud4b_02_04_previous_n_and_planned_n_and_mde_failure"], reason="Integer boundaries, allocation and tails (PF015/041B)."),
 "G21": dict(disp="NOT_IN_V1_4_SCOPE", tests=["w1_07_design::test_pf015_regression_signed_t_and_clusters"],
     reason="Full model-refitting / known-covariance power is PF054, 1.7.0 'Future roadmap only' (" + ROADMAP + "); Rev4 P01-P12 are analytic designs only "
            "(P12 'approximation only'). PF015 analytic part covered."),
 "G22": dict(disp="COVERED", tests=["w1_07_assessment::test_lm_breusch_pagan_outliers_leverage_against_own_formulas", "w1_07_assessment::test_logistic_separation_influence_and_native_warning",
     "w1_07_assessment::test_count_and_gamma_assessment_rows"],
     reason="In-scope diagnostics/warnings (PF016/018/039) verified; DHARMa simulated residuals not offered (PF039 'PASS_LIMITED, documented DHARMa ties limitation'). "
            "PH (PF056 Cox) and ROC (PF061) are 1.8.0 roadmap (" + ROADMAP + ")."),
 "G23": dict(disp="COVERED", tests=["a6_tch_c56::test_owner_decision_3_rev1_teaching_library_hash_preserved", "a6_tch_c56::test_c56_native_svyranktest_results_teach_at_every_level_and_style",
     "teaching::test_teaching_code_reproduces", "w1_08_reporting::test_every_builder_has_a_card_or_generic_text", "pb_teach::test_ext_a7_01_valid_controls_generate_parsable_code_and_native_intervals"],
     kit=["B1.teach.*"], ata=["ATA-215"], reason="Runtime rendering, code and reproduction of Teaching rev1 + C56 supplement."),
 "G24": dict(disp="COVERED", tests=["v135::test_counts_and_enumeration_match_bruteforce_oracle", "v135::test_resume_refused_on_changed_data_and_coding",
     "a6_val::test_ext_a4_21_each_manifest_mutation_fails_on_its_own_check"], kit=["57.*", "58.*", "60.*"], reason="App enumeration, cache and leakage (PF029B-031)."),
 "G25": dict(disp="PARTIAL", tests=["qa:test_adapter::Tests::test_archived_key_inventory", "qa:test_x18::Pure18::test_contract_and_case_map_are_reproduced_and_pinned",
     "qa:test_negative_controls::StatusVocabulary::test_nc20_controller_has_no_not_applicable_status", "ata_pilot::test_seam_module_is_the_reviewed_adapter_worker",
     "ata_pilot::test_gui_seam_isolates_every_qsettings_object"],
     ata=["ATA-001", "ATA-215"], reason="ATA adapter 0.8.0 frozen run on c311f9b build: 37 CONTRACT_PASS + 2 REFUSAL_PASS, A3 32 GUI_PASS, anchors 55/55 (review exit 2 = 'not an acceptance verdict' by design).",
     missing=PEND + "; ATA A2 workflow and A4 offline/performance layers are not implemented in the adapter (inventory note: 'not A2 workflows, not A4')."),
 "G26": dict(disp="COVERED", tests=["a4_viz::test_engines_compatibility_and_no_silent_fallback", "a7_studio::test_ext_a6_01_favourites_keyboard_recent_and_restart_restore_the_saved_plot",
     "a5_viz::test_req_07_flexplot_routes_are_numerically_verified"], kit=["A7.studio.*"], ata=["ATA-207", "ATA-210"], reason="Engine switching, history and plot values (PF020/038/053-in-scope)."),
 "G27": dict(disp="PARTIAL", tests=["v136::test_acceptance_checks_cannot_pass_vacuously", "v140a1::test_aud136_04_preflight_rejects_before_any_case_or_r"],
     kit=["D.*", "I.*", "55.*", "56.*", "57.*", "58.*", "59.*", "60.*", "61.*"],
     reason="Corrective/inherited acceptance executed on the frozen Windows build (kit 276/276) and full pytest at c311f9b.",
     missing="Independent (reviewer) Windows acceptance of the corrective/inherited items is still pending by definition; clean-machine install "
             "is an owner-approved deferral; " + V18 + "."),
}

# ======================================================================================== NC01..NC22, ATA-W01..W07
NCD = {
 "NC01": ["test_nc01_changed_coefficient_same_rows", "test_nc01_audit_recomputes_even_with_rebuilt_manifest"],
 "NC02": ["test_nc02_zero_and_out_of_range_p", "test_nc02_pearson_p_zero", "test_nc02_cancellation_zero_vs_genuine_underflow", "test_nc02_tiny_nonzero_p_where_reference_underflows"],
 "NC03": ["test_nc03_exceptional_and_wrong_types", "test_string_or_bool_typed_native_values_refused"],
 "NC04": ["test_nc04_missing_duplicate_table_and_row", "test_extra_table_is_not_ignored"],
 "NC05": ["test_nc05_swapped_term_labels", "test_nc05_swapped_factor_direction", "test_nc05_capture_group_mapping", "test_nc05_swapped_contrast_labels", "test_nc05_prediction_grid_row_order"],
 "NC06": ["test_nc06_changed_data_same_size", "test_nc06_changed_fit_input_same_size", "test_nc06_changed_membership_same_n"],
 "NC07": ["test_nc07_tamper_without_manifest", "test_nc07_unlisted_extra_file"],
 "NC08": ["test_nc08_tamper_value_and_claims_consistently"],
 "NC09": ["test_nc09_failed_case_never_falls_back"],
 "NC10": ["test_nc10_mode_and_runtime_provenance", "test_nc10_claimed_frozen_mode_without_executable", "test_nc10_frozen_evidence_reviewed_as_wrong_executable"],
 "NC11": ["test_nc11_missing_result_is_blocked_not_pass", "EndToEndControls::test_nc11_crash", "EndToEndControls::test_nc11_timeout",
          "EndToEndControls::test_nc11_killed_after_reporting_completed", "EndToEndControls::test_nc11_killed_after_writing_its_result"],
 "NC12": ["test_nc12_baseline_refusal_passes", "test_nc12_fit_executed_despite_refusal_case", "test_nc12_session_or_artifacts_left_behind",
          "test_nc12_r_started_or_wrong_reason", "test_nc12_refusal_case_must_be_the_declared_request", "test_nc12_not_refused_is_fail"],
 "NC13": ["test_nc13_warning_or_message_is_review", "test_nc13_nonconverged_logistic", "test_unexpected_r_stderr_is_review", "test_stderr_allowlist_is_per_case"],
 "NC15": ["test_nc15_missing_displayed_metric", "test_nc15_missing_native_covariance"],
 "NC16": ["test_nc16_gee_fixed_scale_or_other_corstr", "test_nc16_gee_scale_convention_mismatch_fails", "test_pf025_gee_binding_detects_wrong_cluster_sandwich"],
 "NC17": ["ArchitectureControls::test_nc17_worker_refuses_existing_output", "ArchitectureControls::test_nc17_worker_rejects_unknown_case"],
 "NC18": ["test_nc18_unsafe_archive_entries"],
 "NC19": ["ArchitectureControls::test_nc19_worker_has_no_oracle_access", "ArchitectureControls::test_nc19_worker_command_carries_no_reference_paths"],
 "NC20": ["test_nc20_claimed_not_applicable_is_rejected", "StatusVocabulary::test_nc20_controller_has_no_not_applicable_status"],
 "NC21": ["test_nc21_baseline_gui_pass", "test_nc21_displayed_number_wrong", "test_nc21_misrounded_display", "test_nc21_false_underflow_and_blank_p",
          "test_nc21_displayed_rows_swapped", "test_nc21_table_not_displayed", "test_nc21_gui_path_computed_other_numbers", "test_nc21_clipboard_drops_a_value",
          "test_nc21_precision_loss_is_a_display_defect", "test_nc21_clipboard_label_or_row_order", "test_nc21_gui_session_identity",
          "test_nc21_displayed_n_used", "test_nc21_gui_run_on_other_dataset_or_exe"],
 "NC22": ["test_nc22_omitted_case"],
}
NC_EXTRA = {   # executed app-level / frozen evidence that complements the harness control
 "NC03": dict(kit=["D.NUM-*", "D.X-*"]),
 "NC12": dict(ata=["ATA-R01", "ATA-R02"]),
 "NC14": dict(tests=["v136::test_partial_bootstrap_chunks_and_budget_inside_a_chunk", "v136::test_cancelled_validation_replays_committed_scope_only",
                     "v136::test_budget_exactly_exhausted_with_work_remaining_is_partial_not_dispatched", "v136::test_each_field_family_tamper_fails_with_a_named_check"],
              kit=["55.L.partial.*", "60.budget100", "60.cap.short"]),
 "NC21": dict(ata=["ATA-001", "ATA-215"]),
}
WF = {
 "ATA-W01": dict(tests=["v136::test_owner_diagnostic_num_id_sel_cases_on_generated_verifier", "v136::test_complete_reproduction_verifies_every_field",
                        "v136::test_each_field_family_tamper_fails_with_a_named_check", "v136::test_evidence_csv_round_trip_into_r"],
                 kit=["D.*", "55.L.id.*", "55.L.repro.exact_identity_checks"]),
 "ATA-W02": dict(tests=["v136::test_owner_summary_cases_sum01_to_sum07", "v136::test_partial_bootstrap_chunks_and_budget_inside_a_chunk",
                        "v135::test_reproduction_verifies_everything_and_catches_tampering", "v135::test_reproduction_na_safe_failed_draw_comparison"],
                 kit=["55.C.boot", "55.C.id.*", "55.L.tamper.*"]),
 "ATA-W03": dict(tests=["v136::test_transaction_policy_negative_controls", "v136::test_portable_exports_never_reuse_a_folder", "v136::test_audit_export_goes_to_a_new_folder",
                        "v136::test_multiple_results_get_separately_bound_bundles", "v136::test_adversarial_round2_port_reused_folders_and_exact_cap",
                        "v136_gui::test_reports_export_asks_consent_and_writes_a_new_folder", "v136_gui::test_validation_panel_export_goes_to_new_folders_with_consent"],
                 kit=["59.audit.folders", "59.reports.*"]),
 "ATA-W04": dict(tests=["v136::test_cancel_before_and_after_first_chunk_and_late_cancel", "v136::test_lost_worker_and_invalid_response_are_uncommitted_and_counters_unknown",
                        "v136::test_cancelled_validation_replays_committed_scope_only"], kit=["55.L.partial.*", "60.cancel", "60.cancel_latency", "60.precancel"]),
 "ATA-W05": dict(tests=["v136::test_exact_budget_boundary_holdout", "v136::test_budget_exactly_exhausted_with_work_remaining_is_partial_not_dispatched",
                        "v136::test_zero_budget_runs_nothing", "v136::test_exact_budget_complete_and_one_short_partial_real_r"], kit=["60.cap.*", "58.modeD", "57.resume"]),
 "ATA-W06": dict(tests=["v136::test_workbook_sheets_have_distinct_identities_everywhere", "v136::test_content_identity_definition",
                        "v136::test_identity_survives_project_save_reopen_and_reimport", "v136::test_legacy_identity_is_unverified_everywhere",
                        "v136::test_workbook_sheets_fit_differently_in_one_worker_both_orders", "v136_gui::test_legacy_search_dialog_title_says_unverified"],
                 kit=["57.wb.*", "I.*"]),
 "ATA-W07": dict(tests=["v136::test_historical_report_exports_the_original_view_or_refuses", "v136::test_historical_one_sample_t_real_r_seed_change",
                        "v136_gui::test_code_dialog_refuses_unprovable_history_and_saves_provable"], kit=["59.*"]),
}


def nc_rows():
    plan = open("/mnt/e/sx_pb_full2/qa/ata_adapter/reference/Acceptance_Test_Plan.md", encoding="utf-8").read()
    titles = dict(re.findall(r"^\| (NC\d\d) \| ([^|]+)\|", plan, re.M))
    wtitles = dict(re.findall(r"^\| (ATA-W0\d) / AUD135-0\d \| ([^|]+)\|", plan, re.M))
    rows = []
    for i in range(1, 23):
        nc = f"NC{i:02d}"
        extra = NC_EXTRA.get(nc, {})
        tests = [("qa:test_negative_controls::" + (t if "::" in t else "EvidenceControls::" + t)) for t in NCD.get(nc, [])]
        tests += extra.get("tests", [])
        r = dict(tests=tests, kit=extra.get("kit", []), ata=extra.get("ata", []))
        ev = fmt(r)
        adapter_ids = [t for t in ev["exact_tests"].split("; ") if t.startswith("qa/")]
        all_pass_noenv = bool(adapter_ids) and all(noenv.get(a) == "passed" for a in adapter_ids)
        if nc == "NC14":
            disp, why, miss = "COVERED", ("No A1 harness case carries bootstrap / validation (W0.04); executed on the workflow path: inherited "
                                          "pytest at c311f9b and kit cases 55/60 on the frozen build."), ""
        elif all_pass_noenv:
            disp, why, miss = "COVERED", ("Harness control executed at the pinned tree in the preliminary no-env adapter run "
                                          "(final_evid/adapter/adapter_noenv.xml: all cited nodes passed); env-run JUnit pending."), ""
        else:
            disp = "PARTIAL"
            why = "Harness negative control (W0.04 mapping) exists at c311f9b."
            if extra.get("ata") or extra.get("kit"):
                why += " Complementary frozen-build evidence executed (see kit/ATA columns)."
            miss = PEND + " (these nodes need ATA_FIXTURES_ZIP / archives; skipped in the preliminary no-env run)."
        rows.append(dict(rev4_id=nc, title=titles.get(nc, "").strip(), disposition=disp, **ev, decision_or_reason=why, missing=miss))
    for w, d in WF.items():
        ev = fmt(d)
        rows.append(dict(rev4_id=w, title=wtitles.get(w, "").strip(), disposition="COVERED", **ev,
                         decision_or_reason="ATA-G4: dedicated real-execution tests (inherited pytest at c311f9b, real R where marked in W0.05) and "
                                            "the matching acceptance-kit cases on the frozen Windows build. The ATA adapter itself has no A2 workflow "
                                            "layer ('not A2 workflows'); not needed for ATA-G4 per Acceptance_Test_Plan ('existing v1.3.6 gate evidence remains authoritative').",
                         missing=""))
    return rows


# ---------------------------------------------------------------------------------------------------------- writers
COLS = ["rev4_id", "title", "disposition", "exact_tests", "test_outcomes", "adapter_noenv_prelim", "kit_checks", "ata_cases",
        "decision_or_reason", "missing"]


def write(name, rows, extra_cols=()):
    cols = COLS[:2] + list(extra_cols) + COLS[2:]
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
    return collections.Counter(r["disposition"] for r in rows)


def rev4(path):
    return list(csv.DictReader(open(REV4 / path, encoding="utf-8-sig")))


def main():
    summary = {}
    rows = []
    for r in rev4("testing/Capability_Contract_Register.csv"):
        d = CAP[r["id"]]
        rows.append(dict(rev4_id=r["id"], title=r["name"], rev4_remaining_checks=r["remaining_checks"], disposition=d["disp"], **fmt(d),
                         decision_or_reason=d.get("reason", ""), missing=d.get("missing", "")))
    assert len(rows) == 82
    summary["rev4_capability_crosswalk.csv"] = write("rev4_capability_crosswalk.csv", rows, ("rev4_remaining_checks",))

    rows = []
    for r in rev4("approved_specifications/Statistical_Acceptance_Matrix_rev1.csv"):
        d = GRP[r["test_group"]]
        rows.append(dict(rev4_id=r["test_group"], title=r["decision"], capability_links=r["capability_links"],
                         rev4_negative_controls=r["negative_controls"], disposition=d["disp"], **fmt(d),
                         decision_or_reason=d.get("reason", ""), missing=d.get("missing", "")))
    assert len(rows) == 40
    summary["rev4_acceptance_groups_crosswalk.csv"] = write("rev4_acceptance_groups_crosswalk.csv", rows, ("capability_links", "rev4_negative_controls"))

    rows = []
    for r in rev4("testing/Decision_Execution_Matrix.csv"):
        d = GRP[r["test_group"]]
        ev = fmt(d)
        cases = "; ".join(x.split(" ")[0] for x in ev["ata_cases"].split("; ") if x.startswith("ATA-")) if ev["ata_cases"] else ""
        rows.append(dict(rev4_id=r["test_group"], title=r["decision"], work_task=r["work_task"], disposition=d["disp"], **ev,
                         exact_case_ids=cases, candidate_commit=COMMIT,
                         raw_evidence=("pytest: docs/v1.4.0-beta.1/final_evidence/test_nodes_c311f9b.csv + junit/ (f576518); "
                                       "kit: StatExplore_v1.4.0-beta.1_Acceptance_Results_20261208_180714_144.zip results.csv; "
                                       "ATA: ATA_Pilot_20261208_181545_f7421e21.zip (frozen_c311f9b)"),
                         audit_disposition="PENDING independent audit (Fable / external review not performed here)",
                         decision_or_reason=d.get("reason", ""), missing=d.get("missing", "")))
    assert len(rows) == 40
    summary["rev4_decision_execution_crosswalk.csv"] = write(
        "rev4_decision_execution_crosswalk.csv", rows, ("work_task", "exact_case_ids", "candidate_commit", "raw_evidence", "audit_disposition"))

    rows = []
    for r in rev4("testing/Inherited_Gap_Register.csv"):
        d = GAP[r["id"]]
        rows.append(dict(rev4_id=r["id"], title=r["remaining_focus"], prior_reference=r["prior_reference"], disposition=d["disp"], **fmt(d),
                         decision_or_reason=d.get("reason", ""), missing=d.get("missing", "")))
    assert len(rows) == 27
    summary["rev4_inherited_gaps_crosswalk.csv"] = write("rev4_inherited_gaps_crosswalk.csv", rows, ("prior_reference",))

    rows = nc_rows()
    assert len(rows) == 29
    summary["nc_ata_w_crosswalk.csv"] = write("nc_ata_w_crosswalk.csv", rows)
    for k, v in summary.items():
        print(k, dict(v))


if __name__ == "__main__":
    main()
