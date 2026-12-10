"""Beta.3 workstream FXB: corrections for the beta.3 internal audit (docs/v1.4.0-beta.3/WS_FXB_NOTES.md).

- BETA3-AUD-03: a current configured ATA run's per-parent subtest split is verified against a declaration derived from
  the tested source (tools/ata_configured/subtest_declaration.py; runner passes --subtests ...
  --require-subtest-declaration). Tampers: all subtests under one parent, the 11 / 4 split swapped.
- BETA3-AUD-11: reconciler / plugin / sanitizer / runner gaps (valid runs refused: xfail, repeated subTest descriptions,
  ')' in a failed description, equal file names in two folders; zero-test XML accounted; record parent matched on file
  name only; duplicate JSON keys; bare user name left by the sanitizer; SHA256SUMS incomplete; runner hygiene).
- BETA3-AUD-10: validation record / roster verifier gaps (denied > 0 with used < cap; NaN / negative denied).

Red runs against the audited tree: FXB_TREE=<tree> selects whose tools / sources are tested (default: this checkout).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("FXB_TREE") or HERE)
TOOL = ROOT / "tools" / "ata_junit_reconcile.py"
CONF = ROOT / "tools" / "ata_configured"
B2_RUN2 = Path(os.environ.get("B2FIX_RUN2", r"E:\sx_b2_work\ata\configured\run2"))
NC18 = "qa/ata_adapter/tests/test_negative_controls.py::EvidenceControls::test_nc18_unsafe_archive_entries"
X14 = "qa/ata_adapter/tests/test_x14.py::ArchiveControls::test_claimed_check_files_are_compared"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _tool():
    return _load(TOOL, "ata_junit_reconcile_fxb")


def _decl_mod():
    """The declaration deriver (new in FXB; a red run on the audited tree borrows this checkout's copy, so the red shows
    what the audited RECONCILER does with a correct declaration)."""
    p = CONF / "subtest_declaration.py"
    return _load(p if p.is_file() else HERE / "tools" / "ata_configured" / "subtest_declaration.py",
                 "subtest_declaration_fxb")


def _reconcile(*args, **kw):
    """reconcile() with require_declaration where the tool supports it (the audited tool does not: it has no way to
    require the declaration, which is part of the finding)."""
    t = _tool()
    import inspect
    if "require_declaration" not in inspect.signature(t.reconcile).parameters:
        kw.pop("require_declaration", None)
    return t.reconcile(*args, **kw)


def _runner_kwargs(decl: Path) -> dict:
    """The declaration options exactly as tools/ata_configured/run_configured_suite.bat passes them to the reconciler
    (the CURRENT-RUN PATH under test: the audited runner passed no --subtests, so the split was never compared)."""
    bat = (CONF / "run_configured_suite.bat").read_text(encoding="utf-8")
    line = next(x for x in bat.splitlines() if "ata_junit_reconcile.py" in x and "--xml" in x)
    kw = {}
    if "--subtests " in line:
        kw["subtests_path"] = str(decl)
    if "--require-subtest-declaration" in line:
        kw["require_declaration"] = True
    return kw


def _record(rows) -> str:
    return json.dumps({"schema": "sx-subtest-record/1", "pytest": "9.2.0", "count": len(rows),
                       "subtests": [{"parent": p, "subtest": s, "outcome": o} for p, s, o in rows]})


def _pytest(tmp_path: Path, files: dict[str, str], *extra: str) -> tuple[Path, Path, Path]:
    """A real pytest 9 run (with the sx_subtest_record plugin) over files under qa/ata_adapter/tests."""
    for rel, text in files.items():
        f = tmp_path / "qa" / "ata_adapter" / "tests" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(CONF))
    p = subprocess.run([sys.executable, "-m", "pytest", "qa/ata_adapter/tests", "-p", "no:cacheprovider", "-p",
                        "sx_subtest_record", "--sx-subtest-record", str(tmp_path / "subtests.json"), "-v", "-rfEs",
                        f"--junitxml={tmp_path / 'r.xml'}", *extra], cwd=tmp_path, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300)
    (tmp_path / "c.txt").write_text(p.stdout + p.stderr + f"\nEXIT={p.returncode}\n", encoding="utf-8")
    return tmp_path / "r.xml", tmp_path / "c.txt", tmp_path / "subtests.json"


# ======================================================================= BETA3-AUD-03: per-parent split verified
LOOPS = '''import unittest


class T(unittest.TestCase):
    def test_plain(self):
        self.assertTrue(True)

    def test_loop(self):
        for i in range(3):
            with self.subTest(i=i):
                self.assertGreaterEqual(i, 0)

    def test_loop2(self):
        for n in ("a", "b"):
            with self.subTest(n=n):
                self.assertIn(n, "ab")
'''
P1 = "qa/ata_adapter/tests/test_a.py::T::test_loop"
P2 = "qa/ata_adapter/tests/test_a.py::T::test_loop2"
PLAIN = "qa/ata_adapter/tests/test_a.py::T::test_plain"


def test_beta3_aud_03_declaration_is_derived_from_the_adapter_source(tmp_path):
    """The expected split of the real adapter tests (nc18 = 11, x14 = 4) is derived from the source, not from a record;
    a loop over a non-literal iterable is refused (never guessed)."""
    m = _decl_mod()
    rows = m.derive(HERE / "qa" / "ata_adapter" / "tests")
    assert {r["node_id"]: r["count"] for r in rows} == {NC18: "11", X14: "4"}
    bad = tmp_path / "t"
    bad.mkdir()
    (bad / "test_z.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n"
                                   "        for v in VALUES:\n            with self.subTest(v=v):\n                pass\n",
                                   encoding="utf-8")
    with pytest.raises(m.NotDerivable, match="test_z.py:4"):
        m.derive(bad)


def test_beta3_aud_03_current_run_split_is_verified_against_the_declaration(tmp_path):
    """A real pytest run (3 + 2 subtests) with the source-derived declaration: the true record is ACCOUNTED; the same
    run with all 5 subtests re-attributed to one parent, to the parent without a loop, or with the split swapped (2 + 3)
    is REJECTED with the named per-parent reason (red on the audited tree: all three were ACCOUNTED / RECONCILED)."""
    xml, con, rec = _pytest(tmp_path, {"test_a.py": LOOPS})
    m = _decl_mod()
    decl = tmp_path / "decl.csv"
    assert m.main([str(tmp_path / "qa" / "ata_adapter" / "tests"), str(decl)]) == 0
    args = (str(xml), str(con))
    kw = dict(require_verbose=True, require_pass=True, historical=False, **_runner_kwargs(decl))
    r = _reconcile(*args, subtest_record=str(rec), **kw)
    assert r["status"] == "ACCOUNTED" and r["subtest_status"] == "RECONCILED", r["reasons"]
    assert r["subtests_per_parent"] == {"test_a.py::T::test_loop": {"passed": 3}, "test_a.py::T::test_loop2": {"passed": 2}}
    tampers = {
        "one parent": [(P1, f"(k={i})", "passed") for i in range(5)],
        "parent without a loop": [(PLAIN, f"(k={i})", "passed") for i in range(5)],
        "swapped": [(P1, "(i=0)", "passed"), (P1, "(i=1)", "passed"), (P2, "(n='a')", "passed"),
                    (P2, "(n='b')", "passed"), (P2, "(n='c')", "passed")],
    }
    for name, rows in tampers.items():
        f = tmp_path / f"{name.replace(' ', '_')}.json"
        f.write_text(_record(rows), encoding="utf-8")
        r = _reconcile(*args, subtest_record=str(f), **kw)
        assert r["status"] == "REJECTED", (name, r["subtests_per_parent"])
        assert any("per-parent split does not match the declaration" in x for x in r["reasons"]), (name, r["reasons"])
    # without a declaration the runner's mode refuses (the split would be whatever the record says)
    r = _reconcile(*args, subtest_record=str(rec), require_verbose=True, historical=False, require_declaration=True)
    assert r["status"] == "REJECTED" and any("no expected per-parent declaration" in x for x in r["reasons"])


def test_beta3_aud_03_real_beta2_run_with_forged_splits(tmp_path):
    """The auditor's reproduction on the real Beta.2 configured run2 (private raw evidence, treated as a current run):
    the true 11 / 4 record is ACCOUNTED; all 15 under one parent and the split swapped to 4 / 11 are REJECTED."""
    if not (B2_RUN2 / "adapter_configured.xml").is_file():
        pytest.skip("the Beta.2 configured run2 evidence is not on this machine")
    m = _decl_mod()
    decl = tmp_path / "decl.csv"
    assert m.main([str(HERE / "qa" / "ata_adapter" / "tests"), str(decl)]) == 0
    splits = {"true": (11, 4), "one parent": (15, 0), "swapped": (4, 11)}
    # BETA3-RA-12: the declaration also states the subtest ids; the records use exactly those ids, re-attributed
    with open(decl, newline="", encoding="utf-8") as fh:
        ids = [i for r in sorted(csv.DictReader(fh), key=lambda r: r["node_id"] != NC18)
               for i in json.loads(r.get("ids") or "[]")]
    if len(ids) != 15:
        ids = [f"(n={i})" for i in range(15)]           # a declaration without ids (FXB_TREE red run)
    out = {}
    for name, (a, b) in splits.items():
        rows = [(NC18, ids[i], "passed") for i in range(a)] + [(X14, ids[a + i], "passed") for i in range(b)]
        f = tmp_path / f"{name.replace(' ', '_')}.json"
        f.write_text(_record(rows), encoding="utf-8")
        out[name] = _reconcile(str(B2_RUN2 / "adapter_configured.xml"), str(B2_RUN2 / "adapter_configured.txt"),
                               str(B2_RUN2 / "collect.txt"), str(HERE / "tools" / "ata_configured" / "skips.csv"),
                               require_pass=True, require_verbose=True, mode="source-only",
                               subtest_record=str(f), historical=False, **_runner_kwargs(decl))
    assert out["true"]["status"] == "ACCOUNTED", out["true"]["reasons"]
    for name in ("one parent", "swapped"):
        assert out[name]["status"] == "REJECTED", name
        assert any("per-parent split does not match the declaration" in x for x in out[name]["reasons"])


def test_beta3_aud_03_record_parent_is_matched_by_full_path_and_json_keys_are_unique(tmp_path):
    """A record parent under another folder (evil/dir/test_a.py) is not the testcase test_a.py; a record with a duplicate
    JSON key ("subtests" twice: a bogus list hidden by the second) is refused."""
    xml, con, rec = _pytest(tmp_path, {"test_a.py": LOOPS})
    doc = json.loads(rec.read_text(encoding="utf-8"))
    moved = [dict(x, parent="evil/dir/" + x["parent"].rsplit("/", 1)[-1]) if x["parent"].endswith("test_loop") else x
             for x in doc["subtests"]]
    f = tmp_path / "moved.json"
    f.write_text(json.dumps(dict(doc, subtests=moved)), encoding="utf-8")
    r = _reconcile(str(xml), str(con), subtest_record=str(f), require_verbose=True, historical=False)
    assert r["status"] == "REJECTED" and any("names a parent that is not a testcase" in x for x in r["reasons"])
    text = json.dumps(doc)
    dup = text.replace('"subtests": [', '"subtests": [], "subtests": [', 1)
    assert dup != text
    f.write_text(dup.replace('"count": 5', '"count": 5'), encoding="utf-8")
    r = _reconcile(str(xml), str(con), subtest_record=str(f), require_verbose=True, historical=False)
    assert r["status"] == "REJECTED" and any("duplicate" in x and "key" in x for x in r["reasons"]), r["reasons"]


def test_beta3_aud_03_configured_runner_passes_the_source_declaration():
    """run_configured_suite.bat derives the declaration from the TESTED tree and passes it with
    --require-subtest-declaration (static check; the end-to-end runner run is test_b3_evid's configured-runner test)."""
    bat = (CONF / "run_configured_suite.bat").read_text(encoding="utf-8")
    assert "subtest_declaration.py\" \"%TREE%\\qa\\ata_adapter\\tests\" \"%OUT%\\subtests_expected.csv\"" in bat
    assert "--subtests \"%OUT%\\subtests_expected.csv\" --require-subtest-declaration --current" in bat


# ======================================================================= BETA3-AUD-11: reconciler / plugin gaps
VALID_ODD = '''import unittest
import pytest


class T(unittest.TestCase):
    def test_plain(self):
        self.assertTrue(True)

    def test_same_description(self):
        for i in range(3):
            with self.subTest():
                self.assertGreaterEqual(i, 0)

    def test_paren_in_failed_description(self):
        for m in ("f(x)", "ok"):
            with self.subTest(msg=m):
                self.assertEqual(m, "ok")


@pytest.mark.xfail(reason="known defect, synthetic")
def test_expected_failure():
    assert False
'''


def test_beta3_aud_11_valid_real_runs_are_accounted(tmp_path):
    """Real pytest 9 runs the audited reconciler refused although they are valid: an xfailed testcase (with its reason),
    a loop of identical subTest() descriptions, a failed subtest whose description contains ')' (pytest prints
    "SUBFAILED[f(x)]"). Corrected: ACCOUNTED (failures reported, not hidden), per-parent split exact."""
    xml, con, rec = _pytest(tmp_path, {"test_a.py": VALID_ODD})
    r = _reconcile(str(xml), str(con), subtest_record=str(rec), require_verbose=True, historical=False)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    assert r["outcomes"] == {"passed": 2, "failed": 1, "xfailed": 1}
    assert r["subtests_per_parent"] == {"test_a.py::T::test_paren_in_failed_description": {"failed": 1, "passed": 1},
                                        "test_a.py::T::test_same_description": {"passed": 3}}
    ids = [x["subtest"] for x in json.loads(rec.read_text(encoding="utf-8"))["subtests"]]
    assert sorted(ids) == ["(<subtest>)", "(<subtest>) #2", "(<subtest>) #3", "[f(x)]", "[ok]"]   # unique ids
    # a duplicated record row is still caught
    doc = json.loads(rec.read_text(encoding="utf-8"))
    f = tmp_path / "dup.json"
    rows = doc["subtests"] + doc["subtests"][-1:]
    f.write_text(json.dumps(dict(doc, subtests=rows, count=len(rows))), encoding="utf-8")
    r = _reconcile(str(xml), str(con), subtest_record=str(f), require_verbose=True, historical=False)
    assert r["status"] == "REJECTED"


def test_beta3_aud_11_same_file_name_in_two_folders(tmp_path):
    """tests/a/test_a.py and tests/b/test_a.py are two node ids (the audited tool folded them into one duplicate)."""
    one = "def test_x():\n    assert True\n"
    xml, con, rec = _pytest(tmp_path, {"a/test_a.py": one, "b/test_a.py": one}, "--import-mode=importlib")
    r = _reconcile(str(xml), str(con), subtest_record=str(rec), require_verbose=True, historical=False)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    assert sorted(x["node_id"] for x in r["nodes"]) == ["qa/ata_adapter/tests/a/test_a.py::test_x",
                                                        "qa/ata_adapter/tests/b/test_a.py::test_x"]


def test_beta3_aud_11_zero_test_run_is_not_evidence(tmp_path):
    """An XML with no testcase ('no tests ran', exit 0 or no EXIT line) is REJECTED (the audited tool ACCOUNTED it)."""
    (tmp_path / "r.xml").write_text('<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite '
                                    'name="pytest" errors="0" failures="0" skipped="0" tests="0" time="0.1">'
                                    '</testsuite></testsuites>', encoding="utf-8")
    for exit_line in ("EXIT=0\n", ""):
        (tmp_path / "c.txt").write_text("collecting ... collected 0 items\n\n======== no tests ran in 0.01s ========\n"
                                        + exit_line, encoding="utf-8")
        r = _reconcile(str(tmp_path / "r.xml"), str(tmp_path / "c.txt"), historical=False)
        assert r["status"] == "REJECTED" and any("no testcase" in x for x in r["reasons"]), r["reasons"]


SAN_CASES = {
    "pytest-of": "E:\\work\\pytest-of-Zedpersonlong\\pytest-0",
    "posix home": "/home/zedpersonlong/proj/x.py",
    "bare user": "getpass.getuser() returned 'Zedpersonlong'",
    "email": "author zedpersonlong@example.org",
    "documents and settings": "C:\\Documents and Settings\\Zedpersonlong\\x",
    "8.3 short name": "C:\\Users\\ZEDPER~1\\AppData\\Local\\Temp\\x.py",
}


def test_beta3_aud_11_sanitizer_removes_the_user_name_outside_profile_paths(tmp_path, monkeypatch):
    """The identity comes from the environment (synthetic here; never hard-coded): the user name in pytest-of-<name>,
    /home/<name>, an e-mail, a bare word, Documents and Settings and the 8.3 short form is replaced, exit 0, node ids
    kept; a sanitizer that leaves a bare name is caught by the scanner (the audited tool exited 0 with the name left)."""
    monkeypatch.setenv("USERNAME", "Zedpersonlong")
    monkeypatch.setenv("COMPUTERNAME", "BOX-QX7731")
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Zedpersonlong")
    monkeypatch.setenv("TEMP", r"E:\tmp_qx")
    monkeypatch.setenv("TMP", r"E:\tmp_qx")
    sj = _load(ROOT / "tools" / "sanitize_junit.py", "sanitize_junit_fxb")
    for i, (name, text) in enumerate(SAN_CASES.items()):
        d = tmp_path / f"c{i}"
        (d / "in").mkdir(parents=True)
        esc = text.replace("&", "&amp;").replace("<", "&lt;")
        (d / "in" / "g.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="0" failures="0" '
            'skipped="1" tests="1" time="1" hostname="BOX-QX7731"><testcase classname="tests.test_p" name="t" '
            f'time="0.1"><skipped type="pytest.skip" message="m">{esc}</skipped></testcase></testsuite></testsuites>',
            encoding="utf-8")
        (d / "in" / "g.txt").write_text(text + "\n===== 1 skipped in 1.50s =====\n", encoding="utf-8")
        rc = sj.main([str(d / "out"), str(d / "in" / "g.xml"), str(d / "in" / "g.txt")])
        for f in ("g.xml", "g.txt"):
            out = (d / "out" / f).read_text(encoding="utf-8").lower()
            assert "zedperson" not in out and "zedper~1" not in out, (name, f, out[:300])
        assert rc == 0, name
    s = sj.Sanitizer()
    assert any("user name" in h for h in s.scan(b"pytest-of-Zedpersonlong", "x")), "scanner misses a bare user name"


def test_beta3_aud_11_sha256sums_cover_every_aud23_03_input():
    """evidence_inputs/aud23_03/SHA256SUMS.txt lists every file of the folder (beta2_source_rerun_results.json was
    missing) and every digest is correct."""
    d = HERE / "docs" / "v1.4.0-beta.3" / "evidence_inputs" / "aud23_03"
    sums = dict(reversed(x.split("  ", 1)) for x in (d / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())
    files = {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"}
    assert set(sums) == files
    assert all(hashlib.sha256((d / f).read_bytes()).hexdigest() == h for f, h in sums.items())


def test_beta3_aud_11_runner_hygiene_and_documented_options():
    """run_configured_suite.bat removes an earlier run's subtests.json before the run and puts only a private copy of
    the plugin on PYTHONPATH (not the whole tools folder); run_aud23_03.py documents no option it does not have."""
    bat = (CONF / "run_configured_suite.bat").read_text(encoding="utf-8")
    run_at = bat.index("-p sx_subtest_record")
    assert bat.index('del "%OUT%\\subtests.json"') < run_at
    assert 'set "PYTHONPATH=%OUT%\\_plugin"' in bat and 'set "PYTHONPATH=%HERE:~0,-1%"' not in bat
    doc = (ROOT / "tools" / "run_aud23_03.py").read_text(encoding="utf-8").split('"""')[1]
    assert "--probe" not in doc and "--self-check" not in doc


# ======================================================================= BETA3-AUD-10: validation verifier gaps
def _val():
    sys.path.insert(0, str(HERE / "tests"))
    import test_b3_val as T  # noqa: E402  (the B2-VAL-O01 fakes: a budget stop inside draw 3)
    from statexplore.discovery import partition as PV
    return T, PV


def test_beta3_aud_10_refused_fit_requires_the_cap_used_up():
    """A genuine mid-draw budget stop verifies; the same record with the cap raised (denied 1 with used < cap), or one
    chunk's refused fit with budget left in that chunk, or the fit-budget block removed while a part is budget-stopped,
    is refused (red on the audited tree: verified)."""
    import copy
    T, PV = _val()
    rec = T._boot_runner(T._MidDrawSession(), chunk=1, cap=5).execute()
    assert rec["status"] == "partial" and rec["fit_budget"]["denied"] == 1
    assert PV.verify_record(rec)["verified"], PV.verify_record(rec)
    v = copy.deepcopy(rec)
    v["fit_budget"]["cap"] = 50
    r = PV.verify_record(v)
    assert not r["verified"] and any("only 5 of 50 allowed fits were used" in str(f) for f in r["findings"]), r
    v = copy.deepcopy(rec)
    a = next(a for a in v["execution"]["attempts"] if a.get("denied"))
    a["remaining_before"] += 3
    r = PV.verify_record(v)
    assert not r["verified"] and any("refused in a chunk that used" in str(f) for f in r["findings"]), r
    v = copy.deepcopy(rec)
    v.pop("fit_budget")
    r = PV.verify_record(v)
    assert not r["verified"] and any("no fit-budget counters" in str(f) for f in r["findings"]), r


@pytest.mark.parametrize("denied", [float("nan"), -1, 0.5, None, 0])
def test_beta3_aud_10_roster_verifier_needs_an_exact_refused_fit_count(denied):
    """verify_boot_roster: a budget draw is accepted only with an exact positive refused-fit counter; NaN, -1, 0.5,
    None or 0 is a finding (red on the audited tree: NaN and -1 gave none). Positive control: denied = 1 (and 1.0, as R
    returns numbers) gives none."""
    T, PV = _val()
    d = T._draws()
    ro = [T._ro(1, True, True), T._ro(2, False, False)]
    f = PV.verify_boot_roster(d, ro, [1, 2], {1: "fitted", 2: "budget"}, denied)
    assert any(x.check == "roster.selection" for x in f), (denied, f)
    for ok in (1, 1.0):
        assert PV.verify_boot_roster(d, ro, [1, 2], {1: "fitted", 2: "budget"}, ok) == []
