"""Beta.2 internal-audit corrections BETA2-AUD-01..10 (BETA2_INTERNAL_AUDIT_REPORT.md, fresh audit of c311f9b..ee01adb).

Every test is red on ee01adb (the audited integration head) and, where the defect predates Beta.2, on beta.1 (c311f9b);
the raw red outputs are kept privately in the workstream's scratch folder (WS_FIX_NOTES.md). Synthetic data only.

B2FIX_TREE (optional) names the checkout whose tools / qa / fixtures are tested (default: this file's checkout), so the
same file runs against the predecessor trees for the red evidence."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402

ROOT = Path(os.environ.get("B2FIX_TREE") or Path(__file__).resolve().parents[1])
ATA = ROOT / "qa" / "ata_adapter"
TOOL = ROOT / "tools" / "ata_junit_reconcile.py"
RUNNER = ROOT / "tools" / "ata_configured" / "run_configured_suite.bat"
PY313 = Path(os.environ.get("B2FIX_PY313", r"E:\sx_w0c_work\py\py313\python.exe"))


def _load(tmp_path: Path, df: pd.DataFrame, name: str, continuous=()):
    p = tmp_path / name
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for v in continuous:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


# ================================================================ BETA2-AUD-01: Screening survey designs (D04 parity)

def _fpc_frame(seed: int = 1) -> pd.DataFrame:
    """Two strata (5 and 3 PSUs in the population, 3 and 2 sampled), 5 rows per PSU; constant-per-stratum FPC counts and
    fractions and a two-valued weight: all import as nominal (categorical-coded numeric columns)."""
    rng = np.random.default_rng(seed)
    rows = []
    for h, npsu, n_pop in (("A", 3, 5), ("B", 2, 3)):
        for p in range(npsu):
            for i in range(5):
                rows.append(dict(st=h, psu=f"{h}{p}", y=float(rng.normal()), x=float(rng.normal()), Npsu=n_pop,
                                 frac=npsu / n_pop, w=[2, 4][i % 2]))
    return pd.DataFrame(rows)


AUD01_DESIGNS = {"fpc counts": dict(fpc="Npsu"), "fpc fractions": dict(fpc="frac"), "coded weight": dict(weight="w"),
                 "coded weight + fpc": dict(weight="w", fpc="Npsu")}


@pytest.mark.r
@pytest.mark.parametrize("name", sorted(AUD01_DESIGNS))
def test_beta2_aud_01_screening_survey_design_restores_numeric_codes(r_session, tmp_path, name):
    """Red on ee01adb and beta.1: every categorical-coded weight / FPC design failed in survey Screening with 'R error:
    missing value where TRUE/FALSE needed' (the Survey page had the D04 fix, Screening did not). Corrected: the result
    equals the same design with the columns declared continuous (identical numeric values reach survey)."""
    from statexplore.analysis import screening as SC
    from statexplore.analysis.survey import SurveyDesign

    d = _fpc_frame()
    coded = _load(tmp_path, d, "coded.csv", continuous=("y", "x"))
    assert all(coded.var(c).is_categorical for c in ("Npsu", "frac", "w"))       # the scenario of the finding
    plain = _load(tmp_path, d, "plain.csv", continuous=("y", "x", "Npsu", "frac", "w"))
    out = {}
    for label, ds in (("coded", coded), ("continuous", plain)):
        des = SurveyDesign(psu="psu", strata="st", **AUD01_DESIGNS[name]).to_dict()
        res, _ = SC.run(r_session, ds, SC.ScreeningSpec("y", ["x"], design="survey", survey=des))
        assert res.status.value in ("ok", "warning"), (label, res.status, res.messages)
        t = next(t for t in res.tables if t.name == "Screening tests")
        row = dict(zip(t.columns, t.rows[0]))
        assert row["status"] == "valid", (label, row)
        out[label] = row
    for k in ("effect", "ci_low", "ci_high", "statistic", "df1", "p"):
        assert out["coded"][k] == pytest.approx(out["continuous"][k], rel=1e-12, abs=0), k


def test_beta2_aud_01_one_design_producer_for_survey_and_screening(tmp_path):
    """No divergent semantics: Screening's design lines ARE survey.design_r_lines (its own object names)."""
    from statexplore.analysis import screening as SC
    from statexplore.analysis import survey as S

    ds = _load(tmp_path, _fpc_frame(), "d.csv", continuous=("y", "x"))
    d = S.SurveyDesign(psu="psu", strata="st", weight="w", fpc="Npsu")
    spec = SC.ScreeningSpec("y", ["x"], design="survey", survey=d.to_dict())
    lines = SC._survey_lines(ds, spec)
    assert lines == S.design_r_lines(ds, d, frame="sx_sc_base", design="sx_sv_des", dv="sx_sv_dv")
    assert sum("numeric design values of a categorical column" in x for x in lines) == 2      # weight and FPC


# ================================================================ BETA2-AUD-02: replicate weights + FPC

def _rep_frame() -> pd.DataFrame:
    d = _fpc_frame()
    psus = sorted(d.psu.unique())
    for k, p in enumerate(psus):
        d[f"r{k}"] = (d.psu != p) * 1.0 * len(psus) / (len(psus) - 1)
    return d.assign(w1=1.0, N=10.0)


def _rep_ds(tmp_path):
    d = _rep_frame()
    reps = [c for c in d.columns if re.fullmatch(r"r\d", c)]
    return _load(tmp_path, d, "rep.csv", continuous=("y", "x", "w1", "N", *reps)), reps


def test_beta2_aud_02_fpc_with_replicate_weights_refused_with_capability(tmp_path):
    """Red on ee01adb and beta.1: check_design accepted an FPC with replicate weights; svrepdesign never received it,
    explain_design said 'Finite population correction from N' and the SE was identical with and without it."""
    from statexplore.analysis import screening as SC
    from statexplore.analysis import survey as S

    ds, reps = _rep_ds(tmp_path)
    d = S.SurveyDesign(weight="w1", fpc="N", replicate_weights=reps, replicate_type="JK1")
    with pytest.raises(S.SurveyInputError, match="cannot be combined with replicate weights") as e:
        S.check_design(ds, d)
    assert e.value.capability == "survey.design.fpc_replicate"
    assert not any(x.startswith("Finite population correction from N.") for x in S.explain_design(ds, d))
    assert any("NOT applied" in x for x in S.explain_design(ds, d))

    class NoR:                                 # the refusal comes before any R request
        def run(self, *a, **k):
            raise AssertionError("an R request was made for a refused design")
    with pytest.raises(S.SurveyInputError):
        S.run(NoR(), ds, d, "mean", ["y"])
    with pytest.raises(SC.ScreeningError, match="cannot be combined with replicate weights"):        # Screening route
        SC.plan(ds, SC.ScreeningSpec("y", ["x"], design="survey", survey=d.to_dict()))
    # positive controls: replicate weights without an FPC, and an FPC on a Taylor design, stay accepted
    S.check_design(ds, S.SurveyDesign(weight="w1", replicate_weights=reps, replicate_type="JK1"))
    S.check_design(ds, S.SurveyDesign(psu="psu", strata="st", fpc="N"))


def test_beta2_aud_02_survey_page_refuses_before_any_run(qtbot, tmp_path, monkeypatch):
    """The real Survey page: FPC combo + replicate-weight selection, the real Run button: a message with the reason, no
    worker submission; the 'What can this design model?' text says the FPC is not applied. Positive control: without
    the FPC the same click submits the run."""
    from PySide6.QtWidgets import QMessageBox, QPushButton

    from statexplore.core.project import Project
    from statexplore.gui.pages.survey import SurveyPage
    from statexplore.gui.state import AppState

    ds, reps = _rep_ds(tmp_path)
    st = AppState()
    ran, msgs = [], []
    st.run_r = lambda fn, done, err: ran.append(fn)
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: msgs.append(a[2])))
    page = SurveyPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    page.weight.setCurrentIndex(page.weight.findData("w1"))
    page.fpc.setCurrentIndex(page.fpc.findData("N"))
    page.rep_sel.set_selected(reps)
    page.kind.setCurrentIndex(page.kind.findData("mean"))
    page.var_sel.set_selected(["y"])
    assert page.design().fpc == "N" and page.design().replicate_weights == reps
    page.run_btn.click()
    assert not ran and msgs and "cannot be combined with replicate weights" in msgs[-1]
    next(b for b in page.findChildren(QPushButton) if b.text() == "What can this design model?").click()
    assert "NOT applied" in page.output.toPlainText()
    page.fpc.setCurrentIndex(page.fpc.findData(None))
    page.run_btn.click()
    assert len(ran) == 1


def test_beta2_aud_02_historical_record_report_does_not_claim_the_fpc():
    """A record written by an earlier version with both (its FPC was ignored) is reported as such."""
    from statexplore.analysis.reporting import render
    from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table

    r = AnalysisResult(kind="survey", title="Survey analysis: Means", engine=EngineInfo("R", "x"), script="",
                       status=Status.OK, inputs={"design": {"weight": "w1", "fpc": "N", "replicate_weights": ["r0", "r1"],
                                                            "replicate_type": "JK1", "lonely_psu": "fail"}},
                       tables=[Table("Weighted means", ["variable", "mean", "se"], [["y", 0.1, 0.05]])])
    text = render(r, style="technical").sections["Methods"]
    assert "fpc = N (recorded, but NOT applied: replicate-weight design)" in text


# ================================================================ BETA2-AUD-03: typed Fisher MC 2 x 2 provenance

def _rxc(cells) -> pd.DataFrame:
    rows = []
    for i, row in enumerate(cells):
        for j, n in enumerate(row):
            rows += [{"r": f"r{i + 1}", "c": f"c{j + 1}"}] * int(n)
    return pd.DataFrame(rows)


@pytest.mark.r
def test_beta2_aud_03_fresh_fisher_mc_2x2_typed_record_has_no_earlier_version_note(r_session, tmp_path):
    """Red on ee01adb: the beta.2 2 x 2 label ('... the Monte Carlo option does not apply') contains 'Monte Carlo', so
    every fresh record got the note 'computed by an earlier version'. Corrected: exact labels; the historical label still
    gets its note; an r x c Monte Carlo record is unchanged; an unknown Fisher label is refused."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.typed_result import TypedResultError
    from statexplore.core.typed_result import typed_record

    def fit(cells, opts):
        p = tmp_path / f"t{len(list(tmp_path.iterdir()))}.csv"
        _rxc(cells).to_csv(p, index=False)
        ds = import_file(p)
        return run_analysis(r_session, ds, BY_KEY["assoc_table"], {"row": ["r"], "col": ["c"]}, opts)[0]

    def fisher(rec):
        return next(h for h in rec["hypotheses"] if h["key"] == "fisher")

    res = fit([[2, 1], [0, 3]], {"test": "fisher_mc", "seed": 7})
    t = next(t for t in res.tables if t.name == "Test of independence")
    label = next(r[t.columns.index("test")] for r in t.rows if str(r[t.columns.index("test")]).startswith("Fisher"))
    assert label == ("Fisher's exact test (exact p: a 2 x 2 table is never simulated; the Monte Carlo option does not "
                     "apply)")
    h = fisher(typed_record(res))
    assert h["method"] == "exact" and not h.get("notes"), h
    # the historical (beta.1) label of the same table keeps its provenance note
    i = t.columns.index("test")
    for r in t.rows:
        if str(r[i]).startswith("Fisher"):
            r[i] = "Fisher's exact test (Monte Carlo p, 100,000 tables, seed 7)"
    h = fisher(typed_record(res))
    assert h["method"] == "exact" and h["notes"] and "earlier version" in h["notes"][0]
    for r in t.rows:                   # a label that is neither: refused, never read by a substring
        if str(r[i]).startswith("Fisher"):
            r[i] = "Fisher's exact test (Monte Carlo variant)"
    with pytest.raises(TypedResultError, match="contradicts the request"):
        typed_record(res)
    # r x c with Monte Carlo: simulated, no note (positive control)
    res = fit([[3, 1, 2], [1, 4, 0], [2, 0, 5]], {"test": "fisher_mc", "seed": 11})
    h = fisher(typed_record(res))
    assert h["method"] == "monte_carlo" and h["replicates"] == 100000 and h["seed"] == 11 and not h.get("notes")


# ================================================================ BETA2-AUD-04 / 06: configured ATA runner, qualification

def _adapter_version() -> str:
    m = re.search(r"^ADAPTER_VERSION='([^']+)'", (ATA / "controller" / "adapter.py").read_text(encoding="utf-8"), re.M)
    return m.group(1)


def _manifest_zip(path: Path, mode: str, adapter: str | None = None) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("run_manifest.json", json.dumps({"adapter": adapter or _adapter_version(), "mode": mode}))
    return path


XVER_PROBE = r"""
import json, sys
sys.path[:0] = ['.', '..']
import test_xver as X
out = {}
def call(name, fn):
    try:
        out[name] = ['ok', repr(fn())]
    except Exception as e:
        out[name] = [type(e).__name__, str(e)]
call('frozen_args', lambda: X.frozen_args(X.CURRENT))
call('runtimes', lambda: X.runtimes())
call('problems', lambda: X.qualification_problems())
import unittest
s = unittest.defaultTestLoader.loadTestsFromName('test_xver.QualificationEvidence') if hasattr(X, 'QualificationEvidence') else None
if s is not None:
    r = unittest.TextTestRunner(stream=open('nul' if sys.platform == 'win32' else '/dev/null', 'w')).run(s)
    out['qualification_test'] = 'failed' if (r.failures or r.errors) else ('skipped' if r.skipped else 'passed')
else:
    out['qualification_test'] = 'absent'
print(json.dumps(out))
"""


def _xver(env_extra: dict) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("ATA_")}
    env.update(env_extra)
    p = subprocess.run([sys.executable, "-X", "utf8", "-c", XVER_PROBE], cwd=ATA / "tests", env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_beta2_aud_04_xver_qualification_mode_never_accepts_source_or_missing_frozen_evidence(tmp_path):
    """Red on ee01adb: with only a candidate-source archive and no frozen controller, test_xver reviewed the archive
    without pins (frozen_args -> []) and dropped the frozen runtime silently, so a configured run could report a full
    pass without any frozen evidence. Corrected: ATA_REQUIRE_FROZEN=1 makes each of these an error and the
    QualificationEvidence control fails; without it (SOURCE-ONLY) the source review is unchanged and the control skips;
    with genuine frozen-mode inputs the qualification control has no problem (positive control)."""
    src = _manifest_zip(tmp_path / "src.zip", "SOURCE_CANDIDATE_UNACCEPTED")
    base = {"ATA_CURRENT_ARCHIVE": str(src), "ATA_CURRENT_KILLED": str(src), "ATA_FIXTURES_ZIP": str(src),
            "ATA_XVER_PYTHONS": sys.executable}
    q = _xver({**base, "ATA_REQUIRE_FROZEN": "1"})
    assert q["frozen_args"][0] == "RuntimeError" and "source-mode" in q["frozen_args"][1], q
    assert q["runtimes"][0] == "RuntimeError" and "ATA_FROZEN_CONTROLLER" in q["runtimes"][1], q
    assert q["qualification_test"] == "failed", q
    s = _xver(base)                                                     # SOURCE-ONLY: unchanged reviewer inputs
    assert s["frozen_args"] == ["ok", "[]"] and s["runtimes"][0] == "ok" and s["qualification_test"] == "skipped", s
    frozen = _manifest_zip(tmp_path / "frozen.zip", "FROZEN_QA_PILOT_UNACCEPTED_HOST")
    exe = tmp_path / "ATA_Controller.exe"
    exe.write_bytes(b"MZ")
    if not PY313.is_file():
        pytest.skip("the Python 3.13 runtime is not available for the positive control")
    ok = _xver({"ATA_CURRENT_ARCHIVE": str(frozen), "ATA_CURRENT_KILLED": str(frozen), "ATA_FIXTURES_ZIP": str(frozen),
                "ATA_FROZEN_CONTROLLER": str(exe), "ATA_CURRENT_QA_SHA256": "a" * 64, "ATA_CURRENT_TREE_SHA256": "b" * 64,
                "ATA_XVER_PYTHONS": os.pathsep.join([sys.executable, str(PY313)]), "ATA_REQUIRE_FROZEN": "1"})
    assert ok["problems"] == ["ok", "[]"] and ok["qualification_test"] == "passed", ok


FAKE_TEST = "import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n"


def _fake_tree(tmp_path: Path, modules=("test_adapter", "test_xver", "test_process_records", "test_v090", "test_v0100", "test_v0101", "test_v0111", "test_v0112", "test_v0113", "test_v0120", "test_v0121")) -> Path:   # + adapter 0.10.0, + adapter 0.10.1, + adapter 0.11.1, + adapter 0.11.2, + adapter 0.11.3, + adapter 0.12.0
    tree = tmp_path / "tree"
    (tree / "qa" / "ata_adapter" / "tests").mkdir(parents=True)
    (tree / "tools").mkdir()
    (tree / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")         # rootdir = the tree, as in the repository
    shutil.copy2(TOOL, tree / "tools" / TOOL.name)
    for m in modules:
        (tree / "qa" / "ata_adapter" / "tests" / f"{m}.py").write_text(FAKE_TEST, encoding="utf-8")
    return tree


def _run_suite(tmp_path: Path, tree: Path, name: str, env_lines: list[str]):
    env_bat = tmp_path / f"env_{name}.bat"
    env_bat.write_text("@echo off\r\n" + "".join(f'set "{x}"\r\n' for x in
                                                 [f"ATA_SUITE_PYTHON={sys.executable}", *env_lines]), encoding="ascii")
    out = tmp_path / f"out_{name}"
    env = {k: v for k, v in os.environ.items() if not k.startswith("ATA_")}
    p = subprocess.run(["cmd.exe", "/d", "/c", str(RUNNER), str(env_bat), str(out), str(tree)], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    return p, out


win_only = pytest.mark.skipif(sys.platform != "win32", reason="run_configured_suite.bat is a Windows batch file")


@win_only
def test_beta2_aud_04_configured_runner_refuses_a_qualification_run_without_frozen_inputs(tmp_path):
    """Red on ee01adb: run_configured_suite.bat with only source inputs reported ACCOUNTED and exit 0 whatever was
    intended. Corrected: ATA_REQUIRE_FROZEN=1 without the frozen controller / archives exits 65 before running anything,
    and a run without it is labelled SOURCE-ONLY (NON-QUALIFYING) in run_mode.txt, recon.txt and recon.json."""
    tree = _fake_tree(tmp_path)
    p, out = _run_suite(tmp_path, tree, "q", ["ATA_REQUIRE_FROZEN=1", f"ATA_XVER_PYTHONS={sys.executable}"])
    assert p.returncode == 65, (p.returncode, p.stdout[-2000:])
    assert "QUALIFICATION REFUSED" in (out / "run_mode.txt").read_text(encoding="utf-8")
    assert "ATA_FROZEN_CONTROLLER" in (out / "run_mode.txt").read_text(encoding="utf-8")
    assert not (out / "adapter_configured.xml").exists()
    p, out = _run_suite(tmp_path, tree, "s", [f"ATA_XVER_PYTHONS={sys.executable}"])
    assert p.returncode == 0, (p.returncode, p.stdout[-3000:])
    assert "SOURCE-ONLY (NON-QUALIFYING)" in (out / "run_mode.txt").read_text(encoding="utf-8")
    assert "ACCOUNTED (SOURCE-ONLY, NON-QUALIFYING)" in (out / "recon.txt").read_text(encoding="utf-8")
    r = json.loads((out / "recon.json").read_text(encoding="utf-8"))
    assert (r["evidence_mode"], r["qualifying"]) == ("source-only", False)


@win_only
@pytest.mark.skipif(not PY313.is_file(), reason="the Python 3.13 runtime is not available")
def test_beta2_aud_06_runner_exit_code_includes_the_second_interpreter(tmp_path):
    """Red on ee01adb: the 3.13 unittest result (EXIT=) did not feed the runner's exit code, so a 3.13 failure next to
    an accounted pytest run exited 0; one interpreter skipped 3.13 without a word. Corrected: a failing 3.13 run makes
    the exit code non-zero with the named reason; a missing second interpreter is stated in py313_unittest.txt (and is
    refused by a qualification run, see AUD-04). Positive control: all four modules pass under 3.13 -> exit 0."""
    tree = _fake_tree(tmp_path, modules=("test_adapter", "test_xver", "test_process_records"))     # test_v090 missing
    two = f"ATA_XVER_PYTHONS={sys.executable};{PY313}"
    p, out = _run_suite(tmp_path, tree, "fail313", [two])
    assert "EXIT=0" not in (out / "py313_unittest.txt").read_text(encoding="utf-8")
    assert "ACCOUNTED" in (out / "recon.txt").read_text(encoding="utf-8")          # the pytest run itself is clean
    assert p.returncode != 0, p.stdout[-3000:]
    assert "second interpreter exited" in (out / "recon.txt").read_text(encoding="utf-8")
    p, out = _run_suite(tmp_path, tree, "one", [f"ATA_XVER_PYTHONS={sys.executable}"])
    assert "NOT RUN" in (out / "py313_unittest.txt").read_text(encoding="utf-8")
    tree2 = _fake_tree(tmp_path / "ok")
    p, out = _run_suite(tmp_path, tree2, "ok313", [two])
    assert p.returncode == 0 and "EXIT=0" in (out / "py313_unittest.txt").read_text(encoding="utf-8"), p.stdout[-3000:]


# ================================================================ BETA2-AUD-05: JUnit reconciler strictness

def _tool():
    import importlib.util

    spec = importlib.util.spec_from_file_location("ata_junit_reconcile_fix", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


P = "qa.ata_adapter.tests."


def _tc(mod, cls, name, body=""):
    return f'<testcase classname="{P}{mod}.{cls}" name="{name}" time="0.1">{body}</testcase>'


PASS = [_tc("test_a", "T", "test_1"), _tc("test_a", "T", "test_2"), _tc("test_b", "U", "test_3")]
SKIP = _tc("test_b", "U", "test_4", '<skipped type="pytest.skip" message="no env">x</skipped>')
IDS = ["test_a.py::T::test_1", "test_a.py::T::test_2", "test_b.py::U::test_3", "test_b.py::U::test_4"]


def _xml(cases, tests=None, failures=0, errors=0, skipped=1, extra_root=""):
    tests = len(cases) if tests is None else tests
    s = (f'<testsuite name="pytest" errors="{errors}" failures="{failures}" skipped="{skipped}" tests="{tests}" '
         f'time="1" hostname="h">' + "".join(cases) + "</testsuite>")
    return f'<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests">{s}{extra_root}</testsuites>'


def _console(summary, collected, lines="", exit_=0):
    return f"collected {collected} items\n{lines}\n======= {summary} in 1.00s =======\nEXIT={exit_}\n"


VERBOSE_OK = "\n".join([f"tests\\{IDS[0].replace('/', chr(92))} PASSED [ 25%]", f"tests\\{IDS[1]} PASSED [ 50%]",
                        f"tests\\{IDS[2]} PASSED [ 75%]", f"tests\\{IDS[3]} SKIPPED (no env) [100%]"])


def _rec(tmp_path, x, c, **kw):
    d = tmp_path / f"r{len(list(tmp_path.iterdir()))}"
    d.mkdir()
    (d / "r.xml").write_text(x, encoding="utf-8")
    (d / "c.txt").write_text(c, encoding="utf-8")
    (d / "col.txt").write_text("\n".join("qa/ata_adapter/tests/" + i for i in IDS) + "\n\n4 tests collected\n",
                               encoding="utf-8")
    (d / "sk.csv").write_text("node_id,justification\nqa/ata_adapter/tests/test_b.py::U::test_4,needs env X\n",
                              encoding="utf-8")
    return _tool().reconcile(str(d / "r.xml"), str(d / "c.txt"), str(d / "col.txt"), str(d / "sk.csv"), **kw)


AUD05_ADVERSE = {
    "testcase directly under testsuites": (
        _xml(PASS + [SKIP], extra_root=_tc("test_c", "V", "test_9", '<failure message="hidden"/>')),
        _console("3 passed, 1 skipped", 4), "integrity: <testsuites> holds elements other than <testsuite>"),
    "unknown outcome tag": (
        _xml([PASS[0], _tc("test_a", "T", "test_2", '<Failure message="x"/>'), PASS[2], SKIP]),
        _console("3 passed, 1 skipped", 4), "unknown child elements ['Failure']"),
    "outcomes swapped between nodes (verbose console)": (
        _xml(PASS + [SKIP]),
        _console("3 passed, 1 skipped", 4, VERBOSE_OK.replace("test_3 PASSED", "test_3 SKIPPED").replace(
            "test_4 SKIPPED (no env)", "test_4 PASSED")), "per-node outcomes differ"),
    "two summary lines": (
        _xml(PASS + [SKIP]), _console("1 failed, 2 passed, 1 skipped", 4, exit_=1) + _console("3 passed, 1 skipped", 4),
        "pytest summary lines"),
}


@pytest.mark.parametrize("case", sorted(AUD05_ADVERSE))
def test_beta2_aud_05_reconciler_rejects_inconsistent_junit(tmp_path, case):
    """Red on ee01adb (audit junit_crafted P1, P2, P3, P8): each was ACCOUNTED. Corrected: REJECTED with the reason."""
    x, c, reason = AUD05_ADVERSE[case]
    r = _rec(tmp_path, x, c)
    assert r["status"] == "REJECTED" and any(reason in m for m in r["reasons"]), r["reasons"]


def test_beta2_aud_05_reconciler_positive_controls(tmp_path):
    """Consistent runs stay ACCOUNTED: plain, verbose (Windows separators), a setup error, a failed subtest shown by its
    SUBFAILED line; --require-verbose rejects a console without per-node lines."""
    assert _rec(tmp_path, _xml(PASS + [SKIP]), _console("3 passed, 1 skipped", 4))["status"] == "ACCOUNTED"
    r = _rec(tmp_path, _xml(PASS + [SKIP]), _console("3 passed, 1 skipped", 4, VERBOSE_OK), require_verbose=True)
    assert r["status"] == "ACCOUNTED", r["reasons"]
    r = _rec(tmp_path, _xml(PASS + [SKIP]), _console("3 passed, 1 skipped", 4), require_verbose=True)
    assert any("no verbose line" in m for m in r["reasons"])
    err = [PASS[0], _tc("test_a", "T", "test_2", '<error message="setup">e</error>'), PASS[2], SKIP]
    lines = VERBOSE_OK.replace("test_2 PASSED [ 50%]", "test_2 ERROR [ 50%]")
    r = _rec(tmp_path, _xml(err, errors=1), _console("2 passed, 1 skipped, 1 error", 4, lines, exit_=1))
    assert r["status"] == "ACCOUNTED", r["reasons"]
    sub = [PASS[0], _tc("test_a", "T", "test_2", '<failure message="subtest">x</failure>'), PASS[2], SKIP]
    lines = VERBOSE_OK.replace("test_2 PASSED [ 50%]", "test_2 SUBFAILED(i=1) [ 50%]\ntests\\test_a.py::T::test_2 "
                                                       "PASSED [ 50%]")
    r = _rec(tmp_path, _xml(sub, failures=1, tests=5), _console("1 failed, 3 passed, 1 skipped", 4, lines, exit_=1))
    assert r["status"] == "ACCOUNTED", r["reasons"]


def test_beta2_aud_05_the_real_configured_run_stays_accounted():
    """Positive control on the real Beta.2 configured run2 evidence (private, not in the tree): ACCOUNTED with
    --require-verbose; as a qualification run it is REJECTED (no qualification-evidence control passed)."""
    d = Path(os.environ.get("B2FIX_RUN2", r"E:\sx_b2_work\ata\configured\run2"))
    if not (d / "adapter_configured.xml").is_file():
        pytest.skip("the configured run2 evidence is not on this machine")
    t = _tool()
    args = (str(d / "adapter_configured.xml"), str(d / "adapter_configured.txt"), str(d / "collect.txt"),
            str(ROOT / "tools" / "ata_configured" / "skips.csv"))
    r = t.reconcile(*args, require_pass=True, require_verbose=True, mode="source-only")
    assert r["status"] == "ACCOUNTED" and r["testcases"] == 394, r["reasons"]
    r = t.reconcile(*args, require_pass=True, require_verbose=True, mode="qualification")
    assert r["status"] == "REJECTED" and any("qualification run requires" in m for m in r["reasons"])


# ================================================================ BETA2-AUD-07: kit case B2 window problems fail checks

@pytest.mark.qt_no_exception_capture
@pytest.mark.parametrize("problem", ["none", "slot exception", "unexpected dialog"])
def test_beta2_aud_07_window_problems_fail_the_window_checks(tmp_path, monkeypatch, problem):
    """Red on ee01adb: an exception raised in an application slot, or a modal dialog nobody expected (rejected by the
    watch), only went to the log; the window's checks stayed PASS. Corrected: every check of that window is a FAIL that
    names the problem (same check ids, each recorded once); positive control: no problem -> PASS."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMessageBox

    from statexplore.acceptance import Ctx, cases_b2

    monkeypatch.setattr(cases_b2, "_timeout", lambda: 0)     # the watch rejects an unanswered dialog after 5 s
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B2"
    declared = [("T.one", "first check of the window"), ("T.two", "second check of the window")]

    def fn(g, check):
        check("T.one", "first check of the window", 1, 1)
        if problem == "slot exception":
            def boom():
                raise RuntimeError("planted slot error")
            QTimer.singleShot(0, boom)
            g.pump(0.5)
        elif problem == "unexpected dialog":
            QMessageBox(QMessageBox.Question, "Planted", "nobody answers this", QMessageBox.Ok, g.w).exec()
        check("T.two", "second check of the window", 2, 2)
    cases_b2._with_window(ctx, "t", declared, fn)
    rows = {r["check_id"]: r for r in ctx.rows}
    assert sorted(rows) == ["T.one", "T.two"] and len(ctx.rows) == 2
    want = "PASS" if problem == "none" else "FAIL"
    assert {k: r["status"] for k, r in rows.items()} == {"T.one": want, "T.two": want}, ctx.rows
    if problem == "slot exception":
        assert "planted slot error" in rows["T.one"]["actual"]
    if problem == "unexpected dialog":
        assert "dialogs nobody expected" in rows["T.two"]["actual"] and "Planted" in rows["T.two"]["actual"]


# ================================================================ BETA2-AUD-08: AUD-05 export / record strictness

CAP = "amd.validation.estimand.multinomial_coefficients"


@pytest.fixture(scope="module")
def mnv(r_worker, tmp_path_factory):
    """One multinomial search validated once (holdout + bootstrap, B = 3) on synthetic rows (test_b2_val helpers)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_b2_val import _data, _search

    from statexplore.analysis.session import RSession
    from statexplore.discovery import validate as V

    tmp = tmp_path_factory.mktemp("b2fix_val")
    ds, _ = _data(tmp)
    run = _search(ds, tmp, outcome="y", family="multinomial", reference=ds.levels("y")[-1])
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "bootstrap"], pipeline="pipeline", rule="p", B=3,
                             seed=11, holdout_fraction=0.25)
    v = V.ValidationRunner(RSession(r_worker, tmp / "rs"), ds, run, cfg).execute()
    return {"tmp": tmp, "ds": ds, "run": run, "v": v}


@pytest.mark.r
def test_beta2_aud_08_planted_coefficient_files_fail_the_replay(mnv):
    """Red on ee01adb: planted bootstrap_coefficients.csv / bootstrap_estimands.csv in a multinomial export replayed as
    'All checks passed' (reported NOT APPLICABLE). Corrected: a present not-applicable file FAILs its file check;
    the clean export still replays with every check passed (positive control)."""
    from test_b2_val import _export, _replay

    out = _export(mnv["v"], mnv["ds"], mnv["run"], mnv["tmp"] / "exp")
    r, chk = _replay(out, name="clean")
    assert r.returncode == 0 and (chk["status"] == "FAIL").sum() == 0, r.stdout[-2000:]

    def plant(d):
        (d / "bootstrap_coefficients.csv").write_text("b,term,coefficient,estimate\n1,x,2:x,0.5\n", encoding="utf-8")
        (d / "bootstrap_estimands.csv").write_text("term,estimate_median\nx,0.5\n", encoding="utf-8")
    r, chk = _replay(out, plant, name="planted")
    by = dict(zip(chk["check"], chk["status"]))
    assert r.returncode != 0
    assert by["file bootstrap_coefficients.csv"] == "FAIL" and by["file bootstrap_estimands.csv"] == "FAIL", by


@pytest.mark.r
def test_beta2_aud_08_record_schema_is_checked_strictly(mnv, tmp_path):
    """Red on ee01adb: schema 4 was accepted; a beta.2 record relabelled schema 2 with its declaration removed was read
    as an honest historical record; a missing evidence_schema made the export fail with 'undeclared evidence column'.
    Corrected: invalid with the reason; export refuses up front with an actionable message and writes nothing.
    Positive controls: the fresh record, and a real beta.1 record (fixture), keep their readings."""
    import copy

    from statexplore.core.project import Project
    from statexplore.discovery import validate as V

    v0 = mnv["v"]
    assert V.estimand_availability(v0)["status"] == "unavailable"

    def mut(fn):
        v = copy.deepcopy(v0)
        fn(v)
        return V.estimand_availability(v)
    # v1.4.0 (B3-MAN-04) defines record schema 4: the first schema no version wrote is RECORD_SCHEMA + 1
    a = mut(lambda v: v.__setitem__("schema", V.RECORD_SCHEMA + 1))
    assert a["status"] == "invalid" and f"unknown validation record schema {V.RECORD_SCHEMA + 1}" in a["reason"], a
    a = mut(lambda v: (v.pop("coefficient_estimands"), v.__setitem__("schema", 2)))
    assert a["status"] == "invalid" and "fields introduced in schema 3" in a["reason"], a
    a = mut(lambda v: v.pop("evidence_schema"))
    assert a["status"] == "invalid" and "typed-evidence schema" in a["reason"], a
    v = copy.deepcopy(v0)
    v.pop("evidence_schema")
    dest = tmp_path / "exp_noschema"
    dest.mkdir()
    with pytest.raises(V.EvidenceError, match="does not declare the typed-evidence schema") as e:
        V.export(v, str(dest), ds=None)
    assert "nothing was written" in str(e.value) and not any(dest.iterdir())
    fixture = ROOT / "tests" / "fixtures" / "b2_val" / "beta1_multinomial_bootstrap_validation.sxp"
    proj = Project.open(fixture)
    hist = [V.estimand_availability(r) for s in proj.searches for r in s.validation_runs]
    assert hist and all(h["origin"] == "historical" and h["status"] != "invalid" for h in hist), hist


# ================================================================ BETA2-AUD-09: FPC check on the design rows, tolerance

def _fpc_rows(**cols) -> pd.DataFrame:
    rng = np.random.default_rng(9)
    rows = []
    for h in ("A", "B"):
        for p in range(3):
            for i in range(4):
                rows.append(dict(st=h, psu=f"{h}{p}", y=float(rng.normal()), w=float(1 + i % 2), N=10.0, f=0.3))
    d = pd.DataFrame(rows)
    for k, v in cols.items():
        d[k] = v(d)
    return d


def _design(fpc):
    from statexplore.analysis.survey import SurveyDesign

    return SurveyDesign(weight="w", psu="psu", strata="st", fpc=fpc)


def test_beta2_aud_09_fpc_checked_on_the_rows_the_design_uses(tmp_path):
    """Red on ee01adb: an FPC differing only on a row R drops (missing weight) was refused. Corrected: accepted - the
    check sees exactly the design rows. The same difference on a used row stays refused (adverse control)."""
    from statexplore.analysis import survey as S

    def first_row(col, val):
        return lambda d: d[col].where(d.index != 0, val)
    d = _fpc_rows(w=first_row("w", np.nan), N=first_row("N", 99.0))
    S.check_design(_load(tmp_path, d, "dropped.csv", continuous=("y", "w", "N", "f")), _design("N"))
    d = _fpc_rows(N=first_row("N", 99.0))
    with pytest.raises(S.SurveyInputError, match="varies within stratum A") as e:
        S.check_design(_load(tmp_path, d, "used.csv", continuous=("y", "w", "N", "f")), _design("N"))
    assert e.value.capability == "survey.design.fpc_invalid"


def test_beta2_aud_09_fpc_tolerance_is_representation_noise_only(tmp_path):
    """Red on ee01adb: 0.3 and 0.30000000000000004 (0.1 * 3) were refused as different fractions. Corrected: equal
    within FPC_REL_TOL = 1e-12 (documented rationale). Genuinely different FPCs stay refused: population counts
    1,000,000,000 vs 1,000,000,001 (relative 1e-9, the smallest one-unit difference at survey's 10-billion bound is
    1e-10) and fractions 0.3 vs 0.3000001."""
    from statexplore.analysis import survey as S

    assert 0.1 * 3 != 0.3 and abs(0.1 * 3 - 0.3) / 0.3 < 1e-15
    noisy = _fpc_rows(f=lambda d: np.where(d.index % 2 == 0, 0.3, 0.1 * 3))
    S.check_design(_load(tmp_path, noisy, "noise.csv", continuous=("y", "w", "N", "f")), _design("f"))
    assert S.FPC_REL_TOL == 1e-12
    for name, col, vals in (("counts", "N", (1_000_000_000.0, 1_000_000_001.0)), ("fractions", "f", (0.3, 0.3000001))):
        d = _fpc_rows(**{col: lambda d, v=vals: np.where(d.index % 2 == 0, v[0], v[1])})
        with pytest.raises(S.SurveyInputError, match="varies within stratum"):
            S.check_design(_load(tmp_path, d, f"{name}.csv", continuous=("y", "w", "N", "f")), _design(col))


@pytest.mark.r
def test_beta2_aud_09_noise_level_fpc_gives_the_exact_fpc_result(r_session, tmp_path):
    """The accepted noise-level FPC runs in R and gives the same mean / SE as the exactly constant FPC (within 1e-12)."""
    from statexplore.analysis import survey as S

    out = {}
    for name, f in (("exact", lambda d: 0.3), ("noise", lambda d: np.where(d.index % 2 == 0, 0.3, 0.1 * 3))):
        ds = _load(tmp_path, _fpc_rows(f=f), f"{name}.csv", continuous=("y", "w", "N", "f"))
        res, _ = S.run(r_session, ds, _design("f"), "mean", ["y"])
        assert res.status.value in ("ok", "warning"), res.messages
        t = next(t for t in res.tables if t.name == "Weighted means")
        out[name] = dict(zip(t.columns, t.rows[0]))
    for k in ("mean", "se"):
        assert out["noise"][k] == pytest.approx(out["exact"][k], rel=1e-12, abs=0)


# ================================================================ BETA2-AUD-10: deferred recovery-copy clear

@pytest.fixture
def aud10(qtbot, tmp_path, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from b2_iso_util import close_window, make_window
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.project import Project
    from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    w, st = make_window(monkeypatch, tmp_path)
    warnings: list = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: warnings.append(a[1:3])))
    d = tmp_path / "A"
    d.mkdir()
    pd.DataFrame({"g": ["a", "b"] * 10, "y": np.arange(20.0)}).to_csv(d / "a.csv", index=False)
    a = Project(import_file(d / "a.csv"))
    st.set_project(a)
    assert w._save_to(tmp_path / "A.sxp")
    st.add_result(AnalysisResult(kind="t_welch", title="unsaved", engine=EngineInfo("R", "x"), script="",
                                 status=Status.OK, inputs={}, tables=[Table("T", ["a"], [[1]])]), {})
    copy = persistence.autosave(a, a.path, w._session)
    other = Project(import_file(d / "a.csv"))
    other.save(tmp_path / "B.sxp")
    yield w, st, a, copy, warnings
    unexpected = list(w._b2_watchdog.unexpected)
    close_window(w)
    assert not unexpected, f"unexpected prompts: {unexpected}"


def test_beta2_aud_10_open_dialog_cancelled_keeps_the_recovery_copy(aud10, tmp_path):
    """Red on ee01adb and beta.1: Discard deleted A's recovery copy at once; cancelling the Open dialog then left the
    unsaved A open without one. Corrected: kept; positive control: Discard + a chosen file opens B and only then removes
    the copy."""
    from b2_iso_util import Script, accept_save_dialog, box_open, click_box, dialog_open
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    w, st, a, copy, _ = aud10
    s = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard"),
                (dialog_open(QFileDialog), lambda: QApplication_modal().reject(), "cancel the Open dialog")]).start()
    w.open_dialog()
    s.check()
    assert st.project is a and st.dirty and copy.exists(), "the recovery copy was deleted although nothing opened"
    s = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard"),
                (dialog_open(QFileDialog), accept_save_dialog(tmp_path / "B.sxp"), "open B")]).start()
    w.open_dialog()
    s.check()
    assert st.project is not a and st.project.path.name == "B.sxp" and not copy.exists()


def QApplication_modal():
    from PySide6.QtWidgets import QApplication

    return QApplication.activeModalWidget()


def test_beta2_aud_10_recover_dialog_failing_open_keeps_the_recovery_copy(aud10, tmp_path):
    """Red on ee01adb and beta.1: Discard (for A) deleted A's copy before the chosen recovery copy was opened; when that
    copy cannot be opened, A stayed open and unsaved without its own copy. Corrected: A's copy is kept."""
    from b2_iso_util import Script, box_open, click_box
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence

    w, st, a, copy, warnings = aud10
    other = persistence.autosave(a, tmp_path / "elsewhere.sxp", "another-session")
    other.write_bytes(b"not a project")                                    # a damaged recovery copy
    s = Script([(box_open("Recover unsaved work"), click_box(QMessageBox.Yes), "open the damaged copy"),
                (box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard A")]).start()
    try:
        w.recover_dialog()
        s.check()
    finally:
        persistence.clear_autosave(tmp_path / "elsewhere.sxp", "another-session")
    assert warnings and "cannot be opened" in warnings[-1][1]
    assert st.project is a and st.dirty and copy.exists(), "A's recovery copy was deleted although A stayed open"


def test_beta2_aud_10_close_with_discard_still_removes_the_copy(aud10):
    """Positive control (unchanged behaviour): closing the window with Discard removes the discarded work's copy;
    Cancel keeps the window and the copy."""
    from b2_iso_util import Script, box_open, click_box
    from PySide6.QtWidgets import QMessageBox

    w, st, a, copy, _ = aud10
    s = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Cancel), "Cancel")]).start()
    assert w.close() is False
    s.check()
    assert copy.exists() and st.dirty
    s = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard")]).start()
    assert w.close() is True
    s.check()
    assert not copy.exists()


# ================================================================ re-audit BETA2-RA-01..04 (audit2/BETA2_REAUDIT_REPORT.md)

RA01_SEEDS = [7, 100000, 1_000_000_000]


@pytest.mark.r
@pytest.mark.parametrize("seed", RA01_SEEDS)
def test_beta2_ra_01_fisher_mc_rxc_typed_for_every_seed_rendering(r_session, tmp_path, seed):
    """Red on b1898e1 (the AUD-03 fix): R pastes the seed as a double ('1e+05', '1e+09'), the label did not match the
    digits-only pattern and the r x c Monte Carlo result lost its typed record with a false 'contradicts the request'."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.project import Project
    from statexplore.core.typed_result import typed_record

    p = tmp_path / "t.csv"
    _rxc([[3, 1, 2], [1, 4, 0], [2, 0, 5]]).to_csv(p, index=False)
    ds = import_file(p)
    res = run_analysis(r_session, ds, BY_KEY["assoc_table"], {"row": ["r"], "col": ["c"]},
                       {"test": "fisher_mc", "seed": seed})[0]
    t = next(t for t in res.tables if t.name == "Test of independence")
    label = next(r[t.columns.index("test")] for r in t.rows if str(r[t.columns.index("test")]).startswith("Fisher"))
    assert label.endswith({7: "seed 7)", 100000: "seed 1e+05)", 1_000_000_000: "seed 1e+09)"}[seed]), label
    h = next(x for x in typed_record(res)["hypotheses"] if x["key"] == "fisher")
    assert h["method"] == "monte_carlo" and h["seed"] == seed and not h.get("notes"), h
    pr = Project(ds)
    pr.add_result(res)
    assert res.id in pr.typed


@pytest.mark.r
def test_beta2_ra_01_historical_2x2_label_with_scientific_seed_and_exact_rendering(r_session, tmp_path):
    """The historical 2 x 2 label with seed 1e+05 keeps its provenance note; renderings R never produces for an integer
    seed (100000.0, 1e5, 1.0e+05, 01, 1e+10 = out of range) are refused, never matched loosely."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.typed_result import TypedResultError, typed_record

    p = tmp_path / "t.csv"
    _rxc([[2, 1], [0, 3]]).to_csv(p, index=False)
    res = run_analysis(r_session, import_file(p), BY_KEY["assoc_table"], {"row": ["r"], "col": ["c"]},
                       {"test": "fisher_mc", "seed": 100000})[0]
    t = next(t for t in res.tables if t.name == "Test of independence")
    i = t.columns.index("test")

    def relabel(seed_text):
        for r in t.rows:
            if str(r[i]).startswith("Fisher"):
                r[i] = f"Fisher's exact test (Monte Carlo p, 100,000 tables, seed {seed_text})"
    relabel("1e+05")
    h = next(x for x in typed_record(res)["hypotheses"] if x["key"] == "fisher")
    assert h["method"] == "exact" and h["notes"] and "earlier version" in h["notes"][0]
    for bad in ("100000.0", "1e5", "1.0e+05", "01", "1e+10"):
        relabel(bad)
        with pytest.raises(TypedResultError, match="contradicts the request"):
            typed_record(res)


def test_beta2_ra_01_seed_rendering_equals_r(tmp_path):
    """The seed text the adapter accepts is exactly R's paste0() of the double seed, over the whole option range."""
    from statexplore.core import typed_adapters as TA
    from statexplore.rbridge.locate import find_rscript

    if not hasattr(TA, "_r_seed_text"):
        pytest.fail("no R-exact seed rendering in the typed adapter (b1898e1 matches digits only)")
    rng = np.random.default_rng(5)
    seeds = sorted({1, 7, 10, 100, 10000, 99999, 100000, 123456, 1_000_000, 1_200_000, 1_500_000, 15_000_000,
                    100_000_000, 120_000_000, 999_999_999, 1_000_000_000}
                   | {int(10 ** e) * k for e in range(0, 9) for k in (1, 2, 5, 25) if int(10 ** e) * k <= 10 ** 9}
                   | set(int(x) for x in rng.integers(1, 10 ** 9, 200)))
    rscript = find_rscript()
    if rscript is None:
        pytest.skip("R is not installed")
    (tmp_path / "s.txt").write_text("\n".join(map(str, seeds)), encoding="ascii")
    code = "x <- as.numeric(readLines('s.txt')); writeLines(paste0(x), 'r.txt')"
    subprocess.run([str(rscript), "--vanilla", "-e", code], cwd=tmp_path, check=True, capture_output=True, timeout=120)
    r_text = (tmp_path / "r.txt").read_text(encoding="ascii").split()
    assert [TA._r_seed_text(s) for s in seeds] == r_text
    for s, txt in zip(seeds, r_text):
        assert TA._fisher_mc_label(f"Fisher's exact test (Monte Carlo p, 100,000 tables, seed {txt})"), txt


@pytest.mark.r
def test_beta2_ra_02_noise_level_fpc_runs_without_survey_warning(r_session, tmp_path):
    """Red on b1898e1: the accepted noise-level FPC (0.3 / 0.1*3) reached survey unchanged: status WARNING with
    "fpc varies within strata". Corrected: one FPC per stratum in the generated code (status OK, same mean / SE as the
    exact FPC); ordinary designs keep their exact generated code (no such line)."""
    from statexplore.analysis import screening as SC
    from statexplore.analysis import survey as S

    out = {}
    x = lambda d: np.sin(np.arange(len(d)) * 1.7)  # noqa: E731 - a screening predictor
    for name, f in (("exact", lambda d: 0.3), ("noise", lambda d: np.where(d.index % 2 == 0, 0.3, 0.1 * 3))):
        ds = _load(tmp_path, _fpc_rows(f=f, x=x), f"{name}.csv", continuous=("y", "w", "N", "f", "x"))
        res, _ = S.run(r_session, ds, _design("f"), "mean", ["y"])
        assert res.status.value == "ok" and not any("fpc" in m.lower() for m in res.messages), res.messages
        assert ("one FPC per stratum" in S.build(ds, _design("f"), "mean", ["y"])) == (name == "noise")
        t = next(t for t in res.tables if t.name == "Weighted means")
        out[name] = dict(zip(t.columns, t.rows[0]))
        spec = SC.ScreeningSpec("y", ["x"], design="survey", survey=_design("f").to_dict())
        sres, _ = SC.run(r_session, ds, spec)                                   # the Screening route: same producer
        diag = " ".join(str(r) for t in sres.tables for r in t.rows) + " ".join(sres.messages)
        assert "fpc' varies" not in diag, diag
    for k in ("mean", "se"):
        assert out["noise"][k] == pytest.approx(out["exact"][k], rel=1e-12, abs=0)
    ds = _load(tmp_path, _fpc_rows(), "plain.csv", continuous=("y", "w", "N", "f"))
    assert "one FPC per stratum" not in S.build(ds, _design("N"), "mean", ["y"])


def test_beta2_ra_03_recover_success_clears_the_discarded_copy(aud10, tmp_path):
    """Mutation guard (re-audit M1): Discard A, then a GOOD recovery copy of another session opens: A's own copy is
    removed only then. Deleting the clear in recover_dialog fails this test."""
    from b2_iso_util import Script, box_open, click_box
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.project import Project

    w, st, a, copy, warnings = aud10
    good = Project.open(tmp_path / "B.sxp")
    other = persistence.autosave(good, tmp_path / "elsewhere_good.sxp", "another-session")
    s = Script([(box_open("Recover unsaved work"), click_box(QMessageBox.Yes), "open the good copy"),
                (box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard A")]).start()
    try:
        w.recover_dialog()
        s.check()
    finally:
        persistence.clear_autosave(tmp_path / "elsewhere_good.sxp", "another-session")
    assert not warnings, warnings
    assert st.project is not a and st.dirty and other.parent.exists()
    assert not copy.exists(), "A's discarded recovery copy was not cleared after the recovery opened"


def test_beta2_ra_03_open_dialog_failing_open_keeps_the_copy(aud10, tmp_path):
    """Discard A, then the chosen .sxp cannot be opened (damaged): A stays open and unsaved WITH its recovery copy."""
    from b2_iso_util import Script, accept_save_dialog, box_open, click_box, dialog_open
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    w, st, a, copy, warnings = aud10
    bad = tmp_path / "damaged.sxp"
    bad.write_bytes(b"not a project")
    s = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard"),
                (dialog_open(QFileDialog), accept_save_dialog(bad), "open the damaged file")]).start()
    w.open_dialog()
    s.check()
    assert warnings and warnings[-1][0] == "Open project"
    assert st.project is a and st.dirty and copy.exists(), "A's recovery copy was deleted although the open failed"


def test_beta2_ra_04_xver_qualification_requires_two_different_interpreters(tmp_path):
    """Red on b1898e1: one interpreter listed twice satisfied 'two interpreters'. Corrected: distinct resolved paths
    and distinct major.minor versions are required; positive control 3.11 + 3.13."""
    frozen = _manifest_zip(tmp_path / "frozen.zip", "FROZEN_QA_PILOT_UNACCEPTED_HOST")
    exe = tmp_path / "ATA_Controller.exe"
    exe.write_bytes(b"MZ")
    base = {"ATA_CURRENT_ARCHIVE": str(frozen), "ATA_CURRENT_KILLED": str(frozen), "ATA_FIXTURES_ZIP": str(frozen),
            "ATA_FROZEN_CONTROLLER": str(exe), "ATA_CURRENT_QA_SHA256": "a" * 64, "ATA_CURRENT_TREE_SHA256": "b" * 64,
            "ATA_REQUIRE_FROZEN": "1"}
    twice = _xver({**base, "ATA_XVER_PYTHONS": os.pathsep.join([sys.executable, sys.executable])})
    assert twice["qualification_test"] == "failed" and "different" in twice["problems"][1], twice
    alias = Path(sys.base_prefix) / ("python.exe" if sys.platform == "win32" else "bin/python3")
    if alias.is_file() and os.path.realpath(alias) != os.path.realpath(sys.executable):
        # the venv's base interpreter: a different path, the same major.minor
        same = _xver({**base, "ATA_XVER_PYTHONS": os.pathsep.join([sys.executable, str(alias)])})
        assert same["qualification_test"] == "failed" and "major.minor" in same["problems"][1], same
    if not PY313.is_file():
        pytest.skip("the Python 3.13 runtime is not available for the positive control")
    ok = _xver({**base, "ATA_XVER_PYTHONS": os.pathsep.join([sys.executable, str(PY313)])})
    assert ok["problems"] == ["ok", "[]"] and ok["qualification_test"] == "passed", ok


@win_only
def test_beta2_ra_04_runner_refuses_one_interpreter_listed_twice(tmp_path):
    """Red on b1898e1: run_configured_suite.bat accepted ATA_XVER_PYTHONS=<py>;<py> in a qualification run. Corrected:
    exit 65 before anything runs, the reason named in run_mode.txt."""
    tree = _fake_tree(tmp_path)
    frozen = _manifest_zip(tmp_path / "frozen.zip", "FROZEN_QA_PILOT_UNACCEPTED_HOST")
    exe = tmp_path / "ATA_Controller.exe"
    exe.write_bytes(b"MZ")
    inputs = ["ATA_REQUIRE_FROZEN=1", f"ATA_FROZEN_CONTROLLER={exe}", f"ATA_CURRENT_ARCHIVE={frozen}",
              f"ATA_CURRENT_KILLED={frozen}", "ATA_CURRENT_QA_SHA256=" + "a" * 64, "ATA_CURRENT_TREE_SHA256=" + "b" * 64]
    p, out = _run_suite(tmp_path, tree, "twice", inputs + [f"ATA_XVER_PYTHONS={sys.executable};{sys.executable}"])
    assert p.returncode == 65, (p.returncode, p.stdout[-2000:])
    mode = (out / "run_mode.txt").read_text(encoding="utf-8")
    assert "the same path twice" in mode and "major.minor" in mode, mode
    assert not (out / "adapter_configured.xml").exists()
    if PY313.is_file():          # positive control: 3.11 + 3.13 pass the pre-check (the fake tree then runs)
        p, out = _run_suite(tmp_path, tree, "two", inputs + [f"ATA_XVER_PYTHONS={sys.executable};{PY313}"])
        assert "QUALIFICATION:" in (out / "run_mode.txt").read_text(encoding="utf-8"), p.stdout[-2000:]
