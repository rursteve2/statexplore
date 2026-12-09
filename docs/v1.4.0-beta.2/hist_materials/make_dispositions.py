"""Build docs/v1.4.0-beta.2/historical_dispositions.csv (one row per evidence item; every field quoted)."""
import csv, sys, xml.etree.ElementTree as ET
from pathlib import Path

HIST = Path("/mnt/e/sx_b2_work/hist")
OUT = Path("/mnt/e/sx_b2_hist/docs/v1.4.0-beta.2/historical_dispositions.csv")
HEAD = sys.argv[1]


def outcomes(xml):
    res = {}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        nid = tc.get("classname").replace(".", "/") + ".py::" + tc.get("name")
        st = "passed"
        for tag in ("failure", "error", "skipped"):
            if tc.find(tag) is not None:
                st = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
        res[nid] = st
    return res


green = outcomes(HIST / "green_head.xml")
red = outcomes(HIST / "red_beta1.xml")
B1 = {}
with open("/mnt/e/sx_b2_hist/docs/v1.4.0-beta.1/final_evidence/test_nodes_c311f9b.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        B1[r["node_id"] if "node_id" in r else r[list(r)[2]]] = r.get("outcome") or r[list(r)[3]]

rows = []


def new_nodes(ident, src, cls, prefix, notes=""):
    hits = [n for n in green if n.split("::")[1].startswith(prefix)]
    assert hits, prefix
    for n in sorted(hits):
        rows.append([ident, src, cls, "node (new beta.2 control)", n,
                     f"beta.2 b2/hist {HEAD}: {green[n]}; beta.1 c311f9b src: {red.get(n, 'not run')}", notes])


def old_node(ident, src, cls, node, notes=""):
    o = B1.get(node)
    assert o, node
    rows.append([ident, src, cls, "node (existing, unchanged)", node, f"beta.1 c311f9b full suite: {o}", notes])


def doc(ident, src, cls, kind, ref, outcome, notes=""):
    rows.append([ident, src, cls, kind, ref, outcome, notes])


exec((HIST / "disposition_data.py").read_text(encoding="utf-8"))

# REQ-01..12 (BETA1-AUD-07): exact node ids
with open(HIST / "fork" / "req_nodes.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        o = B1.get(r["node_id"])
        assert o, r["node_id"]
        rows.append([r["req_id"], "docs/v1.4.0-beta.1/requirements_traceability_v1.4.0-beta.1.csv " + r["req_id"]
                     + " (positive_tests / negative_tests empty; BETA1-AUD-07)", "executed regression",
                     f"{r['role']} node", r["node_id"], f"beta.1 c311f9b full suite: {o}", r["why_relevant"]])

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerow(["id", "source_register_row", "disposition_class", "evidence_kind", "evidence", "raw_outcome", "notes"])
    w.writerows(rows)
print(len(rows), "rows")
