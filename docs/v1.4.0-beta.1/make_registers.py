"""Builds the v1.4.0-beta.1 defect, capability and requirements-traceability registers (run from the repository root:
python docs/v1.4.0-beta.1/make_registers.py).

Every alpha.7 record is carried forward (none merged or deleted). Two columns are added to EVERY record:
  beta1_category  — fixed pending verification | known open | suspected | coverage gap |
                    unsupported by approved contract | approved owner decision
  beta1_rationale — why.
New: EXT-A7-01/02/03 (40 tracked external IDs in total; tracked, not open) and the pre-beta development defects.
Favourable evidence never closes a record formally: corrected records stay CORRECTED_PENDING_VERIFICATION until
independent qualification. The candidate is for independent beta-readiness qualification only (directive 42A-06)."""
import csv
import pathlib
from collections import Counter

HERE = pathlib.Path(__file__).parent
OLD = HERE.parent / "v1.4.0-alpha.7" / "defect_register_v1.4.0-alpha.7.csv"
OLDCAP = HERE.parent / "v1.4.0-alpha.7" / "capability_register_v1.4.0-alpha.7.csv"
DIR = "Alpha.7 pre-beta correction directive Final Rev2 (2026-12-08), review of build 5d36ac7"
FIX = "CORRECTED_PENDING_VERIFICATION"
FPV, OPEN, SUSP, GAP, UNSUP, DEC = ("fixed pending verification", "known open", "suspected", "coverage gap",
                                    "unsupported by approved contract", "approved owner decision")
TT, TI, TD, TV, TP, TK, TG = ("tests/test_pb_teach.py", "tests/test_pb_iso.py", "tests/test_pb_d10.py",
                              "tests/test_pb_val.py", "tests/test_pb_perf.py", "tests/test_pb_acceptance.py",
                              "tests/test_pb_integ.py")
NOTES = "docs/v1.4.0-beta.1/WS_{}_NOTES.md"
RETEST = ("Alpha.6 adverse observation retested favourably by the independent Alpha.7 review (Final Rev2 §1); "
          "regression checks retained; formal closure only after final qualification.")

UPDATE = {  # id: (status, category, rationale, note appended)
    "A7-P01": (FIX, FPV, "Root cause measured: Rscript's file-mode REPL re-parses an unfinished top-level expression "
               "after every line (quadratic in lines; the 100k draw-manifest literal spans 31,424 lines). Exported "
               "portable scripts now start with a 10-line base-R launcher that source()s the same file once when run "
               "directly; inert when sourced / echoed / edited. Same check roster byte for byte.",
               f"beta.1: export/exporters.portable_into (DIRECT_RUN_LAUNCHER). Matched benchmark on one 100k bundle: "
               f"alpha.7 direct 1,869-2,118 s, alpha.6 direct 1,875 s, source() 7.5-8.4 s, corrected direct 7.77-7.89 "
               f"s (median 7.81), 123 checks 0 FAIL every run. tests/test_v140a1.py 100k test alone: 27 s (alpha.7 "
               f"1,553 s). Bundles exported by alpha.7 and earlier stay slow when run directly (workaround source()). "
               f"{TP}::test_a7_p01_*; {NOTES.format('PERF')}"),
}
for _i in ("EXT-A3-03", "EXT-A3-07", "EXT-A4-21"):
    UPDATE[_i] = (FIX, FPV, RETEST, "beta.1: no code change; Alpha.6 failed observations (owner CSV, 12 rows) "
                  "retested favourably in the Alpha.7 review; regression tests retained.")
UPDATE["EXT-A6-01"] = (FIX, FPV, "Owner walkthrough favourable in the Alpha.7 review (naming / save / favourite / open "
                       "/ toggle / keyboard / restart); no instrumented no-refit claim; formal closure after final "
                       "qualification.", "beta.1: Studio side tabs and copy rows now also cleared on a project "
                       f"switch (EXT-A7-03 audit). {TI}::test_ext_a7_03_studio_side_tabs_withdrawn_and_no_stale_copy")

EXTRA_UPDATES = {
    "A4-L01": "beta.1: adapter 0.8.0 expects 1.4.0-beta.1.",
    "AUD23-04": "beta.1 (decision 42A-04): independent 16/16 mapping checks on the actual original artifacts "
                "acknowledged; resolves the mapping evidence gap only; fresh public-artifact privacy scan of the "
                "candidate still required (run at build).",
}


def R(i, sev, summ, corr, tests, cat, why, notes="", status=FIX, origin=None):
    return {"id": i, "severity": sev, "origin": origin or f"{DIR} §2", "summary": summ, "correction": corr,
            "regression_tests": tests, "status": status, "disposition_source": DIR, "notes": notes,
            "beta1_category": cat, "beta1_rationale": why}


NEW = [
    R("EXT-A7-03", "P1", "Teaching Studio kept project A's statistical result, plot, report, generated R code and "
      "graph-saving access after switching to a new project B (reproduced in the Alpha.7 frozen GUI): _reload did "
      "not clear current / report / actions; _done accepted any worker result; _save_graph wrote current artifacts.",
      "Shared identity token AppState.context() / is_current() (project epoch, data epoch, project key); Teaching "
      "Studio binds result / code / report / artifacts / comparison-add / export to the context captured at Draw and "
      "a request generation; any project switch (new / open / replacement / same object / same name / empty) or "
      "metadata change clears output and disables actions before the editor reloads; late completions dropped; each "
      "action re-checks validity independently of button state; no implicit fit; saved results kept. Audit of every "
      "other page found and fixed the same class (see PB-D01).",
      f"{TT}::test_ext_a7_03_*; tests/test_pb_context.py; {TI}::test_ext_a7_03_*", FPV,
      "Red on alpha.7 (Teaching: A's plot still shown after set_project(B); 32/33 isolation tests red); green after. "
      "B draw verified on exact B numbers (mean(y) + 100).",
      "Frozen real-display A->B walkthrough: independent environment (manual acceptance guide). "
      + NOTES.format("TEACH") + "; " + NOTES.format("ISO")),
    R("EXT-A7-01", "P2", "Teaching Studio accepted invalid inputs (6 of 9 adverse probes): non-finite / non-numeric "
      "held values, confidence outside (0,1), invalid moderator mode, unknown category levels / axes, duplicates.",
      "analysis/teaching.validate refuses with TeachingInputError before R code or worker: x axis, group / panel "
      "(unknown, duplicate), backend / format, moderator mode (sd | quantiles), confidence strictly in (0,1) "
      "(bool / str / NaN / +-Inf refused), held numbers finite reals, held categories existing levels; GUI strict "
      "number parsing; refusal replaces display with 'Not drawn: <reason>', stored results unchanged.",
      f"{TT}::test_ext_a7_01_*", FPV, "Red on alpha.7 (a worker started for held value 'nan'); valid controls "
      "generate parsable code and native intervals.",
      "GUI has no confidence / free-text mode widget: those refusals tested directly and via Draw with injected "
      "settings. Also fixed: duplicated value labels picked the first level (PB-D04). " + NOTES.format("TEACH")),
    R("EXT-A7-02", "P2", "Teaching Example Finder classified neutral diagnostics (Levene not significant, 'no "
      "convergence problems') as problems via substring matching.",
      "analysis/teaching_finder.py uses saved structured assumption statuses (review recommended / serious concern "
      "only); messages read clause by clause: negated, neutral (p >= .05), not done and unknown not listed; real "
      "positives kept; mixed message cites the positive clause; category renamed 'Assumption problem flagged'; "
      "ordering / source ids unchanged.", f"{TT}::test_ext_a7_02_*", FPV,
      "Red on alpha.7 (neutral listed as 'Assumption violation'; structured unequal-variance result missed).",
      NOTES.format("TEACH")),
    R("PB-D01", "P1", "Equivalent cross-project defect on other pages: a worker result finishing after a project "
      "switch was shown AND passed to state.add_result, so project A's result was saved into project B (comparison, "
      "EDA, mixed, screening, survey, validation, discovery, R console); actions on old output (View Code, Send to "
      "Discovery, open in Studio, copy tables, export) stayed usable.",
      "gui/isolation.py (capture / bound / live / close_dialogs over AppState.context); every page clears output, "
      "disables actions and closes non-modal result windows on a switch; previous-project completions and failures "
      "dropped (not shown, not saved); actions re-check the project. Same-project data change keeps the B-09 "
      "exact-data binding.", f"{TI}::test_ext_a7_03_*", FPV,
      "Found by the EXT-A7-03 audit (directive §2); 32 of 33 tests red on alpha.7.",
      "Pre-existing. Linked: EXT-A7-03. Page x state matrix in " + NOTES.format("ISO"),
      origin="pre-beta development (EXT-A7-03 audit)"),
    R("PB-D02", "P2", "AMD validation of a Gaussian workflow B search accepted mmrm structures (pipeline AIC could "
      "select mmrm_us / cs / ar1, or a fixed mmrm candidate): predictions from predict.mmrm(conditional = FALSE) "
      "never checked against a reference; runs came back COMPLETE. Never an approved eligible configuration (v1.3.3 "
      "matrix lists mmrm AMD validation as refused).",
      "Refused with amd.validation.mmrm under decision 42A-02 before any split or fit; workflow B without mmrm and "
      "fixed non-mmrm candidates still validate; historical records open unchanged with a 'Historical record' note.",
      f"{TV}::test_42a_02_*", FPV, "Reproduced on alpha.7 code; owner acknowledgement requested that this falls "
      "under 42A-02.", "Owner decision listed in release notes. " + NOTES.format("VAL"),
      origin="pre-beta development (workstream VAL)"),
    R("PB-D03", "P2", "Model editor dropped a set model's event / reference category: a binary model with a "
      "non-default event sent to the Teaching Studio (or edited as a copy) was rebuilt with the default event.",
      "gui/model_editor.py keeps the outcome coding of the model last set while the outcome is unchanged.",
      f"{TG}::test_pb_model_editor_keeps_the_event_category_of_a_set_model", FPV, "Red on alpha.7; green after.",
      "Pre-existing; found by workstream TEACH.", origin="pre-beta integration"),
    R("PB-D04", "P3", "Teaching Studio held-category list showed duplicated value labels twice and both picked the "
      "first R level.", "Lists R's distinct levels (held_level).", f"{TT}::test_ext_a7_01_parse_number_and_exact_"
      "category_levels", FPV, "Found while correcting EXT-A7-01.", "Pre-existing. Linked: EXT-A7-01.",
      origin="pre-beta development (workstream TEACH)"),
]


def categorize(r):
    i, st = r["id"], r["status"]
    if i in UPDATE:
        return UPDATE[i][1], UPDATE[i][2]
    cat, why = r.get("alpha7_category", ""), r.get("alpha7_rationale", "")
    if st == "OPEN":
        return cat or OPEN, (why + " Not changed in beta.1.").strip()
    return cat or FPV, why or "Corrected with a developer regression test; independent verification pending."


FIELDS = ["id", "severity", "origin", "summary", "correction", "regression_tests", "status", "disposition_source",
          "notes", "alpha6_category", "alpha6_rationale", "alpha7_category", "alpha7_rationale", "beta1_category",
          "beta1_rationale"]

CAP_UPDATE = {
    "C-08": ("IMPLEMENTED (expanded; verified partitions; ordinal / multinomial metrics); GLMM / CLMM / MMRM / survey "
             "deferred (decision 42A-02)", "REQ-05 / 42A-02: family metrics, failure accounting, forecasts, verified "
             "planned + actual rosters (strict identities); single-level Gaussian, binary, count (+ exposure), Gamma, "
             "ordinal, multinomial; Gaussian longitudinal (lme4 / nlme), GEE, workflow B without mmrm. Deferred scope "
             "(not a verified result): amd.validation.family.glmm, amd.validation.family.clmm, amd.validation.mmrm "
             "(incl. workflow B mmrm structures, PB-D02), amd.validation.survey; one text from core/registry.py in "
             "the Validation tab, the Validation & Uncertainty workspace and the registry. Future contract must "
             "define estimand, new vs existing groups, marginalization, design weights, aggregation, uncertainty."),
    "D-10": ("IMPLEMENTED (lm / glm; lm splines; mixed / GLMM fixed-only; MMRM; GEE; svyglm; clm / multinom / clmm / "
             "mblogit class probabilities; standardized targets, discrete and slope contrasts, class contrasts; "
             "opt-in lm PI)", "REQ-10 / 42A-03 / 42A-01: stored prediction basis bound to the fit; conditional and "
             "standardized (average of inverse link over the analysed rows, Jacobian delta SE) targets; discrete and "
             "derivative contrasts; class-specific contrasts with joint covariance; verified against independent "
             "native R refits and fresh replay. Mixed / MMRM / CLMM / mblogit: random effects 0, model-based z "
             "large-sample intervals labelled (no Satterthwaite / KR, no exact small-sample claim); GEE robust z; "
             "survey: design-weighted average, coefficient-part design variance labelled "
             "(PRED-SURVEY-MARGIN-VARIANCE). Individual refusals: PRED-NO-ROWS (> 20,000 analysed rows), PRED-BUDGET, "
             "PRED-MIXED-MARGINAL (GLMM / CLMM population target), PI outside unweighted Gaussian lm, historical "
             "results without a basis (PRED-MIXED / GEE / CLASS-PROB / SURVEY / SURVEY-AVERAGE)."),
}
CAP_NEW = [
    ("ISO-CTX", "Project / data identity binding of transient output (EXT-A7-03)", "IMPLEMENTED",
     "gui/state.py ProjectContext, gui/isolation.py, every analysis / teaching / reporting / visualization / "
     "comparison / discovery / validation page", f"{TT}, {TI}, tests/test_pb_context.py",
     "Switch / new / open / replacement / empty project: output cleared, actions disabled and guarded, late "
     "completions dropped (not shown, not saved)."),
    ("EXPORT-LAUNCHER", "Direct-run launcher of exported portable R scripts (A7-P01)", "IMPLEMENTED",
     "export/exporters.py DIRECT_RUN_LAUNCHER", TP, "Direct Rscript runs source() the same file once; same results."),
    ("ATA-0.8.0", "Testing adapter for beta.1 (ATA-CONTRACT-1.8.0, candidate lock 1.4.0-beta.1)", "IMPLEMENTED",
     "qa/ata_adapter", "qa/ata_adapter/tests", "See WS_KIT_NOTES.md."),
    ("KIT-B1", "Acceptance kit SX-ACC-1.4.0b1-1 (alpha.7 checks + case B1)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_b1.py", TK, "See WS_KIT_NOTES.md."),
]

TRACE_FIELDS = ["id", "source", "requirement", "disposition", "implementation", "positive_tests", "negative_tests",
                "evidence", "status", "remaining_gaps"]
TRACE = [
    ("EXT-A7-03", "Final Rev2 §2", "Teaching Studio and all pages: bind transient output to project / data identity "
     "and request generation; clear / disable on switch; drop stale completions; guard actions", "Corrected",
     "gui/state.py, gui/isolation.py, gui/pages/teaching.py and every other page",
     f"{TT}::test_ext_a7_03_switch_a_to_b_*, _save_reopen_*; {TI}::test_ext_a7_03_same_project_*",
     f"{TT}::test_ext_a7_03_delayed_*, _b_to_a_*, _metadata_*; {TI}::test_ext_a7_03_*", NOTES.format("TEACH") + "; "
     + NOTES.format("ISO"), FIX, "Frozen real-display A->B walkthrough: independent environment."),
    ("EXT-A7-01", "Final Rev2 §2", "Teaching Studio input validation (TeachingInputError before R)", "Corrected",
     "analysis/teaching.py validate, gui/pages/teaching.py", f"{TT}::test_ext_a7_01_valid_*",
     f"{TT}::test_ext_a7_01_held_values_refused, _confidence_level_refused, _settings_refused, _gui_refusals_*",
     NOTES.format("TEACH"), FIX, "No GUI widget for confidence / mode: injected-setting GUI tests."),
    ("EXT-A7-02", "Final Rev2 §2", "Example Finder structured diagnostic classification", "Corrected",
     "analysis/teaching_finder.py", f"{TT}::test_ext_a7_02_finder_uses_saved_diagnostics",
     f"{TT}::test_ext_a7_02_message_classification, _finder_gui_*", NOTES.format("TEACH"), FIX, ""),
    ("A7-P01", "Final Rev2 §4 / 42A-05", "Replay performance: matched benchmark, root cause, remediation",
     "Corrected (no exception requested)", "export/exporters.py", f"{TP}::test_a7_p01_direct_rscript_*, _large_*",
     f"{TP}::test_a7_p01_missing_*, _quit_*, _launcher_inert_*, _interrupted_*", NOTES.format("PERF"), FIX,
     "Bundles exported before beta.1: run with source() for speed. Re-time on the packaged build: independent."),
    ("42A-01", "Final Rev2 §3", "Mixed prediction uncertainty labels (z, fixed-only; no mixed PI)", "Implemented",
     "viz/predict_basis.py _z_note", f"{TD}::test_req_10_mixed_gee_and_mmrm_*", f"{TD}::test_42a_03_remaining_*",
     NOTES.format("D10"), FIX, ""),
    ("42A-02", "Final Rev2 §3", "Defer GLMM / CLMM / MMRM / survey AMD validation with parity; keep eligible paths",
     "Implemented", "core/registry.py, discovery/validate.py, analysis/validation.py, gui/widgets/validation_panel.py",
     f"{TV}::test_42a_02_single_level_*, _grouped_*, _gaussian_fixed_*", f"{TV}::test_42a_02_deferred_*, _gui_*",
     NOTES.format("VAL"), FIX, "No previously approved eligible configuration affected (evidence table in notes); "
     "workflow B mmrm (PB-D02) needs owner acknowledgement."),
    ("42A-03", "Final Rev2 §3", "D-10 mandatory: standardized / conditional targets, discrete / derivative "
     "contrasts, class estimands; individual refusals", "Implemented", "analysis/pred_basis.py, viz/predict_basis.py, "
     "viz/payload.effect_problems", f"{TD}::test_req_10_*", f"{TD}::test_42a_03_remaining_refusals_*",
     NOTES.format("D10"), FIX, "Owner questions: survey full predictive-margin variance; > 20,000 rows."),
    ("42A-04", "Final Rev2 §3", "Privacy attestation acknowledged; fresh candidate scan", "Acknowledged; scan at "
     "build", "tools/verify_public_derivatives.py", "", "", "EVIDENCE.md", FIX, ""),
    ("42A-05", "Final Rev2 §3", "No automatic performance exception", "See A7-P01", "", "", "", NOTES.format("PERF"),
     FIX, ""),
    ("42A-06", "Final Rev2 §3", "One candidate for independent beta-readiness qualification", "v1.4.0-beta.1 "
     "pre-release (not an accepted beta)", "", "", "", "release notes", FIX, ""),
] + [(f"REQ-{n:02d}", "Final Rev2 §5", t, "Preserved", "", "", "", "pinned full suite (EVIDENCE.md)", "PRESERVED", "")
     for n, t in [(1, "Count offsets exactly once; Gamma; no longitudinal exposure"),
                  (2, "Count / survey screening sample and failure rosters"), (3, "BY / Bonferroni family / resume"),
                  (4, "Survey rank / design and teaching"), (5, "C-08 validation (subject to 42A-02; see 42A-02)"),
                  (6, "Saved / favourite / recent GUI, display / accessibility"),
                  (7, "Raw flexplot; class-specific fitted refusal"), (8, "Same-payload renderer; compatible "
                  "comparisons"), (9, "View-only zoom / pan / tooltips"), (10, "D-10 (see 42A-03)"),
                  (11, "Survey / validation provenance"), (12, "Proportion MDE")]]


def main():
    rows = list(csv.DictReader(OLD.open(encoding="utf-8", newline="")))
    n_old = len(rows)
    for r in rows:
        if r["id"] in UPDATE:
            st, _c, _w, note = UPDATE[r["id"]]
            r["status"] = st
            r["disposition_source"] = (r["disposition_source"] + " | " + DIR).strip(" |")
            r["notes"] = (r["notes"] + " | " + note).strip(" |")
        if r["id"] in EXTRA_UPDATES:
            r["notes"] = (r["notes"] + " | " + EXTRA_UPDATES[r["id"]]).strip(" |")
        r["beta1_category"], r["beta1_rationale"] = categorize(r)
    have = {r["id"] for r in rows}
    for t in NEW:
        assert t["id"] not in have, t["id"]
        for k in ("alpha6_category", "alpha6_rationale", "alpha7_category", "alpha7_rationale"):
            t[k] = ""
        rows.append(t)
    ext = [r for r in rows if r["id"].startswith("EXT-")]
    assert len(ext) == 40, len(ext)
    with (HERE / "defect_register_v1.4.0-beta.1.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    cap = list(csv.DictReader(OLDCAP.open(encoding="utf-8", newline="")))
    for r in cap:
        if r["id"] in CAP_UPDATE:
            r["status"], r["notes"] = CAP_UPDATE[r["id"]]
    cf = list(cap[0].keys())
    cap += [dict(zip(cf, t)) for t in CAP_NEW]
    with (HERE / "capability_register_v1.4.0-beta.1.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cf, lineterminator="\n")
        w.writeheader()
        w.writerows(cap)
    with (HERE / "requirements_traceability_v1.4.0-beta.1.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, TRACE_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(dict(zip(TRACE_FIELDS, t)) for t in TRACE)
    print(f"defects: {n_old} carried + {len(NEW)} new = {len(rows)} ({len(ext)} EXT); capabilities {len(cap)}; "
          f"trace {len(TRACE)}")
    print(Counter(r["status"] for r in rows))
    print(Counter(r["beta1_category"] for r in rows))


if __name__ == "__main__":
    main()
