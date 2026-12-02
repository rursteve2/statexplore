"""Traceability of the 1.4.0-alpha.3 qualification: every executed check linked to the requirement it evidences.

Sources (all in evidence/): the full-suite JUnit files at the build commit (2189 nodes), the acceptance-kit results
(185 checks, frozen portable) and the frozen ATA pilot summary (24 cases). Requirement ids: W1 groups / capabilities
(W1.01 ... W1.09, B-01 ... B-09), the mandatory corrections W0-D12..D14, audit findings (AUD*), ATA findings (F-0x) and
the inherited regression set. One row per (requirement, executed check). Writes traceability_v1.4.0-alpha.3.csv.
"""
import csv, glob, io, json, re, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
EV = HERE / "evidence"
FILE_REQ = [("test_w1_01_contracts", "W1.01 registry / typed records"), ("test_w1_registry", "W1.01 registry / typed records"),
            ("test_w1_02_", "W1.02 existing methods (C01-C12, C15-C18, C40-C42)"),
            ("test_w1_03_", "W1.03 categorical / rank / equivalence (C19-C39)"),
            ("test_w1_04_", "W1.04 robust SE (C13) and bootstrap (C14)"), ("test_w1_05_", "W1.05 count / Gamma GLMs (C43-C46)"),
            ("test_w1_06_", "W1.06 effect-size library"), ("test_w1_07_design", "W1.07 B-02 Research Design"),
            ("test_w1_07_assessment", "W1.07 B-01 assumption assessment"), ("test_w1_08_compare", "W1.08 B-03 comparisons"),
            ("test_w1_08_missing", "W1.08 B-04 sample flow"), ("test_w1_08_key_facts", "W1.08 B-05 teaching / key facts"),
            ("test_w1_08_reporting", "W1.08 B-05 reporting"), ("test_w1_08_code_views", "W1.08 B-06 code views"),
            ("test_w1_08_plots", "W1.08 B-07 integrated plots"), ("test_w1_09_persistence", "W1.09 B-08 persistence"),
            ("test_w1_09_interface", "W1.09 B-09 interface"), ("test_ata_pilot", "ATA seam (application side)")]


def reqs_for(mod, name):
    out = [r for p, r in FILE_REQ if mod.startswith(p)]
    low = name.lower()
    for m in re.finditer(r"d1([234])", low):
        if mod == "test_alpha3_d12_d14":
            out.append(f"W0-D1{m.group(1)}")
    m = re.match(r"test_aud_?a3_(\d+)", low)
    if m:
        out.append(f"AUD-A3-{int(m.group(1)):02d}")
    for m in re.finditer(r"aud(\d+[ab]?)_(\d+)", low):
        out.append(f"AUD{m.group(1).upper()}-{int(m.group(2)):02d}")
    m = re.search(r"test_f0([1-4])_", low)
    if m:
        out.append(f"F-0{m.group(1)}")
    if mod == "test_alpha3_ata_x14_fixes" and not m:
        out.append("ATA expansion corrections (W1.01 gap, F-01..F-03)")
    if mod.startswith("test_alpha3_audit") and not any(r.startswith("AUD") for r in out):
        out.append("ALPHA3-" + mod[len("test_alpha3_"):].upper() + " corrections")
    return out or ["inherited regression (accepted alpha.2 behaviour)"]


rows = []
for f in sorted(glob.glob(str(EV / "full_suite" / "full_fc01c93_g*.xml"))):
    for c in ET.parse(f).getroot().iter("testcase"):
        mod = [p for p in c.get("classname").split(".") if p.startswith("test_")][0]
        st = "SKIPPED" if c.find("skipped") is not None else ("FAIL" if c.find("failure") is not None or c.find("error") is not None else "PASS")
        node = f"tests/{mod}.py::{c.get('name')}"
        for r in reqs_for(mod, c.get("name")):
            rows.append((r, "full suite fc01c93 (source, real R, bundled runtime)", node, st))
kz = next((EV / "acceptance").glob("StatExplore_v1.4.0-alpha.3_Acceptance_Results_*.zip"))
with zipfile.ZipFile(kz) as z:
    n = min((x for x in z.namelist() if x.endswith("/results.csv") or x == "results.csv"), key=len)
    for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8")):
        req = "W1.04/W1.05/W1.07/B-08 + R cancellation (kit case A3)" if r["case"] == "A3" else f"owner test {r['case']} (inherited kit case)"
        rows.append((req, "acceptance kit SX-ACC-1.4.0a3-1, frozen portable", f"{r['case']}/{r['check_id']}", r["status"]))
ATA_REQ = {"ATA-101": "W1.02 C06", "ATA-102": "W1.02 C07 + B-01", "ATA-103": "W1.02 C12", "ATA-104": "W1.03 C21",
           "ATA-105": "W1.03 C32 + W1.06", "ATA-106": "W1.03 C33", "ATA-107": "W1.03 C38", "ATA-108": "W1.04 C13 + B-07",
           "ATA-109": "W1.04 C14", "ATA-110": "W1.05 C43 + B-01", "ATA-111": "W1.05 C46", "ATA-112": "W1.06 C02 + B-05",
           "ATA-113": "W1.06 C05", "ATA-114": "W1.07 B-02", "ATA-R02": "refusal before R (W1.03 C38 margins)"}
az = next((EV / "ata").glob("ATA_Pilot_20261202_141858_*.zip"))
with zipfile.ZipFile(az) as z:
    for s in json.loads(z.read("summary.json")):
        c = s["case_id"]
        req = ATA_REQ.get(c, "accepted W0 case (ATA-CONTRACT-1.3)")
        g = (s.get("gui") or {}).get("status")
        rows.append((req, "ATA 0.4.4 frozen QA pilot (A1), ATA-CONTRACT-1.4.3", c, s["status"]))
        if g:
            rows.append((req, "ATA 0.4.4 frozen QA pilot (A3 real display)", c, g))
with open(HERE / "traceability_v1.4.0-alpha.3.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["requirement", "evidence_run", "check", "status"])
    w.writerows(rows)
import collections
print(len(rows), "links;", dict(collections.Counter(r[3] for r in rows)))
