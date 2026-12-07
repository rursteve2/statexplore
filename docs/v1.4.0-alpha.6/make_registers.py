"""Builds the alpha.6 defect and capability registers (run from the repository root:
python docs/v1.4.0-alpha.6/make_registers.py).

Every alpha.5 record is carried forward (none merged or deleted). Two columns are added to EVERY record, as the Alpha.5
consolidated correction directive rev 1 (2026-12-05) §6 asks:
  alpha6_category  — fixed pending verification | known open | suspected | coverage gap |
                     unsupported by approved contract | approved owner decision
  alpha6_rationale — why.
The eight external IDs the alpha.5 register did not carry (EXT-A4-21, EXT-A5-01..07) and the alpha.6 development
defects are appended; overlapping IDs are LINKED in the notes."""
import csv
import pathlib

HERE = pathlib.Path(__file__).parent
OLD = HERE.parent / "v1.4.0-alpha.5" / "defect_register_v1.4.0-alpha.5.csv"
OLDCAP = HERE.parent / "v1.4.0-alpha.5" / "capability_register_v1.4.0-alpha.5.csv"
DIR = "Alpha.5 consolidated correction directive rev 1 (2026-12-05), external review of build 8d0a0c6"
FIX = "CORRECTED_PENDING_VERIFICATION"
FPV, OPEN, SUSP, GAP, UNSUP, DEC = ("fixed pending verification", "known open", "suspected", "coverage gap",
                                    "unsupported by approved contract", "approved owner decision")
TA, TB, TC, TD, TE, TF, TI = ("tests/test_a6_int.py", "tests/test_a6_viz.py", "tests/test_a6_val.py",
                              "tests/test_a6_tch*.py", "tests/test_a6_gui.py", "tests/test_a6_ata.py",
                              "tests/test_a6_integ.py")
NOTES = "docs/v1.4.0-alpha.6/WS_{}_NOTES.md"

# Appendix A of the directive: favourable corrective evidence; preserved, regression retained; not a formal closure
APPENDIX_A = {
    "EXT-A3-01": "script-bound threshold 5/5; real fit replay pending",
    "EXT-A3-02": "tab/newline flattened; spreadsheet behaviour pending",
    "EXT-A3-04": "all displayed panels in generated code; native replay pending",
    "EXT-A3-05": "Welch pairwise labels and direction distinct",
    "EXT-A3-06": "incompatible identity suppresses AIC/BIC deltas",
    "EXT-A3-08": "mock two-group routes correct; native fit pending",
    "EXT-A4-02": "right-closed boundary counts",
    "EXT-A4-03": "distinct codes retained",
    "EXT-A4-04": "row-level outliers and consent; GUI clipboard pending",
    "EXT-A4-05": "opposite event identities differ; native screening and GUI pending",
    "EXT-A4-06": "duplicate / incomplete screening refused",
    "EXT-A4-08": "historical survey reports render 12 styles/levels; native fit pending",
    "EXT-A4-09": "TOST p, matched 90% CI, decision in main output",
    "EXT-A4-10": "no ordinal signed-rank recommendation (614 paths)",
    "EXT-A4-11": "paired / one-sample survey comparison unsupported",
    "EXT-A4-12": "one-sided finite bound retained; full new-fit combinations pending",
    "EXT-A4-13": "one-factor plots explain group means",
    "EXT-A4-14": "failed export cleaned; Windows crash cleanup pending",
    "EXT-A4-15": "malformed protocol refused (POSIX synthetic)",
    "EXT-A4-16": "snapshot guard; live GUI save pending",
    "EXT-A4-17": "cleanup keeps one generation; live GUI pending",
    "EXT-A4-18": "altered renderer record refused; native rendering pending",
    "EXT-A4-19": "presentation copy neutralized; clipboard GUI pending",
    "EXT-A4-20": "replay script and self-check; native R replay pending",
}

# alpha.5 records whose status / notes this release changes: (status, category, rationale, note)
UPDATE = {
    "EXT-A4-07": (FIX, FPV, "Reopened P1 corrected again: a missing script fingerprint is unverifiable, complete "
                  "fit/data/row/plot/sample binding required everywhere.",
                  f"alpha.6: core/binding.verify_result requires the present exact script hash and complete binding; "
                  f"new sample_metadata / verify_result(sample=); export/historical refuses a missing hash; AMD Visualize "
                  f"Model uses only a verified stored analysis; Studio (viz/binding, viz/tables) requires n, row "
                  f"fingerprint, fit identity and partition. {TA}::test_ext_a4_07_*; {TB}::test_ext_a4_07_*; adapter "
                  f"ATA-209; {NOTES.format('A')}, {NOTES.format('B')}"),
    "EXT-A3-03": (FIX, FPV, "Partial finding completed: estimates, bounds, interval status, exposure values and fit "
                  "identity verified; covariance PSD/symmetric/finite with a derived roundoff tolerance.",
                  f"alpha.6: analysis/plots.verify_report, covariance_problems, derived_variance; tenfold exposure "
                  f"refused; no clamping. {TB}::test_ext_a3_03_*; {NOTES.format('B')}. Consequence: pre-alpha.6 "
                  "multi-predictor Poisson/NB2 results with exposure are no longer drawn (values not verifiable)."),
    "EXT-A3-07": (FIX, FPV, "Partial finding completed: every Research Design path refuses invalid / Boolean / "
                  "fractional / non-finite / huge inputs before engines.",
                  f"alpha.6: design/power.py _finite/_whole/_n_at; r_code validates. {TD} test_ext_a3_07_*; "
                  f"{NOTES.format('D')}"),
    "EXT-A4-01": (FIX, FPV, "Partial finding completed: exact complete roster per layer (series, facet, position, "
                  "interval pairing, nullability).",
                  f"alpha.6: viz/payload.check, viz/render.verify_layers (ggplot2 + base). {TB}::test_ext_a4_01_*"),
}

def R(i, sev, summ, corr, tests, cat, why, notes="", status=FIX, origin=None):
    return {"id": i, "severity": sev, "origin": origin or f"{DIR} §2", "summary": summ, "correction": corr,
            "regression_tests": tests, "status": status, "disposition_source": DIR, "notes": notes,
            "alpha6_category": cat, "alpha6_rationale": why}

NEW = [
    R("EXT-A4-21", "P2", "Partition / fold rosters not verified (membership, duplicates, empty parts, overlap, "
      "chronology, bootstrap multiplicity, training-only fitting, failed-fold accounting).",
      "discovery/partition.py (stable check ids) verifies planned and ACTUAL R rosters for AMD validation and the "
      "Validation workspace before results are accepted; partition_identity recorded only from a verified roster.",
      f"{TC}::test_ext_a4_21_*; {TI}::test_a6_i03_*", FPV,
      "Verifier + mutation tests (each fails on its own check) and valid controls; no fitted leakage found.",
      "Found and fixed A6-D01, A6-D02. Linked: REQ-05, REQ-11. " + NOTES.format("C")),
    R("EXT-A5-01", "P2", "Multi-model comparison treated same row IDs as same data.",
      "viz/multi.comparability: data content and view identity, rows, response coding, estimand, grid, scale and "
      "interval level must match; different-data comparisons refused (never overlaid).",
      f"{TB}::test_ext_a5_01_*, test_req_08_*", FPV,
      "Refusal chosen over disclosed different-data overlay (no approved contract for the latter).",
      "Linked: REQ-08. Owner decision offered: labelled side-by-side different-data view. " + NOTES.format("B")),
    R("EXT-A5-02", "P2", "Prediction-grid inputs/outputs not validated (non-finite / overflow contrasts; edited outputs "
      "validated by reproducing the old grid).",
      "viz/predict.py + viz/design.py: requests validated before R; every R output checked against an independent "
      "Python recomputation (fit, interval, marginal, contrast, covariance, scale, exposure).",
      f"{TB}::test_ext_a5_02_*, test_req_10_*", FPV, "Malformed-response and edited-output cases refused natively.",
      "Linked: REQ-10. " + NOTES.format("B")),
    R("EXT-A5-03", "P2", "Typed prediction-interval status/review changed the 0.9 layout without a schema increment.",
      "Typed schema sx-typed-result/0.10-provisional (pinned per-kind layout fingerprints); exact 0.9 reader for the "
      "two genuine 0.9 layouts; mismatching layouts refused; genuine current-fit fixtures.",
      f"{TA}::test_ext_a5_03_*", FPV, "AUD18-01 versioning rule applied; historical records immutable.",
      NOTES.format("A")),
    R("EXT-A5-04", "P2", "ANOVA reports lacked group-level analysed n, observed mean and SD.",
      "values.group_descriptives from the analysed complete cases in R (n, mean, SD, SE, t CI) for one-way, factorial "
      "(per factor and cell) and ANCOVA; shown first (unheaded block), xlsx sheet, docx section, report; Welch table "
      "gains se/ci columns after its frozen columns.",
      f"{TD} test_ext_a5_04_*", FPV, "Frozen ATA-003/101/102/113 inventories unchanged (asserted).",
      "Coverage gap: repeated-measures / mixed ANOVA have no observed cell descriptives. " + NOTES.format("D")),
    R("EXT-A5-05", "P2", "At logical 1536x864 the result pane was severely compressed.",
      "gui/widgets/layout.PanelSplit on 12 pages: collapsible list/options panes, result pane minimum, View/Go menus, "
      "toggles (Ctrl+B, Ctrl+Shift+O, Ctrl+Shift+M), wrapping action rows, word-boundary wrapping; window minimum "
      "1070x572.",
      f"{TE}::test_ext_a5_05_*", FPV,
      "Offscreen geometry tests fail on alpha.5 at six sizes and pass now; real display / physical DPI not tested here.",
      "Coverage gap: physical 100/125/150 % DPI and screen reader (owner computer). " + NOTES.format("E")),
    R("EXT-A5-06", "P2", "Native self-test export failed with [Errno 2] at a ~284-character path.",
      "Confirmed product limit (LongPathsEnabled = 0): export/bundle.py refuses before writing with PathTooLongError "
      "(needed length, limit, longest usable folder); no partial output; machine policy untouched; self-test prints "
      "destination and longest path lengths.",
      f"{TA}::test_ext_a5_06_*", FPV, "Measured boundary: folder 143 exports, 144 refused; earlier raw errors at 170+.",
      "Suspected -> confirmed (product, not harness). " + NOTES.format("A")),
    R("EXT-A5-07", "P2", "ATA v0.5.0 blocked: exact historical R package lock enforced on the candidate (157 vs 144).",
      "Adapter 0.6.0 / ATA-CONTRACT-1.6.0: --candidate-runtime with hash-pinned approved additions (13) and full "
      "candidate inventory (8844 files, 157 packages, R identity); Alpha.2 anchors and historical locks unchanged; "
      "GUI routes for ATA-201..205, 207..209; flexplot cases ATA-207/208; strict binding ATA-209.",
      f"{TF}::test_ext_a5_07_*; qa/ata_adapter/tests", FPV,
      "Negative controls: wrong package/version, extras, altered files/lock/trust files, candidate identity, "
      "missing evidence, interrupted run, legacy replay.",
      "ATA-206 is A1-only (no page route). " + NOTES.format("F")),
    R("A6-D01", "P3", "Forecast validation with rows lacking a time value planned a part 'time:fold-1' that R never "
      "ran (the run then failed).", "Rows without time are excluded from the forecast plan.",
      f"{TC}::test_ext_a4_21_forecast_chronology_and_missing_time_rows", FPV,
      "Found by the EXT-A4-21 verifier; red on alpha.5.", "Pre-existing. Linked: EXT-A4-21.",
      origin="alpha.6 development (workstream C)"),
    R("A6-D02", "P2", "In R, a row without a planned fold (NA) was silently in every training part of an unordered "
      "split.", "Such a row is now in no part; the roster verifier rejects any unplanned training row.",
      f"{TC}::test_ext_a4_21_*", FPV, "Found by the EXT-A4-21 actual-roster check.",
      "Pre-existing. Linked: EXT-A4-21.", origin="alpha.6 development (workstream C)"),
    R("A6-I01", "P3", "viz.render / viz.export raised KeyError 'formula' for flexplot on a fitted payload (only the "
      "Studio's engine check refused it).", "render.engine_refusal: controlled per-class refusal in script / render / "
      "export, before any staging folder.", f"{TI}::test_a6_i01_*", FPV, "Red on the merged tree before the fix.",
      "Found by the adapter work (workstream F). Linked: REQ-07.", origin="alpha.6 integration"),
    R("A6-I02", "P3", "The lm fitted-line panel title showed the internal alias ('Fitted relationship: v002').",
      "Title maps the alias to the variable name.", f"{TI}::test_a6_i02_*", FPV, "Red before the fix.",
      "Found by workstream F.", origin="alpha.6 integration"),
    R("A6-I03", "P2", "The Studio table helper accepted a validation result whose actual roster failed verification "
      "(it checked only its own partition fingerprint).", "viz/binding.table_sample_problems requires "
      "partition.verified and the matching partition_identity.", f"{TI}::test_a6_i03_*", FPV,
      "Integration of EXT-A4-21 with REQ-11.", "Linked: EXT-A4-21, EXT-A4-07, REQ-11.", origin="alpha.6 integration"),
    R("A6-XPLAT", "P3", "Historical typed records: 48/135 refused on Linux from last-bit differences of C-library "
      "log10 / atanh (all accepted on Windows).", "From typed schema 0.10 these values come from core/typed_math "
      "(Python decimal; identical bits on every platform); records 0.9 and older keep exact re-derivation.",
      f"{TA}::test_xplat_*", OPEN, "Fixed for 0.10 records; 0.9 and older verify only on Windows x64 (supported "
      "runtime). No tolerance added, no schema weakened.", "Owner: accept Windows-x64 scope for historical records. "
      + NOTES.format("A"), status="OPEN", origin=f"{DIR} §5"),
]

def categorize(r):
    """alpha6_category / rationale of a carried-forward record."""
    i, st = r["id"], r["status"]
    if i in UPDATE:
        return UPDATE[i][1], UPDATE[i][2]
    if i in APPENDIX_A:
        return FPV, "Favourable corrective evidence (directive Appendix A): " + APPENDIX_A[i] + "; regression retained."
    if i == "AUD23-04":
        return FPV, "Owner decision 2 implemented: sanitized public derivatives (docs/v1.3.6/acceptance/" \
                    "PUBLIC_DERIVATIVE_NOTE.md); originals kept privately."
    if i == "AUD23-05":
        return GAP, "Performance column not measured by the developer; independent environment."
    if st == "OPEN":
        return OPEN, "Open since alpha.3 re-audit; not addressed in this release."
    if st == "ACCEPTED_DECISION":
        return DEC, "Owner-approved convention (directive §5)."
    if st == "CLOSED":
        return FPV, "Closed by developer / internal audit with regression tests retained; Alpha.3-5 are not " \
                    "formally accepted, so independent verification is still pending."
    return FPV, "Corrected with a developer regression test; independent verification pending."

EXTRA_UPDATES = {
    "AUD19-04": "alpha.6 (owner decision 4): centred numeric time is the default for NEW non-transferred quadratic "
                "fits in the Mixed page; API / stored / transferred specs keep their recorded value (raw by default). "
                f"{TD} test_aud19_04_*",
    "AUD23-04": "alpha.6 (owner decision 2): tests/fixtures/v1_0_project.sxp replaced by its sanitized derivative "
                "(b8d8fbc0...); v1.3.6 acceptance zip replaced by ...033106.public-1.zip (bb0a2f3c...); mapping and "
                f"originals private. {TA}::test_aud23_04_*",
    "A4-L01": "alpha.6: adapter 0.6.0 expects 1.4.0-alpha.6.",
}

FIELDS = ["id", "severity", "origin", "summary", "correction", "regression_tests", "status", "disposition_source",
          "notes", "alpha6_category", "alpha6_rationale"]

CAP_UPDATE = {
    "C-01": ("IMPLEMENTED", "REQ-01: Poisson, NB2, quasi-Poisson, Gamma AMD (single-level); alpha.6: exposure offsets "
             "for Poisson / NB2 / quasi-Poisson (positive finite, refused if missing), transferred to the full analysis "
             "(identity verified). Refused: exposure for Gamma / Gaussian / longitudinal searches."),
    "C-06": ("IMPLEMENTED (rank)", "REQ-04: svyranktest (Wilcoxon / van der Waerden / median); alpha.6: typed record "
             "values.rank_test, capability ids (RANK_CAPABILITIES; JKn/Fay refused); C56 teaching supplement "
             "TRL-rev1-S1 (owner decision 3)."),
    "C-08": ("IMPLEMENTED (expanded; verified partitions)", "REQ-05: family metrics, failure accounting, forecasts; "
             "alpha.6: verified planned + actual rosters (EXT-A4-21). Refused with ids: amd.validation.family."
             "ordinal / multinomial / glmm / clmm, amd.validation.mmrm, amd.validation.survey, quasi/GEE AIC rules."),
    "D-01": ("IMPLEMENTED", "REQ-06: favourites, recents (now persisted and project-isolated), list choice remembered, "
             "keyboard / accessible names; isolated profiles (--profile / STATEXPLORE_PROFILE_DIR)."),
    "D-02": ("IMPLEMENTED (raw); fitted unsupported by approved contract", "REQ-07: raw flexplot routes verified "
             "(adapter ATA-207/208); fitted flexplot refused per class in Studio AND API (A6-I01); ggplot2/base draw "
             "the verified payload."),
    "D-07": ("IMPLEMENTED (line/band, estimates, one-factor group means)", "REQ-08 / EXT-A5-01: exact data/view, rows, "
             "response, estimand, grid, scale and level identity; different-data comparisons refused."),
    "D-09": ("IMPLEMENTED", "REQ-09: view-only zoom / pan / tooltips; tooltips off when drawn layers fail verification; "
             "not flexplot. Real-display check pending."),
    "D-10": ("IMPLEMENTED (single-level lm / glm, identity / log / logit)", "REQ-10: several predictors, factors, raw "
             "polynomials, interactions; conditional / standardized targets, factor contrasts, slopes, exposure; "
             "delta-method SEs checked against an independent recomputation. Refused (PRED-*): mixed / GEE, class "
             "probabilities, ANOVA cell means, survey, splines, other links, prediction intervals."),
    "D-15": ("IMPLEMENTED", "REQ-11: survey / validation summaries bound to sample identity and the verified partition; "
             "per-row vs metric labelled."),
    "REQ-12": ("IMPLEMENTED", "Owner decision 5: >= 5 expected events and non-events per group at null AND alternative "
               "(heuristic); actual counts, normal-approximation warning, direction, calibration note; refused outside."),
    "REQ-TOST-POWER": ("IMPLEMENTED (reference-verified, conditional)", "Owner decision 1: design/equivalence.py — "
                       "one-sample, paired, two-group pooled TOST (joint rejection) and noninferiority (shifted-null "
                       "noncentral t); minimal n with preceding-n check; external reference campaign A6-MEQ-1 "
                       "(PowerTOST 1.5-7, TOSTER 0.8.6, separate library): max |dev| 4.2e-10 TOST, 5.9e-13 NI, 19/19 "
                       "minimal n. tests/fixtures/a6/mean_equiv_power."),
}
CAP_NEW = [
    ("AUD19-04-DEFAULT", "Centred polynomial time default for new quadratic fits", "IMPLEMENTED",
     "gui/pages/mixed.py", f"{TD} test_aud19_04_*", "Owner decision 4; transfers/historical keep their spec."),
    ("ANOVA-GROUPS", "ANOVA group-level descriptives (EXT-A5-04)", "IMPLEMENTED", "analysis/builders.py",
     f"{TD} test_ext_a5_04_*", "Not for repeated-measures / mixed ANOVA (coverage gap)."),
    ("GUI-RESPONSIVE", "Responsive panels (EXT-A5-05)", "IMPLEMENTED", "gui/widgets/layout.py, gui/main_window.py",
     f"{TE}::test_ext_a5_05_*", "Physical DPI pending."),
    ("PROFILE", "Isolated profile for side-by-side install / upgrade / rollback", "IMPLEMENTED", "core/profile.py, "
     "gui/settings.py", f"{TE}::test_profile_*", "docs/v1.4.0-alpha.6/UPGRADE_AND_ROLLBACK.md"),
    ("ATA-0.6.0", "Testing adapter for alpha.6 (ATA-CONTRACT-1.6.0, candidate runtime inventory, ATA-207..209, GUI "
     "routes)", "IMPLEMENTED", "qa/ata_adapter", "qa/ata_adapter/tests", "ATA-206 A1 only."),
    ("KIT-A6", "Acceptance kit SX-ACC-1.4.0a6-1 (209 checks + case A6, 23 checks = 232)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_a6.py", TF, "A6 red controls: tests/test_a6_ata.py."),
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
            if r["id"] == "AUD23-04":
                r["status"] = FIX
        r["alpha6_category"], r["alpha6_rationale"] = categorize(r)
    have = {r["id"] for r in rows}
    for t in NEW:
        assert t["id"] not in have, t["id"]
        rows.append(t)
    ext = [r for r in rows if r["id"].startswith("EXT-")]
    assert len(ext) == 36, len(ext)
    assert all(r["alpha6_category"] for r in rows)
    with (HERE / "defect_register_v1.4.0-alpha.6.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    cap = list(csv.DictReader(OLDCAP.open(encoding="utf-8", newline="")))
    for r in cap:
        if r["id"] in CAP_UPDATE:
            r["status"], r["notes"] = CAP_UPDATE[r["id"]]
    cf = list(cap[0].keys())
    cap += [dict(zip(cf, t)) for t in CAP_NEW]
    with (HERE / "capability_register_v1.4.0-alpha.6.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cf, lineterminator="\n")
        w.writeheader()
        w.writerows(cap)
    from collections import Counter
    print(f"defects: {n_old} carried + {len(NEW)} new = {len(rows)} ({len(ext)} EXT); capabilities {len(cap)}")
    print(Counter(r["alpha6_category"] for r in rows))

if __name__ == "__main__":
    main()
