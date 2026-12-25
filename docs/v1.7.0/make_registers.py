"""Builds the v1.7.0 decision, defect and requirements-traceability registers from the repository records (never
hand-edited), following docs/v1.6.3/make_registers.py one version further (quoted CSV, LF). v1.7.0 contains the internal
v1.6.4 corrections (never released separately). Nothing of the v1.6.3 qualification is transferred: qualification fields
stay PENDING until a qualification run of the frozen v1.7.0 candidate is bound (the qualification register itself is
docs/v1.7.0/register_v1.7.0.csv, written by docs/v1.7.0/make_register.py; the capability register by
docs/v1.7.0/make_capability_register.py).

Usage:
    python docs/v1.7.0/make_registers.py [--check]

Outputs (docs/v1.7.0/):
- decision_register_v1.7.0.csv          OWN-170-*, INT-170-* and the open owner questions of DECISIONS_v1.7.0.md + every
                                        v1.6.3 row carried unchanged (column v170_note appended)
- defect_register_v1.7.0.csv            every v1.6.3 row carried unchanged (columns fix_commit / test_ids / v170_note
                                        appended; FREEZE163-02 / -03 marked SUPERSEDED_BY_V170_ROW) + the v1.7.0 rows: the
                                        v1.6.4 corrections, every finding of the v1.6.4 milestone review (R164-*) and of
                                        the group reviews B / C / D / E / G (R170<group>-*), and the records findings
- requirements_traceability_v1.7.0.csv  the 716 v1.6.3 rows carried byte for byte (columns v170_change /
                                        v170_implementation / v170_tracker_row appended) + one row per requirement of
                                        spec 02 sections A - E and the v1.6.4 corrections (tracker rows C01 - C04)
Every test node named in the v1.7.0 rows must exist (file + `def <name>(`, `*` = prefix with at least one match): the
build refuses otherwise. Statuses: CORRECTED (fix commit + tests; verification on the frozen build pending), OPEN,
DISCLOSED, OWNER_DECISION. `--check` exits 1 when a written file differs from what the records give now.
"""
from __future__ import annotations

import csv
import io
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
V163 = ROOT / "docs" / "v1.6.3"
VERSION = "1.7.0"
PENDING = "PENDING"
DATE = "2026-12-24"
STATUSES = {"CORRECTED", "OPEN", "DISCLOSED", "OWNER_DECISION"}
FROZEN = "3d2316f9"      # build commit of the frozen v1.7.0 candidate (set by the freeze records commit after the build)
REC7 = "workstream rec7 commit on v170/rec (docs/v1.7.0/WS_REC7_NOTES.md)"
RV164 = "review164/REVIEW_v164.md (private review folder)"
RV = "review170/{}/REVIEW_{}.md (private review folder)"

# ---- test node shorthands -------------------------------------------------------------------------------------------
T = {k: f"tests/test_{v}.py::" for k, v in {
    "fs": "v170_integ_fx2_stats", "fg": "v170_integ_fx2_gui",
    "ia": "v170_integ_admissibility", "ie": "v170_integ_engine", "ig": "v170_integ_gui", "ip": "v170_integ_paths",
    "a163": "v164_aud163", "run": "v164_runner", "reg": "v170_register", "cfo": "v170_cfa_oracle",
    "cfr": "v170_cfa_routes", "inf": "v170_sem_infra", "gm": "v170_gui_model", "gf": "v170_gui_fit",
    "g1": "v170_gui_review1", "inv": "v170_meas_invariance", "qual": "v170_meas_quality", "orc": "v170_oracle",
    "pb": "v170_path_bootstrap", "pm": "v170_path_models", "rr": "v170_res_results", "rv1": "v170_res_review1",
    "rvw": "v170_res_rviews", "rp": "v170_res_project", "rs": "v170_res_stress", "rt": "v170_res_teach",
    "kit": "v170_kit", "kc": "v170_kit_cases", "fq": "v170_kit_fq170", "rel": "v170_kit_release",
    "k163": "v163_kit_cases", "ta": "v163_time_audit", "rec": "v170_register_records"}.items()}


def n(key: str, *names: str) -> list[str]:
    return [T[key] + x for x in names]


# ---- defect register: v1.7.0 rows ------------------------------------------------------------------------------------
# (id, kind, severity, area, summary, evidence, decision_ids, status, origin, fix_commit, test_ids)
D = []


def defect(did, kind, sev, area, summary, evidence, dec, status, origin, fix, tests):
    D.append((did, kind, sev, area, summary, evidence, dec, status, origin, fix, tests))


A1, A2 = "ce425e22 (v164/fix); review round 1 eb0a2603", "ce425e22 (v164/fix); review round 1 eb0a2603"
defect("AUD163-001", "AUDIT_FINDING", "P2 (handoff 01: treat as P2)", "D03 Date / time coding (core/structure.py)",
       "invalid UTC offset fields (+01:60, +00:99, -0060) were normalised by pandas into a valid, shifted time; now the "
       "signed offset fields (hours 00-23, minutes 00-59, both signs, colon and compact) are validated before parsing "
       "for observations and origins; typed refusal d03.reshape.invalid_spec, no write; +02:00 control 3,600 s",
       "docs/v1.7.0/v1.6.4/CORRECTIONS_v1.6.4.md; time_audit_matrix_v1.6.4.csv; tracker C01", "OWN-164-01",
       "CORRECTED", "v1.6.3 follow-up audit (handoff 01)", A1,
       n("a163", "test_AUD163_001_*") + ["docs/v1.7.0/make_excel_checklist_v170.py (C6)"])
defect("AUD163-002", "AUDIT_FINDING", "P2 (handoff 01: blocking pending route confirmation; route API-only, OWN-164-02)",
       "D03 Date / time coding (core/structure.py _instant_key / _fixed_timestamp)",
       "two fall-back folds of one aware wall time (New York 2025-11-02 01:30, fold 0 / 1) in object storage merged into "
       "one instant through the per-value cache; now keyed by wall time, UTC offset and tzinfo, instant from Python's "
       "astimezone(UTC): both orders give two visits, one eligible person, a 3,600 s gap; naive civil time never given a "
       "zone; production routes supply no object-dtype aware datetimes (API-only exposure)",
       "docs/v1.7.0/v1.6.4/CORRECTIONS_v1.6.4.md (route exposure); tracker C02", "OWN-164-02", "CORRECTED",
       "v1.6.3 follow-up audit (handoff 01)", A2, n("a163", "test_AUD163_002_*"))
defect("FREEZE163-02", "FREEZE_FINDING", "P3 (runner tooling; no product impact)",
       "runner root length vs nested-runner stages (tools/fq170/f170_root.py; f170_rules.STAGE_DEPTH)",
       "v1.6.3 runner F163 accepted a 10-character root although v163_kit reached 260 characters; v1.7.0 derives the root "
       "limit per planned stage from measured assembly depths (Q1 limit 6 characters, set by v170_kit; owner rounds 20) "
       "and refuses before any stage. CORRECTED in the successor runner F170: the frozen build 3d2316f9's Q1 ran all 91 stages "
       "(v163_kit / v164_runner / v170_kit nested runners included) from a 5-character runner root without a path failure, "
       "and the bound runner refuses 9- and 10-character roots before any stage (register F003); the v1.6.3 'accepted P3' "
       "disposition was the integrator's, not an owner authorization (re-record: owner question INT-170-09)",
       "docs/v1.7.0/v1.6.4/RUNNER_v1.6.4.md; docs/v1.7.0/WS_KIT_NOTES.md (FREEZE163-02 wired); register F003; "
       "Q1 SX_F170_Q1_20261225_045328_1ef95870.zip (c19373fa3d10fc80); docs/v1.7.0/WS_FREEZE_NOTES.md (attempt 6)",
       "INT-170-09", "CORRECTED", "v1.6.3 freeze (carried)", "7d034208 (v164/run); eb0a2603; wired 8a996023 (v170/kit); verified on the frozen build 3d2316f9 (Q1)",
       n("run", "test_FREEZE163_02_*") + n("fq", "test_F170_root_rule_per_stage_measured_depths_and_boundaries",
                                           "test_F170_measured_assembly_depth_is_the_declared_depth"))
defect("FREEZE163-03", "FREEZE_FINDING", "P3 (runner tooling; no product impact)",
       "stage containment, interruption, cleanup and sealing (tools/fq170/f170_proc.py; f170.stage_loop)",
       "a stage blocked in observe() could leave its child process tree running and writing after the stage was hashed; "
       "v1.7.0 contains every stage tree (Job Object), records interrupted attempts append-only and seals evidence with "
       "late-write detection; demonstrated on a real stage of the source tree (dev evidence, not a frozen-build result). "
       "CORRECTED: on the frozen build 3d2316f9 (runner modules of its bound F170 runner, its source tree) a real stage "
       "(v164_runner) was interrupted by the operator stop file, its tree killed and verified dead, the attempt sealed and "
       "kept append-only, the resume refused while the stop file existed, attempt 2 passed in a fresh folder, both seals "
       "verify, no late writes, unrelated control process alive (14 / 14 checks; register F004); the clean Q1 / Q2 rounds "
       "sealed with late-write detection",
       "docs/v1.7.0/v1.6.4/RUNNER_v1.6.4.md; docs/v1.7.0/WS_KIT_NOTES.md (FREEZE163-03 wired); register F004; "
       "frozen-runner demonstration DEMO_F170.json (e6c785b3b3a242c9); Q1 SX_F170_Q1_20261225_045328_1ef95870.zip sealed (c19373fa3d10fc80)",
       "INT-170-09", "CORRECTED", "v1.6.3 freeze (carried)", "7d034208 (v164/run); eb0a2603; wired 8a996023 (v170/kit); verified on the frozen build 3d2316f9 (Q1 + interrupt demonstration)",
       n("run", "test_FREEZE163_03_*") + n("fq", "test_F170_runner_stage_loop_interrupt_resume_and_seal_in_the_assembled_runner"))

R164 = [   # id, severity, area, summary, status, fix, tests, decision
    ("R164-01", "P2", "records / merge", "test_V170REG_public_records_have_no_host_paths failed on the merged v164/all: "
     "three merged v1.6.4 documents held host evidence paths; replaced by neutral labels, test scope not narrowed",
     "CORRECTED", "eb0a2603", n("reg", "test_V170REG_public_records_have_no_host_paths"), "none"),
    ("R164-02", "P3", "AUD163-002 spring gap", "the new refusal of non-existent aware wall times applied to object "
     "storage only (accepted in native tz-aware storage, as Timestamp objects and after save / reopen) and refused input "
     "45b4b87 accepted; reverted to the 45b4b87 reading, the refusal is now owner proposal OWN-164-02",
     "CORRECTED", "eb0a2603", n("a163", "test_AUD163_002_nonexistent_wall_time_keeps_v163_behaviour_R164_02"),
     "OWN-164-02"),
    ("R164-03", "P3", "AUD163-002 regression", "an aware datetime whose tzinfo.dst() returns None raised a raw ValueError "
     "(45b4b87 encoded it); the zone round trip is gone, encodes [0, 3600] as on 45b4b87", "CORRECTED", "eb0a2603",
     n("a163", "test_AUD163_002_tzinfo_dst_none_encodes_as_v163_R164_03"), "none"),
    ("R164-04", "P3", "FREEZE163-02 / -03 status", "the runner fixes existed only as successor modules with unit tests; "
     "no runner called them. Wired into runner F170 (8a996023); accepted on the frozen build 3d2316f9: Q1 from a 5-character "
     "root and the interrupt / resume / seal demonstration on its runner (Q1 SX_F170_Q1_20261225_045328_1ef95870.zip)", "CORRECTED",
     "8a996023 (wiring); verified on the frozen build 3d2316f9 (Q1 + interrupt demonstration, registers F003 / F004)",
     n("fq", "test_F170_runner_modules_wiring_stage_lists_and_refusals"), "INT-170-09"),
    ("R164-05", "P3", "red evidence, runner", "12 of the 14 runner tests are red on 45b4b87 only because the successor "
     "module is absent; only the two boundary tests reproduce the defect. Stated in RUNNER_v1.6.4.md; the register does "
     "not count the 12 as defect reproductions", "DISCLOSED", "eb0a2603 (records)",
     n("run", "test_FREEZE163_02_v163_kit_boundary_limit_minus_1_limit_plus_1"), "none"),
    ("R164-06", "P4", "runner sealing", "verify_attempts ignored any file added below a retry_* folder of a sealed "
     "attempt; now only retry_* folders recorded in the session are skipped", "CORRECTED", "eb0a2603",
     n("run", "test_FREEZE163_03_unrecorded_retry_folder_under_sealed_attempt_is_reported_R164_06"), "none"),
    ("R164-07", "P4", "runner sealing", "a stale <zip>.partial blocked every later seal; now recorded (name, bytes, "
     "SHA-256) and removed; a non-file .partial still refuses", "CORRECTED", "eb0a2603",
     n("run", "test_FREEZE163_03_stale_partial_is_recorded_and_does_not_block_sealing_R164_07"), "none"),
    ("R164-08", "P4", "AUD163-002", "_fixed_timestamp(pd.NaT) raised a raw ValueError (latent only); NaT excluded from "
     "the aware branch: 'a missing date (NaT)' again", "CORRECTED", "eb0a2603",
     n("a163", "test_AUD163_002_fixed_timestamp_nat_is_a_missing_date_R164_08"), "none"),
    ("R164-09", "P4", "AUD163-002", "a spring-gap aware origin was refused with the generic hint; moot after the R164-02 "
     "revert (accepted as on 45b4b87)", "CORRECTED", "eb0a2603",
     n("a163", "test_AUD163_002_nonexistent_wall_time_keeps_v163_behaviour_R164_02"), "OWN-164-02"),
    ("R164-10", "P4", "performance", "object columns of distinct aware datetimes encode about 35% slower (100k values "
     "0.9 s -> 1.2 s); text and numeric coding unchanged. Not changed (performance note)", "DISCLOSED", "-",
     ["-"], "none"),
    ("R164-11", "P4", "records", "V163_LINEAGE.md section 4 quotes the owner's chat sentence authorizing the v1.6.3 "
     "publication (no identifier); the owner should confirm it may stay", "OWNER_DECISION", "-", ["-"], "OQ170-01"),
    ("R164-12", "P4", "records", "the time-audit matrix and CORRECTIONS named build ce425e22, not the reviewed head; Build "
     "column set to the final corrective commit eb0a2603 with green evidence of that round", "CORRECTED",
     "eb0a2603; 220481e8 (records)", ["docs/v1.7.0/v1.6.4/time_audit_matrix_v1.6.4.csv"], "none"),
    ("R164-R1-01", "P4", "AUD163-002 (found in the round-1 re-run)", "aware year 1 / 9999 values were refused as out of "
     "range (45b4b87 encoded them); falls back to the 45b4b87 pd.Timestamp reading when astimezone(UTC) overflows",
     "CORRECTED", "eb0a2603", n("a163", "test_AUD163_002_aware_range_ends_keep_v163_values"), "none"),
]
for did, sev, area, s, st, fix, tests, dec in R164:
    defect(did, "REVIEW_FINDING", sev, area, s, RV164 + "; docs/v1.7.0/WS_FIX_NOTES.md (Review round 1)"
           + ("; frozen-build Q1 + interrupt demonstration (registers F003 / F004, WS_FREEZE_NOTES.md attempt 6)"
              if did == "R164-04" and FROZEN else ""), dec, st,
           "v1.6.4 milestone review (Fable) of 42682db4", fix, tests)

GROUP = {   # group -> (reviewed commit, fix round commit, notes file)
    "B": ("v170/cfa", "58fe12db", "docs/v1.7.0/WS_CFA_NOTES.md (Review round 1)"),
    "C": ("v170/path 80ef51ff", "merge 20b42727 (P2-1); P3 / P4 assigned to the integration workstream",
          "LATER.md carry-forward (review C GO; P3 / P4 for the integ fix round)"),
    "D": ("v170/meas f5e2c53b", "4cc19896", "docs/v1.7.0/WS_MEAS_NOTES.md (Review round 1)"),
    "E": ("v170/res 6dac57e3", "0b40e276", "docs/v1.7.0/WS_RES_NOTES.md (Review round 1)"),
    "G": ("v170/gui 51035ee7", "661d3445", "docs/v1.7.0/WS_GUI_NOTES.md (Review round 1)"),
}
# (rows assigned to the integration workstream were OPEN until v170/integ; dispositions updated at the freeze)
R170 = [   # group, id suffix, severity, area, summary, status, fix ('' = the group's fix round), tests, decision
    ("B", "P1-1", "P1", "admissibility verdict", "a NOT INTERPRETABLE solution was still presented as interpretable in "
     "the narrative, explanation, exports, diagram and GUI header; group B added admissibility.interpretable / reasons to "
     "the contract (SEM_API.md section 10); carried to every surface by integration (narrative, explanations, tables, "
     "exports, diagram, R views, GUI header)", "CORRECTED",
     "58fe12db (contract fields); 23794ba5 (v170/integ, every surface)",
     n("cfo", "test_B06_underidentified_flagged_before_interpretation") + n("ia", "test_INTEG_B06_*")
     + n("ig", "test_INTEG_B06_not_interpretable_header_on_the_page"), "none"),
    ("B", "P2-1", "P2", "inherited test", "a successor edit swallowed three inherited assertions behind a comment "
     "(test_v170_sem_infra.py); restored (chisq > 0, 0 <= cfi <= 1, rmsea >= 0)", "CORRECTED", "",
     n("inf", "test_ENG_ml_cfa_end_to_end"), "none"),
    ("B", "P2-2", "P2", "WLSMV SE / test convention", "the WLSMV standard-error convention was undisclosed and had no "
     "independent reference (DEV-170-B02); now explicit (information.bread pinned, recorded) with a source-derived oracle "
     "variant", "CORRECTED", "", n("cfo", "test_B04_wlsmv_se_and_test_statistics_vs_lavaan_convention_variant",
                                   "test_B04_lavaan_nacov_equals_outer_variant")
     + n("orc", "test_b04_lavaan_convention_variant_self_consistent"), "INT-170-04"),
    ("B", "P2-3", "P2", "GUI surfaces", "A01 EFA copy, B07 nested tests and modification indices are reachable only "
     "through the API (no GUI surface); integration added the GUI surfaces (Factor Analysis 'Copy to CFA / SEM', "
     "ModificationBox with explicit confirmation, NestedBox in the Compare tab)", "CORRECTED", "83e9b23e (v170/integ)",
     n("cfr", "test_A01_efa_copy_is_explicit_recorded_and_warns_on_same_cases", "test_MI_exploratory_only_and_apply_requires_confirmation")
     + n("ig", "test_INTEG_A01_efa_copy_from_the_factor_page_through_the_controller",
         "test_INTEG_B_modification_needs_confirmation_and_creates_a_version_then_nested_test",
         "test_INTEG_B07_nested_needs_two_current_fits"),
     "none"),
    ("B", "P3-1", "P3", "non-convergence", "non-convergence lost B's own explanation (test passed on lavaan's wording) and "
     "a not-interpretable fit got a 'descriptive' judgment; B's convergence text kept, judgment None + 'Not interpretable'",
     "CORRECTED", "", n("cfo", "test_B06_designed_nonconvergence_flagged")
     + n("cfr", "test_B06_factor_correlation_out_of_range_flagged"), "none"),
    ("B", "P3-2", "P3", "nested tests", "SB2001 with a non-positive cd was shown without a warning; now refused "
     "(sem.nested.negative_scaling, no statistic shown)", "CORRECTED", "",
     n("cfr", "test_B07_non_positive_sb2001_scaling_is_refused"), "none"),
    ("B", "P4-1", "P4", "nested wording", "confusing 'different analysed cases (1200 vs 1200 rows ...)' text; different "
     "rows and a different split are now named separately", "CORRECTED", "",
     n("cfr", "test_B07_grouping_difference_is_named"), "none"),
    ("B", "P4-2", "P4", "cross-loading prompts", "the merge hid lavaan's 'modindices ignores equality constraints' "
     "caveat; recorded and stated in the note", "CORRECTED", "",
     n("cfr", "test_B02_one_factor_fixed_free_and_equality_constraints"), "none"),
    ("B", "P4-3", "P4", "EFA -> CFA overlap", "the overlap warning needed identical content; cases now matched by row of "
     "the imported data when the row count is unchanged (conservative)", "CORRECTED", "",
     n("cfr", "test_A01_overlap_still_warned_after_a_value_edit"), "none"),
    ("B", "P4-4", "P4", "successor edit", "the res review test accepted whichever label matched; now requires "
     "'(robust)' and that lavaan's robust values exist", "CORRECTED", "",
     n("rv1", "test_RV1_P2_robust_fit_sentence_names_every_variant"), "none"),
    ("C", "P2-1", "P2", "DEV-170-01 scope", "PLAN.md said ML and MLR are pinned to BFGS / reltol 1e-14 but only ML was; "
     "MLR got neither the pin nor the predeclared information options. Pinned for MLR at the cfa/path merge",
     "CORRECTED", "20b42727", n("cfo", "test_B02_mlr_robust_se_and_standard_fit", "test_B02_mlr_scaled_test_vs_corrected_oracle_variant"),
     "INT-170-01"),
    ("C", "P3-1", "P3", "bootstrap seed", "a seed outside the R integer range (2^31, 2^40) passes validation; the fit runs "
     "and the bootstrap block fails after R ran (shown, not silent); now refused before R (sem.options.unsupported)",
     "CORRECTED", "8011466d (v170/integ)", n("pb", "test_C07_unsupported_routes_are_refused_before_r")
     + n("ie", "test_INTEG_seed_outside_r_integer_range_refused_before_r", "test_INTEG_largest_r_integer_seed_is_accepted"),
     "none"),
    ("C", "P3-2", "P3", "disturbance_on_path", "sem.paths.disturbance_on_path refuses identified non-bow models "
     "(m ~ x; y ~ m; x ~~ y) with the wrong reason 'in general not identified'; conservative refusal acceptable, wording "
     "corrected (refusal kept, reason no longer claims non-identification)", "CORRECTED", "8011466d (v170/integ)",
     n("pm", "test_PATH_recursive_models_with_covariances_are_accepted")
     + n("ie", "test_INTEG_descendant_covariance_wording_does_not_claim_non_identification"), "none"),
    ("C", "P4-1", "P4", "interaction refusal ids", "lowercase xwith, A^2, I(A*B), int := A*B are refused before R under "
     "generic ids instead of the latent-interaction explanation (nothing fitted, source kept); now the latent-interaction "
     "id (observed powers: sem.model.observed_interaction)", "CORRECTED", "8011466d (v170/integ)",
     n("pm", "test_C08_syntax_interaction_keeps_previous_model_and_text")
     + n("ie", "test_INTEG_C08_interaction_forms_get_the_latent_interaction_id_in_syntax",
         "test_INTEG_C08_stored_interaction_names_get_the_latent_interaction_id",
         "test_INTEG_C08_observed_power_is_an_observed_product_not_a_latent_one"), "none"),
    ("C", "P4-2", "P4", "test strength", "test_C08_latent_mediation_and_group_comparison_remain_available checks the "
     "interaction refusal with pytest.raises only, not the id sem.model.latent_interaction; now asserts the id",
     "CORRECTED", "8011466d (v170/integ)",
     n("pm", "test_C08_latent_mediation_and_group_comparison_remain_available"), "none"),
    ("C", "P4-3", "P4", "test coverage", "no committed test for covariate-adjusted mediation, cov(a1, a2) in the delta SE "
     "of ind_total, std_all of defined effects, unit-variance invariance of std_all, RNG restore after bootstrap "
     "(reviewer probes pass); committed tests added", "CORRECTED", "8011466d (v170/integ); 412e3a6b",
     n("pb", "test_C07_seed_replay_is_identical_and_counts_recorded")
     + n("ip", "test_INTEG_C05_covariate_adjusted_parallel_mediation_and_std_all_vs_numpy",
         "test_INTEG_C07_bootstrap_restores_the_callers_rng_state_in_fresh_r"), "none"),
    ("C", "P4-4", "P4", "mediation parsing", "_effects_parse skips a defined value lavaan does not return; a later "
     "definition referring to it would raise KeyError (theoretical: lavaan returns every := row); now a row error "
     "(unverified), never a KeyError", "CORRECTED", "8011466d (v170/integ)",
     n("pm", "test_MED_expression_evaluation_and_kinds")
     + n("ie", "test_INTEG_effects_parse_missing_component_is_unverified_not_a_crash"), "none"),
    ("D", "P1-1", "P1", "latent means", "with the structural family and equal intercepts, the intercept of an endogenous "
     "factor was reported as a latent mean difference; latent means now only for exogenous factors, endogenous ones "
     "listed as regression intercepts, all-endogenous refused", "CORRECTED", "",
     n("inv", "test_D04_endogenous_factor_intercept_is_never_a_latent_mean",
       "test_D04_all_factors_endogenous_gives_no_latent_means"), "INT-170-07"),
    ("D", "P2-1", "P2", "binary latent means", "latent means came from a step the app refuses as not nested; refused when "
     "the comparison into the chosen step is unavailable, with the step's inseparable notes", "CORRECTED", "",
     n("inv", "test_D03_binary_and_three_category_items_are_not_tested_like_continuous"), "INT-170-07"),
    ("D", "P2-2", "P2", "DEV-170-D01 oracle", "the oracle, not lavaan or the app, was wrong for the MLR Yuan-Bentler "
     "(mplus) scaling; corrected oracle variant lavaan_yb_mplus (DEV-170-03)", "CORRECTED", "2e44aa3c (v170/cfa)",
     n("inv", "test_D02_mlr_scaled_difference_vs_corrected_oracle_variant")
     + n("cfo", "test_B02_mlr_scaled_test_vs_corrected_oracle_variant"), "INT-170-03; INT-170-05"),
    ("D", "P3-1", "P3", "xfail size", "the strict xfails hid the size of the partial and D04 estimate mismatches; the tests "
     "bound them (3 recorded cells < 1.3e-6); under the BFGS pin they agree within 1e-6 and the xfail was removed",
     "CORRECTED", "4cc19896; df8e73c7 (xfail removed under the pin)",
     n("inv", "test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6"), "INT-170-05"),
    ("D", "P3-2", "P3", "ordinal HTMT", "the ordinal HTMT table did not label its scale; scale column (latent-response "
     "scale, polychoric) and note", "CORRECTED", "",
     n("qual", "test_QUAL_ordinal_values_carry_latent_response_scale_labels"), "none"),
    ("D", "P3-3", "P3", "omega with cross-loadings", "omega with cross-loadings was the total common-variance omega; both "
     "shown (composite, implied / observed denominator, and factor-only implied) with a note", "CORRECTED", "",
     n("qual", "test_QUAL_cross_loading_refuses_ave_and_labels_general_omega"), "none"),
    ("D", "P4-1", "P4", "test strength", "one always-true assertion replaced by '\"inseparable\" not in st[\"thresholds\"]'",
     "CORRECTED", "", n("inv", "test_D03_binary_and_three_category_items_are_not_tested_like_continuous"), "none"),
    ("D", "P4-2", "P4", "HTMT signs", "HTMT used absolute correlations without saying so; pairs recorded in "
     "negative_correlations and named in the row note", "CORRECTED", "",
     n("qual", "test_QUAL_mixed_item_direction_blocks_unit_weight_omega"), "none"),
    ("D", "P4-3", "P4", "plain multigroup latent means", "plain multigroup fits showed latent means without the gate; "
     "labelled as a parameter listing, not a comparison. GUI part (never present those rows as mean comparisons) "
     "belongs to integration (done: the GUI labels the listing, not a mean comparison)", "CORRECTED",
     "4cc19896 (analysis side); 83e9b23e (v170/integ, GUI presentation)",
     n("inv", "test_D02_multigroup_overview_and_per_group_tables")
     + n("ig", "test_INTEG_D_invariance_runner_partial_release_and_multigroup_listing"), "none"),
    ("E", "P1-1", "P1", "publication export", "the export leaked the host temp path and shipped a 'complete' script with "
     "no data check; portable relative script with a data SHA-256 check, NOT_AVAILABLE reason otherwise", "CORRECTED", "",
     n("rv1", "test_RV1_P1_publication_bundle_has_no_host_paths_and_replays_only_on_its_data",
       "test_RV1_P1_in_app_exact_view_stops_on_other_session_data"), "none"),
    ("E", "P2-1", "P2", "second-order diagram", "second-order loadings were drawn through other ellipses (wrong factor "
     "attribution); higher-order factors on their own row", "CORRECTED", "",
     n("rv1", "test_RV1_P2_second_order_factor_on_its_own_row_and_no_loading_crosses_a_node"), "none"),
    ("E", "P2-2", "P2", "disturbance covariance", "a disturbance covariance between endogenous factors was labelled and "
     "narrated as a factor correlation", "CORRECTED", "",
     n("rv1", "test_RV1_P2_disturbance_covariance_is_labelled_as_such"), "none"),
    ("E", "P2-3", "P2", "robust fit sentence", "the MLR / WLSMV fit sentence mixed variants without naming them; each "
     "index labelled robust / scaled / standard", "CORRECTED", "",
     n("rv1", "test_RV1_P2_robust_fit_sentence_names_every_variant"), "none"),
    ("E", "P3-1", "P3", "stale labels", "stale labelling depended on the caller; labels now inside views, explanation, "
     "narrative and diagram. The GUI must pass the project (render_result / narrative / explanation / result_views): "
     "integration (done)", "CORRECTED", "0b40e276 (APIs); 83e9b23e (v170/integ, GUI wiring)",
     n("rv1", "test_RV1_P3_stale_labels_inside_views_explanation_narrative_and_diagram")
     + n("ig", "test_INTEG_E01_result_views_levels_rviews_diagram_and_publication"), "none"),
    ("E", "P3-2", "P3", "raw recorded script", "the inherited in-app 'complete' view could replay on other session data; "
     "every SEM view and export is now guarded, but the raw recorded result.script still reads the shared session "
     "data.csv unchecked (infra / engine: embed the data check); the recorded script now stops unless the analysed "
     "CSV's SHA-256 matches", "CORRECTED", "0b40e276 (views and exports guarded); 8011466d (v170/integ) (recorded script)",
     n("rv1", "test_RV1_P1_in_app_exact_view_stops_on_other_session_data")
     + n("ie", "test_INTEG_recorded_script_checks_its_input_and_replays_bit_identically",
         "test_INTEG_portable_copies_replace_the_embedded_check"), "none"),
    ("E", "P3-3", "P3", "synthetic labelling", "the worked-example export was not labelled synthetic everywhere "
     "(diagrams, results table, manifest)", "CORRECTED", "",
     n("rv1", "test_RV1_P3_worked_example_outputs_are_labelled_synthetic"), "OQ170-02"),
    ("E", "P3-4", "P3", "diagram footer", "the footer was clipped on narrow figures", "CORRECTED", "",
     n("rv1", "test_RV1_P3_no_diagram_text_outside_the_figure"), "none"),
    ("E", "P3-5", "P3", "cancel with no request in flight", "not a stale or incorrect-result risk (verified); residual "
     "UX gap: a Stop pressed with no R request in flight is not honoured, so that run's result is delivered",
     "DISCLOSED", "-", n("rs", "test_RES_E03_cancellation_mid_fit_kills_r_keeps_previous_fit_and_recovers"), "none"),
    ("E", "P4-1", "P4", "diagram", "exogenous observed variance not drawn; now drawn ('var ...')", "CORRECTED", "",
     ["tests/test_v170_res_results.py"], "none"),
    ("E", "P4-2", "P4", "diagram", "fixed values shown as '1 (fixed)'; now '1.00 (fixed)'", "CORRECTED", "",
     ["tests/test_v170_res_results.py"], "none"),
    ("E", "P4-3", "P4", "narrative", "the narrative writes 'lavaan 0.7.4' (R's version text; lock 0.7-4); not changed",
     "DISCLOSED", "-", ["-"], "none"),
    ("E", "P4-4", "P4", "narrative", "'Cases used' printed raw preflight fragments; one 'Sample flow' line", "CORRECTED",
     "", ["tests/test_v170_res_results.py"], "none"),
    ("E", "P4-5", "P4", "teaching text", "SEM01 inputs wording on two-indicator identification corrected (manifest "
     "regenerated, problems 0)", "CORRECTED", "", n("rt", "test_RES_teach_library_validates_with_sem_lessons_and_routes"),
     "none"),
    ("E", "P4-6", "P4", "diagram legend", "the 'fixed' legend did not cover fixed exogenous variances", "CORRECTED", "",
     ["tests/test_v170_res_results.py"], "none"),
    ("G", "1", "P2", "fit display", "a fit finishing while another model version is selected was shown as the current "
     "result of the selected version", "CORRECTED", "",
     n("g1", "test_R1_G1_fit_of_another_version_is_not_shown_as_current",
       "test_R1_G1_version_switching_locked_while_a_fit_runs"), "none"),
    ("G", "2", "P2", "missing-data choice", "the builder silently replaced FIML with listwise when the estimator changed",
     "CORRECTED", "", n("g1", "test_R1_G2_estimator_switch_never_changes_fiml_silently",
                        "test_R1_G2_ordered_with_fiml_gives_the_foundation_reason"), "none"),
    ("G", "3", "P2", "ID detection (foundation)", "a sequential numeric ID named patient_id was accepted as an indicator; "
     "token-based ID names and sequential-integer detection (sem.model.sequential_id, explicit confirmation)",
     "CORRECTED", "", n("g1", "test_R1_G3_token_based_id_names", "test_R1_G3_id_label_and_names_refused_as_indicators",
                        "test_R1_G3_sequential_integer_column_needs_explicit_confirmation"), "none"),
    ("G", "4", "P3", "backtick column", "the builder raised an uncaught exception for a column name with a backtick",
     "CORRECTED", "", n("g1", "test_R1_G4_backtick_column_not_eligible_and_builder_refusal_typed"), "none"),
    ("G", "5", "P3", "unapplied edits", "unapplied edits were discarded without warning when another view changed the "
     "model", "CORRECTED", "", n("g1", "test_R1_G5_*"), "none"),
    ("G", "6", "P3", "stale reason", "wrong stale reason ('model changed') when the data changed during the fit; a fit "
     "whose data changed while running is never bound", "CORRECTED", "",
     n("g1", "test_R1_G6_data_change_during_fit_labelled_data_changed",
       "test_R1_G6_fit_whose_data_changed_while_running_is_never_bound"), "none"),
    ("G", "6-ENG", "P3", "engine data read", "engine.fit reads the dataset object on the R thread, so a data edit during a "
     "fit can race with that read; the GUI no longer binds such a fit (R170G-6), the engine itself is unchanged",
     "CORRECTED", "8011466d (v170/integ) (engine.snapshot taken on the GUI thread)",
     n("g1", "test_R1_G6_fit_whose_data_changed_while_running_is_never_bound")
     + n("ie", "test_INTEG_snapshot_has_request_identity_and_ignores_later_edits",
         "test_INTEG_controller_dispatches_the_snapshot_not_the_live_dataset"), "none"),
    ("G", "7", "P3", "diagram keyboard", "diagram nodes were not keyboard-usable (focus, selection, delete) and the view "
     "did not re-fit on resize", "CORRECTED", "", n("g1", "test_R1_G7_diagram_keyboard_route"), "none"),
    ("G", "7-LABELS", "P3", "large-model labels", "labels are illegible at 'fit view' for large models (6 factors x 6 "
     "items); known limitation: zoom + re-fit on resize, no denser layout (GUI notes G-8)", "DISCLOSED", "-", ["-"],
     "none"),
    ("G", "8", "P3", "builder column", "builder column clipped at 300 px (GUI notes G-9); 360 px and shorter texts",
     "CORRECTED", "", n("g1", "test_R1_G9_builder_buttons_fit_the_column"), "none"),
    ("G", "9", "P4", "reports list", "the Reports page did not mark stale SEM results (GUI notes G-10)", "CORRECTED", "",
     n("g1", "test_R1_G10_reports_page_marks_sem_results_and_copy_meta_is_own"), "none"),
    ("G", "9-PVAL", "P4", "p-value display", "p-values below 1e-16 display as '0' in the compact table (exact value in "
     "the tooltip; inherited formatter); now displayed as '<1e-16'", "CORRECTED", "8011466d (v170/integ)",
     n("ie", "test_INTEG_p_values_below_1e16_are_never_shown_as_zero"), "none"),
    ("G", "10", "P4", "compare copy", "a compare copy shared the SemModel meta dict of the original; meta deep-copied",
     "CORRECTED", "", n("g1", "test_R1_G10_reports_page_marks_sem_results_and_copy_meta_is_own"), "none"),
]
for g, sfx, sev, area, s, st, fix, tests, dec in R170:
    reviewed, fixround, notes = GROUP[g]
    defect(f"R170{g}-{sfx}", "REVIEW_FINDING", sev, f"group {g}: {area}", s,
           RV.format(g, g) + "; " + notes, dec, st, f"independent review {g} of {reviewed}",
           fix or fixround, tests)

FX2 = [   # final independent review of the integrated candidate d5a6570c (HOLD) -> workstream fix2 (v170/fix2 1c133d76)
    ("F-1", "P1", "identification", "an unidentified model was reported interpretable under unit-variance scaling + ML "
     "(rank test on the raw observed information with an absolute tolerance); now a scale-free rank test on the "
     "equilibrated, constraint-projected expected and observed information, same criterion for every scaling and "
     "estimator", "b57db6ca", n("fs", "test_FX2_F1_*")),
    ("F-2", "P1", "invariance sequences", "inadmissible invariance / structural steps were presented as usable; every "
     "step now gets the admissibility verdict, the sequence stops at the first unusable step and later comparisons, "
     "latent means and Wald tests are withheld with the reason", "d24b3b31", n("fs", "test_FX2_F2_*")),
    ("F-3", "P2", "FIML sample", "FIML with observed predictors failed the sample check and withheld steps were still "
     "tabulated; lavaan's own row rule is now applied and stated (owner disclosure OWN-FX2-01), withheld steps show no "
     "statistics", "d24b3b31", n("fs", "test_FX2_F3_*")),
    ("F-4", "P3", "cluster variable", "a declared cluster-role variable was silently ignored; a specific design notice "
     "and assumptions line", "136d7816", n("fs", "test_FX2_F4_declared_cluster_variable_gets_a_specific_notice")),
    ("F-5", "P3", "table marks", "the other tables of a NOT INTERPRETABLE fit were unmarked; every table now carries the "
     "verdict", "5fbfe96f", n("fs", "test_FX2_F5_every_table_of_a_flagged_fit_carries_the_verdict")),
    ("F-7", "P1", "Compare tab", "the Compare tab showed a NOT INTERPRETABLE fit without the verdict", "5fbfe96f",
     n("fg", "test_FX2_F7_F8_compare_tab_and_modification_box_on_nonconverged_fit",
       "test_FX2_F7_control_interpretable_fit_unmarked")),
    ("F-8", "P1", "modification indices", "modifications could be applied from an unusable fit; refused with "
     "sem.cfa.modification_not_interpretable", "5fbfe96f",
     n("fs", "test_FX2_F8_modification_refused_from_unusable_fit")
     + n("fg", "test_FX2_F7_F8_compare_tab_and_modification_box_on_nonconverged_fit")),
    ("F-9", "P1", "stale invariance / nested", "invariance and nested results stayed current after model or data changes "
     "and could be exported; now labelled PREVIOUS and refused by the export guard", "5fbfe96f",
     n("fg", "test_FX2_F9_invariance_and_nested_panels_go_stale")),
    ("F-10", "P2", "xlsx export", "the xlsx export of a flagged fit carried no verdict; every sheet starts with it",
     "5fbfe96f", n("fs", "test_FX2_F10_xlsx_verdict_on_every_result_sheet")),
    ("F-11", "P3", "saved R code", "'Save R code' wrote the session temp path; the saved view uses a neutral data locator "
     "and flagged published scripts start with the verdict", "5fbfe96f; 136d7816",
     n("fs", "test_FX2_F11_saved_view_has_no_session_temp_path")),
    ("F-13", "P2", "MLR robust vcov", "a singular robust (sandwich) covariance of the estimates was accepted or flagged "
     "as 'not identified'; separate standard-errors check on the (robust) vcov with its own reason and refusal id "
     "sem.cfa.se_unreliable, SE / z / p / CI withheld (re-review round)", "c372ec5b",
     n("fs", "test_FX2_F13_*")),
    ("F-14", "P3", "preflight", "the preflight positive-definiteness check depended on variable units; judged on the "
     "correlation matrix (re-review round)", "ca44da1f", n("fs", "test_FX2_F14_preflight_covariance_check_is_scale_free")),
    ("F-6-12", "P4", "test hygiene", "the DEV-170-D02 allowance removed (both comparisons at the PLAN 1e-6); wording, "
     "explicit WLSMV options in invariance, 'pvalue < .001' in the Compare tab, a stronger slot-binding assertion",
     "e435bc9d", n("inv", "test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6")),
    ("F-15", "P3", "withheld SEs", "for a fit with unreliable standard errors the SE / z / p / CI were still shown in "
     "defined effects and the standardized solution; now withheld in every block except the bootstrap (re-review 2)",
     "759fd284", n("fs", "test_FX2_F15_se_unreliable_withholds_ses_in_every_block")),
    ("F-16", "P3", "verdict reason", "a numerically ill-conditioned observed information of an identified model was "
     "called non-identification; now a numerical-conditioning reason (re-review 2)", "759fd284",
     n("fs", "test_FX2_F16_numerical_conditioning_is_not_called_non_identification")),
    ("LB-1", "P3", "names with line breaks", "result / version names with line breaks could become R lines in the "
     "Sensitivity view or a tampered slot; reduced to one line (re-review 2)", "7c0c7d84",
     n("fs", "test_FX2_line_break_names_never_become_r_lines")),
    ("ACC-1", "P1", "frozen build", "the PyInstaller spec excluded matplotlib while viz/sem_diagram.py imports it: the SEM "
     "diagram (GUI and export) and kit S170 A03 / E01 failed in the frozen exe (independent acceptance run on the built "
     "portable of 94b87fd2); matplotlib bundled, the self-test renders a SEM diagram, a test refuses excluded imported "
     "modules", "f8844083", ["tests/test_v170_integ_fx2_spec.py"]),
    ("ACC-2", "P2", "R worker leak", "AppState.r_session() could start two R workers when two threads asked at once and "
     "leaked one (an orphan Rscript until exit; found by the real-display kit of da12531a: S170.E03 no-orphan check); "
     "a lock makes one worker per session; the E03 check and the kit-end 'no R left' check are baseline-relative",
     "c0ddc9ac", ["tests/test_v170_integ_fx2_rleak.py"]),
    ("H-1", "P3", "privacy", "host work paths in the v1.7.0 package lock, tests and notes; replaced by neutral labels "
     "(lock pin updated)", "136d7816; 47aa3658; 1c133d76",
     n("fs", "test_FX2_privacy_lock_notes_and_tests_have_no_host_work_paths")),
]
for sfx, sev, area, s, fix, tests in FX2:
    defect(f"R170F-{sfx}", "REVIEW_FINDING", sev, f"final review: {area}", s,
           "review170/FINAL/REVIEW_FINAL.md (private review folder); docs/v1.7.0/WS_FIX2_NOTES.md",
           "OWN-FX2-01" if sfx == "F-3" else "none", "CORRECTED",
           "independent final review of the integrated candidate d5a6570c", fix + " (v170/fix2)", tests)

defect("REC7-01", "RECORDS_FINDING", "P3 (historical record tests; no product impact)",
       "v1.6.0 extension hook EDU_CODE_ROUTES vs the historical capability registers",
       "the v1.7.0 education-code route edu.sem is registered through the v1.6.0 EDU_CODE_ROUTES hook "
       "(extensions/ws_sem_res.py), so every historical capability-register generator (v1.6.0 -> v1.6.3, which derive "
       "their rows from the live code) now yields one extra row and their committed registers no longer regenerate: "
       "test_V160_capability_register_is_generated_and_has_every_live_id, test_REL161 / REL162 / "
       "REL163_capability_register_is_generated_from_the_live_code fail deterministically in a fresh interpreter (not "
       "order-dependent; nothing else differs). SEM_API.md states the historical register must not grow. Fix options for "
       "integration: register edu.sem outside the v1.6.0 hook (as SEM refusals are), or a reviewed successor rule in "
       "the four historical tests that removes exactly the ids the v1.7.0 register declares NEW (V170_NEW_IDS)",
       "docs/v1.7.0/WS_REC7_NOTES.md; docs/v1.7.0/WS_INTEG_NOTES.md (section 5, REC7-01)", "none", "CORRECTED",
       "workstream rec7 investigation (kit notes item 3a); fixed by integration (option a: edu.sem through the "
       "v1.7.0-scoped hook V170_EDU_CODE_ROUTES, v1.6.x registers unchanged)", "a6b69294 (v170/integ)",
       ["tests/test_v160_ifix_round3.py::test_V160_capability_register_is_generated_and_has_every_live_id",
        "tests/test_v161_records.py::test_REL161_capability_register_is_generated_from_the_live_code",
        "tests/test_v162_records.py::test_REL162_capability_register_is_generated_from_the_live_code",
        "tests/test_v163_records.py::test_REL163_capability_register_is_generated_from_the_live_code",
        "tests/test_v170_register_records.py::test_REC170_capability_register_refuses_unreviewed_historical_growth"])
defect("REC7-02", "RECORDS_FINDING", "P4 (test harness; no product impact)", "KIT163 red control after AUD163-001",
       "test_KIT163_red_relative_and_partial_text_parsed replaced _FIXED_DATETIME by re.compile('.*'); AUD163-001 reads "
       "the named group 'offset', so the red run crashed every X163 date / reshape step (6 failing checks instead of the "
       "2 of the put-back fault). Successor edit: '.*(?P<offset>)' (same fault); expected set unchanged; still green on "
       "45b4b87", "docs/v1.7.0/WS_REC7_NOTES.md", "INT-170-12", "CORRECTED",
       "workstream rec7 investigation (kit notes item 3b)", REC7,
       n("k163", "test_KIT163_red_relative_and_partial_text_parsed"))
defect("REC7-03", "RECORDS_FINDING", "P4 (records)", "manual acceptance guide",
       "docs/v1.7.0/manual_acceptance_v1.7.0.md was missing (the kit builder needs it; kit notes item 3c)",
       "docs/v1.7.0/manual_acceptance_v1.7.0.md", "none", "CORRECTED", "kit workstream notes", REC7,
       n("kit", "test_KIT170_manual_acceptance_guide_exists"))

# ---- requirements traceability: v1.7.0 rows ----------------------------------------------------------------------------
# (route_id, family, scope, disposition, refusal ids, workstream, nodes, gate, implementation, tracker)
S = "src/statexplore/analysis/sem/"
G = "src/statexplore/gui/sem/"
TR = [
    ("SEM.A.01", "SEM-A", "explicit copy of a proposed EFA pattern into a new CFA; dataset identity recorded; warning when "
     "the same cases were used for exploration and confirmation", "IMPLEMENT",
     "sem.cfa.efa_copy_incomplete; sem.cfa.efa_copy_invalid; sem.cfa.efa_source_invalid", "cfa",
     n("cfr", "test_A01_*") + n("kc", "test_KIT170_S170_case_passes_on_this_tree"), "G2", S + "cfa_copy.py", "A01"),
    ("SEM.A.02", "SEM-A", "never silently drop items, recode missing values, change reference categories, correlate "
     "errors or treat a numeric ID as an indicator", "REFUSE_WITH_REASON",
     "sem.model.id_as_indicator; sem.model.sequential_id; sem.model.ordinal_undeclared; sem.model.nominal_indicator",
     "infra; gui", n("inf", "test_BIND_role_id_and_ordinal_undeclared") + n("g1", "test_R1_G3_*")
     + n("cfr", "test_B05_binary_indicator_undeclared_is_refused", "test_B05_empty_declared_level_blocks_and_is_never_merged")
     + n("gm", "test_GUI_A02_ordinal_items_need_an_explicit_treatment"), "G2", S + "binding.py; " + S + "model.py", "A02"),
    ("SEM.A.03", "SEM-A", "map raw and reverse-scored variables, group labels, ordered levels, missing codes and "
     "exclusions; preserve source rows", "IMPLEMENT", "sem.model.excluded_variable; sem.options.group_invalid",
     "infra; gui; meas", n("inf", "test_PRE_reverse_scored_mapping", "test_PRE_filters_and_missing_group_are_reported")
     + n("gm", "test_GUI_A03_reverse_scored_mapping_shown")
     + n("inv", "test_D03_negative_control_reversed_category_order_without_mapping"), "G2",
     S + "preflight.py; " + S + "binding.py; " + G + "builder.py", "A03"),
    ("SEM.A.04", "SEM-A", "preview per-group counts, missing patterns, empty categories, zero variance, duplicate columns "
     "and unusable covariance matrices; actual analysis N and why it differs from imported N; a sample-size heuristic "
     "alone establishes neither identification nor power", "IMPLEMENT",
     "sem.data.duplicate_columns; sem.data.empty_category; sem.data.empty_group; sem.data.not_positive_definite; "
     "sem.data.too_few_rows; sem.data.zero_variance", "infra; gui",
     n("inf", "test_PRE_missing_fixture_counts_listwise_and_fiml", "test_PRE_blockers",
       "test_PRE_empty_category_of_ordered_item_blocks", "test_ENG_preflight_blocker_returns_invalid_without_running_r")
     + n("gm", "test_GUI_preflight_panel_counts_groups_patterns", "test_GUI_preflight_blockers_listed"), "G2",
     S + "preflight.py; " + G + "preflight_panel.py", "A02"),
    ("SEM.A.05", "SEM-A", "one model definition across inputs, diagram, fitted output, the five R views and the saved "
     "project", "IMPLEMENT", "", "infra; gui; res",
     n("gm", "test_GUI_A03_builder_to_model_syntax_and_diagram", "test_GUI_A03_diagram_to_model",
       "test_GUI_A03_syntax_to_model_builder_keeps_modifiers", "test_GUI_project_save_reopen_page_state")
     + n("inf", "test_PERSIST_format5_roundtrip_and_plain_project_unchanged")
     + n("rvw", "test_RES_E01_five_views_present_for_a_fitted_sem_result"), "G2",
     S + "model.py; " + G + "controller.py; " + S + "rviews.py", "A03"),
    ("SEM.A.06", "SEM-A", "validate variable and factor names separately, preserve original labels, escape unusual names",
     "IMPLEMENT", "sem.model.ambiguous_name; sem.syntax.bad_name", "infra; gui",
     n("inf", "test_BIND_unusual_names_are_escaped_reversibly", "test_BIND_display_name_resolves_to_variable_name")
     + n("gm", "test_GUI_A03_original_labels_preserved_and_unusual_names_escaped")
     + n("g1", "test_R1_G4_backtick_column_not_eligible_and_builder_refusal_typed"), "G2",
     S + "binding.py; " + S + "syntax.py", "A02"),
    ("SEM.A.07", "SEM-A", "parse a documented allowlist of model syntax; never execute free-form R from the builder",
     "REFUSE_WITH_REASON", "sem.syntax.free_form; sem.syntax.parse_error; sem.syntax.operator_not_allowed; "
     "sem.syntax.modifier_not_allowed; sem.syntax.duplicate", "infra; gui",
     n("inf", "test_SYN_refusals", "test_SYN_rich_model_parses_to_expected_parameters",
       "test_SYN_exact_round_trip_and_canonical_identity", "test_SYN_stored_model_tamper_and_unknown_fields_refused")
     + n("gm", "test_GUI_A02_syntax_refusal_keeps_previous_model"), "G2",
     S + "syntax.py; " + G + "syntax_panel.py; docs/v1.7.0/SEM_API.md", "A02"),
    ("SEM.A.08", "SEM-A", "a failed edit leaves the previous valid model intact and labels previous results; any model or "
     "data change invalidates active results until a successful refit; stale output never exported as current",
     "IMPLEMENT", "sem.state.stale; sem.state.binding_mismatch", "infra; gui; kit",
     n("inf", "test_STATE_*") + n("gm", "test_GUI_A03_stale_result_labelled_and_never_exported_as_current",
                                  "test_GUI_failed_fit_changes_nothing")
     + n("gf", "test_GUI_A03_fit_current_export_then_stale_refused")
     + n("g1", "test_R1_G1_fit_of_another_version_is_not_shown_as_current",
         "test_R1_G6_fit_whose_data_changed_while_running_is_never_bound")
     + n("kc", "test_KIT170_red_stale_result_exported_as_current"), "G2", S + "state.py; " + G + "results.py", "A03"),
    ("SEM.A.09", "SEM-A", "preserve undo and compare copies", "IMPLEMENT", "", "gui",
     n("gm", "test_GUI_undo_redo", "test_GUI_compare_copy")
     + n("g1", "test_R1_G10_reports_page_marks_sem_results_and_copy_meta_is_own"), "G2", G + "controller.py; " + S
     + "state.py", "A03"),
    ("SEM.B.01", "SEM-B", "one-factor, correlated-factor and second-order CFA with explicit cross-loadings, residual "
     "covariances, factor scaling and fixed, free or equality-constrained parameters", "IMPLEMENT",
     "sem.model.bad_constraint", "cfa; oracle",
     n("cfo", "test_B01_implied_matrix_all_entries", "test_B08_additional_models", "test_B08_without_the_extra_parameter")
     + n("cfr", "test_B02_one_factor_fixed_free_and_equality_constraints")
     + n("orc", "test_b01_population_matrix_and_d01_measurement_quality", "test_b08_additional_models"), "G1",
     S + "cfa.py; " + S + "model.py", "B01; B08"),
    ("SEM.B.02", "SEM-B", "modifications require the user's confirmation; modification indices with expected parameter "
     "changes as exploratory prompts only", "IMPLEMENT",
     "sem.cfa.modification_unconfirmed; sem.cfa.modification_invalid; sem.cfa.modification_stale", "cfa",
     n("cfr", "test_MI_exploratory_only_and_apply_requires_confirmation"), "G1", S + "modindex.py", "B02"),
    ("SEM.B.03", "SEM-B", "report scaling, means, intercepts, constraints; check df, information matrix, convergence, "
     "factor correlations, residual variances and admissibility; explain negative residual variances and unidentified "
     "models before interpretation (verdict on every surface: R170B-P1-1 CORRECTED)", "IMPLEMENT", "sem.nested.not_interpretable",
     "cfa", n("cfo", "test_B06_*") + n("cfr", "test_B06_factor_correlation_out_of_range_flagged",
                                       "test_B02_reporting_variants_likelihood_and_specification"), "G1",
     S + "cfa.py; " + S + "fit_blocks.py", "B06"),
    ("SEM.B.04", "SEM-B", "continuous ML and MLR with explicit complete-case or full-information ML; assumptions and "
     "excluded cases explained; never silently listwise", "IMPLEMENT", "sem.options.unsupported", "cfa; gui; kit",
     n("cfo", "test_B02_ml_estimates_se_ci_std_fit", "test_B02_mlr_robust_se_and_standard_fit",
       "test_B03_missing_listwise_1080_and_fiml_1200", "test_B03_mlr_fiml_robust_se")
     + n("g1", "test_R1_G2_estimator_switch_never_changes_fiml_silently")
     + n("kc", "test_KIT170_red_fiml_silently_listwise"), "G1", S + "estimators.py", "B02; B03"),
    ("SEM.B.05", "SEM-B", "ordered endogenous items with WLSMV: threshold order, link and parameterization shown, "
     "complete-case handling disclosed; ordinal FIML rejected; binary indicators treated distinctly", "IMPLEMENT",
     "sem.options.ordinal_fiml; sem.options.ordered_requires_wlsmv; sem.cfa.bad_parameterization; sem.cfa.mixed_indicators",
     "cfa; oracle", n("cfo", "test_B04_*") + n("cfr", "test_B04_theta_parameterization_route_and_equivalence",
                                                "test_B05_ordinal_fiml_refused_through_the_engine",
                                                "test_B05_binary_indicator_handled_distinctly_without_recoding",
                                                "test_B05_mixed_ordered_and_continuous_refused"), "G1",
     S + "estimators.py; " + S + "cfa.py", "B04; B05"),
    ("SEM.B.06", "SEM-B", "mixed, nominal, survey, clustered or pooled-imputation combinations limited to separately "
     "qualified routes; design settings never discarded to obtain a fit", "REFUSE_WITH_REASON",
     "sem.options.design_not_supported; sem.model.nominal_indicator", "infra; cfa; gui",
     n("cfr", "test_B05_option_refusals_never_fit") + n("inf", "test_SYN_option_refusals")
     + n("gm", "test_GUI_A02_unsupported_settings_refused_or_not_offered"), "G1", S + "estimators.py; " + S + "model.py",
     "B05"),
    ("SEM.B.07", "SEM-B", "raw and standardized loadings, SE, CI, R2, residuals, model and baseline tests, df, CFI, TLI, "
     "RMSEA with interval, SRMR; standard / scaled / robust variants named; unavailable metrics explained; no generic "
     "fit judgment at zero df; likelihood criteria only when valid", "IMPLEMENT", "", "cfa; res",
     n("cfo", "test_B02_ml_estimates_se_ci_std_fit", "test_B02_mlr_scaled_test_vs_corrected_oracle_variant")
     + n("cfr", "test_B02_reporting_variants_likelihood_and_specification")
     + n("rr", "test_RES_E01_zero_df_suppresses_fit_judgment")
     + n("rv1", "test_RV1_P2_robust_fit_sentence_names_every_variant"), "G1",
     S + "fit_blocks.py; " + S + "report.py", "B02"),
    ("SEM.B.08", "SEM-B", "compatible nested tests with estimator-specific corrections; common cases, grouping, "
     "parameterization and nesting verified; robust chi-squares never subtracted directly", "IMPLEMENT",
     "sem.nested.incompatible; sem.nested.not_nested; sem.nested.negative_scaling; sem.nested.not_interpretable", "cfa",
     n("cfr", "test_B07_*") + n("orc", "test_b07_nested_lr_and_sb2001"), "G1", S + "nested.py", "B07"),
    ("SEM.C.01", "SEM-C", "observed and latent predictors, endogenous constructs, covariates, covariances and multiple "
     "outcomes in identified recursive models (disturbance_on_path wording: R170C-P3-2 CORRECTED)", "IMPLEMENT",
     "sem.model.nonrecursive; sem.paths.disturbance_on_path", "path",
     n("pm", "test_PATH_*"), "G1", S + "paths.py", "C05; C06"),
    ("SEM.C.02", "SEM-C", "observed and latent mediation, parallel and serial paths, named indirect, direct and total "
     "effects; outcome scale stated; path products and sums verified", "IMPLEMENT",
     "sem.mediation.bad_spec; sem.model.undefined_label", "path; oracle",
     n("pm", "test_MED_*", "test_C05_algebra_products_and_sums_exact", "test_C05_fitted_values_and_ml_se_vs_oracle",
       "test_C06_latent_mediation_vs_oracle", "test_C06_negative_control_expected_information_variant_differs")
     + n("orc", "test_c05_exact_algebra_and_ml", "test_c06_defined_effects_are_products_and_sums")
     + n("kc", "test_KIT170_red_indirect_effect_as_sum"), "G1", S + "mediation.py", "C05; C06"),
    ("SEM.C.03", "SEM-C", "delta-method uncertainty by default; seeded bootstrap intervals (percentile, DEV-170-02) for "
     "validated continuous ML routes with attempted / failed / retained counts; incompatible combinations refused "
     "(seed range: R170C-P3-1 CORRECTED; multigroup bootstrap refused)", "IMPLEMENT",
     "sem.bootstrap.bad_count; sem.bootstrap.bad_interval; sem.bootstrap.seed_required; sem.bootstrap.unsupported_route",
     "path", n("pb", "test_C07_*"), "G1", S + "bootstrap.py", "C07"),
    ("SEM.C.04", "SEM-C", "an observational path is never described as proof of causation", "IMPLEMENT", "", "path; res",
     n("pm", "test_C05_saturated_caveat_scale_and_language")
     + n("rr", "test_RES_E01_narrative_reports_estimates_uncertainty_assumptions_limitations_cases"), "G1",
     S + "report.py; " + S + "mediation.py", "C05"),
    ("SEM.C.05", "SEM-C", "latent moderation deferred (OWN-170-01): requested through syntax or an imported model it is "
     "explained, the source model preserved, never a silently reduced fit (generic ids for some forms: R170C-P4-1 CORRECTED)",
     "REFUSE_WITH_REASON", "sem.model.latent_interaction; sem.model.observed_interaction", "infra; path; kit",
     n("pm", "test_C08_*") + n("inf", "test_SYN_latent_interaction_is_deferred_and_source_preserved")
     + n("kc", "test_KIT170_red_latent_interaction_silently_reduced"), "G1", S + "syntax.py; " + S + "model.py", "C08"),
    ("SEM.D.01", "SEM-D", "model-based reliability, AVE and HTMT with definitions, denominator, item direction and "
     "limitations; ordinal scale labelled; simplified formulas restricted to compatible models; AVE of population factor A "
     "= (.64 + .49 + .36) / 3 verified separately; residual and cross-loading diagnostics without automated validity "
     "verdicts", "IMPLEMENT", "", "meas; oracle",
     n("qual", "test_D01_*", "test_QUAL_*") + n("orc", "test_b01_population_matrix_and_d01_measurement_quality"), "G1",
     S + "quality.py", "D01"),
    ("SEM.D.02", "SEM-D", "multigroup CFA and structural paths: reference group, per-group estimates, constraints and "
     "sample shown", "IMPLEMENT", "sem.options.group_invalid; sem.data.empty_group", "meas; cfa; infra",
     n("cfo", "test_B02_two_group_ml_fits") + n("inv", "test_D02_multigroup_overview_and_per_group_tables",
                                                "test_D02_constraints_are_recorded_per_step")
     + n("inf", "test_ENG_multigroup_fiml_on_missing_fixture"), "G1", S + "multigroup.py", "D02; D04"),
    ("SEM.D.03", "SEM-D", "continuous configural, metric, scalar and optional strict models; auditable partial "
     "invariance with user-selected releases and retained anchors", "IMPLEMENT",
     "sem.invariance.bad_release; sem.invariance.bad_sequence; sem.invariance.base_constrained; "
     "sem.invariance.needs_groups; sem.invariance.not_measurement_model; sem.invariance.mixed_indicators", "meas; oracle",
     n("inv", "test_D02_ml_sequence_fit_vs_oracle", "test_D02_ml_step_estimates_intercepts_residuals_latent_means_vs_oracle",
       "test_D02_ml_lr_differences_vs_b07", "test_D02_partial_releases_vs_independent_reference",
       "test_D02_mlr_scaled_difference_vs_corrected_oracle_variant",
       "test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6", "test_INV_*")
     + n("orc", "test_b02_multigroup_sequence"), "G1", S + "invariance.py", "D02"),
    ("SEM.D.04", "SEM-D", "ordered items: identified threshold-aware sequence (Wu-Estabrook), identification scheme "
     "documented, binary vs polytomous distinguished, inseparable tests reported; the continuous sequence not copied "
     "blindly", "IMPLEMENT", "", "meas; oracle", n("inv", "test_D03_*") + n("orc", "test_d03_shift_only_a2_group_b"),
     "G1", S + "invariance.py", "D03"),
    ("SEM.D.05", "SEM-D", "latent mean comparisons gated on adequate identification and comparability (INT-170-07)",
     "REFUSE_WITH_REASON", "sem.invariance.latent_means_not_comparable", "meas",
     n("inv", "test_D02_latent_means_after_scalar_vs_oracle", "test_D02_latent_means_refused_without_scalar_step",
       "test_D04_latent_means_guard", "test_D04_endogenous_factor_intercept_is_never_a_latent_mean",
       "test_D04_all_factors_endogenous_gives_no_latent_means"), "G1", S + "invariance.py", "D02; D04"),
    ("SEM.D.06", "SEM-D", "structural equality tests separated from measurement tests", "IMPLEMENT",
     "sem.invariance.structural_needs_metric", "meas; oracle",
     n("inv", "test_D04_structural_path_equality_vs_oracle", "test_D04_structural_family_refusals")
     + n("orc", "test_d04_structural_equality_tests"), "G1", S + "invariance.py", "D04"),
    ("SEM.E.01", "SEM-E", "unstandardized and standardized path diagrams with a legible legend, explicit residuals, zoom, "
     "labels and publication exports (large-model labels at fit view: R170G-7-LABELS disclosed; positions session-only)",
     "IMPLEMENT", "", "res; gui", n("rr", "test_RES_E01_cfa_layout_factors_over_indicators_with_residuals",
                                    "test_RES_E01_sem_layout_structural_left_to_right_no_overlaps",
                                    "test_RES_E01_svg_is_vector_text_with_stored_numbers_and_legend",
                                    "test_RES_E01_renders_are_deterministic_and_valid_files",
                                    "test_RES_E01_multigroup_one_diagram_per_group_with_group_values",
                                    "test_RES_E01_stale_caption_and_unfitted_contract_refused")
     + n("rv1", "test_RV1_P2_second_order_factor_on_its_own_row_and_no_loading_crosses_a_node",
         "test_RV1_P3_no_diagram_text_outside_the_figure") + n("g1", "test_R1_G7_diagram_keyboard_route"), "G3",
     "src/statexplore/viz/sem_diagram.py; " + G + "diagram.py", "E01"),
    ("SEM.E.02", "SEM-E", "compact results table and publication-style narrative; Beginner, Intermediate (default) and "
     "Advanced explanations; estimates, uncertainty, assumptions, limitations and cases used", "IMPLEMENT", "", "res",
     n("rr", "test_RES_E01_compact_table_sections_and_values_are_the_contract",
       "test_RES_E01_narrative_reports_estimates_uncertainty_assumptions_limitations_cases",
       "test_RES_E01_defined_effects_and_unknown_blocks_render_generically")
     + n("rt", "test_RES_teach_three_levels_for_sem_results", "test_RES_teach_library_validates_with_sem_lessons_and_routes"),
     "G3", S + "report.py; src/statexplore/teaching_library", "E01"),
    ("SEM.E.03", "SEM-E", "worked example on synthetic psychiatric nursing attitudes; never implies a validated clinical "
     "measure", "IMPLEMENT", "", "res",
     n("rt", "test_RES_teach_example_dataset_is_pinned_synthetic_and_never_a_validated_measure",
       "test_RES_teach_worked_example_recovers_the_built_in_structure")
     + n("rv1", "test_RV1_P3_worked_example_outputs_are_labelled_synthetic"), "G3",
     "src/statexplore/teaching_library/datasets_sem.py; src/statexplore/teaching_library/examples_sem.py", "E01"),
    ("SEM.E.04", "SEM-E", "offline R engine and package versions, dependencies and redistribution terms pinned (OWN-170-05)",
     "IMPLEMENT", "", "infra; kit",
     n("inf", "test_INFRA_v170_lock_pins_versions_hashes_licenses", "test_INFRA_v170_library_on_disk_matches_lock",
       "test_INFRA_build_merges_both_addition_libraries_and_refuses_clash",
       "test_INFRA_worker_loads_lavaan_and_semtools_from_library_v170")
     + n("fq", "test_F170_suite_of_record_passes_both_addition_libraries")
     + n("rel", "test_REL170_assemble_manifests_dependencies_pf_and_determinism"), "G0",
     "r/packages_v170_additions.lock.json; src/statexplore/rbridge; THIRD-PARTY-NOTICES.md", "E02; Q03"),
    ("SEM.E.05", "SEM-E", "exact reproducible R replay, save / reopen, autosave, input provenance, cancellation and "
     "recovery", "IMPLEMENT", "", "infra; res; path; gui",
     n("inf", "test_ENG_recorded_script_replays_exactly_in_fresh_r")
     + n("rvw", "test_RES_E01_complete_view_replays_bit_identically_in_fresh_r") + n("rp", "test_RES_E02_*")
     + n("rs", "test_RES_E03_cancellation_mid_fit_kills_r_keeps_previous_fit_and_recovers")
     + n("pb", "test_C07_cancel_stops_r_work_and_records_nothing") + n("gf", "test_GUI_cancelled_fit_records_nothing"),
     "G3", S + "engine.py; src/statexplore/core/project.py", "E02; E03"),
    ("SEM.E.06", "SEM-E", "options, seed, case identifiers or a privacy-safe equivalent, warnings and engine versions "
     "recorded in the result contract", "IMPLEMENT", "", "infra; path",
     n("inf", "test_ENG_ml_cfa_end_to_end") + n("pb", "test_C07_seed_replay_is_identical_and_counts_recorded"), "G3",
     S + "engine.py; docs/v1.7.0/SEM_API.md", "E01; E02"),
    ("SEM.E.07", "SEM-E", "all five existing R views preserved for SEM results", "IMPLEMENT", "", "res",
     n("rvw", "test_RES_E01_*"), "G3", S + "rviews.py; src/statexplore/export/sem_edu.py", "E01"),
    ("SEM.E.08", "SEM-E", "no network dependency and no raw records in public evidence (offline G4 OWNER_DEFERRED, "
     "OWN-170-10)", "IMPLEMENT", "", "res; kit; oracle",
     n("rv1", "test_RV1_P1_publication_bundle_has_no_host_paths_and_replays_only_on_its_data")
     + n("rel", "test_REL170_gate_descends_nested_zip_and_sxp_red_control_without_descent",
         "test_REL170_assembly_refused_on_planted_identifier_in_nested_kit_zip")
     + n("orc", "test_privacy_no_user_paths_in_references") + n("fq", "test_F170_offline_contract_generated_placeholders_and_kit_cases"),
     "G4", "src/statexplore/export/sem_export.py; tools/release/mk_release_v170.py; tools/fq170/f170_offline.py",
     "E02; Q02"),
    ("SEM.E.09", "SEM-E", "million-row data, repeated analyses and memory (stress); kit S170.E03 at 200,000 rows "
     "(INT-170-11)", "IMPLEMENT", "", "res; kit",
     n("rs", "test_RES_E03_one_million_rows_fit_time_and_memory", "test_RES_E03_twenty_repeated_fits_do_not_leak"), "G3",
     S + "engine.py", "E03"),
    ("V164.C01", "V164", "AUD163-001: invalid offset fields refused before parsing (observations and origins, both signs, "
     "compact and colon); valid +02:00 gap 3,600 s; CSV, XLSX, inspector, both reshapes, persistence, replay",
     "IMPLEMENT", "d03.reshape.invalid_spec", "v164 fix", n("a163", "test_AUD163_001_*"), "G1",
     "src/statexplore/core/structure.py (_offset_problem)", "C01"),
    ("V164.C02", "V164", "AUD163-002: two folds stay distinct in either order (two visits, one eligible, 3,600 s); "
     "duplicates, same instant, filters, tz-aware pandas and text controls preserved; naive time never given a zone",
     "IMPLEMENT", "", "v164 fix", n("a163", "test_AUD163_002_*"), "G1",
     "src/statexplore/core/structure.py (_instant_key, _fixed_timestamp)", "C02"),
    ("V164.C03", "V164", "runner: boundary root lengths, interruption, process cleanup and evidence sealing "
     "(FREEZE163-02 / -03 CORRECTED on the frozen build 3d2316f9)", "IMPLEMENT", "", "v164 run; kit",
     n("run", "test_FREEZE163_*") + n("fq", "test_F170_root_rule_per_stage_measured_depths_and_boundaries",
                                      "test_F170_runner_stage_loop_interrupt_resume_and_seal_in_the_assembled_runner"),
     "G3", "tools/fq170/f170_root.py; tools/fq170/f170_proc.py; tools/fq170/f170_rules.py", "C03"),
    ("V164.C04", "V164", "the 14-area time audit matrix and the historical correction regressions repeated",
     "IMPLEMENT", "", "v164 fix", n("ta", "test_*") + ["docs/v1.7.0/v1.6.4/time_audit_matrix_v1.6.4.csv"], "G1",
     "src/statexplore/core/structure.py", "C04"),
]


# ---- helpers ------------------------------------------------------------------------------------------------------------
def q(rows: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerows(rows)
    return buf.getvalue()


def _raw(path: pathlib.Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


_SRC: dict[str, str] = {}


def node_problem(node: str) -> str | None:
    """None when the named test node (or file) exists; `-` means no test."""
    if node == "-":
        return None
    f, _, name = node.partition("::")
    p = ROOT / f.split(" ")[0]
    if not p.exists():
        return f"missing file {f}"
    if not name:
        return None
    src = _SRC.setdefault(f, p.read_text(encoding="utf-8"))
    pat = (re.escape(name[:-1]) + r"\w*" if name.endswith("*") else re.escape(name)) + r"\("
    return None if re.search(r"^def " + pat, src, re.M) else f"missing test {node}"


def _check_nodes(nodes: list[str], where: str) -> None:
    bad = [p for p in (node_problem(x) for x in nodes) if p]
    if bad:
        raise SystemExit(f"{where}: {bad}")


ID_RE = r"OWN-170-\d{2}|INT-170-\d{2}|OWN-164-\d{2}|OWN-FX2-\d{2}|OQ170-\d{2}|PERF170-C\d"
CARRIED_OPEN = {"OWN-TIME-01", "OWN-TIME-02", "OWN-TIME-03"}


def decision_rows() -> list[tuple[str, str]]:
    text = (HERE / "DECISIONS_v1.7.0.md").read_text(encoding="utf-8")
    return [m.groups() for m in re.finditer(r"^\| (" + ID_RE + r") \| (.*) \|$", text, re.M)]


def decisions() -> list[list[str]]:
    rows = _raw(V163 / "decision_register_v1.6.3.csv")
    out = [rows[0] + ["v170_note"]]
    carried = {r[0] for r in rows[1:]}
    for did, body in decision_rows():
        if did in carried:
            raise SystemExit(f"{did}: a v1.7.0 row may not reuse a carried decision id")
        if did.startswith("OWN-170"):
            kind, status = "OWNER_DECISION", "DECIDED"
        elif did.startswith("INT-170"):
            kind, status = "INTEGRATOR_DECISION", "PROPOSED_PENDING_OWNER_RATIFICATION"
        else:
            kind, status = "OWNER_QUESTION", "OPEN_PENDING_OWNER"
        out.append([did, DATE, kind, body.strip(), status, "docs/v1.7.0/DECISIONS_v1.7.0.md", VERSION, PENDING,
                    "NEW_V170"])
    for r in rows[1:]:
        note = "carried from v1.6.3 unchanged"
        if r[0] in CARRIED_OPEN:
            note += "; still open in v1.7.0 (owner question carried forward)"
        out.append(r + [note])
    return out


def defects() -> list[list[str]]:
    rows = _raw(V163 / "defect_register_v1.6.3.csv")
    out = [rows[0] + ["fix_commit", "test_ids", "v170_note"]]
    own = {r[0] for r in D}
    if len(own) != len(D):
        raise SystemExit("duplicate v1.7.0 defect ids")
    for r in rows[1:]:
        out.append(r + ["-", "-", "carried from v1.6.3 unchanged" + ("; SUPERSEDED_BY_V170_ROW" if r[0] in own else "")])
    for did, kind, sev, area, summary, ev, dec, status, origin, fix, tests in D:
        base = status.split(" ")[0]
        if base not in STATUSES:
            raise SystemExit(f"{did}: status {status!r}")
        if base == "CORRECTED" and (fix in ("", "-") or tests == ["-"]):
            raise SystemExit(f"{did}: CORRECTED needs a fix commit and tests")
        _check_nodes(tests, did)
        out.append([did, kind, sev, area, summary, ev, dec, status, origin, PENDING, "v1.7.0", fix, "; ".join(tests),
                    "NEW_V170"])
    return out


def traceability() -> list[list[str]]:
    rows = _raw(V163 / "requirements_traceability_v1.6.3.csv")
    head, carried = rows[0], rows[1:]
    out = [head + ["v170_change", "v170_implementation", "v170_tracker_row"]]
    for r in carried:
        out.append(r + ["UNCHANGED (v1.6.3 row)", "-", "-"])
    seen = {r[0] for r in carried}
    for rid, fam, scope, disp, ref, ws, nodes, gate, impl, tracker in TR:
        if rid in seen:
            raise SystemExit(f"{rid}: duplicate route id")
        seen.add(rid)
        _check_nodes(nodes, rid)
        for p in impl.split("; "):
            if not (ROOT / p.split(" ")[0]).exists():
                raise SystemExit(f"{rid}: implementation path {p} does not exist")
        row = {"route_id": rid, "family_id": fam, "scope": scope, "planned_disposition": disp,
               "refusal_or_flag_id": ref, "workstream": ws, "pf_campaign": "-", "test_node_ids": "; ".join(nodes),
               "gate": gate, "qualification_pending": PENDING, "v161_change": "-", "v162_change": "-",
               "v163_change": "-"}
        out.append([row[c] for c in head] + ["NEW_V170: spec 02 section " + fam[-1] if fam.startswith("SEM")
                                             else "NEW_V170: internal v1.6.4 correction", impl, tracker])
    return out


FILES = {
    f"decision_register_v{VERSION}.csv": lambda: q(decisions()),
    f"defect_register_v{VERSION}.csv": lambda: q(defects()),
    f"requirements_traceability_v{VERSION}.csv": lambda: q(traceability()),
}


def build() -> dict[str, str]:
    return {name: fn() for name, fn in FILES.items()}


def main(argv: list[str]) -> int:
    built = build()
    if "--check" in argv:
        bad = [k for k, t in built.items()
               if not (HERE / k).is_file() or (HERE / k).read_bytes() != t.encode("utf-8")]
        print("registers up to date" if not bad else "differ: " + ", ".join(bad))
        return 1 if bad else 0
    for k, t in built.items():
        (HERE / k).write_bytes(t.encode("utf-8"))
        print(f"wrote {k}: {t.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
