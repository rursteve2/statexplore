"""v1.5.0 release records: registers, release notes, final acceptance record / checklist, README (Q01, Q02, Q08).

- The committed registers are exactly what docs/v1.5.0/make_registers.py builds (no hand edits).
- Every test node a register or a release document cites exists in tests/ (parametrised ids: collected by pytest).
- No PASS without evidence: a PASS needs every qualification stage evidenced and every cited test passed in supplied
  JUnit; while a stage is PENDING the row is NOT_RUN (positive / negative controls on the generator itself).
- The final acceptance record, checklist and release notes carry no owner signature (delegated authorization only).
- The manual acceptance guide and README embed no 40-hex commit hash; privacy: no e-mail addresses, user-profile paths
  or this account's user / computer name in any v1.5.0 record or README.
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
D = ROOT / "docs" / "v1.5.0"
REGS = ["requirements_traceability_v1.5.0.csv", "method_coverage_v1.5.0.csv", "mi_route_matrix_v1.5.0.csv",
        "defect_register_v1.5.0.csv", "decision_register_v1.5.0.csv", "Gate_Register_v1.5.0.csv",
        "Test_Register_v1.5.0.csv", "capability_register_v1.5.0.csv", "Run_Register_v1.5.0.csv",
        *(f"rev4/{n}" for n in ("rev4_capability_crosswalk.csv", "rev4_acceptance_groups_crosswalk.csv",
                                "rev4_decision_execution_crosswalk.csv", "rev4_inherited_gaps_crosswalk.csv",
                                "nc_ata_w_crosswalk.csv"))]
RECORDS = ["RELEASE_NOTES_v1.5.0.md", "Final_Acceptance_Record_v1.5.0.md", "Final_Release_Acceptance_Checklist_v1.5.0.md"]

# v1.5.1 (historical binding, docs/v1.5.1/HISTORICAL_TEST_BINDING.md): the published v1.5.0 registers describe the v1.5.0
# build. Two tests rebuild / compare them against the LIVE registries, which v1.5.1 extends (new refusal ids
# mi.option.group_imputed / mi.option.posthoc_tukey, SX150-AUD-008 / -014), so they run only on the v1.5.0 build tree
# (computed: src_digest of this tree == the build's); test_V151_docs_v150_registers_are_history_not_regenerated asserts
# the fail-closed counterpart on every later tree. The v1.5.0 registers are never edited.
from tests.v151_binding import V150_BUILD_ONLY, on_v150_build  # noqa: E402
from tests.v160_binding import V151_BUILD_ONLY as V151_BUILD_ONLY_V160  # noqa: E402


def _gen(name="make_registers_v150_docs"):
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


# ---- reproducibility and test references --------------------------------------------------------------------------
@V150_BUILD_ONLY
def test_Q02_docs_registers_are_reproducible(g):
    built = g.build()
    assert sorted(built) == sorted(REGS)
    for name in REGS:
        assert (D / name).read_text(encoding="utf-8") == built[name], f"{name}: regenerate with make_registers.py"


def _cited(g) -> set[str]:
    refs = set()
    for name, field in g.TEST_FIELDS.items():
        for r in _read(name):
            refs |= set(g.split(r[field]))
    for p in [D / n for n in RECORDS] + [ROOT / "README.md"]:
        text = p.read_text(encoding="utf-8")
        refs |= {m.group(1) for m in re.finditer(r"`(tests/[\w/]+\.py(?:::[\w*]+(?:\[[^\]`]*\])?)?)`", text)}
    return refs


def test_Q02_docs_every_cited_test_node_exists(g):
    refs = _cited(g)
    assert len(refs) > 200
    problems = [p for p in (g.ref_problem(r) for r in sorted(refs)) if p]
    assert not problems, problems
    param = sorted(r for r in refs if "[" in r and not r.endswith("[*]") and r.startswith("tests/"))
    files = sorted({r.split("::")[0] for r in param})
    if files:
        out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *files],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, timeout=600)
        collected = {x.strip() for x in out.stdout.splitlines() if "::" in x}
        assert collected, out.stdout[-2000:] + out.stderr[-2000:]
        missing = [r for r in param if r not in collected]
        assert not missing, missing


def test_Q02_docs_reference_checker_refuses_what_does_not_exist(g):
    assert g.ref_problem("tests/test_v150_docs.py::test_Q02_docs_registers_are_reproducible") is None
    assert g.ref_problem("tests/test_v150_mi_plan.py::test_M05_*") is None
    assert "no such test" in g.ref_problem("tests/test_v150_mi_plan.py::test_M05_does_not_exist")
    assert "no test starts" in g.ref_problem("tests/test_v150_mi_plan.py::test_Z99_*")
    assert "does not exist" in g.ref_problem("tests/test_v150_nothing.py")
    assert "not a tests/" in g.ref_problem("src/statexplore/mi/plan.py")
    assert "not collected" in g.ref_problem("tests/test_v150_teach_library.py::test_T02_matrix06_row_has_a_lesson[ZZ]",
                                            collected=set())


# ---- no PASS without evidence -------------------------------------------------------------------------------------
def test_Q08_docs_no_pass_without_evidence(g):
    pending = [s for s, v in g.QUAL.items() if v == g.PENDING]
    assert set(g.STATUS_KEYS) >= {"requirements_traceability_v1.5.0.csv", "capability_register_v1.5.0.csv",
                                  "Run_Register_v1.5.0.csv", "rev4/rev4_capability_crosswalk.csv"}
    for name, cols in g.STATUS_KEYS.items():
        for r in _read(name):
            st = r[cols[0]]
            assert st.split(" ", 1)[0] in g.STATUS_VOCAB, (name, st)
            if st.startswith("PASS"):
                assert r["qualification_pending"] == "none", (name, r)
            if r["qualification_pending"] != "none":
                assert st in ("NOT_RUN", "BLOCKED") and "PENDING:" in r["qualification_pending"], (name, r)
            if st.startswith("NOT_APPLICABLE"):
                assert r.get("v150_disposition", "").startswith("NOT_IN_V1_5_SCOPE"), (name, r)
    for r in _read("Gate_Register_v1.5.0.csv"):
        assert not r["raw_status"].startswith("PASS")
        if r["qualification_pending"] != "none":
            assert "PENDING:" in r["evidence"] and r["raw_status"] == "NOT_RUN", r["gate"]
    if pending:   # the qualification has not run: nothing may read PASS anywhere
        for name in REGS:
            for r in _read(name):
                for k, v in r.items():
                    if k.endswith("status") or k == "disposition":
                        assert not re.match(r"PASS\b", v), (name, k, v)
    if "Q1" in pending:
        assert all(r["Q1_status"] == "NOT_RUN" for r in _read("Test_Register_v1.5.0.csv")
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


def test_Q08_docs_pass_needs_every_stage_and_every_cited_test(g, tmp_path, monkeypatch):
    refs = ["tests/test_v150_mi_mcar.py::test_M03_little_matches_native_norm_em_reference"]
    junit, summ = g.import_junit([str(_junit(tmp_path, [(refs[0], "passed", "")]))])
    assert summ[0]["passed"] == 1 and refs[0] in junit
    # negative: stages pending -> NOT_RUN even when the tests passed (pending set explicitly: the registers may be filled)
    monkeypatch.setitem(g.QUAL, "Q1", g.PENDING)
    monkeypatch.setitem(g.QUAL, "Q2", g.PENDING)
    assert g.qual_status(("Q1", "Q2"), refs, junit) == "NOT_RUN"
    monkeypatch.setitem(g.QUAL, "Q1", "E:\\evidence\\q1.zip sha256 0")
    assert g.qual_status(("Q1", "Q2"), refs, junit) == "NOT_RUN"
    monkeypatch.setitem(g.QUAL, "Q2", "E:\\evidence\\q2.zip sha256 0")
    # positive control: all stages evidenced and the cited test passed
    assert g.qual_status(("Q1", "Q2"), refs, junit) == "PASS"
    # negative: no JUnit, a missing result, a failure, a skip
    assert g.qual_status(("Q1", "Q2"), refs, None) == "REVIEW_REQUIRED"
    assert g.qual_status(("Q1", "Q2"), refs + ["tests/test_v150_mi_mcar.py::test_M03_all_missing_rows_excluded_and_counted"],
                         junit) == "REVIEW_REQUIRED"
    bad, _ = g.import_junit([str(_junit(tmp_path, [(refs[0], "failed", "")], "g2.xml"))])
    assert g.qual_status(("Q1", "Q2"), refs, bad) == "FAIL"
    sk, _ = g.import_junit([str(_junit(tmp_path, [(refs[0], "skipped", "no R")], "g3.xml"))])
    assert g.qual_status(("Q1", "Q2"), refs, sk) == "REVIEW_REQUIRED"
    # a gate stays NOT_RUN while any of its stages is pending
    monkeypatch.setitem(g.QUAL, "PERF", g.PENDING)
    gates = {r["gate"]: r for r in g.build_gates()}
    assert gates["G4"]["raw_status"] == "NOT_RUN" and "PENDING:PERF" in gates["G4"]["qualification_pending"]


def test_Q08_docs_junit_import_drops_host_and_sanitizes_reasons(g, tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", "C:\\Users\\Probeperson")
    monkeypatch.setenv("USERNAME", "Probeperson")
    monkeypatch.setenv("COMPUTERNAME", "PROBEHOST7")
    node = "tests/test_v150_mi_mcar.py::test_M03_all_missing_rows_excluded_and_counted"
    p = _junit(tmp_path, [(node, "skipped", "needs C:\\Users\\Probeperson\\AppData file on PROBEHOST7")],
               host="PROBEHOST7")
    junit, _ = g.import_junit([str(p)])
    reason = junit[node][2]
    assert "Probeperson" not in reason and "PROBEHOST7" not in reason and "<user>" in reason and "<host>" in reason
    text = g.render(["node_id", "group", "outcome", "reason"],
                    [{"node_id": k, "group": v[0], "outcome": v[1], "reason": v[2]} for k, v in junit.items()])
    assert "PROBEHOST7" not in text and not g.privacy_problems(text, "x")
    assert g.privacy_problems("contact someone@mail.invalid.org", "x")
    assert g.privacy_problems("C:\\Users\\Probeperson\\x", "x") and g.privacy_problems("/home/probe/x", "x")
    assert g.privacy_problems("run on probehost7", "x")


# ---- release gate row ---------------------------------------------------------------------------------------------
def test_Q08_docs_release_gate_row_is_derived_from_the_defect_register(g):
    trace = {r["requirement_id"]: r for r in _read("requirements_traceability_v1.5.0.csv")}
    gate = trace["REL-G1"]
    defects = _read("defect_register_v1.5.0.csv")
    opened = [d for d in defects if d["status"] not in ("CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_VERIFICATION")]
    grade = {d["id"]: (re.match(r"\s*P([0-4])\b", d["severity"]) or [None, None])[1] for d in opened}
    o02 = sorted(i for i, v in grade.items() if v in ("0", "1", "2"))
    o3 = sorted(i for i, v in grade.items() if v == "3")
    assert f"open P0-P2: {len(o02)} {o02}" in gate["notes"]
    assert f"open (unapproved) P3: {len(o3)} {o3}" in gate["notes"]
    pend = [s for s, v in g.QUAL.items() if v == g.PENDING]
    assert gate["status"] == ("BLOCKED" if o02 or o3 or pend else "REVIEW_REQUIRED")
    assert {d["status"] for d in defects} <= {"OPEN", "CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_VERIFICATION"}
    ids = {d["id"] for d in defects}
    assert {"F140-OD-01", "F140-AUD-T01", "F140-QUAL-01", "F140-QUAL-04"} <= ids
    q1 = next(d for d in defects if d["id"] == "F140-QUAL-01")
    assert q1["severity"].startswith("P4") and "OWN-150-05" in q1["decision_ids"]
    for d in defects:   # a corrected defect names its red and green evidence and its regression tests
        if d["status"] == "CORRECTED_PENDING_VERIFICATION":
            assert d["red_evidence"] and d["green_evidence"] and d["regression_tests"], d["id"]


# ---- decisions ----------------------------------------------------------------------------------------------------
def test_Q02_docs_decision_register_records_owner_and_integrator_decisions():
    dec = {r["decision_id"]: r for r in _read("decision_register_v1.5.0.csv")}
    assert all(f"OD{i:02d}" in dec for i in range(1, 27))
    owner = [r for r in dec.values() if r["kind"] == "OWNER_DECISION"]
    assert len(owner) == 12 and all(r["status"] == "APPROVED" for r in owner)   # OWN-150-09 perf deferral, OWN-150-10 PF102, OWN-150-11 edu-code list, OWN-150-12 offline deferral
    texts = " ".join(r["topic"] + " " + r["decision"] for r in owner).lower()
    for k in ("placeholder", "mi-r12", "p4 monitoring", "real-display runs", "rterm.exe", "sanitized public derivative",
              "idle window", "firewall"):
        assert k in texts, k
    ints = [r for r in dec.values() if r["kind"] == "INTEGRATOR_DEFAULT" and r["decision_id"] <= "INT-150-10"]
    assert len(ints) == 10 and all(r["status"] == "PROPOSED_PENDING_OWNER_RATIFICATION" for r in ints)
    assert dec["INT-150-11"]["status"] == "APPROVED (OWN-150-11)" and "mblogit" in dec["INT-150-11"]["decision"]
    assert "HISTORICAL_TEST_BINDING" in dec["INT-150-12"]["evidence"]
    refs = set()
    for name in ("requirements_traceability_v1.5.0.csv", "mi_route_matrix_v1.5.0.csv", "defect_register_v1.5.0.csv",
                 "Gate_Register_v1.5.0.csv"):
        for r in _read(name):
            for k in ("owner_exception_id", "decision_ids", "approved_deviation_id"):
                refs |= {x.strip() for x in (r.get(k) or "").split(";") if x.strip()}
    assert refs and not refs - set(dec), refs - set(dec)


def test_M09_docs_route_matrix_covers_every_route_and_refusals_are_reasoned():
    routes = {r["route_id"]: r for r in _read("mi_route_matrix_v1.5.0.csv")}
    assert set(routes) == {f"MI-R{i:02d}" for i in range(1, 23)}
    for i in ("MI-R12", "MI-R13", "MI-R14", "MI-R20"):
        assert routes[i]["disposition"].startswith("REFUSED_WITH_REASON") and "OWN-150-04" in routes[i]["decision_ids"]
    for r in routes.values():
        assert r["actual_tests"], r["route_id"]
        if r["scope_priority"].startswith("MANDATORY"):
            assert r["implementation_status"] == "implemented+tested", r["route_id"]


OWN16010_ROUTES = ("mixed.mblogit", "other.mixed_comparison", "other.model_comparison", "other.approach_comparison",
                   "other.count", "eda.eda_plot", "other.teaching_plot")
OWN16010_METHODS = {"C49", "C48", "X02", "X08", "X11", "X05"}


def test_T02_docs_method_coverage_has_every_matrix_row_and_the_live_code_status(g):
    rows = {r["method_id"]: r for r in _read("method_coverage_v1.5.0.csv")}
    assert len(rows) == 97
    from statexplore.export import edu_code, edu_code_routes

    routes = edu_code_routes.ROUTES if hasattr(edu_code_routes, "ROUTES") else edu_code_routes._routes()
    live: dict[str, set] = {}
    for r in routes.values():
        for m in r.method_ids:
            live.setdefault(m, set()).add(r.status)
    for m, r in rows.items():
        claim, s, tpl = r["edu_code_actual"], live.get(m, set()), edu_code.template_for_method(m).status
        assert claim == g.EDU_CODE[m], m
        if claim == "EXACT_EQUIVALENT":
            assert s == {"EXACT_EQUIVALENT"}, (m, s)
        if "EXACT_EQUIVALENT" in claim:
            assert "EXACT_EQUIVALENT" in s, (m, s)
        if claim.startswith("NOT_AVAILABLE"):
            assert tpl == "NOT_AVAILABLE", (m, tpl)
        if "ILLUSTRATIVE_TEMPLATE" in claim:
            assert tpl == "ILLUSTRATIVE_TEMPLATE", (m, tpl)
        if "NOT_AVAILABLE" in claim:   # v1.6.0 (OWN-160-10): 7 formerly NOT_AVAILABLE routes now have verified code
            assert "NOT_AVAILABLE" in s or tpl == "NOT_AVAILABLE" or m in OWN16010_METHODS, (m, s, tpl)
    own = {k: r for k, r in routes.items() if k in OWN16010_ROUTES}
    assert len(own) == 7 and all(r.status == "EXACT_EQUIVALENT" for r in own.values())
    assert {m for r in own.values() for m in r.method_ids} == OWN16010_METHODS


# ---- records: signatures, PENDING markers, assets -------------------------------------------------------------------
def test_Q08_docs_records_carry_no_owner_signature():
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        assert "delegated authorization" in text.lower(), name
        for line in text.splitlines():
            low = line.lower()
            if re.search(r"\b(?:signature|signatures|sign-off|signed (?:by|off)|signs? (?:off|here)|countersign\w*)\b", low):
                assert re.search(r"\b(?:no|not|never|without|unsigned|none)\b", low), (name, line)
        assert not re.search(r"(?im)^\s*(?:/s/|signed:)", text), name


def test_Q08_docs_release_notes_assets_and_pending_markers():
    notes = (D / "RELEASE_NOTES_v1.5.0.md").read_text(encoding="utf-8")
    for a in ("StatExplore-1.5.0-portable.zip", "statexplore-1.5.0-source.zip", "StatExplore-1.5.0-Acceptance-Kit.zip",
              "StatExplore-1.5.0-ATA-Pilot-Kit.zip", "Permanent_Fixtures_v0.17.0", "StatExplore-1.5.0-Evidence.zip",
              "SHA256SUMS.txt"):
        assert a in notes, a
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        markers = [m for m in re.findall(r"@@PENDING\S*", text) if not m.startswith("@@PENDING:<name>")]
        assert all(re.match(r"@@PENDING:[a-z0-9_]+(?![a-z0-9_])", m) for m in markers), (name, markers)
    assert re.search(r"@@PENDING:", notes)
    for sec in ("Known limitations", "Refused", "Decisions", "Compatibility", "Verification", "Test summary"):
        assert sec.lower() in notes.lower(), sec
    dec = {r["decision_id"] for r in _read("decision_register_v1.5.0.csv")}
    dfs = {r["id"] for r in _read("defect_register_v1.5.0.csv")}
    for name in RECORDS:
        text = (D / name).read_text(encoding="utf-8")
        for i in set(re.findall(r"\b(?:OWN|INT|INH)-150-\d\d\b|\bOD\d\d\b", text)):
            assert i in dec, (name, i)
        for i in set(re.findall(r"\b(?:F140-[A-Z]+-[A-Z0-9-]*\d|V150-[A-Z]+-[A-Z0-9-]*\d+)\b", text)):
            assert i in dfs, (name, i)
        for m in re.finditer(r"\]\(([\w./\-]+\.(?:md|csv|py))\)", text):
            assert (D / m.group(1)).exists(), (name, m.group(1))


def test_Q08_docs_readme_names_the_version_and_tagged_downloads():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    # v1.5.1 (INT-151-12): the stable successor README names 1.5.1 with its tagged downloads and keeps 1.5.0 linked
    cur = next((v for v in ("1.9.0", "1.8.1", "1.8.0", "1.7.1", "1.7.0", "1.6.3", "1.6.2", "1.6.1", "1.6.0", "1.5.1") if f"**Current version: {v}**" in readme), "1.5.0")   # v1.6.0 successor
    assert f"**Current version: {cur}**" in readme and "New in 1.5.0" in readme
    # v1.6.1 successor: while 1.6.1 is a private (unpublished) candidate, the tagged downloads are those of 1.6.0;
    # v1.6.2 successor: the same for a private 1.6.2 candidate (tagged downloads of 1.6.1); v1.6.3: the same (1.6.2); v1.7.0: the same (1.6.3); v1.7.1: the same (1.7.0)
    prev = {"1.6.1": "1.6.0", "1.6.2": "1.6.1", "1.6.3": "1.6.2", "1.7.0": "1.6.3", "1.7.1": "1.7.0", "1.8.0": "1.7.1", "1.8.1": "1.8.0", "1.9.0": "1.8.1"}
    pub = prev[cur] if cur in prev and f"**Download ({cur}):** not available yet" in readme else cur
    assert "releases/tag/v1.5.0" in readme and f"releases/tag/v{pub}" in readme
    for a in (f"StatExplore-{pub}-portable.zip", f"statexplore-{pub}-source.zip", f"StatExplore-{pub}-Acceptance-Kit.zip"):
        assert a in readme, a
    assert "docs/v1.5.0/RELEASE_NOTES_v1.5.0.md" in readme
    for m in re.finditer(r"\]\((docs/v1\.5\.0/[\w./\-]+)\)", readme):
        assert (ROOT / m.group(1)).exists(), m.group(1)
    # state-neutral (FAUD-08 rule of v1.4.0: README ships inside the portable)
    assert not re.search(r"1\.5\.0 (?:stable )?(?:is|has been) published", readme, re.I)
    # history kept (the v1.4.0 / beta.3 records read it)
    assert "New in 1.4.0 final corrections" in readme and "New in 1.4.0-beta.3" in readme


# ---- guide and privacy --------------------------------------------------------------------------------------------
def test_Q08_docs_guide_and_readme_embed_no_commit_hash():
    for p in (D / "manual_acceptance_v1.5.0.md", ROOT / "README.md"):
        assert not re.search(r"\b[0-9a-f]{40}\b", p.read_text(encoding="utf-8")), p.name


def test_Q08_docs_privacy_no_user_paths_or_e_mails(g):
    files = sorted(p for p in D.rglob("*") if p.is_file() and p.suffix in (".md", ".csv", ".py", ".json", ".txt"))
    files.append(ROOT / "README.md")
    problems = []
    for p in files:
        problems += g.privacy_problems(p.read_text(encoding="utf-8", errors="replace"), str(p.relative_to(ROOT)))
    assert not problems, problems


# ---- capability register, Rev4 crosswalks, run register -----------------------------------------------------------
@V150_BUILD_ONLY
def test_A03_docs_capability_register_has_every_live_registry_id():
    from statexplore.core import registry as R
    from statexplore.export import edu_code_routes as E
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    caps = {r["id"]: r for r in _read("capability_register_v1.5.0.csv")}
    want = (set(R.UI_REFUSALS) | set(MI_CAPABILITIES) | set(METRIC_REFUSALS) | set(ROUTE_IDS.values())
            | set(ROUTE_REFUSAL_IDS.values()) | {f"mi_pool:{k}" for k in R.registry()}
            | {r.route_id for r in E.routes().values() if r.status == "NOT_AVAILABLE"})
    assert len(want) > 150 and not want - set(caps), sorted(want - set(caps))
    assert all(R.refusal_id(i) for i in set(R.UI_REFUSALS) | set(MI_CAPABILITIES) | set(METRIC_REFUSALS)
               | set(ROUTE_REFUSAL_IDS.values()))
    for k in R.registry():
        cid, _ = R.mi_pool_refusal(k)
        st = caps[f"mi_pool:{k}"]["status"]
        assert st == (f"REFUSAL ({cid})" if cid else "AVAILABLE"), (k, st)
    for i, c in MI_CAPABILITIES.items():
        assert caps[i]["capability"] == c.reason and caps[i]["status"] == c.kind.upper(), i
    # the v1.4.0 register is carried unchanged, field by field
    old = list(csv.DictReader((ROOT / "docs" / "v1.4.0" / "capability_register_v1.4.0.csv").open(encoding="utf-8")))
    for r in old:
        assert {k: caps[r["id"]][k] for k in r} == r, r["id"]
        assert caps[r["id"]]["v150_kind"] == "CARRIED_V140"


def test_Q03_docs_rev4_crosswalks_carried_with_v150_status():
    for p in sorted((ROOT / "docs" / "v1.4.0" / "rev4").glob("*.csv")):
        old = list(csv.DictReader(p.open(encoding="utf-8")))
        new = _read(f"rev4/{p.name}")
        assert [r["rev4_id"] for r in new] == [r["rev4_id"] for r in old], p.name
        for o, n in zip(old, new):
            assert {k: n[k] for k in o} == o, (p.name, o["rev4_id"])
            if o["f140_disposition"] == "NOT_IN_V1_4_SCOPE":
                assert n["v150_status"].startswith("NOT_APPLICABLE")
            else:
                assert n["v150_disposition"].startswith("CARRIED_") and (
                    n["v150_status"] == "NOT_RUN") == ("PENDING:FULL_SUITE" in n["qualification_pending"])


def test_Q04_docs_run_register_has_every_qualification_run(g):
    runs = {r["run_key"]: r for r in _read("Run_Register_v1.5.0.csv")}
    assert set(runs) == {"FULL_SUITE", "KIT_FROZEN", "ATA_CONFIGURED", "ATA_PILOT", "Q1", "Q2", "PERF", "OFFLINE",
                         "REAL_DISPLAY", "PF17_500", "AI_REVIEW"}
    for k, r in runs.items():
        filled = all(r[f] != g.PENDING for f in g.RUN_FIELDS)
        assert r["status"] == ("REVIEW_REQUIRED" if filled else "NOT_RUN"), k
        if g.QUAL.get(k, g.PENDING) != g.PENDING:   # a stage with evidence must have its run recorded
            assert filled, k


# ---- v1.5.1 fail-closed counterpart of the two historical-binding tests -----------------------------------------------
V150_CAPABILITY_REGISTER_SHA256 = "65922be5a1d5f6c612d67fac879e3d3f16b60c3dddf7a341522cfba5ee1701fe"   # docs/v1.5.0/capability_register_v1.5.0.csv as published (6cb4473)
V151_NEW_LIVE_IDS = {"mi.option.group_imputed", "mi.option.posthoc_tukey"}   # SX150-AUD-008 / SX150-AUD-014 (WS routes)


# v1.6.0: this v1.5.1 counterpart is itself true only on the v1.5.1 build tree (exactly the two v1.5.1 live ids);
# bound there (docs/v1.6.0/HISTORICAL_TEST_BINDING.md); tests/test_v160_ifix_docs.py is its v1.6.0 counterpart.
@V151_BUILD_ONLY_V160
def test_V151_docs_v150_registers_are_history_not_regenerated(g):
    """On a tree that is not the v1.5.0 build, the v1.5.0 generator must NOT certify the live code: rebuilding gives a
    capability register that differs from the published one by exactly the live ids added after v1.5.0 (no other row,
    no other register), and the published register bytes are unchanged (never regenerated in place)."""
    import hashlib

    from statexplore.core import registry as R
    from statexplore.export import edu_code_routes as E
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    assert hashlib.sha256((D / "capability_register_v1.5.0.csv").read_bytes()).hexdigest() == \
        V150_CAPABILITY_REGISTER_SHA256
    if on_v150_build():
        pytest.skip("this tree is the v1.5.0 build: the historical tests above apply")
    caps = {r["id"] for r in _read("capability_register_v1.5.0.csv")}
    live = (set(R.UI_REFUSALS) | set(MI_CAPABILITIES) | set(METRIC_REFUSALS) | set(ROUTE_IDS.values())
            | set(ROUTE_REFUSAL_IDS.values()) | {f"mi_pool:{k}" for k in R.registry()}
            | {r.route_id for r in E.routes().values() if r.status == "NOT_AVAILABLE"})
    assert live - caps == V151_NEW_LIVE_IDS, sorted(live - caps)
    built = g.build()
    differs = sorted(n for n in REGS if (D / n).read_text(encoding="utf-8") != built[n])
    assert differs == ["capability_register_v1.5.0.csv"], differs
    old = (D / "capability_register_v1.5.0.csv").read_text(encoding="utf-8").splitlines()
    new = built["capability_register_v1.5.0.csv"].splitlines()
    added = [x for x in new if x not in old]
    assert not [x for x in old if x not in new]
    assert sorted(x.split(",", 1)[0].strip('"') for x in added) == sorted(V151_NEW_LIVE_IDS), added
