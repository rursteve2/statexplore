"""Defect register of the 1.4.0-alpha.3 internal qualification (W1.10).

Input: w1_findings_source.csv (every W1 finding W0-D12..D14, W1-AUD-*, AUD-A3-*, AUD2..AUD21, F-01..F-04 and the two
owner design questions, each with the report that closes or decides it; compiled from docs/w1). This script applies the
qualification's own dispositions and appends the findings of W1.10 itself (QUAL-*), then writes
defect_register_v1.4.0-alpha.3.csv and prints the counts.
"""
import csv
import collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(HERE / "w1_findings_source.csv", encoding="utf-8", newline="")))
for r in rows:
    if r["id"] == "W1-AUD-11":   # the source compilation could not find the closing evidence; the qualification did
        r["status"] = "CLOSED"
        r["regression_tests"] = ("tests/test_w1_registry.py::test_typed_record_fails_closed (the 'no typed adapter' "
                                 "assertion runs on the untyped key 'alpha'; anova_oneway became typed in W1.02); " + r["regression_tests"])
        r["disposition_source"] = ("W1.10: assertion verified in the test source at fc01c93 and passing in the full suite "
                                   "(docs/v1.4.0-alpha.3/evidence/full_suite_fc01c93_summary.txt); d/g oracles verified by ALPHA3-AUD1")
        r["notes"] = "Earlier compilation status UNKNOWN resolved by the qualification."
QUAL = [
    ("QUAL-01", "P2", "W1.10 qualification (ATA pilot on the version-bumped candidate)",
     "Adapter 0.4.3 required application version 1.4.0-alpha.2 in every mode: the Alpha.3 candidate (1.4.0-alpha.3) could "
     "not be run by the ATA in candidate-source or frozen QA mode.",
     "Adapter 0.4.4: expected version follows the run mode (baseline source -> 1.4.0-alpha.2; candidate source / frozen QA -> "
     "1.4.0-alpha.3); earlier adapters' archives keep their rule; 0.4.3 archive 01b442ae replayed with --legacy. Contract unchanged.",
     "qa/ata_adapter/tests/test_x144.py (AppVersion144 x5, Legacy043)",
     "CORRECTED_PENDING_FINAL_AUDIT", "docs/v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md section 4", "Adapter (test tool) change, no application change."),
    ("QUAL-02", "P2", "W1.10 qualification (first frozen ATA kit run)",
     "The frozen ATA controller (launcher/ata_controller.spec) bundled only the ATA-CONTRACT-1.3 files: the 0.4.0-0.4.3 "
     "kit stopped with FileNotFoundError X14_Case_Map.csv before any 1.4 case; the frozen kit had never run the new cases.",
     "Spec bundles every 1.4 / 1.4.1 / 1.4.2 / 1.4.3 contract and x14 reference file and the dynamically imported modules.",
     "qa/ata_adapter/tests/test_x144.py::AppVersion144::test_frozen_controller_bundles_every_reference_file_it_reads (red on the old spec)",
     "CORRECTED_PENDING_FINAL_AUDIT", "docs/v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md section 4",
     "Kit (test tool) defect; controller digest unchanged (the spec is not part of it)."),
    ("QUAL-03", "P3", "W1.10 qualification (first run of the 36 frozen-archive adapter tests)",
     "test_xver / test_process_records replayed every frozen archive with the W0 QA-ATA3 program pins; with a current "
     "archive 28 tests failed and 1 errored ('run mode/worker mismatch'); one relabelling test assumed a 1.3-contract archive.",
     "Pins chosen per archive: historical archives keep the W0 pins, current-adapter archives use ATA_CURRENT_QA_SHA256 / "
     "ATA_CURRENT_TREE_SHA256 (outside trust anchors), a mutated copy uses the pins of its original; the relabelling test "
     "turns a 1.4 archive fully into a 1.3-shaped one so the manifest-shape and process-record checks are still reached.",
     "qa/ata_adapter/tests/test_xver.py, test_process_records.py (36 formerly skipped tests: all pass)",
     "CORRECTED_PENDING_FINAL_AUDIT", "docs/v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md section 4",
     "Test-harness defect; no assertion or expected reviewer outcome was weakened (see the report)."),
]
# ALPHA3-AUD22 (final cumulative independent audit of 07d7365, E:\\sx_a3_work\\audit22\\ALPHA3_AUDIT22_REPORT.md section 7)
AUD22 = "ALPHA3_AUDIT22_REPORT.md section 7 (final cumulative independent audit of 07d7365)"
CLOSED_BY_AUD22 = {"AUD5-08", "AUD6-08", "AUD7-04", "AUD8-01", "AUD8-02", "AUD8-03", "AUD8-04", "AUD18-01", "AUD18-02",
                   "AUD20-01", "AUD20-02", "AUD20-03", "AUD21-01", "AUD21-03", "AUD21-05"}
for r in rows:
    if r["id"] in CLOSED_BY_AUD22:
        r["status"] = "CLOSED"
        r["disposition_source"] = AUD22 + ("; residual AUD22-01" if r["id"] == "AUD20-01" else "") + \
            ("; test gap AUD22-03" if r["id"] == "AUD21-01" else "")
    elif r["id"] == "AUD21-04":
        r["status"] = "CORRECTED_PENDING_FINAL_AUDIT"
        r["disposition_source"] = ("AUD22: NOT closed (PARTIAL, 5 of 9 mutants survived); completed by AUD22-03 "
                                   "(all surviving mutants killed, docs/v1.4.0-alpha.3/evidence/aud22/)")
    elif r["id"] in ("F-04",):
        r["notes"] = (r["notes"] + " AUD22: derivation reproduced independently (identical spread, rel_tol = 10 x "
                      "spread, no expected value changed); owner ratification recommended.").strip()
cols = list(rows[0].keys())
E22 = "docs/v1.4.0-alpha.3/evidence/aud22/ (red_aud22_on_07d7365.txt, green_aud22_3.txt, mut_M*.txt)"
QUAL += [
    ("AUD22-01", "P3", "ALPHA3-AUD22 (07d7365)", "Plot verifier trusted the stored per-fit cond_max without bound: a "
     "tampered value excused a nulled interval band on a well-conditioned design.", "Only the thresholds a version used "
     "(1e8 legacy, absent; 1e10 current) are accepted; any other stored value fails verification closed.",
     "tests/test_alpha3_audit22.py::test_aud22_01_* (red on 07d7365: 4; mutants M8, M9 killed)",
     "CORRECTED_PENDING_FINAL_AUDIT", E22, "analysis/plots.py _check_band"),
    ("AUD22-02", "P3", "ALPHA3-AUD22 (07d7365)", "Sample-flow row list built with one pandas .iloc per row (~0.3 s per "
     "analysis at 100k rows; the A4 Pearson / ANOVA regressions).", "np.flatnonzero; identical list (test against the old "
     "construction with filter, holdout and missing values).", "tests/test_alpha3_audit22.py::test_aud22_02_* (mutant M10 "
     "killed)", "CORRECTED_PENDING_FINAL_AUDIT", E22 + "; re-measured A4 in evidence/a4/remeasure_8a31a62",
     "Remaining one-way ANOVA +0.27 s at 100k is R-side W1 work (plot data, assessment refit), documented, not changed."),
    ("AUD22-03", "P3", "ALPHA3-AUD22 (07d7365)", "Test gaps of AUD21-01 / AUD21-04 (verify_stored wrapper, failed draws, "
     "status set, BCa agreement, redundant draw checks) and the ok-interval rule checked ci_low only.", "New tests kill "
     "every surviving auditor mutant; an 'ok' interval needs both limits, an unavailable one neither.",
     "tests/test_alpha3_audit22.py::test_aud22_03_* (red on 07d7365: 4; mutants M1-M7 killed)",
     "CORRECTED_PENDING_FINAL_AUDIT", E22, "core/typed_adapters.py _boot"),
    ("AUD22-04", "P3", "ALPHA3-AUD22 (07d7365; pre-existing since alpha.2)", "Welch ANOVA eta^2 interval shown as "
     "[low, 1] without saying it is one-sided.", "Table note states the one-sided 95% lower bound with the upper limit "
     "fixed at 1 (display text only; the CI choice stays an owner decision with AUD10-06).",
     "tests/test_alpha3_audit22.py::test_aud22_04_* (red on 07d7365; mutant M13 killed)",
     "CORRECTED_PENDING_FINAL_AUDIT", E22, "analysis/builders.py _anova_welch"),
    ("AUD22-05", "P3", "ALPHA3-AUD22 (07d7365)", "ATA Pilot Kit adapter_source was 0b9b38f (pre-QUAL-03 tests).",
     "Kit rebuilt from the final qa tree (5b05e47; docs-only commits after).", "kit KIT_SHA256SUMS / adapter suite 273 OK",
     "CORRECTED_PENDING_FINAL_AUDIT", "evidence report section 1", ""),
    ("AUD22-06", "P3", "ALPHA3-AUD22 (07d7365; pre-existing, privacy)", "R/unins000.dat (builder user and computer name, "
     "UTF-16) in the portable / installer; computer name and user paths in historical text evidence in the source zip.",
     "R/unins000.* excluded from the bundle; packaging/build.py privacy_check fails the build on the builder's computer "
     "name, home folder or user folder (names from the environment, UTF-8 and UTF-16); historical text evidence redacted "
     "(45 files).", "tests/test_alpha3_audit22.py::test_aud22_06_* (red on 07d7365; mutants M11, M12 killed); build log: "
     "privacy check 10124 files, no builder identity", "CORRECTED_PENDING_FINAL_AUDIT", E22,
     "Remaining: tests/fixtures/v1_0_project.sxp (genuine v1.0 fixture, binary) holds a temp path with the user name, and "
     "docs/v1.3.6/acceptance/*.zip holds user paths: both left unchanged (pinned / published artifacts); owner decision."),
    ("QUAL-04", "P3", "W1.10 re-qualification after AUD22-06 (frozen kit run on 8a31a62)", "Adapter 0.4.4 required every "
     "file of the accepted alpha.2 R/ to be present: a build without R/unins000.* was BLOCKED ('runtime payload mismatch "
     "R/unins000.dat').", "Adapter 0.4.5: R/unins000.dat / .exe may be absent (if present, byte-identical); every other R / "
     "rlib file exact as before; verify_runtime extracted; 0.4.4 archives replay with --legacy.",
     "qa/ata_adapter/tests/test_x144.py::OptionalRuntime145 (3), Legacy044, test_legacy_044_is_declared",
     "CORRECTED_PENDING_FINAL_AUDIT", "evidence report section 10", "Test-tool change; contract and scoring unchanged."),
]
for q in QUAL:
    r = dict(zip(cols, q))
    if r["id"] in ("QUAL-01", "QUAL-02", "QUAL-03"):
        r["status"], r["disposition_source"] = "CLOSED", AUD22 + (" (kit staleness: AUD22-05)" if r["id"] == "QUAL-03" else "")
    rows.append(r)
with open(HERE / "defect_register_v1.4.0-alpha.3.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
print("severity", dict(collections.Counter(r["severity"] for r in rows)))
print("status", dict(collections.Counter(r["status"] for r in rows)))
print("open P0-P2", [r["id"] for r in rows if r["severity"] in ("P0", "P1", "P2") and r["status"] not in ("CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_FINAL_AUDIT")])
