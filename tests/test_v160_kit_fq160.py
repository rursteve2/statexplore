"""v1.6.0 KIT: qualification runner 1.0.0-F160.0 overlay (tools/fq160): stage rules, acceptance-contract rule
(SX-ACC-1.6.0-1 = SX-ACC-1.5.1-1 + V16 with the OWN-160-14 substitution), declared-skip roster, roster freeze from a clean
tree, suite-of-record generator, JUnit reconciliation, binding (placeholders, rebind refused), runner assembly.
Synthetic trees / JUnit only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) is used when available (declared skip
otherwise) to prove the inherited acceptance contract and stage lists equal the sealed F151 ones."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ = ROOT / "tools" / "fq160"
sys.path.insert(0, str(FQ))
import bind_f160 as B  # noqa: E402
import check_junit as CJ  # noqa: E402
import f160_rules as R  # noqa: E402
import mk_runner as MR  # noqa: E402
import mk_suite_of_record as MS  # noqa: E402
import roster_freeze as RF  # noqa: E402

F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")


def _f151(name):
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    with zipfile.ZipFile(F151_ZIP) as z:
        return z.read("StatExplore-1.5.1-Qualification-Runner/" + name)


# ---- stage rules -------------------------------------------------------------------------------------------------------------
def test_F160_stage_rules_new_and_inherited():
    assert R.suite_stage("tests/test_v160_infra2_privacy_gate.py") == "v160_infra2"
    assert R.suite_stage("tests/test_v160_infra_d01.py") == "v160_infra"
    assert R.suite_stage("tests/test_v160_kit.py") == "v160_kit" and R.suite_stage("tests/test_v160_kit_fq160.py") == "v160_kit"
    assert R.suite_stage("tests/test_v160_med_m01.py") == "v160_med" and R.suite_stage("tests/test_v160_zzz.py") == "v160_other"
    assert R.suite_stage("tests/test_v150_migui_persist.py") == "v150_migui" and R.suite_stage("tests/test_v151_kit.py") == "v151_kit"
    assert R.suite_stage("tests/test_gui.py") is None
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
    g = R.suite_groups(files)
    assert R.check_suite_files(g) == len(files)
    assert not g["v160_other"], g["v160_other"]                               # every current v1.6 file has its workstream
    bad = copy.deepcopy(g); bad["suite_g1"].append(g["v160_rel"][0])
    with pytest.raises(R.Refused, match="ROSTER_DUPLICATE_ROW"):
        R.check_suite_files(bad)
    bad = copy.deepcopy(g); bad["v160_agree"].append(bad["v160_rel"].pop())
    with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
        R.check_suite_files(bad)


def test_F160_inherited_stage_rules_equal_f151():
    src = _f151("f151.py").decode("utf-8")
    ns: dict = {"__file__": str(ROOT / "tools" / "fq160" / "f151.py"), "__name__": "f151"}
    exec(compile(src.split("# ------------------------------------------------------------------------------------------------- acceptance kit (a)")[0]
                 .replace("B = load_binding()", "B = {}"), "f151", "exec"), ns)        # the rules part only (no binding read)
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py") if not p.name.startswith("test_v160_"))
    old = ns["suite_groups"](files); new = R.suite_groups(files)
    assert {k: v for k, v in new.items() if not k.startswith("v160_")} == old    # v1.5.x files: same stages, same round-robin


# ---- acceptance contract --------------------------------------------------------------------------------------------------
def _contracts():
    from statexplore.acceptance import contract

    new = R.contract_from_module(contract)
    inh = {"contract": "SX-ACC-1.5.1-1", "inventory": {c: v for c, v in new["inventory"].items() if c != "V16"},
           "measurements": dict(new["measurements"]), "fixtures": contract.inherited_pins(),
           "case_fixtures": {c: v for c, v in contract.inherited_case_fixtures().items() if c != "V16"},
           "manual_fixtures": dict(new["manual_fixtures"])}
    return new, inh


def test_F160_acceptance_rule_positive_and_red():
    new, inh = _contracts()
    assert R.check_acceptance_contract(new, inh) == {"checks": 439, "measurements": 12, "inherited_checks": 408, "new": {"V16": 31}}
    reds = []
    n = copy.deepcopy(new); n["inventory"]["57"][0] = "57.renamed"; reds.append(n)
    n = copy.deepcopy(new); n["inventory"]["V16"] = n["inventory"]["V16"][::-1]; reds.append(n)
    n = copy.deepcopy(new); n["inventory"]["Z16"] = ["Z16.x"]; reds.append(n)
    n = copy.deepcopy(new); n["measurements"]["V16"] = ["V16.t"]; reds.append(n)
    n = copy.deepcopy(new); n["fixtures"]["StatExplore_Test48D_GEE.csv"] = "0" * 64; reds.append(n)
    n = copy.deepcopy(new); n["fixtures"]["StatExplore_Test50S_Reproducibility.sxp"] = "1" * 64; reds.append(n)
    n = copy.deepcopy(new); n["case_fixtures"]["57"] = ["StatExplore_Test50S_Reproducibility.sxp", "AUD135_06_two_sheets.xlsx"]; reds.append(n)
    n = copy.deepcopy(new); n["inventory"]["G16"] = ["G16.x"]; reds.append(n)
    for n in reds:
        with pytest.raises(R.Refused, match="CONTRACT_MISMATCH"):
            R.check_acceptance_contract(n, inh)


def test_F160_acceptance_rule_against_the_sealed_f151_contract():
    sealed = json.loads(_f151("contracts/acceptance_f151.json"))
    assert sealed["status"] == "BOUND" and sealed["contract"] == "SX-ACC-1.5.1-1"
    new, _inh = _contracts()
    new.pop("case_fixtures")
    assert R.check_acceptance_contract(new, sealed)["checks"] == 439


# ---- declared skips / JUnit reconciliation --------------------------------------------------------------------------------
def _declared(tmp, rows):
    p = tmp / "declared.json"; p.write_text(json.dumps({"version": "F160-SKIPS/1", "skips": rows}), encoding="utf-8"); return p


def test_F160_declared_skip_roster_validation(tmp_path):
    ok = {"node": "tests/test_a.py::test_x", "category": "REAL_DISPLAY", "justification": "needs the display", "max": 1}
    R.load_declared(_declared(tmp_path, [ok]))
    for bad in ({**ok, "category": "WHATEVER"}, {**ok, "justification": " "}, {**ok, "max": 0},
                {**ok, "category": "OWNER_APPROVED", "justification": "the owner said so"}, {k: v for k, v in ok.items() if k != "max"}):
        with pytest.raises(R.Refused, match="BINDING_MALFORMED"):
            R.load_declared(_declared(tmp_path, [bad]))
    assert R.category_of("pandas >= 3: copy-on-write is always on") == "RUNTIME_CONDITION"
    assert R.category_of("historical v1.5.0 records: bound to the v1.5.0 build source") == "HISTORICAL_BINDING"
    assert R.category_of("something new") is None


def _junit(path: Path, cases):
    """cases: [(classname, name, outcome)]"""
    body = []
    for cls, name, out in cases:
        inner = {"FAIL": '<failure message="boom"/>', "ERROR": '<error message="err"/>', "SKIP": '<skipped message="why"/>', "PASS": ""}[out]
        body.append(f'<testcase classname="{cls}" name="{name}" time="0.1">{inner}</testcase>')
    head = dict(tests=len(cases), failures=sum(o == "FAIL" for *_x, o in cases), errors=sum(o == "ERROR" for *_x, o in cases),
                skipped=sum(o == "SKIP" for *_x, o in cases))
    path.write_text(f'<?xml version="1.0"?><testsuites><testsuite name="pytest" tests="{head["tests"]}" failures="{head["failures"]}" '
                    f'errors="{head["errors"]}" skipped="{head["skipped"]}">' + "".join(body) + "</testsuite></testsuites>", encoding="utf-8")


def test_F160_junit_reconciliation(tmp_path):
    roster = {"runner": R.VERSION, "total": 4, "stages": {"suite_g1": {"files": ["tests/test_a.py"], "nodes": [
        "tests/test_a.py::test_x", "tests/test_a.py::test_y[1]", "tests/test_a.py::C::test_z"]},
        "v160_rel": {"files": ["tests/test_v160_rel_a.py"], "nodes": ["tests/test_v160_rel_a.py::test_R01"]}}}
    decl = R.load_declared(_declared(tmp_path, [{"node": "tests/test_a.py::test_y*", "category": "REAL_DISPLAY", "justification": "display", "max": 1}]))
    j = tmp_path / "junit"; j.mkdir()
    _junit(j / "suite_g1.xml", [("tests.test_a", "test_x", "PASS"), ("tests.test_a", "test_y[1]", "SKIP"), ("tests.test_a.C", "test_z", "PASS")])
    _junit(j / "v160_rel.xml", [("tests.test_v160_rel_a", "test_R01", "PASS")])
    r = CJ.reconcile(roster, decl, j)
    assert r["verdict"] == "RECONCILED" and r["totals"]["PASS"] == 3 and r["totals"]["SKIP"] == 1, r
    _junit(j / "suite_g1.xml", [("tests.test_a", "test_x", "SKIP"), ("tests.test_a", "test_y[1]", "SKIP"), ("tests.test_a.C", "test_z", "FAIL")])
    r = CJ.reconcile(roster, decl, j)
    assert r["verdict"] == "NOT_RECONCILED" and r["skips"]["undeclared"] == ["tests/test_a.py::test_x"]
    assert any("FAIL" in p for p in r["problems"])
    (j / "v160_rel.xml").unlink()
    r = CJ.reconcile(roster, decl, j)
    assert r["totals"]["NOT_RUN"] == 1 and any("NOT_RUN" in p for p in r["problems"])
    _junit(j / "v160_rel.xml", [("tests.test_v160_rel_a", "test_R01", "PASS"), ("tests.test_v160_rel_a", "test_extra", "PASS")])
    assert any("outside the frozen roster" in p for p in CJ.reconcile(roster, decl, j)["problems"])
    t = (j / "v160_rel.xml").read_text().replace('tests="2"', 'tests="5"'); (j / "v160_rel.xml").write_text(t)
    assert any("header totals" in p for p in CJ.reconcile(roster, decl, j)["problems"])


# ---- roster freeze + suite-of-record generator on a synthetic clean tree ---------------------------------------------------
def _tree(root: Path):
    (root / "tests").mkdir(parents=True); (root / "src" / "pkg").mkdir(parents=True); (root / "qa/ata_adapter/tests").mkdir(parents=True)
    (root / "src/pkg/__init__.py").write_text("X = 1\n")
    (root / "tests/test_alpha.py").write_text("import pytest\n\ndef test_a():\n    pass\n\n@pytest.mark.parametrize('k', [1, 2])\ndef test_b(k):\n    pass\n")
    (root / "tests/test_v160_rel_x.py").write_text("import pytest\n\ndef test_R01():\n    pytest.skip('opt-in real-display test')\n")
    for ws in ("infra2", "infra", "agree", "efa", "mixed", "long", "power", "ifix", "close", "kit"):
        (root / f"tests/test_v160_{ws}_x.py").write_text("def test_ok():\n    pass\n")
    (root / "qa/ata_adapter/tests/test_q.py").write_text("def test_q():\n    pass\n")


def test_F160_roster_freeze_and_suite_of_record(tmp_path):
    src = tmp_path / R.SOURCE_ROOT; _tree(src)
    decl = _declared(tmp_path, [{"node": "tests/test_v160_rel_x.py::test_R01", "category": "REAL_DISPLAY", "justification": "opt-in real-display test", "max": 1}])
    roster = RF.freeze(src, decl, tmp_path / "roster.json", sys.executable, tmp_path / "rw")
    assert roster["stages"]["suite_g1"]["nodes"] == ["tests/test_alpha.py::test_a", "tests/test_alpha.py::test_b[1]", "tests/test_alpha.py::test_b[2]"]
    assert roster["stages"]["v160_rel"]["count"] == 1 and roster["stages"]["ata_configured"]["count"] == 1 and roster["total"] == 15
    # a declaration that matches nothing is refused (the roster is written for diagnosis, not frozen)
    bad = _declared(tmp_path, [{"node": "tests/test_alpha.py::test_gone", "category": "REAL_DISPLAY", "justification": "x", "max": 1}])
    with pytest.raises(R.Refused, match="ROSTER_INVALID"):
        RF.freeze(src, bad, tmp_path / "roster_bad.json", sys.executable, tmp_path / "rw2")
    decl = _declared(tmp_path, [{"node": "tests/test_v160_rel_x.py::test_R01", "category": "REAL_DISPLAY", "justification": "opt-in real-display test", "max": 1}])
    # source ZIP like `git archive --prefix=statexplore-1.6.0/` with the commit as comment
    z = tmp_path / "statexplore-1.6.0-source.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for p in sorted(src.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                zf.write(p, p.relative_to(tmp_path).as_posix())
        zf.comment = b"0123456789abcdef0123456789abcdef01234567"
    work = tmp_path / "sor"
    rc = MS.main([str(z), str(tmp_path / "roster.json"), str(decl), str(work), "--python", sys.executable, "--expect-commit", "0123456789ab"])
    assert rc == 0
    bat = (work / "suite_of_record.bat").read_text(encoding="utf-8")
    assert "setlocal" in bat and "--junitxml=" in bat and "check_junit.py" in bat and "tests\\test_v160_rel_x.py" in bat
    assert "QT_QPA_PLATFORM=offscreen" in bat and "OPENBLAS_NUM_THREADS=1" in bat and "v160_med EMPTY_STAGE" in bat
    man = json.loads((work / "suite_manifest.json").read_text(encoding="utf-8"))
    assert man["expected_nodes"] == 15 and man["commit"].startswith("0123456789ab")
    # a changed tree (a test file added after the freeze) refuses; a wrong commit refuses
    z2 = tmp_path / "z2" / "statexplore-1.6.0-source.zip"; z2.parent.mkdir()
    with zipfile.ZipFile(z) as a, zipfile.ZipFile(z2, "w") as b:
        for i in a.infolist():
            b.writestr(i, a.read(i))
        b.writestr("statexplore-1.6.0/tests/test_new.py", "def test_n():\n    pass\n"); b.comment = a.comment
    assert MS.main([str(z2), str(tmp_path / "roster.json"), str(decl), str(tmp_path / "sor2"), "--python", sys.executable]) == 1
    assert MS.main([str(z), str(tmp_path / "roster.json"), str(decl), str(tmp_path / "sor3"), "--python", sys.executable, "--expect-commit", "ffffffffffff"]) == 1


# ---- binding / assembly ---------------------------------------------------------------------------------------------------
def test_F160_binding_placeholders_and_rebind(tmp_path):
    b = B.skeleton()
    ph = B.placeholders(b)
    assert ph and all(B.owner(p) for p in ph)
    assert b["perf"]["disposition"]["status"] == b["offline"]["disposition"]["status"] == "REQUIRED"   # no deferral carries
    B.put(b, "source_suites.total_nodes", 7600); B.put(b, "source_suites.total_nodes", 7600)          # same value: no-op
    with pytest.raises(R.Refused, match="REBIND"):
        B.put(b, "source_suites.total_nodes", 7601)
    # acceptance subcommand on the candidate contract source (this tree) with the inherited contract derived from it
    new, inh = _contracts()
    p = tmp_path / "acceptance_f151.json"; p.write_text(json.dumps({"status": "BOUND", **inh}), encoding="utf-8")
    old = B.HERE
    try:
        B.HERE = tmp_path; (tmp_path / "contracts").mkdir()
        a = type("A", (), {"contract": ROOT / "src/statexplore/acceptance/contract.py", "inherited": p})
        B.cmd_acceptance(b, a)
    finally:
        B.HERE = old
    assert (b["acceptance_kit"]["checks"], b["acceptance_kit"]["measurements"]) == (439, 12)
    assert json.loads((tmp_path / "contracts/acceptance_f160.json").read_text())["contract"] == "SX-ACC-1.6.0-1"


def test_F160_stage_inventory_q1_q2():
    inv = MR.stage_inventory()
    assert set(R.V160_STAGES) <= set(inv["Q1"]) and {"frozen_acceptance", "ata", "ata_configured", "pf018", "identity_g0"} <= set(inv["Q1"])
    assert {"q2_v160_adversarial", "q2_v160_independent_seeds", "portable_relocated", "path_long", "native_dialogs"} <= set(inv["Q2"])
    assert all(v["status"] == "REQUIRED" for v in inv["separate_rounds"].values())
    assert len(inv["Q1"]) == len(set(inv["Q1"])) and len(inv["Q2"]) == len(set(inv["Q2"]))


def test_F160_inherited_q1_q2_lists_equal_f151():
    d = json.loads(_f151("contracts/stage_inventory_f151.json"))
    assert MR.INHERITED_Q1 == d["Q1"] and MR.INHERITED_Q2 == d["Q2"]


def test_F160_runner_assembly(tmp_path):
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    assert MR.main([F151_ZIP, str(tmp_path)]) == 0
    d = tmp_path / MR.RUNNER_DIR
    assert (d / "f151.py").is_file() and (d / "f160_rules.py").is_file() and (d / "BINDING_F160.json").is_file()
    assert json.loads((d / "BINDING_F160.json").read_text())["binding_status"] == "UNBOUND"
    assert MR.main([F151_ZIP, str(tmp_path)]) == 1                                            # assembled once
    r = subprocess.run([sys.executable, "-B", str(d / "bind_f160.py"), "coverage"], capture_output=True, text=True, cwd=d)
    assert r.returncode == 0 and "0 without an owning subcommand" in r.stdout
