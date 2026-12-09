"""Beta.3 workstream EVID: evidence accounting and evidence inputs.

- BETA2-AUD-05 (correction request decision 5): parent / subtest accounting in tools/ata_junit_reconcile.py. Historical
  non-verbose archives (registered by content digest only) report their subtest count as UNVERIFIABLE (P4), never an
  invented number and never a rewritten log; current runs must reconcile every parent's subtests exactly (per-parent
  record) and inconsistent evidence is REJECTED with a named reason.
- Sanitized Beta.2 raw JUnit: tools/sanitize_junit.py (positive control, node / outcome identity, privacy scanners).
- AUD23-03: the reviewer's ORIGINAL component probe, run by tools/run_aud23_03.py with only the archive hash and root
  prefix substituted, against an archive of this working tree's src (regressions caught in the suite).

Red on beta.2: run with B3EVID_TREE=E:\\sx_b2_bld (the beta.2 tools; see WS_EVID_NOTES.md).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

HERE = Path(os.environ.get("B3EVID_DATA") or Path(__file__).resolve().parents[1])   # docs / evidence data
ROOT = Path(os.environ.get("B3EVID_TREE") or HERE)           # the tree whose tools are tested (red runs: beta.2)
TOOL = ROOT / "tools" / "ata_junit_reconcile.py"
PLUGIN_DIR = HERE / "tools" / "ata_configured"
RUNNER = ROOT / "tools" / "ata_configured" / "run_configured_suite.bat"
BETA1 = HERE / "docs" / "v1.4.0-beta.1" / "final_evidence" / "adapter"
B2_RUN2 = Path(os.environ.get("B2FIX_RUN2", r"E:\sx_b2_work\ata\configured\run2"))
EVID = HERE / "docs" / "v1.4.0-beta.3" / "evidence_inputs"

win_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows batch runner")


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _tool():
    return _load(TOOL, "ata_junit_reconcile_b3")


# ======================================================================= BETA2-AUD-05: parent / subtest accounting
P = "qa.ata_adapter.tests."
PARENT = "qa/ata_adapter/tests/test_a.py::T::test_loop"           # 3 subtests
PARENT2 = "qa/ata_adapter/tests/test_a.py::T::test_loop2"         # 2 subtests


def _tc(mod, cls, name, body=""):
    return f'<testcase classname="{P}{mod}.{cls}" name="{name}" time="0.1">{body}</testcase>'


CASES = [_tc("test_a", "T", "test_plain"), _tc("test_a", "T", "test_loop"), _tc("test_a", "T", "test_loop2")]


def _xml(cases=CASES, tests=8, failures=0):
    return ('<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="pytest" errors="0" '
            f'failures="{failures}" skipped="0" tests="{tests}" time="1" hostname="h">' + "".join(cases)
            + "</testsuite></testsuites>")


def _console(summary="3 passed, 5 subtests passed", lines=None, exit_=0, collected=3):
    if lines is None:
        lines = ["qa\\ata_adapter\\tests\\test_a.py::T::test_plain PASSED [ 33%]",
                 "qa\\ata_adapter\\tests\\test_a.py::T::test_loop PASSED [ 66%]",
                 "qa\\ata_adapter\\tests\\test_a.py::T::test_loop2 PASSED [100%]"]
    return (f"collecting ... collected {collected} items\n\n" + "\n".join(lines)
            + f"\n\n======== {summary} in 1.00s ========\nEXIT={exit_}\n")


def _record(rows, count=None, **extra):
    doc = {"schema": "sx-subtest-record/1", "pytest": "9.2.0", "count": len(rows) if count is None else count,
           "subtests": [{"parent": p, "subtest": s, "outcome": o} for p, s, o in rows]}
    doc.update(extra)
    return json.dumps(doc)


GOOD_ROWS = [(PARENT, "(i=0)", "passed"), (PARENT, "(i=1)", "passed"), (PARENT, "(i=2)", "passed"),
             (PARENT2, "(n='a')", "passed"), (PARENT2, "(n='b')", "passed")]
DECL = f"node_id,count,evidence\n{PARENT},3,three values in the loop\n{PARENT2},2,two names in the loop\n"


def _rec(tmp_path, xml=None, console=None, record=GOOD_ROWS, decl=None, **kw):
    d = tmp_path / f"r{len(list(tmp_path.iterdir()))}"
    d.mkdir()
    (d / "r.xml").write_text(_xml() if xml is None else xml, encoding="utf-8")
    (d / "c.txt").write_text(_console() if console is None else console, encoding="utf-8")
    if record is not None:
        (d / "subtests.json").write_text(record if isinstance(record, str) else _record(record), encoding="utf-8")
        kw["subtest_record"] = str(d / "subtests.json")
    if decl is not None:
        (d / "decl.csv").write_text(decl, encoding="utf-8")
        kw["subtests_path"] = str(d / "decl.csv")
    return _tool().reconcile(str(d / "r.xml"), str(d / "c.txt"), require_verbose=True, **kw)


def test_beta2_aud_05_b3_current_run_reconciles_every_parent(tmp_path):
    """A current run whose per-parent subtest record, console summary, JUnit header and declaration agree exactly is
    ACCOUNTED with subtest_status RECONCILED and the per-parent split reported."""
    r = _rec(tmp_path, decl=DECL)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    assert r["subtest_status"] == "RECONCILED" and r["subtest_source"] == "record"
    assert r["subtests_per_parent"] == {"test_a.py::T::test_loop": {"passed": 3}, "test_a.py::T::test_loop2": {"passed": 2}}
    # a failing subtest: the parent is a failed testcase, the console shows SUBFAILED and counts it as failed
    cases = [CASES[0], _tc("test_a", "T", "test_loop", '<failure message="contains 1 failed subtest">x</failure>'), CASES[2]]
    lines = ["qa\\ata_adapter\\tests\\test_a.py::T::test_plain PASSED [ 33%]",
             "qa\\ata_adapter\\tests\\test_a.py::T::test_loop SUBFAILED(i=1) [ 66%]",
             "qa\\ata_adapter\\tests\\test_a.py::T::test_loop FAILED [ 66%]",
             "qa\\ata_adapter\\tests\\test_a.py::T::test_loop2 PASSED [100%]"]
    rows = [GOOD_ROWS[0], (PARENT, "(i=1)", "failed")] + GOOD_ROWS[2:]
    r = _rec(tmp_path, xml=_xml(cases, failures=2), console=_console("2 failed, 2 passed, 4 subtests passed", lines, 1),
             record=rows)
    assert r["status"] == "ACCOUNTED" and r["subtest_status"] == "RECONCILED", r["reasons"]
    # no subtests at all: no record needed
    r = _rec(tmp_path, xml=_xml(tests=3), console=_console("3 passed"), record=None)
    assert r["status"] == "ACCOUNTED" and r["subtest_status"] == "NONE", r["reasons"]


TAMPER = {
    # beta.2 accepted a console subtest total with no per-parent record at all
    "summary only, no per-parent record": (dict(record=None), "no per-parent subtest record"),
    "count mismatch (declared 3, recorded 2)": (
        dict(record=GOOD_ROWS[:2] + GOOD_ROWS[3:] + [(PARENT2, "(n='c')", "passed")], decl=DECL),
        "parent test_a.py::T::test_loop declares 3 subtests but 2 are recorded"),
    "missing subtest (record shorter than summary and header)": (
        dict(record=GOOD_ROWS[:4]), "per-parent record give"),
    "duplicated subtest id": (dict(record=GOOD_ROWS[:4] + [GOOD_ROWS[0]]), "duplicate subtest ids"),
    "record names a parent that is not a testcase": (
        dict(record=GOOD_ROWS[:4] + [("qa/ata_adapter/tests/test_a.py::T::test_ghost", "(i=0)", "passed")]),
        "names a parent that is not a testcase"),
    "failed subtest under a passed testcase": (
        dict(record=GOOD_ROWS[:4] + [(PARENT2, "(n='b')", "failed")]), "failed subtest(s) but its testcase is passed"),
    "record truncated (count field disagrees)": (dict(record=_record(GOOD_ROWS[:4], count=5)), "states count=5"),
    "record with an unknown field": (dict(record=_record(GOOD_ROWS, note="x")), "not a sx-subtest-record/1"),
    "record not JSON": (dict(record='{"schema": "sx-subtest-record/1", "subtests": ['), "not JSON"),
    "header inflated": (dict(xml=_xml(tests=9)), "header: tests=9"),
    "current run with an UNVERIFIABLE declaration": (
        dict(decl=f"node_id,count,evidence\n{PARENT},UNVERIFIABLE,x\n{PARENT2},2,y\n"), "needs an exact expected count"),
    "current run relabelled historical": (dict(historical=True), "not a registered historical archive"),
}


@pytest.mark.parametrize("case", sorted(TAMPER))
def test_beta2_aud_05_b3_inconsistent_current_evidence_is_rejected(tmp_path, case):
    """Red on beta.2: each tampered current run was ACCOUNTED (or the tool had no per-parent accounting at all).
    Corrected: REJECTED, with the named reason."""
    kw, reason = TAMPER[case]
    r = _rec(tmp_path, **kw)
    assert r["status"] == "REJECTED" and any(reason in m for m in r["reasons"]), r["reasons"]


B1_DECL_UNVERIFIABLE = (
    "node_id,count,evidence\n"
    "qa/ata_adapter/tests/test_negative_controls.py::EvidenceControls::test_nc18_unsafe_archive_entries,UNVERIFIABLE,"
    "subTest loop; the archived console is non-verbose\n"
    "qa/ata_adapter/tests/test_x14.py::ArchiveControls::test_claimed_check_files_are_compared,UNVERIFIABLE,"
    "subTest loop; the archived console is non-verbose\n")


def _b1():
    xml, con = BETA1 / "adapter_env.xml", BETA1 / "adapter_env.txt"
    if not xml.is_file():
        pytest.skip("Beta.1 final evidence not in this tree")
    return xml, con


def test_beta2_aud_05_b3_historical_non_verbose_archive_is_unverifiable_not_counted(tmp_path):
    """The archived Beta.1 configured run (non-verbose; registered by content digest): its subtest count is reported as
    UNVERIFIABLE with the header residual (15) attributed to the declared parents - no number is reported as a verified
    subtest count, and the raw files are not rewritten. A stated total that disagrees with the residual is rejected."""
    xml, con = _b1()
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (xml, con)}
    d = tmp_path / "decl.csv"
    d.write_text(B1_DECL_UNVERIFIABLE, encoding="utf-8")
    t = _tool()
    r = t.reconcile(str(xml), str(con), subtests_path=str(d))
    assert r["subtest_status"] == "UNVERIFIABLE" and r["subtests"] is None
    assert r["unverifiable_subtest_residual"] == 15 and "beta.1" in r["historical_archive"]
    assert not [m for m in r["reasons"] if m.startswith(("header", "console", "roster", "integrity", "nested",
                                                          "outcomes", "subtests", "historical"))], r["reasons"]
    assert r["outcomes"] == {"passed": 366, "failed": 6, "skipped": 6}            # the six skips stay unjustified
    d.write_text(B1_DECL_UNVERIFIABLE.replace("UNVERIFIABLE,subTest", "11,subTest", 1).replace(
        "UNVERIFIABLE,subTest", "5,subTest", 1), encoding="utf-8")
    r = t.reconcile(str(xml), str(con), subtests_path=str(d))
    assert any("declared subtests total 16 but the header residual of this historical archive is 15" in m
               for m in r["reasons"]), r["reasons"]
    r = t.reconcile(str(xml), str(con))                                            # no declaration: still unaccounted
    assert any("unaccounted difference 15" in m for m in r["reasons"]) and r["status"] == "REJECTED"
    assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (xml, con)}


def test_beta2_aud_05_b3_historical_mode_cannot_be_borrowed(tmp_path):
    """Relabel / edit controls: the historical mode is keyed on the content digests of BOTH files. One edited byte in
    the registered console, a registered console paired with another XML, or --current on the registered archive all
    make it a current run, which has no per-parent record: REJECTED."""
    xml, con = _b1()
    d = tmp_path / "decl.csv"
    d.write_text(B1_DECL_UNVERIFIABLE, encoding="utf-8")
    t = _tool()
    r = t.reconcile(str(xml), str(con), subtests_path=str(d), historical=False)
    assert r["status"] == "REJECTED" and any("no per-parent subtest record" in m for m in r["reasons"]), r["reasons"]
    edited = tmp_path / "adapter_env.txt"
    edited.write_bytes(con.read_bytes().replace(b"6 failed", b"6 failed ", 1))
    r = t.reconcile(str(xml), str(edited), subtests_path=str(d), historical=True)
    assert r["status"] == "REJECTED" and any("not a registered historical archive" in m for m in r["reasons"])
    assert r["subtest_status"] != "UNVERIFIABLE"
    other = tmp_path / "other.xml"
    other.write_bytes(xml.read_bytes().replace(b'time="1883.980"', b'time="1883.981"', 1))
    r = t.reconcile(str(other), str(con), subtests_path=str(d))
    assert r["status"] == "REJECTED" and r["historical_archive"] is None
    # CRLF / LF conversion of a checkout does not change the identity (content digest)
    lf = tmp_path / "lf.txt"
    lf.write_bytes(con.read_bytes().replace(b"\r\n", b"\n"))
    assert t.reconcile(str(xml), str(lf), subtests_path=str(d))["subtest_status"] == "UNVERIFIABLE"


def test_beta2_aud_05_b3_beta2_verbose_runs_total_verified_per_parent_unverifiable():
    """The real Beta.2 configured run2 (private raw evidence): the console printed the subtest total (15) but no
    per-subtest line, so the total is verified and the per-parent split is UNVERIFIABLE; still ACCOUNTED as before."""
    if not (B2_RUN2 / "adapter_configured.xml").is_file():
        pytest.skip("the Beta.2 configured run2 evidence is not on this machine")
    r = _tool().reconcile(str(B2_RUN2 / "adapter_configured.xml"), str(B2_RUN2 / "adapter_configured.txt"),
                          str(B2_RUN2 / "collect.txt"), str(HERE / "tools" / "ata_configured" / "skips.csv"),
                          require_pass=True, require_verbose=True, mode="source-only")
    assert r["status"] == "ACCOUNTED" and r["subtests"]["passed"] == 15, r["reasons"]
    assert r["subtest_status"] == "UNVERIFIABLE" and "run2" in r["historical_archive"]      # BETA3-AUD-11: the
    assert r["subtest_unverifiable_scope"].startswith("per-parent split")                  # request's term, scoped


UNITTEST_LOOPS = '''import unittest


class T(unittest.TestCase):
    def test_plain(self):
        self.assertTrue(True)

    def test_loop(self):
        for i in range(3):
            with self.subTest(i=i):
                self.assertGreaterEqual(i, 0)

    def test_loop_one_fails(self):
        for n in ("a", "b"):
            with self.subTest(n=n):
                self.assertNotEqual(n, "b")
'''


def test_beta2_aud_05_b3_real_pytest_run_with_the_record_plugin(tmp_path):
    """End to end with real pytest 9 subtests: the sx_subtest_record plugin records every subtest; the reconciliation
    is RECONCILED with the exact per-parent split (3 passed; 1 passed + 1 failed); deleting one record, or duplicating
    one, is REJECTED."""
    tests = tmp_path / "qa" / "ata_adapter" / "tests"
    tests.mkdir(parents=True)
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (tests / "test_a.py").write_text(UNITTEST_LOOPS, encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(PLUGIN_DIR))
    p = subprocess.run([sys.executable, "-m", "pytest", "qa/ata_adapter/tests", "-p", "no:cacheprovider", "-p",
                        "sx_subtest_record", "--sx-subtest-record", str(tmp_path / "subtests.json"), "-v", "-rfEs",
                        f"--junitxml={tmp_path / 'r.xml'}"], cwd=tmp_path, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    (tmp_path / "c.txt").write_text(p.stdout + p.stderr + f"\nEXIT={p.returncode}\n", encoding="utf-8")
    t = _tool()
    args = (str(tmp_path / "r.xml"), str(tmp_path / "c.txt"))
    r = t.reconcile(*args, require_verbose=True, subtest_record=str(tmp_path / "subtests.json"), historical=False)
    assert r["status"] == "ACCOUNTED", (r["reasons"], p.stdout[-2000:])
    assert r["subtest_status"] == "RECONCILED"
    assert r["subtests_per_parent"] == {"test_a.py::T::test_loop": {"passed": 3},
                                        "test_a.py::T::test_loop_one_fails": {"passed": 1, "failed": 1}}
    assert r["outcomes"] == {"passed": 2, "failed": 1}
    doc = json.loads((tmp_path / "subtests.json").read_text(encoding="utf-8"))
    for name, rows in [("deleted", doc["subtests"][1:]), ("duplicated", doc["subtests"] + doc["subtests"][:1])]:
        bad = tmp_path / f"{name}.json"
        bad.write_text(json.dumps(dict(doc, subtests=rows, count=len(rows))), encoding="utf-8")
        r = t.reconcile(*args, require_verbose=True, subtest_record=str(bad))
        assert r["status"] == "REJECTED", name
    # the same real run without the record (as beta.2 accepted it): REJECTED
    r = t.reconcile(*args, require_verbose=True)
    assert r["status"] == "REJECTED" and any("no per-parent subtest record" in m for m in r["reasons"])


FAKE_SUBTEST_TREE_TEST = UNITTEST_LOOPS.replace("                self.assertNotEqual(n, \"b\")",
                                                "                self.assertIn(n, \"ab\")")


@win_only
def test_beta2_aud_05_b3_configured_runner_records_and_reconciles_subtests(tmp_path):
    """The real run_configured_suite.bat (source-only, one interpreter) on a fake adapter tree whose tests contain
    subTest loops: subtests.json is written and the reconciliation is ACCOUNTED with the per-parent split."""
    tree = tmp_path / "tree"
    (tree / "qa" / "ata_adapter" / "tests").mkdir(parents=True)
    (tree / "tools").mkdir()
    (tree / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    shutil.copy2(TOOL, tree / "tools" / TOOL.name)
    (tree / "qa" / "ata_adapter" / "tests" / "test_adapter.py").write_text(FAKE_SUBTEST_TREE_TEST, encoding="utf-8")
    env_bat = tmp_path / "env.bat"
    env_bat.write_text(f'@echo off\r\nset "ATA_SUITE_PYTHON={sys.executable}"\r\nset "ATA_XVER_PYTHONS={sys.executable}"\r\n',
                       encoding="ascii")
    out = tmp_path / "out"
    env = {k: v for k, v in os.environ.items() if not k.startswith("ATA_")}
    p = subprocess.run(["cmd.exe", "/d", "/c", str(RUNNER), str(env_bat), str(out), str(tree)], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    recon = json.loads((out / "recon.json").read_text(encoding="utf-8"))
    assert (out / "subtests.json").is_file(), p.stdout[-3000:]
    assert recon["status"] == "ACCOUNTED" and recon["subtest_status"] == "RECONCILED", (recon["reasons"], p.stdout[-3000:])
    assert recon["subtests_per_parent"] == {"test_adapter.py::T::test_loop": {"passed": 3},
                                            "test_adapter.py::T::test_loop_one_fails": {"passed": 2}}
    # BETA3-AUD-03: the split is compared with the declaration derived from the tested tree's source
    assert recon["expected_subtests_per_parent"] == {"test_adapter.py::T::test_loop": 3,
                                                     "test_adapter.py::T::test_loop_one_fails": 2}
    assert (out / "subtests_expected.csv").is_file() and not (out / "_plugin").exists()


# ======================================================================= Sanitized Beta.2 raw JUnit (evidence inputs)
B2J = EVID / "beta2_junit"
B2_SUITE = HERE / "docs" / "v1.4.0-beta.2"


def _final_evidence():
    return _load(B2_SUITE / "final_evidence" / "make_final_evidence.py", "b2_final_evidence")


def test_b3_evid_beta2_sanitized_junit_reconciles_with_the_published_suite_evidence():
    """The sanitized Beta.2 per-group JUnit (f2_g1-g5, f3_g6, f2_g7, f2_g8 = the 8f8621a suite): manifest digests match
    the files, every group's counts equal suite_groups_8f8621a.csv, the node ids / outcomes equal the published per-node
    CSV (3,889 unique nodes), no hostname attribute is left and the beta.2 final-evidence privacy scanner is clean."""
    fe = _final_evidence()
    with open(B2J / "MANIFEST_beta2_junit.csv", newline="", encoding="utf-8") as fh:
        man = list(csv.DictReader(fh))
    with open(B2_SUITE / "final_evidence" / "suite" / "suite_groups_8f8621a.csv", newline="", encoding="utf-8") as fh:
        groups = {r["group"]: r for r in csv.DictReader(fh)}
    with open(B2_SUITE / "evidence_inputs" / "suite_nodes_8f8621a.csv", newline="", encoding="utf-8") as fh:
        published = {(r["node_id"], r["group"], r["outcome"]) for r in csv.DictReader(fh)}
    assert sorted(r["group"] for r in man if r["kind"] == "junit") == sorted(fe.GROUPS) == sorted(groups)
    import xml.etree.ElementTree as ET
    seen = set()
    for r in man:
        data = (B2J / r["sanitized_file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == r["sanitized_sha256"], r["sanitized_file"]
        assert r["commit"] == groups[r["group"]]["commit"]
        assert not [rx for rx in fe.BAD if __import__("re").search(rx, data)], r["sanitized_file"]
        if r["kind"] != "junit":
            continue
        root = ET.fromstring(data)
        assert all("hostname" not in s.attrib for s in root.iter("testsuite"))
        n = {"passed": 0, "skipped": 0, "xfailed": 0, "failure": 0, "error": 0}
        for tc in root.iter("testcase"):
            o = "passed"
            for ch in tc:
                if ch.tag in ("failure", "error"):
                    o = ch.tag
                elif ch.tag == "skipped":
                    o = "xfailed" if "xfail" in (ch.get("type") or "") else "skipped"
            n[o] += 1
            seen.add((fe.node_id(tc), r["group"], {"failure": "failed", "error": "errors"}.get(o, o)))
        g = groups[r["group"]]
        assert (str(sum(n.values())), str(n["passed"]), str(n["skipped"]), str(n["xfailed"])) == (
            g["testcases"], g["passed"], g["skipped"], g["xfailed"]) == (r["testcases"], r["passed"], r["skipped"], r["xfailed"])
        assert r["node_ids_identical"] == "yes" and r["groups_csv_match"] == "yes"
    assert len(seen) == 3889 and seen == published
    sums = dict(reversed(line.split("  ", 1)) for line in (B2J / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())
    assert all(hashlib.sha256((B2J / f).read_bytes()).hexdigest() == h for f, h in sums.items()) and len(sums) == 17


def test_b3_evid_sanitize_junit_tool_controls(tmp_path, monkeypatch):
    """tools/sanitize_junit.py with a synthetic identity: the positive control detects the planted identity; node ids,
    outcomes, times and messages are kept (including the suite's own synthetic Probeuser path); the profile path, the
    computer name, other user folders, temp roots and the hostname attribute are replaced; originals are unchanged;
    a sanitizer that would leave the identity is caught by the scanners."""
    monkeypatch.setenv("USERNAME", "Zedperson")
    monkeypatch.setenv("COMPUTERNAME", "BOX-QX7731")
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Zedperson")
    monkeypatch.setenv("TEMP", r"E:\tmp_qx")
    monkeypatch.setenv("TMP", r"E:\tmp_qx")
    sj = _load(HERE / "tools" / "sanitize_junit.py", "sanitize_junit_b3")
    xml = ('<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="pytest" errors="0" '
           'failures="0" skipped="1" tests="2" time="1.5" hostname="BOX-QX7731">'
           '<testcase classname="tests.test_p" name="test_priv[C:\\Users\\Probeuser\\AppData\\Local\\Temp\\x.csv]" time="0.010" />'
           '<testcase classname="tests.test_p" name="test_skip" time="0.000"><skipped type="pytest.skip" '
           'message="needs X">C:\\Users\\Zedperson\\Desktop\\t.py:5: needs X on box-qx7731 in E:\\tmp_qx\\b and '
           'C:\\Users\\Someoneelse\\y</skipped></testcase></testsuite></testsuites>')
    src = tmp_path / "in" / "g1.xml"
    src.parent.mkdir()
    src.write_text(xml, encoding="utf-8")
    con = tmp_path / "in" / "g1.txt"
    con.write_text("platform win32 -- C:\\Users\\Zedperson\\venv\\python.exe\n.s\n1 passed, 1 skipped in 1.50s\n",
                   encoding="utf-8")
    before = (src.read_bytes(), con.read_bytes())
    rc = sj.main([str(tmp_path / "out"), str(src), str(con), "--commit", "g1=abc1234"])
    assert rc == 0
    assert (src.read_bytes(), con.read_bytes()) == before
    out = (tmp_path / "out" / "g1.xml").read_text(encoding="utf-8")
    for gone in ("Zedperson", "BOX-QX7731", "box-qx7731", "tmp_qx", "hostname=", "Someoneelse"):
        assert gone.lower() not in out.lower(), gone
    assert "test_priv[C:\\Users\\Probeuser\\AppData\\Local\\Temp\\x.csv]" in out          # synthetic node id kept
    assert 'message="needs X"' in out and "C:\\Users\\&lt;user&gt;\\Desktop\\t.py:5: needs X on &lt;host&gt; in &lt;TEMP&gt;\\b" in out
    import xml.etree.ElementTree as ET
    sk = ET.fromstring(out.encode()).find(".//skipped")                                  # well-formed, readable text
    assert sk.text.startswith("C:\\Users\\<user>\\Desktop") and sk.text.endswith("C:\\Users\\<user>\\y")
    assert "C:\\Users\\<user>\\venv" in (tmp_path / "out" / "g1.txt").read_text(encoding="utf-8")
    man = list(csv.DictReader(open(tmp_path / "out" / "MANIFEST.csv", newline="", encoding="utf-8")))
    assert man[0]["commit"] == "abc1234" and man[0]["node_ids_identical"] == "yes"
    assert man[0]["original_sha256"] == hashlib.sha256(before[0]).hexdigest()
    s = sj.Sanitizer()
    assert s.scan(before[0], "orig")                                                       # scanner positive control
    monkeypatch.setattr(sj.Sanitizer, "sanitize", lambda self, data, is_xml: (data, __import__("collections").Counter()))
    with pytest.raises(SystemExit, match="positive control FAILED"):                     # a sanitizer that leaves
        sj.main([str(tmp_path / "out2"), str(src)])                                       # the identity: refused


# ======================================================================= AUD23-03 controls (reviewer's original probe)
AUD = EVID / "aud23_03"


def _aud():
    return _load(HERE / "tools" / "run_aud23_03.py", "run_aud23_03_b3")


def test_aud23_03_inputs_are_the_reviewer_bytes_and_beta2_rerun_is_11_of_11():
    """The reviewer's original and Beta.2 probes / results are kept unmodified (SHA-256), the runner's substitution of
    the Beta.2 values reproduces the reviewer's Beta.2 probe byte for byte, and the kept rerun on the published Beta.2
    source zip (02a6558d...) is 11/11 PASS with exactly the reviewer's Beta.2 results."""
    sums = dict(reversed(line.split("  ", 1)) for line in (AUD / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())
    assert sums == {"original/AUD23_03_controls.json": "187980a3d5f97cf67cd8997dd67a5acaa14ee8fc777797a3659d864a76325f91",
                    "original/Verify_AUD23_03.py": "4c467cf324384265740a641080ea87139ddc489f0754634b6053d200737bb5a3",
                    "beta2/AUD23_03_Beta2_results.json": "187980a3d5f97cf67cd8997dd67a5acaa14ee8fc777797a3659d864a76325f91",
                    "beta2/Verify_AUD23_03_Beta2.py": "e5182055bf6059d46029204ca911ac94468194204c30539cc5fc7b6b67db08d8",
                    "beta2_source_rerun_results.json":       # BETA3-AUD-11: was missing from SHA256SUMS.txt
                        "d0476df8f62e0684da2942a4aca72c189a6a03f3df6d84bbf7cf8eed17c5edaf"}
    assert all(hashlib.sha256((AUD / f).read_bytes()).hexdigest() == h for f, h in sums.items())
    assert _aud().self_check()
    r = json.loads((AUD / "beta2_source_rerun_results.json").read_text(encoding="utf-8"))
    assert (r["result"], r["checks_pass"], r["checks_total"], r["source_sha256"][:8]) == ("PASS", 11, 11, "02a6558d")
    assert r["checks"] == json.loads((AUD / "beta2" / "AUD23_03_Beta2_results.json").read_text(encoding="utf-8"))


def test_aud23_03_original_probe_passes_on_the_working_tree(tmp_path):
    """The ORIGINAL probe logic (only hash and root prefix substituted) on an archive of this working tree's src and the
    probe's fixture: 11/11 PASS (regressions of AUD23-03 are caught in the suite). Negative controls: a wrong expected
    hash and an altered probe are refused."""
    a = _aud()
    root = "statexplore-worktree/"
    z = tmp_path / "wt-source.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted((ROOT / "src").rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                zf.write(p, root + p.relative_to(ROOT).as_posix())
        fx = "tests/fixtures/a3/r3fe9a94/3fe9a94_records.json"
        zf.write(ROOT / fx, root + fx)
    digest = hashlib.sha256(z.read_bytes()).hexdigest()
    r = a.run(z, digest, root)
    assert (r["result"], r["checks_pass"], r["checks_total"]) == ("PASS", 11, 11), r
    want = json.loads((AUD / "original" / "AUD23_03_controls.json").read_text(encoding="utf-8"))
    assert [c["case"] for c in r["checks"]] == [c["case"] for c in want]
    bad = a.run(z, "0" * 64, root)
    assert bad["result"] == "FAIL" and "wrong source archive" in bad["stderr_tail"]
    altered = tmp_path / "probe.py"
    altered.write_bytes((AUD / "original" / "Verify_AUD23_03.py").read_bytes().replace(b"'FAIL'", b"'PASS'"))
    with pytest.raises(SystemExit, match="not the reviewer's bytes"):
        a.substituted(digest, root, probe=altered)
