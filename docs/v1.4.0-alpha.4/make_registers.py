"""Builds the alpha.4 defect and capability registers (run from the repository root:
python docs/v1.4.0-alpha.4/make_registers.py). The defect register carries every alpha.3 row forward and records the
owner's 2026-12-03 dispositions; new alpha.4 rows are appended."""
import csv
import pathlib

HERE = pathlib.Path(__file__).parent
OLD = HERE.parent / "v1.4.0-alpha.3" / "defect_register_v1.4.0-alpha.3.csv"
OWNER = "Owner directive 2026-12-03 (C+D authorization): eight Alpha.3 recommendations approved; OWNER_DECISIONS_ALPHA3.md"
AUD23 = "ALPHA3_AUDIT23_REPORT.md (re-audit GO-with-fixes; closed)"

UPDATE = {
    "AUD10-06": ("ACCEPTED_DECISION", OWNER, "Disposition: the C05 eta^2 interval is shown with the one-way ANOVA result "
                 "(result view, outside the frozen ATA-003 tables; gui/result_view.eta2_interval_text); the other 13 "
                 "intervals stay typed 'unavailable' with reasons. Test: tests/test_a4_dispositions.py."),
    "AUD10-07": ("ACCEPTED_DECISION", OWNER, "Labelling of the prediction-interval assumptions suffices (no automatic check)."),
    "AUD19-04": ("ACCEPTED_DECISION", OWNER, "Keep raw polynomial time; intervals withheld above the conditioning threshold, "
                 "with the advice to centre / rescale time."),
    "AUD21-02": ("ACCEPTED_DECISION", OWNER, "Integrator decision ratified (neutral refusal note in both states)."),
    "F-04": ("ACCEPTED_DECISION", OWNER, "Integrator decision ratified (IRLS epsilon 1e-11, maxit 200)."),
    "OWNER-DQ-01": ("ACCEPTED_DECISION", OWNER, "Spreadsheet-formula prefix stays ON by default."),
    "OWNER-DQ-02": ("ACCEPTED_DECISION", OWNER, "Level order kept; a warning now states the default alphabetical order of "
                    "a text time variable (analysis/mixed.text_time_order_warning; tests/test_a4_dispositions.py)."),
    "QUAL-04": ("CLOSED", OWNER + "; " + AUD23, "Ratified by the owner."),
}
for k in ("AUD21-04", "AUD22-01", "AUD22-02", "AUD22-03", "AUD22-04", "AUD22-05", "AUD22-06"):
    UPDATE[k] = ("CLOSED", AUD23, "Re-audited by ALPHA3-AUD23.")

NEW = [
    ("AUD23-01", "P3", "ALPHA3-AUD23", "Redaction placeholder made 23 historical JUnit XML files invalid and broke 3 "
     "v1.3.4 hash entries.", "", "", "OPEN", "ALPHA3_AUDIT23_REPORT.md", "Consolidated for correction before beta "
     "(owner directive 2026-12-03: non-critical corrections may be consolidated)."),
    ("AUD23-02", "P3", "ALPHA3-AUD23", "Build privacy check misses escaped / compressed / UTF-16-BE forms and a "
     "--release-only bypass.", "", "", "OPEN", "ALPHA3_AUDIT23_REPORT.md", "Consolidated before beta. The alpha.4 "
     "artifacts were scanned with the existing check."),
    ("AUD23-03", "P3", "ALPHA3-AUD23", "Test gaps noted by the re-audit.", "", "", "OPEN", "ALPHA3_AUDIT23_REPORT.md",
     "Consolidated before beta."),
    ("AUD23-04", "P3", "ALPHA3-AUD23", "User-profile paths in two pinned binaries (tests/fixtures/v1_0_project.sxp, "
     "docs/v1.3.6/acceptance/*.zip).", "", "", "OPEN", "ALPHA3_AUDIT23_REPORT.md", "Owner chose no history rewrite."),
    ("AUD23-05", "P3", "ALPHA3-AUD23", "A4 performance column not measured on a pinned tree.", "", "", "OPEN",
     "ALPHA3_AUDIT23_REPORT.md", "Performance testing now owned by the independent test environment."),
    ("A4-D01", "P2", "Alpha.4 development (Studio layer verification)", "Numpy floats were written to the Studio "
     "plot-data table as 'np.float64(…)' text, so R read the display jitter as missing and drew undodged points.",
     "render._cell writes repr(float(v)); fitted jitter cast to float.", "tests/test_a4_viz.py: "
     "test_studio_generate_stale_rejection_and_open_result (layer check on a stored t-test result)", "CLOSED",
     "Developer (found by the D-14 layer verifier before release)", "Never released."),
    ("A4-D02", "P3", "Alpha.4 development", "Discovery resume did not refuse a reordered predictor list when the "
     "already-fitted candidates coincided (fit identity sorts predictors).", "DiscoveryRun.candidate_order recorded; "
     "order_problem() in compatibility(); searches saved before alpha.4 have no recorded order and are not checked.",
     "tests/test_a4_predictor_order.py", "CLOSED", "Developer", "C-02."),
    ("A4-D03", "P2", "Alpha.4 full suite (V134-017)", "The new Visualize Model button widened the Discovery action row: "
     "main-window minimum width 1375 px > 1366 px (simulated scaling 1 / 1.25 / 1.5 / 2 failed).", "Button moved to the "
     "ranking row; minimum width 1289 px.", "tests/test_v134_gui.py::test_simulated_display_scaling_layout", "CLOSED",
     "Developer", "Never released."),
    ("A4-L01", "N/A", "Alpha.4 limitation", "ATA adapter 0.4.5 expects candidate application version 1.4.0-alpha.3; "
     "an alpha.4 candidate run is reported as a version mismatch.", "", "", "OPEN_TEST_ENVIRONMENT",
     "Owner directive 2026-12-03 (independent testing environment owns ATA)", "Adapter contract unchanged; the test "
     "environment should set its candidate version (or the developer can release adapter 0.4.6 on request)."),
]
FIELDS = ["id", "severity", "origin", "summary", "correction", "regression_tests", "status", "disposition_source", "notes"]

rows = list(csv.DictReader(OLD.open(encoding="utf-8")))
for r in rows:
    if r["id"] in UPDATE:
        st, src, note = UPDATE[r["id"]]
        r["status"], r["disposition_source"] = st, src
        r["notes"] = (r["notes"] + " | " if r["notes"] else "") + "alpha.4: " + note
rows += [dict(zip(FIELDS, n)) for n in NEW]
with (HERE / "defect_register_v1.4.0-alpha.4.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, FIELDS)
    w.writeheader()
    w.writerows(rows)
open_p02 = [r["id"] for r in rows if r["severity"] in ("P0", "P1", "P2") and r["status"] not in ("CLOSED", "ACCEPTED_DECISION")]
print(len(rows), "defect rows; unresolved P0-P2:", open_p02 or "none")

CAP = [
    # id, title, status, where, tests, notes
    ("C-01", "AMD families (new GLM families in discovery)", "DEFERRED", "-", "-",
     "Discovery keeps Gaussian / binomial / ordinal / multinomial and longitudinal families. The four GLMs are available "
     "in the Analysis Builder (alpha.3) but not as AMD families."),
    ("C-02", "Ordered predictors, deterministic search", "IMPLEMENTED", "gui/pages/discovery.py (order controls, V134-013); "
     "discovery/engine.py candidate_order + order_problem", "tests/test_a4_predictor_order.py", "Order recorded per search; "
     "a changed order refuses resume."),
    ("C-03", "Rankings and exact transfer; Visualize Model", "IMPLEMENTED (transfer retained; Visualize Model new)",
     "gui/pages/discovery.py _visualize / stored_full_analysis", "tests/test_a4_viz.py::test_visualize_model_uses_the_stored_full_analysis",
     "Visualize Model opens the stored full analysis; if none, an explicit confirmed full analysis is created."),
    ("C-04", "Statistical Screening workspace", "IMPLEMENTED", "analysis/screening.py; gui/pages/screening.py",
     "tests/test_a4_screening.py", "Survey screening deferred; per-test or common sample; transfer = candidate list."),
    ("C-05", "Multiplicity BH / BY / Holm / Bonferroni / none (log domain)", "IMPLEMENTED (screening)",
     "analysis/multiplicity.py", "tests/test_a4_screening.py (vs R p.adjust and log-domain references)",
     "Discovery keeps BH / Holm; BY and Bonferroni not added to AMD."),
    ("C-06", "Survey", "RETAINED (no change)", "analysis/survey.py", "inherited", "No new survey routes in alpha.4."),
    ("C-07", "Guided Analysis Assistant", "IMPLEMENTED", "analysis/assistant.py (RULESET_VERSION c07-1); "
     "gui/pages/assistant.py", "tests/test_a4_assistant.py (588 paths, contradictions, unsupported, registry parity, "
     "offline)", "Never fits; opens the chosen analysis after confirmation."),
    ("C-08", "Validation", "RETAINED (no change)", "discovery/validate.py", "inherited", "Fixed-candidate and full-procedure "
     "validation as in alpha.3."),
    ("C-09", "Efficiency and search control", "RETAINED", "discovery/space.py, engine.py", "inherited", "Lazy enumeration "
     "and budgets unchanged."),
    ("C-10", "Integration", "PARTIAL", "Screening → Discovery, Assistant → pages, AMD → Studio", "GUI tests above", ""),
    ("D-01", "Studio workspace (raw / fitted / compare)", "IMPLEMENTED", "gui/pages/studio.py", "tests/test_a4_viz.py",
     "Favourites / keyboard navigation beyond Qt defaults not added."),
    ("D-02", "Offline flexplot", "IMPLEMENTED (raw exploratory routes)", "viz/engines.py, viz/render.py _flexplot; "
     "r/install_packages.R (pinned commit)", "test_flexplot_route_is_labelled_and_draws", "flexplot 0.27.0 bundled; "
     "visualize()/compare.fits()/added.plot() not used (fitted plots are drawn from stored payloads)."),
    ("D-03", "ggplot2 and Base R on the same payload", "IMPLEMENTED", "viz/render.py", "test_ggplot_and_base_draw_exactly_the_payload", ""),
    ("D-04", "Automatic engine selection", "IMPLEMENTED", "viz/engines.auto", "test_engines_compatibility_and_no_silent_fallback",
     "flexplot never auto-selected (its own summaries)."),
    ("D-05", "Manual override, no silent fallback", "IMPLEMENTED", "viz/engines.resolve", "same", ""),
    ("D-06", "Raw vs fitted contracts", "IMPLEMENTED", "viz/payload.py raw_payload / fitted_payloads", "tests/test_a4_viz.py", ""),
    ("D-07", "Side-by-side comparison", "PARTIAL", "Studio compare mode (same payload, two renderers)", "GUI tests",
     "Multi-model overlay comparison deferred."),
    ("D-08", "Customization", "IMPLEMENTED", "viz/style.py; Studio style panel", "test_style_precedence_and_validation", ""),
    ("D-09", "Interactive exploration", "PARTIAL", "plot-data table, copy rows, zoom ranges, display cap", "test_display_cap_*",
     "Mouse zoom / pan and tooltips deferred."),
    ("D-10", "Prediction and marginal effects", "PARTIAL", "fitted payloads = stored analysis grids (B-07)", "-",
     "No new PredictionRequest grid editor; Teaching Studio keeps emmeans grids."),
    ("D-11", "Exports PNG / TIFF / SVG / PDF, consent", "IMPLEMENTED", "viz/export.py", "test_export_formats_sizes_and_manifest", ""),
    ("D-12", "R code (renderer replay)", "IMPLEMENTED", "viz/render.replay_script", "test_replay_script_runs_in_fresh_rscript", ""),
    ("D-13", "Preferences global < project < plot", "IMPLEMENTED", "viz/style.effective; Studio saved plots", "tests/test_a4_viz.py", ""),
    ("D-14", "Numerical verification of drawn layers", "IMPLEMENTED", "viz/render.verify_layers; payload.check", "tests/test_a4_viz.py (negative controls)", ""),
    ("D-15", "Integration", "PARTIAL", "Plots… → Studio; AMD Visualize Model", "tests/test_a4_viz.py", "Survey / validation plots not integrated."),
]
with (HERE / "capability_register_v1.4.0-alpha.4.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["id", "capability", "status", "implementation", "tests", "notes"])
    w.writerows(CAP)
print(len(CAP), "capability rows")
