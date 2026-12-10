"""Beta.3 workstream FXF: register corrections of the second beta.3 re-audit (docs/v1.4.0-beta.3/WS_FXF_NOTES.md).

- BETA3-RB-02: the suite import must equal the collect-only node list of FINAL_COMMIT (missing / not collected nodes make
  the suite INCOMPLETE: no row COVERED).
- BETA3-RB-03: the gate B3-REQ-G1 needs passing evidence (every suite node passed or a declared skip, kit Overall PASS
  with every check PASS, ATA run ACCOUNTED / qualifying without failures).
- BETA3-RB-04: the register test fixtures do not depend on the live integrator constants.
- BETA3-RB-07: register hardening (approval text, clean kit build, privacy before writing, every ATA file re-hashed,
  JUnit outcome rules, named refusals).

Exercised on scratch copies of the generator inputs with SYNTHETIC evidence through the generator's own import commands
(the Sim harness of tests/test_b3_fxd.py); the JUnit naming rule is checked against a real pytest run.
FXD_TREE=<tree> selects whose generator is tested (red runs against the audited tree).
"""
from __future__ import annotations

import collections
import csv
import importlib.util
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


FXD = _load(HERE / "test_b3_fxd.py", "fxf_fxd_harness")
COMMIT = FXD.COMMIT
C23 = FXD.C23


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    s = FXD.Sim(tmp_path_factory.mktemp("fxf_sim"))
    s.all = s.run()
    return s


def _covered(xw) -> set:
    return {k for k, r in xw.items() if r["b3_disposition"] == "COVERED"}


def _gate(tr) -> tuple[str, str]:
    return tr["B3-REQ-G1"]["status"], tr["B3-REQ-G1"]["disposition"]


def _first(sim, p) -> str:
    return p.stdout.splitlines()[0] if p.stdout else p.stderr


def test_beta3_rb_02_suite_must_equal_the_collected_node_set(sim):
    """Honest full evidence: COMPLETE, gate met. A collected node without a JUnit result (one parametrization of a cited
    wildcard; every second node; one uncited node) or a JUnit result of no collected node gives INCOMPLETE and no
    COVERED row, the gate OPEN (red at fef4274: 214 COVERED and COMPLETE)."""
    xw0, tr0 = sim.all
    assert len(_covered(xw0)) >= 200 and _gate(tr0)[0] == "CORRECTED_PENDING_VERIFICATION", _gate(tr0)[1][-600:]
    x07 = sorted(n for n in sim.suite if n.startswith("tests/test_w1_01_contracts.py::test_option_perturbation_"
                                                       "refused_by_builder_and_registry_alike["))
    assert len(x07) >= 9
    uncited = "tests/test_b3_fxd.py::test_beta3_ra_09_test_prefixed_folder_is_resolved_with_the_collection_list"
    cases = {"one parametrization missing": {x07[0]: None},
             "all but one parametrization missing": {n: None for n in x07[1:]},
             "every second node missing": {n: None for n in sorted(sim.suite)[::2]},
             "one uncited node missing": {uncited: None},
             "a result that was not collected": {"tests/test_b3_fxd.py::test_not_collected_extra": ("passed", "")}}
    for name, mut in cases.items():
        col = list(sim.suite) if name.startswith("a result") else None
        xw, tr = sim.run(suite=mut, collected=col)
        assert not _covered(xw), (name, len(_covered(xw)))
        st, text = _gate(tr)
        assert st == "OPEN" and "suite INCOMPLETE" in text, (name, text[-400:])
    # a cited node that is missing is named on its rows
    xw, _ = sim.run(suite={C23: None})
    assert xw["rev4_capability_crosswalk.csv:C23"]["b3_disposition"] == "PARTIAL"
    assert "[missing]" in xw["rev4_capability_crosswalk.csv:C23"]["b3_missing"]


def _mini(tmp: Path) -> Path:
    """A tiny repository whose tests exercise the JUnit shapes: classes, a nested folder, parameters with '::', '.',
    '/' and '[', a call failure plus a teardown error, xfail, skip."""
    t = tmp / "tests"
    (t / "sub").mkdir(parents=True)
    (tmp / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (t / "test_mini.py").write_text(
        "import pytest\n\n"
        "@pytest.fixture\ndef broken_teardown():\n    yield\n    raise RuntimeError('teardown')\n\n"
        "def test_ok():\n    pass\n\n"
        "@pytest.mark.parametrize('p', ['a::b(c).d', 'x/y', 'q[0]'])\ndef test_param(p):\n    pass\n\n"
        "def test_fail_then_teardown_error(broken_teardown):\n    assert False\n\n"
        "@pytest.mark.xfail(reason='known', strict=True)\ndef test_xfail():\n    assert False\n\n"
        "def test_skip():\n    pytest.skip('by design')\n\n"
        "class TestK:\n    def test_m(self):\n        pass\n", encoding="utf-8")
    (t / "sub" / "test_deep.py").write_text("def test_deep():\n    pass\n", encoding="utf-8")
    return tmp


def _pytest(cwd: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def test_beta3_rb_02_junit_names_match_real_pytest_and_deselection_is_incomplete(sim, tmp_path):
    """Oracle: a real pytest collect-only list and JUnit file of a tiny repository import with every node matched (the
    generator's naming rule equals pytest's). A `-k` run (deselected nodes leave no JUnit trace) is INCOMPLETE; a
    collect-only list with a collection error or deselection is refused."""
    gen = _load(FXD.ROOT / "docs/v1.4.0-beta.3/make_registers.py", "fxf_gen_mini")
    repo = _mini(tmp_path / "mini")
    col = _pytest(repo, "tests", "--collect-only", "-q")
    (repo / "collect.txt").write_text(col.stdout, encoding="utf-8")
    nodes = gen._collected(str(repo / "collect.txt"))
    assert len(nodes) == 9 and "tests/sub/test_deep.py::test_deep" in nodes
    logs = repo / "logs"
    _pytest(repo, "tests", f"--junitxml={logs / 'g1.xml'}")
    _pytest(repo, "tests", "-k", "deep or TestK", f"--junitxml={logs / 'g2.xml'}")
    # the generator's import, run on a sim tree copy with this list and file
    b3 = sim.t / "docs/v1.4.0-beta.3"
    (b3 / "make_registers.py").write_text(sim.patched({"FINAL_COMMIT": COMMIT}), encoding="utf-8")
    p = sim._gen("--import-junit", str(logs), str(repo / "collect.txt"), "g1")
    assert p.returncode == 0 and "COMPLETE" in p.stdout and "INCOMPLETE" not in p.stdout, p.stdout + p.stderr
    rows = {r["node_id"]: r for r in FXD._rd(b3 / f"evidence_inputs/suite_nodes_{COMMIT[:7]}.csv")}
    assert set(rows) == set(nodes)
    assert {n: r["outcome"] for n, r in rows.items() if r["outcome"] != "passed"} == {
        "tests/test_mini.py::test_fail_then_teardown_error": "error",
        "tests/test_mini.py::test_xfail": "xfailed", "tests/test_mini.py::test_skip": "skipped"}
    assert rows["tests/test_mini.py::test_skip"]["reason"] == "by design"
    p = sim._gen("--import-junit", str(logs), str(repo / "collect.txt"), "g2")
    assert p.returncode == 0 and "INCOMPLETE: 7 collected nodes without a JUnit result" in p.stdout, p.stdout + p.stderr
    p = sim._gen("--import-junit", str(logs), str(repo / "collect.txt"), "g1", "g2")
    assert p.returncode != 0 and "recorded twice" in p.stdout + p.stderr
    for name, text in (("deselected", col.stdout.replace("9 tests collected", "2/9 tests collected (7 deselected)")),
                       ("error", col.stdout + "\nERROR tests/test_x.py\n1 error in 0.1s\n"),
                       ("short", "\n".join(col.stdout.splitlines()[1:]))):
        (repo / f"c_{name}.txt").write_text(text, encoding="utf-8")
        p = sim._gen("--import-junit", str(logs), str(repo / f"c_{name}.txt"), "g1")
        assert p.returncode != 0 and "not a complete collect-only list" in p.stdout + p.stderr, (name, p.stdout)
    p = sim._gen("--import-junit", str(logs), "g1")
    assert p.returncode != 0 and "usage" in p.stdout + p.stderr


def test_beta3_rb_03_gate_needs_passing_evidence(sim):
    """Each single failure keeps the gate OPEN with its reason, and only the rows citing it lose COVERED: a failed suite
    node that no row cites (no row changes), an undeclared skip, a failed kit check no row cites, a kit summary that is
    not Overall PASS, a failed ATA node, an ATA run that is REJECTED (red at fef4274: gate met with 57 failed nodes and
    the kit Overall FAIL)."""
    cov0 = _covered(sim.all[0])
    uncited = "tests/test_b3_fxd.py::test_beta3_ra_09_test_prefixed_folder_is_resolved_with_the_collection_list"
    kit_uncited = next(k for k in sim.kit_ids if k.startswith("A5.fixtures"))
    an = next(r["node_id"] for r in sim.ata_rows if "test_nc01_" in r["node_id"])
    for name, kw, reason, lost in (
            ("failed uncited node", dict(suite={uncited: ("failed", "")}), "suite: 1 nodes", set()),
            ("undeclared skip", dict(suite={uncited: ("skipped", "env not set")}), "suite: 1 nodes", set()),
            ("xfailed node", dict(suite={uncited: ("xfailed", "x")}), "suite: 1 nodes", set()),
            ("failed uncited kit check", dict(kit={kit_uncited: "FAIL"}), "kit: Overall FAIL", set()),
            ("kit summary not PASS", dict(kit_overall="FAIL"), "kit: Overall FAIL with 0 checks", set()),
            ("failed ATA node", dict(ata={an: "failed"}), "ATA: REJECTED",
             FXD._rows_citing(sim, sim.all[0], ata=[an]) & cov0)):
        xw, tr = sim.run(**kw)
        st, text = _gate(tr)
        assert st == "OPEN" and reason in text, (name, text[-500:])
        got = {k for k in cov0 if xw[k]["b3_disposition"] != "COVERED"}
        assert got == lost, (name, sorted(got)[:5])
    # failed cited node: exactly its rows lose COVERED, gate OPEN
    xw, tr = sim.run(suite={C23: ("failed", "")})
    assert {k for k in cov0 if xw[k]["b3_disposition"] != "COVERED"} == {
        "rev4_capability_crosswalk.csv:C23", "rev4_acceptance_groups_crosswalk.csv:A-02",
        "rev4_decision_execution_crosswalk.csv:A-02"} and _gate(tr)[0] == "OPEN"
    # open P3 (AUD23-05) keeps it OPEN with full evidence
    _, tr = sim.run(consts={"AUD23_05_STATUS": "OPEN"})
    assert _gate(tr)[0] == "OPEN" and "AUD23-05" in _gate(tr)[1]


def test_beta3_rb_04_fixture_is_independent_of_the_live_constants(tmp_path):
    """The generator in the tree under test holds integrator values (as after the procedure): the harness still injects
    its own constants and the all-pass simulation is COVERED with the gate met (red at fef4274: 5 errors, the fixture
    required "PENDING")."""
    s = FXD.Sim(tmp_path)
    live = {"FINAL_COMMIT": "f" * 40, "SUITE_COUNTS": "9 unique nodes: 9 passed, 0 declared skips, 0 xfailed, 0 failed",
            "KIT_RESULT": "Overall PASS 330/330", "ATA_RESULT": "395/395 passed", "AUD23_05_STATUS": "CLOSED",
            "README_STATUS": "done", "G25_DISPOSITION": ("COVERED", ""),
            "G27_DISPOSITION": ("ACCEPTED_DECISION", "owner approval of 2026-12-09")}
    src = s.src
    for k, v in live.items():
        src, n = re.subn(r'(?ms)^%s = \(["\'].*?\)\n' % k if isinstance(v, tuple) else r'(?m)^%s = ["\'].*\n' % k,
                         f"{k} = {v!r}\n", src, count=1)
        assert n == 1, k
    s.src = src
    xw, tr = s.run()
    assert len(_covered(xw)) >= 200 and _gate(tr)[0] == "CORRECTED_PENDING_VERIFICATION"


def test_beta3_rb_07_register_hardening(sim, tmp_path):
    """Empty / 'TBD' approval text does not meet the gate; a '+ local changes' kit build, a malformed or missing JUnit
    file and a zip without summary.md are refused by name; a privacy-refused suite import writes nothing; replacing or
    deleting any published ATA file after import makes the evidence incomplete; a failure followed by a skipped element
    is a failure."""
    for txt in ("", "TBD", "approval TBD later", "ok"):
        xw, tr = sim.run(consts={"G27_DISPOSITION": ("ACCEPTED_DECISION", txt)})
        g27 = [r for k, r in xw.items() if k.endswith(":G27")]
        assert g27 and all(r["b3_disposition"] == "PENDING" for r in g27), txt
        assert _gate(tr)[0] == "OPEN" and "G27 (PENDING)" in _gate(tr)[1], txt
    b3 = sim.t / "docs/v1.4.0-beta.3"
    (b3 / "make_registers.py").write_text(sim.patched({"FINAL_COMMIT": COMMIT}), encoding="utf-8")
    z = tmp_path / "dirty.zip"
    sim._kit(z, {}, build=f"1.4.0 (commit {COMMIT[:12]} + local changes)")
    p = sim._gen("--import-kit", str(z))
    assert p.returncode != 0 and "import refused" in p.stdout + p.stderr and "Traceback" not in p.stderr
    z2 = tmp_path / "nosummary.zip"
    with zipfile.ZipFile(z) as a, zipfile.ZipFile(z2, "w") as b:
        for n in ("results.csv", "environment.json"):
            b.writestr(n, a.read(n))
    p = sim._gen("--import-kit", str(z2))
    assert p.returncode != 0 and "summary.md" in p.stdout + p.stderr and "Traceback" not in p.stderr
    logs = tmp_path / "logs"
    logs.mkdir()
    (tmp_path / "c.txt").write_text("tests/test_a.py::test_x\n\n1 test collected in 0.01s\n", encoding="utf-8")
    (logs / "bad.xml").write_text("<testsuites><testsuite><testcase classname='tests.test_a' name='te", encoding="utf-8")
    for g in ("bad", "absent"):
        p = sim._gen("--import-junit", str(logs), str(tmp_path / "c.txt"), g)
        assert p.returncode != 0 and "cannot be read as JUnit XML" in p.stdout + p.stderr and "Traceback" not in \
            p.stderr, g
    suite = b3 / f"evidence_inputs/suite_nodes_{COMMIT[:7]}.csv"
    suite.unlink(missing_ok=True)
    prof = "C:\\" + "Users" + "\\qzw\\x"         # a profile path (built here: no such text in this file)
    (logs / "priv.xml").write_text("<testsuites><testsuite><testcase classname='tests.test_a' name='test_x'><skipped "
                                   f"message='{prof}'/></testcase></testsuite></testsuites>", encoding="utf-8")
    p = sim._gen("--import-junit", str(logs), str(tmp_path / "c.txt"), "priv")
    assert p.returncode != 0 and "privacy" in p.stdout + p.stderr and not suite.exists()
    (logs / "fs.xml").write_text("<testsuites><testsuite><testcase classname='tests.test_a' name='test_x'><failure "
                                 "message='f'/><skipped message='s'/></testcase></testsuite></testsuites>",
                                 encoding="utf-8")
    p = sim._gen("--import-junit", str(logs), str(tmp_path / "c.txt"), "fs")
    assert p.returncode == 0 and FXD._rd(suite)[0]["outcome"] == "failed"
    # every published ATA file is re-hashed
    for f, how in (("collect.txt", "edit"), ("subtests.json", "delete")):
        sim.run()
        a = b3 / "final_evidence/ata" / f
        a.unlink() if how == "delete" else a.write_text(a.read_text(encoding="utf-8") + "x\n", encoding="utf-8")
        out = sim.work / f"ata_{how}"
        p = sim._gen("--out", str(out))
        assert p.returncode == 0 and "final_evidence/ata files missing or not the imported bytes" in _first(sim, p), f
        rows = [r for x in (out / "rev4").glob("*.csv") for r in FXD._rd(x)]
        assert not [r for r in rows if r["b3_disposition"] == "COVERED"], f
