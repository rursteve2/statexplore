"""v1.9.0 count models and diagnostic accuracy in the rest of the program: 'Your analysis in R' in a fresh R session, exports, a saved
project and the Analysis Builder page. Studio and report: test_v160_integ2_studio.py, test_v160_ifix_report.py, test_v160_integ2_reports.py."""
from __future__ import annotations

import os
import subprocess

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.teaching_library import examples as X
from statexplore.teaching_library.datasets import to_dataset
from tests import v150_rcode_harness as H


def col(r, table, name):
    t = next(t for t in r.tables if t.name == table)
    return pd.DataFrame(t.rows, columns=t.columns)[name].to_numpy(float)


def both(part):
    return lambda r: np.r_[col(r, "Count part", "B"), col(r, part, "B")]


CASES = {
    "zi": ("ex.N01", {}, {}, {"b": ("c(count_part[, 1], zero_part[, 1])", both("Extra-zero part"))}),
    "hurdle": ("ex.N02", {}, {"dist": "poisson"}, {"b": ("c(count_part[, 1], zero_part[, 1])", both("Any-event part")), "se": ("c(count_part[, 2], zero_part[, 2])", lambda r: np.r_[col(r, "Count part", "se"), col(r, "Any-event part", "se")])}),
    "trunc": ("ex.N03", {}, {}, {"b": ("B", lambda r: np.r_[col(r, "Count part", "B"), col(r, "Dispersion", "log_theta")]), "se": ("se", lambda r: np.r_[col(r, "Count part", "se"), col(r, "Dispersion", "se_log_theta")])}),
    "trunc_plain": ("ex.N03", {"exposure": None}, {"dist": "poisson"}, {"b": ("B", lambda r: col(r, "Count part", "B"))}),
    "table": ("ex.D01", {}, {}, {"se": ("wilson(TP, TP + FN)", lambda r: [col(r, "Accuracy", k)[0] for k in ("estimate", "ci_low", "ci_high")])}),
    "roc": ("ex.D02R", {}, {}, {"d": ("c(d, se_d)", lambda r: [col(r, "Comparison", "difference")[0], col(r, "Comparison", "se")[0]])}),
    "roc_one": ("ex.D02R", {"score2": None}, {"direction": "lower"}, {"a": ("c(auc(b1), se1)", lambda r: [col(r, "Area under the curve", "auc")[0], col(r, "Area under the curve", "se")[0]])}),
}


def result(s, folder, name):
    e, v, o, probes = CASES[name]
    ex = X.EXAMPLES[e]
    ds = to_dataset(ex.dataset, folder)
    vars_ = {k: x for k, x in {**ex.variables, **v}.items() if x}
    r, art = run_analysis(s, ds, BY_KEY[ex.key], vars_, {**ex.options, **o})
    assert r.status.value in ("ok", "warning"), r.messages
    return ds, r, art, probes


@pytest.mark.r
@pytest.mark.parametrize("name", CASES)
def test_your_analysis_in_R_gives_the_same_numbers(name, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check
    from statexplore.rbridge.locate import DEFAULT_R_LIB_V190

    ds, r, _, probes = result(r_session, tmp_path / "ds", name)
    edu = for_result(r)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == []
    folder = edu_data.export(edu, r, ds, tmp_path / "out", include_data=True, name="e")
    run = H.run_fresh(folder, {k: f"unname(as.vector({e}))" for k, (e, _) in probes.items()}, lib=[H.LIB, DEFAULT_R_LIB_V190.as_posix()])
    assert run.returncode == 0, run.stderr[-2000:]
    for k, (_, want) in probes.items():
        assert np.allclose(np.atleast_1d(np.asarray(run.values[k], float)), want(r), rtol=0, atol=1e-10 if name.startswith(("table", "roc")) else 1e-5), k


@pytest.mark.r
@pytest.mark.parametrize("key,dist,zero", [("cnt_zi", "nb2", []), ("cnt_zi", "poisson", []), ("cnt_hurdle", "poisson", []), ("cnt_trunc", "poisson", None), ("cnt_trunc", "nb2", None),
                                           ("cnt_zi", "nb2", ["year"])])
def test_exported_code_with_large_predictors_and_without_zero_predictors(r_session, tmp_path, key, dist, zero):
    from statexplore.core.importers import import_file
    from statexplore.export import edu_data
    from statexplore.export.edu_code import for_result
    from statexplore.rbridge.locate import DEFAULT_R_LIB_V190

    g = np.random.default_rng(9)
    n = 500
    d = pd.DataFrame({"year": g.integers(2015, 2025, n), "cd4": g.normal(900, 300, n).round(), "hours": g.integers(40, 180, n)})
    y = g.poisson(g.gamma(2, np.exp(0.7 + 0.04 * (d.year - 2020) + 0.0005 * (d.cd4 - 900)) * d.hours / 200))
    d["y"] = y if key == "cnt_trunc" else np.where(g.random(n) < 0.3, 0, y)
    (d[d.y > 0] if key == "cnt_trunc" else d).to_csv(tmp_path / "d.csv", index=False)
    ds = import_file(tmp_path / "d.csv")
    for v in ds.names():
        ds.set_variable_field(v, "measure", "continuous")
    v = {"dependent": ["y"], "predictors": ["year", "cd4"], "exposure": ["hours"]} | ({"zero_predictors": zero} if zero else {})
    r = run_analysis(r_session, ds, BY_KEY[key], v, {"dist": dist, "unit": 100.0, **({"reason": "only positive counts recorded"} if key == "cnt_trunc" else {})})[0]
    assert r.status.value in ("ok", "warning"), r.messages
    e = "cbind(B, se)[1:3, ]" if key == "cnt_trunc" else "count_part[, 1:2]"
    run = H.run_fresh(edu_data.export(for_result(r), r, ds, tmp_path / "o", include_data=True, name="e"), {"v": f"as.vector({e})"}, lib=[H.LIB, DEFAULT_R_LIB_V190.as_posix()])
    assert run.returncode == 0, run.stderr[-1500:]
    want = np.r_[col(r, "Count part", "B"), col(r, "Count part", "se")]
    assert np.allclose(run.values["v"], want, rtol=2e-4, atol=1e-6)


@pytest.mark.r
def test_export_reopen_and_reproduce(r_session, tmp_path, qtbot):
    from statexplore.core.project import Project
    from statexplore.export import exporters
    from statexplore.rbridge.locate import find_rscript, r_libs_env, r_library

    for i, name in enumerate(("zi", "trunc", "table", "roc")):
        ds, r, art, _ = result(r_session, tmp_path / f"ds{i}", name)
        proj = Project(ds)
        proj.add_result(r, art)
        assert r.id in proj.typed
        files = exporters.export(proj, [r.id], tmp_path / f"out{i}", {"R", "xlsx", "docx", "pdf"}, include_data=True)
        script = next(p for p in files if p.suffix == ".R" and p.parent.name.endswith(r.id))
        env = {**os.environ, "R_LIBS": os.pathsep.join([str(r_library()), r_libs_env()])}
        out = subprocess.run([str(find_rscript()), "--vanilla", script.name], cwd=script.parent, capture_output=True, text=True, timeout=100, env=env)
        assert out.returncode == 0, out.stderr[-1500:]
        proj.save(tmp_path / f"p{i}.sxproj")
        again = Project.open(tmp_path / f"p{i}.sxproj")
        rec, how = again.typed_record(again.results[0])
        assert rec is not None and how == "stored" and [t.rows for t in again.results[0].tables] == [t.rows for t in r.tables]


@pytest.mark.r
def test_analysis_builder_page(qtbot, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    qtbot.addWidget(w)
    try:
        w.state.set_project(Project(to_dataset("ds.agitation_screening", tmp_path)))
        ab = w.pages["Analysis Builder"]
        assert ab.select_analysis("dx_roc")
        for slot, name in (("reference", "rating"), ("score", "short_score"), ("score2", "long_score"), ("id", "person")):
            c = ab.slot_widgets[slot].combo
            assert c.findData(name) >= 0, (slot, name)
            c.setCurrentIndex(c.findData(name))
        for k, v in (("case", "Agitated"), ("noncase", "Not agitated")):
            c = ab.option_widgets[k]
            c.setCurrentIndex(c.findData(v))
        ab._run()
        qtbot.waitUntil(lambda: ab.current is not None, timeout=60000)
        r = ab.current[0]
        assert r.kind == "dx_roc" and col(r, "Area under the curve", "auc")[0] == pytest.approx(0.7326612903225805, abs=1e-12)
        text = ab.output.toPlainText()
        assert "Area under the curve" in text and not w.state.project.typed_unavailable(r)
    finally:
        w.state.dirty = False
        w.close()
