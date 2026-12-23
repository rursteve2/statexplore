"""v1.6.3 reconciliation evidence (owner decision 9 = OWN-163-09.x), records only, no application code:

- 9.1 X02.backlog_p4 ("P4 backlog dispositions", v1.6.0 roster docs/v1.6.0/binding/gen/roster_b.py, PF129): the
  record-level replay of the P4 backlog that the v1.5.1 closeout carried into v1.6 (docs/v1.6.0/closeout/CARRY_FORWARD.md
  section B, 27 disclosed, not corrected P4 rows of the final docs/v1.5.1/defect_register_v1.5.1.csv). The expected ids
  and dispositions below are literal copies of that record, not derived from it; both record files are pinned (history
  is append-only), and a red control shows the replay detects a changed disposition.
- 9.3 the route-level map of the 142 conditional routes (docs/v1.6.3/qualification/make_conditional_map.py).
- 9.7 the two refusal ids of the v1.6.2 wide -> long row are compared separately by the trace tool (trace161/1.1), and
  the recheck on the v1.6.2 suite of record changes only that row's disposition flag.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V151_DEFECTS = ROOT / "docs" / "v1.5.1" / "defect_register_v1.5.1.csv"
CARRY = ROOT / "docs" / "v1.6.0" / "closeout" / "CARRY_FORWARD.md"
PINS = {V151_DEFECTS: "94021be85d6867ac784055bfe4a747f956c32d4b5b8772f897e534b6efbeb5b1",
        CARRY: "901150fcb900816f6ed6e9153d8ce7cec2f7e21c6a57905e0996a81f8d0cd571"}
BACKLOG = {   # the 27 carried P4 rows (CARRY_FORWARD.md section B): id -> v1.5.1 status
    **{i: "OPEN" for i in ("SX151-POOL-OBS-01", "SX151-POOL-OBS-02", "SX151-POOL-OBS-03", "SX151-EDU-OBS-01",
                           "SX151-TEVID-OBS-01", "SX151-TEVID-OBS-02", "SX151-TEVID-OBS-03", "SX151-TEVID-OBS-04",
                           "SX151-TEVID-OBS-05", "SX151-KIT-OBS-01", "SX151-README-OBS-01", "SX151-QUAL-OBS-01",
                           "SX151-QUAL-OBS-03", "SX151-QUAL-OBS-05", "SX151-QUAL-OBS-06", "V150-TEACH-OBS-01",
                           "V150-MIGUI-02")},
    **{i: "DISCLOSED_PENDING_OWNER_REVIEW" for i in ("SX151-PRIV-OBS-01", "SX151-KL-01", "SX151-KL-02")},
    **{i: "ACCEPTED_DECISION" for i in ("V150-PF17-01", "F140-QUAL-01", "F140-AUD-P4-3", "F140-AUD-P4-4",
                                        "F140-AUD-P4-6", "BETA3-RB-05", "M-01")},
}
NOT_CARRIED = {"G5-N6", "SX151-EVID-A02", "SX151-QUAL-OBS-02", "SX151-QUAL-OBS-04", "SX151-QUAL-OBS-07",
               "SX151-QUAL-OBS-08"}   # the six CLOSED P4 observations (A02's owner conditions are CF-08)
CF_STATUS = {"OPEN": "OPEN", "DISCLOSED_PENDING_OWNER_REVIEW": "DISCLOSED_PENDING_OWNER_REVIEW",
             "ACCEPTED_DECISION": "ACCEPTED"}


def _rows(p: Path) -> list[dict]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _cf_table(text: str) -> dict[str, tuple[str, str]]:
    """CARRY_FORWARD.md section B table: id -> (CF number, status column)."""
    out = {}
    for m in re.finditer(r"^\| (CF-\d\d) \| ([\w-]+) \| ([^|]+) \|", text, re.M):
        out[m.group(2)] = (m.group(1), m.group(3).strip())
    return out


def replay(register: list[dict], carry: str) -> list[str]:
    """Problems found replaying the P4 backlog dispositions (empty = the record replays)."""
    bad = []
    p4 = {r["id"]: r for r in register if r["actual_severity"].startswith("P4")}
    backlog = {i: r["status"] for i, r in p4.items() if r["status"] in CF_STATUS}
    if backlog != BACKLOG:
        bad.append(f"backlog differs: {sorted(set(backlog.items()) ^ set(BACKLOG.items()))}")
    closed = {i for i, r in p4.items() if r["status"] == "CLOSED"}
    if closed != NOT_CARRIED:
        bad.append(f"closed P4 differ: {sorted(closed ^ NOT_CARRIED)}")
    other = {r["status"] for i, r in p4.items() if i not in backlog and i not in closed}
    if other - {"CORRECTED_PENDING_VERIFICATION"}:
        bad.append(f"unexpected P4 statuses: {sorted(other)}")
    cf = _cf_table(carry)
    named = {"CF-03": "V150-PF17-01", "CF-04": "V150-MIGUI-02"}   # owner-named items carried in section A
    for i, st in BACKLOG.items():
        if i in named.values():
            if not re.search(r"^\| CF-0[34] \| " + re.escape(i) + r"\b", carry, re.M):
                bad.append(f"{i}: not carried as CF-03 / CF-04")
            continue
        if i not in cf:
            bad.append(f"{i}: not in the CF table")
        elif not cf[i][1].startswith(CF_STATUS[st]):
            bad.append(f"{i}: CF status {cf[i][1]!r} vs register {st!r}")
    if sorted(n for n, _ in cf.values() if n >= "CF-10") != [f"CF-{k}" for k in range(10, 35)]:
        bad.append("CF-10 … CF-34 not complete")
    if "Disclosed, not corrected P4 rows of the final v1.5.1 defect register: 27" not in carry:
        bad.append("count line (27) missing")
    if any("PASS" in r["status"].upper() for r in p4.values()):
        bad.append("a P4 row carries a PASS status")
    return bad


def test_X02_backlog_p4_record_replay_v151_p4_dispositions():
    for p, sha in PINS.items():                                     # immutable history (append-only)
        assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, p
    assert replay(_rows(V151_DEFECTS), CARRY.read_text(encoding="utf-8")) == []
    assert len(BACKLOG) == 27 and sum(1 for s in BACKLOG.values() if s == "OPEN") == 17


def test_X02_backlog_p4_red_control_detects_a_changed_disposition():
    reg, carry = _rows(V151_DEFECTS), CARRY.read_text(encoding="utf-8")
    flipped = [dict(r, status="CLOSED") if r["id"] == "SX151-KL-01" else r for r in reg]
    assert any("backlog differs" in b for b in replay(flipped, carry))
    dropped = carry.replace("| CF-33 | BETA3-RB-05 |", "| CF-33 | BETA3-RB-99 |")
    assert any("BETA3-RB-05" in b for b in replay(reg, dropped))
    passed = [dict(r, status="ACCEPTED_DECISION (PASS)") if r["id"] == "M-01" else r for r in reg]
    assert replay(passed, carry)


def test_X02_backlog_p4_never_in_a_pass_numerator_and_route_carried():
    """No later register reports a P4 row as PASS; the roster route stays in every v1.6.x matrix."""
    for v in ("1.6.0", "1.6.1", "1.6.2", "1.6.3"):
        d = ROOT / "docs" / f"v{v}"
        for r in _rows(d / f"defect_register_v{v}.csv"):
            if r.get("severity", "").startswith("P4"):
                assert not r["status"].upper().startswith("PASS"), (v, r["id"])
        tr = {r["route_id"]: r for r in _rows(d / f"requirements_traceability_v{v}.csv")}
        assert tr["X02.backlog_p4"]["planned_disposition"] == "IMPLEMENT", v
        assert tr["X02.backlog_p4"]["pf_campaign"] == "PF129", v


# ---- 9.7: both W2L refusal ids --------------------------------------------------------------------------------------

def _trace_tool():
    spec = importlib.util.spec_from_file_location("trace161_tool", ROOT / "tools" / "trace161" / "reconcile_traceability.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


W2L_ROUTE = "D03.v162.w2l_declared_coding_binding"
W2L_IDS = ("d03.reshape.invalid_spec", "d03.time.equidistant_substitution")


def test_W2L_refusal_ids_checked_separately_by_the_trace_tool():
    t = _trace_tool()
    assert t.TOOL_VERSION == "trace161/1.1"
    reg = t.Registers(str(ROOT / "docs" / "v1.6.2"))
    row = next(r for r in _rows(ROOT / "docs/v1.6.2/requirements_traceability_v1.6.2.csv") if r["route_id"] == W2L_ROUTE)
    assert t.refusal_ids(row["refusal_or_flag_id"]) == list(W2L_IDS)
    d = t.disposition(row, reg, [])
    assert d["disposition_flag"] == "CONSISTENT" and d["final_disposition"] == "REFUSED"
    assert all(f"{i}=" in d["live_ids"] for i in W2L_IDS)
    # red controls: an id named in the planned text but not declared, or a single wrong id, is still a mismatch
    one = dict(row, refusal_or_flag_id=W2L_IDS[0])
    assert "MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID" in t.disposition(one, reg, [])["disposition_flag"]
    wrong = dict(row, planned_disposition="REFUSE_WITH_REASON (d03.reshape.other_id)")
    assert "MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID" in t.disposition(wrong, reg, [])["disposition_flag"]
    single = dict(row, planned_disposition=f"REFUSE_WITH_REASON ({W2L_IDS[1]})", refusal_or_flag_id=W2L_IDS[1])
    assert t.disposition(single, reg, [])["disposition_flag"] == "CONSISTENT"
    # each id separately: at least one mapped node asserts it (literal or module constant)
    src = (ROOT / "tests" / "test_v162_aud161.py").read_text(encoding="utf-8")
    consts = {n.targets[0].id: n.value.value for n in ast.parse(src).body if isinstance(n, ast.Assign)
              and isinstance(n.value, ast.Constant) and isinstance(n.targets[0], ast.Name)}
    funcs = {n.name: ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    mapped = [n.split("::")[1] for n in row["test_node_ids"].split("; ") if n.startswith("tests/test_v162_aud161.py")]
    for rid in W2L_IDS:
        names = [c for c, v in consts.items() if v == rid]
        assert any(rid in funcs[f] or any(re.search(rf"\b{c}\b", funcs[f]) for c in names) for f in mapped), rid


def test_W2L_trace_recheck_on_the_v162_suite_of_record_changes_only_the_w2l_row():
    old = {r["route_id"]: r for r in _rows(ROOT / "docs/v1.6.2/qualification/trace_v162/routes.csv")}
    new = {r["route_id"]: r for r in _rows(ROOT / "docs/v1.6.3/qualification/trace_v162_recheck/routes.csv")}
    assert list(old) == list(new) and len(new) == 711
    diff = {k: [c for c in old[k] if old[k][c] != new[k][c]] for k in old if old[k] != new[k]}
    assert diff == {W2L_ROUTE: ["disposition_flag", "qualification_status"]}
    assert old[W2L_ROUTE]["disposition_flag"] == "MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID"     # v1.6.2 record kept
    assert new[W2L_ROUTE]["disposition_flag"] == "CONSISTENT"
    assert new[W2L_ROUTE]["qualification_status"] == "EVIDENCE_RECONCILED_PENDING_OWNER_ACCEPTANCE"
    assert (ROOT / "docs/v1.6.2/qualification/trace_v162/nodes.csv").read_bytes() == \
        (ROOT / "docs/v1.6.3/qualification/trace_v162_recheck/nodes.csv").read_bytes()


# ---- 9.3: conditional routes ---------------------------------------------------------------------------------------

def test_conditional_route_map_covers_the_142_routes_with_existing_nodes():
    spec = importlib.util.spec_from_file_location("cmap", ROOT / "docs/v1.6.3/qualification/make_conditional_map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    rows = _rows(m.OUT)
    assert m.render(m.build()) == m.OUT.read_text(encoding="utf-8"), "stale: run make_conditional_map.py"
    cond = [r["route_id"] for r in _rows(m.TRACE) if r["final_disposition"].startswith("IMPLEMENTED_CONDITIONAL")]
    assert [r["route_id"] for r in rows] == cond and len(cond) == 142
    classes = {"ROUTE_NAMED_NODE", "SHARED_INVARIANT_WITH_ROUTE_CONDITION", "OPEN"}
    srcs: dict[str, str] = {}
    for r in rows:
        assert r["mapping_class"] in classes and r["reason"], r["route_id"]
        nodes = [n for n in (r["exact_node_ids"] + "; " + r["condition_node_ids"]).split("; ") if n]
        if r["mapping_class"] == "OPEN":
            assert not r["exact_node_ids"]
            continue
        assert nodes, r["route_id"]                                   # never a mapping without a node
        if r["mapping_class"] == "SHARED_INVARIANT_WITH_ROUTE_CONDITION":
            assert r["condition_node_ids"] and not r["refusal_coverage"].startswith("NONE"), r["route_id"]
        for n in nodes:                                               # every cited node is an exact, existing test
            f, _, name = n.partition("::")
            assert "*" not in name
            srcs.setdefault(f, (ROOT / f).read_text(encoding="utf-8"))
            assert re.search(r"^\s*def " + re.escape(name.split("::")[-1]) + r"\(", srcs[f], re.M), n
