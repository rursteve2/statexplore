"""v1.9.0 time to an event in the rest of the program: 'Your analysis in R' run in a fresh R session, the Visualization
Studio, the report, the exports and a saved project."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.teaching_library.datasets import to_dataset
from statexplore.teaching_library.examples_surv import CODES, DS
from tests import v150_rcode_harness as H

BASE = {"time": ["day"], "status": ["ending"], "id": ["id"]}


def col(r, table, name):
    t = next(t for t in r.tables if t.name == table)
    return pd.DataFrame(t.rows, columns=t.columns)[name].to_numpy(float)


CASES = {
    "km": ("surv_km", {"group": ["admission"]}, {"net_confirmed": True}, {
        "curve": ("fit$surv", lambda r: col(r, "Survival curve", "estimate")),
        "low": ("ifelse(is.na(fit$lower), -1, fit$lower)", lambda r: np.nan_to_num(col(r, "Survival curve", "ci_low"), nan=-1)),
        "median": ("quantile(fit, 0.5)$quantile", lambda r: col(r, "Survival summary", "median")),
        "logrank": ("logrank$chisq", lambda r: col(r, "Log-rank test", "chi2"))}),
    "km_one": ("surv_km", {}, {"net_confirmed": True, "conf": 0.9}, {"curve": ("fit$surv", lambda r: col(r, "Survival curve", "estimate"))}),
    "cif": ("surv_cif", {"group": ["admission"]}, {}, {
        "est": ("fit$pstate[last, event]", lambda r: col(r, "Cumulative incidence summary", "cumulative_incidence")[[0, 2]]),
        "low": ("fit$lower[last, event]", lambda r: col(r, "Cumulative incidence summary", "ci_low")[[0, 2]]),
        "se": ("fit$std.err[last, event]", lambda r: col(r, "Cumulative incidence summary", "se")[[0, 2]])}),
    "cox": ("surv_cox", {"predictors": ["admission", "age", "unit"]}, {}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "se": ("sqrt(diag(vcov(fit)))", lambda r: col(r, "Coefficients", "se")),
        "ph": ("ph$table[, 1]", lambda r: col(r, "Proportional hazards", "chi2"))}),
    "cox_strata": ("surv_cox", {"predictors": ["admission", "age"], "strata": ["unit"]}, {"ties": "breslow", "interactions": "two_way"}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "se": ("sqrt(diag(vcov(fit)))", lambda r: col(r, "Coefficients", "se"))}),
    "fg": ("surv_fg", {"predictors": ["admission", "age"], "censor_group": ["admission"]}, {}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "se": ("sqrt(diag(vcov(fit)))", lambda r: col(r, "Coefficients", "robust_se"))}),
    "aft": ("surv_aft", {"predictors": ["admission", "age"]}, {"net_confirmed": True, "dist": "lognormal"}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "tr": ("exp(confint.default(fit))[-1, 1]", lambda r: col(r, "Coefficients", "tr_ci_low")[1:])}),
}
STOPS = "ds.falls_start_stop"
SS = {"time": ["stop"], "status": ["ending"], "entry": ["start"]}
LATE = {
    "ss": ("surv_cox_ss", {"predictors": ["programme", "age"], "strata": ["site"], "id": ["id"]}, {"known_confirmed": True}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "ph": ("ph$table[, 1]", lambda r: col(r, "Proportional hazards", "chi2"))}),
    "km_late": ("surv_km", {"group": ["site"]}, {}, {
        "curve": ("fit$surv", lambda r: col(r, "Survival curve", "estimate")), "logrank": ("logrank$chisq", lambda r: col(r, "Log-rank test", "chi2"))}),
}


@pytest.fixture(scope="module")
def ds(tmp_path_factory):
    return to_dataset(DS, tmp_path_factory.mktemp("surv"))


def result(r_session, ds, name):
    if name in LATE:
        key, v, o, _ = LATE[name]
        r = run_analysis(r_session, ds, BY_KEY[key], {**SS, **v}, {"event": "Fall", "censored": "No fall", **o})[0]
    else:
        key, v, o, _ = CASES[name]
        r = run_analysis(r_session, ds, BY_KEY[key], {**BASE, **v}, {**CODES, **o})[0]
    assert r.status.value in ("ok", "warning"), r.messages
    return r


@pytest.mark.r
@pytest.mark.parametrize("name", [*CASES, *LATE])
def test_your_analysis_in_R_gives_the_same_numbers(name, r_session, ds, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    if name in LATE:
        ds = to_dataset(STOPS, tmp_path / "ds")
    r, probes = result(r_session, ds, name), (LATE if name in LATE else CASES)[name][3]
    edu = for_result(r)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == []
    run = H.run_fresh(edu_data.export(edu, r, ds, tmp_path / "out", include_data=True, name="e"),
                      {k: f"unname(as.vector({e}))" for k, (e, _) in probes.items()})
    assert run.returncode == 0, run.stderr[-2000:]
    for k, (_, want) in probes.items():
        assert np.allclose(np.atleast_1d(np.asarray(run.values[k], float)), want(r), rtol=0, atol=1e-10), k


def test_step_curves_are_declared_and_checked():
    from statexplore.viz import payload as P

    def problems(x, y, steps=True):
        ly = P.Layer("c", "line", "model", "curve", {"x": x, "xd": x, "y": y, "series": ["a"] * len(x)}, steps=steps)
        p = P.Payload("t", "fitted", "t", {}, {}, [ly], series_order=["a"])
        return P.check(p)

    assert problems([0.0, 1.0, 1.0, 2.0], [1.0, 1.0, 0.5, 0.5]) == []
    assert problems([0.0, 1.0, 1.0, 2.0], [1.0, 1.0, 0.5, 0.5], steps=False)     # only for a declared step curve
    assert problems([0.0, 1.0, 1.0, 1.0], [1.0, 0.9, 0.8, 0.7])                  # three heights at one time
    assert problems([0.0, 1.0, 1.0], [1.0, 0.5, 0.5])                            # the same element twice
    assert problems([0.0, 2.0, 1.0], [1.0, 0.9, 0.8])                            # time goes back


def test_a_drawing_with_an_event_at_time_zero_is_valid():
    from statexplore.viz import payload as P
    from statexplore.viz.survival_viz import _steps

    rows = [{"group": "A", "time": t, "estimate": y, "ci_low": lo, "ci_high": hi, "censored": c} for t, y, lo, hi, c in
            [(0, 0.9, 0.6, 0.98, 0), (1, 0.9, 0.6, 0.98, 1), (3, 0.5, 0.2, 0.8, 0), (4, 0.0, None, None, 0)]]
    p = P.Payload("t", "fitted", "t", {}, {}, [])
    _steps(p, rows, 1.0)
    assert P.check(p) == []
    curve = next(x for x in p.layers if x.id == "curve").rows
    assert list(zip(curve["x"], curve["y"])) == [(0, 1), (0, .9), (1, .9), (3, .9), (3, .5), (4, .5), (4, 0)]


@pytest.mark.r
def test_export_reopen_and_reproduce(r_session, ds, tmp_path, qtbot):
    """Every format is written; the exported script reproduces the numbers in a fresh R; a reopened project keeps the results."""
    import os
    import subprocess

    from openpyxl import load_workbook

    from statexplore.core.project import Project
    from statexplore.export import exporters
    from statexplore.rbridge.locate import find_rscript, r_library

    proj = Project(ds)
    for name in ("km", "cif", "cox"):
        key, v, o, _ = CASES[name]
        proj.add_result(*run_analysis(r_session, ds, BY_KEY[key], {**BASE, **v}, {**CODES, **o}))
    assert set(proj.typed) == {r.id for r in proj.results}
    files = exporters.export(proj, [r.id for r in proj.results], tmp_path / "out",
                             {"R", "py", "xlsx", "docx", "pdf"}, include_data=True)
    assert {p.suffix for p in files} >= {".R", ".py", ".xlsx", ".docx", ".pdf"}
    wb = load_workbook(next(p for p in files if p.suffix == ".xlsx"))
    cells = [c for ws in wb for row in ws.iter_rows(values_only=True) for c in row if isinstance(c, float)]
    hr = col(proj.results[2], "Coefficients", "hazard_ratio")[0]
    assert any(abs(c - hr) < 1e-12 for c in cells)
    scripts = [p for p in files if p.suffix == ".R" and p.parent.name.endswith(tuple(r.id for r in proj.results))]
    assert len(scripts) == 3
    for s in scripts:                                             # each bundle checks its own numbers and stops on a difference
        out = subprocess.run([str(find_rscript()), "--vanilla", s.name], cwd=s.parent, capture_output=True, text=True, timeout=100,
                             env={**os.environ, "R_LIBS": str(r_library())})
        assert out.returncode == 0, out.stderr[-1500:]
    proj.save(tmp_path / "p.sxproj")
    again = Project.open(tmp_path / "p.sxproj")
    for a, b in zip(proj.results, again.results):
        assert a.id == b.id and a.kind == b.kind and [t.rows for t in a.tables] == [t.rows for t in b.tables]
        rec, how = again.typed_record(b)
        assert rec is not None and how == "stored"


@pytest.mark.r
def test_export_without_consent_contains_no_data_file(r_session, ds, tmp_path):
    from statexplore.core.project import Project
    from statexplore.export import exporters

    proj = Project(ds)
    key, v, o, _ = CASES["cox"]
    proj.add_result(*run_analysis(r_session, ds, BY_KEY[key], {**BASE, **v}, {**CODES, **o}))
    files = exporters.export(proj, [proj.results[0].id], tmp_path / "out", {"R", "xlsx", "docx"})
    assert not [p for p in files if p.name.endswith("_data.csv")]


@pytest.mark.r
def test_analysis_builder_page_runs_the_analysis(qtbot, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    qtbot.addWidget(w)
    try:
        w.state.set_project(Project(to_dataset(DS, tmp_path)))
        ab = w.pages["Analysis Builder"]
        assert ab.select_analysis("surv_cif")
        for slot, name in (("time", "day"), ("status", "ending"), ("group", "admission"), ("id", "id")):
            c = ab.slot_widgets[slot].combo
            assert c.findData(name) >= 0, (slot, name)
            c.setCurrentIndex(c.findData(name))
        for k, v in CODES.items():
            c = ab.option_widgets[k]
            assert c.findData(v) >= 0, (k, [c.itemText(i) for i in range(c.count())])
            c.setCurrentIndex(c.findData(v))
        ab._run()
        qtbot.waitUntil(lambda: ab.current is not None, timeout=60000)
        r = ab.current[0]
        assert r.kind == "surv_cif" and r.status.value in ("ok", "warning"), r.messages
        assert col(r, "Cumulative incidence summary", "cumulative_incidence")[2] == pytest.approx(0.6825305271966144, abs=1e-10)
        assert "Cumulative incidence summary" in ab.output.toPlainText() and not w.state.project.typed_unavailable(r)
    finally:
        w.state.dirty = False
        w.close()


@pytest.mark.r
def test_exported_code_treats_rounding_noise_like_the_analysis(r_session, tmp_path):
    from statexplore.core.importers import import_file
    from statexplore.core.variables import Measure
    from statexplore.export import edu_data
    from statexplore.export.edu_code import for_result

    g = np.random.default_rng(6)
    k = g.integers(1, 30, 120)
    pd.DataFrame({"day": [0.1 * i if j % 2 else i / 10 for j, i in enumerate(k)], "entry": 0, "status": g.integers(0, 3, 120), "x": g.normal(size=120).round(2),
                  "g": g.integers(0, 2, 120)}).to_csv(tmp_path / "d.csv", index=False)
    ds = import_file(tmp_path / "d.csv")
    for v in ds.names():
        ds.var(v).measure = Measure.NOMINAL if v in ("status", "g") else Measure.CONTINUOUS
    c = {"event": 1.0, "censored": 0.0, "competing": 2.0}
    for key, v, o, e, want in (("surv_fg", {"predictors": ["x"]}, {}, "coef(fit)", lambda r: col(r, "Coefficients", "B")),
                               ("surv_km", {"group": ["g"], "entry": ["entry"]}, {"net_confirmed": True}, "logrank$chisq", lambda r: col(r, "Log-rank test", "chi2"))):
        r = run_analysis(r_session, ds, BY_KEY[key], {"time": ["day"], "status": ["status"], **v}, {**c, **o})[0]
        run = H.run_fresh(edu_data.export(for_result(r), r, ds, tmp_path / key, include_data=True, name="e"), {"v": e})
        assert run.returncode == 0 and np.allclose(run.values["v"], want(r), rtol=0, atol=1e-10), key
