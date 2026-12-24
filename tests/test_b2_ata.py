"""Beta.2 workstream ATA (directive 45C.2 section 5): BETA1-ATA-01, BETA1-ATA-02 (pure parts) and the JUnit evidence
accounting (BETA1-JUNIT-01: configured adapter XML header tests=393 over 378 testcase elements).

The adapter's own suites (qa/ata_adapter/tests/test_v090.py and the configured archive tests) hold the evidence controls;
this file is the source-suite regression: it needs no archive and no R.

Red on beta.1: set ATA_ADAPTER_ROOT to the beta.1 tree's qa/ata_adapter (the controller under test; default: this
checkout's) - the BETA1-ATA-01 tests then fail there (built-in sum() in x18._contrast_se, compensated on CPython >= 3.12).
The cross-interpreter test spawns every interpreter of ATA_XVER_PYTHONS (os.pathsep-separated; default: this one and,
when present, the Python 3.13 runtime named by SX_PY313).
"""
from __future__ import annotations

import ast
import csv
import importlib.util
import json
import math
import os
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ATA = Path(os.environ.get("ATA_ADAPTER_ROOT") or ROOT / "qa/ata_adapter")
TOOL = ROOT / "tools/ata_junit_reconcile.py"
BETA1 = ROOT / "docs/v1.4.0-beta.1/final_evidence/adapter"


def _pythons():
    env = [p for p in os.environ.get("ATA_XVER_PYTHONS", "").split(os.pathsep) if p]
    if env:
        return env
    out = [sys.executable]
    py313 = os.environ.get("SX_PY313") or r"E:\sx_w0c_work\py\py313\python.exe"
    if Path(py313).is_file():
        out.append(py313)
    return out


def _x18():
    if str(ATA) not in sys.path:
        sys.path.insert(0, str(ATA))
    from controller import x18
    return x18


# ---- BETA1-ATA-01 ------------------------------------------------------------------------------------------------------------
def test_beta1_ata_01_contrast_se_has_no_builtin_float_sum():
    tree = ast.parse((ATA / "controller/x18.py").read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_contrast_se")
    calls = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "sum" not in calls, "x18._contrast_se sums floats with the built-in sum() (compensated on CPython >= 3.12)"
    assert "_seqsum" in calls


PROBE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from controller import x18
rows = x18._clm_rows(open(sys.argv[2], 'rb').read())
out = []
for par in ([-0.5, 1.0, 0.8, 0.1, 0.6], [-0.3, 1.4, 0.55, -0.2, 0.9], [0.1, 2.0, 1.1, 0.7, -0.4], [-1.2, 0.3, 0.05, 1.5, -1.1]):
    out.append([repr(v) for v in x18._contrast_se(par, rows, x18.clm_vcov(par, rows), -1.0, 0.5)])
print(json.dumps({'python': sys.version.split()[0], 'se': out}))
"""


def test_beta1_ata_01_contrast_se_identical_on_every_interpreter():
    pys = _pythons()
    res = []
    for py in pys:
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        p = subprocess.run([py, "-X", "utf8", "-c", PROBE, str(ATA), str(ATA / "reference/x18/fixtures/x18_clm.csv")],
                           capture_output=True, text=True, env=env, timeout=300)
        assert p.returncode == 0, p.stderr
        res.append(json.loads(p.stdout))
    for r in res[1:]:
        assert r["se"] == res[0]["se"], (r["python"], res[0]["python"])
    if len({r["python"][:4] for r in res}) < 2:
        pytest.skip("only one interpreter version available (set ATA_XVER_PYTHONS to 3.11 and 3.13)")


def test_beta1_ata_01_left_to_right_and_exact_rational_accuracy():
    x18 = _x18()
    rows = x18._clm_rows((ATA / "reference/x18/fixtures/x18_clm.csv").read_bytes())
    par = [-0.3, 1.4, 0.55, -0.2, 0.9]
    V = x18.clm_vcov(par, rows)
    se = x18._contrast_se(par, rows, V, -1.0, 0.5)
    h = 1e-6

    def con(q):
        pa, pb = x18.std_probs(q, rows, -1.0), x18.std_probs(q, rows, 0.5)
        return [y - x for x, y in zip(pa, pb)]
    J = []
    for j in range(5):
        up = list(par); dn = list(par); up[j] += h; dn[j] -= h
        J.append([(u - d) / (2 * h) for u, d in zip(con(up), con(dn))])
    for k in range(3):
        acc = 0.0
        for i in range(5):
            for j in range(5):
                acc += J[i][k] * V[i][j] * J[j][k]
        assert se[k] == math.sqrt(acc)                                            # ATA-ARITH-1, bit for bit
        exact = sum((Fraction(J[i][k]) * Fraction(V[i][j]) * Fraction(J[j][k]) for i in range(5) for j in range(5)), Fraction(0))
        assert abs(Fraction(acc) - exact) / exact < Fraction(1, 10 ** 14)        # the contract tolerance is rel 2e-3


def test_beta1_ata_01_adapter_pure_suite():
    """The adapter's own 0.9.0 pure tests (versions, contract files, legacy 0.8.0, ATA-ARITH-1 review of every sum())."""
    import unittest
    if str(ATA) not in sys.path:
        sys.path.insert(0, str(ATA))
    spec = importlib.util.spec_from_file_location("ata_test_v090", ATA / "tests/test_v090.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    suite = unittest.TestSuite()
    for cls in (m.Pure090, m.Arith090):
        suite.addTests(unittest.TestLoader().loadTestsFromTestCase(cls))
    res = unittest.TextTestRunner(verbosity=0).run(suite)
    assert res.wasSuccessful() and res.testsRun == 12, (res.failures, res.errors)


# ---- BETA1-ATA-02 (pure: the inventories and mappings the four stale tests depend on) ----------------------------------
def test_beta1_ata_02_case_inventory_and_gui_dispatch_cover_the_plan():
    if str(ATA) not in sys.path:
        sys.path.insert(0, str(ATA))
    from controller import adapter as A, review, x14, x15, x16, x16gui, x17, x18
    maps = [r["case_id"] for r in A.readcsv(ATA / "reference/Pilot_Case_Map.csv") + A.readcsv(ATA / "reference/Refusal_Case_Map.csv")
            + x14.case_map() + x15.case_map() + x16.case_map() + x17.case_map() + x18.case_map()]
    assert sorted(maps) == sorted(A.IDS) and len(A.IDS) == 39
    assert set(A.GUI_2XX) - set(x16gui.EVALUATORS) == {"ATA-210", "ATA-215"}     # x16gui alone cannot score them
    src = (ATA / "controller/adapter.py").read_text(encoding="utf-8")
    assert "if c in x18gui.IDS:return x18gui.evaluate_gui" in src and "if c in x17gui.IDS:return x17gui.evaluate_gui" in src
    tests = (ATA / "tests/test_x16.py").read_text(encoding="utf-8")
    assert "s = A.evaluate_gui(c, d, self.refs, None, None)" in tests
    # v1.5.0 (WS kit): current archives carry ATA-CONTRACT-1.9.0; 0.9.0 archives keep 1.8.0 (legacy replay)
    # v1.6.0 (WS kit, adapter 0.11.0): current archives carry ATA-CONTRACT-1.10.0 (= 1.9.0 unchanged + ATA-220 ... ATA-224)
    # v1.7.0 (WS kit, adapter 0.12.0): current archives carry ATA-CONTRACT-1.11.0 (= 1.10.0 unchanged + ATA-228 ... ATA-233)
    assert review.CONTRACT_VERSION == "ATA-CONTRACT-1.11.0" and review.LEGACY["0.11.3"]["contract"] == "ATA-CONTRACT-1.10.0" and review.LEGACY["0.9.0"]["contract"] == x18.VERSION \
        and review._M090 == review._M080
    assert set(review._M080) - set(review._M031)                                 # a 0.8.0+ manifest is not a 0.3.1 one


# ---- BETA1-JUNIT-01: evidence accounting -------------------------------------------------------------------------------
def _tool():
    spec = importlib.util.spec_from_file_location("ata_junit_reconcile", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


XML = ('<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="pytest" errors="{e}" failures="{f}" '
       'skipped="{s}" tests="{t}" time="1.0" timestamp="2026-12-09T00:00:00" hostname="h">{cases}</testsuite></testsuites>')
CASES = {
    "p": '<testcase classname="qa.ata_adapter.tests.test_a.T" name="test_plain" time="0.1" />',
    "sub": '<testcase classname="qa.ata_adapter.tests.test_a.T" name="test_three_subtests" time="0.1" />',
    "f": '<testcase classname="qa.ata_adapter.tests.test_a.T" name="test_fail" time="0.1"><failure message="AssertionError: 1 != 2">x</failure></testcase>',
    "s": '<testcase classname="qa.ata_adapter.tests.test_b.U" name="test_skip" time="0.0"><skipped type="pytest.skip" message="ATA_X not set">s</skipped></testcase>',
}
# beta.3 (BETA2-AUD-05 decision 5): a current run must show each subtest per parent; the three passing subtests of
# test_three_subtests are given as inline pytest lines (the summary-only form is now REJECTED, test_b3_evid.py)
SUBLINES = "".join(f"qa/ata_adapter/tests/test_a.py::T::test_three_subtests SUBPASSED(i={i}) [ 50%]\n" for i in range(3))
CONSOLE = ("============================= test session starts =============================\ncollected 4 items\n\n"
           + SUBLINES + "...\n=================== {summary} in 0.18s ====================\nEXIT={exit} \n")
SUMMARY = "1 failed, 2 passed, 1 skipped, 3 subtests passed"


def _write(tmp, xml=None, console=None, skips=True):
    x = tmp / "r.xml"; c = tmp / "r.txt"; k = tmp / "skips.csv"
    x.write_text(xml if xml is not None else XML.format(e=0, f=1, s=1, t=7, cases="".join(CASES.values())), encoding="utf-8")
    c.write_text(console if console is not None else CONSOLE.format(summary=SUMMARY, exit=1), encoding="utf-8")
    with open(k, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["node_id", "justification"])
        if skips:
            w.writerow(["qa/ata_adapter/tests/test_b.py::U::test_skip", "declared optional input absent (test control)"])
    return x, c, k


def _rec(tmp, **kw):
    x, c, k = _write(tmp, **{a: kw.pop(a) for a in ("xml", "console", "skips") if a in kw})
    return _tool().reconcile(str(x), str(c), skips_path=str(k), **kw)


def test_beta1_junit_01_positive_control_subtests_accounted(tmp_path):
    r = _rec(tmp_path)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    assert (r["testcases"], r["header"]["tests"], r["subtests"]["passed"]) == (4, 7, 3)
    assert {x["node_id"]: x["outcome"] for x in r["nodes"]}["qa/ata_adapter/tests/test_a.py::T::test_fail"] == "failed"


def test_beta1_junit_01_failing_subtest_is_accounted_not_hidden(tmp_path):
    # a node whose call passed but one of its subtests failed: a <failure> element, a "passed" node report, the failed
    # subtest counted as "failed" and shown by a SUBFAILED line (pytest 9); accounted, and the failure stays visible
    cases = CASES["p"] + CASES["sub"].replace(' />', '><failure message="subtest">x</failure></testcase>') + CASES["f"] + CASES["s"]
    con = CONSOLE.format(summary="2 failed, 2 passed, 1 skipped, 2 subtests passed", exit=1).replace(
        "...", "qa/ata_adapter/tests/test_a.py::T::test_three_subtests SUBFAILED(i=1) [ 50%]").replace(
        "qa/ata_adapter/tests/test_a.py::T::test_three_subtests SUBPASSED(i=1) [ 50%]\n", "")
    r = _rec(tmp_path, xml=XML.format(e=0, f=2, s=1, t=7, cases=cases), console=con)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    assert (r["failed_subtests"], r["outcomes"]["failed"]) == (1, 2)
    r = _rec(tmp_path, xml=XML.format(e=0, f=2, s=1, t=7, cases=cases), console=con.replace("SUBFAILED(i=1)", "PASSED"))
    assert any("SUBFAILED lines 0" in m for m in r["reasons"]), r["reasons"]     # a failure the console does not show


@pytest.mark.parametrize("name, kw, reason", [
    ("doctored_header_tests", dict(xml=XML.format(e=0, f=1, s=1, t=8, cases="".join(CASES.values()))), "header: tests=8"),
    ("doctored_header_failures", dict(xml=XML.format(e=0, f=0, s=1, t=7, cases="".join(CASES.values()))), "header: failures=0"),
    ("removed_testcase", dict(xml=XML.format(e=0, f=1, s=1, t=7, cases=CASES["sub"] + CASES["f"] + CASES["s"])), "console: collected 4 items but the XML has 3"),
    ("duplicate_testcase", dict(xml=XML.format(e=0, f=1, s=1, t=7, cases="".join(CASES.values()) + CASES["p"])), "roster: duplicate testcase"),
    ("failure_erased", dict(xml=XML.format(e=0, f=1, s=1, t=7, cases=CASES["p"] + CASES["sub"] + CASES["f"].replace('<failure message="AssertionError: 1 != 2">x</failure>', '') + CASES["s"])), "console: summary"),
    ("truncated_xml", dict(xml=XML.format(e=0, f=1, s=1, t=7, cases="".join(CASES.values()))[:-40]), "integrity: XML"),
    ("truncated_console", dict(console="collected 4 items\n...\n"), "console: no pytest summary line"),
    ("console_count_edited", dict(console=CONSOLE.format(summary="0 failed, 3 passed, 1 skipped, 3 subtests passed", exit=1)), "console: summary"),
    ("unaccounted_subtests", dict(console=CONSOLE.format(summary="1 failed, 2 passed, 1 skipped", exit=1)), "unaccounted difference 3"),
    ("exit_code_contradiction", dict(console=CONSOLE.format(summary=SUMMARY, exit=0)), "console: EXIT=0"),
    ("rerun_record", dict(xml=XML.format(e=0, f=1, s=1, t=7, cases="".join(CASES.values()).replace('name="test_plain" time="0.1" />', 'name="test_plain" time="0.1"><rerunFailure message="x">y</rerunFailure></testcase>'))), "rerun records"),
    ("two_outcomes", dict(xml=XML.format(e=1, f=1, s=1, t=7, cases="".join(CASES.values()).replace("x</failure>", 'x</failure><error message="teardown">e</error>'))), "several outcome records"),
    ("unjustified_skip", dict(skips=False), "skipped without an individual justification"),
    ("nested_totals", dict(xml=XML.format(e=0, f=1, s=1, t=7, cases="".join(CASES.values())).replace('<testsuites name="pytest tests">', '<testsuites name="pytest tests" tests="9">')), "nested: <testsuites> tests=9"),
])
def test_beta1_junit_01_adverse_accounting_controls(tmp_path, name, kw, reason):
    r = _rec(tmp_path, **kw)
    assert r["status"] == "REJECTED", name
    assert any(reason in x for x in r["reasons"]), (name, r["reasons"])


def test_beta1_junit_01_collection_and_stale_skip_controls(tmp_path):
    x, c, k = _write(tmp_path)
    col = tmp_path / "collect.txt"
    col.write_text("\n".join(["qa/ata_adapter/tests/test_a.py::T::test_plain", "qa/ata_adapter/tests/test_a.py::T::test_three_subtests",
                              "qa/ata_adapter/tests/test_a.py::T::test_fail", "qa/ata_adapter/tests/test_b.py::U::test_skip", "", "4 tests collected"]),
                   encoding="utf-8")
    assert _tool().reconcile(str(x), str(c), str(col), str(k))["status"] == "ACCOUNTED"
    col.write_text("qa/ata_adapter/tests/test_a.py::T::test_plain\nqa/ata_adapter/tests/test_a.py::T::test_other\n", encoding="utf-8")
    r = _tool().reconcile(str(x), str(c), str(col), str(k))
    assert any("roster: collection and XML differ" in m for m in r["reasons"])
    with open(k, "a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerow(["qa/ata_adapter/tests/test_a.py::T::test_plain", "not a skip"])
    r = _tool().reconcile(str(x), str(c), skips_path=str(k))
    assert any("justification for qa/ata_adapter/tests/test_a.py::T::test_plain, which did not skip" in m for m in r["reasons"])


def test_beta1_junit_01_the_beta1_discrepancy_is_the_15_passing_subtests():
    """The published Beta.1 configured XML (raw evidence, unchanged): rejected without accounting (difference 15); with the
    declaration of the two subTest nodes (11 + 4 passing subtests, established by the controlled re-execution) the header
    reconciles; the six skips stay unjustified (no killed archive then), exactly as the Beta.1 HOLD states."""
    xml, con = BETA1 / "adapter_env.xml", BETA1 / "adapter_env.txt"
    if not xml.is_file():
        pytest.skip("Beta.1 final evidence not in this tree")
    t = _tool()
    r = t.reconcile(str(xml), str(con))
    assert (r["testcases"], r["header"]["tests"], r["outcomes"]) == (378, 393, {"passed": 366, "failed": 6, "skipped": 6})
    assert any("unaccounted difference 15" in m for m in r["reasons"])
    tree = {p.name: p.read_text(encoding="utf-8") for p in (ATA / "tests").glob("test_*.py")}
    assert tree["test_negative_controls.py"].count("self.subTest(") == 1 and tree["test_x14.py"].count("self.subTest(") == 1
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "subtests.csv"
        d.write_text("node_id,count,evidence\n"
                     "qa/ata_adapter/tests/test_negative_controls.py::EvidenceControls::test_nc18_unsafe_archive_entries,11,"
                     "11 names in the subTest loop; controlled re-execution SUBPASSED x11\n"
                     "qa/ata_adapter/tests/test_x14.py::ArchiveControls::test_claimed_check_files_are_compared,4,"
                     "4 cases in the subTest loop; controlled re-execution SUBPASSED x4\n", encoding="utf-8")
        r = t.reconcile(str(xml), str(con), subtests_path=str(d))
    assert not [m for m in r["reasons"] if m.startswith(("header", "console", "roster", "integrity", "nested", "outcomes"))], r["reasons"]
    assert sorted(m.split("::")[-1].split(" ")[0] for m in r["reasons"]) == sorted(
        ["test_proc09_10_killed_and_never_started_gui", "test_proc09_erasing_the_kill_cannot_make_a_pass",
         "test_proc10_fabricated_gui_record_after_failed_a1", "test_erasing_the_kill_is_not_a_pass",
         "test_killed_run_replays_and_never_passes", "test_xver07_current_killed_archive"])
