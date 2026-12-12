"""ALPHA3-AUD14 corrections (docs/w1/W1_08_09_REPORT.md, "AUD14 corrections"). Each test failed on ddf099b and passes
now; together they kill the auditor's surviving mutants Z01, Z02, Z03, Z05, Z08, Z18, Z23 and Z27.

Oracles: tables whose scale is known by construction, the fit's own R fingerprints re-derived independently in
Python, real R fits with edited data, raw CSV text.
"""
from __future__ import annotations

import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.analysis import reporting as rp  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _res(tables, kind="x", **kw):
    return AnalysisResult(kind=kind, title=kw.pop("title", "x"), engine=EngineInfo("R", "x"), script="",
                          inputs=kw.pop("inputs", {}), tables=tables, status=Status.OK, **kw)


def _interp(r):
    return rp.render(r).sections["Interpretation"]


def _load(tmp_path, df, name="d.csv", cont=()):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in cont:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _long(seed=1, n=40, T=4, binary=False):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    t = np.tile(np.arange(T), n).astype(float)
    g = np.repeat(rng.choice(["ctl", "trt"], n), T)
    x = rng.normal(5, 2, n * T).round(3)
    eta = 0.2 + 0.3 * t + 0.6 * (g == "trt") + 0.1 * x + np.repeat(rng.normal(0, 1, n), T)
    y = ((rng.uniform(size=n * T) < 1 / (1 + np.exp(-(eta - 1.5)))).astype(float) if binary
         else (eta + rng.normal(0, 1, n * T)).round(4))
    return pd.DataFrame({"id": ids, "t": t, "g": g, "x": x, "y": y})


# ---- AUD14-01 (P2): participant grouping is part of the identity ----------------------------------------------------------------
def test_aud14_01_regrouped_participants_are_not_the_same_model(r_session, tmp_path):
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis import mixed

    df = _long()
    ds = _load(tmp_path, df, cont=("t", "y", "x"))
    spec = mixed.MixedSpec("y", "id", "t", predictors=["g"], interactions="none")
    src, _ = mixed.run(r_session, ds, spec)
    df2 = df.copy()
    df2.loc[df2.id == 2, "id"] = 1                       # same rows, outcome and fixed design; other clusters
    ds2 = _load(tmp_path, df2, "regroup.csv", cont=("t", "y", "x"))
    cmp = cm.run(r_session, ds2, src, cm.spec_of(src))[-1][0]
    assert any("participant grouping" in m for m in cmp.messages), cmp.messages
    roster = pd.DataFrame(cmp.tables[0].rows, columns=cmp.tables[0].columns)
    assert "refitted on the current data / coding" in roster.approach.iloc[1]
    ov = pd.DataFrame(cmp.tables[1].rows, columns=cmp.tables[1].columns)
    assert ov.same_rows_as_fits.iloc[0] in (False, 0)


# ---- AUD14-02 (P2): the plot verifier ------------------------------------------------------------------------------------------
def _mixed(r_session, tmp_path, binary=False, categorical=False, name="m.csv", kind="mixed"):
    from statexplore.analysis import mixed

    ds = _load(tmp_path, _long(seed=5, binary=binary), name, cont=("t", "x") if binary else ("t", "y", "x"))
    spec = mixed.MixedSpec("y", "id", "t", predictors=["g", "x"], interactions="none",
                           time_type="categorical" if categorical else "continuous",
                           family="binomial" if binary else "gaussian", event=1.0 if binary else None)
    if kind == "gee":
        spec = mixed.normalize_gee(mixed.MixedSpec(**{**spec.to_dict(), "estimator": "gee"}))
    res, _ = mixed.run(r_session, ds, spec)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert std.verify(res) == [], std.verify(res)
    return res


def test_aud14_02a_categorical_time_x_positions(r_session, tmp_path):
    res = _mixed(r_session, tmp_path, categorical=True)
    _bad, done = std.verify_report(res)
    assert any("x positions" in d for d in done)
    bad = copy.deepcopy(res)
    bad.values["plot_data"]["traj"]["x"][1] += 0.5
    assert std.verify(bad)
    bad = copy.deepcopy(res)
    bad.values["plot_data"]["traj"]["x"] = [v + 1 for v in bad.values["plot_data"]["traj"]["x"]]
    assert std.verify(bad)


@pytest.mark.parametrize("kind", ["glmer", "gee"])
def test_aud14_02b_binary_bands_checked_or_declared(r_session, tmp_path, kind):
    res = _mixed(r_session, tmp_path, binary=True, name=f"{kind}.csv", kind="gee" if kind == "gee" else "mixed")
    _bad, done = std.verify_report(res)
    assert any("interval band from the stored coefficient covariance" in d for d in done)    # AUD17-03: checked
    assert not any(d.startswith("NOT checked: the interval band") for d in done)
    assert not any("fitted values of the observed-vs-fitted" in d for d in done)   # that panel is not drawn
    bad = copy.deepcopy(res)
    tr = bad.values["plot_data"]["traj"]
    tr["lo"][0] = tr["fit"][0] + 0.05                                               # band no longer contains the fit
    assert std.verify(bad)


def test_aud14_02c_grey_trajectories_participants_and_rows(r_session, tmp_path):
    res = _mixed(r_session, tmp_path, name="c.csv")
    _bad, done = std.verify_report(res)
    assert any("grey observed trajectories' rows and participants" in d for d in done)
    assert any(d.startswith("NOT checked: the time values of the grey") for d in done)
    ids = res.values["plot_data"]["id"]
    bad = copy.deepcopy(res)
    other = next(i for i in ids if i != ids[0])
    bad.values["plot_data"]["id"][0] = other
    assert any("participants" in b for b in std.verify(bad))
    bad = copy.deepcopy(res)
    bad.values["plot_data"]["rownames"][0], bad.values["plot_data"]["rownames"][1] = \
        bad.values["plot_data"]["rownames"][1], bad.values["plot_data"]["rownames"][0] + "0"
    assert std.verify(bad)


def test_aud14_02d_held_values_and_factor_order(r_session, tmp_path):
    res = _mixed(r_session, tmp_path, name="d.csv")
    _bad, done = std.verify_report(res)
    assert any("held-at values" in d for d in done)
    bad = copy.deepcopy(res)
    pd_ = bad.values["plot_data"]
    pd_["held"][pd_["held_names"].index("x")] = "9.9"
    assert any("held-at value" in b for b in std.verify(bad))
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    rng = np.random.default_rng(2)
    df = pd.DataFrame({"y": rng.normal(0, 1, 48).round(3), "A": np.repeat(["a1", "a2"], 24),
                       "B": np.tile(np.repeat(["b1", "b2"], 12), 2)})
    ds = _load(tmp_path, df, "f.csv", cont=("y",))
    fa, _ = run_analysis(r_session, ds, BY_KEY["anova_factorial"], {"dependent": ["y"], "factors": ["A", "B"]}, {})
    assert std.verify(fa) == [] and fa.values["plot_data"]["factor_names"] == ["A", "B"]
    bad = copy.deepcopy(fa)
    bad.values["plot_data"]["factor_names"].reverse()
    assert any("factor order" in b for b in std.verify(bad))


# ---- AUD14-03 (P3) + Z18 / Z27: spreadsheet neutralisation ----------------------------------------------------------------------
def test_aud14_03_numbers_and_numeric_labels_untouched_headers_neutralised(qtbot):
    from statexplore.analysis.interpret import tables_tsv
    from statexplore.export.safe_text import neutralize
    from statexplore.gui.widgets.result_actions import ResultTablesDialog, table_csv

    assert [neutralize(v) for v in ("-1", "+2", "-1.5e3", "=1+1", "@SUM(A1)", "-x", "+cmd", "a")] == \
        ["-1", "+2", "-1.5e3", "'=1+1", "'@SUM(A1)", "'-x", "'+cmd", "a"]
    assert neutralize(-2.5) == -2.5 and neutralize(-1) == -1                          # Z18: numbers never
    t = Table("Contingency", ["row", "=1+1", "-1", "@x"], [["=a", -2.5, 3, "+2"]])
    csv = table_csv(t)
    assert csv.splitlines() == ["row,'=1+1,-1,'@x", "'=a,-2.5,3,+2"]
    tsv = tables_tsv(_res([t]))
    assert "row\t'=1+1\t-1\t'@x" in tsv and "'=a\t-2.5\t3\t+2" in tsv
    dlg = ResultTablesDialog(_res([t]))
    qtbot.addWidget(dlg)
    assert dlg.selected_text().splitlines()[0] == "row\t'=1+1\t-1\t'@x"


def test_aud14_03_plots_csv_labels_neutralised(qtbot):
    from statexplore.gui.widgets.plot_view import PlotsDialog

    r = _res([], kind="anova_welch", n_used=4)
    r.values["plot_data"] = {"schema": std.SCHEMA, "status": "ok", "kind": "cells", "analysis": "anova_welch", "n": 4,
                             "conf": 0.95, "factors": ["v002"], "factor_names": ["g"], "levels": [["=1+1", "-1"]],
                             "mean": [1.0, 2.0], "lo": [0.5, 1.5], "hi": [1.5, 2.5], "df": [1.0, 1.0],
                             "raw_n": [2.0, 2.0], "raw_mean": [1.0, 2.0], "interval": "per-group t interval"}
    dlg = PlotsDialog(r)
    qtbot.addWidget(dlg)
    lines = dlg.panel_csv().splitlines()
    assert lines[1].startswith("all,'=1+1,") and lines[2].startswith("all,-1,")


def test_aud14_03_z27_history_csv_neutralised(tmp_path):
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    ds = _load(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 3.0]}), cont=("y",))
    pr = Project(ds)
    pr.add_result(_res([], kind="describe", title="=HYPERLINK(1)"))
    export(pr, [r.id for r in pr.results], tmp_path / "ex", {"xlsx"}, include_history=True)
    txt = next((tmp_path / "ex").rglob("analysis_history.csv")).read_text(encoding="utf-8")
    assert "'=HYPERLINK(1)" in txt and ",=HYPERLINK" not in txt


# ---- AUD14-05 / Z01 / Z02 / Z03 / Z05: the interval scale --------------------------------------------------------------------------
def test_aud14_05_negative_bound_is_never_a_ratio_interval():
    t = Table("Coefficients", ["term", "rate_ratio", "ci_low", "ci_high", "p"], [["x", 1.5, -0.8, 1.8, 0.3]])
    txt = _interp(_res([t]))
    assert "null value" not in txt and "x: p = 0.3000" in txt        # reported, never judged on a wrong scale


def test_aud14_z01_coefficient_scale_interval_with_a_ratio_column():
    t = Table("Coefficients", ["term", "B", "ci_low", "ci_high", "RRR"], [["x", 0.5, 0.2, 0.8, 1.6487]])
    txt = _interp(_res([t]))
    assert "excludes the null value 0" in txt and "[0.2000, 0.8000]" in txt and "null value 1" not in txt   # A11 (v1.5)


def test_aud14_z02_rows_bracketing_both_are_not_judged():
    t = Table("Coefficients", ["term", "B", "ci_low", "ci_high", "RRR", "p"],
              [["x", 0.5, 0.3, 2.0, 1.6487, 0.2], ["z", 0.2, 0.1, 1.5, 1.2214, 0.3]])     # every row brackets both
    txt = _interp(_res([t]))
    assert "null value" not in txt and "x: p = 0.2000" in txt


def test_aud14_z03_a_row_bracketing_neither_makes_the_scale_unknown():
    t = Table("Coefficients", ["term", "B", "ci_low", "ci_high", "RRR", "p"],
              [["x", 0.5, 1.2, 2.0, 1.6487, 0.2], ["z", 3.0, 0.5, 1.0, 20.09, 0.3]])
    txt = _interp(_res([t]))
    assert "null value" not in txt and "x: p = 0.2000" in txt


def test_aud14_z05_multinomial_intercepts_are_not_judged():
    t = Table("Coefficients (baseline-category logits)", ["comparison_category", "term", "B", "RRR", "ci_low",
                                                          "ci_high", "reference_category"],
              [["B", "(Intercept)", 0.9, 2.4596, 1.5, 4.0, "A"], ["B", "x", 0.1, 1.105, 0.9, 1.3, "A"]])
    txt = _interp(_res([t]))
    assert "(Intercept) [" not in txt and "x [B vs A]" in txt


# ---- Z08 / Z23 -------------------------------------------------------------------------------------------------------------------
def test_aud14_z08_impossible_plan_refused_before_r(tmp_path):
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis import mixed

    df = _long(n=2, T=4)                                                    # 8 rows: below the minimum of 10
    ds = _load(tmp_path, df, cont=("t", "y", "x"))
    with pytest.raises(cm.CompareMixedError, match="cannot be fitted"):
        cm.check_plan(ds, mixed.MixedSpec("y", "id", "t", predictors=["g"], interactions="none"))


def test_aud14_z23_orientation_from_the_options():
    from statexplore.analysis.compare_approaches import _orientation_pair

    r = _res([], kind="mann_whitney", inputs={"options": {"group1": "b", "group2": "a"}})
    assert _orientation_pair(r) == ("b", "a")


# ---- AUD14-06 (P3): cosmetic --------------------------------------------------------------------------------------------------------
def test_aud14_06_comparison_rows_reference_and_level():
    side = Table("Fixed effects side by side", ["approach", "estimand", "term", "estimate", "ci_low", "ci_high",
                                                "ratio", "ratio_ci_low", "ratio_ci_high", "statistic_name", "statistic",
                                                "p"],
                 [["Mixed model (ML)", "conditional", "t", 0.4, 0.3, 0.5, None, None, None, "t", 8.0, 1e-6],
                  ["Mixed model (ML)", "conditional", "g", 0.46, None, None, 1.588, 1.306, 1.930, "z", 4.0, 1e-4]])
    rep = rp.render(_res([side], kind="approach_comparison"), "intermediate", "plain")
    assert "ratio = not available" not in rep.sections["Results"]
    assert "no interval is available" not in rep.sections["Results"]
    mb = Table("Fixed effects (baseline-category logits)", ["category", "term", "B", "RRR", "ci_low", "ci_high"],
               [["B", "x", 0.1, 1.105, 0.9, 1.3]], notes="Each category is compared with the reference 'A'. RRR = ...")
    r = _res([mb], kind="mixed_model", inputs={"spec": {"conf": 0.9}})
    txt = _interp(r)
    assert "x [B vs A]" in txt and "90% interval" in txt


def test_aud14_z26_mixed_page_refuses_an_impossible_plan(qtbot, tmp_path):
    from statexplore.analysis import mixed
    from statexplore.core.project import Project
    from statexplore.gui.pages.mixed import MixedPage
    from statexplore.gui.state import AppState

    ds = _load(tmp_path, _long(n=2, T=4), cont=("t", "y", "x"))          # 8 rows: every plan is impossible
    st = AppState()
    page = MixedPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    page.current = _res([], kind="mixed_model",
                        inputs={"spec": mixed.MixedSpec("y", "id", "t", predictors=["g"], interactions="none").to_dict()})
    page._sync_approaches()
    assert not page.approaches_btn.isEnabled() and "cannot be fitted" in page.approaches_btn.toolTip()


def test_aud14_z26_compare_click_refuses_before_r(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.analysis import mixed
    from statexplore.core.project import Project
    from statexplore.gui.pages.mixed import MixedPage
    from statexplore.gui.state import AppState

    ds = _load(tmp_path, _long(n=2, T=4), cont=("t", "y", "x"))
    st = AppState()
    calls, boxes = [], []
    st.run_r = lambda *a: calls.append(a)
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: boxes.append(a[2])))
    page = MixedPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    page.current = _res([], kind="mixed_model",
                        inputs={"spec": mixed.MixedSpec("y", "id", "t", predictors=["g"], interactions="none").to_dict()})
    page._compare_approaches()
    assert calls == [] and boxes and "cannot be fitted" in boxes[0]
