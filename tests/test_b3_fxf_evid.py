"""Beta.3 workstream FXF, EVID tools: corrections for the second re-audit pass (docs/v1.4.0-beta.3/WS_FXF_NOTES.md).

- BETA3-RB-08: tools/sanitize_junit.py - malformed XML is a named refusal (no traceback); 8.3 short forms only with the
  exact Windows prefix length and as a path component (no over-replacement of 'y~1+x'); the computer name only as a
  token; a refused run leaves no output of an earlier run; NFD / doubly escaped / doubly URL-encoded names refused.
- BETA3-RB-09: tools/ata_configured/subtest_declaration.py (nested subTest ids in pytest's order; reassigned loop
  variables, class-body aliases, __test__, duplicate definitions, long ints refused), tools/ata_junit_reconcile.py
  (an unmodelled outcome shape gives one named reason, no contradictory count lines), run_configured_suite.bat
  (ata_env.txt / run_mode.txt of an earlier run removed before a refused run).

Red runs against the audited tree: FXF_TREE=<tree> selects whose tools are tested (default: this checkout).
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("FXF_TREE") or HERE)
TOOLS = ROOT / "tools"
win_only = pytest.mark.skipif(os.name != "nt", reason="the configured runner is a Windows batch file")


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ======================================================================= RB-08 sanitizer
ENV = dict(COMPUTERNAME="BOX-QX7731", TEMP=r"E:\tmp_qx", TMP=r"E:\tmp_qx")


def _xml(text: str, raw: bool = False) -> str:
    esc = text if raw else text.replace("&", "&amp;").replace("<", "&lt;")
    return ('<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="0" failures="0" '
            'skipped="1" tests="1" time="1"><testcase classname="tests.test_p" name="t" time="0.1"><skipped '
            f'type="pytest.skip" message="m">{esc}</skipped></testcase></testsuite></testsuites>')


def _san(d: Path, monkeypatch, capsys, user: str, text: str, host: str = "BOX-QX7731", xml: str | None = None,
         raw: bool = False):
    """One sanitizer run (synthetic identity) into d/out; returns (rc or SystemExit text, outputs, printed text)."""
    for k, v in dict(ENV, COMPUTERNAME=host, USERNAME=user, USERPROFILE="C:\\Users\\" + user).items():
        monkeypatch.setenv(k, v)
    sj = _load(TOOLS / "sanitize_junit.py", "fxf_sanitize")
    (d / "in").mkdir(parents=True, exist_ok=True)
    (d / "in" / "g.xml").write_text(_xml(text, raw) if xml is None else xml, encoding="utf-8")
    (d / "in" / "g.txt").write_text(text + "\n===== 1 skipped in 1.50s =====\n", encoding="utf-8")
    try:
        rc = sj.main([str(d / "out"), str(d / "in" / "g.xml"), str(d / "in" / "g.txt")])
    except SystemExit as e:
        rc = str(e)
    outs = {f.name: f.read_text(encoding="utf-8") for f in (d / "out").iterdir()} if (d / "out").is_dir() else {}
    return rc, outs, capsys.readouterr().out


def test_beta3_rb_08_malformed_xml_is_a_named_refusal_never_a_traceback(tmp_path, monkeypatch, capsys):
    """A truncated JUnit file, an empty one, and a user name equal to an XML attribute name (the copy is not
    well-formed after sanitizing) are refused with a named reason, exit 1 and nothing written (red at fef4274:
    KeyError 'testcases' traceback)."""
    z = "Zedpersonlong"
    full = _xml("plain")
    for i, (user, xml, word) in enumerate([(z, full[:len(full) // 2], "before"), (z, "", "before"),
                                           ("message", full, "after")]):
        rc, outs, out = _san(tmp_path / f"m{i}", monkeypatch, capsys, user, "plain", xml=xml)
        assert rc == 1 and not outs, (i, rc)
        assert f"not well-formed XML {word} sanitizing" in out and "SANITIZATION FAILED (nothing written)" in out, out


def test_beta3_rb_08_short_names_and_host_are_bounded_no_over_replacement(tmp_path, monkeypatch, capsys):
    """8.3 forms are rewritten only with the exact Windows prefix (7 - tail digits) as a path component: an R formula
    'y~1+x' of a user Yolandasmith stays byte for byte at exit 0 (red: '<user>+x'); YOLAND~1 / YOLAN~12 / the hashed
    YO3F2A~1 in a path are replaced. A computer name that is a common word (SERVER) is replaced only as a token and a
    file where it is glued into another word ('observers') is refused (red: 'ob<host>s' at exit 0)."""
    rc, outs, _ = _san(tmp_path / "o1", monkeypatch, capsys, "Yolandasmith", "model y~1+x failed; fit y~1 only")
    assert rc == 0 and outs["g.txt"].startswith("model y~1+x failed; fit y~1 only\n"), (rc, outs)
    rc, outs, _ = _san(tmp_path / "o1b", monkeypatch, capsys, "Yolandasmith",
                       r"D:\YOLAND~1\x and D:\yolan~12\y and D:\YO3F2A~1 end")
    assert rc == 0 and outs["g.txt"].startswith(r"D:\<user>\x and D:\<user>\y and D:\<user> end"), (rc, outs)
    rc, outs, _ = _san(tmp_path / "o4", monkeypatch, capsys, "Zedpersonlong", "internal SERVER error; server down",
                       host="SERVER")
    assert rc == 0 and outs["g.txt"].startswith("internal <host> error; <host> down"), (rc, outs)
    rc, outs, _ = _san(tmp_path / "o4b", monkeypatch, capsys, "Zedpersonlong", "internal server error; observers",
                       host="SERVER")
    assert rc == 1 and not outs


def test_beta3_rb_08_refused_run_leaves_no_stale_outputs(tmp_path, monkeypatch, capsys):
    """A good run and then a refused run into the same folder: the folder holds no output afterwards (red: the first
    run's files stayed). A folder holding any other file is refused and left untouched."""
    d = tmp_path / "s1"
    rc, outs, _ = _san(d, monkeypatch, capsys, "Zedpersonlong", "owner Zedpersonlong")
    assert rc == 0 and sorted(outs) == ["MANIFEST.csv", "g.txt", "g.xml"]
    rc, outs, out = _san(d, monkeypatch, capsys, "Zedpersonlong", "key=xZedpersonlong")
    assert rc == 1 and outs == {}, outs
    d = tmp_path / "s2"
    (d / "out").mkdir(parents=True)
    (d / "out" / "keep.txt").write_text("x", encoding="utf-8")
    rc, outs, out = _san(d, monkeypatch, capsys, "Zedpersonlong", "plain")
    assert rc == 1 and outs == {"keep.txt": "x"} and "holds other files" in out


def test_beta3_rb_08_exotic_encodings_of_the_name_are_refused(tmp_path, monkeypatch, capsys):
    """NFD form of an NFC name, a doubly XML-escaped name, a doubly URL-encoded name: refused, nothing written (red: all
    three left at exit 0)."""
    cases = [("Zo\u00ebperson", "owner " + unicodedata.normalize("NFD", "Zo\u00ebperson"), False),
             ("R&Dperson", "inner xml: R&amp;amp;Dperson", True),
             ("Zed Personlong", "file:///D:/Zed%2520Personlong/x", False)]
    for i, (user, text, raw) in enumerate(cases):
        rc, outs, _ = _san(tmp_path / f"l{i}", monkeypatch, capsys, user, text, raw=raw)
        assert rc == 1 and not outs, (user, rc, outs)


# ======================================================================= RB-09 deriver / reconciler / runner
H = "import unittest\nimport pytest\n"


def _c(body: str) -> str:
    return H + "class T(unittest.TestCase):\n" + "".join("    " + x + "\n" for x in body.strip("\n").split("\n"))


def _pytest(tmp_path: Path, files: dict[str, str]):
    for rel, text in files.items():
        f = tmp_path / "qa" / "ata_adapter" / "tests" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(TOOLS / "ata_configured"))
    base = [sys.executable, "-m", "pytest", "qa/ata_adapter/tests", "-p", "no:cacheprovider"]
    col = subprocess.run(base + ["--collect-only", "-q"], cwd=tmp_path, env=env, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=300)
    (tmp_path / "collect.txt").write_text(col.stdout, encoding="utf-8")
    p = subprocess.run(base + ["-p", "sx_subtest_record", "--sx-subtest-record", str(tmp_path / "subtests.json"), "-v",
                               "-rfEs", f"--junitxml={tmp_path / 'r.xml'}"], cwd=tmp_path, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300)
    (tmp_path / "c.txt").write_text(p.stdout + p.stderr + f"\nEXIT={p.returncode}\n", encoding="utf-8")
    return tmp_path / "r.xml", tmp_path / "c.txt", tmp_path / "subtests.json", tmp_path / "collect.txt"


def test_beta3_rb_09_nested_subtest_ids_follow_pytest_and_the_honest_run_is_accounted(tmp_path):
    """Nested subTest blocks with distinct keys (and three levels, an inner key shadowing an outer one): the derived
    ids equal what pytest records with the sx_subtest_record plugin, and the honest run is ACCOUNTED (red at fef4274:
    'recorded subtest ids differ', REJECTED)."""
    src = _c("def test_x(self):\n    for a in (1, 2):\n        with self.subTest(a=a):\n"
             "            for b in ('x', 'y'):\n                with self.subTest(b=b):\n                    pass\n"
             "def test_y(self):\n    with self.subTest('m', a=1, c=0):\n        with self.subTest(b=2):\n"
             "            with self.subTest('n', a=3, d=None):\n                pass")
    xml, con, rec, col = _pytest(tmp_path, {"test_a.py": src})
    decl = tmp_path / "decl.csv"
    assert _load(TOOLS / "ata_configured" / "subtest_declaration.py", "fxf_decl").main(
        [str(tmp_path / "qa/ata_adapter/tests"), str(decl)]) == 0
    recorded = {}
    for x in json.loads(rec.read_text(encoding="utf-8"))["subtests"]:
        recorded.setdefault(x["parent"].rsplit("::", 1)[-1], []).append(x["subtest"])
    import csv
    derived = {r["node_id"].rsplit("::", 1)[-1]: json.loads(r["ids"]) for r in csv.DictReader(decl.open(encoding="utf-8"))}
    # the record lists a subtest when its block ENDS (inner blocks first); the reconciler compares ids per parent as a
    # multiset, so the order is irrelevant - the descriptions themselves must be equal
    assert {k: sorted(v) for k, v in derived.items()} == {k: sorted(v) for k, v in recorded.items()}, (derived, recorded)
    t = _load(TOOLS / "ata_junit_reconcile.py", "fxf_reconcile")
    r = t.reconcile(str(xml), str(con), str(col), subtest_record=str(rec), subtests_path=str(decl), require_verbose=True,
                    historical=False, require_declaration=True)
    assert r["status"] == "ACCOUNTED", r["reasons"]


REFUSE = {
    "loop variable reassigned": _c("def test_x(self):\n    for v in (1, 2):\n        v = v * 10\n"
                                   "        with self.subTest(v=v):\n            pass"),
    "augmented assignment": _c("def test_x(self):\n    for v in (1, 2):\n        v += 1\n"
                               "        with self.subTest(v=v):\n            pass"),
    "class-body alias": _c("def test_x(self):\n    for v in (1, 2):\n        with self.subTest(v=v):\n"
                           "            pass\ntest_y = test_x"),
    "__test__ = False": H + "class T(unittest.TestCase):\n    __test__ = False\n    def test_x(self):\n"
                              "        for v in (1, 2):\n            with self.subTest(v=v):\n                pass\n",
    "function defined twice": H + "def test_f(subtests):\n    for i in range(3):\n        with subtests.test(i=i):\n"
                                  "            pass\ndef test_f(subtests):\n    for i in range(2):\n"
                                  "        with subtests.test(i=i):\n            pass\n",
    "int longer than 40 digits": _c("def test_x(self):\n    for v in (123456789012345678901234567890123456789012345, 2):\n"
                                    "        with self.subTest(v=v):\n            pass"),
}


def test_beta3_rb_09_deriver_refuses_shapes_with_wrong_ids(tmp_path):
    """The re-audit's exit-0 wrong-id shapes (reassigned / augmented loop variable, class-body alias, __test__,
    a module function defined twice, an int pytest shortens) are refused with a named file:line and no file written;
    the real adapter tree still derives nc18 = 11, x14 = 4."""
    m = _load(TOOLS / "ata_configured" / "subtest_declaration.py", "fxf_decl2")
    for i, (name, text) in enumerate(REFUSE.items()):
        d = tmp_path / f"r{i}"
        d.mkdir()
        (d / "test_z.py").write_text(text, encoding="utf-8")
        with pytest.raises(m.NotDerivable, match=r"test_z\.py:\d+"):
            m.derive(d)
        assert m.main([str(d), str(d / "out.csv")]) == 2 and not (d / "out.csv").exists(), name
    rows = m.derive(HERE / "qa" / "ata_adapter" / "tests")
    assert {r["node_id"].rsplit("::", 1)[-1]: r["count"] for r in rows} == {
        "test_nc18_unsafe_archive_entries": "11", "test_claimed_check_files_are_compared": "4"}


def test_beta3_rb_09_unmodelled_shape_gives_one_reason_without_contradictory_counts(tmp_path):
    """A subtest that skips (v11) and an expected-failure parent with subtests: REJECTED with the one named reason;
    no count comparison (record vs console, header, per-node verbose words) that contradicts it (red at fef4274:
    'console summary gives 1 failed (implied)', 'per-node outcomes differ', ...). A missing declaration is named
    once, not again as 'no expected per-parent declaration'."""
    t = _load(TOOLS / "ata_junit_reconcile.py", "fxf_reconcile2")
    shapes = {"skipped subtest": _c("def test_x(self):\n    for v in (1, 2):\n        with self.subTest(v=v):\n"
                                    "            if v == 2:\n                self.skipTest('no')"),
              "xfail parent": _c("@unittest.expectedFailure\ndef test_x(self):\n    for v in (1, 2):\n"
                                 "        with self.subTest(v=v):\n            pass\n    self.assertTrue(False)")}
    for i, (name, src) in enumerate(shapes.items()):
        xml, con, rec, col = _pytest(tmp_path / f"u{i}", {"test_a.py": src})
        r = t.reconcile(str(xml), str(con), str(col), subtest_record=str(rec), require_verbose=True, historical=False,
                        subtests_path=str(tmp_path / "missing.csv"), require_declaration=True)
        rs = r["reasons"]
        assert r["status"] == "REJECTED", name
        assert len([x for x in rs if "outcome shape this accounting does not model" in x]) == 1, (name, rs)
        assert len([x for x in rs if "missing.csv" in x or "no expected per-parent declaration" in x]) == 1, (name, rs)
        bad = [x for x in rs if x.startswith(("subtests: per-parent", "subtests: 1 recorded", "header:",
                                              "console: summary", "console: per-node outcomes")) or "declares" in x]
        assert not bad, (name, bad)


@win_only
def test_beta3_rb_09_refused_run_removes_ata_env_and_run_mode(tmp_path):
    """run_configured_suite.bat deletes ata_env.txt and run_mode.txt of an earlier run before anything else: a refused
    qualification run leaves only its own REFUSED run_mode.txt, an env.bat without ATA_SUITE_PYTHON leaves nothing
    (red at fef4274: the earlier ata_env.txt survived both)."""
    bat = TOOLS / "ata_configured" / "run_configured_suite.bat"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("ATA_")}
    for name, text, want_rc in (("refused", f'@echo off\r\nset "ATA_SUITE_PYTHON={sys.executable}"\r\n'
                                            f'set "ATA_XVER_PYTHONS={sys.executable}"\r\nset "ATA_REQUIRE_FROZEN=1"\r\n',
                                 65), ("nopython", "@echo off\r\n", 64)):
        d = tmp_path / name
        out = d / "out"
        out.mkdir(parents=True)
        for f in ("ata_env.txt", "run_mode.txt", "nodes.csv", "recon.json"):
            (out / f).write_text("STALE\n", encoding="utf-8")
        (d / "env.bat").write_text(text, encoding="ascii")
        p = subprocess.run(["cmd.exe", "/d", "/c", str(bat), str(d / "env.bat"), str(out), str(HERE)], env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        assert p.returncode == want_rc, (name, p.stdout, p.stderr)
        left = {f.name: f.read_text(encoding="utf-8") for f in out.iterdir() if f.is_file()}
        assert "ata_env.txt" not in left and not any("STALE" in v for v in left.values()), (name, left)
        if want_rc == 65:
            assert set(left) == {"run_mode.txt"} and left["run_mode.txt"].startswith("MODE=QUALIFICATION REFUSED")
