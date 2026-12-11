"""Builds the v1.4.0 (final) registers and Rev4 crosswalks (successor of docs/v1.4.0-beta.3/make_registers.py).
Run from the repository root:

    python docs/v1.4.0/make_registers.py [--out <folder>]

Inputs (all in this repository):
- the beta.3 registers and Rev4 crosswalks (docs/v1.4.0-beta.3/*_v1.4.0-beta.3.csv, docs/v1.4.0-beta.3/rev4/*.csv);
- the beta.3 generator, used as a library for its evidence model, importers and CSV reader / writer (a private module
  instance whose evidence locations are re-bound to this folder: _beta3());
- once imported (see IMPORT): evidence_inputs/suite_nodes_<commit7>.csv (per-node outcome of the pinned final-commit
  source suite, matched to its collect-only list), evidence_inputs/kit_results_<commit7>.csv (the frozen-portable kit
  run, contract SX-ACC-1.4.0-1), final_evidence/ata/ (the configured ATA qualification run) and the import record
  evidence_inputs/imports_<commit7>.json (commit, sha256 and counts of each import).

Rules (unchanged from beta.3, BETA3-AUD-04 / -05, RA-03..06 / -13, RB-02 / -03 / -07):
- Every beta.3 record is carried forward: no row merged or deleted, every beta.3 field kept byte for byte; v1.4.0
  columns (f140_*) are appended. A carried record's status changes only when this cycle corrected or decided it (none
  does at present: see CARRIED_NOTES).
- A crosswalk row is COVERED only when the COMPLETE final evidence is imported and every cited item PASSED (tests/
  nodes passed or declared skips, kit checks and carried kit cells PASS with the cited count, adapter nodes passed in
  the configured ATA run). Rows COVERED at beta.3 are re-checked on the final candidate: until its evidence is imported
  they are PENDING_FINAL_EVIDENCE, never COVERED. Imported failures make a row PARTIAL.
- Favourable developer evidence closes nothing formally: corrections stay CORRECTED_PENDING_VERIFICATION until the
  independent rounds (Q1 / Q2) and the owner's authorization.
- The directive's gate (F140-REQ-G1: zero open P0-P2, no unapproved P3, no mandatory coverage gap, the final evidence
  complete and passing, Q1 / Q2 GO, owner publication authorization) is derived from the registers by gate_state(),
  fail-closed. It is honestly OPEN until all of that exists.
- Every output field is quoted (csv.QUOTE_ALL); ids are joined with ' ; ' only.

Successor bindings (v1.4.0): FINAL_COMMIT is the build commit of the candidate (fe5f5a8, `_build.json` clean,
candidate null). The source suite is run at that commit (pinned tree); test files added to the repository after it
(documentation tests only, `git diff <FINAL_COMMIT>..HEAD -- src` empty) are declared in POST_BUILD_TESTS with their
reason and are not expected in the pinned suite unless it was run at a later commit (SUITE_COMMIT, src identical: the
suite import records SUITE_COMMIT, and the evidence is complete only while this repository's src/statexplore digest
(tools/sx_provenance.py) equals the build's src_digest BUILD_SRC_DIGEST). The kit contract is SX-ACC-1.4.0-1 (all 345 checks incl. case F1).

INTEGRATOR (exact procedure in RELEASE_NOTES_v1.4.0.md section 12): set the constants below, import, re-run, commit:
    python -m pytest tests --collect-only -q -p no:cacheprovider > <collect-only list>       (in the pinned tree)
    python docs/v1.4.0/make_registers.py --import-junit <logs dir> <collect-only list> <group> [<group> ...]
    python docs/v1.4.0/make_registers.py --import-kit <StatExplore_v1.4.0_Acceptance_Results_*.zip>
    python docs/v1.4.0/make_registers.py --import-ata <out folder of tools/ata_configured/run_configured_suite.bat>
    python docs/v1.4.0/make_registers.py
"""
import importlib.util
import pathlib
import re
import sys
from collections import Counter

# =====================================================================================================================
# INTEGRATOR-SET VALUES. "PENDING" until the evidence exists; re-run this script after setting them.
# =====================================================================================================================
FINAL_COMMIT = "fa919a94bafc7aa37c3c7252acad6bf2034ccdd9"   # full 40-hex build commit of the private stable candidate
BUILD_SRC_DIGEST = "b13932661f2f5f5bcf27ad5bb736d48171ea614583088ed3d0a52219a34ab34e"  # _build.json src_digest of the build
SUITE_COMMIT = "124e40760e52ebf67414f30b56cfa9b038c6ae1b"  # 40-hex commit of the tree the pinned suite ran in (its src identical to FINAL_COMMIT's)
SUITE_COUNTS = "4190 unique nodes: 3949 passed, 241 declared skips, 0 xfailed, 0 failed"   # exactly "N unique nodes: a passed, b declared skips, c xfailed, d failed" (= the import)
KIT_RESULT = "Overall PASS 345/345 (F1 15/15), 12 measurements"   # starts "Overall PASS|FAIL <pass>/<total>" (= import)
ATA_RESULT = "395/395 passed, 15 subtests (11 + 4) RECONCILED, ACCOUNTED; qualification mode on the exact portable of fa919a9, frozen controller of the build's ATA Pilot Kit (digest bba787b8), pilots 20261211, CPython 3.11.1 + 3.13.9" # starts "<passed>/<total> passed" (= the imported configured ATA run)
AUD23_05_STATUS = "CLOSED"    # AUD23-05 (A4 idle benchmark): OPEN / CLOSED / CORRECTED_PENDING_VERIFICATION
A4_OUTCOME = ("REVIEW_REQUIRED with three investigated flags, owner approved on 2026-12-11 (accept the "
              "dispositions, close AUD23-05): matched Beta.2 vs fa919a9, SX-BENCH-FROZEN 1.0.0-reviewer-fix1, 10 "
              "interleaved pairs + 1 warm-up each, 100,000 rows, tiers E / B / K; 2 runs LOADED by background "
              "applications; B.fit.kruskal_wallis +0.18 s (+35 %) is cost moved from the preceding mann_whitney "
              "(-0.17 s; the pair +0.8 %, all 13 fits +0.7 %; B3-MAN-01 per-request R reset moves R's memory "
              "reclamation); K.kit +1.3 s on 112 s (+1.3 %, the final kit's B1 case does more); without the 2 LOADED "
              "runs B.process wall time is +1.09 s on 93 s (+1.2 %, over the 1.0 s absolute rule; +0.88 s with all "
              "runs), found by the independent review and also owner approved; thresholds unchanged; "
              "SX_F140_PERF_20261211_094732_116ea6e8.zip")
# A4_OUTCOME: matched A4 / cancellation qualification of the final candidate (directive sections 5, 8.3)
Q1_RESULT = "GO with owner-accepted deviations: SX_F140_Q1_20261211_072707_a37bbc11 on the exact portable 1d997e3e (exe 0c9fb66a); all stages PASS or REVIEW_REQUIRED and dispositioned (matched_power environment identity only, numerics identical; suite skips declared or HRS data absent; the one docs-test FAIL needs the post-build hash and passes at 124e407); fresh-context AI review agent GO for the binary"       # independent Q1 on the exact bytes: "GO ..." once the reviewer's verdict exists
Q2_RESULT = "GO with owner-accepted deviations: SX_F140_Q2_20261211_082226_5986cdc0, fresh process on the same bytes; matched_power environment identity only; path_long controlled refusal with Windows long paths disabled; suite skips declared or HRS data absent; 0 failures"       # independent Q2 (fresh process, unique id) on the same bytes: "GO ..."
OWNER_AUTHORIZATION = "Owner approved publication on 2026-12-11 (Final Owner Decisions and Publication Authorization): publish the exact qualified Windows x64 portable as v1.4.0 stable once zero P0-P2, no unapproved residual P3 and all mandatory gates are satisfied; final acceptance sign-off delegated to the developer and the qualification AI agent (a delegated authorization, not an owner signature)"    # the owner's explicit publication authorization, in words (approved())
MANUAL_SESSION = "Not performed by a person; owner decision 2026-12-11 (approved): closed by an automated run of the exact frozen kit on the real Windows display with window screenshots (320 of 345 checks, F1 15/15; 25 B2 / B3 checks stopped by the kit-harness limitation F140-QUAL-04) plus native dialogs used as a person does (exit 0), the real-display launch (title StatExplore 1.4.0, R ready 4.6.2) and the mapped automated substitutes (MANUAL_SUBSTITUTES_fa919a9.md)"  # outcome of the physical session of manual_acceptance_v1.4.0.md section 4 (final bytes)
MANUAL_SECTION7 = ("Owner approved on 2026-12-11: accept the mapped automated substitutes for the repetitive "
                   "physical tests, subject to independent verification")  # owner decision on the items of manual section 7 not repeated physically (approved())
# G25 / G27 (disposition, missing): only COVERED (its cited evidence still checked) or ACCEPTED_DECISION with the
# owner's approval text satisfies the gate.
G25_DISPOSITION = ("ACCEPTED_DECISION", "A4 performance: matched qualification of the final candidate fa919a9 done "
                   "(A4_OUTCOME); three flags investigated and explained, thresholds unchanged; owner approved on "
                   "2026-12-11 (accept the dispositions and close AUD23-05).")
G27_DISPOSITION = ("ACCEPTED_DECISION", "Q1 / Q2 GO on the exact final candidate; the physical session of "
                   "docs/v1.4.0/manual_acceptance_v1.4.0.md section 4 closed by the owner's decision of 2026-12-11 "
                   "(approved: automated real-display run of the exact frozen kit, F140-QUAL-04 accepted); the items "
                   "of its section 7 by the mapped automated substitutes (owner approved); physically disconnected "
                   "operation waived by the owner (socket monitor accepted); 44C-44F and clean machine DEFERRED - OWNER "
                   "APPROVED (not PASS).")
# =====================================================================================================================

HERE = pathlib.Path(__file__).resolve().parent
DOCS = HERE.parent
ROOT = DOCS.parent
B3DIR = DOCS / "v1.4.0-beta.3"
PENDING = "PENDING"
COMMIT_OK = re.fullmatch(r"[0-9a-f]{40}", FINAL_COMMIT) is not None
C7 = FINAL_COMMIT[:7] if COMMIT_OK else PENDING
INPUTS = HERE / "evidence_inputs"
KITV = "SX-ACC-1.4.0-1"
DIR = "v1.4.0 Final Release Correction Directive (Priority 45C final, 2026-12-10)"
AUDIT = ("v1.4.0 independent internal audit of 570d0fe (fresh context; report kept privately by the integrator); "
         "follow-ups merged at f3630c0")
TBAUDIT = "v1.4.0 time-boxed read-only audit of exact beta.3 source (docs/v1.4.0/STOPPING_POINT_2026-12-10.md)"
FIX, OPEN, CLOSED, DECIDED = "CORRECTED_PENDING_VERIFICATION", "OPEN", "CLOSED", "ACCEPTED_DECISION"
PFE = "PENDING_FINAL_EVIDENCE"
FPV, KOPEN, NOCHG, OWNER = ("fixed pending verification", "known open", "verified no change needed",
                            "needs owner decision")
OWNER_P3, OWNER_P4 = "owner-approved residual P3", "owner-approved residual P4"
T_OD02 = ["tests/test_f140_od02.py::" + t for t in (
    "test_f140_od02_genuine_beta3_interpretations_get_a_correction_notice_never_a_rewrite",
    "test_f140_od02_notice_is_independent_of_the_jn_disclosure",
    "test_f140_od02_current_code_on_the_same_data_writes_consistent_text_and_equal_numbers",
    "test_f140_od02_historical_validation_labels_get_a_legend_from_the_recorded_alias_map",
    "test_f140_od02_legend_edge_cases_never_guess",
    "test_f140_od02_validation_panel_and_export_readme_show_the_legend")]
CARRIED_DECIDED = {"BETA3-RB-05", "M-01"}      # carried P4 residuals the owner approved on 2026-12-11 (FAUD-09)
FAUD = "independent fresh-context audit of 5c08d39, phase 1 (E:\\fq\\audit\\AUDIT_PHASE1.md, kept privately)"
T_FAUD = "tests/test_f140_faud.py"
N = "docs/v1.4.0/WS_{}_NOTES.md"
SCR = "E:\\sx_v140f_work\\{}\\"     # private scratch folders of the workstreams (raw outputs; not published)
# test files added after FINAL_COMMIT (documentation only; not in the pinned suite): file -> reason
POST_BUILD_TESTS = {"tests/test_f140_docs.py": "v1.4.0 registers / release notes test, added after the build commit "
                                               "(no application code; run separately, see the release notes)"}


def _beta3():
    """A private instance of the beta.3 generator (the historical file is never edited for this): its evidence model
    (Evidence: complete-evidence rule, pattern matchers, gate_problems), importers and CSV reader / writer, with the
    evidence locations and integrator values re-bound to v1.4.0. Nothing of the beta.3 outputs is generated here."""
    spec = importlib.util.spec_from_file_location("make_registers_b3_for_f140", B3DIR / "make_registers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.HERE, m.INPUTS, m.KITV = HERE, INPUTS, KITV
    m.FINAL_COMMIT, m.COMMIT_OK, m.C7 = FINAL_COMMIT, COMMIT_OK, C7
    m.SUITE, m.KIT = INPUTS / f"suite_nodes_{C7}.csv", INPUTS / f"kit_results_{C7}.csv"
    m.MANIFEST = INPUTS / f"imports_{C7}.json"
    m.ATA_DIR = HERE / "final_evidence" / "ata"
    m.ATA_NODES = m.ATA_DIR / "nodes.csv"
    m.SUITE_COUNTS, m.KIT_RESULT, m.ATA_RESULT = SUITE_COUNTS, KIT_RESULT, ATA_RESULT
    m.SUCCESSOR_CASES, m.SUCCESSOR_TESTS = (), ()     # every kit case and every test file is v1.4.0 evidence
    m._test_files = _test_files
    return m


def _test_files() -> set[str]:
    """tests/test_*.py files defining a test (each must have nodes in the pinned suite); a POST_BUILD_TESTS file only
    when the imported suite has it (a suite run at a later SUITE_COMMIT)."""
    import ast
    suite = {r["node_id"].split("::")[0] for r in read(B3.SUITE)} if B3.SUITE.is_file() else set()
    out = set()
    for f in sorted((ROOT / "tests").glob("test_*.py")):
        rel = f"tests/{f.name}"
        if rel in POST_BUILD_TESTS and rel not in suite:
            continue
        tree = ast.parse(f.read_bytes())
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")
               or isinstance(n, ast.ClassDef) and n.name.startswith("Test") for n in ast.walk(tree)):
            out.add(rel)
    return out


B3 = _beta3()
read, write, split, approved, _sev = B3.read, B3.write, B3.split, B3.approved, B3._sev
SUITE_COMMIT_OK = re.fullmatch(r"[0-9a-f]{40}", SUITE_COMMIT) is not None


def src_digest() -> str:
    """Digest of this repository's src/statexplore by the build's own rule (tools/sx_provenance.py tree_digest)."""
    spec = importlib.util.spec_from_file_location("sx_provenance_f140reg", ROOT / "tools" / "sx_provenance.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.tree_digest(m.working_tree_files(ROOT))[0]


SRC_DIGEST = src_digest()


def Evidence():
    """The beta.3 evidence model on the v1.4.0 inputs, plus the successor bindings: the suite import names the tree it
    ran in (SUITE_COMMIT) and this repository's source is the build's (BUILD_SRC_DIGEST); otherwise not complete."""
    ev = B3.Evidence()
    if ev.suite_ok and (ev.man.get("suite") or {}).get("tree_commit") != SUITE_COMMIT:
        ev.why.append(f"suite import record names tree {(ev.man.get('suite') or {}).get('tree_commit')}, not "
                      f"SUITE_COMMIT {SUITE_COMMIT}")
    if SRC_DIGEST != BUILD_SRC_DIGEST:
        ev.why.append(f"src/statexplore digest {SRC_DIGEST[:12]} differs from the build's src_digest "
                      f"{BUILD_SRC_DIGEST[:12]} (registers must describe the built source)")
    return ev


def _import(kind: str, args: list[str]) -> None:
    """The beta.3 importers bound to v1.4.0; the suite import also records SUITE_COMMIT (the pinned tree)."""
    import json
    if kind == "junit" and not SUITE_COMMIT_OK:
        raise SystemExit("set SUITE_COMMIT (the full 40-hex commit of the tree the pinned suite ran in) first")
    B3._import(kind, args)
    if kind == "junit":
        man = json.loads(B3.MANIFEST.read_text(encoding="utf-8"))
        man["suite"]["tree_commit"] = SUITE_COMMIT
        B3.MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def J(xs) -> str:
    return " ; ".join(xs)


# ---- named v1.4.0 evidence (exact test function ids of tests/, exact kit check ids of SX-ACC-1.4.0-1) -----------------
TI, TIG, TN, TS, TV, TA, TK = ("tests/test_f140_iso.py", "tests/test_f140_iso_gui.py", "tests/test_f140_interp.py",
                               "tests/test_f140_studio.py", "tests/test_f140_val.py", "tests/test_f140_audit.py",
                               "tests/test_f140_kit.py")
T_MAN01 = [TI + "::test_b3_man_01_*", TIG + "::test_b3_man_01_real_gui_teaching_gaussian_then_binary"]
K_MAN01 = ["F1.man01.jn_owner", "F1.man01.env_clean", "F1.man01.fresh_equal"]
T_MAN02 = [TN + "::test_b3_man_02_*"]
K_MAN02 = ["F1.man02.spline_narrative"]
T_MAN03 = [TS + "::test_b3_man_03_*"]
K_MAN03 = ["F1.man03.no_rows_visible", "F1.man03.boundary_20000"]
T_MAN04 = [TV + "::test_b3_man_04_*"]
K_MAN04 = ["F1.man04.panel_replay_16k", "F1.man04.draw_identity", "F1.man04.tamper_draw_coefficient",
           "F1.man04.multinomial_not_applicable"]
T_GRID = [TS + "::test_b3_s3_*"]
K_GRID = ["F1.man03.default_grid_ends"]
T_RRR = [TN + "::test_f140_s3_extreme_ratios_in_prose_use_the_table_format",
         TN + "::test_f140_s3_multinomial_ill_scaled_rrr_in_interpretation"]
T_C23 = [TN + "::test_f140_c23_results_text_names_the_largest_residual_through_the_real_page"]
T_C23ROWS = [TN + "::test_f140_c23_fixture_row_counts_for_the_manual",
             TK + "::test_c23_fixture_rows_stated_in_the_guide_are_the_generators"]
T_LABELS = [TV + "::test_b3_man_04_canonical_identity_and_separate_labels_factor_levels_and_colons",
            TV + "::test_b3_man_04_adverse_names_and_selected_model_variation"]
T_HIST = [TI + "::test_b3_man_01_historical_beta3_contamination_is_disclosed_never_rewritten",
          TV + "::test_b3_man_04_historical_beta3_record_exports_with_restored_identity_and_replays",
          TN + "::test_b3_man_02_stored_interpretation_is_never_rewritten"]
T_KIT = [TK]
T_DOCS = ["tests/test_f140_docs.py"]
KIT_F1 = K_MAN01 + K_MAN02 + ["F1.man02.ill_scaled_rrr", "F1.man02.c23_results_line"] + K_MAN03 + K_GRID + K_MAN04 \
    + ["F1.man04.labels_alias_free"]

# ---- defect register -----------------------------------------------------------------------------------------------------
F140_FIELDS = ["f140_category", "f140_rationale", "f140_red_evidence", "f140_green_evidence",
               "f140_final_suite_outcomes", "f140_kit_checks"]
KIT_RED = SCR.format("kit") + "red_f1_beta3.out (case F1 run inside the exact beta.3 tree: 12 FAIL / 3 PASS)"
KIT_GREEN = "frozen kit SX-ACC-1.4.0-1 on the fa919a9 build: 345/345 PASS, F1 15/15 (E:\\sx_v140f_work\\logs\\kit5_full_f1.txt)"

CARRIED_NOTES = {   # carried beta.3 id -> v1.4.0 note (status unchanged)
    "AUD23-05": "v1.4.0: the reviewer's corrected A4 benchmark v0.9.3 of beta.3 was favorable (directive section 5: "
                "20/20 idle, 20/20 selftests, no regression flag; cancellation K60 .665 -> .680 s). The matched A4 / "
                "cancellation qualification of the final candidate is part of Q2 (directive section 8.3): outcome "
                + A4_OUTCOME + "; register status " + AUD23_05_STATUS + " (integrator parameter AUD23_05_STATUS; "
                "closing it on the reviewer's corrected run is an owner decision, release notes section 10).",
    "BETA3-RB-05": "v1.4.0: unchanged (P4 numerical-resolution limit of the separation certificate); owner "
                   "approved it as one of the five documented P4 residuals on 2026-12-11.",
    "M-01": "v1.4.0: unchanged (P4); owner approved it as one of the five documented P4 residuals on 2026-12-11.",
    "B3-ISO-01": "v1.4.0: unchanged code; NOT MANUALLY VERIFIED on beta.3 at the owner's request; the final physical "
                 "session repeats both code-window save routes (manual_acceptance_v1.4.0.md section 4.11); kit "
                 "B3.iso01.* re-run in the frozen SX-ACC-1.4.0-1 run.",
    "B2-STAT-D03": "v1.4.0: unchanged code; manual D03(2) (historical beta.2 multinomial project, NOT MANUALLY "
                   "VERIFIED on beta.3) now has the project shipped in the kit (MANUAL_FIXTURES, F1.fixtures) and a "
                   "physical step (manual section 4.10).",
    "B2-VAL-O01": "v1.4.0: re-verified with validation record schema 4 (B3-MAN-04): the coefficient identity check "
                  "accepts draws that never produced a fit (budget / cancelled / failed), so PARTIAL stays PARTIAL "
                  "(a WIP regression caught by tests/test_b3_val.py before merge).",
    "B3-D03-RRR": "v1.4.0: unchanged ('exp(B) (not representable)' for a non-finite ratio); finite extreme ratios now "
                  "use the table formatter in prose (F140-OBS-02).",
}


def drow(i, sev, summ, corr, tests, cat, why, *, status=FIX, origin=DIR, red="", green="", kit=(), notes="",
         impact="") -> dict:
    return {"id": i, "severity": sev, "origin": origin, "summary": summ, "correction": corr,
            "regression_tests": J(tests) if isinstance(tests, list) else tests, "status": status,
            "disposition_source": DIR, "notes": notes, "provisional_impact": impact, "red_evidence": red,
            "green_evidence": green, "f140_category": cat, "f140_rationale": why, "f140_red_evidence": red,
            "f140_green_evidence": green, "_kit": list(kit)}


NEW_DEFECTS = [
    drow("B3-MAN-01", "P2", "Stale Johnson-Neyman interpretation across Teaching analyses: after a Gaussian "
         "continuous-moderator JN analysis, binary categorical-moderator analyses (b2_iso_a / b2_iso_c, resp ~ g*x) "
         "carried the earlier JN interval (-5.191 to 4.003) in their interpretation (owner report, beta.3).",
         "Root cause: worker.R evaluates every request in one persistent environment; teaching.build() used "
         "exists(\"sx_jn\"), so a later request found the earlier object. Each analysis / Teaching request now starts "
         "from the data-load baseline (rbridge/worker.py RWorker.run(isolate=True) first sends a non-recorded RESET_R: "
         "objects not in .sx_keep removed, graphics devices closed; the body then runs at top level as in beta.3, so "
         "the pinned ATA capture probe still reads the request's state after it); sx_jn initialised in every script; jn_ownership_problem() fails a foreign "
         "JN payload closed; stale_jn_disclosure() discloses contaminated stored records at read time (records "
         "immutable). worker.R unchanged (pinned).", T_MAN01, FPV,
         "Optional-output inventory and R-session isolation audit in WS_ISO_NOTES.md. Eligible JN checked against an "
         "independent NumPy / SciPy oracle (rel 1e-9); fresh Rscript script = session payload.",
         red=SCR.format("iso2") + "red\\red_beta3_raw.txt (9 failed / 3 passed: positive controls cancel, "
         "self-isolated viz structure check, probe-readable-after-request); " + KIT_RED,
         green="tests/test_f140_iso.py 11 passed, tests/test_f140_iso_gui.py 1 passed; " + KIT_GREEN,
         kit=K_MAN01, notes=N.format("ISO"), impact="P2 (directive, kept)"),
    drow("B3-MAN-02", "P2", "Additive natural spline reported as an interaction: b1_d10 y ~ g + splines::ns(x, df=2) "
         "(stored result 66ab5d97fbba) said the model contains interactions and main effects are conditional; "
         "basis coefficients read as one-unit effects.",
         "analysis/interpret.py substring ':' test replaced by the model's own term structure "
         "(analysis/model_terms.py: R terms() of the stored fit, fitted term labels, else an R-aware splitter); basis "
         "/ transformed-column coefficients are stated as not per-unit effects. Numbers unchanged (bit-identical "
         "tables, basis and plot data under beta.3 and v1.4.0 for 8 analyses).", T_MAN02, FPV,
         "All families sharing brief() / linear_summary() checked; same-class fixes F140-CLS-01 / -02.",
         red=SCR.format("interp") + "(red_pure_beta3.out 9 failed / 2 passed = immutability control and fixture "
         "doc guard; red_r_beta3.out 7 failed / 0 passed); " + KIT_RED,
         green="tests/test_f140_interp.py 19 passed; " + KIT_GREEN, kit=K_MAN02, notes=N.format("INTERP"),
         impact="P2 (directive, kept)"),
    drow("B3-MAN-03", "P2", "Large-data prediction refusal reason not visible: b1_big (20,001 rows) spline lm in the "
         "Studio - no editable grid (correct) but PRED-NO-ROWS and its reason were written into the hidden grid box.",
         "gui/pages/studio.py: result-level label pred_note ('Prediction grid availability') shows "
         "'Editable prediction grid not available for this result: <reason> [<ID>]' whenever assess() refuses, also "
         "without any panel; cleared on selection / project change; request-time refusals bring the Preview tab "
         "forward (_refusal). Limits unchanged (20,000 analysed rows, 200,000 row predictions); no refit (worker "
         "ledger: 0 requests, 0 builds).", T_MAN03, FPV,
         "Sibling refusal IDs audited (WS_STUDIO_NOTES.md); the same class on other pages is F140-AUD-T01.",
         red=SCR.format("studio") + "red\\red_raw.txt (5/5 failed); " + KIT_RED,
         green=SCR.format("studio") + "green_raw.txt (5 passed); " + KIT_GREEN, kit=K_MAN03, notes=N.format("STUDIO"),
         impact="P2 (directive, kept)"),
    drow("B3-MAN-04", "P2", "Validation replay failed 'bootstrap draws: coefficient' (b1_replay 16,000 rows, Gaussian "
         "main|x1, B=1; direct Rscript and source(): 133 PASS / 5 N/A / 1 FAIL): bootstrap_results.csv held the "
         "display label x1, the replay the canonical v002.",
         "Root cause: gui/widgets/validation_panel.py _done rewrote the stored record's draw / stability coefficient "
         "with a display string (since v1.3.6); the kit and tests bypassed the panel. Now: canonical design name and "
         "a separate coefficient_label from an exact design parse and the recorded alias map (record schema 4, "
         "evidence schema 3); identity check in assemble() / export() (draws without a fit accepted); replay compares "
         "canonical identities and labels; _done stores the record as returned; historical (schema 1/2) exports "
         "restored version-aware from the record itself (legacy_coefficient_identity), never rewritten; ambiguous / "
         "altered mappings refused.", T_MAN04, FPV,
         "Exact owner bundle kept as preserved red evidence (tests/fixtures/f140_val/). Independent least-squares refit "
         "(rel 1e-8). 16k B=1 and B=5 through the real panel: 143 checks, 0 FAIL, both methods. 100k-row test passed "
         "(E:\\sx_v140f_work\\logs\\pin1_100k.txt, 570d0fe).",
         red=SCR.format("val") + "red_beta3_test_f140_val.txt (23 failed / 2 passed = the preserved-red bundle tests); "
         + SCR.format("val") + "red_b3_regenerated_export.txt; " + KIT_RED,
         green="tests/test_f140_val.py 25 passed; kit B1 21/21; " + KIT_GREEN, kit=K_MAN04, notes=N.format("VAL"),
         impact="P2 (directive, kept)"),
    # ---- directive section 3 observations
    drow("F140-OBS-01", "P3", "Natural-spline and ordinal standardized prediction reported extrapolation on the "
         "default grid whose shown ends equal the observed min / max (-3.0948 to 2.7104).",
         "Two causes: a + (b - a) * i / (n - 1) ends at 2.710400000000001; grid ends read back from 6-decimal spin "
         "boxes. grid_spec now uses the exact observed ends while the spin boxes show the defaults and sets the last "
         "value to the requested end exactly; an edited end is used as typed (never clamped); thresholds unchanged.",
         T_GRID, FPV, "Presentation defect (false warning, correct numbers) per WS_STUDIO_NOTES.md.",
         red=SCR.format("studio") + "red\\red_raw.txt; " + KIT_RED, green="tests/test_f140_studio.py::test_b3_s3_* "
         "2 passed; " + KIT_GREEN, kit=K_GRID, notes=N.format("STUDIO")),
    drow("F140-OBS-02", "P4", "Multinomial ill-scaled fixture: RRR ~3.57e45 shown as a 46-digit fixed-decimal number "
         "in the interpretation prose (table: scientific).",
         "brief() uses the existing table formatter fmt_number ('3.570e+45'); siblings teaching._n and the "
         "teaching_finder OR text. Stored values unchanged; no new precision feature.", T_RRR, FPV,
         "Existing formatter contract (gui.result_view.fmt_cell rules); not a v1.5 precision change.",
         red=SCR.format("interp") + "red_r_beta3.out; " + KIT_RED, green="tests/test_f140_interp.py; "
         + KIT_GREEN, kit=["F1.man02.ill_scaled_rrr"], notes=N.format("INTERP")),
    drow("F140-OBS-03", "P4", "Chi-square: the result's interpretation text lacked the manual-required Results line "
         "naming the largest absolute adjusted residual (the report's Results section had it).",
         "brief() adds the line from the stored residual table (reporting.adjusted_residual_lines).", T_C23, FPV,
         "Real-page red / green.", red=SCR.format("interp") + "red_r_beta3.out; " + KIT_RED,
         green="tests/test_f140_interp.py; " + KIT_GREEN, kit=["F1.man02.c23_results_line"], notes=N.format("INTERP")),
    drow("F140-OBS-04", "P3", "Chi-square prose called Cramer's V a 'small association' while the governing contract "
         "(Milestone A rev1, A-06: no universal small / medium / large labels) and the effect boilerplate say none.",
         "brief(): 'Cramer's V = <v> (no universal small / medium / large label; judge its size in context)'.", T_C23,
         FPV, "Wording made consistent with the approved contract; not a statistical change.",
         red=KIT_RED, green="tests/test_f140_interp.py; " + KIT_GREEN, kit=["F1.man02.c23_results_line"],
         notes=N.format("INTERP")),
    drow("F140-OBS-05", "P4 (docs)", "Beta.3 manual described the C23 fixture as 120 rows; its count matrix totals 95.",
         "Final manual states 95 / 95 / 200 / 40 / 15 (12 complete); the beta.3 manual stays unchanged as history; "
         "the data are unchanged.", T_C23ROWS, FPV, "Fixture description corrected, not the dataset.",
         green="tests/test_f140_kit.py; tests/test_f140_interp.py", notes=N.format("KIT")),
    drow("F140-OBS-06", "P3", "Validation coefficient labels sometimes showed internal aliases (v0031 / v0041).",
         "Same root as B3-MAN-04 (greedy ^(v\\d{3,})(.*)$ match and ':' split in coef_display / sx_coef_display, panel "
         "prefix rewrite): labels now come from the exact design parse; both greedy functions removed; tables show "
         "labels for schema-4 records.", T_LABELS, FPV, "Stable keys stay distinct from display labels; historical "
         "records shown as recorded (F140-OD-02).", red=SCR.format("val") + "red_beta3_test_f140_val.txt; " + KIT_RED,
         green="tests/test_f140_val.py; " + KIT_GREEN, kit=["F1.man04.labels_alias_free"], notes=N.format("VAL")),
    drow("F140-OBS-07", "P4 (observation)", "Teaching graph has no right-click Copy graph (Save graph exists).",
         "No change: usability observation only, no new feature in a corrective release (directive section 3).", "",
         NOCHG, "Recorded; not a defect of an approved contract.", status=CLOSED),
    # ---- same-class corrections found by the workstreams
    drow("F140-CLS-01", "P3", "Teaching 'Interaction coefficient(s)' table was EMPTY when a factor level contains ':' "
         "(coefficients picked by a name regex).", "Coefficients selected by attr(model.matrix, 'assign') of the focal "
         "term; values equal native lm (rel 1e-10).",
         [TN + "::test_b3_man_02_teaching_interaction_coefficients_with_colon_level_labels"], FPV,
         "Same class as B3-MAN-02 (':' substring heuristics).", red=SCR.format("interp") + "red_r_beta3.out "
         "(0 rows, expected 2)", green="tests/test_f140_interp.py", notes=N.format("INTERP"), origin="workstream INTERP"),
    drow("F140-CLS-02", "P4", "RM ANOVA effect labels and mixed effective_terms split on ':' (a within-factor display "
         "name containing ':' lost; splines::ns split at '::').", "model_terms.effect_parts / split_interaction; "
         "identical for names without ':'.",
         [TN + "::test_b3_man_02_class_anova_effect_with_colon_in_factor_name",
          TN + "::test_b3_man_02_class_mixed_fitted_terms_keep_namespace_calls_whole"], FPV,
         "Latent for current fits; unit red / green.", red=SCR.format("interp") + "red_mixed_terms_beta3.out",
         green="tests/test_f140_interp.py", notes=N.format("INTERP"), origin="workstream INTERP"),
    drow("F140-CLS-03", "P3", "Studio request-time refusals (PRED-BUDGET, export / copy / save refusals) were written "
         "to the Preview tab's status line while another tab was selected (not visible).",
         "studio.py _refusal(): sets the status and selects the Preview tab.",
         [TS + "::test_b3_man_03_boundary_20000_rows_is_eligible_within_the_row_prediction_budget"], FPV,
         "Same hidden-reason class as B3-MAN-03; side effect recorded as F140-AUD-P4-6.",
         red=SCR.format("studio") + "red\\red_raw.txt", green=SCR.format("studio") + "green_raw.txt",
         kit=["F1.man03.boundary_20000"], notes=N.format("STUDIO"), origin="workstream STUDIO"),
    drow("F140-CLS-04", "P4", "R state leaks of the same class as B3-MAN-01 outside Teaching: the exported validation "
         "replay script relied on exists() (a dirty session reached by source() could leak sx_rec_budget / sx_PR / "
         "sx_ES); graphics devices stayed open after a failed request.", "Replay script initialises those objects to "
         "NULL and tests !is.null(); the request-start reset closes open graphics devices.",
         [TV + "::test_b3_man_04_source_into_a_dirty_session_cannot_leak",
          TI + "::test_b3_man_01_r_error_mid_request_leaves_no_state"], FPV,
         "Leak-class inventory in WS_ISO_NOTES.md; time-boxed audit class 1.", green="tests/test_f140_val.py; "
         "tests/test_f140_iso.py", notes=N.format("VAL"), origin="workstreams ISO / VAL; " + TBAUDIT),
]

# ---- internal audit of 570d0fe (fixed: tests/test_f140_audit.py, red on 570d0fe) and open residuals ------------------
AUD_RED = "E:\\sx_v140f_work\\logs\\aud_red_570d0fe.txt (4 failed on 570d0fe)"
AUDIT_ROWS = [
    drow("F140-AUD-P3-1", "P3", "A result whose kind has a stored basis but no Studio route (e.g. ordinal_reg) opened "
         "in the Studio was refused without its prediction capability ID.", "studio.py open_result states the "
         "assess() reason with its [capability ID].", [TA + "::test_aud_p3_1_unlisted_basis_kind_states_capability"],
         FPV, "Fixed after the audit (merge f3630c0).", origin=AUDIT, red=AUD_RED, green="tests/test_f140_audit.py "
         "4 passed"),
    drow("F140-AUD-P4-1", "P4", "Validation request did not initialise sx_fit_rows (a '<<-' could reach the global "
         "environment).", "sx_fit_rows <- NULL in the request (analysis/validation.py).",
         [TA + "::test_aud_p4_1_fit_rows_initialized_in_the_request"], FPV, "Fixed after the audit.", origin=AUDIT,
         red=AUD_RED, green="tests/test_f140_audit.py"),
    drow("F140-AUD-P4-2", "P4", "Mixed run passed an empty fitted-term list to brief() instead of falling back to the "
         "stored structure.", "mixed.run: terms=fixed or None.", [TA + "::test_aud_p4_2_empty_fitted_terms_fall_back"],
         FPV, "Fixed after the audit.", origin=AUDIT, red=AUD_RED, green="tests/test_f140_audit.py"),
    drow("F140-AUD-P4-5", "P4", "A damaged historical validation record made the version-aware export crash instead of "
         "a controlled refusal.", "legacy_coefficient_identity raises EvidenceError (nothing written).",
         [TA + "::test_aud_p4_5_damaged_historical_record_is_refused_not_crashed"], FPV, "Fixed after the audit.",
         origin=AUDIT, red=AUD_RED, green="tests/test_f140_audit.py"),
    drow("F140-AUD-P4-3", "P4", "A variable whose display name looks like a call (e.g. a column literally named "
         "'log(x)') can be read as a basis / transformed-column row by the interpretation's term reading (no number "
         "changes; wording only).", "Not changed in this candidate.", "", OWNER_P4, "Residual P4 accepted: owner approved all five documented P4 residuals on 2026-12-11 (release notes section 10).", status=DECIDED, origin=AUDIT),
    drow("F140-AUD-P4-4", "P4", "Committed test fixture .sxp files (tests/fixtures/f140_iso/, f140_val/) contain local "
         "E:\\ work paths of the machine that made them (no user name, computer name or profile path).",
         "Not changed (fixture bytes are pinned by their tests and provenance).", "", OWNER_P4, "Residual P4 "
         "(privacy-adjacent, no identity) accepted: owner approved all five documented P4 residuals on 2026-12-11 "
         "(release notes section 10).", status=DECIDED,
         origin=AUDIT),
    drow("F140-AUD-P4-6", "P4", "A Studio refusal selects the Preview tab, so the user's chosen tab (R code / Plot data "
         "/ Teaching / Audit) changes when a refusal is shown.", "Not changed (consequence of F140-CLS-03, which makes "
         "the refusal visible).", "", OWNER_P4, "Residual P4 accepted: owner approved all five documented P4 residuals on 2026-12-11 (release notes section 10).",
         status=DECIDED, origin=AUDIT),
    drow("F140-AUD-T01", "P3 (owner-approved residual)", "Refusal reasons shown only as disabled-control tooltips "
         "(same class as B3-MAN-03) on other pages: eda CodeDialog bundle button, mixed approach / plots, survey and "
         "validation Studio buttons (stale tooltip after a switch), screening send, validation_panel refused targets "
         "(stale after set_run(None)), discovery structures / workflow B; Studio Export / Save on a snapshot problem; "
         "minor: main-window menu tooltip, R start failure in the r_label tooltip.", "Not changed in v1.4.0 (each "
         "page needs its own red / green); planned for v1.5.", "", OWNER_P3, "Residual P3 accepted: owner approved on "
         "2026-12-11 (accept residual P3; improve tooltip-only refusal explanations in v1.5).",
         status=DECIDED, origin=TBAUDIT + "; workstream STUDIO GUI-wide audit", notes=N.format("STUDIO")),
    drow("F140-AUD-TB-01", "P4", "Time-boxed audit leads checked: builders.py Gaussian-vs-ordinal 'per unit' note, "
         "viz/predict.py _canon split, covstruct.py exists('sx_budget_take'), exporters.py exists('sx_fit') in "
         "exported self-checks, discovery engine structure labels.", "No change: the note cannot receive a basis term "
         "(frozen table note); _canon splits identically on both sides (identity, no prose); the budget hook resolves "
         "only within its own request (state reset at request start); exported checks run in a fresh process.", "", NOCHG, "See WS_INTERP_NOTES.md "
         "and WS_ISO_NOTES.md.", status=CLOSED, origin=TBAUDIT),
    # ---- owner decisions (2026-12-11): OD-01 accepted residual P3, OD-02 implemented
    drow("F140-OD-01", "P3 (owner-approved residual)", "Typed records: the generic coef.ols estimand text ('per unit / "
         "vs the reference level') is applied to every lm coefficient row, including spline / poly basis columns.",
         "Not changed in v1.4.0: correcting it is a typed-layout change (schema bump of an inherited record); planned "
         "for v1.5.", "", OWNER_P3, "Residual P3 accepted: owner approved on 2026-12-11 (accept residual P3; correct "
         "the spline typed-record wording in v1.5).", status=DECIDED,
         origin="workstream INTERP", notes=N.format("INTERP")),
    drow("F140-OD-02", "P4", "Stored beta.3-and-earlier records are shown as recorded: an additive-model "
         "interpretation with the false interaction sentence and per-unit wording on spline / polynomial basis rows "
         "(B3-MAN-02, e.g. 66ab5d97fbba), and validation alias labels (v00xx) of historical runs (F140-OBS-06).",
         "Owner decision 2026-12-11: implement a display-time correction notice and an alias legend, preserving the "
         "stored records. analysis/interpret.py historical_interpretation_notice() flags a stored interpretation "
         "that its own term structure contradicts (interaction sentence without an interaction term; per-unit "
         "wording without the basis exception); stored_interpretation_notes() (with the B3-MAN-01 JN disclosure) is "
         "shown next to the interpretation on screen / PDF, Excel and Word. discovery/validate.py "
         "historical_label_notes(): for a record of schema < 4 whose tables show aliases, a notice with a legend "
         "from the alias map recorded in the validation's own script (v0033 = g, level 3; a token matched by no or "
         "several aliases is listed as not resolvable); shown by the Validation panel and in the export README. "
         "Records are never modified; text written by the corrected code is never flagged.", T_OD02, FPV,
         "Genuine beta.3 projects (tests/fixtures/f140_od02, f140_val) as fixtures; the same analyses run by this "
         "version on the embedded data give consistent text and equal coefficient tables.",
         origin="workstreams INTERP / VAL; owner decision 2026-12-11", red=SCR.format("od02")
         + "red\\red_fe5f5a8_test_f140_od02.txt (6 failed on fe5f5a8)", green="tests/test_f140_od02.py (6 passed)"),
    # ---- independent audit of 5c08d39 (phase 1): corrected in the rebuilt candidate
    drow("FAUD-01", "P3", "F140-OD-02 notice flagged CORRECT current lm interpretations when a predictor's display name "
         "looks like a call (height(cm), log(income)): basis rows were taken from the displayed labels whatever the "
         "model's term structure said, and the notice claimed beta.3 wrote the text.", "interpret.py: basis rows only "
         "when the stored term structure has a transformed term, exactly as the writer (linear_summary).",
         [T_FAUD + "::test_faud_01_call_shaped_display_name_with_stored_structure_is_not_flagged",
          T_FAUD + "::test_faud_01_current_lm_with_call_shaped_name_gets_no_notice"], FPV,
         "Found by the independent audit before release; red on 5c08d39.", origin=FAUD,
         red=SCR.format("od02") + "red\\red_5c08d39_test_f140_faud.txt", green=T_FAUD),
    drow("FAUD-02", "P3", "Alias legend could state a wrong mapping (a recorded variable NAME of alias form, DHS-style "
         "v012) or a cut-off level (a level with ':' or a space).", "validate.py: the legend names variables only "
         "(a continued alias = that variable followed by one of its levels; the level is not restated); alias-shaped "
         "variable names: the recorded map is listed and nothing is resolved.",
         [T_FAUD + "::test_faud_02_legend_names_variables_only_and_never_restates_a_level",
          T_FAUD + "::test_faud_02_alias_shaped_variable_names_are_not_resolved",
          T_FAUD + "::test_faud_02_level_with_colon_is_not_cut_into_a_wrong_level"], FPV,
         "Found by the independent audit before release; red on 5c08d39.", origin=FAUD,
         red=SCR.format("od02") + "red\\red_5c08d39_test_f140_faud.txt", green=T_FAUD),
    drow("FAUD-03", "P4", "The OD-02 notice raised on a damaged coefficient table (empty row, None name), so the result "
         "view and exports failed where fe5f5a8 rendered them.", "Display-only helper is fail-safe: a damaged record "
         "gets no notice. (A None ROW also breaks the inherited table renderer, as in fe5f5a8; unchanged.)",
         [T_FAUD + "::test_faud_03_damaged_coefficient_table_never_breaks_the_display"], FPV,
         "Found by the independent audit; red on 5c08d39.", origin=FAUD, green=T_FAUD),
    drow("FAUD-04", "P4", "A damaged validation record whose reproduce script is not a string crashed the Validation "
         "panel note and the export README.", "historical_label_notes is fail-safe (no map / no note, never an "
         "error).", [T_FAUD + "::test_faud_04_damaged_reproduce_script_never_breaks_the_panel_note"], FPV,
         "Found by the independent audit; red on 5c08d39.", origin=FAUD, green=T_FAUD),
    drow("FAUD-08", "P3", "README.md shipped inside the portable (published byte for byte) said 'private stable "
         "candidate ... not published ... 1.3.6 remains the latest' and quoted fe5f5a8 evidence.", "README is "
         "state-neutral (no private / unpublished claim, no publication claim); status only in the release notes; "
         "tests/test_f140_docs.py checks it and binds the notes to FINAL_COMMIT and final_evidence/SHA256SUMS.txt.",
         ["tests/test_f140_docs.py::test_f140_docs_readme_and_notes_state_the_private_candidate_honestly"], FPV,
         "Found by the independent audit; corrected before the rebuild.", origin=FAUD),
    drow("FAUD-11", "P4", "The build regenerates r/packages.lock.json (bundled R packages incl. flexplot) and copies it "
         "into the checkout, which then differs from the committed lock (last changed in 1.1.0).", "The build writes "
         "the regenerated lock only into the bundle (rlib/packages.lock.json); the repository lock stays the "
         "historical baseline that the ATA controller pins. (The first correction committed the regenerated lock "
         "and broke that pin: F140-QUAL-02.)", "",
         FPV, "Pre-existing; found by the independent audit.", origin=FAUD),
    drow("FAUD-12", "P4", "Studio lost wake-up: a renderer-versions reply that arrives after a project / data change is "
         "(correctly) not drawn, but the status line kept saying 'Checking the bundled R renderers...'. Investigated "
         "as a possible cause of the unexplained kit timeout F140-QUAL-01 (not proven).", "studio.py clears that "
         "status for a dropped reply; kit case A7 records the Studio state if its redraw wait times out.",
         ["tests/test_b3_iso.py::test_s13_studio_versions_completion_after_switch_draws_nothing"], FPV,
         "Found by the independent audit.", origin=FAUD),
    drow("F140-QUAL-02", "P3", "Q1 of 3c463cc (suite groups 7 and 8): the ATA adapter pure suites failed "
         "test_runtime_rule_unchanged because the FAUD-11 correction had committed the regenerated "
         "r/packages.lock.json (4b53fdac...) over the historical baseline lock the ATA controller pins "
         "(BASELINE_LOCK_PIN 812edbf6...). Bundled R library and runtime inventory (622b2490) unchanged.",
         "Baseline lock restored byte for byte; packaging/build.py no longer copies the regenerated lock into the "
         "checkout (FAUD-11 corrected properly). Candidate rebuilt and Q1 repeated.",
         ["tests/test_b2_ata.py::test_beta1_ata_01_adapter_pure_suite",
          "tests/test_pb_acceptance.py::test_ata_080_pure_suite"], FPV,
         "Introduced by the FAUD-11 correction in 3c463cc; found by Q1.",
         red="Q1 of 3c463cc: SX_F140_Q1_20261211_054312_fc5da8c7.zip suite_g7, suite_g8 (kept privately)", origin="v1.4.0 final qualification (Q1 of 3c463cc)"),
    drow("F140-QUAL-03", "P3", "Q1 of 3c463cc (suite groups 3 and 7): the beta.3 record derived its README state "
         "as PENDING because the state-neutral README (FAUD-08) no longer carried the successor marker the beta.3 "
         "generator recognised ('Current version: 1.4.0, private stable candidate').",
         "docs/v1.4.0-beta.3/make_registers.py SUCCESSOR_README names the state-neutral line "
         "'**Current version: 1.4.0**'; README unchanged. Candidate rebuilt and Q1 repeated.",
         ["tests/test_b3_docs.py::test_b3_docs_registers_are_reproducible",
          "tests/test_b3_docs.py::test_b3_docs_gate_row_is_derived_from_the_registers",
          "tests/test_f140_docs.py::test_f140_docs_beta3_record_reads_the_successor_readme_as_done"], FPV,
         "Introduced by the FAUD-08 README change in 3c463cc; found by Q1.",
         red="Q1 of 3c463cc: SX_F140_Q1_20261211_054312_fc5da8c7.zip suite_g3, suite_g7 (kept privately)", origin="v1.4.0 final qualification (Q1 of 3c463cc)"),
    drow("F140-QUAL-01", "P3 (owner-approved residual)", "First full frozen kit run of 5c08d39: "
         "A7.studio.reopen and A7.d8.metadata_prompt FAILED (TimeoutError: the saved plot was not redrawn after reopen "
         "within 300 s; the step normally takes about 3 s). Once in about 75 A7 executions (12 A7-only runs and 2 full "
         "kits on 5c08d39; on 3c463cc a full kit and a 20/20 loaded loop; on fa919a9 a full kit, Q1, Q2 and 10/10 "
         "consecutive A7 runs). The application stayed responsive and every later step of the same run passed.",
         "Not reproduced; root cause not established (the original run predates the state diagnostic). Most likely "
         "mechanism: a Studio draw requested while the renderer-version check is in flight is dropped when a project "
         "/ data change arrives meanwhile (by design such a request is stale; FAUD-12 only cleared the status line); "
         "alternative: an R worker start that did not complete. Worst case: a requested redraw does not appear and the "
         "user requests it again; never a wrong number, never data loss. Timeout threshold unchanged; original evidence "
         "kept. Investigate / fix in v1.5.", "", OWNER_P3, "Residual P3 accepted: owner approved on 2026-12-11 "
         "(accept residual P3; fix and investigate in v1.5) after the investigation, the 10 consecutive A7 repeats "
         "with clean-up and recovery checks and the residual-risk assessment (release notes section 10).",
         status=DECIDED, origin="v1.4.0 final qualification (developer frozen kit run of 5c08d39)",
         red="E:\\sx_v140f_work\\logs\\kit_frozen3.txt; StatExplore_v1.4.0_Acceptance_Results_20261211_014357_371.zip",
         green="fa919a9: 10/10 consecutive A7-only frozen runs (E:\\sx_v140f_work\\qual01\\loop), 0 leftover "
               "processes, 0 temp entries; full kit 345/345; Q1 / Q2 frozen_acceptance PASS"),
    drow("F140-QUAL-04", "P4 (owner-approved residual; acceptance-kit harness, not the application)", "Frozen kit run "
         "on the real Windows display (QT_QPA_PLATFORM=windows; the kit is designed for offscreen Qt): the process "
         "ended with 0xC0000005 in COMDLG32.dll at the steps where the kit's in-process script accepts a modal "
         "QFileDialog by code (cases_b2 _accept_folder / cases_b3 _accept_dir), 3 of 3 runs. On a real display Qt "
         "uses the native Windows dialog, which cannot be accepted from inside its own modal loop; offscreen Qt uses "
         "its own widget dialog. 320 of 345 checks completed on the real display (every case except B2 aud03 onward "
         "and 2 B3 bundle-dialog checks); F1 15/15.",
         "No application change: the application never manipulates its file dialogs by code. The native dialogs used "
         "as a person does (keyboard / mouse through Windows UI Automation): Import dataset (open), Save project, "
         "Open project and the Reports folder picker (cancelled with Escape, then a folder chosen: 3 files exported) "
         "all worked and the application closed with exit 0, nothing left running. Kit harness fix (force Qt's own "
         "dialog or drive the native one from outside the process) in v1.5.", "", OWNER_P4,
         "Residual P4 accepted: owner approved on 2026-12-11 (accept, publish; log the harness limitation as a P4 "
         "kit item for v1.5).", status=DECIDED,
         origin="v1.4.0 final qualification (real-display run of the frozen kit, owner decision 2026-12-11)",
         red="E:\\sx_v140f_work\\realdisp\\kit_real*.txt; Windows Application log event 1000 (COMDLG32.dll, "
             "c0000005) 16:13:51, 16:15:12, 16:16:25",
         green="E:\\sx_v140f_work\\realdisp\\uia\\uia_log.txt (native dialogs used as a person does; exit 0); "
               "offscreen kit 345/345 in five runs of fa919a9"),
]


def build_defects(ev) -> tuple[list[dict], list[str], int]:
    rows = read(B3DIR / "defect_register_v1.4.0-beta.3.csv")
    fields = list(rows[0].keys()) + F140_FIELDS
    n_old = len(rows)
    for r in rows:
        note = CARRIED_NOTES.get(r["id"])
        r.update(f140_category=r["beta3_category"], f140_rationale=("Carried from beta.3 unchanged. " + note) if note
                 else "Carried from beta.3 unchanged.", f140_red_evidence="", f140_green_evidence="",
                 f140_final_suite_outcomes="", f140_kit_checks="")
        if r["id"] in CARRIED_DECIDED:          # FAUD-09: decided by the owner in this cycle (status changes only so)
            r.update(status=DECIDED, f140_category=OWNER_P4)
        if r["id"] == "AUD23-05" and AUD23_05_STATUS != OPEN:   # owner decision 2026-12-11 (A4_OUTCOME)
            r.update(status=AUD23_05_STATUS)
    have = {r["id"] for r in rows}
    for t in NEW_DEFECTS + AUDIT_ROWS:
        assert t["id"] not in have, t["id"]
        have.add(t["id"])
        d = {k: "" for k in fields}
        d.update({k: v for k, v in t.items() if k in fields})
        d["f140_rationale"] = "New in v1.4.0. " + t["f140_rationale"]
        d["f140_final_suite_outcomes"] = ev.describe(split(t["regression_tests"]))
        d["f140_kit_checks"] = ev.kit_status(t["_kit"])
        rows.append(d)
    return rows, fields, n_old


# ---- capability register -------------------------------------------------------------------------------------------------
CAP_NOTE = {
    "C-08": "v1.4.0: validation record schema 4 / evidence schema 3 (canonical coefficient identity with separate "
            "labels, B3-MAN-04); historical records unchanged and exported version-aware.",
    "D-10": "v1.4.0: a refused prediction grid states its capability ID and reason at result level (B3-MAN-03); the "
            "default grid spans exactly the observed range (F140-OBS-01). Limits unchanged (45A-02).",
    "TYPED-SCHEMA-0.11": "v1.4.0: unchanged (no typed layout change); the coef.ols 'per unit' text on basis rows is "
                         "owner decision F140-OD-01.",
    "ATA-0.9.0": "v1.4.0: adapter unchanged; final configured qualification run: " + ATA_RESULT + ".",
    "KIT-B3": "v1.4.0: unchanged inside SX-ACC-1.4.0-1 (KIT-F140).",
    "ISO-CTX": "v1.4.0: complemented by R request isolation (R-REQUEST-ISOLATION, B3-MAN-01).",
}
CAP_NEW = [
    ("R-REQUEST-ISOLATION", "Each analysis / Teaching request starts from the data-load baseline (no optional "
     "output inherited from an earlier request; open devices closed; state readable after the request)", "IMPLEMENTED",
     "src/statexplore/rbridge/worker.py (RESET_R, RWorker.run isolate); src/statexplore/analysis/session.py; "
     "src/statexplore/analysis/teaching.py (jn_applicable, jn_ownership_problem, stale_jn_disclosure)", J(T_MAN01),
     "worker.R unchanged (pinned). Contaminated stored Teaching records disclosed at read time, never rewritten. Kit "
     + J(K_MAN01) + "."),
    ("INTERP-TERM-STRUCTURE", "Interpretation reads the model's term structure (interactions, basis / transformed "
     "columns) instead of label substrings", "IMPLEMENTED", "src/statexplore/analysis/model_terms.py; "
     "src/statexplore/analysis/interpret.py", J(T_MAN02), "Narrative only; numbers bit-identical. Kit "
     + J(K_MAN02) + "."),
    ("PRED-AVAILABILITY-NOTE", "Result-level 'Prediction grid availability' line with the capability ID and reason of "
     "a refused prediction grid", "IMPLEMENTED", "src/statexplore/gui/pages/studio.py (pred_note, _refusal, "
     "grid_spec exact ends)", J(T_MAN03 + T_GRID), "Shown even without any panel; cleared on selection / project "
     "change. Kit " + J(K_MAN03 + K_GRID) + "."),
    ("VAL-COEF-IDENTITY", "Validation record schema 4 / evidence schema 3: canonical coefficient identity with a "
     "separate display label and the recorded alias map", "IMPLEMENTED (versioned)",
     "src/statexplore/discovery/validate.py (sx_val_coef, coefficient_identity_problems, coefficient_layout_problems, "
     "display_coefficients); src/statexplore/gui/widgets/validation_panel.py", J(T_MAN04), "Replay compares "
     "canonical identities and labels; ambiguous or altered mappings refused. Kit " + J(K_MAN04) + "."),
    ("VAL-LEGACY-IDENTITY", "Version-aware export of historical (evidence schema 1 / 2) validation records with the "
     "canonical identity restored from the record itself", "IMPLEMENTED (read-only, versioned)",
     "src/statexplore/discovery/validate.py (legacy_coefficient_identity, recorded_alias_map, beta3_relabel)",
     TV + "::test_b3_man_04_historical_beta3_record_exports_with_restored_identity_and_replays",
     "Stored record and its script never rewritten; any other difference refuses the export."),
    ("KIT-F140", "Acceptance kit SX-ACC-1.4.0-1 (b3-1 checks unchanged + case F1, 15 checks = 345)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_f1.py; src/statexplore/acceptance/contract.py", J(T_KIT),
     "Frozen portable run of the build: " + KIT_RESULT + ". Ships the historical beta.2 multinomial project for "
     "manual D03(2) (MANUAL_FIXTURES). See WS_KIT_NOTES.md."),
]


def build_capabilities() -> tuple[list[dict], list[str], int]:
    cap = read(B3DIR / "capability_register_v1.4.0-beta.3.csv")
    cf = list(cap[0].keys()) + ["f140_note"]
    n_old = len(cap)
    for r in cap:
        r["f140_note"] = CAP_NOTE.get(r["id"], "")
    have = {r["id"] for r in cap}
    assert set(CAP_NOTE) <= have, set(CAP_NOTE) - have
    for t in CAP_NEW:
        assert t[0] not in have, t[0]
        cap.append(dict(zip(cf, t + ("", "new in v1.4.0"))))
    return cap, cf, n_old


# ---- requirements traceability ---------------------------------------------------------------------------------------------
TRACE_F140 = ["f140_disposition", "f140_status_note", "f140_final_suite_outcomes"]
TRACE_NOTE = {
    "B3-REQ-E1": "v1.4.0: superseded by F140-REQ-P1 (matched A4 qualification of the final candidate).",
    "B3-REQ-E6": "v1.4.0: superseded by F140-REQ-Q1 (Q1 / Q2 on the final candidate) and F140-REQ-O1.",
    "B3-REQ-G1": "v1.4.0: the beta.3 gate stays as recorded (beta.3 HOLD); the final gate is F140-REQ-G1.",
    "45C-D06": "v1.4.0: see F140-REQ-P1.",
    "OD-B2-01": "v1.4.0: preserved (multinomial negative control of B3-MAN-04, kit F1.man04.multinomial_not_applicable).",
}
# directive section 4: (manual item, beta.3 disposition, final disposition, physical step of the final plan or None)
MANUAL_ITEMS = [
    ("0 identity", "PASS (beta.3 bytes)", "re-pin on the final candidate", "section 0"),
    ("4.1 portable offline", "numbers favorable; offline attestation outstanding", "physical with written attestation",
     "section 4.1"),
    ("4.2 TS1/4/6", "favorable; B code naming b1_teach_b.csv not supplied", "physical TS1", "section 4.2 TS1"),
    ("4.2 TS4", "coding favorable; MAN-01 failed", "physical TS4 retest (B3-MAN-01)", "section 4.2 TS4"),
    ("4.3 ISO1-4", "favorable owner confirmations", "not repeated (manual section 7; owner decision)", None),
    ("4.4 TI1-2", "favorable", "not repeated (manual section 7; owner decision)", None),
    ("4.5 VAL1-4", "favorable, partly owner-attested", "not repeated (manual section 7; owner decision)", None),
    ("4.6 D10(1)", "prediction favorable; MAN-02 failed; endpoint warning", "physical narrative + endpoint",
     "section 4.6 D10(1)"),
    ("4.6 D10(2)", "favorable", "not repeated (manual section 7; owner decision)", None),
    ("4.6 D10(3)", "no grid; MAN-03 disclosure failed", "physical visible refusal + screenshot", "section 4.6 D10(3)"),
    ("4.7 RP1", "MAN-04 failed both ways; .incomplete and timing not verified", "physical B=5, both methods",
     "section 4.7 RP1"),
    ("4.7 RP2", "210 PASS / 3 N/A / 0 FAIL at B=1", "physical B=5 with the console ending", "section 4.7 RP2"),
    ("4.9 C23", "tables favorable; Results line / screenshot missing; 95 rows", "physical Results line + screenshot",
     "section 4.9"),
    ("4.10 D03(1)", "favorable", "not repeated (manual section 7; owner decision)", None),
    ("4.10 D03(2)", "NOT MANUALLY VERIFIED", "physical with the shipped historical project", "section 4.10"),
    ("4.11 B3-ISO-01", "NOT MANUALLY VERIFIED (owner request)", "physical, both routes adverse + positive",
     "section 4.11"),
    ("optional 4.5 PARTIAL / 4.8 import prompts", "not attempted", "not part of the session (manual section 7)", None),
]
_FE = HERE / "final_evidence"
_SUMS = _FE / "SHA256SUMS.txt"


def _manual_rows() -> list[tuple]:
    out = []
    for i, (item, b3, final, step) in enumerate(MANUAL_ITEMS, 1):
        if step:
            st = OPEN if MANUAL_SESSION == PENDING else FIX
            gap = ("Physical step on the final candidate not done yet (MANUAL_SESSION PENDING)." if st == OPEN else
                   "Session outcome: " + MANUAL_SESSION)
        else:
            st = DECIDED if approved(MANUAL_SECTION7) else OPEN
            gap = ("Owner decision: " + MANUAL_SECTION7) if st == DECIDED else ("NOT MANUALLY VERIFIED on the final "
                                                                                 "candidate; owner decision needed "
                                                                                 "(manual section 7).")
        out.append((f"F140-REQ-V{i:02d}", DIR + " section 4", f"Manual {item}: beta.3 disposition: {b3}",
                    f"Final: {final}", "docs/v1.4.0/manual_acceptance_v1.4.0.md " + (step or "section 7"), "", "",
                    "manual_acceptance_v1.4.0.md sections 5 / 6 (automated substitutes, never a physical PASS)", st,
                    gap))
    return out


def trace_new(ev) -> list[tuple]:
    e1 = FIX if ev.complete and not ev.gate_problems() else OPEN
    sums = _SUMS.is_file()
    return [
        ("F140-REQ-M1", DIR + " section 2", "B3-MAN-01: no stale JN or other optional output across Teaching requests; "
         "eligible JN preserved; error / cancel controls; fresh script = session; history immutable", "Corrected (R "
         "request isolation)", "see B3-MAN-01, R-REQUEST-ISOLATION", J(T_MAN01[:1]), J(T_MAN01[1:]),
         "WS_ISO_NOTES.md; kit " + J(K_MAN01), FIX, ""),
        ("F140-REQ-M2", DIR + " section 2", "B3-MAN-02: term semantics instead of ':' substring; basis coefficients not "
         "per-unit effects; numbers unchanged", "Corrected", "see B3-MAN-02, F140-CLS-01 / -02, INTERP-TERM-STRUCTURE",
         J(T_MAN02), J(T_HIST[2:]), "WS_INTERP_NOTES.md; kit " + J(K_MAN02), FIX,
         "Typed coef.ols wording on basis rows: owner decision F140-OD-01."),
        ("F140-REQ-M3", DIR + " section 2", "B3-MAN-03: visible ID + reason of a refused prediction grid, also without a "
         "panel; boundary 20,000; no refit; stale clearing", "Corrected", "see B3-MAN-03, PRED-AVAILABILITY-NOTE",
         J(T_MAN03), "", "WS_STUDIO_NOTES.md; kit " + J(K_MAN03), FIX,
         "Same class on other pages: F140-AUD-T01 (owner decision)."),
        ("F140-REQ-M4", DIR + " section 2", "B3-MAN-04: canonical coefficient identity with separate labels; writer and "
         "replay consistent; history version-aware; multinomial NOT APPLICABLE preserved", "Corrected",
         "see B3-MAN-04, VAL-COEF-IDENTITY, VAL-LEGACY-IDENTITY", J(T_MAN04), J(T_HIST[1:2]),
         "WS_VAL_NOTES.md; kit " + J(K_MAN04), FIX, ""),
        ("F140-REQ-S3", DIR + " section 3", "Additional observations reviewed and classified (endpoint warning, RRR prose, "
         "C23 Results line, Cramer's V wording, fixture rows, alias labels, Copy graph)", "Reviewed; corrected where "
         "reproduced", "see F140-OBS-01..07", J(T_GRID + T_RRR + T_C23), J(T_C23ROWS + T_LABELS),
         "WS_STUDIO / WS_INTERP / WS_VAL notes", FIX, "Copy graph: observation only, no change (F140-OBS-07)."),
        ("F140-REQ-A1", DIR + " section 6", "Independent fresh-context internal audit; findings dispositioned; no "
         "undisclosed open P0-P2", "Audit of 570d0fe: no P0-P2; P3-1, P4-1, P4-2, P4-5 fixed; P4-3, P4-4, P4-6 open "
         "(owner acknowledgement); tooltip-only refusals F140-AUD-T01 owner decision", "see F140-AUD-*",
         "tests/test_f140_audit.py", "", AUDIT, FIX, "Open residuals listed for the owner (release notes section 10)."),
        ("F140-REQ-E1", DIR + " section 6.3", "Full internal qualification at the build commit: per-node JUnit + "
         "collect-only reconciliation, frozen kit, configured ATA run", "Import into docs/v1.4.0/evidence_inputs and "
         "final_evidence/ata (make_registers.py --import-*)", "docs/v1.4.0/make_registers.py", "", "",
         f"suite: {SUITE_COUNTS}; kit: {KIT_RESULT}; ATA: {ATA_RESULT}", e1,
         "" if e1 == FIX else "Final evidence not complete or not passing: " + "; ".join(ev.gate_problems())[:600]),
        ("F140-REQ-E2", DIR + " section 6.1", "Exact source commit, clean tree, artifact SHA256SUMS, source / portable / "
         "kit / ATA / evidence assets, runtime inventory, provenance", "Build commit " + FINAL_COMMIT + " (clean, "
         "candidate null, src_digest " + BUILD_SRC_DIGEST[:12] + "...; this repository's src digest "
         + ("equal" if SRC_DIGEST == BUILD_SRC_DIGEST else "DIFFERENT") + ")", "tools/sx_provenance.py", J(T_KIT), "",
         "docs/v1.4.0/final_evidence/SHA256SUMS.txt" if sums else "SHA256SUMS: integrator", FIX if sums else OPEN,
         "" if sums else "final_evidence/SHA256SUMS.txt not in the repository yet (release notes section 2 table)."),
        ("F140-REQ-P1", DIR + " section 5", "Matched A4 / cancellation qualification of the final candidate under the "
         "corrected protocol (no automatic exception)", "Outcome: " + A4_OUTCOME, "tools/sx_bench_frozen.py", "", "",
         "AUD23-05 status: " + AUD23_05_STATUS, OPEN if A4_OUTCOME == PENDING or AUD23_05_STATUS == OPEN else FIX,
         "Reviewer's corrected v0.9.3 run of beta.3 favorable; final-candidate run belongs to Q2."),
        ("F140-REQ-Q1", DIR + " section 8", "Independent Q1 and Q2 on the same exact bytes; G0-G6 and ATA-G0-G6 scored",
         "Q1: " + Q1_RESULT + "; Q2: " + Q2_RESULT, "", "", "", "independent reviewer",
         FIX if Q1_RESULT.startswith("GO") and Q2_RESULT.startswith("GO") else OPEN, "Pending by definition until the "
         "reviewer's verdicts exist."),
        ("F140-REQ-O1", DIR + " section 8.4", "Explicit owner publication authorization (separate from independent GO); "
         "publish exactly the qualified bytes, no rebuild", "Authorization: " + OWNER_AUTHORIZATION, "", "", "",
         "owner", DECIDED if approved(OWNER_AUTHORIZATION) else OPEN, ""),
        ("F140-REQ-D1", DIR + " section 7", "Binding scope decisions retained (45A-01..07, 42A-01..03, OD-B2-01, v1.8 "
         "deferrals, portable-only Windows x64, no v1.5 precision redesign)", "Preserved; no discretionary feature, "
         "tolerance or dependency change; worker.R unchanged", "", "", "", "manual_acceptance_v1.4.0.md section 8",
         "PRESERVED", "44C-44F and clean machine: DEFERRED - OWNER APPROVED (not PASS)."),
    ] + _manual_rows()


NOT_OPEN = (CLOSED, DECIDED, FIX, "PRESERVED", "NOT_IN_V1_4_SCOPE")
GATE_OK = ("COVERED", "NOT_IN_V1_4_SCOPE")
PARAM_OK = ("COVERED", DECIDED)
PARAM = {"G25": G25_DISPOSITION, "G27": G27_DISPOSITION}


def gate_state(defects, xw, evidence, reqs) -> tuple[bool, str]:
    """F140-REQ-G1, fail-closed over EVERY defect, EVERY crosswalk row and every v1.4.0 requirement row: a defect is
    open unless its status is exactly CLOSED / ACCEPTED_DECISION / CORRECTED_PENDING_VERIFICATION and blocks when P0-P3
    or without a P grade; a crosswalk row is a gap unless COVERED / NOT_IN_V1_4_SCOPE (G25 / G27: COVERED or
    ACCEPTED_DECISION); a v1.4.0 requirement row (F140-REQ-*) is open unless CLOSED / ACCEPTED_DECISION /
    CORRECTED_PENDING_VERIFICATION / PRESERVED; evidence = Evidence.gate_problems()."""
    opened = [r for r in defects if r["status"] not in (CLOSED, DECIDED, FIX)]
    open_p02 = sorted(r["id"] for r in opened if _sev(r["severity"]) in (0, 1, 2))
    open_p3 = sorted(r["id"] for r in opened if _sev(r["severity"]) == 3)
    open_unk = sorted(r["id"] for r in opened if _sev(r["severity"]) is None)
    rows = [r for v in xw.values() for r in v]
    gaps = sorted(f"{r['rev4_id']} ({r['f140_disposition']})" for r in rows if r["f140_disposition"] != PFE and (
        r["f140_disposition"] not in (PARAM_OK if r["rev4_id"] in PARAM else GATE_OK)))
    pfe = sum(1 for r in rows if r["f140_disposition"] == PFE)
    req = sorted(r[0] for r in reqs if r[8] not in NOT_OPEN)
    ok = not (open_p02 or open_p3 or open_unk or gaps or pfe or evidence or req)
    more = f" (+{len(gaps) - 10} more)" if len(gaps) > 10 else ""
    return ok, (f"open P0-P2: {len(open_p02)} {open_p02}; open (unapproved) P3: {len(open_p3)} {open_p3}; "
                f"open with an unrecognised severity: {len(open_unk)} {open_unk}; crosswalk rows not COVERED "
                f"(G25 / G27 included): {len(gaps)} {gaps[:10]}{more}; rows PENDING_FINAL_EVIDENCE: {pfe}; "
                f"requirement rows open (incl. Q1 / Q2, owner authorization, A4, manual session): {len(req)} {req}; "
                f"evidence problems: {len(evidence)} {[x[:300] for x in evidence]}")


def build_trace(ev, defects, xw) -> tuple[list[dict], list[str], int]:
    rows = read(B3DIR / "requirements_traceability_v1.4.0-beta.3.csv")
    fields = list(rows[0].keys()) + TRACE_F140
    n_old = len(rows)
    for r in rows:
        r.update(f140_disposition="carried from beta.3", f140_status_note=TRACE_NOTE.get(r["id"], ""),
                 f140_final_suite_outcomes="")
    have = {r["id"] for r in rows}
    assert set(TRACE_NOTE) <= have, set(TRACE_NOTE) - have
    reqs = trace_new(ev)
    ok, state = gate_state(defects, xw, ev.gate_problems(), reqs)
    gate = ("F140-REQ-G1", DIR + " sections 1 / 6 / 8", "Zero open P0-P2, no unapproved P3, no mandatory coverage gap; "
            "complete passing final evidence; independent Q1 / Q2 GO; owner publication authorization",
            "Derived from the registers by docs/v1.4.0/make_registers.py gate_state: " + state,
            "docs/v1.4.0/make_registers.py gate_state",
            "tests/test_f140_docs.py::test_f140_docs_gate_row_is_derived_from_the_registers", "",
            "defect_register_v1.4.0.csv; requirements_traceability_v1.4.0.csv; rev4/*.csv", CLOSED if ok else OPEN,
            "" if ok else "Gate not met: stable publication HOLD (see the derived counts).")
    for t in reqs + [gate]:
        assert t[0] not in have, t[0]
        d = {k: "" for k in fields}
        d.update(dict(zip(fields[:10], t)))
        d.update(f140_disposition="new in v1.4.0", f140_status_note="",
                 f140_final_suite_outcomes=ev.describe(split(d["positive_tests"]) + split(d["negative_tests"])))
        rows.append(d)
    return rows, fields, n_old


# ---- Rev4 crosswalks ---------------------------------------------------------------------------------------------------------
F140_COVER = {  # rev4 id -> (named v1.4.0 tests, kit check ids, reason)
    "B-05": (T_MAN01 + T_MAN02 + T_C23, K_MAN01 + K_MAN02 + ["F1.man02.c23_results_line"],
             "v1.4.0: Teaching / reporting narrative - no stale JN (B3-MAN-01), term-structure interpretation "
             "(B3-MAN-02), C23 Results line and Cramer's V wording."),
    "X05": (T_MAN01, K_MAN01, "v1.4.0: Teaching request isolation and JN ownership (B3-MAN-01)."),
    "C11": (T_MAN02, K_MAN02, "v1.4.0: additive spline / namespace terms interpreted from the model terms (B3-MAN-02)."),
    "C42": (T_RRR, ["F1.man02.ill_scaled_rrr"], "v1.4.0: extreme RRR in prose uses the table formatter (F140-OBS-02)."),
    "C23": (T_C23, ["F1.man02.c23_results_line"], "v1.4.0: Results line in the interpretation; Cramer's V wording per "
            "A-06 (F140-OBS-03 / -04)."),
    "D-10": (T_MAN03 + T_GRID, K_MAN03 + K_GRID, "v1.4.0: visible refusal ID / reason at result level (B3-MAN-03); "
             "default grid spans exactly the observed range (F140-OBS-01)."),
    "X12": (T_MAN03, K_MAN03, "v1.4.0: Studio prediction availability visible (B3-MAN-03)."),
    "C-08": (T_MAN04, K_MAN04 + ["F1.man04.labels_alias_free"], "v1.4.0: canonical coefficient identity with separate "
             "labels; replay green through the real panel (B3-MAN-04, F140-OBS-06)."),
    "ATA-W01": (T_LABELS, ["F1.man04.draw_identity"], "v1.4.0: exact coefficient identities distinct from display "
                "labels (B3-MAN-04)."),
    "ATA-W02": (T_MAN04, ["F1.man04.panel_replay_16k", "F1.man04.draw_identity"], "v1.4.0: bootstrap draw "
                "coefficient identity equals the draw's last coefficient record (B3-MAN-04)."),
    "NC05": ([TV + "::test_b3_man_04_tampered_or_missing_evidence_fails_named_checks"],
             ["F1.man04.tamper_draw_coefficient"], "v1.4.0: a draw coefficient replaced by its label fails a named "
             "check."),
    "NC17": (T_MAN01, ["F1.man01.jn_owner", "F1.man01.env_clean"], "v1.4.0: no output of a previous R request reaches "
             "a later one (B3-MAN-01)."),
    "NC21": (T_MAN03 + T_LABELS, ["F1.man03.no_rows_visible", "F1.man04.labels_alias_free"], "v1.4.0: displayed "
             "refusal reasons and labels wired correctly (B3-MAN-03, F140-OBS-06)."),
    "X14": (T_HIST, [], "v1.4.0: historical records immutable; contaminated Teaching records disclosed; historical "
            "validation exports version-aware."),
}
XW_F140 = ["f140_disposition", "f140_new_tests", "f140_kit_checks", "f140_final_suite_outcomes",
           "f140_carried_tests_at_final", "f140_verification", "f140_reason", "f140_missing"]
XW_FILES = ["rev4_capability_crosswalk.csv", "rev4_acceptance_groups_crosswalk.csv",
            "rev4_decision_execution_crosswalk.csv", "rev4_inherited_gaps_crosswalk.csv", "nc_ata_w_crosswalk.csv"]
B3_KIT_ID = re.compile(r"([A-Za-z0-9_.\-]+) \[")


def build_crosswalks(ev, outdir: pathlib.Path) -> dict[str, list[dict]]:
    out = {}
    for name in XW_FILES:
        rows = read(B3DIR / "rev4" / name)
        fields = list(rows[0].keys()) + XW_F140
        for r in rows:
            rid, b3d = r["rev4_id"], r["b3_disposition"]
            old = [p for p in split(r["exact_tests"]) + split(r["b2_new_tests"]) + split(r["b3_new_tests"])
                   if p.startswith(("tests/", "qa/"))]
            b3kit = B3_KIT_ID.findall(r["b3_kit_checks"])
            tests, kit, reason = F140_COVER.get(rid, ([], [], ""))
            cells = ev.kit_cells(r["kit_checks"], r["b2_kit_checks"])
            state, text, probs = ev.check(tests + old, kit + b3kit, cells)
            r["f140_new_tests"] = J(tests)
            r["f140_kit_checks"] = ev.kit_status(kit)
            r["f140_final_suite_outcomes"] = ev.describe(tests)
            r["f140_carried_tests_at_final"] = ev.describe(old)
            r["f140_verification"] = text
            if rid in PARAM:
                disp, miss = PARAM[rid]
                r["f140_disposition"] = "PARTIAL" if disp == "COVERED" and probs else disp
                if disp == DECIDED and not approved(miss):
                    r["f140_disposition"] = PENDING
                    probs = probs + ["ACCEPTED_DECISION without the owner's approval text (see approved())"]
                r["f140_missing"] = " | ".join([miss] * bool(miss) + probs)
                r["f140_reason"] = f"integrator parameter (beta.3: {b3d})"
            elif rid in F140_COVER:
                r["f140_disposition"] = "PARTIAL" if probs else "COVERED"
                r["f140_reason"], r["f140_missing"] = reason, " | ".join(probs)
            elif b3d == "COVERED" and probs:
                r["f140_disposition"], r["f140_reason"] = "PARTIAL", "named evidence not reproduced at the final commit"
                r["f140_missing"] = " | ".join(probs)
            else:
                r["f140_disposition"], r["f140_missing"] = b3d, r["b3_missing"]
                r["f140_reason"] = "carried from beta.3, re-verified on the final candidate"
            if r["f140_disposition"] == "COVERED" and state != "PASS":
                r["f140_disposition"] = PFE
                r["f140_reason"] = ("COVERED only once the named evidence is executed and passes at the final commit ("
                                    + text + "); " + r["f140_reason"])
        write(outdir / "rev4" / name, fields, rows)
        out[name] = rows
    return out


def main() -> None:
    a = sys.argv[1:]
    if FINAL_COMMIT != PENDING and not COMMIT_OK:
        raise SystemExit(f"FINAL_COMMIT {FINAL_COMMIT!r} is not a full 40-hex commit (or \"PENDING\")")
    for flag, kind in (("--import-junit", "junit"), ("--import-kit", "kit"), ("--import-ata", "ata")):
        if a[:1] == [flag]:
            return _import(kind, a[1:])
    outdir = pathlib.Path(a[1]) if a[:1] == ["--out"] else HERE
    ev = Evidence()
    defects, df, nd = build_defects(ev)
    write(outdir / "defect_register_v1.4.0.csv", df, defects)
    cap, cf, nc = build_capabilities()
    write(outdir / "capability_register_v1.4.0.csv", cf, cap)
    xw = build_crosswalks(ev, outdir)
    trace, tf, nt = build_trace(ev, defects, xw)
    write(outdir / "requirements_traceability_v1.4.0.csv", tf, trace)
    print(f"evidence: suite {'imported' if ev.suite_ok else 'PENDING'}, kit {'imported' if ev.kit_ok_ else 'PENDING'}, "
          f"ATA {'imported' if ev.ata_ok_ else 'PENDING'} (FINAL_COMMIT {FINAL_COMMIT}); "
          + ("COMPLETE" if ev.complete else "not complete: " + "; ".join(ev.why)))
    print(f"defects: {nd} carried + {len(defects) - nd} new = {len(defects)}")
    print(f"capabilities: {nc} carried + {len(cap) - nc} new = {len(cap)}")
    print(f"requirements: {nt} carried + {len(trace) - nt} new = {len(trace)}")
    print("defect status:", dict(Counter(r["status"] for r in defects)))
    for k, rows in xw.items():
        print(k, len(rows), dict(Counter(r["f140_disposition"] for r in rows)))
    print("gate:", trace[-1]["status"], trace[-1]["disposition"][:400])


if __name__ == "__main__":
    main()
