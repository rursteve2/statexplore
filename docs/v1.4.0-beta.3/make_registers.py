"""Builds the v1.4.0-beta.3 registers and Rev4 crosswalks (successor of docs/v1.4.0-beta.2/make_registers.py).
Run from the repository root:

    python docs/v1.4.0-beta.3/make_registers.py [--out <folder>]

Inputs (all in this repository):
- the beta.2 registers and Rev4 crosswalks (docs/v1.4.0-beta.2/*_v1.4.0-beta.2.csv, docs/v1.4.0-beta.2/rev4/*.csv);
- docs/v1.4.0-beta.3/STALE_PLACEHOLDER_REVIEW.csv (EVID: stale placeholders and errata of the beta.2 documents);
- once the integrator has imported them (see IMPORT): evidence_inputs/suite_nodes_<commit7>.csv (per-node outcome of
  the final-commit source suite), evidence_inputs/kit_results_<commit7>.csv (per-check status of the frozen-portable
  kit run) and final_evidence/ata/nodes.csv (qualification-mode configured adapter run).

Rules (unchanged from beta.2):
- Every beta.2 record is carried forward: no row merged or deleted, every beta.2 field kept byte for byte except the
  `status` of a record that this cycle corrected or decided; beta.3 columns are appended.
- A crosswalk row is COVERED only with NAMED evidence: exact test function ids of tests/ and exact check ids of the kit
  contract. Once the final-commit suite / kit results are imported, a COVERED row whose named evidence is missing or
  did not pass becomes PARTIAL with the reason; until then its verification column says PENDING.
- Favourable developer evidence closes nothing formally: corrected records stay CORRECTED_PENDING_VERIFICATION until
  independent qualification (Q1 / Q2) and owner authorization.
- Every output field is quoted (csv.QUOTE_ALL); ids are joined with ' ; ' only.

INTEGRATOR: set the constants in the block below (all default "PENDING"), import the evidence, re-run, commit the
outputs. IMPORT (from the private raw files; the raw XML carries a host name and stays private):
    python docs/v1.4.0-beta.3/make_registers.py --import-junit <logs dir> <group> [<group> ...]
    python docs/v1.4.0-beta.3/make_registers.py --import-kit <StatExplore_v1.4.0_Acceptance_Results_*.zip>
"""
import csv
import importlib.util
import pathlib
import re
import sys
from collections import Counter

# =====================================================================================================================
# INTEGRATOR-SET VALUES. Every value is "PENDING" until the final candidate exists; re-run this script after setting them.
# =====================================================================================================================
FINAL_COMMIT = "PENDING"        # full 40-hex build commit of tag v1.4.0-beta.3 (selects the evidence_inputs files)
SUITE_COUNTS = "PENDING"        # final-commit source suite, e.g. "N unique nodes: a passed, b declared skips, 0 xfailed, 0 failed"
KIT_RESULT = "PENDING"          # frozen portable kit run, e.g. "Overall PASS 330/330 (B3 23/23), 12 measurements"
ATA_RESULT = "PENDING"          # configured qualification run, e.g. "395/395 passed, 15 subtests (11 + 4) RECONCILED, ACCOUNTED"
IDLE_BENCH_OUTCOME = "PENDING"  # matched idle-machine A4 + cancellation benchmark, pinned beta.2 baseline vs final candidate
AUD23_05_STATUS = "PENDING"     # register status of AUD23-05 after the idle run: OPEN / CLOSED / CORRECTED_PENDING_VERIFICATION
AUD23_03_RERUN = "PENDING"      # tools/run_aud23_03.py on the final source zip, e.g. "11/11 PASS (results JSON <path>)"
README_STATUS = "PENDING"       # "done" once README.md names candidate beta.3 (STALE_PLACEHOLDER_REVIEW INTEGRATOR rows)
G25_DISPOSITION = ("PENDING", "A4 performance: matched idle-machine runs of the pinned baseline and the final candidate "
                   "(AUD23-05); configured ATA qualification run of the final build.")
G27_DISPOSITION = ("PENDING", "Q1 / Q2 on the exact beta.3 artifact; physical portable steps (manual_acceptance_v1.4.0.md); "
                   "44C-44F and clean machine DEFERRED - OWNER APPROVED (not PASS).")
# =====================================================================================================================

HERE = pathlib.Path(__file__).resolve().parent
DOCS = HERE.parent
B2DIR = DOCS / "v1.4.0-beta.2"
PENDING = "PENDING"
C7 = FINAL_COMMIT[:7] if FINAL_COMMIT != PENDING else PENDING
SUITE = HERE / "evidence_inputs" / f"suite_nodes_{C7}.csv"
KIT = HERE / "evidence_inputs" / f"kit_results_{C7}.csv"
ATA_NODES = HERE / "final_evidence" / "ata" / "nodes.csv"
DIR = "Beta.3 final consolidated correction request (Beta.2 -> next candidate, 2026-12-09)"
FIX, OPEN, CLOSED, DECIDED = "CORRECTED_PENDING_VERIFICATION", "OPEN", "CLOSED", "ACCEPTED_DECISION"
FPV, KOPEN, GAP, NOCHG, OWNER = ("fixed pending verification", "known open", "coverage gap", "verified no change needed",
                                 "needs owner decision")
N = "docs/v1.4.0-beta.3/WS_{}_NOTES.md"
SCR = "E:\\sx_b3_work\\{}\\"          # private scratch folders of the workstreams (raw outputs; not published)
KITV = "SX-ACC-1.4.0b3-1"


def _load_b2():
    """The beta.2 generator, for its readers / writer and node-pattern matching (historical file, never edited)."""
    spec = importlib.util.spec_from_file_location("make_registers_b2", B2DIR / "make_registers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B2 = _load_b2()
read, write, split = B2.read, B2.write, B2.split


# ---- evidence ----------------------------------------------------------------------------------------------------------
class Evidence(B2.Evidence):
    """Beta.2 pattern matching on the beta.3 final-commit evidence; every lookup says PENDING until it is imported."""

    def __init__(self):
        self.suite_ok, self.kit_ok_, self.ata_ok_ = SUITE.is_file(), KIT.is_file(), ATA_NODES.is_file()
        self.nodes = {r["node_id"]: r["outcome"] for r in read(SUITE)} if self.suite_ok else {}
        self.kit = {r["check_id"]: r["status"] for r in read(KIT)} if self.kit_ok_ else {}
        self.ata = {r["node_id"]: r["outcome"] for r in read(ATA_NODES)} if self.ata_ok_ else {}

    def describe(self, patterns) -> str:
        pats = [p for p in patterns if p.strip()]
        if not pats:
            return ""
        if not self.suite_ok:
            return f"PENDING: final-commit suite ({FINAL_COMMIT}) not imported"
        c, missing, _ata = self.source(pats)
        parts = []
        if c:
            parts.append(f"pytest@{C7}: {sum(c.values())} nodes: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items())))
        if missing:
            parts.append(f"NOT FOUND at {C7}: " + " ; ".join(missing))
        return " | ".join(parts)

    def kit_status(self, ids) -> str:
        if not ids:
            return ""
        if not self.kit_ok_:
            return " ; ".join(f"{k} [PENDING]" for k in ids)
        return " ; ".join(f"{k} [{self.kit.get(k, 'NOT FOUND')}]" for k in ids)

    def problems(self, tests, kit_ids) -> list[str]:
        """Named evidence that is missing or did not pass at the final commit (empty while not imported)."""
        out = []
        if self.suite_ok and tests:
            c, missing, _ = self.source(tests)
            if missing:
                out.append("tests not found: " + " ; ".join(missing))
            bad = {k: v for k, v in c.items() if k not in ("passed", "skipped", "xfailed")}
            if bad or not c.get("passed"):
                out.append("tests not passed: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items())))
        if self.kit_ok_:
            bad = [k for k in kit_ids if self.kit.get(k) != "PASS"]
            if bad:
                out.append("kit not PASS: " + " ; ".join(f"{k} [{self.kit.get(k, 'NOT FOUND')}]" for k in bad))
        return out

    def verification(self, tests, kit_ids) -> str:
        if (tests and not self.suite_ok) or (kit_ids and not self.kit_ok_):
            return f"PENDING: final-commit evidence not imported (suite: {SUITE_COUNTS}; kit: {KIT_RESULT})"
        p = self.problems(tests, kit_ids)
        return ("NOT VERIFIED: " + " | ".join(p)) if p else f"executed and passed at {C7}"


# ---- named beta.3 evidence (exact test function ids of tests/, exact kit check ids) ------------------------------------
T_C23 = [f"tests/test_b3_c23.py::{f}" for f in (
    "test_c23_adjusted_residuals_vs_native_r_and_formula", "test_c23_yates_request_gives_the_same_residuals_as_pearson",
    "test_c23_fisher_mc_rxc_reports_the_residuals_of_the_table", "test_c23_category_orientation_permutes_and_transposes",
    "test_c23_zero_margin_category_is_omitted_and_never_a_zero_or_nan_residual",
    "test_c23_builder_guard_turns_an_undefined_cell_into_a_stated_missing_value",
    "test_c23_typed_undefined_cells_are_unavailable_with_reason_and_a_stored_zero_is_refused",
    "test_c23_no_weights_option_and_complete_cases", "test_c23_typed_record_equals_table_and_reads_as_stored",
    "test_c23_export_bundle_replays_the_residuals_in_fresh_r", "test_c23_generated_script_parses_in_r",
    "test_c23_historical_beta2_records_unchanged_read_as_not_recorded",
    "test_c23_every_other_historical_record_reads_as_stored", "test_c23_older_schema_cannot_claim_an_association_kind",
    "test_c23_schema_011_changes_only_the_assoc_table_layout",
    "test_c23_existing_statistics_identical_to_genuine_beta2_results")]
K_C23 = ["B3.c23.stdres_rxc", "B3.c23.stdres_2x2_tests", "B3.c23.orientation", "B3.c23.zero_margin", "B3.c23.typed",
         "B3.c23.historical_not_recorded", "B3.c23.replay"]
T_D03 = [f"tests/test_b3_d03.py::{f}" for f in (
    "test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios",
    "test_b2_stat_d03_orientation_reference_factor_interaction_k4",
    "test_b2_stat_d03_pf024_sx001_within_unchanged_tolerance_and_at_the_mle",
    "test_b2_stat_d03_not_at_the_maximum_is_flagged_never_converged",
    "test_b2_stat_d03_separation_and_singular_information", "test_b2_stat_d03_model_comparison_fits_are_the_mle",
    "test_b2_stat_d03_discovery_rows_tests_and_selection_are_the_mle", "test_b2_stat_d03_fit_rules_are_family_scoped",
    "test_b2_stat_d03_historical_search_stays_history_and_is_not_reused",
    "test_b2_stat_d03_historical_candidate_script_replays_under_its_original_rule",
    "test_b2_stat_d03_historical_validation_record_replays_with_its_own_script",
    "test_b2_stat_d03_new_validation_refits_use_rule_2",
    "test_b2_stat_d03_generated_r_parses_and_educational_code_states_the_rule")] + [
    "tests/test_b2_stat_multinom.py::test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle"]
K_D03 = ["B3.d03.ill_scaled_mle", "B3.d03.ratio_1e8", "B3.d03.type2_k4", "B3.d03.not_at_mle_flagged",
         "B3.d03.history_search", "B3.d03.history_candidate_replay", "B3.d03.history_validation_replay",
         "B3.d03.family_scope"]
T_VAL = [f"tests/test_b3_val.py::{f}" for f in (
    "test_b2_val_o01_verifier_budget_interrupted_selection_makes_no_claim_and_fails_closed_otherwise",
    "test_b2_val_o01_budget_before_during_after_draw_boundaries",
    "test_b2_val_o01_true_selection_error_inside_a_draw_still_fails",
    "test_b2_val_o01_cancel_mid_draw_is_cancelled_not_partial",
    "test_b2_val_o01_record_claiming_the_interrupted_draw_or_altering_counters_fails_verification",
    "test_b2_val_o01_mid_draw_selection_is_partial_with_exact_counters_and_replays",
    "test_b2_val_o01_refit_refused_after_a_completed_selection_is_partial",
    "test_b2_val_o01_boundaries_inside_a_chunk_and_after_the_last_draw",
    "test_b2_val_o01_genuine_selection_error_inside_a_draw_still_fails",
    "test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay",
    "test_b2_val_o01_generated_r_parses",
    "test_b2_val_o01_historical_records_unchanged_and_pass_the_ledger_and_budget_checks")]
K_VAL = ["B3.val.mid_draw_partial", "B3.val.mid_draw_replay", "B3.val.tamper_fails", "B3.val.multinomial_partial",
         "B3.val.cap_total_complete"]
T_ISO = "tests/test_b3_iso.py::"
T_S = {"S-08": [T_ISO + "test_s08_studio_copy_rows_nothing_copied_after_drawing_withdrawn_inside_question"],
       "S-11": [T_ISO + "test_s11_mixed_preset_not_applied_to_form_reloaded_for_another_project"],
       "S-12": [T_ISO + "test_s12_assistant_open_target_no_log_or_navigation_for_another_project"],
       "S-13": [T_ISO + "test_s13_studio_versions_completion_after_switch_draws_nothing",
                T_ISO + "test_s13_studio_versions_completion_positive_control_draws_once"]}
T_ISO01 = [T_ISO + "test_b3_iso_01_code_window_saves_nothing_after_project_switch"]
K_ISO01 = ["B3.iso01.positive_saves", "B3.iso01.switch_refused"]
T_AUD05 = [f"tests/test_b3_evid.py::{f}" for f in (
    "test_beta2_aud_05_b3_current_run_reconciles_every_parent",
    "test_beta2_aud_05_b3_inconsistent_current_evidence_is_rejected",
    "test_beta2_aud_05_b3_historical_non_verbose_archive_is_unverifiable_not_counted",
    "test_beta2_aud_05_b3_historical_mode_cannot_be_borrowed",
    "test_beta2_aud_05_b3_beta2_verbose_runs_total_verified_per_parent_unverifiable",
    "test_beta2_aud_05_b3_real_pytest_run_with_the_record_plugin",
    "test_beta2_aud_05_b3_configured_runner_records_and_reconciles_subtests")]
T_AUD2303 = ["tests/test_b3_evid.py::test_aud23_03_inputs_are_the_reviewer_bytes_and_beta2_rerun_is_11_of_11",
             "tests/test_b3_evid.py::test_aud23_03_original_probe_passes_on_the_working_tree"]
T_JUNIT = ["tests/test_b3_evid.py::test_b3_evid_beta2_sanitized_junit_reconciles_with_the_published_suite_evidence",
           "tests/test_b3_evid.py::test_b3_evid_sanitize_junit_tool_controls"]
T_RRR = ["tests/test_b3_d03.py::test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios[ratio1e+06-centred]",
         "tests/test_b3_d03.py::test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios[ratio1e+06-offset50sd]"]
T_KIT = ["tests/test_b3_kit.py"]
T_DOCS = ["tests/test_b3_docs.py"]

# ---- defect register -----------------------------------------------------------------------------------------------------
B3_FIELDS = ["beta3_category", "beta3_rationale", "beta3_red_evidence", "beta3_green_evidence",
             "beta3_final_suite_outcomes", "beta3_kit_checks"]


def J(xs) -> str:
    return " ; ".join(xs)


CARRIED_UPDATES = {  # id: (new status or None, beta3 category, rationale, tests, kit ids, red, green)
    "B2-STAT-D03": (FIX, FPV, "Request decision 2: multinomial fitting rule 2 (analysis/multinom_rule.py): nnet's "
                    "estimate is the start of Newton-Raphson on the exact log-likelihood (equilibrated information, "
                    "step halving, at most 50 steps); converged only when the Newton decrement <= 1e-6 (every reported "
                    "estimate within 1e-6 SE of the maximum), otherwise flagged [multinom.fit.not_at_mle] and never "
                    "shown as converged. Ordinary fit, Model Comparison, Discovery rows and reduced models, AMD "
                    "validation refits and generated code; covariance from the equilibrated Hessian; own Type II tests "
                    "(car::Anova definition, reduced models by rule 2). Discovery FIT_RULES 5, family-scoped "
                    "(multinomial only); rules-4 multinomial searches stay history (not continued, never reused, "
                    "replayed under rule 1). Compared with an independent tightly converged, scaled Newton MLE over "
                    "scale ratios 1..1e8 (worst 1.8e-10 SE vs 0.47..6.2 SE under rule 1); PF024 tolerances unchanged; "
                    "the strict xfail is now a genuine pass (same node id). Displayed Discovery example (rcode.py) "
                    "states it is didactic. Only oracle change: tests/test_pb_d10.py multinomial oracle now MLE-grade "
                    "(listed in WS_D03_NOTES). Open observations: separation heuristic scale-dependent; converged under "
                    "complete separation.", T_D03, K_D03,
                    SCR.format("d03") + "red_beta2.out (22 failed, 4 passed)",
                    "tests/test_b2_stat_multinom.py + tests/test_b3_d03.py: 26 passed; kit B3.d03.* 8/8 from source"),
    "B2-VAL-O01": (FIX, FPV, "Request decision 4: a fit-budget stop inside a bootstrap draw's selection is a committed "
                   "budget draw and the run PARTIAL (beta.2: FAILED with a roster finding and lower-bound counters). "
                   "Roster 'selected' flag (sx_val_boot), verify_boot_roster accepts an interrupted selection only for "
                   "a budget draw whose chunk refused >= 1 fit (fail-closed otherwise; a genuine error still FAILED), "
                   "verify_accounting checks ledger status and exact counters, the replay embeds the recorded counters "
                   "with two new 'fit budget:' checks. Committed draws kept, counters exact, no fitted / selected claim "
                   "for the budget draw; cancellation still CANCELLED; historical records unchanged. Not reachable from "
                   "the Validation tab (a budget below the conservative bound is refused before the run): covered by "
                   "source tests and kit B3.val.* (manual_acceptance §4.5).", T_VAL, K_VAL,
                   SCR.format("val") + "red_beta2.out (18 of 23 new tests fail; the 5 passing are preservation "
                   "controls)", SCR.format("val") + "FINAL_GREEN_b3_val.out (27 passed)"),
    "BETA2-AUD-05": (FIX, FPV, "Request decision 5. Residual reclassified P4 (was P3 in the beta.2 register and "
                     "WS_FIX_NOTES; P4 in EVIDENCE.md and the beta.2 release notes): historical non-verbose subtest "
                     "counts are recorded UNVERIFIABLE (archive identity by a closed content-digest list "
                     "HISTORICAL_ARCHIVES; no invented count, no log rewritten). Current runs: per-parent record "
                     "(tools/ata_configured/sx_subtest_record.py, sx-subtest-record/1, subtests.json) reconciled "
                     "against the JUnit header, the summary and the testcases; inconsistent evidence REJECTED with a "
                     "named reason.", T_AUD05, [], SCR.format("evid") + "red_beta2_test_b3_evid.out (18 failed, 4 "
                     "passed = regression guards)", SCR.format("evid") + "green2.out (22 passed)"),
    "AUD23-03": (None, FPV, "Beta.3: the reviewer's original controls supplied with the request are kept unmodified "
                 "(docs/v1.4.0-beta.3/evidence_inputs/aud23_03/, SHA-256); tools/run_aud23_03.py substitutes only the "
                 "archive hash and root prefix (self-check reproduces the reviewer's beta.2 probe byte for byte); "
                 "beta.2 source zip 11/11 PASS. Rerun on the final beta.3 source zip: " + AUD23_03_RERUN + ".",
                 T_AUD2303, [], "", SCR.format("evid") + "aud23_03_beta2.out (11/11 PASS)"),
}
for _s in ("S-08", "S-11", "S-12", "S-13"):
    CARRIED_UPDATES[f"B2-SYS-{_s}"] = (
        None, FPV, f"Request decision 6: the beta.2 code-review-only fix {_s} now has a deterministic GUI regression "
        "control (real MainWindow, real modal exec, real background import held by ImportGate; positive control in "
        "the same flow). Red on beta.1 (c311f9b), green on beta.2 and beta.3. No code change. Not in the frozen kit "
        "(WS_KIT_NOTES: source-suite coverage).", T_S[_s], [],
        SCR.format("iso") + "out\\s_red_beta1.out (S-tests: 6 failed, 1 passed = S-13 positive control)",
        SCR.format("iso") + "out\\s_green_beta2.out (7 passed); b3/iso 10 passed")
_AUD2305 = AUD23_05_STATUS if AUD23_05_STATUS != PENDING else None
CARRIED_UPDATES["AUD23-05"] = (
    _AUD2305, KOPEN if _AUD2305 in (None, OPEN) else (FPV if _AUD2305 == FIX else "closed"),
    "Beta.3 evidence item: matched LOADED runs of beta.1 vs beta.2 were done at beta.2 (not acceptance evidence); the "
    "matched idle-machine A4 and cancellation benchmark of the pinned baseline vs the final candidate (and the "
    "+40.8 % cancellation-median flag) is the integrator's: outcome " + IDLE_BENCH_OUTCOME + "; register status "
    + AUD23_05_STATUS + " (integrator parameter AUD23_05_STATUS).", [], [], "", "")

NEW_DEFECTS = [
    B2.D("B3-ISO-01", "P3", "View Code window (gui/pages/eda.py CodeDialog, opened by every page's View Code) saved "
         "the previous project's script, manifest and README - and, after the include-data question asked after the "
         "switch, its data columns - when a background import opened another project while the modal window or its "
         "folder / file dialog was open (same class as ISO-33 / S-14; privacy-adjacent). Found by the beta.3 re-scan.",
         "CodeDialog binds the opening page's AppState context (_owner_state); _withdrawn() re-checks it before the "
         "save, after the folder / file dialog and after the include-data question; after a switch nothing is "
         "written and WITHDRAWN_CODE_NOTE is shown. Copy unchanged; a window opened without a project is not bound; "
         "same-project data changes allowed (bundles resolved by data SHA).", J(T_ISO01), FPV,
         "Real Welch fit, real CodeDialog.exec(), real background import held and released (window open / inside "
         "the folder dialog / inside the .R dialog); positive controls write analysis.R and analysis_data.csv.",
         red=SCR.format("iso") + "out\\full_beta2.out (3/3 failed); out\\full_beta1.out (3/3 failed)",
         green="tests/test_b3_iso.py 10 passed; kit B3.iso01.* from source", impact="LOW-MEDIUM (re-scan)",
         origin="beta.3 workstream ISO re-scan (CONTEXT_AUDIT_ADDENDUM.csv ADD-05)", source=DIR,
         notes=N.format("ISO")),
    B2.D("B3-D03-RRR", "P3 (provisional)", "analysis/interpret.py brief(): a non-finite relative risk ratio (exp(B) "
         "overflow for the per-unit coefficient of a tiny-scale predictor) raised TypeError, so the multinomial "
         "result was lost (reproduced on beta.2 at scale ratio 1e6). Pre-existing; found by the D03 tests.",
         "The RRR branch states 'exp(B) (not representable)' instead of formatting a non-finite value.", J(T_RRR), FPV,
         "Exercised through run_analysis by the ratio 1e6 rows of the D03 scale-ratio test (crash on beta.2); no "
         "separate unit test of the sentence (coverage remark).",
         red=SCR.format("d03") + "red_beta2.out (ratio 1e6: crash in interpret.brief)",
         green="tests/test_b3_d03.py ratio1e+06 rows passed", origin="beta.3 workstream D03", source=DIR,
         notes=N.format("D03")),
]


def placeholder_rows() -> list[dict]:
    """One row per stale / superseded / inconsistent placeholder of STALE_PLACEHOLDER_REVIEW.csv (historical documents
    are never edited: the erratum is this record), plus one row for the integrator-owned README references."""
    out, readme = [], []
    for r in read(HERE / "STALE_PLACEHOLDER_REVIEW.csv"):
        v = r["verdict"]
        if v.startswith("not stale"):
            continue
        if v == "INTEGRATOR":
            if r["line"] != "0":
                readme.append(f"README.md:{r['line']}")
            continue
        fixed = "FIXED" in v
        info = v.startswith("unresolved")
        out.append(B2.D(f"B3-DOC-{len(out) + 1:02d}", "P4 (docs)", f"{r['file']}:{r['line']}: {r['text'][:200]}",
                        r["action"], "", NOCHG if info else FPV,
                        f"{v}; " + ("live file corrected in beta.3" if fixed else "information only (frozen folder)"
                                    if info else "erratum recorded here; the historical document stays unchanged"),
                        status=CLOSED if info else FIX, origin="beta.3 workstream EVID (STALE_PLACEHOLDER_REVIEW.csv)",
                        source=DIR, notes=N.format("EVID")))
    out.append(B2.D("B3-DOC-README", "P4 (docs)", "README.md still names candidate beta.2 (" + ", ".join(readme) + ") "
                    "and lacks the beta.3 items (per-parent subtest accounting, sanitized beta.2 JUnit, AUD23-03 rerun); its "
                    "'Since 1.4.0-beta.2' limitation still calls B2-STAT-D03 an open owner decision.",
                    "README.md is integrator-owned: candidate label, links and 'New in beta.3' (status: "
                    + README_STATUS + ").", "", FPV if README_STATUS == "done" else KOPEN, "",
                    status=FIX if README_STATUS == "done" else OPEN, origin="beta.3 workstream EVID "
                    "(STALE_PLACEHOLDER_REVIEW.csv INTEGRATOR rows)", source=DIR, notes=N.format("EVID")))
    return out


def build_defects(ev: Evidence) -> tuple[list[dict], list[str], int]:
    rows = read(B2DIR / "defect_register_v1.4.0-beta.2.csv")
    fields = list(rows[0].keys()) + B3_FIELDS
    n_old = len(rows)
    for r in rows:
        if r["id"] in CARRIED_UPDATES:
            st, cat, why, tests, kit, red, green = CARRIED_UPDATES[r["id"]]
            if st:
                r["status"] = st
            r.update(beta3_category=cat, beta3_rationale="Updated in beta.3. " + why, beta3_red_evidence=red,
                     beta3_green_evidence=green, beta3_final_suite_outcomes=ev.describe(tests),
                     beta3_kit_checks=ev.kit_status(kit))
        else:
            r.update(beta3_category=r["beta2_category"], beta3_rationale="Carried from beta.2 unchanged.",
                     beta3_red_evidence="", beta3_green_evidence="", beta3_final_suite_outcomes="", beta3_kit_checks="")
    have = {r["id"] for r in rows}
    kit_of = {"B3-ISO-01": K_ISO01}
    for t in NEW_DEFECTS + placeholder_rows():
        assert t["id"] not in have, t["id"]
        have.add(t["id"])
        cat, why = t.pop("beta2_category"), t.pop("beta2_rationale")
        for k in fields:
            t.setdefault(k, "")
        t.update(beta3_category=cat, beta3_rationale="New in beta.3. " + why, beta3_red_evidence=t["red_evidence"],
                 beta3_green_evidence=t["green_evidence"],
                 beta3_final_suite_outcomes=ev.describe(split(t["regression_tests"])),
                 beta3_kit_checks=ev.kit_status(kit_of.get(t["id"], [])))
        rows.append(t)
    return rows, fields, n_old


# ---- capability register -------------------------------------------------------------------------------------------------
CAP_NOTE = {
    "C-08": "beta.3: OD-B2-01 confirmed by the owner (request decision 1): category-specific multinomial bootstrap "
            "coefficient summaries stay UNAVAILABLE, no new estimand, G21 outside v1.4. B2-VAL-O01: a fit-budget stop "
            "inside a bootstrap draw is PARTIAL with exact counters and replay checks; validation refits of "
            "multinomial searches use fitting rule 2 (B2-STAT-D03).",
    "amd.validation.estimand.multinomial_coefficients": "beta.3: scope confirmed by the owner (OD-B2-01, request "
            "decision 1); unchanged.",
    "TYPED-ASSOC": "beta.3: superseded for C23 - the adjusted standardized Pearson residuals are now reported (C23-ADJRES, "
                   "typed schema 0.11); 'C23 standardized residuals not reported' above is the beta.2 state.",
    "ATA-0.9.0": "beta.3: adapter unchanged (0.9.0, ATA-CONTRACT-1.8.0); the configured runner records subtests per "
                 "parent (ATA-SUBTEST-RECORD). Final configured qualification run: " + ATA_RESULT + ".",
    "KIT-B2": "beta.3: unchanged inside SX-ACC-1.4.0b3-1 (KIT-B3).",
}
CAP_NEW = [
    ("C23-ADJRES", "C23 adjusted standardized Pearson residuals (table 'Adjusted standardized residuals (Pearson)')",
     "IMPLEMENTED", "analysis/builders.py _assoc_table (ADJ_RESID_TABLE, ADJ_RESID_R); core/typed_adapters.py "
     "_adjusted_residuals; analysis/reporting.py adjusted_residual_lines", J(T_C23),
     "chisq.test(correct = FALSE)$stdres, checked at every run against the closed form (rel 1e-10); labelled as "
     "distinct from the ordinary Pearson residuals (not shown); identical under Yates / Fisher / Monte Carlo; undefined "
     "cells missing with a stated reason; historical results 'not recorded' (never recomputed). Kit " + J(K_C23) + "."),
    ("TYPED-SCHEMA-0.11", "Typed record schema 0.11-provisional (adds descriptives.adjusted_residuals to assoc_table)",
     "IMPLEMENTED (versioned; explicit 0.10 reader)", "core/typed_result.py TYPED_SCHEMA, SCHEMA_010, _as_schema_010; "
     "tests/fixtures/a3/layout_fingerprints.json; tests/fixtures/a3/r78eeac9/",
     "tests/test_b3_c23.py::test_c23_schema_011_changes_only_the_assoc_table_layout ; "
     "tests/test_alpha3_audit16.py ; tests/test_alpha3_audit18.py",
     "Only assoc_table layouts changed; 0.10 records read unchanged; a 0.10 record claiming residuals refused."),
    ("MULTINOM-FIT-RULE-2", "Multinomial fitting rule 2 (Newton-Raphson to the MLE, stationarity check; flag "
     "multinom.fit.not_at_mle); Discovery FIT_RULES 5 (family-scoped)", "IMPLEMENTED",
     "analysis/multinom_rule.py; analysis/builders.py; analysis/comparison.py; discovery/rcode.py; discovery/engine.py; "
     "discovery/validate.py; export/audit.py; core/registry.py (C42 engine / limitation)", J(T_D03),
     "Converged = Newton decrement <= 1e-6; otherwise flagged and never converged; rule-1 history replayable "
     "(sx_disc_mn_rule 1, fit-rules-4). Kit " + J(K_D03) + "."),
    ("multinom.fit.not_at_mle", "Flag: multinomial fit not at the maximum likelihood (Newton decrement > 1e-6)",
     "WARNING (capability identifier; never converged)", "analysis/multinom_rule.py; core/registry.py C42 limitations",
     "tests/test_b3_d03.py::test_b2_stat_d03_not_at_the_maximum_is_flagged_never_converged",
     "Status warning, converged FALSE in the table, stored diagnostics and typed record. Kit B3.d03.not_at_mle_flagged."),
    ("ATA-SUBTEST-RECORD", "Per-parent subtest accounting of the configured ATA suite (sx-subtest-record/1)",
     "IMPLEMENTED", "tools/ata_configured/sx_subtest_record.py; tools/ata_configured/run_configured_suite.bat; "
     "tools/ata_junit_reconcile.py (HISTORICAL_ARCHIVES, --subtest-record, --current)", J(T_AUD05),
     "Historical non-verbose archives UNVERIFIABLE (P4); current runs RECONCILED or REJECTED with a named reason."),
    ("KIT-B3", "Acceptance kit SX-ACC-1.4.0b3-1 (b2-1 checks unchanged + case B3, 23 checks)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_b3.py, b3_data.py", "tests/test_b3_kit.py",
     "Frozen portable run of the final build: " + KIT_RESULT + ". See WS_KIT_NOTES.md."),
    ("ISO-CODE-WINDOW", "View Code window saves bound to the opening project (B3-ISO-01)", "IMPLEMENTED",
     "gui/pages/eda.py CodeDialog._withdrawn, _owner_state, WITHDRAWN_CODE_NOTE", J(T_ISO01),
     "Refused visibly after a project switch; kit " + J(K_ISO01) + "."),
]


def build_capabilities() -> tuple[list[dict], list[str], int]:
    cap = read(B2DIR / "capability_register_v1.4.0-beta.2.csv")
    cf = list(cap[0].keys()) + ["beta3_note"]
    n_old = len(cap)
    for r in cap:
        r["beta3_note"] = CAP_NOTE.get(r["id"], "")
    have = {r["id"] for r in cap}
    for t in CAP_NEW:
        assert t[0] not in have, t[0]
        cap.append(dict(zip(cf, t + ("new in beta.3",))))
    return cap, cf, n_old


# ---- requirements traceability ---------------------------------------------------------------------------------------------
TRACE_B3 = ["beta3_disposition", "beta3_status_note", "beta3_final_suite_outcomes"]
TRACE_UPDATE = {  # id: (new status or None, beta.3 disposition, note, evidence patterns)
    "OD-B2-01": (DECIDED, "Owner-confirmed scope (request decision 1)", "Multinomial category-specific bootstrap "
                 "coefficient summaries remain explicitly UNAVAILABLE; supported metrics, selection stability, exact "
                 "historical records, disclosures and non-vacuous replay preserved; no new estimand; G21 outside v1.4. "
                 "Verified unchanged by tests/test_b2_val.py and the multinomial budget variant (WS_VAL_NOTES).",
                 ["tests/test_b2_val.py",
                  "tests/test_b3_val.py::test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay"]),
    "C23-SR": (FIX, "Implemented (request decision 3)", "Adjusted standardized Pearson residuals, labelled and "
               "distinguished from ordinary Pearson residuals; verified against fresh native R and the closed form; "
               "typed schema 0.11; historical records 'not recorded'. See C23-ADJRES.", T_C23),
    "45C-D06": (None, "Harness implemented; matched LOADED runs done (beta.2, not acceptance evidence); matched "
                "idle-machine run: " + IDLE_BENCH_OUTCOME, "Erratum of the beta.2 wording 'matched run pending' "
                "(STALE_PLACEHOLDER_REVIEW.csv): the LOADED matched sessions were run; the idle-machine A4 and "
                "cancellation benchmark (pinned baseline vs final candidate) is the open part (AUD23-05: "
                + AUD23_05_STATUS + ").", []),
    "45C-D05": (None, "Implemented (see crosswalks); beta.2 owner decisions B2-STAT-D03 and C23-SR answered by the "
                "request (decisions 2 and 3) and implemented", "", T_D03 + T_C23),
    "45C-D03": (None, "Corrected; scope confirmed (OD-B2-01)", "", []),
}
TRACE_NEW = [  # (id, source, requirement, disposition, implementation, positive, negative, evidence, status, gaps)
    ("B3-REQ-D1", DIR + " decision 1", "OD-B2-01: confirm the multinomial bootstrap coefficient scope", "Confirmed by "
     "the owner; no change", "", "tests/test_b2_val.py",
     "tests/test_b3_val.py::test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay",
     "WS_VAL_NOTES.md", DECIDED, ""),
    ("B3-REQ-D2", DIR + " decision 2", "B2-STAT-D03: correct multinomial convergence on every path; independent MLE "
     "reference; no PF024 relaxation; resolve the strict xfail; preserve historical fit identity", "Corrected "
     "(multinomial fitting rule 2)", "see B2-STAT-D03, MULTINOM-FIT-RULE-2, B3-D03-RRR", J(T_D03[:7]),
     J(T_D03[7:13]), "WS_D03_NOTES.md; kit B3.d03.*", FIX, "Open observations for the owner: separation heuristic is "
     "scale-dependent; converged together with the separation warning under complete separation."),
    ("B3-REQ-D3", DIR + " decision 3", "C23: adjusted standardized Pearson residuals, labelled and distinguished; "
     "native R and formula; 2x2 / r x c, orientation, sparse / zero cells, margins; history preserved",
     "Implemented", "see C23-SR, C23-ADJRES, TYPED-SCHEMA-0.11", J(T_C23[:5]), J(T_C23[5:]),
     "WS_C23_NOTES.md; kit B3.c23.*", FIX, "Only adjusted residuals are shown (documented decision)."),
    ("B3-REQ-D4", DIR + " decision 4", "B2-VAL-O01: fit-budget exhaustion inside a bootstrap draw is PARTIAL with "
     "exact counters, identity and replay scope; true failures, cancellation and tamper still detected", "Corrected",
     "see B2-VAL-O01", J(T_VAL[5:8]), J(T_VAL[:5] + T_VAL[8:9]), "WS_VAL_NOTES.md; kit B3.val.*", FIX,
     "Split-part vs draw asymmetry for a genuine selection error (owner may align later)."),
    ("B3-REQ-D5", DIR + " decision 5", "BETA2-AUD-05: historical subtest counts UNVERIFIABLE (P4); current runs "
     "reconcile parent / subtest accounting and reject inconsistent evidence", "Corrected", "see BETA2-AUD-05, "
     "ATA-SUBTEST-RECORD", J(T_AUD05[:1] + T_AUD05[5:]), J(T_AUD05[1:5]), "WS_EVID_NOTES.md", FIX,
     "Final configured run with the new runner: " + ATA_RESULT + "."),
    ("B3-REQ-D6", DIR + " decision 6", "Deterministic controls for S-08 / S-11 / S-12 / S-13; investigate further "
     "material findings; preserve cumulative controls", "Controls added; one new finding fixed (B3-ISO-01)",
     "see B2-SYS-S-08 / -11 / -12 / -13, B3-ISO-01; CONTEXT_AUDIT_ADDENDUM.csv (28 rows)",
     J([t for v in T_S.values() for t in v]), J(T_ISO01), "WS_ISO_NOTES.md; kit B3.iso01.*", FIX,
     "ISO-41 / ISO-43 unchanged (beta.2 notes, 45A-04)."),
    ("B3-REQ-E1", DIR + " evidence", "Matched idle-machine A4 and cancellation benchmarks, pinned baseline vs final "
     "candidate; investigate the +40.8 % cancellation-median flag; raw timings preserved; no automatic exception",
     "Integrator: " + IDLE_BENCH_OUTCOME, "tools/sx_bench_frozen.py", "", "", "PERF_PLAN.md (beta.2); final evidence",
     OPEN if IDLE_BENCH_OUTCOME == PENDING else FIX, "AUD23-05 status: " + AUD23_05_STATUS + "."),
    ("B3-REQ-E2", DIR + " evidence", "Complete sanitized per-node JUnit and logs, group / commit mapping, skip / "
     "warning reasons, strict xfail disposition, configured ATA under distinct interpreters and frozen controller, "
     "crosswalks / registers, internal audit and re-audit closure; missing beta.2 raw sanitized JUnit",
     "Beta.2 JUnit supplied sanitized; beta.3 final evidence: integrator", "tools/sanitize_junit.py; this generator",
     J(T_JUNIT[:1]), J(T_JUNIT[1:]), "evidence_inputs/beta2_junit/; final suite " + SUITE_COUNTS + "; ATA "
     + ATA_RESULT, FIX, "Strict xfail resolved as a genuine pass (B2-STAT-D03)."),
    ("B3-REQ-E3", DIR + " evidence", "Retain the original AUD23-03 controls and rerun them on the final source",
     "Controls kept unmodified; beta.2 11/11 PASS; final rerun: " + AUD23_03_RERUN, "tools/run_aud23_03.py",
     J(T_AUD2303[:1]), J(T_AUD2303[1:]), "evidence_inputs/aud23_03/", FIX, ""),
    ("B3-REQ-E4", DIR + " evidence", "Correct stale documentation placeholders; explain and map outstanding "
     "requirements", "Reviewed (STALE_PLACEHOLDER_REVIEW.csv, 350 rows); errata B3-DOC-*; README: " + README_STATUS,
     "", "", "", "STALE_PLACEHOLDER_REVIEW.csv; defect register B3-DOC-*", FIX, ""),
    ("B3-REQ-E5", DIR + " evidence", "One immutable corrected candidate with source / portable / evidence / "
     "acceptance / ATA kit assets and SHA256SUMS; earlier scope preserved (45A-03, 45A-07, 44C-44F to v1.8, "
     "clean-machine deferral, portable-only Windows x64); no discretionary features, precision changes or "
     "dependency upgrades", "Candidate commit: " + FINAL_COMMIT, "", J(T_KIT + T_DOCS), "",
     "manual_acceptance_v1.4.0.md §6; release notes", "PRESERVED", "44C-44F and clean machine: DEFERRED - OWNER "
     "APPROVED (not PASS)."),
    ("B3-REQ-E6", DIR + " evidence", "Two complementary independent Windows qualification rounds on the exact bytes; "
     "explicit owner GO before stable promotion; no rebuild for label removal", "Pending by definition", "", "", "",
     "manual_acceptance_v1.4.0.md", OPEN, "Q1 / Q2 and owner GO."),
]


def build_trace(ev: Evidence) -> tuple[list[dict], list[str], int]:
    rows = read(B2DIR / "requirements_traceability_v1.4.0-beta.2.csv")
    fields = list(rows[0].keys()) + TRACE_B3
    n_old = len(rows)
    for r in rows:
        if r["id"] in TRACE_UPDATE:
            st, disp, note, tests = TRACE_UPDATE[r["id"]]
            if st:
                r["status"] = st
            r.update(beta3_disposition=disp, beta3_status_note=note, beta3_final_suite_outcomes=ev.describe(tests))
        else:
            r.update(beta3_disposition="carried from beta.2", beta3_status_note="", beta3_final_suite_outcomes="")
    for t in TRACE_NEW:
        d = dict(zip(fields[:10], t))
        d["final_suite_outcomes"] = ""
        d["beta2_note"] = ""
        d.update(beta3_disposition="new in beta.3", beta3_status_note="",
                 beta3_final_suite_outcomes=ev.describe(split(d["positive_tests"]) + split(d["negative_tests"])))
        rows.append(d)
    return rows, fields, n_old


# ---- Rev4 crosswalks ---------------------------------------------------------------------------------------------------------
B3_COVER = {  # rev4 id -> (named beta.3 tests, kit check ids, reason)
    "C23": (T_C23, K_C23, "beta.3 (request decision 3, C23-ADJRES): adjusted standardized Pearson residuals reported, "
            "labelled and distinguished from ordinary Pearson residuals; vs fresh native R chisq.test()$stdres and the "
            "closed form, 2x2 / r x c, orientation, sparse / zero cells, zero margins, Yates / Fisher / MC invariance, "
            "typed record 0.11, export replay, historical records not recomputed."),
    "C42": (T_D03, K_D03, "beta.3 (request decision 2, MULTINOM-FIT-RULE-2): every multinomial fit at the MLE within "
            "1e-6 SE or flagged multinom.fit.not_at_mle; independent Newton MLE over scale ratios 1..1e8, K = 4 Type "
            "II, PF024 unchanged, Model Comparison / Discovery / validation / generated code; history replays under "
            "rule 1; the strict xfail is a genuine pass."),
    "A-02": (T_C23, K_C23, "beta.3: the C23 standardized residuals missing at beta.2 are implemented (C23-ADJRES); the "
             "other A-02 evidence is carried from beta.2."),
}
B3_EXTRA = {  # rev4 id -> (additional named beta.3 evidence on a row whose disposition is carried)
    "C-08": (T_VAL, K_VAL), "ATA-W02": (T_VAL[4:6], K_VAL[1:3]), "X14": (T_AUD05, []),
}
PARAM = {"G25": G25_DISPOSITION, "G27": G27_DISPOSITION}
XW_NEW = ["b3_disposition", "b3_new_tests", "b3_kit_checks", "b3_final_suite_outcomes", "b3_carried_tests_at_final",
          "b3_verification", "b3_reason", "b3_missing"]


def build_crosswalks(ev: Evidence) -> dict[str, list[dict]]:
    out = {}
    for name in B2.XW_FILES:
        rows = read(B2DIR / "rev4" / name)
        fields = list(rows[0].keys()) + XW_NEW
        for r in rows:
            rid, b2d = r["rev4_id"], r["b2_disposition"]
            old = [p for p in split(r["exact_tests"]) + split(r["b2_new_tests"]) if p.startswith("tests/")]
            tests, kit, reason = B3_COVER.get(rid, B3_EXTRA.get(rid, ([], [])) + ("",))
            r["b3_new_tests"] = J(tests)
            r["b3_kit_checks"] = ev.kit_status(kit)
            r["b3_final_suite_outcomes"] = ev.describe(tests)
            r["b3_carried_tests_at_final"] = ev.describe(old)
            r["b3_verification"] = ev.verification(tests + old, kit)
            probs = ev.problems(tests + old, kit)
            if rid in PARAM:
                disp, miss = PARAM[rid]
                r["b3_disposition"], r["b3_missing"] = disp, miss
                r["b3_reason"] = f"integrator parameter (beta.2: {b2d}; {r['b2_missing']})"
            elif rid in B3_COVER:
                r["b3_disposition"] = "PARTIAL" if probs else "COVERED"
                r["b3_reason"], r["b3_missing"] = reason, " | ".join(probs)
            elif b2d == "COVERED" and probs:
                r["b3_disposition"], r["b3_reason"] = "PARTIAL", "named evidence not reproduced at the final commit"
                r["b3_missing"] = " | ".join(probs)
            else:
                r["b3_disposition"], r["b3_missing"] = b2d, r["b2_missing"]
                r["b3_reason"] = "carried from beta.2" + (" with added beta.3 evidence" if tests else "")
        write(OUTDIR / "rev4" / name, fields, rows)
        out[name] = rows
    return out


# ---- import of the private raw evidence (integrator) -------------------------------------------------------------------------
def _import(kind: str, args: list[str]) -> None:
    if FINAL_COMMIT == PENDING:
        raise SystemExit("set FINAL_COMMIT first: the imported files are named after the build commit")
    B2.SUITE, B2.KIT = SUITE, KIT          # the beta.2 importers write to their module-level targets
    if kind == "junit":
        B2.import_junit(args[0], args[1:])
    else:
        B2.import_kit(args[0])


OUTDIR = HERE


def main() -> None:
    global OUTDIR
    a = sys.argv[1:]
    if a[:1] == ["--import-junit"]:
        return _import("junit", a[1:])
    if a[:1] == ["--import-kit"]:
        return _import("kit", a[1:])
    if a[:1] == ["--out"]:
        OUTDIR = pathlib.Path(a[1])
    ev = Evidence()
    defects, df, nd = build_defects(ev)
    write(OUTDIR / "defect_register_v1.4.0-beta.3.csv", df, defects)
    cap, cf, nc = build_capabilities()
    write(OUTDIR / "capability_register_v1.4.0-beta.3.csv", cf, cap)
    trace, tf, nt = build_trace(ev)
    write(OUTDIR / "requirements_traceability_v1.4.0-beta.3.csv", tf, trace)
    xw = build_crosswalks(ev)
    print(f"evidence: suite {'imported' if ev.suite_ok else 'PENDING'}, kit {'imported' if ev.kit_ok_ else 'PENDING'}, "
          f"ATA {'imported' if ev.ata_ok_ else 'PENDING'} (FINAL_COMMIT {FINAL_COMMIT})")
    print(f"defects: {nd} carried + {len(defects) - nd} new = {len(defects)}")
    print(f"capabilities: {nc} carried + {len(cap) - nc} new = {len(cap)}")
    print(f"requirements: {nt} carried + {len(trace) - nt} new = {len(trace)}")
    print("defect status:", dict(Counter(r["status"] for r in defects)))
    print("defect beta3_category:", dict(Counter(r["beta3_category"] for r in defects)))
    for k, rows in xw.items():
        print(k, len(rows), dict(Counter(r["b3_disposition"] for r in rows)))


if __name__ == "__main__":
    main()
