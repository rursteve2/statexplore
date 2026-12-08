"""Builds the alpha.7 defect, capability and requirements-traceability registers (run from the repository root:
python docs/v1.4.0-alpha.7/make_registers.py).

Every alpha.6 record is carried forward (none merged or deleted). Two columns are added to EVERY record:
  alpha7_category  — fixed pending verification | known open | suspected | coverage gap |
                     unsupported by approved contract | approved owner decision
  alpha7_rationale — why.
New: EXT-A6-01 (37 external IDs in total) and the alpha.7 development defects. Favourable evidence never closes a
record formally: corrected records stay CORRECTED_PENDING_VERIFICATION until independent qualification."""
import csv
import pathlib
from collections import Counter

HERE = pathlib.Path(__file__).parent
OLD = HERE.parent / "v1.4.0-alpha.6" / "defect_register_v1.4.0-alpha.6.csv"
OLDCAP = HERE.parent / "v1.4.0-alpha.6" / "capability_register_v1.4.0-alpha.6.csv"
DIR = "Alpha.6 pre-beta correction directive Final Rev3 (2026-12-07), qualification of build 80ff1bf"
FIX = "CORRECTED_PENDING_VERIFICATION"
FPV, OPEN, SUSP, GAP, UNSUP, DEC = ("fixed pending verification", "known open", "suspected", "coverage gap",
                                    "unsupported by approved contract", "approved owner decision")
TS, TP, TV, TT, TK = ("tests/test_a7_studio.py", "tests/test_a7_pred.py", "tests/test_a7_valid.py",
                      "tests/test_a7_teach.py", "tests/test_a7_acceptance.py")
NOTES = "docs/v1.4.0-alpha.7/WS_{}_NOTES.md"

UPDATE = {  # id: (status, category, rationale, note appended)
    "EXT-A3-03": (FIX, FPV, "Residual finding corrected: bands without stored covariance must be finite, paired, "
                  "ordered, inside the link range and link-symmetric; even then they are UNVERIFIED and withheld "
                  "(estimate line, coefficients and tables stay readable). No covariance invented, no new refit mode.",
                  f"alpha.7: analysis/plots.legacy_band_problems, band_withheld (BAND-UNVERIFIED-NO-COVARIANCE); "
                  f"genuine alpha.3 ATA-108 record (1048.386 edit) red before / refused after. {TS}::test_ext_a3_03_*; "
                  f"{NOTES.format('S')}. Consequence: pre-covariance results show the fitted line without its band."),
    "EXT-A3-07": (FIX, FPV, "Residual finding corrected: every public design entry (power, solve_n, mde, curve, "
                  "report, r_code, counts, cluster, equivalence kernels) checks type / NaN / Inf / overflow / domain "
                  "before arithmetic; zero effect stays computable through power().",
                  f"alpha.7: design/power.py, design/equivalence.py _checked / check_domain / _controlled; 108 "
                  f"reports bit-identical to alpha.6. {TT}::test_ext_a3_07_*; {NOTES.format('T')}"),
    "EXT-A4-21": (FIX, FPV, "Residual finding corrected in BOTH the inherited helper (validate.check_split -> "
                  "verify_split) and the new verifier: exact schema, strict integer identities before coercion "
                  "(0.9 / False / 1.9 / missing refused), complete roster; check ids schema.fields, id.malformed, "
                  "fold.malformed.",
                  f"alpha.7: discovery/partition.py strict_int; validate.py; analysis/validation._verify. 8 adverse "
                  f"controls red on alpha.6. {TV}::test_ext_a4_21_*; {NOTES.format('V')}"),
    "A6-XPLAT": ("ACCEPTED_DECISION", DEC, "Owner decision 6 (Rev3 §3): Windows x64 is the only supported "
                 "platform for v1.4 qualification; older typed-record readers, strict checks, evidence and tolerances "
                 "preserved; Linux concern retained, not erased.",
                 "alpha.7: no code change; documented scope in release notes."),
}

EXTRA_UPDATES = {
    "AUD23-04": "alpha.7 (owner decision 7): mapping verified 13/13 by tools/verify_public_derivatives.py (path-name "
                "bytes only, SQLite content identical, no identifier in derivatives, originals in history); "
                "docs/v1.4.0-alpha.7/PRIVACY_DECISION7_VERIFICATION.md. Owner attestation of the case-57 mapping "
                "still pending.",
    "A4-L01": "alpha.7: adapter 0.7.0 expects 1.4.0-alpha.7.",
    "EXT-A5-04": "alpha.7: repeated-measures / mixed ANOVA observed cell descriptives added (gap closed pending "
                 f"verification). {TT}::test_anova_*",
}


def R(i, sev, summ, corr, tests, cat, why, notes="", status=FIX, origin=None):
    return {"id": i, "severity": sev, "origin": origin or f"{DIR} §1", "summary": summ, "correction": corr,
            "regression_tests": tests, "status": status, "disposition_source": DIR, "notes": notes,
            "alpha7_category": cat, "alpha7_rationale": why}


NEW = [
    R("EXT-A6-01", "P2", "Studio 'Save plot to project' did nothing on an actual click: Qt clicked(bool) passed "
      "False into save_plot(name), bypassing the dialog and failing at name.strip(); favourites and persistence "
      "blocked.",
      "gui/pages/studio.py _save_clicked adapter for the button and Ctrl+Shift+S (always opens the name dialog); "
      "every outcome visible; list / dirty state updated only after success; programmatic named save kept. Same "
      "bug class fixed in analysis_builder (favourite), discovery (audit), report_view (copy section); static AST "
      "guard over the whole GUI.",
      f"{TS}::test_ext_a6_01_*", FPV,
      "Reproduced red by a real qtbot.mouseClick (AttributeError 'bool'.strip); green through real click, shortcut, "
      "Ctrl+D, Enter/Delete, project save / reopen / fresh window.",
      "Physical display and frozen real-display click: independent environment. " + NOTES.format("S")),
    R("A7-D01", "P3", "Three other buttons connected clicked(bool) to methods with an optional first parameter "
      "(analysis builder favourite, Discovery audit, report 'Copy section'); worked only because False is falsy.",
      "Zero-argument adapters; static AST audit test.", f"{TS}::test_ext_a6_01_no_clicked_signal_reaches_*", FPV,
      "Found while correcting EXT-A6-01.", "Linked: EXT-A6-01.", origin="alpha.7 development (workstream S)"),
    R("A7-D02", "P3", "SciPy's noncentral F at noncentrality 0 returned -0.95 power-side tail (ANOVA / regression "
      "power at f = 0); chi-square w = 0 likewise.", "Zero effect uses the central F / chi-square; nonzero values "
      "unchanged bit for bit.", f"{TT}::test_ext_a3_07_null_effect_stays_computable_through_power", FPV,
      "Found by the EXT-A3-07 tests.", "Pre-existing. Linked: EXT-A3-07.", origin="alpha.7 development (workstream T)"),
    R("A7-D03", "P3", "AMD exposure with no family set raised an uncontrolled AttributeError.",
      "Refused with capability amd.exposure.family before family resolution.",
      f"{TV}::test_owner_decision_2_gamma_and_longitudinal_exposure_refused_with_*", FPV,
      "Found by the decision 2 tests.", "Pre-existing. Linked: REQ-01.", origin="alpha.7 development (workstream V)"),
    R("A7-P01", "P3", "Running an exported validation_reproduce.R directly with Rscript is very slow on large "
      "bundles (100,000-row bootstrap: ~1500 s; the same script through source() takes ~8 s): Rscript's file mode "
      "re-parses the multi-megabyte script incrementally.", "Not changed in alpha.7 (bundle layout is frozen by the "
      "accepted contracts; feature freeze). Workaround: Rscript -e \"source('validation_reproduce.R')\".",
      "tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000 (passes alone in 1553 s; timed out "
      "at 1800 s in the pinned full suite under concurrent load)", OPEN,
      "Pre-existing (alpha.6: 1500 s); diagnosed in alpha.7 integration by timing the same bundle both ways.",
      "Owner decision offered: emit a short launcher that source()s the script, as a versioned bundle change.",
      status="OPEN", origin="alpha.7 integration"),
]


def categorize(r):
    i, st = r["id"], r["status"]
    if i in UPDATE:
        return UPDATE[i][1], UPDATE[i][2]
    cat, why = r.get("alpha6_category", ""), r.get("alpha6_rationale", "")
    if st == "OPEN":
        return cat or OPEN, (why + " Not changed in alpha.7.").strip()
    if i == "AUD23-04":
        return FPV, "Owner decision 7 reaffirmed; developer verification of the mapping 13/13; owner attestation pending."
    return cat or FPV, why or "Corrected with a developer regression test; independent verification pending."


FIELDS = ["id", "severity", "origin", "summary", "correction", "regression_tests", "status", "disposition_source",
          "notes", "alpha6_category", "alpha6_rationale", "alpha7_category", "alpha7_rationale"]

CAP_UPDATE = {
    "C-01": ("IMPLEMENTED", "REQ-01 / owner decision 2: Poisson, NB2, quasi-Poisson, Gamma AMD (single-level); verified "
             "positive finite exposure offsets for Poisson / NB2 / quasi-Poisson applied exactly once (fit, transfer, "
             "R replay, validation; sx_offf stops otherwise). Refused with ids: amd.exposure.gamma, "
             "amd.exposure.longitudinal, amd.exposure.family. No family substitution."),
    "C-08": ("IMPLEMENTED (expanded; verified partitions; ordinal / multinomial metrics)", "REQ-05 / owner decision 1: "
             "family metrics, failure accounting, forecasts, verified planned + actual rosters (strict identities, "
             "EXT-A4-21); alpha.7: single-level ordinal (clm: log loss, Brier, RPS/(K-1), accuracy, per-class) and "
             "multinomial (multinom: log loss, Brier, accuracy, per-class), class order kept, unpredicted rows "
             "counted. Refused with ids: amd.validation.family.glmm / clmm, amd.validation.mmrm, "
             "amd.validation.survey (AMD has no survey design), AIC rules for quasi / GEE / per-model samples."),
    "D-01": ("IMPLEMENTED", "REQ-06: save (real click + Ctrl+Shift+S, EXT-A6-01), favourites (button + Ctrl+D), "
             "recents persisted and project-isolated; decision 8: metadata-only changes prompt transparently "
             "(Save / Discard / Cancel; no data, fit, sample or result change); keyboard / accessible names; isolated "
             "profiles."),
    "D-02": ("IMPLEMENTED (raw); fitted unsupported by approved contract", "REQ-07 / owner decision 4: raw flexplot "
             "routes verified; fitted flexplot refused per class with its own explanation (Studio and API), ggplot2 / "
             "base offered; no refit mode."),
    "D-07": ("IMPLEMENTED (line/band, estimates, one-factor group means)", "REQ-08 / owner decision 5: same-payload "
             "renderer comparison and compatible multi-model panels with locked identities; different-data overlays "
             "and ranking refused (no different-data mode)."),
    "D-10": ("IMPLEMENTED (lm / glm; lm splines; mixed fixed-only; GEE; svyglm; clm / multinom class probabilities; "
             "opt-in lm PI)", "REQ-10 / owner decision 3: stored prediction basis bound to the fit (exact design "
             "check sums); conditional targets with verified SEs (independent recomputation: R predict / emmeans / "
             "statsmodels); mixed = random effects 0 (labelled), GEE robust, survey design covariance + design df, "
             "class probabilities sum to 1; PI opt-in for unweighted Gaussian lm only. Fixed-exposure standardized "
             "estimand kept. Refused (PRED-*): standardized targets on the basis route, GLMM marginal over RE, PI "
             "elsewhere, slopes on the basis route, mmrm / clmm / mblogit, class contrasts, > 20,000 rows, results "
             "fitted before alpha.7 for the new classes."),
    "ANOVA-GROUPS": ("IMPLEMENTED", "EXT-A5-04 + alpha.7: repeated-measures / mixed ANOVA observed cell descriptives "
                     "(participants vs observations, mean, SD, SE, per-cell t interval valid for that cell alone; "
                     "observed means vs EMMs labelled). No per-factor marginal block; results fitted before alpha.7 "
                     "show none."),
}
CAP_NEW = [
    ("DEC-8-DIRTY", "Studio plot-metadata dirty flag (owner decision 8)", "IMPLEMENTED",
     "gui/state.py (analytical vs plot-metadata flags), gui/main_window._confirm_discard",
     f"{TS}::test_d8_*", "Metadata-only prompt; discard drops only plot metadata; project isolation; no refit."),
    ("ATA-0.7.0", "Testing adapter for alpha.7 (ATA-CONTRACT-1.7.0, candidate lock 1.4.0-alpha.7)", "IMPLEMENTED",
     "qa/ata_adapter", "qa/ata_adapter/tests/test_x17.py", "See WS_K_NOTES.md."),
    ("KIT-A7", "Acceptance kit SX-ACC-1.4.0a7-1 (alpha.6 checks + case A7)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_a7.py", TK, "See WS_K_NOTES.md."),
]

# Requirements traceability: directive §1-§4 items -> implementation, positive / negative tests, evidence, status
TRACE_FIELDS = ["id", "source", "requirement", "disposition", "implementation", "positive_tests", "negative_tests",
                "evidence", "status", "remaining_gaps"]
TRACE = [
    ("EXT-A3-03", "Rev3 §1", "Historical bounds: finite, paired, ordered, method-related; never invent covariance; "
     "withhold unverifiable bands", "Corrected", "analysis/plots.py legacy_band_problems / band_withheld",
     f"{TS}::test_ext_a3_03_current_*, _genuine_historical_ata108_*", f"{TS}::test_ext_a3_03_impossible_*, "
     "_consistent_or_absent_*, _unverified_longitudinal_*", NOTES.format("S"), FIX, "GUI open of ATA-108 inside a "
     "project needs its original data identity (payload-level and native render covered)."),
    ("EXT-A3-07", "Rev3 §1", "Checked public power boundaries; controlled DesignError; zero effect preserved",
     "Corrected", "design/power.py, design/equivalence.py", f"{TT}::test_ext_a3_07_valid_reference_values_*, "
     "_null_effect_*", f"{TT}::test_ext_a3_07_every_public_entry_*, _generated_code_route_*, _ui_calculate_click_*",
     NOTES.format("T"), FIX, ""),
    ("EXT-A4-21", "Rev3 §1", "Strict partition schema / roster / identities in inherited helper and new verifier",
     "Corrected", "discovery/partition.py, discovery/validate.py, analysis/validation.py",
     f"{TV}::test_ext_a4_21_valid_*", f"{TV}::test_ext_a4_21_inherited_helper_*, _new_verifier_*, "
     "_malformed_identities_*, _stored_record_*", NOTES.format("V"), FIX, ""),
    ("EXT-A6-01", "Rev3 §1", "Save plot via actual click / Ctrl+Shift+S; favourites; persistence; restart",
     "Corrected", "gui/pages/studio.py _save_clicked; adapters in 3 other pages",
     f"{TS}::test_ext_a6_01_save_button_*, _favourites_keyboard_*", f"{TS}::test_ext_a6_01_no_clicked_signal_*; "
     "cancel / blank / stale cases in the save test", NOTES.format("S"), FIX, "Frozen real-display click and "
     "physical DPI: independent environment."),
    ("REQ-01", "Rev3 §2 / decision 2", "AMD count families, exposure exactly once, transfer / replay",
     "Implemented; Gamma / longitudinal exposure refused", "discovery/rcode.py sx_offf, discovery/space.py",
     f"{TV}::test_owner_decision_2_offset_exactly_once_*", f"{TV}::test_owner_decision_2_gamma_and_longitudinal_*",
     NOTES.format("V"), FIX, "Gamma exposure: future contract only (decision 2)."),
    ("REQ-02", "Rev3 §2", "Count / survey screening identity, sample, failure roster", "Preserved (no change)",
     "analysis/screening.py", "tests/test_a5_screen.py, tests/test_a4_screening.py", "same", NOTES.format("V"),
     "PRESERVED", ""),
    ("REQ-03", "Rev3 §2", "BY / Bonferroni and existing adjustments, family identity, resume", "Preserved",
     "analysis/multiplicity.py", "tests/test_a4_screening.py, tests/test_a6_val.py", "same", NOTES.format("V"),
     "PRESERVED", ""),
    ("REQ-04", "Rev3 §2", "Survey rank / design configurations and teaching", "Preserved",
     "analysis/survey.py", "tests/test_survey.py, tests/test_a6_tch_c56.py", "JKn/Fay refusal tests (alpha.6)",
     "docs/v1.4.0-alpha.6/WS_D_NOTES.md", "PRESERVED", ""),
    ("REQ-05", "Rev3 §2 / decision 1", "Strict validation identities; C-08 metrics; eligibility; leakage",
     "Implemented for single-level ordinal / multinomial; GLMM / CLMM / mmrm / survey refused with ids",
     "discovery/validate.py", f"{TV}::test_owner_decision_1_*", f"{TV}::test_owner_decision_1_refusal_scope_*",
     NOTES.format("V"), FIX, "GLMM / CLMM / mmrm validation need marginal prediction for new participants; survey "
     "validation needs an AMD survey design (none exists). Concrete gaps, explicit refusals."),
    ("REQ-06", "Rev3 §2", "Save / retrieve / favourites / recents persistence, keyboard, physical display",
     "Corrected (EXT-A6-01, decision 8)", "gui/pages/studio.py, gui/state.py, gui/main_window.py",
     f"{TS}::test_ext_a6_01_*, test_d8_*", f"{TS}::test_d8_* (discard / isolation)", NOTES.format("S"), FIX,
     "Physical display: independent environment."),
    ("REQ-07", "Rev3 §2 / decision 4", "Raw flexplot verified; fitted flexplot class-specific refusal",
     "Preserved + verified", "viz/engines.py, viz/render.py", f"{TS}::test_req_07_decision_4_*", "same",
     NOTES.format("S"), "PRESERVED", "No fitted flexplot refit mode (decision 4)."),
    ("REQ-08", "Rev3 §2 / decision 5", "Same-payload renderer comparison; compatible multi-model; different-data "
     "refused", "Preserved", "viz/multi.py", f"{TS}::test_req_08_09_*", "tests/test_a6_viz.py::test_ext_a5_01_*",
     NOTES.format("S"), "PRESERVED", "No different-data mode (decision 5)."),
    ("REQ-09", "Rev3 §2", "View-only zoom / pan / tooltips", "Preserved", "gui/pages/studio.py",
     f"{TS}::test_req_08_09_*", "same", NOTES.format("S"), "PRESERVED", "Real display: independent environment."),
    ("REQ-10", "Rev3 §2 / decision 3", "D-10 eligible prediction contracts", "Implemented for the routes in D-10 "
     "capability row; others refused with PRED ids", "analysis/pred_basis.py, viz/predict_basis.py, viz/predict.py, "
     "viz/payload.prediction_problems", f"{TP}::test_req_10_*", f"{TP}::test_req_10_basis_route_refuses_*",
     NOTES.format("P"), FIX, "Standardized targets on the basis route, GLMM marginal over RE, PI beyond lm, slopes on "
     "the basis route, mmrm / clmm / mblogit, > 20,000 rows. Owner decision offered: mixed intervals z / model-based "
     "vs Satterthwaite / Kenward-Roger."),
    ("REQ-11", "Rev3 §2", "Survey / validation Studio integration with exact identities", "Preserved; partition "
     "identity only from a verified (strict) roster", "viz/binding.py, discovery/partition.py",
     "tests/test_a6_integ.py::test_a6_i03_*", f"{TV}::test_ext_a4_21_stored_record_*", NOTES.format("V"),
     "PRESERVED", ""),
    ("REQ-12", "Rev3 §2", "Proportion MDE eligibility, limits, native replay, refusals", "Preserved",
     "design/power.py", "tests/test_a5_teach.py, tests/test_a6_tch.py", "same", NOTES.format("T"), "PRESERVED", ""),
    ("ANOVA-RM-CELLS", "Rev3 §2", "RM / mixed ANOVA observed cell descriptives", "Implemented",
     "analysis/builders.py _rm_cell_desc_lines, effect_table.py, reporting.py", f"{TT}::test_anova_*",
     f"{TT}::test_anova_cell_block_reader_*", NOTES.format("T"), FIX, "No per-factor marginal block; pre-alpha.7 "
     "results unchanged."),
    ("DEC-1", "Rev3 §3", "AMD validation scope", "See REQ-05", "", "", "", NOTES.format("V"), FIX, "See REQ-05."),
    ("DEC-2", "Rev3 §3", "Exposure scope", "See REQ-01", "", "", "", NOTES.format("V"), FIX, ""),
    ("DEC-3", "Rev3 §3", "Prediction grids", "See REQ-10", "", "", "", NOTES.format("P"), FIX, "See REQ-10."),
    ("DEC-4", "Rev3 §3", "Fitted flexplot", "See REQ-07", "", "", "", NOTES.format("S"), "PRESERVED", ""),
    ("DEC-5", "Rev3 §3", "Different-data comparisons", "See REQ-08", "", "", "", NOTES.format("S"), "PRESERVED", ""),
    ("DEC-6", "Rev3 §3", "Windows x64 only", "Documented; A6-XPLAT accepted decision", "", "",
     "tests/test_a6_int.py::test_xplat_*", "release notes", "ACCEPTED_DECISION", "Linux concern retained."),
    ("DEC-7", "Rev3 §3", "Privacy: verify mapping, unchanged content, checksum migration, scan derivatives",
     "Verified 13/13", "tools/verify_public_derivatives.py", "tools/verify_public_derivatives.py (private originals)",
     "tests/test_a6_int.py::test_aud23_04_*", "docs/v1.4.0-alpha.7/PRIVACY_DECISION7_VERIFICATION.md", FIX,
     "Owner attestation of the case-57 mapping pending."),
    ("DEC-8", "Rev3 §3", "Studio dirty flag metadata-only", "Implemented", "gui/state.py, gui/main_window.py",
     f"{TS}::test_d8_*", "same", NOTES.format("S"), FIX, ""),
]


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
        r["alpha7_category"], r["alpha7_rationale"] = categorize(r)
    have = {r["id"] for r in rows}
    for t in NEW:
        assert t["id"] not in have, t["id"]
        t["alpha6_category"] = t["alpha6_rationale"] = ""
        rows.append(t)
    ext = [r for r in rows if r["id"].startswith("EXT-")]
    assert len(ext) == 37, len(ext)
    with (HERE / "defect_register_v1.4.0-alpha.7.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    cap = list(csv.DictReader(OLDCAP.open(encoding="utf-8", newline="")))
    for r in cap:
        if r["id"] in CAP_UPDATE:
            r["status"], r["notes"] = CAP_UPDATE[r["id"]]
    cf = list(cap[0].keys())
    cap += [dict(zip(cf, t)) for t in CAP_NEW]
    with (HERE / "capability_register_v1.4.0-alpha.7.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cf, lineterminator="\n")
        w.writeheader()
        w.writerows(cap)
    with (HERE / "requirements_traceability_v1.4.0-alpha.7.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, TRACE_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(dict(zip(TRACE_FIELDS, t)) for t in TRACE)
    print(f"defects: {n_old} carried + {len(NEW)} new = {len(rows)} ({len(ext)} EXT); capabilities {len(cap)}; "
          f"trace {len(TRACE)}")
    print(Counter(r["status"] for r in rows))
    print(Counter(r["alpha7_category"] for r in rows))


if __name__ == "__main__":
    main()
