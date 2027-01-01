"""v1.4.0 final documentation deliverables: registers, Rev4 crosswalks, release notes and README.

- The v1.4.0 register generator (docs/v1.4.0/make_registers.py) reproduces its committed outputs byte for byte, carries
  every beta.3 row of the three registers and the five crosswalks unchanged, and every id it cites exists (test nodes,
  kit checks of SX-ACC-1.4.0-1, repository paths).
- No crosswalk row is COVERED before the complete final evidence is imported and passes; the directive's gate row
  F140-REQ-G1 is derived from the registers and stays OPEN while anything (incl. Q1 / Q2 and the owner's authorization)
  is missing.
- The evidence imports are bound to the build commit and refuse foreign or incomplete inputs.
- The release notes and README state the private candidate honestly (no claim that the stable is published).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16 ...) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) successor cases
F = ROOT / "docs" / "v1.4.0"
B3 = ROOT / "docs" / "v1.4.0-beta.3"
REGISTERS = ("defect_register_v1.4.0.csv", "capability_register_v1.4.0.csv", "requirements_traceability_v1.4.0.csv")
B3_REGISTERS = ("defect_register_v1.4.0-beta.3.csv", "capability_register_v1.4.0-beta.3.csv",
                "requirements_traceability_v1.4.0-beta.3.csv")
XW = ("rev4_capability_crosswalk.csv", "rev4_acceptance_groups_crosswalk.csv", "rev4_decision_execution_crosswalk.csv",
      "rev4_inherited_gaps_crosswalk.csv", "nc_ata_w_crosswalk.csv")


# v1.5.0 (historical binding): these tests rebuild the v1.4.0 records, which are bound to the v1.4.0 build's source
# (BUILD_SRC_DIGEST b1393266...). On any later tree the generator correctly refuses (src differs), so they run only on
# the v1.4.0 build/records tree; evidence: 20/20 passed on records commit ceca7f1 (docs/v1.5.0/HISTORICAL_TEST_BINDING.md).
# test_f140_docs_generator_refuses_a_non_build_tree asserts that refusal on this tree instead.
def _on_v140_build() -> bool:
    import hashlib as _h, importlib.util as _iu
    _s = _iu.spec_from_file_location("make_registers_v140_binding", ROOT / "docs" / "v1.4.0" / "make_registers.py")
    _m = _iu.module_from_spec(_s)
    _s.loader.exec_module(_m)
    return _m.SRC_DIGEST == _m.BUILD_SRC_DIGEST


V140_BUILD_ONLY = pytest.mark.skipif(not _on_v140_build(), reason="historical v1.4.0 records: bound to the v1.4.0 build source "
                                "(verified on records tree ceca7f1; see docs/v1.5.0/HISTORICAL_TEST_BINDING.md)")


def _read(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(encoding="utf-8", newline="")))


def _gen(name: str = "make_registers_f140_docs"):
    spec = importlib.util.spec_from_file_location(name, F / "make_registers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def regen(tmp_path_factory):
    out = tmp_path_factory.mktemp("f140regs")
    r = subprocess.run([sys.executable, str(F / "make_registers.py"), "--out", str(out)], capture_output=True,
                       text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    return out


@V140_BUILD_ONLY
def test_f140_docs_registers_are_reproducible(regen):
    files = sorted(p.relative_to(regen) for p in regen.rglob("*.csv"))
    assert files == sorted([Path(f) for f in REGISTERS] + [Path("rev4") / f for f in XW]), files
    for f in files:
        assert (regen / f).read_bytes() == (F / f).read_bytes(), f


def test_f140_docs_registers_carry_every_beta3_row():
    """Every beta.3 record, in order, with every beta.3 field byte for byte; ids unique; v1.4.0 columns appended. The
    only carried field that changes is the status of the two P4 residuals the owner accepted on 2026-12-11 (FAUD-09):
    BETA3-RB-05 and M-01, OPEN -> ACCEPTED_DECISION, and AUD23-05, OPEN -> CLOSED (owner decision of 2026-12-11 after the
    matched A4 qualification of the final candidate)."""
    pairs = list(zip(B3_REGISTERS, REGISTERS)) + [(f"rev4/{x}", f"rev4/{x}") for x in XW]
    for old_name, new_name in pairs:
        old, new = _read(B3 / old_name), _read(F / new_name)
        key = "rev4_id" if old_name.startswith("rev4/") else "id"
        if key == "id":
            ids = [r["id"] for r in new]
            assert len(ids) == len(set(ids)), new_name
        assert [r[key] for r in old] == [r[key] for r in new[:len(old)]], new_name
        assert list(old[0]) == list(new[0])[:len(old[0])], new_name
        assert all(k.startswith("f140_") for k in list(new[0])[len(old[0]):]), new_name
        for o, n in zip(old, new):
            for k, v in o.items():
                if key == "id" and new_name == REGISTERS[0] and k == "status" and o["id"] in ("BETA3-RB-05", "M-01"):
                    assert (v, n[k]) == ("OPEN", "ACCEPTED_DECISION"), (new_name, o[key], k)
                    continue
                if key == "id" and new_name == REGISTERS[0] and k == "status" and o["id"] == "AUD23-05":
                    assert (v, n[k]) == ("OPEN", "CLOSED"), (new_name, o[key], k)   # owner: matched A4 done, closed
                    continue
                assert n[k] == v, (new_name, o[key], k)
        if key == "rev4_id":
            assert len(new) == len(old), new_name


def test_f140_docs_new_rows_name_the_findings_and_audit():
    d = {r["id"]: r for r in _read(F / REGISTERS[0])}
    for i in ("B3-MAN-01", "B3-MAN-02", "B3-MAN-03", "B3-MAN-04"):
        assert d[i]["severity"] == "P2" and d[i]["status"] == "CORRECTED_PENDING_VERIFICATION", i
        assert d[i]["f140_red_evidence"] and d[i]["regression_tests"].startswith("tests/test_f140_"), i
    for i in ("F140-AUD-P3-1", "F140-AUD-P4-1", "F140-AUD-P4-2", "F140-AUD-P4-5"):
        assert d[i]["status"] == "CORRECTED_PENDING_VERIFICATION" and "570d0fe" in d[i]["red_evidence"], i
    # owner dispositions of 2026-12-11: accepted residuals; OD-02 implemented (display-time notice and alias legend)
    for i in ("F140-AUD-P4-3", "F140-AUD-P4-4", "F140-AUD-P4-6", "F140-AUD-T01", "F140-OD-01"):
        assert d[i]["status"] == "ACCEPTED_DECISION", i
    assert d["F140-OD-02"]["status"] == "CORRECTED_PENDING_VERIFICATION"
    for i in ("F140-QUAL-02", "F140-QUAL-03"):
        assert d[i]["status"] == "CORRECTED_PENDING_VERIFICATION" and "Q1 of 3c463cc" in d[i]["red_evidence"], i
    for i in range(1, 8):
        assert f"F140-OBS-0{i}" in d
    assert not [r["id"] for r in d.values() if r["status"] == "OPEN" and re.match(r"\s*P[0-2]\b", r["severity"])]


# ---- every cited id exists ---------------------------------------------------------------------------------------------
NODE = re.compile(r"((?:qa/ata_adapter/)?tests/[\w/]+\.py)((?:::[A-Za-z_][\w*]*)*)")
PATH = re.compile(r"(?<![\w/\\.])((?:src|tests|docs|tools|qa|packaging|scripts)/[\w./\-]+)")
ERRATUM = re.compile(r"Erratum \([^)]*\): (\w+) cites (\S+?); the (?:file|test) is (\S+?)\.(?:\s|$)")
_DEFS: dict[str, set[str] | None] = {}


def _defs(rel: str) -> set[str] | None:
    import ast

    if rel not in _DEFS:
        f = ROOT / rel
        _DEFS[rel] = None if not f.is_file() else {
            n.name for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    return _DEFS[rel]


def _kit_ids() -> set[str]:
    from statexplore.acceptance import contract

    return {c for v in contract.INVENTORY.values() for c in v} | {m for v in contract.MEASUREMENTS.values() for m in v}


def _rows() -> list[tuple[str, dict]]:
    out = [(f, r) for f in REGISTERS for r in _read(F / f)]
    return out + [(f"rev4/{x}", r) for x in XW for r in _read(F / "rev4" / x)]


def _errata() -> dict[tuple[str, str], str]:
    """(row id, column) -> missing citation excused by an erratum carried byte for byte in beta3_rationale."""
    out = {}
    for r in _read(F / REGISTERS[0]):
        for m in ERRATUM.finditer(r.get("beta3_rationale", "")):
            col, cited, repl = m.groups()
            f, _, name = repl.partition("::")
            assert (ROOT / f).is_file() and (not name or name in _defs(f)), (r["id"], repl)
            if cited in r.get(col, ""):
                out[(r["id"], col)] = cited
                out[(r["id"], "beta3_rationale")] = cited
    return out


def test_f140_docs_every_cited_id_exists():
    """Every test node (tests/ and qa/ata_adapter/tests/), kit check / measurement id of SX-ACC-1.4.0-1 and repository
    path cited in the eight CSVs exists; a carried historical citation that does not exist is allowed only with its
    erratum (carried from beta.3)."""
    kit = _kit_ids()
    prefixes = sorted({k.split(".")[0] for k in kit}, key=len, reverse=True)
    kit_rx = re.compile(r"(?<![\w.\-/])((?:%s)\.[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_*\-]+)*\*?)"
                        % "|".join(map(re.escape, prefixes)))
    errata = _errata()
    bad, n = [], {"nodes": 0, "kit": 0, "paths": 0}
    for name, r in _rows():
        rid = r.get("id") or r.get("rev4_id")
        for col, cell in r.items():
            if not cell or col is None:
                continue
            for m in NODE.finditer(cell):
                n["nodes"] += 1
                defs = _defs(m.group(1))
                if defs is None:
                    bad.append((name, rid, col, m.group(0)))
                    continue
                for part in [x for x in m.group(2).split("::") if x]:
                    stem = part.split("[")[0]
                    ok = any(d.startswith(stem.rstrip("*")) for d in defs) if stem.endswith("*") else stem in defs
                    if not ok and errata.get((rid, col)) != m.group(0):
                        bad.append((name, rid, col, m.group(0)))
            for m in kit_rx.finditer(cell):
                k = m.group(1).rstrip(".")
                n["kit"] += 1
                if k not in kit and not (k.endswith("*") and any(x.startswith(k.rstrip("*")) for x in kit)):
                    bad.append((name, rid, col, k))
            for m in PATH.finditer(cell):
                path = m.group(1).rstrip(".,;:)")
                if path.endswith(".py") and path.startswith(("tests/", "qa/ata_adapter/tests/")) or "*" in path \
                        or "<" in path:
                    continue
                n["paths"] += 1
                if (ROOT / path).exists() or (ROOT / "qa" / "ata_adapter" / path).exists() \
                        or any((ROOT / path).parent.glob((ROOT / path).name + "*")):
                    continue
                if errata.get((rid, col)) != path:
                    bad.append((name, rid, col, path))
    assert n["nodes"] > 1500 and n["kit"] > 300 and n["paths"] > 200, n      # the scan is not vacuous
    assert not bad, bad[:20]
    # every F1 check is cited somewhere in the v1.4.0 columns
    from statexplore.acceptance import contract

    cited = " ".join(v for _, r in _rows() for k, v in r.items() if k and k.startswith("f140_") and v)
    assert not [c for c in contract.INVENTORY["F1"] if c != "F1.fixtures" and c not in cited]


def test_f140_docs_release_notes_and_readme_cite_existing_ids_and_files():
    notes = (F / "RELEASE_NOTES_v1.4.0.md").read_text(encoding="utf-8")
    ids = {r["id"] for f in (REGISTERS[0], REGISTERS[2]) for r in _read(F / f)}
    cited = set(re.findall(r"\b(?:B3-MAN-0\d|F140-[A-Z]+-[A-Z0-9-]*\d)\b", notes))
    assert cited and not cited - ids, cited - ids
    for m in re.finditer(r"`(tests/[\w/]+\.py)(?:::(\w+)(\*)?)?", notes):
        defs, fn = _defs(m.group(1)), m.group(2)
        assert defs is not None and (not fn or (any(d.startswith(fn) for d in defs) if m.group(3) else fn in defs)), \
            m.group(0)
    for m in re.finditer(r"\]\(((?:docs/)?[\w./\-]+)\)", (ROOT / "README.md").read_text(encoding="utf-8")):
        if m.group(1).startswith("docs/v1.4.0"):
            assert (ROOT / m.group(1)).exists(), m.group(1)


# ---- evidence and gate ------------------------------------------------------------------------------------------------
@V140_BUILD_ONLY
def test_f140_docs_no_row_is_covered_before_its_final_evidence():
    """Rows COVERED at beta.3 are re-verified on the final candidate: without the complete imported evidence no row is
    COVERED and none reads "executed and passed"; with it, every COVERED row's cited tests / kit ids passed."""
    g = _gen()
    ev = g.Evidence()
    rows = [r for x in XW for r in _read(F / "rev4" / x)]
    assert len(rows) == 218
    covered = [r for r in rows if r["f140_disposition"] == "COVERED"]
    if not ev.complete:
        assert not [r["rev4_id"] for r in covered]
        assert not [r["rev4_id"] for r in rows if "executed and passed" in r["f140_verification"]]
        assert all(r["f140_verification"].startswith("PENDING") for r in rows if r["f140_disposition"] == g.PFE)
        assert sum(r["f140_disposition"] == g.PFE for r in rows) >= 200
    else:
        suite = {r["node_id"]: r["outcome"] for r in _read(g.B3.SUITE)}
        kit = {r["check_id"]: r["status"] for r in _read(g.B3.KIT)}
        for r in covered:
            assert r["f140_verification"].startswith("executed and passed"), r["rev4_id"]
            for p in g.split(r["f140_new_tests"]):
                rx = re.compile("^" + ".*".join(map(re.escape, p.split("*"))) + r"(\[.*\])?$")
                assert any(o == "passed" for n, o in suite.items() if rx.match(n)), (r["rev4_id"], p)
            for k in re.findall(r"([A-Za-z0-9_.\-]+) \[", r["f140_kit_checks"]):
                assert kit.get(k) == "PASS", (r["rev4_id"], k)
    assert g.Evidence().verification([], []).startswith("PENDING: no checkable named evidence")


@V140_BUILD_ONLY
def test_f140_docs_gate_row_is_derived_from_the_registers():
    """F140-REQ-G1 recomputed here from the CSVs, fail-closed: open P0-P2 / P3 / ungraded defects, crosswalk gaps (G25 /
    G27 only COVERED or ACCEPTED_DECISION), PENDING_FINAL_EVIDENCE rows, open v1.4.0 requirement rows; OPEN while any
    of them or an evidence problem exists, and necessarily OPEN without Q1 / Q2 GO and the owner's authorization."""
    g = _gen()
    defects = _read(F / REGISTERS[0])
    trace = _read(F / REGISTERS[2])
    gate = next(r for r in trace if r["id"] == "F140-REQ-G1")
    assert trace[-1]["id"] == "F140-REQ-G1"
    opened = [r for r in defects if r["status"] not in ("CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_VERIFICATION")]
    grade = {r["id"]: (re.match(r"\s*[Pp]([0-4])\b", r["severity"]) or [None, None])[1] for r in opened}
    o02 = sorted(i for i, v in grade.items() if v in ("0", "1", "2"))
    o3 = sorted(i for i, v in grade.items() if v == "3")
    unk = sorted(i for i, v in grade.items() if v is None)
    d = gate["disposition"]
    assert f"open P0-P2: {len(o02)} {o02}" in d and f"open (unapproved) P3: {len(o3)} {o3}" in d
    assert f"open with an unrecognised severity: {len(unk)} {unk}" in d
    xw = [r for x in XW for r in _read(F / "rev4" / x)]
    pfe = sum(r["f140_disposition"] == g.PFE for r in xw)
    gaps = [r["rev4_id"] for r in xw if r["f140_disposition"] != g.PFE and r["f140_disposition"] not in (
        ("COVERED", "ACCEPTED_DECISION") if r["rev4_id"] in ("G25", "G27") else ("COVERED", "NOT_IN_V1_4_SCOPE"))]
    assert f"crosswalk rows not COVERED (G25 / G27 included): {len(gaps)} " in d
    assert f"rows PENDING_FINAL_EVIDENCE: {pfe}" in d
    new = [r for r in trace if r["id"].startswith("F140-REQ-") and r["id"] != "F140-REQ-G1"]
    req = sorted(r["id"] for r in new if r["status"] not in ("CLOSED", "ACCEPTED_DECISION",
                                                             "CORRECTED_PENDING_VERIFICATION", "PRESERVED"))
    assert f"requirement rows open (incl. Q1 / Q2, owner authorization, A4, manual session): {len(req)} {req}" in d
    ev_problems = g.Evidence().gate_problems()
    assert ("evidence problems: 0 []" in d) == (not ev_problems)
    met = not (o02 or o3 or unk or gaps or pfe or req or ev_problems)
    assert gate["status"] == ("CLOSED" if met else "OPEN")
    q = {r["id"]: r for r in new}
    if not (g.Q1_RESULT.startswith("GO") and g.Q2_RESULT.startswith("GO")):
        assert q["F140-REQ-Q1"]["status"] == "OPEN" and gate["status"] == "OPEN"
    if not g.approved(g.OWNER_AUTHORIZATION):
        assert q["F140-REQ-O1"]["status"] == "OPEN" and gate["status"] == "OPEN"
    # directive section 4: one row per manual item, physical ones open until the session, section 7 ones until decided
    assert len([i for i in q if i.startswith("F140-REQ-V")]) == len(g.MANUAL_ITEMS) == 17


def test_f140_docs_gate_state_is_fail_closed():
    g = _gen()
    ok_xw = {"x.csv": [{"rev4_id": "C01", "f140_disposition": "COVERED"}]}
    ok_req = [("F140-REQ-X", "", "", "", "", "", "", "", "CORRECTED_PENDING_VERIFICATION", "")]
    assert g.gate_state([{"id": "D", "status": "CLOSED", "severity": "P1"}], ok_xw, [], ok_req)[0]
    for st, sev in (("OPEN", "P2"), ("OPEN", "P3 (candidate; owner decision)"), ("open", "P1"), ("", "P0"),
                    ("OPEN", "HIGH")):
        assert not g.gate_state([{"id": "D", "status": st, "severity": sev}], ok_xw, [], ok_req)[0], (st, sev)
    assert g.gate_state([{"id": "D", "status": "OPEN", "severity": "P4"}], ok_xw, [], ok_req)[0]
    assert not g.gate_state([], {"x.csv": [{"rev4_id": "C01", "f140_disposition": g.PFE}]}, [], ok_req)[0]
    assert not g.gate_state([], {"x.csv": [{"rev4_id": "G25", "f140_disposition": "PARTIAL"}]}, [], ok_req)[0]
    assert not g.gate_state([], ok_xw, ["suite: 1 node failed"], ok_req)[0]
    assert not g.gate_state([], ok_xw, [], [ok_req[0][:8] + ("OPEN", "")])[0]


@V140_BUILD_ONLY
def test_f140_docs_kit_import_is_bound_to_the_build():
    """The imported frozen kit run: exactly the SX-ACC-1.4.0-1 checks, all PASS, bound by the import record to the
    build commit, and KIT_RESULT states it."""
    g = _gen()
    from statexplore.acceptance import contract

    man = json.loads(g.B3.MANIFEST.read_text(encoding="utf-8"))
    assert man["commit"] == g.FINAL_COMMIT and re.fullmatch(r"[0-9a-f]{40}", g.FINAL_COMMIT)
    assert man["kit"]["sha256"] == hashlib.sha256(g.B3.KIT.read_bytes()).hexdigest()
    assert man["kit"]["build"] == f"1.4.0 (commit {g.FINAL_COMMIT[:12]})" and man["kit"]["overall"] == "PASS"
    kit = {r["check_id"]: r["status"] for r in _read(g.B3.KIT)}
    assert set(kit) == {c for k, v in contract.INVENTORY.items() if k not in V15 for c in v} and len(kit) == 345
    assert set(kit.values()) == {"PASS"}
    assert g.KIT_RESULT.startswith("Overall PASS 345/345")
    ev = g.Evidence()
    assert ev.kit_ok_ and not [w for w in ev.why if w.startswith(("kit", "KIT_RESULT"))]
    assert g.SRC_DIGEST == g.BUILD_SRC_DIGEST, "this repository's src is not the build's (registers would be stale)"


def _kit_zip(path: Path, g, **env) -> Path:
    from statexplore.acceptance import contract

    e = {"build": f"1.4.0 (commit {g.FINAL_COMMIT[:12]})", "frozen": True, "contract": "SX-ACC-1.4.0-1"}
    e.update(env)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["case", "check_id", "status"])
    for case, ids in contract.INVENTORY.items():
        if case in V15:             # SX-ACC-1.5.0-1 cases: not part of the v1.4.0 kit evidence
            continue
        for c in ids:
            w.writerow([case, c, "PASS"])
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("results.csv", buf.getvalue())
        z.writestr("environment.json", json.dumps(e))
        z.writestr("summary.md", "**Overall: PASS** - 345 PASS\n")
    return path


def test_f140_docs_imports_refuse_foreign_evidence_and_record_the_suite_tree(tmp_path, monkeypatch):
    """The importers write only into the (here: scratch) evidence folder: a kit run of another contract, of another
    commit or not frozen is refused; a suite import records SUITE_COMMIT and an uncollected / missing node makes the
    suite INCOMPLETE."""
    g = _gen("make_registers_f140_import")
    inp = tmp_path / "evidence_inputs"
    for k, v in {"INPUTS": inp, "SUITE": inp / "suite_nodes_x.csv", "KIT": inp / "kit_results_x.csv",
                 "MANIFEST": inp / "imports_x.json", "HERE": tmp_path}.items():
        monkeypatch.setattr(g.B3, k, v)
    for bad in ({"contract": "SX-ACC-1.4.0b3-1"}, {"frozen": False}, {"build": "1.4.0 (commit 0eaad5b1750a)"},
                {"build": f"1.4.0 (commit {g.FINAL_COMMIT[:12]}) + local changes"}):
        with pytest.raises(SystemExit, match="import refused"):
            g._import("kit", [str(_kit_zip(tmp_path / "k.zip", g, **bad))])
    assert not inp.exists()
    g._import("kit", [str(_kit_zip(tmp_path / "k.zip", g))])
    assert json.loads((inp / "imports_x.json").read_text(encoding="utf-8"))["kit"]["checks"] == 345
    col = tmp_path / "collect.txt"
    col.write_text("tests/test_x.py::test_a\ntests/test_x.py::test_b\n\n2 tests collected in 0.01s\n", encoding="utf-8")
    (tmp_path / "g1.xml").write_text('<testsuites><testsuite><testcase classname="tests.test_x" name="test_a"/>'
                                     '<testcase classname="tests.test_x" name="test_c"/></testsuite></testsuites>',
                                     encoding="utf-8")
    g._import("junit", [str(tmp_path), str(col), "g1"])
    rows = {r["node_id"]: r["outcome"] for r in _read(inp / "suite_nodes_x.csv")}
    assert rows == {"tests/test_x.py::test_a": "passed", "tests/test_x.py::test_b": "missing",
                    "junit:tests.test_x::test_c": "not_collected"}
    man = json.loads((inp / "imports_x.json").read_text(encoding="utf-8"))
    assert man["suite"]["tree_commit"] == g.SUITE_COMMIT and man["suite"]["collected"] == 2
    monkeypatch.setattr(g, "SUITE_COMMIT_OK", False)
    with pytest.raises(SystemExit, match="SUITE_COMMIT"):
        g._import("junit", [str(tmp_path), str(col), "g1"])


def test_f140_docs_beta3_record_reads_the_successor_readme_as_done():
    """The beta.3 registers stay reproducible with the v1.4.0 README: its current-version line names the successor, the
    beta.3 entry and markers stay."""
    spec = importlib.util.spec_from_file_location("make_registers_b3_f140docs", B3 / "make_registers.py")
    b3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b3)
    assert b3.readme_state() == "done"
    readme = re.sub(r"<!--.*?-->", "", (ROOT / "README.md").read_text(encoding="utf-8"), flags=re.S)
    assert any(x in readme for x in b3.SUCCESSOR_READMES) and "New in 1.4.0-beta.3" in readme   # v1.5.0: INT-150-13


def test_f140_docs_readme_and_notes_state_the_private_candidate_honestly():
    """FAUD-08 (audit of 5c08d39): README.md is shipped inside the portable that is published byte for byte, so it is
    state-neutral: it claims neither a private / unpublished status nor a publication. The qualification and
    publication status live only in the release notes, which are bound to the build commit and portable hash recorded
    by the registers (FINAL_COMMIT) and final_evidence/SHA256SUMS.txt - no test edit is needed after a build."""
    import importlib.util as iu

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    notes = (F / "RELEASE_NOTES_v1.4.0.md").read_text(encoding="utf-8")
    # v1.5.0 (INT-150-13): the stable successor's README names 1.5.0 and keeps the 1.4.0 entry below
    assert any(f"**Current version: {v}**" in readme for v in ("1.4.0", "1.5.0", "1.5.1", "1.6.0", "1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0"))   # v1.5.1: INT-151-12; v1.6.0; v1.6.1; v1.6.3; v1.7.0
    for stale in ("private stable candidate", "1.3.6 remains the latest", "not published yet", "candidate beta.3) is"):
        assert stale not in readme, stale
    assert "New in 1.4.0 final corrections" in readme and "docs/v1.4.0/RELEASE_NOTES_v1.4.0.md" in readme
    assert "Current version: 1.4.0, candidate beta.3" not in readme
    for claim in (r"1\.4\.0 (?:stable )?(?:is|has been) published", r"published stable release 1\.4\.0",
                  r"releases/tag/v1\.4\.0\)"):
        assert not re.search(claim, readme + notes, re.I), claim
    spec = iu.spec_from_file_location("mr_f140_readme", F / "make_registers.py")
    mr = iu.module_from_spec(spec)
    spec.loader.exec_module(mr)
    sums = (F / "final_evidence" / "SHA256SUMS.txt").read_text(encoding="utf-8")
    portable = next(ln.split()[0] for ln in sums.splitlines() if ln.strip().endswith("StatExplore-1.4.0-portable.zip"))
    assert "TO FILL" not in notes and "SHA256SUMS" in notes and mr.FINAL_COMMIT in notes and portable in notes
    for sec in ("Owner decisions", "Known limitations", "Deferred", "Reproducibility", "Internal audit summary",
                "Section 3 observations"):
        assert sec in notes, sec
    for i in ("F140-OD-01", "F140-OD-02", "F140-AUD-T01", "AUD23-05", "F140-AUD-P4-3", "BETA3-RB-05"):
        assert i in notes.split("## 10.")[1].split("## 11.")[0], i
    assert 'source(\'validation_reproduce.R\')' in notes and "--import-junit" in notes and "--import-ata" in notes


def test_f140_docs_generator_refuses_a_non_build_tree():
    """v1.5.0 counterpart of the historical-binding tests: on a tree whose src is not the v1.4.0 build, the v1.4.0
    register generator must fail closed (evidence incomplete, with the src-digest reason), never certify the records."""
    g = _gen("make_registers_f140_refuse")
    if g.SRC_DIGEST == g.BUILD_SRC_DIGEST:
        pytest.skip("this tree is the v1.4.0 build: the historical tests above apply")
    ev = g.Evidence()
    assert not ev.complete
    assert any("differs from the build's src_digest" in w for w in ev.why), ev.why
