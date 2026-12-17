"""Tests of tools/trace161/reconcile_traceability.py on synthetic JUnit, skips and registers (workstream trace)."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("reconcile_traceability_v161",
                                               ROOT / "tools" / "trace161" / "reconcile_traceability.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

MATRIX_FIELDS = ["route_id", "family_id", "scope", "planned_disposition", "refusal_or_flag_id", "workstream",
                 "pf_campaign", "test_node_ids", "gate", "qualification_pending"]

JUNIT = """<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" tests="9" failures="1" errors="1" skipped="3">
<testcase classname="tests.test_fam" name="test_A01_param[a]" time="0.1" />
<testcase classname="tests.test_fam" name="test_A01_param[b-1]" time="0.1" />
<testcase classname="tests.test_fam" name="test_A01_refuse_cycle" time="0.1" />
<testcase classname="tests.test_fam.TestK" name="test_method" time="0.1" />
<testcase classname="tests.test_fam" name="test_B01_fails" time="0.1"><failure message="boom">x</failure></testcase>
<testcase classname="tests.test_fam" name="test_B01_errors" time="0.1"><error message="setup">x</error></testcase>
<testcase classname="tests.test_fam" name="test_C01_skip_declared[cow-off]" time="0.1"><skipped message="cow" /></testcase>
<testcase classname="tests.test_fam" name="test_C01_skip_declared[cow-on]" time="0.1" />
<testcase classname="tests.test_fam" name="test_D01_skip_undeclared" time="0.1"><skipped message="no R" /></testcase>
</testsuite></testsuites>
"""


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def _row(route, fam, planned, rid, nodes, pf="PF001", gate="G1"):
    return {"route_id": route, "family_id": fam, "scope": "CORE", "planned_disposition": planned,
            "refusal_or_flag_id": rid, "workstream": "A", "pf_campaign": pf, "test_node_ids": nodes, "gate": gate,
            "qualification_pending": "PENDING"}


@pytest.fixture()
def world(tmp_path):
    sor = tmp_path / "sor"
    (sor / "junit").mkdir(parents=True)
    (sor / "junit" / "stage_a.xml").write_text(JUNIT, encoding="utf-8")
    (sor / "declared_skips.json").write_text(json.dumps({"version": "F160-SKIPS/1", "skips": [
        {"node": "tests/test_fam.py::test_C01_skip_declared[[]cow-off]", "category": "RUNTIME_CONDITION",
         "justification": "synthetic", "max": 1}]}), encoding="utf-8")
    reg = tmp_path / "reg"
    reg.mkdir()
    _write_csv(reg / "capability_register_v9.9.9.csv",
               ["id", "family", "capability", "live_status", "roster_disposition", "roster_routes"],
               [{"id": "a01.cycle", "family": "V160_REFUSAL", "capability": "cycle refused (OWN-999-01)",
                 "live_status": "REFUSAL_OR_FLAG_ID", "roster_disposition": "REFUSE_WITH_REASON",
                 "roster_routes": "A01.refuse.cycle"},
                {"id": "b01.flag", "family": "V160_REFUSAL", "capability": "flag", "live_status": "AVAILABLE",
                 "roster_disposition": "REFUSE_WITH_REASON", "roster_routes": "B01.refuse.flag"},
                {"id": "c01.cal", "family": "V160_REFUSAL", "capability": "withheld", "live_status": "REFUSAL_OR_FLAG_ID",
                 "roster_disposition": "IMPLEMENT_CONDITIONAL", "roster_routes": "C01.cond"},
                {"id": "cap:a", "family": "V160_CAPABILITY", "capability": "A01 thing",
                 "live_status": "IMPLEMENTED_UNVERIFIED", "roster_disposition": "IMPLEMENT 1; REFUSE_WITH_REASON 1",
                 "roster_routes": "A01.* (2 routes)"}])
    _write_csv(reg / "decision_register_v9.9.9.csv", ["decision_id", "kind", "decision", "status"],
               [{"decision_id": "OWN-999-01", "kind": "OWNER_DECISION", "decision": "refuse `a01.cycle`",
                 "status": "DECIDED"},
                {"decision_id": "OWN-999-02", "kind": "OWNER_DECISION", "decision": "PF gap", "status": "DECIDED"}])
    _write_csv(reg / "defect_register_v9.9.9.csv", ["id", "kind", "area", "summary", "decision_ids", "status"],
               [{"id": "c01.cal", "kind": "CALIBRATION_REFUSAL", "area": "C01", "summary": "calibration failed",
                 "decision_ids": "OWN-999-01", "status": "ACCEPTED_DECISION"},
                {"id": "KL-PF", "kind": "KNOWN_LIMITATION", "area": "PF", "summary": "PF009 absent",
                 "decision_ids": "OWN-999-02", "status": "DISCLOSED"}])
    _write_csv(reg / "Gate_Register_v9.9.9.csv", ["gate", "raw_status", "reviewer_disposition"],
               [{"gate": "G1", "raw_status": "PASS", "reviewer_disposition": "GO"},
                {"gate": "G4", "raw_status": "DEFERRED", "reviewer_disposition": "DEFERRED_OWNER_APPROVED"}])
    ann = tmp_path / "ann.csv"
    _write_csv(ann, ["selector_type", "selector", "decision_ids", "residual_ids", "final_disposition", "gate_override",
                     "note", "source"],
               [{"selector_type": "pf_campaign", "selector": "PF009", "decision_ids": "OWN-999-02",
                 "residual_ids": "KL-PF", "note": "absent campaign", "source": "synthetic"},
                {"selector_type": "route", "selector": "G04.gate", "final_disposition": "GATE_RECORD",
                 "gate_override": "G4", "note": "perf", "source": "synthetic"}])
    rows = [
        _row("A01.param", "A01", "IMPLEMENT", "", "tests/test_fam.py::test_A01_param; tests/test_fam.py::TestK::test_method"),
        _row("A01.refuse.cycle", "A01", "REFUSE_WITH_REASON (a01.cycle)", "a01.cycle",
             "tests/test_fam.py::test_A01_refuse_cycle"),
        _row("B01.refuse.flag", "B01", "REFUSE_WITH_REASON (b01.flag)", "b01.flag", "tests/test_fam.py::test_B01_fails"),
        _row("B01.err", "B01", "IMPLEMENT", "", "tests/test_fam.py::test_B01_errors"),
        _row("C01.cond", "C01", "IMPLEMENT_CONDITIONAL", "c01.cal",
             "tests/test_fam.py::test_C01_skip_declared; tests/test_fam.py::test_A01_missing_node", pf="PF009"),
        _row("C01.skiponly", "C01", "IMPLEMENT", "", "tests/test_fam.py::test_C01_skip_declared[cow-off]"),
        _row("D01.undeclared", "D01", "IMPLEMENT", "", "tests/test_fam.py::test_D01_skip_undeclared"),
        _row("E01.none", "E01", "IMPLEMENT", "", "none named by family id (see the workstream notes)"),
        _row("E01.missing", "E01", "IMPLEMENT", "", "tests/test_fam.py::test_E01_renamed"),
        _row("G04.gate", "G04", "IMPLEMENT", "", "none named by family id (see the workstream notes)"),
        _row("Z01.refuse.ghost", "Z01", "REFUSE_WITH_REASON (z01.ghost)", "z01.ghost",
             "tests/test_fam.py::test_A01_refuse_cycle"),
    ]
    _write_csv(tmp_path / "matrix.csv", MATRIX_FIELDS, rows)
    sup = tmp_path / "sup.csv"
    _write_csv(sup, ["route_id", "test_node_ids", "source"],
               [{"route_id": "E01.none", "test_node_ids": "tests/test_fam.py::test_A01_param*", "source": "found"}])
    out = tmp_path / "out"
    run = T.reconcile(str(tmp_path / "matrix.csv"), str(sor), str(reg), str(out), str(ann), str(sup), label="synthetic")
    with (out / "routes.csv").open(encoding="utf-8") as f:
        routes = {r["route_id"]: r for r in csv.DictReader(f)}
    with (out / "nodes.csv").open(encoding="utf-8") as f:
        nodes = {r["node"]: r for r in csv.DictReader(f)}
    with (out / "gaps.csv").open(encoding="utf-8") as f:
        gaps = list(csv.DictReader(f))
    return run, routes, nodes, gaps, out


def test_node_id_rebuilt_like_check_junit():
    assert T.node_of("tests.test_x", "test_a[p]") == "tests/test_x.py::test_a[p]"
    assert T.node_of("tests.test_x.TestK", "test_m") == "tests/test_x.py::TestK::test_m"
    assert T.node_of("qa.ata_adapter.tests.test_y", "test_b") == "qa/ata_adapter/tests/test_y.py::test_b"


def test_parametrized_and_class_method_nodes_resolve(world):
    _, routes, nodes, _, _ = world
    n = nodes["tests/test_fam.py::test_A01_param"]
    assert n["status"] == "PASS" and n["cases"] == "2"          # [a] and [b-1]
    assert nodes["tests/test_fam.py::TestK::test_method"]["status"] == "PASS"
    r = routes["A01.param"]
    assert r["evidence_status"] == "TEST_EVIDENCE_ALL_PASS" and r["nodes_pass"] == "2"
    assert r["qualification_status"] == "EVIDENCE_RECONCILED_PENDING_OWNER_ACCEPTANCE"
    assert "cap:a=IMPLEMENTED_UNVERIFIED" in r["family_capability"]


def test_declared_skip_with_bracket_escape_and_partial(world):
    _, routes, nodes, gaps, _ = world
    n = nodes["tests/test_fam.py::test_C01_skip_declared"]
    assert n["status"] == "PASS_WITH_DECLARED_SKIPS" and "SKIP_DECLARED:RUNTIME_CONDITION 1" in n["detail"]
    exact = nodes["tests/test_fam.py::test_C01_skip_declared[cow-off]"]
    assert exact["status"] == "SKIP_DECLARED:RUNTIME_CONDITION"
    assert routes["C01.skiponly"]["evidence_status"] == "TEST_EVIDENCE_SKIPPED_ONLY"
    assert routes["C01.skiponly"]["qualification_status"] == "GAP_NO_PASSING_EVIDENCE"


def test_undeclared_skip_fail_error_and_missing_node(world):
    _, routes, nodes, gaps, _ = world
    assert nodes["tests/test_fam.py::test_D01_skip_undeclared"]["status"] == "SKIP_UNDECLARED"
    assert routes["D01.undeclared"]["evidence_status"] == "TEST_EVIDENCE_UNDECLARED_SKIP"
    assert routes["D01.undeclared"]["qualification_status"] == "GAP_EVIDENCE_NOT_PASSING"
    assert routes["B01.err"]["evidence_status"] == "TEST_EVIDENCE_FAIL" and routes["B01.err"]["nodes_error"] == "1"
    assert nodes["tests/test_fam.py::test_A01_missing_node"]["status"] == "NOT_IN_SOR"
    assert routes["C01.cond"]["evidence_status"] == "TEST_EVIDENCE_PARTIAL"
    assert routes["E01.missing"]["evidence_status"] == "NO_TEST_EVIDENCE"
    assert routes["E01.missing"]["evidence_reason"] == "ALL_NODES_NOT_IN_SOR"
    classes = {(g["id"], g["gap_class"]) for g in gaps}
    assert ("tests/test_fam.py::test_E01_renamed", "NODE_NOT_IN_SOR") in classes
    assert ("tests/test_fam.py::test_D01_skip_undeclared", "NODE_SKIP_UNDECLARED") in classes


def test_placeholder_row_has_no_evidence_but_reports_candidates(world):
    _, routes, _, _, _ = world
    r = routes["E01.none"]
    assert r["nodes_declared"] == "0" and r["evidence_status"] == "NO_TEST_EVIDENCE"
    assert r["evidence_reason"] == "NO_NODE_NAMED" and r["qualification_status"] == "GAP_NO_TEST_EVIDENCE"
    assert r["candidate_nodes"] == "1" and r["candidate_outcome"] == "PASS 1"   # candidate never upgrades the status


def test_disposition_mismatch_and_decision_change(world):
    _, routes, _, gaps, _ = world
    b = routes["B01.refuse.flag"]                        # planned refusal, live register says AVAILABLE
    assert "MISMATCH_PLANNED_REFUSE_LIVE_NOT_REFUSAL" in b["disposition_flag"]
    assert b["qualification_status"] == "GAP_DISPOSITION_MISMATCH"
    z = routes["Z01.refuse.ghost"]                       # refusal id absent from the register
    assert "MISMATCH_ID_NOT_IN_CAPABILITY_REGISTER:z01.ghost" in z["disposition_flag"]
    c = routes["C01.cond"]                               # conditional route refused after a failed calibration
    assert c["final_disposition"] == "REFUSED_CALIBRATION"
    assert c["disposition_flag"].startswith("CHANGED_BY_DECISION")
    assert "OWN-999-01" in c["decision_ids"] and "OWN-999-02" in c["decision_ids"]   # defect + pf_campaign annotation
    assert "KL-PF" in c["residual_ids"] and "c01.cal" in c["residual_ids"]
    assert any(g["id"] == "Z01.refuse.ghost" and g["gap_class"] == "GAP_DISPOSITION_MISMATCH" for g in gaps)


def test_refusal_verified_needs_route_named_passing_node(world):
    _, routes, _, _, _ = world
    a = routes["A01.refuse.cycle"]
    assert a["final_disposition"] == "REFUSED" and a["evidence_status"] == "REFUSAL_VERIFIED"
    assert a["decision_ids"] == "OWN-999-01" and a["decision_status"] == "OWN-999-01=DECIDED"


def test_deferred_gate_route_is_a_gap_and_nothing_says_accepted(world):
    run, routes, _, _, out = world
    g = routes["G04.gate"]
    assert g["evidence_status"] == "GATE_EVIDENCE_ONLY" and g["gate_raw_status"] == "DEFERRED"
    assert g["qualification_status"] == "GAP_GATE_DEFERRED"
    for r in routes.values():
        q = r["qualification_status"]
        assert q.startswith("GAP") or q.endswith("PENDING_OWNER_ACCEPTANCE"), q
        assert "ACCEPTED" not in q
    assert run["rows"] == len(routes) == 11 and (out / "summary.md").is_file() and (out / "families.csv").is_file()
    assert run["sor_commit"] == "ABSENT"
