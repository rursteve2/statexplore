"""Resolve every test reference of the beta.1 registers to executed nodes of the final-commit full suite.

Evidence only. Inputs, all in this repository: the three beta.1 registers (docs/v1.4.0-beta.1/*.csv), the node table
test_nodes_c311f9b.csv (make_final_evidence.py), the adapter-suite node table adapter_nodes_c311f9b.csv when present,
the acceptance-kit result table kit_results_c311f9b.csv and historical_rows.csv (exact references recovered for the
register rows that cited no named test).

    python make_register_crosswalk.py

Writes register_crosswalk_c311f9b.csv: one row per (register, row id) with every reference as written, the node ids
it resolves to and their outcomes, kit checks / ATA cases named, and a resolution status:
  RESOLVED        every pytest reference matched at least one executed node, and none failed
  RESOLVED_HIST   the register gave no named test; exact references recovered in historical_rows.csv
  PARTIAL         some references matched, some did not (listed in `unresolved`)
  UNRESOLVED      a test was named but nothing executed matches it
  RESOLVED_SUPPLIED the register cited no node ("inherited", "-", "GUI tests"); exact references supplied here
  NO_TEST_NAMED   no pytest reference (kit / ATA / document evidence only, or none) - see `other_evidence`
Matching: `file.py::name` exact or as a glob (`*`), parametrized ids included; `_suffix*` continuations of the
previous name in the same file are globbed as `*_suffix*`; `file.py: a, b` lists. Adapter tests are matched against
the adapter-suite table.
"""
from __future__ import annotations

import csv
import fnmatch
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
REGISTERS = [("defect", DOCS / "defect_register_v1.4.0-beta.1.csv", "id", ["regression_tests"]),
             ("requirements", DOCS / "requirements_traceability_v1.4.0-beta.1.csv", "id", ["positive_tests", "negative_tests"]),
             ("capability", DOCS / "capability_register_v1.4.0-beta.1.csv", "id", ["tests"])]
FILE_RE = re.compile(r"((?:qa/ata_adapter/)?tests/[A-Za-z0-9_*]+\.py)")
# Register references that do not match the executed node as written (evidence corrections, no code change).
CORRECTIONS = {
    "tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_through_power":
        "tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_through_power_only",
}
# Exact references supplied for this reconciliation where a register row cited no executed node ("inherited", "-",
# "GUI tests", "same"). Resolution RESOLVED_SUPPLIED. Each list names the tests that assert the capability's numbers or
# its refusals; the register text itself is unchanged.
SUPPLIED = {
    ("capability", "C-01"): "tests/test_a5_screen.py::test_req_01_* ; tests/test_a7_valid.py::test_owner_decision_2_* ; "
                            "tests/test_discovery_families.py",
    ("capability", "C-06"): "tests/test_survey.py ; tests/test_a6_tch_c56.py",
    ("capability", "C-08"): "tests/test_a7_valid.py::test_owner_decision_1_* ; tests/test_pb_val.py ; tests/test_a6_val.py ; "
                            "tests/test_validation.py",
    ("capability", "C-09"): "tests/test_v12_manual_limits.py ; tests/test_discovery.py",
    ("capability", "C-10"): "tests/test_a5_integration.py ; tests/test_a6_integ.py",
    ("capability", "D-05"): "test_engines_compatibility_and_no_silent_fallback",
    ("capability", "D-07"): "tests/test_a7_studio.py::test_req_08_09_*",
    ("capability", "D-10"): "tests/test_a7_pred.py::test_req_10_* ; tests/test_pb_d10.py",
    ("capability", "REQ-TOST-POWER"): "tests/test_a6_tch.py::test_owner_decision_1_* ; "
                                      "tests/test_a7_teach.py::test_ext_a3_07_mean_equivalence_*",
}
KIT_RE = re.compile(r"\b(?:D|I|5[5-9]|6[01]|A[3567]|B1)\.[A-Za-z0-9_.]+")
ATA_RE = re.compile(r"\bATA-(?:R?\d{2,3}(?:/\d{2,3})*|W0\d)\b")


def load_nodes() -> dict[str, list[tuple[str, str]]]:
    by_file: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for name in ("test_nodes_c311f9b.csv", "adapter_nodes_c311f9b.csv"):
        p = HERE / name
        if p.exists():
            for r in csv.DictReader(open(p, encoding="utf-8")):
                by_file[r["file"]].append((r["node_id"], r["outcome"]))
    return by_file


def leaf(node_id: str) -> str:
    """Test name without class and parametrization: tests/x.py::Cls::test_a[p] -> test_a."""
    return re.sub(r"\[.*$", "", node_id.split("::")[-1])


def _pool(nodes, f: str) -> list[tuple[str, str]]:
    if "*" in f:
        return [x for k, v in nodes.items() if fnmatch.fnmatchcase(k, f) for x in v]
    return nodes.get(f, [])


def _match(pool, pat):
    if "[" in pat:                                                      # an exact parametrized node id
        return [(n, o) for n, o in pool if n.split("::")[-1] == pat]
    return [(n, o) for n, o in pool if fnmatch.fnmatchcase(leaf(n), pat) or fnmatch.fnmatchcase(n.split("::")[-1], pat)]


def resolve(text: str, nodes) -> tuple[list[tuple[str, list[tuple[str, str]]]], list[str]]:
    for a, b in CORRECTIONS.items():
        text = re.sub(re.escape(a) + r"(?![\w*])", b, text)
    refs, unresolved = [], []
    allnodes = [x for v in nodes.values() for x in v]
    for seg in re.split(r";|\s\+\s|\|\|", text):
        # a bare file name after an adapter path, and the adapter test folder cited as a whole
        if "qa/ata_adapter/tests" in seg:
            seg = re.sub(r"(?<![/\w])(test_[A-Za-z0-9_]+\.py)", r"qa/ata_adapter/tests/\1", seg)
        if re.search(r"qa/ata_adapter/tests(?!/)", seg) and not FILE_RE.search(seg):
            pool = [x for k, v in nodes.items() if k.startswith("qa/ata_adapter/") for x in v]
            refs.append(("qa/ata_adapter/tests", pool))
            if not pool:
                unresolved.append("qa/ata_adapter/tests")
            continue
        files = list(FILE_RE.finditer(seg))
        if not files:                                                  # bare test names: search every executed node
            for tok in re.findall(r"\btest_[\w*]+", seg):
                hit = _match(allnodes, tok)
                refs.append((tok, hit))
                if not hit:
                    unresolved.append(tok)
            continue
        for i, m in enumerate(files):
            f = m.group(1)
            rest = seg[m.end(): files[i + 1].start() if i + 1 < len(files) else len(seg)]
            rest = re.sub(r"\([^)]*\)", " ", rest).lstrip(":").strip().strip(",").strip()
            names = [t.strip() for t in re.split(r",|\band\b", rest) if t.strip()]
            pool = _pool(nodes, f)
            names = [n for n in names if re.match(r"^(?:::)?[A-Za-z_*]", n)]
            if not names:                                              # a whole file is cited
                refs.append((f, pool))
                if not pool:
                    unresolved.append(f)
                continue
            prev = ""
            for raw in names:
                tok = raw.strip().strip(".") if "[" in raw else raw.split()[0].strip(".")
                tok = tok.split("::")[-1]
                if not re.match(r"^[A-Za-z_*][\w*-]*(\[.*\])?$", tok) or tok in ("same", "and"):
                    continue
                if tok.startswith("_") and prev:
                    pat = "*" + tok + ("" if tok.endswith("*") else "*")
                else:
                    pat, prev = tok, tok
                hit = _match(pool, pat)
                if not hit and not tok.startswith("test"):              # a class name: Cls -> every node of the class
                    hit = [(n, o) for n, o in pool if f"::{tok}::" in n]
                refs.append((f"{f}::{tok}", hit))
                if not hit:
                    unresolved.append(f"{f}::{tok}")
    return refs, unresolved


def main() -> None:
    nodes = load_nodes()
    hist = {}
    hp = HERE / "historical_rows.csv"
    if hp.exists():
        hist = {r["id"]: r for r in csv.DictReader(open(hp, encoding="utf-8"))}
    kit = {}
    kp = HERE / "kit_results_c311f9b.csv"
    if kp.exists():
        kit = {r["check_id"]: r["status"] for r in csv.DictReader(open(kp, encoding="utf-8"))}
    a7 = {r["id"]: r for r in csv.DictReader(open(DOCS.parent / "v1.4.0-alpha.7" /
                                                   "requirements_traceability_v1.4.0-alpha.7.csv", encoding="utf-8-sig"))}
    out = []
    for reg, path, key, cols in REGISTERS:
        for r in csv.DictReader(open(path, encoding="utf-8-sig")):
            text = " ; ".join(r.get(c, "") for c in cols)
            if reg == "requirements" and not text.strip(" ;") and r[key] in a7 and "Preserved" in r.get("disposition", ""):
                # "Preserved" alpha.7 requirement: its implementing tests are the alpha.7 traceability references
                text = " ; ".join(a7[r[key]].get(c, "") for c in cols) + " (carried from the alpha.7 traceability)"
            refs, unres = resolve(text, nodes)
            matched = sorted({n for _, h in refs for n, _ in h})
            outc = defaultdict(int)
            for _, h in refs:
                for n, o in {x for x in h}:
                    pass
            seen = {}
            for _, h in refs:
                for n, o in h:
                    seen[n] = o
            for o in seen.values():
                outc[o] += 1
            kits = sorted(set(KIT_RE.findall(text)))
            atas = sorted(set(ATA_RE.findall(text)))
            other = "; ".join(x for x in ([f"kit {k}={kit.get(k, '?')}" for k in kits] + [f"{a}" for a in atas]))
            if refs and not unres:
                status = "RESOLVED"
            elif refs and len(unres) < len(refs):
                status = "PARTIAL"
            elif refs:
                status = "UNRESOLVED"
            else:
                status = "NO_TEST_NAMED"
            sup = SUPPLIED.get((reg, r[key]))
            if sup and status == "NO_TEST_NAMED":
                srefs, sunres = resolve(sup, nodes)
                seen = {n: o for _, hh in srefs for n, o in hh}
                matched = sorted(seen)
                outc = defaultdict(int)
                for o in seen.values():
                    outc[o] += 1
                unres = sunres
                status = "RESOLVED_SUPPLIED" if not sunres else "PARTIAL_SUPPLIED"
                text = text + " || supplied: " + sup
            h = hist.get(r[key]) if reg == "defect" else None
            if h and status in ("NO_TEST_NAMED", "UNRESOLVED"):
                hrefs, hunres = resolve(h["exact_references"].replace(";", " ; "), nodes)
                for _, hh in hrefs:
                    for n, o in hh:
                        seen[n] = o
                matched = sorted(seen)
                outc = defaultdict(int)
                for o in seen.values():
                    outc[o] += 1
                hk = sorted(set(KIT_RE.findall(h["exact_references"])))
                other = "; ".join(filter(None, [other] + [f"kit {k}={kit.get(k, '?')}" for k in hk]))
                status = "RESOLVED_HIST" if hrefs and not hunres else ("NO_TEST_NAMED" if not hrefs else "PARTIAL_HIST")
                unres = hunres
                text = text + " || recovered: " + h["exact_references"] + f" (confidence {h.get('confidence', '')})"
            if outc.get("failed") or outc.get("error"):
                status += "_WITH_FAILURE"
            out.append({"register": reg, "id": r[key], "severity": r.get("severity", ""),
                        "register_status": r.get("status", ""), "beta1_category": r.get("beta1_category", ""),
                        "references_as_written": " ".join(text.split()), "resolution": status,
                        "matched_nodes": len(matched),
                        "outcomes": ", ".join(f"{v} {k}" for k, v in sorted(outc.items())),
                        "unresolved": "; ".join(unres), "other_evidence": other,
                        "node_ids": ";".join(matched)})
    with open(HERE / "register_crosswalk_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(out[0]))
        w.writeheader()
        w.writerows(out)
    tally = defaultdict(lambda: defaultdict(int))
    for x in out:
        tally[x["register"]][x["resolution"]] += 1
    for k, v in tally.items():
        print(k, dict(v))


if __name__ == "__main__":
    main()
