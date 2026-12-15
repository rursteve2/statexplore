"""v1.5.1 corrective records: registers, release notes, final acceptance record / checklist (docs/v1.5.1).

- The committed registers are exactly what docs/v1.5.1/make_registers.py builds (no hand edits).
- Every test node a register or a v1.5.1 record cites exists in tests/.
- Every audit finding (SX150-AUD-001 .. 023, SX150-EVD-001) is present exactly once; every root cause is counted once
  (one NEW_DEFECT row; adjacent routes / residuals point to it); known limitations and carried items are not counted.
- No PASS without evidence (positive / negative controls on the generator); G4 is never PASS.
- Candidate identity: the src digest is the build's rule over this tree (records commits never change the built
  source); the PENDING identity fields and stages are listed (reported); with RECORDS_FINAL the generator refuses to
  write while an identity field is PENDING, and no record may keep an @@PENDING marker.
- No owner signature; developer-side reviewer only (not independent human certification); privacy.
"""
from __future__ import annotations

import csv
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.5.1"
REGS = ["defect_register_v1.5.1.csv", "decision_register_v1.5.1.csv", "capability_register_v1.5.1.csv",
        "requirements_traceability_v1.5.1.csv", "Gate_Register_v1.5.1.csv", "Test_Register_v1.5.1.csv",
        "Run_Register_v1.5.1.csv"]
RECORDS = ["RELEASE_NOTES_v1.5.1.md", "Final_Acceptance_Record_v1.5.1.md", "Final_Release_Acceptance_Checklist_v1.5.1.md"]
AUDIT_IDS = [f"SX150-AUD-{i:03d}" for i in range(1, 24)] + ["SX150-EVD-001"]   # Consolidated_Defect_Register.csv


def _gen(name="make_registers_v151_docs"):
    spec = importlib.util.spec_from_file_location(name, D / "make_registers.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


def _read(name: str) -> list[dict]:
    with (D / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def g():
    return _gen()


# v1.6.0 (historical binding, docs/v1.6.0/HISTORICAL_TEST_BINDING.md): the published v1.5.1 registers and the recorded
# src_digest describe the v1.5.1 build. Three tests compare them with the LIVE code (which v1.6.0 extends), so they run
# only on the v1.5.1 build tree (computed: src_digest of this tree == the build's); tests/test_v160_ifix_docs.py asserts
# the fail-closed counterparts on every later tree. The v1.5.1 registers are never edited by v1.6.0 code changes.
from tests.v160_binding import V151_BUILD_ONLY as V160_BINDING  # noqa: E402


# ---- reproducibility, references, identity ------------------------------------------------------------------------
@V160_BINDING
def test_V151_docs_registers_are_reproducible(g):
    built = g.build()
    assert sorted(built) == sorted(REGS)
    for name in REGS:
        assert (D / name).read_text(encoding="utf-8") == built[name], f"{name}: regenerate with make_registers.py"


def _cited(g) -> set[str]:
    refs = set()
    for name, field in g.TEST_FIELDS.items():
        for r in _read(name):
            refs |= set(g.split(r[field]))
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        refs |= {m.group(1) for m in re.finditer(r"`(tests/[\w/]+\.py(?:::[\w*]+(?:\[[^\]`]*\])?)?)`", text)}
    return refs


def test_V151_docs_every_cited_test_node_exists(g):
    refs = _cited(g)
    assert len(refs) > 100
    problems = [p for p in (g.ref_problem(r) for r in sorted(refs)) if p]
    assert not problems, problems
    param = sorted(r for r in refs if "[" in r and not r.endswith("[*]") and r.startswith("tests/"))
    files = sorted({r.split("::")[0] for r in param})
    if files:
        out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *files],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, timeout=600)
        collected = {x.strip() for x in out.stdout.splitlines() if "::" in x}
        missing = [r for r in param if r not in collected]
        assert not missing, missing


def test_V151_docs_reference_checker_refuses_what_does_not_exist(g):
    assert g.ref_problem("tests/test_v151_docs.py::test_V151_docs_registers_are_reproducible") is None
    assert g.ref_problem("tests/test_v151_routes.py::test_SX150_AUD_007_*") is None
    assert "no such test" in g.ref_problem("tests/test_v151_routes.py::test_SX150_AUD_007_does_not_exist")
    assert "no test starts" in g.ref_problem("tests/test_v151_routes.py::test_SX150_AUD_099_*")
    assert "does not exist" in g.ref_problem("tests/test_v151_nothing.py")
    assert "not a tests/" in g.ref_problem("src/statexplore/mi/pooling.py")


@V160_BINDING
def test_V151_docs_src_digest_is_the_candidate_build(g):
    """The records describe the build commit: this tree's src/statexplore has the recorded digest (computed with the
    build rule), so the records commits did not change the built source."""
    from tests.v151_binding import src_digest

    assert re.fullmatch(r"[0-9a-f]{40}", g.IDENTITY["candidate_commit"])
    assert src_digest(ROOT) == g.IDENTITY["src_digest"]
    assert g.IDENTITY["src_digest"] != "ac6b466d08d6543df29f604a00820e9133c504a1d710f1098d56045b190f5711"   # not v1.5.0


def test_V151_docs_pending_identity_and_stages_are_listed(g, capsys):
    """Reports what is still PENDING (identity fields and qualification stages); every PENDING identity field shows
    as PENDING in the gate register; with final records nothing may stay PENDING."""
    ids = g.pending_identity()
    stages = [s for s, v in g.QUAL.items() if v == g.PENDING]
    with capsys.disabled():
        print(f"\n[v1.5.1 records] identity PENDING ({len(ids)}): {', '.join(ids) or 'none'}")
        print(f"[v1.5.1 records] stages PENDING ({len(stages)}): {', '.join(stages) or 'none'}")
    for r in _read("Gate_Register_v1.5.1.csv"):
        assert r["identity_pending"] == ("; ".join(f"PENDING:{k}" for k in ids) or "none"), r["gate"]
        assert r["candidate_commit"] == g.IDENTITY["candidate_commit"]
        assert r["artifact_sha256"] == g.IDENTITY["portable_sha256"]
    for r in _read("Test_Register_v1.5.1.csv"):
        assert r["candidate_commit"] == g.IDENTITY["candidate_commit"]
    if g.RECORDS_FINAL:
        assert not ids, ids
        for name in RECORDS:
            assert "@@PENDING" not in (D / name).read_text(encoding="utf-8"), name


def test_V151_docs_final_records_refuse_pending_identity(g, monkeypatch):
    monkeypatch.setattr(g, "RECORDS_FINAL", True)
    monkeypatch.setitem(g.IDENTITY, "portable_sha256", g.PENDING)
    with pytest.raises(SystemExit, match="identity fields still PENDING: .*portable_sha256"):
        g.build()
    # positive control: every identity filled -> the identity check passes (no SystemExit from it)
    for k in list(g.IDENTITY):
        if g.IDENTITY[k] == g.PENDING:
            monkeypatch.setitem(g.IDENTITY, k, "0" * 64)
    assert not g.pending_identity()
    built = g.build()
    assert "PENDING:" not in "".join(r["identity_pending"] for r in csv.DictReader(
        built["Gate_Register_v1.5.1.csv"].splitlines()))


# ---- findings: completeness and counting ----------------------------------------------------------------------------
def test_V151_docs_every_audit_finding_exactly_once():
    rows = _read("defect_register_v1.5.1.csv")
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
    audit = [r for r in rows if r["kind"] == "AUDIT_FINDING"]
    assert sorted(r["id"] for r in audit) == sorted(AUDIT_IDS)
    for r in audit:
        for k in ("proposed_severity", "actual_severity", "severity_rationale", "reproduction_on_241076d",
                  "reachability", "root_cause", "fix", "regression_tests", "independent_oracle", "red_evidence",
                  "green_evidence", "positive_controls", "requirement_ids"):
            assert r[k].strip(), (r["id"], k)
        assert r["status"] == "CORRECTED_PENDING_VERIFICATION", r["id"]
        assert re.match(r"P[0-4]\b", r["actual_severity"]), r["id"]
        assert r["counted_as"] == "NEW_DEFECT", r["id"]
    trace = {r["finding_id"] for r in _read("requirements_traceability_v1.5.1.csv")}
    assert set(AUDIT_IDS) <= trace


def test_V151_docs_root_causes_counted_once_and_limitations_kept_apart(g):
    rows = {r["id"]: r for r in _read("defect_register_v1.5.1.csv")}
    primary: dict[str, str] = {}
    for r in rows.values():
        assert r["kind"] in g.KINDS and r["status"] in g.DEFECT_STATUS, r["id"]
        if r["counted_as"] == "NEW_DEFECT":
            assert r["root_cause_id"] not in primary, (r["id"], primary.get(r["root_cause_id"]))
            primary[r["root_cause_id"]] = r["id"]
            assert r["kind"] in ("AUDIT_FINDING", "ADJACENT_FINDING", "REVIEW_FINDING"), r["id"]
    for r in rows.values():
        c = r["counted_as"]
        if c.startswith("SAME_ROOT_CAUSE_AS:"):
            ref = rows[c.split(":", 1)[1]]
            assert ref["root_cause_id"] == r["root_cause_id"], r["id"]
            assert ref["counted_as"] in ("NEW_DEFECT", "KNOWN_LIMITATION"), r["id"]
        else:
            assert c in ("NEW_DEFECT", "CARRIED_V150", "KNOWN_LIMITATION", "OBSERVATION"), (r["id"], c)
        if r["kind"] == "KNOWN_LIMITATION":
            assert c == "KNOWN_LIMITATION", r["id"]
        if r["kind"] == "CARRIED_V150":
            assert c == "CARRIED_V150", r["id"]
    # the adjacent / review findings the assignment names are present and point to a counted root cause
    for i in ("SX151-TEACH-A01", "SX151-TEACH-A02", *(f"SX151-TEACH-C0{k}" for k in range(1, 7)), "SX151-STORE-ADJ-01",
              "SX151-STORE-ADJ-02", "SX151-POOL-A01", "SX151-POOL-A02", "SX151-POOL-A03", "SX151-EVID-A01",
              *(f"G5-N{k}" for k in range(1, 8))):
        assert i in rows, i
    for i in ("V150-PF17-01", "V150-MIGUI-02", "V150-TEACH-OBS-01", "V150-REV-05", "V150-REV-06", "V150-REV-09",
              "F140-QUAL-01", "F140-AUD-P4-3", "F140-AUD-P4-4", "F140-AUD-P4-6", "BETA3-RB-05", "M-01"):
        assert rows[i]["counted_as"] in ("CARRIED_V150", "KNOWN_LIMITATION"), i
    assert "1e300" in rows["SX151-POOL-A01"]["summary"]
    assert rows["G5-N1"]["counted_as"] == "SAME_ROOT_CAUSE_AS:SX150-AUD-006" and "OWN-151-03" in rows["G5-N1"]["decision_ids"]
    summ = g.count_summary(list(rows.values()))
    assert summ["audit_findings"] == 24 and summ["new_defect_root_causes"] == len(primary)
    for r in rows.values():   # a corrected row names its red / green evidence and its tests
        if r["status"] == "CORRECTED_PENDING_VERIFICATION" and r["kind"] != "CARRIED_V150":
            assert r["regression_tests"] and r["red_evidence"] and r["green_evidence"], r["id"]


def test_V151_docs_release_gate_row_is_derived_from_the_defect_register(g):
    gate = {r["finding_id"]: r for r in _read("requirements_traceability_v1.5.1.csv")}["REL-G1"]
    defects = _read("defect_register_v1.5.1.csv")
    opened = [d for d in defects if d["status"] in ("OPEN", "DISCLOSED_PENDING_OWNER_REVIEW")]
    grade = {d["id"]: (re.match(r"\s*P([0-4])\b", d["actual_severity"]) or [None, None])[1] for d in opened}
    o02 = sorted(i for i, v in grade.items() if v in ("0", "1", "2"))
    o3 = sorted(i for i, v in grade.items() if v == "3")
    assert f"open P0-P2: {len(o02)} {o02}" in gate["notes"] and f"open P3: {len(o3)} {o3}" in gate["notes"]
    pend = [s for s, v in g.QUAL.items() if v == g.PENDING]
    assert gate["status"] == ("BLOCKED" if o02 or o3 or pend or g.pending_identity() else "REVIEW_REQUIRED")
    assert not o02 and not o3   # every P0-P3 is corrected (pending verification) or counted under a corrected root cause


# ---- no PASS without evidence -------------------------------------------------------------------------------------
def test_V151_docs_no_pass_without_evidence(g):
    pending = [s for s, v in g.QUAL.items() if v == g.PENDING]
    for name, cols in g.STATUS_KEYS.items():
        for r in _read(name):
            st = r[cols[0]]
            assert st.split(" ", 1)[0] in g.STATUS_VOCAB, (name, st)
            if st.startswith("PASS"):
                assert r["qualification_pending"] == "none", (name, r)
            if r["qualification_pending"] not in ("none", ""):
                assert st in ("NOT_RUN", "BLOCKED") and "PENDING:" in r["qualification_pending"], (name, r)
    if pending:
        for name in REGS:
            for r in _read(name):
                for k, v in r.items():
                    if k.endswith("status") or k == "disposition":
                        assert not re.match(r"PASS\b", v), (name, k, v)
    if "Q1" in pending:
        assert all(r["Q1_status"] == "NOT_RUN" for r in _read("Test_Register_v1.5.1.csv")
                   if r["register"] != "junit_import")


def _junit(tmp_path: Path, rows, name="g1.xml", host="BUILDHOST1") -> Path:
    cases = []
    for node, out, msg in rows:
        f, _, fn = node.partition("::")
        cls = f[:-3].replace("/", ".")
        body = {"passed": "", "failed": "<failure message='x'/>",
                "skipped": f"<skipped type='pytest.skip' message='{msg}'/>"}[out]
        cases.append(f"<testcase classname='{cls}' name='{fn}' time='0.1'>{body}</testcase>")
    p = tmp_path / name
    p.write_text(f"<testsuites><testsuite name='pytest' hostname='{host}' tests='{len(rows)}'>{''.join(cases)}"
                 "</testsuite></testsuites>", encoding="utf-8")
    return p


def test_V151_docs_pass_needs_every_stage_and_every_cited_test(g, tmp_path, monkeypatch):
    refs = ["tests/test_v151_routes.py::test_SX150_AUD_012_back_transformation_uses_the_true_double_limit"]
    junit, summ = g.import_junit([str(_junit(tmp_path, [(refs[0], "passed", "")]))])
    assert summ[0]["passed"] == 1 and refs[0] in junit
    monkeypatch.setitem(g.QUAL, "Q1", g.PENDING)
    monkeypatch.setitem(g.QUAL, "Q2", g.PENDING)
    assert g.qual_status(("Q1", "Q2"), refs, junit) == "NOT_RUN"
    monkeypatch.setitem(g.QUAL, "Q1", ("E:\\evidence\\q1.zip", "0"))
    assert g.qual_status(("Q1", "Q2"), refs, junit) == "NOT_RUN"
    monkeypatch.setitem(g.QUAL, "Q2", ("E:\\evidence\\q2.zip", "0"))
    assert g.qual_status(("Q1", "Q2"), refs, junit) == "PASS"   # positive control
    assert g.qual_status(("Q1", "Q2"), refs, None) == "REVIEW_REQUIRED"
    bad, _ = g.import_junit([str(_junit(tmp_path, [(refs[0], "failed", "")], "g2.xml"))])
    assert g.qual_status(("Q1", "Q2"), refs, bad) == "FAIL"
    sk, _ = g.import_junit([str(_junit(tmp_path, [(refs[0], "skipped", "no R")], "g3.xml"))])
    assert g.qual_status(("Q1", "Q2"), refs, sk) == "REVIEW_REQUIRED"
    # an owner-approved deferral is never promoted to PASS
    assert g.qual_status(("Q1", "Q2", "PERF"), refs, junit) == "DEFERRED_OWNER_APPROVED"


def test_V151_docs_junit_import_drops_host_and_sanitizes_reasons(g, tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", "C:\\Users\\Probeperson")
    monkeypatch.setenv("USERNAME", "Probeperson")
    monkeypatch.setenv("COMPUTERNAME", "PROBEHOST7")
    node = "tests/test_v151_routes.py::test_SX150_AUD_012_prediction_response_scale_limits"
    p = _junit(tmp_path, [(node, "skipped", "needs C:\\Users\\Probeperson\\AppData file on PROBEHOST7")],
               host="PROBEHOST7")
    junit, _ = g.import_junit([str(p)])
    reason = junit[node][2]
    assert "Probeperson" not in reason and "PROBEHOST7" not in reason and "<user>" in reason and "<host>" in reason
    assert g.privacy_problems("C:\\Users\\Probeperson\\x", "x") and g.privacy_problems("/home/probe/x", "x")
    assert g.privacy_problems("contact someone@mail.invalid.org", "x")


# ---- gates, decisions, runs, capabilities ---------------------------------------------------------------------------
def test_V151_docs_gates_G0_to_G6_and_G4_never_pass(g):
    gates = {r["gate"]: r for r in _read("Gate_Register_v1.5.1.csv")}
    assert list(gates) == [f"G{i}" for i in range(7)]
    for r in gates.values():
        assert not r["raw_status"].startswith("PASS"), r["gate"]
        if r["qualification_pending"] != "none":
            assert r["raw_status"] == "NOT_RUN" and "PENDING" in r["evidence"], r["gate"]
        assert "not an independent human certification" in r["reviewer_disposition"]
    g4 = gates["G4"]
    assert "PERF: DEFERRED_OWNER_APPROVED" in g4["evidence"] and "OFFLINE: DEFERRED_OWNER_APPROVED" in g4["evidence"]
    assert "OWN-151-01" in g4["approved_deviation_id"] and "OWN-151-02" in g4["approved_deviation_id"]
    assert g._deferred("PERF") and g._deferred("OFFLINE")
    if g.QUAL["Q2"] != g.PENDING:
        assert g4["raw_status"] == "DEFERRED_OWNER_APPROVED (part)"


def test_V151_docs_decision_register(g):
    dec = {r["decision_id"]: r for r in _read("decision_register_v1.5.1.csv")}
    for i, d in (("OWN-151-01", "2026-12-13"), ("OWN-151-02", "2026-12-13"), ("OWN-151-03", "2026-12-14"),
                 ("OWN-151-04", "2026-12-13")):
        assert dec[i]["status"] == "APPROVED" and dec[i]["date"] == d and dec[i]["kind"] == "OWNER_DECISION", i
    assert "DRAFT" in dec["OWN-151-04"]["decision"] and "c2" in dec["OWN-151-03"]["decision"]
    ints = [r for r in dec.values() if r["kind"] == "INTEGRATOR_DEFAULT"]
    assert len(ints) >= 8 and all(r["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION" for r in ints)
    text = " ".join(r["topic"] + " " + r["decision"] for r in ints).lower()
    for k in ("sx-mi-set/2", "64 eps", "tipping", "whole-number", "sx150-aud-009", "sx150-aud-012", "sx150-aud-016",
              "sx150-aud-019", "public-2", "word / pdf", "interpretation texts"):
        assert k in text, k
    refs = set()
    for name, cols in (("defect_register_v1.5.1.csv", ("decision_ids",)),
                       ("Gate_Register_v1.5.1.csv", ("approved_deviation_id",)),
                       ("requirements_traceability_v1.5.1.csv", ("decision_ids",))):
        for r in _read(name):
            for k in cols:
                refs |= {x.strip() for x in r[k].split(";") if x.strip()}
    assert refs and not refs - set(dec), refs - set(dec)
    ids = {r["id"] for r in _read("defect_register_v1.5.1.csv")}
    for r in dec.values():
        if r["kind"] in ("OWNER_DECISION", "INTEGRATOR_DEFAULT"):
            assert set(x.strip() for x in r["defect_ids"].split(";") if x.strip()) <= ids, r["decision_id"]


def test_V151_docs_run_register(g):
    runs = {r["run_key"]: r for r in _read("Run_Register_v1.5.1.csv")}
    for k in ("BUILD", "FULL_SUITE", "KIT_FROZEN", "REAL_DISPLAY", "ATA_PILOT", "ATA_CONFIGURED", "Q1", "Q2", "PERF",
              "OFFLINE", "AI_REVIEW", "EVID_PACKAGE"):
        assert k in runs, k
    for k, r in runs.items():
        filled = all(r[f] != g.PENDING for f in g.RUN_FIELDS)
        if not filled:
            assert r["status"] == "NOT_RUN" and r["qualification_pending"] == f"PENDING:{k}", k
        if g.QUAL.get(k, g.PENDING) != g.PENDING:
            assert filled, k
        if r["kind"].startswith("DEVELOPER"):
            assert "never qualification" in r["notes"], k
    assert runs["PERF"]["status"] == runs["OFFLINE"]["status"] == "DEFERRED_OWNER_APPROVED"


@V160_BINDING
def test_V151_docs_capability_register_has_every_live_id_and_carries_v150():
    from statexplore.core import registry as R
    from statexplore.export import edu_code_routes as E
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    caps = {r["id"]: r for r in _read("capability_register_v1.5.1.csv")}
    live = (set(R.UI_REFUSALS) | set(MI_CAPABILITIES) | set(METRIC_REFUSALS) | set(ROUTE_IDS.values())
            | set(ROUTE_REFUSAL_IDS.values()) | {f"mi_pool:{k}" for k in R.registry()}
            | {r.route_id for r in E.routes().values() if r.status == "NOT_AVAILABLE"})
    assert not live - set(caps), sorted(live - set(caps))
    for i in ("mi.option.group_imputed", "mi.option.posthoc_tukey"):
        assert caps[i]["v151_kind"].startswith("NEW_V151") and R.refusal_id(i), i
    old = list(csv.DictReader((ROOT / "docs" / "v1.5.0" / "capability_register_v1.5.0.csv").open(encoding="utf-8")))
    for r in old:   # carried field by field
        c = caps[r["id"]]
        assert {k: c[k] for k in r if k not in ("qualification_pending", "source_suite_outcome")} == \
            {k: r[k] for k in r if k not in ("qualification_pending", "source_suite_outcome")}, r["id"]
        assert c["v150_qualification_pending"] == r["qualification_pending"] and c["v151_kind"] == "CARRIED_V150"
        assert "NOT IN THE LIVE CODE" not in c["v151_note"], r["id"]


# ---- records ------------------------------------------------------------------------------------------------------
def test_V151_docs_records_disclosures_and_status():
    notes = (D / "RELEASE_NOTES_v1.5.1.md").read_text(encoding="utf-8")
    low = " ".join(notes.lower().split())
    for k in ("candidate", "owner review", "draft", "cannot be replayed by 1.5.0", "mi.store.schema",
              "whole-number boundaries", "reiter", "r = 0", "1e300", "margin decision", "deferred_owner_approved",
              "v1.8", "not independent human certification"):
        assert k in low, k
    for i in AUDIT_IDS:
        assert i in notes, i
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        flat = " ".join(text.lower().split())
        assert "not independent human certification" in flat or "not an independent human certification" in flat, name
        assert "owner" in flat and "candidate" in flat, name


def test_V151_docs_records_carry_no_owner_signature_and_valid_markers():
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        for line in text.splitlines():
            low = line.lower()
            if re.search(r"\b(?:signature|signatures|sign-off|signed (?:by|off)|signs? (?:off|here)|countersign\w*)\b", low):
                assert re.search(r"\b(?:no|not|never|without|unsigned|none)\b", low), (name, line)
        assert not re.search(r"(?im)^\s*(?:/s/|signed:)", text), name
        markers = [m for m in re.findall(r"@@PENDING\S*", text) if not m.startswith("@@PENDING:<name>")]
        assert all(re.match(r"@@PENDING:[a-z0-9_]+(?![a-z0-9_])", m) for m in markers), (name, markers)


def test_V151_docs_records_reference_existing_ids_links_and_pending_stages(g):
    dec = {r["decision_id"] for r in _read("decision_register_v1.5.1.csv")}
    dfs = {r["id"] for r in _read("defect_register_v1.5.1.csv")}
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        for i in set(re.findall(r"\b(?:OWN|INT|INH)-15[01]-\d\d\b", text)):
            assert i in dec, (name, i)
        for i in set(re.findall(r"\b(?:SX15[01]-[A-Z]+-[A-Z0-9-]*\d+|G5-N\d|V150-[A-Z0-9]+-[A-Z0-9-]*\d+|F140-[A-Z]+-[A-Z0-9-]*\d)\b",
                                text)):
            assert i in dfs, (name, i)
        for m in re.finditer(r"\]\(([\w./\-]+\.(?:md|csv|py))\)", text):
            assert (D / m.group(1)).exists(), (name, m.group(1))
    # while a stage is pending, the acceptance record says so (no PASS claimed for it)
    rec = (D / "Final_Acceptance_Record_v1.5.1.md").read_text(encoding="utf-8")
    for s, v in g.QUAL.items():
        if v == g.PENDING:
            assert f"@@PENDING:{s.lower()}" in rec, s


def test_V151_docs_privacy_no_user_paths_or_e_mails(g):
    files = sorted(p for p in D.rglob("*") if p.is_file() and p.suffix in (".md", ".csv", ".py", ".json", ".txt"))
    problems = []
    for p in files:
        problems += g.privacy_problems(p.read_text(encoding="utf-8", errors="replace"), str(p.relative_to(ROOT)))
    assert not problems, problems
    for name in RECORDS:   # no personal identifiers: no repository owner handle, no e-mail
        assert "github.com/" not in (D / name).read_text(encoding="utf-8"), name


def test_V151_docs_severity_totals_stated_and_equal_to_the_register():
    """37 unique new root causes (P2 9, P3 22, P4 6), recounted from the register and stated in the release records."""
    new = [r for r in _read("defect_register_v1.5.1.csv")
           if r["counted_as"] == "NEW_DEFECT"]
    grade = [re.match(r"P([0-4])", r["actual_severity"]).group(1) for r in new]
    assert (len(new), grade.count("2"), grade.count("3"), grade.count("4"), grade.count("0") + grade.count("1")) == \
        (37, 9, 22, 6, 0)
    totals = "37 unique new root causes: P2 9, P3 22, P4 6"
    for name in ("RELEASE_NOTES_v1.5.1.md", "Final_Acceptance_Record_v1.5.1.md"):
        assert totals in (D / name).read_text(encoding="utf-8"), name
