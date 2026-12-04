"""Builds the alpha.5 defect and capability registers (run from the repository root:
python docs/v1.4.0-alpha.5/make_registers.py). Every alpha.4 row is carried forward unchanged except where this
release changes its status (UPDATE); the 28 external Alpha.4 review findings (directive rev 1, 2026-12-03) and the
alpha.5 development defects are appended; overlapping findings are LINKED (notes), never merged or deleted."""
import csv
import pathlib

HERE = pathlib.Path(__file__).parent
OLD = HERE.parent / "v1.4.0-alpha.4" / "defect_register_v1.4.0-alpha.4.csv"
OLDCAP = HERE.parent / "v1.4.0-alpha.4" / "capability_register_v1.4.0-alpha.4.csv"
DIR = "Alpha.4 consolidated correction directive rev 1 (2026-12-03), external review of build 38c1dfe"
FIX = "CORRECTED_PENDING_VERIFICATION"     # corrected + developer red/green test; independent verification pending
A, V, S, T, I, X = ("tests/test_a5_integrity.py", "tests/test_a5_viz.py", "tests/test_a5_screen.py",
                    "tests/test_a5_teach.py", "tests/test_a5_integration.py", "tests/test_a5_acceptance.py")

UPDATE = {
    "AUD10-06": (FIX, DIR + " §5", "Completed: separate effect-size table (analysis/effect_table.py) displayed with every "
                 "result with typed effects and exported (xlsx sheet, docx/PDF section) with eta^2 noncentral-F interval "
                 "definition, method, level and sidedness; ATA-003 inventory unchanged; annex A review of the 13 "
                 "unavailable intervals in WSD_SCOPE_NOTES.md §2 (none mandatory; each typed unavailable with reason). "
                 f"{T}::test_AUD10_06_*"),
    "AUD10-07": (FIX, DIR + " §5", "Completed beyond labelling: prediction intervals carry the residual/design screens "
                 "of their own fit; unsupported families refused. " + f"{T}::test_AUD10_07_*"),
    "AUD19-04": (FIX, DIR + " §5", "Centred ordinary polynomial time option (MixedSpec.centre_time): saved centre, "
                 "hierarchy, original-scale predictions; default raw (historical identities); raw results keep "
                 f"withholding. {T}::test_AUD19_04_*"),
    "AUD21-02": (FIX, DIR + " §5", "Neutral 'Typed record unavailable (<cause>)' wording with distinct causes "
                 "(program_defect / historical_data_identity / not_typeable), provenance and history column. "
                 f"{A}::test_aud21_02_*"),
    "F-04": ("ACCEPTED_DECISION", DIR + " §5", "Retained: IRLS epsilon 1e-11 / maxit 200 and 30 matched key-specific "
             f"tolerance bounds; guard test {T}::test_F_04_*"),
    "QUAL-04": ("CLOSED", DIR + " §5", "Retained narrowly (R/unins000.dat / .exe only); guard test "
                f"{T}::test_QUAL_04_*"),
    "OWNER-DQ-01": (FIX, DIR + " §5", "One shared spreadsheet-safe writer (export/safe_text: cell_text / tsv_text / "
                    "csv_text) for every clipboard and presentation-CSV path, protection on by default; replay data "
                    "lossless. Linked: EXT-A3-02, EXT-A4-19."),
    "OWNER-DQ-02": (FIX, DIR + " §5", "Alphabetical order only as nominal display fallback; declared chronology kept; "
                    "order-based structures require a declared order; no spacing from text. "
                    f"{T}::test_OWNER_DQ_02_*"),
    "AUD22-01": (FIX, DIR + " §2 (EXT-A3-01)", "Withholding threshold now bound to the fit's own executed script "
                 "(plots.fit_threshold). Linked: EXT-A3-01."),
    "AUD22-06": (FIX, DIR + " §5", "Public derivatives sanitized, originals kept private: docs/a5/"
                 "PRIVACY_AND_EVIDENCE_HYGIENE.md; build privacy scan extended (AUD23-02)."),
    "AUD23-01": (FIX, DIR, f"tools/sanitize_evidence.py: XML-valid REDACTED-* placeholders (26 files); v1.3.4 hash lines "
                 f"re-issued with originals in REDACTION_NOTE.md. {A}::test_aud23_01_*"),
    "AUD23-02": (FIX, DIR, "packaging/build.py privacy scan: escaped / percent / JSON forms in UTF-8, UTF-16-LE/BE, "
                 f"zip / gzip / bzip2 / xz / zlib members; --release-only scans dist and the zip. {A}::test_aud23_02_*"),
    "AUD23-04": ("OPEN_OWNER_DECISION", DIR, "Documented in docs/a5/PRIVACY_AND_EVIDENCE_HYGIENE.md; owner to choose: "
                 "accept, or regenerate / sanitize tests/fixtures/v1_0_project.sxp and the nested v1.3.6 acceptance zip "
                 "(no history rewrite)."),
    "A4-L01": ("CLOSED", DIR + " §6", "ATA adapter 0.5.0 expects 1.4.0-alpha.5 in candidate / frozen modes "
               "(CANDIDATE_RULE); historical archives replay under their own rule."),
}

def R(i, sev, sec, summ, corr, tests, notes="", status=FIX):
    return (i, sev, f"{DIR} §{sec}", summ, corr, tests, status, DIR, notes)

NEW = [
    R("EXT-A4-03", "P1", 1, "Distinct category codes sharing a display label were pooled (means 1.5 and 11 -> 6.25).",
      "Studio payload labels = de-duplicated R factor levels (codegen.level_labels); residual clash refused.",
      f"{V}::test_ext_a4_03_*; adapter ATA-203; kit A5"),
    R("EXT-A4-07", "P1", 1, "Fit / sample / result binding not verified before Studio rendering, transfer and export.",
      "core/binding.verify_result (verified / mismatch / unverifiable) used by export, Visualize Model and the Studio "
      "(viz/binding: exact result id, rows, n, plot-data verification).", f"{A}::test_ext_a4_07_*; {V}::test_ext_a4_07_*; "
      "adapter ATA-205", "Historical results without a binding are refused in the Studio (still load)."),
    R("EXT-A4-16", "P1", 1, "Plots, saved settings and exports not bound to one completed snapshot; stale jobs survived.",
      "Studio snapshot (project token, data id, settings, payload / presentation ids); stale export/save refused; "
      "generation bump on project/data change.", f"{V}::test_ext_a4_16_17_*", "Real-display GUI confirmation pending."),
    R("EXT-A3-02", "P1", 1, "Embedded tab / newline / CR created unprotected spreadsheet cells in clipboard tables.",
      "Shared writer export/safe_text (flattened TSV cells, RFC 4180 CSV incl. lone CR, protection after leading "
      "white space, exact numbers, -inf protected).", f"{A}::test_ext_a3_02_*", "Linked: OWNER-DQ-01, EXT-A4-19."),
    R("EXT-A4-04", "P1", 1, "Row-level plot outputs (outliers, embedded flexplot replay data) without consent.",
      "row_level_layers / extreme_value_layers; disclosure of actual content; flexplot data in a separate consented "
      "file; copy confirmation.", f"{V}::test_ext_a4_04_*; adapter ATA-203 consent refusal"),
    R("EXT-A4-14", "P1", 1, "Sensitive staging files left after failed / cancelled exports.",
      "bundle.remove_tree with verification + CleanupError; staged_folder helper; Studio exports staged in a hidden "
      "folder and renamed only when verified.", f"{A}::test_ext_a4_14_*; {V}::test_ext_a4_14_*",
      "A process killed mid-export leaves a marked .incomplete / .partial folder (listed by stale_staging)."),
    R("EXT-A4-11", "P1", 1, "Assistant ignored survey pairing / design and one-sample reference intent.",
      "Ruleset c07-2: survey comparisons ask groups and dependence; paired survey and clustered one-sample refused "
      "with reasons; eligibility_problems over all 614 leaves.", f"{S}::test_ext_a4_11_*; adapter ATA-202"),
    R("EXT-A3-08", "P2", 1, "Two groups selected from a larger dataset: analysed rows / exclusions not recorded.",
      "sample_flow(groups=...) records chosen groups, excluded groups and analysed rows (t, rank, margin tests).",
      f"{A}::test_ext_a3_08_*"),
    R("EXT-A3-06", "P2", 1, "AIC/BIC deltas shown for incompatible or missing identities.",
      "analysis/ic_compat: response, rows, coding, likelihood, offset must be recorded and identical; else blank + "
      "reason (approach / mixed comparisons, AMD ranking).", f"{A}::test_ext_a3_06_*"),
    R("EXT-A4-05", "P2", 1, "Screening hypotheses not distinguished by event, reference, direction, design.",
      "Hypothesis identity + h2 ids; family id fam-v2 from ordered hypothesis ids, adjustment, sample, sidedness, "
      "design; run identity.", f"{S}::test_ext_a4_05_*; adapter ATA-201"),
    R("EXT-A4-06", "P2", 1, "Duplicate / incomplete screening records accepted before adjustment.",
      "Duplicates refuse the run; row_problem() method-specific completeness; INCOMPLETE policy with m_planned / "
      "m_valid; validate_record for stored records.", f"{S}::test_ext_a4_06_*; adapter ATA-201"),
    R("EXT-A3-01", "P2", 2, "Band-withholding thresholds granted legacy exemptions via metadata edits.",
      "plots.fit_threshold reads the threshold from the fit's own script; stored cond_max must match.",
      f"{V}::test_ext_a3_01_*; tests/test_alpha3_audit20.py (exploit assertion corrected)", "Linked: AUD22-01."),
    R("EXT-A3-03", "P2", 2, "Ordinary plot means, intervals, covariance, exposure, identity not verified.",
      "Plot data stores vcov, quantile df, grid design; verifier recomputes bands, checks covariance / SE, exposure, "
      "group intervals, required values.", f"{V}::test_ext_a3_03_*"),
    R("EXT-A4-01", "P2", 2, "Layer verification compared independent column multisets.",
      "Complete (panel, series, coordinates) tuples per layer; extra / missing / duplicate / hidden layers reported.",
      f"{V}::test_ext_a4_01_*; adapter ATA-203/204"),
    R("EXT-A4-18", "P2", 2, "Exported renderer output not numerically verified.",
      "Export verifies the exported render's layers, payload id and data SHA-256; failure leaves nothing.",
      f"{V}::test_ext_a4_18_*; adapter ATA-203"),
    R("EXT-A3-04", "P2", 2, "Generated R visualization code missed panels (ANOVA, paired, longitudinal).",
      "One section per displayed panel (9 types); unavailable panels listed with reasons.", f"{V}::test_ext_a3_04_*",
      "Longitudinal panel code not replay-tested by the developer."),
    R("EXT-A4-02", "P2", 2, "Histogram bins (left-closed) disagreed with the 'right-closed' explanation.",
      "Right-closed bins as R hist() (first bin closed); closure stated.", f"{V}::test_ext_a4_02_*; adapter ATA-203"),
    R("EXT-A4-19", "P2", 2, "Studio CSV cells not spreadsheet-safe; replay data not distinguished.",
      "Exact replay CSVs labelled; optional protected spreadsheet copy via the shared writer.", f"{V}::test_ext_a4_19_*",
      "Linked: OWNER-DQ-01, EXT-A3-02."),
    R("EXT-A4-17", "P2", 2, "Unbounded Studio preview storage.",
      "One preview folder per drawing on screen; deleted on failure, supersession, project/data change and exit.",
      f"{V}::test_ext_a4_16_17_*", "Preview folders of a crashed session are not swept."),
    R("EXT-A3-05", "P2", 3, "Welch pairwise teaching reports did not name both groups / direction.",
      "Reports name groups, contrast direction, interval and multiplicity.", f"{T}::test_EXT_A3_05_*"),
    R("EXT-A4-08", "P2", 3, "Survey reports crashed on list-form variable metadata.",
      "List-form inputs handled; every level x style rendered for every result kind.", f"{T}::test_EXT_A4_08_*"),
    R("EXT-A4-09", "P2", 3, "TOST primary text lacked margins, component tests, max p, matching CI, conclusion.",
      "TOST / noninferiority primary statements complete; conventional difference test distinguished.",
      f"{T}::test_EXT_A4_09_*"),
    R("EXT-A4-10", "P2", 3, "Assistant recommended paired signed-rank for ordinal inputs.",
      "Paired ordinal -> sign test; registry eligibility check over all leaves.", f"{S}::test_ext_a4_10_*; adapter ATA-202"),
    R("EXT-A4-12", "P2", 3, "One-sided interval bounds / direction / level lost in some styles.",
      "Bounds, direction and level preserved in every style.", f"{T}::test_EXT_A4_12_*"),
    R("EXT-A4-13", "P2", 3, "One-factor plots described nonexistent interactions / series.",
      "teach.tailored builds text from the drawn layers.", f"{V}::test_ext_a4_13_*"),
    R("EXT-A3-07", "P2", 3, "Research Design accepted fractional / Boolean dimensions, crashed on overflow.",
      "Controlled validation messages for type, fraction, Boolean, overflow.", f"{T}::test_EXT_A3_07_*"),
    R("EXT-A4-20", "P2", 3, "Research Design R code did not reproduce power, counts, MDE, curves.",
      "Generated R replays power, counts, MDE and the displayed curve with a self-check.", f"{T}::test_EXT_A4_20_*"),
    R("EXT-A4-15", "P2", 3, "Malformed worker messages hung requests / could deliver stale results.",
      "Fault markers, shape validation, RProtocolError + worker restart, nonce request ids, 256 MiB line bound.",
      f"{A}::test_ext_a4_15_*"),
    ("A5-D01", "P2", "Alpha.5 integration (found by workstream regression batch)",
     "An AMD validation chunk's hard fit cap persisted in the shared R session: later ordinary mixed fits in the same "
     "session failed with 'fit budget reached'.", "Chunk wrapped in tryCatch(finally = sx_budget_reset()).",
     f"{I}::test_a5_d01_*", "CLOSED", "Developer (pre-existing since v1.3.5 validation-3)", "Red on the merged tree before "
     "the fix, green after."),
    ("A5-D02", "P2", "Alpha.5 development (reported by workstream D)", "Cronbach's alpha with ordinal (labelled) items "
     "failed in R ('non-numeric argument to binary operator'); nominal items were not refused.",
     "Ordinal / binary items are scored by their numeric codes (explicit label -> code map); nominal and text-coded items "
     "are refused before R (AnalysisSpec.check).", f"{I}::test_a5_d02_*", "CLOSED", "Developer (pre-existing)",
     "Red before the fix (R error), green after; oracle: Cronbach's formula on the codes."),
]
FIELDS = ["id", "severity", "origin", "summary", "correction", "regression_tests", "status", "disposition_source", "notes"]

CAP_UPDATE = {
    "C-01": ("IMPLEMENTED", "REQ-01: Poisson, NB2, quasi-Poisson, Gamma AMD families (single-level) with quasi "
             "restrictions (no AIC/BIC/LR ranking; deviance F); longitudinal GLM searches refused."),
    "C-04": ("IMPLEMENTED", "REQ-02: count screening (declared) and design-adjusted survey screening (Taylor / "
             "replicate except JKn/Fay)."),
    "C-05": ("IMPLEMENTED", "REQ-03: BY and Bonferroni also in AMD, with family ids."),
    "C-06": ("IMPLEMENTED (rank)", "REQ-04: survey rank test (svyranktest; Wilcoxon / van der Waerden / median scores); "
             "unsupported: paired, calibrated / PPS, JKn/Fay, one-sided tests and CIs (RANK_UNSUPPORTED)."),
    "C-07": ("IMPLEMENTED", "Ruleset c07-2 (614 paths), eligibility check over all leaves."),
    "C-08": ("IMPLEMENTED (expanded)", "REQ-05: family metrics (count / Gamma deviance), failure accounting, "
             "time-ordered forecast splits (GUI + API); not: survey-aware validation, ordinal / multinomial / glmm."),
    "C-10": ("IMPLEMENTED", "Screening -> Discovery, Assistant -> pages, AMD -> Studio, Survey / Validation -> Studio."),
    "D-01": ("IMPLEMENTED", "REQ-06: favourites, recent plots, keyboard navigation, accessible names."),
    "D-02": ("IMPLEMENTED (raw); fitted refused", "REQ-07: raw flexplot routes numerically verified; fitted flexplot "
             "refused per class with reasons (it would refit)."),
    "D-07": ("IMPLEMENTED (line/band panels)", "REQ-08: Compare models for exact-identity line/band panels."),
    "D-09": ("IMPLEMENTED", "REQ-09: zoom / pan / tooltips (view-only; ggplot2 and base; not flexplot)."),
    "D-10": ("IMPLEMENTED (one linear numeric predictor)", "REQ-10: editable grids, marginal effect, contrasts, "
             "exposure; other model shapes refused with reasons."),
    "D-15": ("IMPLEMENTED", "REQ-11: Survey and Validation -> Studio routes bound to result + table SHA-256."),
}
CAP_NEW = [
    ("REQ-12", "Proportion MDE for P04/P05", "IMPLEMENTED", "design/power.py (inversion of the app power function)",
     f"{T}::test_REQ_12_*", "Refused outside the validated approximation domain with a reason."),
    ("REQ-TOST-POWER", "Mean TOST / noninferiority power planning (conditional)", "NOT IMPLEMENTED (owner decision)",
     "-", "-", "No verified reference / package offline (WSD_SCOPE_NOTES.md §1); NI power via one-sided t design."),
    ("ATA-0.5.0", "Testing adapter for alpha.5 (ATA-CONTRACT-1.5.0, cases ATA-201..206)", "IMPLEMENTED",
     "qa/ata_adapter", "qa/ata_adapter/tests/test_x15.py", "A1 only for the C+D cases (no GUI route yet)."),
    ("KIT-A5", "Acceptance kit SX-ACC-1.4.0a5-1 case A5 (24 checks, 209 total)", "IMPLEMENTED",
     "src/statexplore/acceptance/cases_a5.py", X, ""),
]

def main():
    rows = list(csv.DictReader(OLD.open(encoding="utf-8", newline="")))
    n_old = len(rows)
    for r in rows:
        if r["id"] in UPDATE:
            st, src, note = UPDATE[r["id"]]
            r["status"], r["disposition_source"] = st, (r["disposition_source"] + " | " + src).strip(" |")
            r["notes"] = (r["notes"] + " | alpha.5: " + note).strip(" |")
    have = {r["id"] for r in rows}
    for t in NEW:
        assert t[0] not in have, t[0]
        rows.append(dict(zip(FIELDS, t)))
    ext = [r for r in rows if r["id"].startswith("EXT-")]
    assert len(ext) == 28, len(ext)
    with (HERE / "defect_register_v1.4.0-alpha.5.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    cap = list(csv.DictReader(OLDCAP.open(encoding="utf-8", newline="")))
    for r in cap:
        if r["id"] in CAP_UPDATE:
            r["status"], r["notes"] = CAP_UPDATE[r["id"]][0], CAP_UPDATE[r["id"]][1]
    cf = list(cap[0].keys())
    cap += [dict(zip(cf, t)) for t in CAP_NEW]
    with (HERE / "capability_register_v1.4.0-alpha.5.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cf, lineterminator="\n"); w.writeheader(); w.writerows(cap)
    print(f"defects: {n_old} carried + {len(NEW)} new = {len(rows)} (28 EXT); capabilities {len(cap)}")

if __name__ == "__main__":
    main()
