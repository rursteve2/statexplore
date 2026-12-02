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
cols = list(rows[0].keys())
for q in QUAL:
    rows.append(dict(zip(cols, q)))
with open(HERE / "defect_register_v1.4.0-alpha.3.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
print("severity", dict(collections.Counter(r["severity"] for r in rows)))
print("status", dict(collections.Counter(r["status"] for r in rows)))
print("open P0-P2", [r["id"] for r in rows if r["severity"] in ("P0", "P1", "P2") and r["status"] not in ("CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_FINAL_AUDIT")])
