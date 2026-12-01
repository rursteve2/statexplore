"""W1.08 B-06: the five R code views (exact, educational, visualization, sensitivity, research design).

A view either shows real code or says why it does not apply (no code, Copy / Save disabled with the reason). Oracles:
R's own parser (no view calls an installer or a downloader), a fresh Rscript (the research-design curve recomputed by
R's pt() against the page's SciPy numbers; a seeded bootstrap bundle replays to the recorded interval exactly).
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402
from statexplore.export.code_views import VIEW_ORDER, View, design_views, result_views, sensitivity_view  # noqa: E402


def _res(kind="t_welch", script="sx_x <- c(1, 2)\nstats::t.test(sx_x)\n", **kw):
    return AnalysisResult(kind=kind, title=kw.pop("title", kind), engine=EngineInfo("R", "R 4.x"), script=script,
                          inputs={}, status=Status.OK, tables=[Table("T", ["a"], [[1.0]])], **kw)


def _rscript_env():
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    return dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")


def _fresh_r(code: str, cwd: Path, name: str = "probe.R") -> subprocess.CompletedProcess:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    (cwd / name).write_text(code, encoding="utf-8")
    return subprocess.run([str(rs), "--vanilla", name], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=600, env=_rscript_env())


def test_every_result_has_the_five_views_or_their_reasons():
    v = result_views(_res())
    assert tuple(v) == VIEW_ORDER
    assert v["complete"].available and v["complete"].text == _res().script
    assert v["educational"].available
    for k in ("visualization", "sensitivity", "design"):
        assert not v[k].available and v[k].reason and not v[k].text           # never fabricated code


def test_code_dialog_lists_five_views_and_refuses_unavailable_ones(qtbot, tmp_path):
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.pages.eda import CodeDialog

    dlg = CodeDialog(_res(), None)
    qtbot.addWidget(dlg)
    assert [dlg.mode.itemData(i) for i in range(dlg.mode.count())] == list(VIEW_ORDER)
    assert dlg.copy_btn.isEnabled() and dlg.export_btn.isEnabled() and dlg.view_note.text() == ""
    QApplication.clipboard().setText("before")
    dlg.mode.setCurrentIndex(dlg.mode.findData("sensitivity"))
    assert dlg.text.toPlainText() == "" and dlg.view_note.text().startswith("Not available: no alternative fits")
    assert not dlg.copy_btn.isEnabled() and dlg.copy_btn.toolTip().startswith("Unavailable:")
    dlg._copy()
    dlg._save_r(str(tmp_path / "s.R"))
    assert QApplication.clipboard().text() == "before" and not (tmp_path / "s.R").exists()
    dlg.mode.setCurrentIndex(dlg.mode.findData("complete"))
    assert dlg.copy_btn.isEnabled() and dlg.text.toPlainText() == _res().script
    dlg.find_bar.open()
    dlg.find_bar.edit.setText("t.test")
    assert dlg.find_bar.find(from_start=True) and dlg.text.textCursor().selectedText() == "t.test"
    dlg._save_r(str(tmp_path / "c.R"))
    assert (tmp_path / "c.R").read_text(encoding="utf-8") == _res().script


def test_sensitivity_view_is_the_recorded_alternative_fits_in_roster_order():
    from statexplore.core.dataset import Dataset  # noqa: F401 - Project needs only a dataset object here
    from types import SimpleNamespace

    src = _res(title="Welch")
    f1 = _res(kind="t_independent", script="# fit one\n")
    f2 = _res(kind="mann_whitney", script="# fit two\n")
    cmp = _res(kind="approach_comparison", script="")
    cmp.values["comparison"] = {"source_result": src.id, "roster": [
        {"result_id": f1.id, "label": "Student t", "sample": "common"},
        {"result_id": f2.id, "label": "Mann-Whitney", "sample": "common"}]}
    project = SimpleNamespace(results=[src, f1, f2, cmp])
    view = sensitivity_view(src, project)
    assert view.available and view.text.index("# fit one") < view.text.index("# fit two")
    assert "Student t" in view.text and "best" not in view.text.replace("'best'", "")
    project.results = [src, f2, cmp]
    assert "not available in this project" in sensitivity_view(src, project).text
    project.results = [src, cmp]
    assert not sensitivity_view(src, project).available
    lik = _res(kind="likert_sensitivity", script="# all treatments\n")
    assert sensitivity_view(lik).available and "# all treatments" in sensitivity_view(lik).text


def test_research_design_dialog_opens_the_design_view(qtbot, monkeypatch):
    from statexplore.gui.pages.eda import CodeDialog
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    monkeypatch.setattr(CodeDialog, "exec", lambda self: 0)
    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    page.calc.click()
    assert page.last is not None
    page._show_code()
    dlg = page.code_dialog
    assert dlg.mode.currentData() == "design" and dlg.text.toPlainText() == page.last["r_code"]
    dlg.mode.setCurrentIndex(dlg.mode.findData("complete"))
    assert not dlg.copy_btn.isEnabled() and "fits no data" in dlg.view_note.text()
    dlg.mode.setCurrentIndex(dlg.mode.findData("visualization"))
    assert dlg.copy_btn.isEnabled() and "power_at(n)" in dlg.text.toPlainText()


def test_design_curve_view_recomputed_by_r_matches_the_page(tmp_path):
    from statexplore.design.power import DesignSpec, report

    rep = report(DesignSpec("two_t", 0.5, ratio=1.0, attrition=0.15))
    views = design_views(rep)
    run = _fresh_r(views["visualization"].text, tmp_path)
    assert run.returncode == 0, run.stderr[-2000:]
    printed = {}
    for line in run.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            printed[int(parts[1])] = float(parts[2])
    assert {n for n, _ in rep["curve"]} <= set(printed)
    for n, p in rep["curve"]:                       # R pt() (independent engine) vs the page's SciPy values
        assert printed[n] == pytest.approx(p, abs=1e-6)
    assert "minimal n: 64" in run.stdout and "recruit: 152" in run.stdout     # PF007 two_t, 15 % attrition


@pytest.fixture
def lm_result(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(8)
    df = pd.DataFrame({"y": rng.normal(0, 1, 40), "x": rng.normal(0, 1, 40)})
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    res, art = run_analysis(r_session, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["x"]}, {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res, ds


def test_no_view_calls_an_installer_or_downloader(lm_result, tmp_path):
    """R's parser lists every function CALL of every available view: none installs or downloads."""
    from statexplore.design.power import DesignSpec, report

    res, ds = lm_result
    texts = [v.text for v in result_views(res, ds).values() if v.available]
    texts += [v.text for v in design_views(report(DesignSpec("anova", 0.25, k=3))).values() if v.available]
    assert len(texts) >= 4
    for i, t in enumerate(texts):
        (tmp_path / f"v{i}.R").write_text(t, encoding="utf-8")
    code = ("bad <- c('install.packages', 'download.file', 'install_github', 'install_version', 'url', "
            "'download.packages', 'update.packages')\n"
            f"for (f in sprintf('v%d.R', 0:{len(texts) - 1})) {{\n"
            "  pd <- utils::getParseData(parse(f, keep.source = TRUE))\n"
            "  calls <- unique(pd$text[pd$token == 'SYMBOL_FUNCTION_CALL'])\n"
            "  cat(f, ':', paste(intersect(calls, bad), collapse = ','), '\\n') }\n")
    run = _fresh_r(code, tmp_path)
    assert run.returncode == 0, run.stderr[-2000:]
    lines = [ln for ln in run.stdout.splitlines() if ln.startswith("v")]
    assert len(lines) == len(texts) and all(ln.rstrip().endswith(":") for ln in lines), lines


def test_seeded_bootstrap_exact_script_replays_the_recorded_interval(r_session, tmp_path):
    """Exact replay includes the seed: the exported exact script of a seeded bootstrap reproduces the recorded
    interval bit for bit in a fresh Rscript."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    rng = np.random.default_rng(31)
    df = pd.DataFrame({"y": rng.gamma(2.0, 3.0, 35).round(4)})
    p = tmp_path / "b.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    res, _ = run_analysis(r_session, ds, BY_KEY["boot_mean"], {"dependent": ["y"]},
                          {"boot_draws": 1000, "seed": 7, "conf": 0.9})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    import re

    assert re.search(r"set\.seed\(7L?\b", res.script), "the seed is part of the exact script"
    pr = Project(ds)
    pr.add_result(res)
    out = export(pr, [res.id], tmp_path / "ex", {"R"}, include_history=False, include_data=True)
    script = next(q for q in out if q.suffix == ".R" and "not_runnable" not in q.name)
    run = _fresh_r(script.read_text(encoding="utf-8"), script.parent, script.name)
    assert run.returncode == 0, run.stderr[-2000:]
    got = json.loads((script.parent / f"result_{res.id}.json").read_text(encoding="utf-8"))
    rec = {t.name: t for t in res.tables}
    compared = []
    for t in got["tables"]:
        if t["name"] in rec and rec[t["name"]].rows:
            cols = rec[t["name"]].columns
            for j, c in enumerate(cols):
                vals = [r[j] for r in rec[t["name"]].rows]
                if all(isinstance(v, float) for v in vals) and c in t["data"]:
                    assert t["data"][c] == vals, (t["name"], c)          # bit for bit
                    compared.append(c)
    assert {"ci_low", "ci_high"} <= set(compared), compared
