"""Reconcile the released requirements-traceability matrix with a suite of record (StatExplore v1.6.1, workstream trace).

    python tools/trace161/reconcile_traceability.py --matrix <traceability.csv> --sor <suite-of-record run dir>
        --registers <docs/v1.6.x dir> --out <output dir>
        [--annotations tools/trace161/route_annotations.csv] [--supplement <candidate nodes csv>]
        [--skips <declared_skips.json>] [--label <text>]

Inputs (read-only):
  * matrix: route_id, family_id, scope, planned_disposition, refusal_or_flag_id, workstream, pf_campaign,
    test_node_ids ('; '-separated pytest node ids), gate, qualification_pending.
  * suite of record: JUnit XML files (`<sor>/junit/*.xml`, else `<sor>/*.xml`; one file per stage) and the predeclared
    skip roster (`<sor>/declared_skips.json`, version F160-SKIPS/1: exact node id or fnmatch pattern + category).
    Node ids are rebuilt from JUnit exactly like tools/fq160/check_junit.py (classname 'tests.test_x[.Class]' + name).
  * registers dir: capability_register_v*.csv, decision_register_v*.csv, defect_register_v*.csv, Gate_Register_v*.csv.
  * annotations: curated, source-cited links (decision / residual ids, final disposition changes, gate routes).
  * supplement: candidate nodes found by investigation (route_id, test_node_ids, source). Reported in separate columns;
    they never change evidence_status (mapping is not acceptance; a candidate is not even mapping).

Node matching: a declared node matches a JUnit testcase when the ids are equal, or the testcase is a parametrization of
it (`node[...]`), or a member of it (`node::...`, class or file node); a declared id containing '*' or '?' is an fnmatch
pattern. Skips: exact declared id first, then fnmatch pattern (tools/fq160/f160_rules.match_skips rule).

Planned-disposition check (1.1, v1.6.3 OWN-163-09.7): the parenthesis at the end of planned_disposition may name several
typed ids separated by ';' (e.g. the v1.6.2 wide -> long row: 'd03.reshape.invalid_spec; d03.time.equidistant_substitution');
each id is compared separately with refusal_or_flag_id (1.0 compared the whole parenthesis as one id). A single id is
checked exactly as in 1.0; any named id missing from refusal_or_flag_id is still MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID.

Outputs (in --out): routes.csv (one row per matrix row), families.csv, nodes.csv, gaps.csv, summary.md, run.json.
qualification_status never states acceptance: acceptance is the owner's (OWN-160-01 / v1.6.1 directive).
Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import glob
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict

TOOL_VERSION = "trace161/1.1"
PLACEHOLDER_RE = re.compile(r"^none named", re.I)
DECISION_RE = re.compile(r"\b(?:OWN|INT)-\d{3}-\d{2}\b")
REFUSE_LIVE = ("REFUSAL", "REFUSED", "REFUSAL_ID", "REFUSAL_OR_FLAG_ID", "NOT_AVAILABLE", "UNAVAILABLE", "BLOCKING",
               "WARNING")
FORBIDDEN_QUAL = re.compile(r"ACCEPTED|ACCEPTANCE_GRANTED|QUALIFIED\b", re.I)

# ------------------------------------------------------------------------------------------------ JUnit / skips


def node_of(classname: str, name: str) -> str:
    """pytest JUnit classname + name -> node id (same rule as tools/fq160/check_junit.node_of)."""
    parts = classname.split(".")
    i = next((k for k, p in enumerate(parts) if p.startswith("test_")), None)
    if i is None:
        return f"{classname}::{name}"
    path = "/".join(parts[: i + 1]) + ".py"
    return "::".join([path] + parts[i + 1:] + [name])


def read_sor(sor_dir: str) -> tuple[dict, list[str]]:
    """{node id: [{'stage', 'outcome', 'message'}]} for every testcase of every JUnit file; and the files read."""
    files = sorted(glob.glob(os.path.join(sor_dir, "junit", "*.xml"))) or sorted(glob.glob(os.path.join(sor_dir, "*.xml")))
    if not files:
        raise SystemExit(f"no JUnit XML under {sor_dir}")
    out: dict[str, list[dict]] = {}
    for f in files:
        stage = os.path.splitext(os.path.basename(f))[0]
        for tc in ET.parse(f).getroot().iter("testcase"):
            kind = ("FAIL" if tc.find("failure") is not None else "ERROR" if tc.find("error") is not None
                    else "SKIP" if tc.find("skipped") is not None else "PASS")
            msg = next((e.get("message", "") for e in tc if e.tag in ("failure", "error", "skipped")), "")
            out.setdefault(node_of(tc.get("classname", ""), tc.get("name", "")), []).append(
                {"stage": stage, "outcome": kind, "message": (msg or "")[:300]})
    return out, files


def load_skips(path: str | None) -> list[dict]:
    if not path or not os.path.isfile(path):
        return []
    d = json.load(open(path, encoding="utf-8"))
    return list(d.get("skips", [])) if isinstance(d, dict) else list(d)


def declared_skip(node: str, skips: list[dict]) -> dict | None:
    return (next((s for s in skips if s["node"] == node), None)
            or next((s for s in skips if fnmatch.fnmatchcase(node, s["node"])), None))


class SorIndex:
    def __init__(self, cases: dict):
        self.cases = cases
        self.keys = sorted(cases)

    def match(self, declared: str) -> list[str]:
        if "*" in declared or "?" in declared:
            return [k for k in self.keys if fnmatch.fnmatchcase(k, declared)]
        return [k for k in self.keys if k == declared or k.startswith(declared + "[") or k.startswith(declared + "::")]


def node_outcome(declared: str, idx: SorIndex, skips: list[dict]) -> dict:
    """Outcome of one declared node over all its matching testcases."""
    hits = idx.match(declared)
    if not hits:
        return {"node": declared, "status": "NOT_IN_SOR", "cases": 0, "detail": "", "stages": ""}
    c: Counter = Counter()
    stages = set()
    for h in hits:
        for case in idx.cases[h]:
            stages.add(case["stage"])
            if case["outcome"] == "SKIP":
                s = declared_skip(h, skips)
                c[f"SKIP_DECLARED:{s['category']}" if s else "SKIP_UNDECLARED"] += 1
            else:
                c[case["outcome"]] += 1
    n = sum(c.values())
    skipdecl = sorted(k for k in c if k.startswith("SKIP_DECLARED"))
    if c["FAIL"]:
        st = "FAIL"
    elif c["ERROR"]:
        st = "ERROR"
    elif c["SKIP_UNDECLARED"]:
        st = "SKIP_UNDECLARED"
    elif c["PASS"] == n:
        st = "PASS"
    elif c["PASS"]:
        st = "PASS_WITH_DECLARED_SKIPS"
    else:
        st = skipdecl[0] if len(skipdecl) == 1 else "SKIP_DECLARED:MIXED"
    return {"node": declared, "status": st, "cases": n, "detail": "; ".join(f"{k} {v}" for k, v in sorted(c.items())),
            "stages": ";".join(sorted(stages))}


def split_nodes(text: str) -> list[str]:
    text = (text or "").strip()
    if not text or PLACEHOLDER_RE.match(text):
        return []
    return [n.strip() for n in text.split(";") if n.strip()]


# ------------------------------------------------------------------------------------------------ registers


def _one(reg_dir: str, pattern: str) -> str:
    m = sorted(glob.glob(os.path.join(reg_dir, pattern)))
    if len(m) != 1:
        raise SystemExit(f"expected exactly one {pattern} in {reg_dir}, found {m}")
    return m[0]


def read_csv(path: str) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def refusal_ids(text: str) -> list[str]:
    """Typed ids in refusal_or_flag_id ('a.b.c', several separated by ';'); free text that is not an id is kept whole."""
    text = (text or "").strip()
    if not text:
        return []
    parts = [p.strip() for p in text.split(";") if p.strip()]
    return parts


class Registers:
    def __init__(self, reg_dir: str):
        self.paths = {k: _one(reg_dir, p) for k, p in (("capability", "capability_register_v*.csv"),
                                                        ("decision", "decision_register_v*.csv"),
                                                        ("defect", "defect_register_v*.csv"),
                                                        ("gate", "Gate_Register_v*.csv"))}
        self.cap = {r["id"]: r for r in read_csv(self.paths["capability"])}
        self.decisions = {r["decision_id"]: r for r in read_csv(self.paths["decision"])}
        self.defects = {r["id"]: r for r in read_csv(self.paths["defect"])}
        self.gates = {r["gate"]: r for r in read_csv(self.paths["gate"])}
        self.cap_by_route: dict[str, list[dict]] = {}
        self.cap_by_family: dict[str, list[dict]] = {}
        for r in self.cap.values():
            rr = (r.get("roster_routes") or "").strip()
            m = re.match(r"^([A-Z]\d\d)\.\* \(", rr)
            if m:
                self.cap_by_family.setdefault(m.group(1), []).append(r)
            elif rr:
                for x in re.split(r"[;,]\s*", rr):
                    self.cap_by_route.setdefault(x.strip(), []).append(r)


# ------------------------------------------------------------------------------------------------ annotations


def read_annotations(path: str | None) -> list[dict]:
    return read_csv(path) if path and os.path.isfile(path) else []


def annotations_for(row: dict, ann: list[dict]) -> list[dict]:
    out = []
    for a in ann:
        t, s = a["selector_type"], a["selector"]
        if ((t == "route" and row["route_id"] == s) or (t == "family" and row["family_id"] == s)
                or (t == "route_glob" and fnmatch.fnmatchcase(row["route_id"], s))
                or (t == "pf_campaign" and s in re.split(r"[;,\s]+", row.get("pf_campaign", "")))):
            out.append(a)
    return out


def ids_of(text: str) -> list[str]:
    return [x.strip() for x in (text or "").split(";") if x.strip()]


# ------------------------------------------------------------------------------------------------ disposition


def planned_kind(p: str) -> str:
    return p.split(" ")[0].strip() if p else ""


def disposition(row: dict, reg: Registers, ann: list[dict]) -> dict:
    pk = planned_kind(row["planned_disposition"])
    rids = refusal_ids(row["refusal_or_flag_id"])
    flags, live, src = [], [], []
    m = re.search(r"\(([^)]*)\)\s*$", row["planned_disposition"])
    if m and rids and any(x not in rids for x in refusal_ids(m.group(1))):   # 1.1: every id of the parenthesis
        flags.append("MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID")
    id_rows = []
    for i in rids:
        c = reg.cap.get(i)
        if c is None:
            flags.append(f"MISMATCH_ID_NOT_IN_CAPABILITY_REGISTER:{i[:60]}")
            continue
        id_rows.append(c)
        live.append(f"{i}={c['live_status']}")
        rd = (c.get("roster_disposition") or "").strip()
        if rd and planned_kind(rd) != pk and ";" not in rd:
            flags.append(f"MISMATCH_REGISTER_ROSTER_DISPOSITION:{i}={rd}")
    for c in reg.cap_by_route.get(row["route_id"], []):
        if c not in id_rows:
            id_rows.append(c)
            live.append(f"{c['id']}={c['live_status']}")
    fam_caps = reg.cap_by_family.get(row["family_id"], [])
    fam = "; ".join(f"{c['id']}={c['live_status']}" for c in fam_caps)
    # calibration refusal recorded in the defect register for this route's own id
    calib = [i for i in rids if reg.defects.get(i, {}).get("kind") == "CALIBRATION_REFUSAL"]
    override = next((a["final_disposition"] for a in ann if a.get("final_disposition")), "")
    if override:
        final = override
        src.append("annotation: " + next(a["source"] for a in ann if a.get("final_disposition")))
    elif calib and pk != "REFUSE_WITH_REASON":
        final = "REFUSED_CALIBRATION"
        src.append(f"defect register {calib[0]} (CALIBRATION_REFUSAL)")
    elif pk == "REFUSE_WITH_REASON":
        bad = [c for c in id_rows if not any(c["live_status"].upper().startswith(k) for k in REFUSE_LIVE)]
        if rids and id_rows and not bad:
            final = "REFUSED"
            src.append("capability register live id")
        elif not rids:
            final = "REFUSED_UNVERIFIED_NO_ID"
            flags.append("MISMATCH_REFUSE_WITHOUT_ID")
        elif bad:
            final = "UNRESOLVED"
            flags.append("MISMATCH_PLANNED_REFUSE_LIVE_NOT_REFUSAL:" + ",".join(c["id"] for c in bad))
        else:
            final = "UNRESOLVED"
    else:
        base = "IMPLEMENTED" if pk == "IMPLEMENT" else "IMPLEMENTED_CONDITIONAL" if pk == "IMPLEMENT_CONDITIONAL" else "UNRESOLVED"
        final = base + ("_WITH_FLAG" if id_rows and rids else "")
        if id_rows:
            src.append("capability register live id")
        if fam_caps:
            src.append("capability register family row")
        if not id_rows and not fam_caps:
            src.append("no capability-register row names this route or its family (not registered as a live id)")
    if final in ("REFUSED_CALIBRATION", "REFUSED_BY_DECISION") and pk != "REFUSE_WITH_REASON":
        flags.append(f"CHANGED_BY_DECISION:{pk}->{final}")
    elif final.startswith("IMPLEMENTED_CONDITIONAL_TARGET_LIMITED"):
        flags.append(f"CHANGED_BY_DECISION:{pk}->{final}")
    mismatch = [f for f in flags if f.startswith("MISMATCH")]
    return {"planned_kind": pk, "live_ids": "; ".join(live), "family_capability": fam, "final_disposition": final,
            "disposition_source": "; ".join(src),
            "disposition_flag": "; ".join(flags) if flags else "CONSISTENT",
            "disposition_mismatch": bool(mismatch)}


# ------------------------------------------------------------------------------------------------ decisions / limits


def decision_links(row: dict, rids: list[str], reg: Registers, ann: list[dict]) -> tuple[list[str], list[str], list[str]]:
    """(decision ids, residual/limitation ids, residual texts) touching the route, with the reason they apply."""
    dec, res = OrderedDict(), OrderedDict()
    for i in rids:
        d = reg.defects.get(i)
        if d:
            res[i] = f"{i} [{d['kind']}]: {d['summary']}"
            for x in ids_of(d.get("decision_ids", "")):
                if DECISION_RE.match(x):
                    dec[x] = 1
        c = reg.cap.get(i)
        if c:
            for x in DECISION_RE.findall(c.get("capability", "")):
                dec[x] = 1
    for did, d in reg.decisions.items():                       # a decision naming the route's own typed id
        text = d.get("decision", "")
        if any(i and re.search(r"(?<![\w.])" + re.escape(i) + r"(?![\w])", text) for i in rids):
            dec[did] = 1
    for k, d in reg.defects.items():                           # a limitation naming the route's own typed id
        if k in rids:
            continue
        if any(i and re.search(r"(?<![\w.])" + re.escape(i) + r"(?![\w])", d.get("summary", "")) for i in rids):
            res[k] = f"{k} [{d['kind']}]: {d['summary']}"
            for x in ids_of(d.get("decision_ids", "")):
                if DECISION_RE.match(x):
                    dec[x] = 1
    for a in ann:
        for x in ids_of(a.get("decision_ids", "")):
            dec[x] = 1
        for x in ids_of(a.get("residual_ids", "")):
            d = reg.defects.get(x)
            res[x] = f"{x} [{d['kind']}]: {d['summary']}" if d else f"{x}: {a.get('note', '')}"
    return list(dec), list(res), list(res.values())


def decision_status(ids: list[str], reg: Registers) -> str:
    out = []
    for i in ids:
        d = reg.decisions.get(i)
        out.append(f"{i}={d['status']}" if d else f"{i}=NOT_IN_DECISION_REGISTER")
    return "; ".join(out)


# ------------------------------------------------------------------------------------------------ route evidence


GENERIC = {"refuse", "flag", "the", "and", "with", "for", "fixed", "pool", "code", "gate", "sim"}


def route_tokens(row: dict, rids: list[str]) -> list[str]:
    toks = []
    leaf = row["route_id"].split(".")[-1].lower()
    if len(leaf) >= 4 and leaf not in GENERIC:
        toks.append(leaf)
    for i in rids:
        t = i.split(".")[-1].lower()
        if re.fullmatch(r"[a-z0-9_]{4,}", t) and t not in GENERIC:
            toks.append(t)
    return sorted(set(toks))


def granularity(nodes: list[str], row: dict, rows: list[dict], fam_nodes: dict) -> str:
    """FAMILY_SHARED: every route of the family lists the same nodes (evidence is per family, not per route)."""
    if not nodes:
        return "NONE"
    n_routes = sum(1 for x in rows if x["family_id"] == row["family_id"])
    if len(fam_nodes[row["family_id"]]) == 1:
        return "FAMILY_SHARED" if n_routes > 1 else "FAMILY_SINGLE_ROUTE"
    return "ROUTE_LIST"


def evidence_status(row_nodes: list[dict], placeholder: bool) -> tuple[str, str]:
    if not row_nodes:
        return "NO_TEST_EVIDENCE", "NO_NODE_NAMED" if placeholder else "NO_NODE_LISTED"
    st = Counter(n["status"] for n in row_nodes)
    if st["FAIL"] or st["ERROR"]:
        return "TEST_EVIDENCE_FAIL", ""
    if st["SKIP_UNDECLARED"]:
        return "TEST_EVIDENCE_UNDECLARED_SKIP", ""
    if st["NOT_IN_SOR"] == len(row_nodes):
        return "NO_TEST_EVIDENCE", "ALL_NODES_NOT_IN_SOR"
    passing = st["PASS"] + st["PASS_WITH_DECLARED_SKIPS"]
    if not passing:
        return "TEST_EVIDENCE_SKIPPED_ONLY", ""
    if st["PASS"] == len(row_nodes):
        return "TEST_EVIDENCE_ALL_PASS", ""
    return "TEST_EVIDENCE_PARTIAL", ""


def qualification(ev: str, disp: dict, gate_row: dict | None, gate_route: bool) -> str:
    if gate_row is not None and gate_row.get("raw_status", "") == "DEFERRED":
        return "GAP_GATE_DEFERRED"                           # deferred is not PASS (owner-approved deferral or not)
    if gate_route:
        if gate_row is None:
            return "GAP_NO_GATE_RECORD"
        return f"GATE_RECORD_{gate_row.get('raw_status', '') or 'NO_STATUS'}_PENDING_OWNER_ACCEPTANCE"
    if disp["disposition_mismatch"]:
        return "GAP_DISPOSITION_MISMATCH"
    if ev == "NO_TEST_EVIDENCE":
        return "GAP_NO_TEST_EVIDENCE"
    if ev in ("TEST_EVIDENCE_FAIL", "TEST_EVIDENCE_UNDECLARED_SKIP"):
        return "GAP_EVIDENCE_NOT_PASSING"
    if ev == "TEST_EVIDENCE_SKIPPED_ONLY":
        return "GAP_NO_PASSING_EVIDENCE"
    if ev == "TEST_EVIDENCE_PARTIAL":
        return "EVIDENCE_PARTIAL_PENDING_OWNER_ACCEPTANCE"
    return "EVIDENCE_RECONCILED_PENDING_OWNER_ACCEPTANCE"


# ------------------------------------------------------------------------------------------------ main


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_csv(path: str, rows: list[dict], fields: list[str]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


ROUTE_FIELDS = ["route_id", "family_id", "scope", "workstream", "pf_campaign", "planned_disposition", "planned_kind",
                "refusal_or_flag_id", "live_ids", "family_capability", "final_disposition", "disposition_source",
                "disposition_flag", "mapping_granularity", "nodes_declared", "nodes_pass", "nodes_pass_with_declared_skips",
                "nodes_skip_declared", "nodes_skip_undeclared", "nodes_fail", "nodes_error", "nodes_not_in_sor",
                "cases_total", "skip_categories", "route_named_nodes", "evidence_status", "evidence_reason",
                "refusal_check", "gate", "gate_raw_status", "gate_reviewer_disposition", "decision_ids",
                "decision_status", "residual_ids", "residual_limitations", "annotation_note", "candidate_nodes",
                "candidate_outcome", "candidate_source", "qualification_status", "node_outcomes"]


def reconcile(matrix: str, sor: str, registers: str, out: str, annotations: str | None = None,
              supplement: str | None = None, skips_path: str | None = None, label: str = "") -> dict:
    rows = read_csv(matrix)
    cases, files = read_sor(sor)
    skips_path = skips_path or os.path.join(sor, "declared_skips.json")
    skips = load_skips(skips_path)
    reg = Registers(registers)
    ann = read_annotations(annotations)
    sup = {}
    for r in (read_csv(supplement) if supplement and os.path.isfile(supplement) else []):
        sup.setdefault(r["route_id"], []).append(r)
    idx = SorIndex(cases)
    cache: dict[str, dict] = {}

    def outcome(n: str) -> dict:
        if n not in cache:
            cache[n] = node_outcome(n, idx, skips)
        return cache[n]

    fam_nodes: dict[str, set] = {}
    for r in rows:
        fam_nodes.setdefault(r["family_id"], set()).add(r["test_node_ids"].strip())
    out_rows = []
    for r in rows:
        rids = refusal_ids(r["refusal_or_flag_id"])
        a = annotations_for(r, ann)
        nodes = split_nodes(r["test_node_ids"])
        placeholder = bool(PLACEHOLDER_RE.match((r["test_node_ids"] or "").strip()))
        no = [outcome(n) for n in nodes]
        st = Counter(n["status"] for n in no)
        disp = disposition(r, reg, a)
        ev, why = evidence_status(no, placeholder)
        toks = route_tokens(r, rids)
        named = [n["node"] for n in no if n["status"] in ("PASS", "PASS_WITH_DECLARED_SKIPS")
                 and any(t in n["node"].split("::")[-1].lower() for t in toks)]
        refusal_check = ""
        if disp["final_disposition"].startswith("REFUSED"):
            if ev == "TEST_EVIDENCE_ALL_PASS" and named:
                refusal_check = "REFUSAL_VERIFIED"
            elif ev in ("TEST_EVIDENCE_ALL_PASS", "TEST_EVIDENCE_PARTIAL"):
                refusal_check = "REFUSAL_ID_LIVE_FAMILY_TESTS_PASS_NO_ROUTE_NAMED_NODE"
            else:
                refusal_check = "REFUSAL_NOT_EVIDENCED_BY_TESTS"
        if refusal_check == "REFUSAL_VERIFIED":
            ev_out = "REFUSAL_VERIFIED"
        else:
            ev_out = ev
        gate_override = next((x["gate_override"] for x in a if x.get("gate_override")), "")
        gate = gate_override or r.get("gate", "")
        gate_row = reg.gates.get(gate)
        gate_route = any(x.get("final_disposition") == "GATE_RECORD" for x in a)
        decs, res_ids, res_txt = decision_links(r, rids, reg, a)
        q = qualification(ev, disp, gate_row, gate_route)
        if gate_route and ev_out == "NO_TEST_EVIDENCE":
            ev_out = "GATE_EVIDENCE_ONLY"
        assert not FORBIDDEN_QUAL.search(q.replace("PENDING_OWNER_ACCEPTANCE", "")), q
        cand_nodes, cand_out, cand_src = [], [], []
        for s in sup.get(r["route_id"], []):
            for n in split_nodes(s["test_node_ids"]):
                o = outcome(n)
                cand_nodes.append(n)
                cand_out.append(f"{n} => {o['status']} ({o['cases']} cases)")
            cand_src.append(s.get("source", ""))
        cand_summary = Counter(o.split(" => ")[1].split(" ")[0] for o in cand_out)
        out_rows.append({
            **{k: r.get(k, "") for k in ("route_id", "family_id", "scope", "workstream", "pf_campaign",
                                         "planned_disposition", "refusal_or_flag_id")},
            **{k: disp[k] for k in ("planned_kind", "live_ids", "family_capability", "final_disposition",
                                    "disposition_source", "disposition_flag")},
            "mapping_granularity": granularity(nodes, r, rows, fam_nodes),
            "nodes_declared": len(nodes), "nodes_pass": st["PASS"], "nodes_pass_with_declared_skips": st["PASS_WITH_DECLARED_SKIPS"],
            "nodes_skip_declared": sum(v for k, v in st.items() if k.startswith("SKIP_DECLARED")),
            "nodes_skip_undeclared": st["SKIP_UNDECLARED"], "nodes_fail": st["FAIL"], "nodes_error": st["ERROR"],
            "nodes_not_in_sor": st["NOT_IN_SOR"], "cases_total": sum(n["cases"] for n in no),
            "skip_categories": "; ".join(sorted({k for n in no for k in re.findall(r"SKIP_DECLARED:[A-Z_]+", n["detail"])})),
            "route_named_nodes": len(named), "evidence_status": ev_out, "evidence_reason": why,
            "refusal_check": refusal_check, "gate": gate,
            "gate_raw_status": gate_row.get("raw_status", "") if gate_row else ("NO_GATE_ROW" if gate else ""),
            "gate_reviewer_disposition": gate_row.get("reviewer_disposition", "") if gate_row else "",
            "decision_ids": "; ".join(decs), "decision_status": decision_status(decs, reg),
            "residual_ids": "; ".join(res_ids), "residual_limitations": " | ".join(res_txt),
            "annotation_note": " | ".join(x["note"] for x in a if x.get("note")),
            "candidate_nodes": len(cand_nodes),
            "candidate_outcome": "; ".join(f"{k} {v}" for k, v in sorted(cand_summary.items())),
            "candidate_source": " | ".join(x for x in cand_src if x),
            "qualification_status": q,
            "node_outcomes": " | ".join(f"{n['node']} => {n['status']} ({n['detail']})" for n in no),
        })
    os.makedirs(out, exist_ok=True)
    write_csv(os.path.join(out, "routes.csv"), out_rows, ROUTE_FIELDS)
    # nodes
    nrows = []
    for n, o in sorted(cache.items()):
        users = [r["route_id"] for r in rows if n in split_nodes(r["test_node_ids"])]
        cand = [k for k, v in sup.items() for s in v if n in split_nodes(s["test_node_ids"])]
        nrows.append({**o, "routes": len(users), "families": ";".join(sorted({u.split(".")[0] for u in users})),
                      "candidate_for": ";".join(sorted(set(cand)))})
    write_csv(os.path.join(out, "nodes.csv"), nrows, ["node", "status", "cases", "detail", "stages", "routes", "families",
                                                      "candidate_for"])
    # families
    frows = []
    for fam in OrderedDict((r["family_id"], 1) for r in out_rows):
        fr = [r for r in out_rows if r["family_id"] == fam]
        fn = sorted({n for r in rows if r["family_id"] == fam for n in split_nodes(r["test_node_ids"])})
        fst = Counter(cache[n]["status"] for n in fn)
        frows.append({
            "family_id": fam, "routes": len(fr),
            "planned": "; ".join(f"{k} {v}" for k, v in sorted(Counter(r["planned_kind"] for r in fr).items())),
            "final": "; ".join(f"{k} {v}" for k, v in sorted(Counter(r["final_disposition"] for r in fr).items())),
            "evidence_status": "; ".join(f"{k} {v}" for k, v in sorted(Counter(r["evidence_status"] for r in fr).items())),
            "qualification_status": "; ".join(f"{k} {v}" for k, v in sorted(Counter(r["qualification_status"] for r in fr).items())),
            "unique_nodes": len(fn), "node_status": "; ".join(f"{k} {v}" for k, v in sorted(fst.items())),
            "mapping_granularity": "; ".join(sorted({r["mapping_granularity"] for r in fr})),
            "routes_with_route_named_node": sum(1 for r in fr if int(r["route_named_nodes"])),
            "disposition_changed_or_mismatch": sum(1 for r in fr if r["disposition_flag"] != "CONSISTENT"),
            "decision_ids": "; ".join(sorted({d for r in fr for d in ids_of(r["decision_ids"])})),
            "residual_ids": "; ".join(sorted({d for r in fr for d in ids_of(r["residual_ids"])})),
            "gaps": sum(1 for r in fr if r["qualification_status"].startswith("GAP")),
        })
    write_csv(os.path.join(out, "families.csv"), frows, list(frows[0]))
    # gaps
    gaps = []
    for r in out_rows:
        if r["qualification_status"].startswith("GAP"):
            gaps.append({"level": "route", "id": r["route_id"], "family_id": r["family_id"],
                         "gap_class": r["qualification_status"],
                         "detail": r["evidence_reason"] or r["disposition_flag"], "annotation_note": r["annotation_note"],
                         "candidate": r["candidate_outcome"]})
        if r["disposition_flag"] != "CONSISTENT" and not r["qualification_status"].startswith("GAP"):
            gaps.append({"level": "route", "id": r["route_id"], "family_id": r["family_id"],
                         "gap_class": "DISPOSITION_CHANGED_BY_DECISION", "detail": r["disposition_flag"],
                         "annotation_note": r["annotation_note"], "candidate": ""})
        if r["evidence_status"] == "TEST_EVIDENCE_PARTIAL":
            gaps.append({"level": "route", "id": r["route_id"], "family_id": r["family_id"],
                         "gap_class": "PARTIAL_EVIDENCE_DECLARED_SKIPS", "detail": r["skip_categories"],
                         "annotation_note": r["annotation_note"], "candidate": ""})
    for n in nrows:
        if n["status"] not in ("PASS",) and n["routes"]:
            gaps.append({"level": "node", "id": n["node"], "family_id": n["families"], "gap_class": "NODE_" + n["status"],
                         "detail": n["detail"], "annotation_note": "", "candidate": ""})
    write_csv(os.path.join(out, "gaps.csv"), gaps, ["level", "id", "family_id", "gap_class", "detail", "annotation_note",
                                                    "candidate"])
    # run record + summary
    inputs = {"matrix": matrix, "sor_junit": files, "declared_skips": skips_path, **reg.paths,
              "annotations": annotations or "", "supplement": supplement or ""}
    hashes = {}
    for k, v in inputs.items():
        for p in (v if isinstance(v, list) else [v]):
            if p and os.path.isfile(p):
                hashes[os.path.basename(p) if k == "sor_junit" else k] = sha256(p)
    manifest = os.path.join(sor, "suite_manifest.json")
    recon = os.path.join(sor, "reconciliation.json")
    run = {"tool": TOOL_VERSION, "label": label, "inputs": inputs, "sha256": hashes,
           "sor_commit": json.load(open(manifest, encoding="utf-8")).get("commit") if os.path.isfile(manifest) else "ABSENT",
           "sor_reconciliation_verdict": (json.load(open(recon, encoding="utf-8")).get("verdict", "?")
                                          if os.path.isfile(recon) else "ABSENT"),
           "rows": len(out_rows), "families": len(frows), "sor_testcases": sum(len(v) for v in cases.values()),
           "declared_skips": len(skips),
           "evidence_status": dict(Counter(r["evidence_status"] for r in out_rows)),
           "qualification_status": dict(Counter(r["qualification_status"] for r in out_rows)),
           "final_disposition": dict(Counter(r["final_disposition"] for r in out_rows)),
           "gap_classes": dict(Counter(g["gap_class"] for g in gaps))}
    with open(os.path.join(out, "run.json"), "w", encoding="utf-8") as f:
        json.dump(run, f, indent=1, sort_keys=True)
        f.write("\n")
    write_summary(os.path.join(out, "summary.md"), run, out_rows, frows, gaps, nrows)
    return run


def _tab(c: Counter | dict) -> str:
    return "\n".join(f"| {k} | {v} |" for k, v in sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))


def _md(x) -> str:
    return str(x).replace("|", "\\|").replace("\n", " ")


def write_summary(path, run, rows, frows, gaps, nrows) -> None:
    L = [f"# Traceability reconciliation - {run['label'] or 'run'}", "",
         f"Generated by `tools/trace161/reconcile_traceability.py` ({run['tool']}). Mapping a requirement to a test is",
         "not acceptance: every qualification_status is pending the owner, or a gap. Input hashes are in `run.json`.", "",
         f"- matrix rows: {run['rows']}; families: {run['families']}",
         f"- suite of record: commit {run['sor_commit']}; {run['sor_testcases']} testcases; "
         f"its own reconciliation verdict: {run['sor_reconciliation_verdict']}; declared skips: {run['declared_skips']}",
         f"- unique declared nodes resolved: {sum(1 for n in nrows if n['routes'])}; candidate (supplement) nodes: "
         f"{sum(1 for n in nrows if not n['routes'])}", "",
         "## evidence_status", "", "| status | rows |", "|---|---|", _tab(run["evidence_status"]), "",
         "## qualification_status", "", "| status | rows |", "|---|---|", _tab(run["qualification_status"]), "",
         "## final_disposition", "", "| disposition | rows |", "|---|---|", _tab(run["final_disposition"]), "",
         "## mapping granularity", "", "| granularity | rows |", "|---|---|",
         _tab(Counter(r["mapping_granularity"] for r in rows)), "",
         f"Rows with at least one passing node whose name carries the route / refusal-id leaf (heuristic): "
         f"{sum(1 for r in rows if int(r['route_named_nodes']))} of {len(rows)}.", "",
         "## gap classes", "", "| class | entries |", "|---|---|", _tab(run["gap_classes"]), ""]
    L += ["## gaps (route level)", "", "| route | class | detail | note | candidate evidence |", "|---|---|---|---|---|"]
    for g in gaps:
        if g["level"] == "route":
            L.append(f"| {g['id']} | {g['gap_class']} | {_md(g['detail'])} | {_md(g['annotation_note'])} | {_md(g['candidate'])} |")
    L += ["", "## gaps (node level)", "", "| node | class | detail |", "|---|---|---|"]
    for g in gaps:
        if g["level"] == "node":
            L.append(f"| {g['id']} | {g['gap_class']} | {_md(g['detail'])} |")
    L += ["", "## families", "", "| family | routes | evidence_status | qualification_status | nodes | decisions | gaps |",
          "|---|---|---|---|---|---|---|"]
    for f in frows:
        L.append(f"| {f['family_id']} | {f['routes']} | {f['evidence_status']} | {f['qualification_status']} | "
                 f"{f['unique_nodes']} ({f['node_status']}) | {f['decision_ids']} | {f['gaps']} |")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--matrix", required=True)
    p.add_argument("--sor", required=True, help="suite-of-record run dir (junit/*.xml + declared_skips.json)")
    p.add_argument("--registers", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--annotations")
    p.add_argument("--supplement")
    p.add_argument("--skips")
    p.add_argument("--label", default="")
    a = p.parse_args(argv)
    run = reconcile(a.matrix, a.sor, a.registers, a.out, a.annotations, a.supplement, a.skips, a.label)
    print(json.dumps({k: run[k] for k in ("rows", "families", "evidence_status", "qualification_status", "gap_classes")},
                     indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
