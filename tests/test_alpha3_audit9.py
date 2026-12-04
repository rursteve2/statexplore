"""ALPHA3-AUD9 corrections (docs/w1/W1_08_09_REPORT.md, "AUD9 corrections"). Every test failed on a7eb040 and passes
now; it also kills the auditor's surviving mutants M02, M11, M18, M20 and M21 (M16: see the report).

Oracles: statsmodels / SciPy / direct formulas (Katz / Woolf log intervals, Pearson residuals), fresh Rscript.
"""
from __future__ import annotations

import copy
import math
import os
import re
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import compare_approaches as ca  # noqa: E402
from statexplore.analysis import plots as std  # noqa: E402
from statexplore.analysis import reporting as rp  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402

F = rp.fmt_number
Z = 1.959963984540054


def _load(tmp_path, df, name="d.csv", cont=True):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    if cont:
        for v in df.columns:
            if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
                ds.set_variable_field(v, "measure", "continuous")
    return ds


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def _interp(res, ds=None):
    return rp.render(res, "intermediate", "apa", dataset=ds).sections["Interpretation"]


# ---- AUD9-01 (P1): the null value and the interval are on the same scale --------------------------------------------------
def test_aud9_01_poisson_ratio_judged_on_the_ratio_scale(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(1)
    x = rng.normal(0, 1, 200).round(4)
    y = rng.poisson(np.exp(0.2 + 0.47 * x)).astype(float)
    ds = _load(tmp_path, pd.DataFrame({"y": y, "x": x}))
    res = _run(r_session, ds, "glm_poisson", dependent="y", predictors="x")
    m = sm.GLM(y, sm.add_constant(x), family=sm.families.Poisson()).fit()
    lo, hi = np.exp(m.conf_int()[1])
    txt = _interp(res, ds)
    assert f"[{F(lo)}, {F(hi)}] on the ratio scale" in txt and "positive (above 1)" in txt
    assert "negative (below 1)" not in txt                       # was: the log CI compared with 1
    assert "(Intercept)" not in txt                               # intercepts are not interpreted


def _two_props():
    return pd.DataFrame({"ev": ["yes"] * 30 + ["no"] * 70 + ["yes"] * 25 + ["no"] * 75, "g": ["A"] * 100 + ["B"] * 100})


def test_aud9_01_risk_and_odds_ratios_include_one(r_session, tmp_path):
    ds = _load(tmp_path, _two_props(), cont=False)
    res = _run(r_session, ds, "prop_two", {"event": "yes", "group1": "A", "group2": "B"}, outcome="ev", group="g")
    se = math.sqrt(1 / 30 - 1 / 100 + 1 / 25 - 1 / 100)          # Katz log interval of RR = 1.2
    rr_lo, rr_hi = 1.2 * math.exp(-Z * se), 1.2 * math.exp(Z * se)
    txt = _interp(res, ds)
    rr = [s for s in re.split(r"(?<=\.) (?=[A-Z])", txt) if s.startswith("Risk ratio")][0]
    assert f"[{F(rr_lo)}, {F(rr_hi)}]" in rr and "includes the null value 1" in rr
    assert "excludes the null value 0" not in txt
    res2 = _run(r_session, ds, "assoc_2x2", {"event": "yes", "outcome_ref": "no", "exposed": "A", "comparison": "B"},
                outcome="ev", group="g")
    se_or = math.sqrt(1 / 30 + 1 / 70 + 1 / 25 + 1 / 75)          # Woolf log interval of OR
    orr = (30 * 75) / (70 * 25)
    txt2 = _interp(res2, ds)
    s_or = [s for s in re.split(r"(?<=\.) (?=[A-Z])", txt2) if s.startswith("Odds ratio (sample)")][0]
    assert f"[{F(orr * math.exp(-Z * se_or))}, {F(orr * math.exp(Z * se_or))}]" in s_or
    assert "includes the null value 1" in s_or


def test_aud9_01_comparison_rows_keep_their_approach_and_scale(r_session, tmp_path):
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, 30), rng.normal(12.4, 2, 30)].round(4), "g": ["a"] * 30 + ["b"] * 30})
    ds = _load(tmp_path, df)
    src = _run(r_session, ds, "t_welch", dependent="y", group="g")
    cmp = ca.run(r_session, ca.plan(src, ds))[-1][0]
    txt = _interp(cmp)
    assert "Welch t (unequal variances): " in txt and "Student t (pooled variance): " in txt
    assert "the the" not in txt and "null value 1" not in txt
    welch = [s for s in re.split(r"(?<=\.) (?=[A-Z])", txt) if s.startswith("Welch t (unequal variances): Welch")][0]
    assert "excludes the null value 0" in welch and "negative (below 0)" in welch


def test_aud9_01_unknown_measures_are_not_judged():
    t = Table("Effect measures", ["measure", "estimate", "ci_low", "ci_high"], [["mystery index", 2.0, 1.5, 2.5]])
    r = AnalysisResult(kind="x", title="x", engine=EngineInfo("R", "x"), script="", inputs={}, tables=[t])
    assert "null value" not in _interp(r)


# ---- AUD9-02 (P2): the source's two groups, their order and subset -----------------------------------------------------------
@pytest.fixture
def groups3(tmp_path):
    rng = np.random.default_rng(4)
    df = pd.DataFrame({"y": np.r_[rng.normal(0, 1, 30), rng.normal(1, 1, 30), rng.normal(2, 1, 30)].round(4),
                       "g": ["a"] * 30 + ["b"] * 30 + ["c"] * 30})
    return df, _load(tmp_path, df)


def test_aud9_02_reversed_source_keeps_its_orientation(r_session, groups3):
    df, ds = groups3
    d2 = df[df.g != "c"]
    src = _run(r_session, ds, "mann_whitney", {"group1": "b", "group2": "a"}, dependent="y", group="g")
    p = ca.plan(src, ds)
    mw = next(i for i in p.items if i.approach.key == "mann_whitney")
    assert (mw.options["group1"], mw.options["group2"]) == ("b", "a")
    out = ca.run(r_session, p)
    fits, cmp = [r for r, _ in out[:-1]], out[-1][0]
    assert all(r.status in (Status.OK, Status.WARNING) for r in fits) and all(r.n_used == len(d2) for r in fits)
    roster = pd.DataFrame(cmp.tables[0].rows, columns=cmp.tables[0].columns)
    assert roster.loc[roster.analysis == "mann_whitney", "orientation"].iloc[0].startswith("b vs a")
    assert roster.loc[roster.analysis == "t_welch", "orientation"].iloc[0].startswith("a vs b")
    assert any("oriented differently" in m for m in cmp.messages)        # stated, never mixed silently


def test_aud9_02_two_of_three_levels_subset_for_every_approach(r_session, groups3):
    df, ds = groups3
    src = _run(r_session, ds, "mann_whitney", {"group1": "a", "group2": "c"}, dependent="y", group="g")
    p = ca.plan(src, ds)
    assert not [i for i in p.items if i.refused]
    out = ca.run(r_session, p)
    n = int(((df.g == "a") | (df.g == "c")).sum())
    for r, _a in out[:-1]:
        assert r.status in (Status.OK, Status.WARNING), r.messages
        assert r.n_used == n and any(f.startswith("g ") for f in r.inputs["filters"]), r.inputs["filters"]
    import scipy.stats as st

    a, c = df.y[df.g == "a"], df.y[df.g == "c"]
    welch = next(r for r, _ in out[:-1] if r.kind == "t_welch")
    assert welch.tables[0].rows[0][1] == pytest.approx(st.ttest_ind(a, c, equal_var=False).statistic, rel=1e-9)


def test_aud9_02_refused_before_r_when_the_subset_is_unknown(groups3):
    _df, ds = groups3
    src = AnalysisResult(kind="t_welch", title="w", engine=EngineInfo("R", "x"), script="", status=Status.OK,
                         inputs={"variables": {"dependent": [{"name": "y"}], "group": [{"name": "g"}]},
                                 "options": {"alternative": "two.sided", "conf": 0.95}}, tables=[], n_used=60)
    with pytest.raises(ca.CompareError, match="compares exactly two"):
        ca.plan(src, ds)                       # 3 categories now, no recorded pair: nothing is sent to R


# ---- AUD9-03 (P2): a one-sided interval is open, not unavailable ---------------------------------------------------------------
def test_aud9_03_one_sided_interval_is_not_unavailable(r_session, tmp_path):
    rng = np.random.default_rng(3)
    ds = _load(tmp_path, pd.DataFrame({"y": rng.normal(5.6, 1, 40).round(4)}))
    res = _run(r_session, ds, "t_one_sample", {"mu": 5.0, "alternative": "greater"}, dependent="y")
    rep = rp.render(res, "intermediate", "apa")
    assert "interval not available" not in rep.sections["Limitations"] + rep.sections["Results"]
    assert ", ∞]" in rep.sections["Results"]


# ---- AUD9-04 (P2): the plot-data check checks what it claims --------------------------------------------------------------------
def test_aud9_04_verifier_catches_tampering_and_binds_the_result(r_session, tmp_path, groups3):
    df, ds = groups3
    d = df[df.g != "c"]
    ds2 = _load(tmp_path, d.reset_index(drop=True), "two.csv")
    t = _run(r_session, ds2, "t_welch", dependent="y", group="g")
    assert std.verify(t) == []
    for edit in (lambda p: p["group_mean"].__setitem__(0, p["group_mean"][0] + 5),
                 lambda p: p.__setitem__("n", p["n"] + 1),
                 lambda p: p.__setitem__("binding", {"result_id": "other", "rows": p["binding"]["rows"]})):
        bad = copy.deepcopy(t)
        edit(bad.values["plot_data"])
        assert std.verify(bad), "tamper not flagged"
    other = copy.deepcopy(t)
    other.id = "different"
    assert any("not bound" in b for b in std.verify(other))
    x = np.random.default_rng(5).normal(0, 1, 60).round(4)
    y = np.random.default_rng(6).poisson(np.exp(0.3 + 0.4 * x)).astype(float)
    ds3 = _load(tmp_path, pd.DataFrame({"y": y, "x": x}), "c.csv")
    for key in ("lm", "glm_poisson"):
        m = _run(r_session, ds3, key, dependent="y", predictors="x")
        assert std.verify(m) == [], std.verify(m)
        for name, edit in (("shift line", lambda p: p["grid"].__setitem__("fit", [v + 3 for v in p["grid"]["fit"]])),
                           ("flip fitted", lambda p: p.__setitem__("fitted", [-v for v in p["fitted"]])),
                           ("rename keys", lambda p: p.__setitem__("coef_names", ["a", "b"]))):
            bad = copy.deepcopy(m)
            edit(bad.values["plot_data"])
            assert std.verify(bad), (key, name)


def test_aud9_04_window_states_only_the_checks_performed(r_session, groups3, qtbot):
    from statexplore.gui.widgets.plot_view import PlotsDialog

    _df, ds = groups3
    res = _run(r_session, ds, "t_one_sample", {"mu": 0.5}, dependent="y")
    dlg = PlotsDialog(res)
    qtbot.addWidget(dlg)
    assert "Checked against this result:" in dlg.note.text() and "the test estimate and interval" in dlg.note.text()
    assert "The coordinates were checked" not in dlg.note.text()


# ---- AUD9-05 (P3): comparisons in code views and exports --------------------------------------------------------------------------
def test_aud9_05_comparison_code_views_and_export_reason(r_session, tmp_path, groups3):
    from statexplore.core.project import Project
    from statexplore.export.code_views import result_views
    from statexplore.export.exporters import export

    df, ds = groups3
    d = df[df.g != "c"].reset_index(drop=True)
    ds2 = _load(tmp_path, d, "two.csv")
    src = _run(r_session, ds2, "t_welch", dependent="y", group="g")
    out = ca.run(r_session, ca.plan(src, ds2, [("t_welch", ()), ("t_independent", ())]))
    cmp = out[-1][0]
    pr = Project(ds2)
    pr.add_result(src)
    for r, a in out:
        pr.add_result(r, a)
    v = result_views(cmp, ds2, pr)
    assert not v["complete"].available and "no R code of its own" in v["complete"].reason
    assert not v["educational"].available and v["sensitivity"].available
    files = export(pr, [cmp.id], tmp_path / "ex", {"R"}, include_history=False, include_data=False)
    txt = next((tmp_path / "ex").rglob("REPRODUCTION_UNAVAILABLE.txt")).read_text(encoding="utf-8")
    assert "no R code of its own" in txt and "1.3.5" not in txt and files


# ---- AUD9-06 (P3) + mutant M02 -----------------------------------------------------------------------------------------------------
def _fit(label, key, lk, aic, rows):
    from statexplore.analysis.approaches import Approach

    r = AnalysisResult(kind=key, title=label, engine=EngineInfo("R", "x"), script="", inputs={}, status=Status.OK,
                       tables=[Table("Model fit", ["AIC", "BIC", "logLik"],
                                     [[aic, None if aic is None else aic + 3, None if aic is None else -aic / 2]])])
    r.values["sample_flow"] = {"row_positions_sha256": rows}
    r.values["identity"] = {"rows": rows, "response": "y"}       # EXT-A3-06: deltas need the recorded response identity
    return ca.PlanItem(Approach(key, label, "", likelihood=lk), {}, {}), r


def test_aud9_06_criteria_in_roster_order_and_no_deltas_across_rows():
    from types import SimpleNamespace

    from statexplore.analysis.approaches import GROUPS

    p = SimpleNamespace(group=next(g for g in GROUPS if g.id == "counts"))
    fits = [_fit("Poisson", "glm_poisson", "ml", 100.0, "r1"), _fit("Quasi", "glm_quasipoisson", "quasi", None, "r1"),
            _fit("NB2", "glm_nb2", "ml", 95.0, "r2")]
    t = ca._criteria(p, fits)
    assert [r[0] for r in t.rows] == ["Poisson", "Quasi", "NB2"]                 # roster order
    assert all(r[4] is None for r in t.rows) and "different rows" in t.rows[0][6]  # M02: never across rows
    fits[2][1].values["sample_flow"]["row_positions_sha256"] = "r1"
    t = ca._criteria(p, fits)
    assert t.rows[0][4] == pytest.approx(5.0) and t.rows[2][4] == 0


def test_aud9_06_sensitivity_view_lists_every_comparison():
    from types import SimpleNamespace

    from statexplore.export.code_views import sensitivity_view

    src = AnalysisResult(kind="t_welch", title="s", engine=EngineInfo("R", "x"), script="", inputs={})
    fits, cmps = [], []
    for k in range(2):
        f = AnalysisResult(kind="t_independent", title="f", engine=EngineInfo("R", "x"), script=f"# fit {k}\n", inputs={})
        c = AnalysisResult(kind="approach_comparison", title="c", engine=EngineInfo("R", "x"), script="", inputs={})
        c.values["comparison"] = {"source_result": src.id, "roster": [{"result_id": f.id, "label": f"L{k}"}]}
        fits.append(f)
        cmps.append(c)
    v = sensitivity_view(src, SimpleNamespace(results=[src, *fits, *cmps]))
    assert "# fit 0" in v.text and "# fit 1" in v.text


# ---- AUD9-07 (P3): plot window ------------------------------------------------------------------------------------------------------
def _pd_res():
    r = AnalysisResult(kind="t_one_sample", title="t", engine=EngineInfo("R", "x"), script="", inputs={}, n_used=3)
    r.values["plot_data"] = {"schema": std.SCHEMA, "status": "ok", "kind": "one_sample", "n": 3, "conf": 0.95,
                             "raw_y": [1.0, 2.0, 3.0], "mu": 0.0, "estimate": 2.0, "est_lo": 0.5, "est_hi": None,
                             "alternative": "greater"}
    return r


def test_aud9_07_estimate_csv_log_zero_offset_and_logistic_forest(qtbot, r_session, tmp_path):
    from statexplore.gui.widgets.plot_view import PlotCanvas, PlotsDialog

    dlg = PlotsDialog(_pd_res())
    qtbot.addWidget(dlg)
    dlg.choice.setCurrentIndex(dlg.choice.findData("estimate"))
    assert dlg.panel_csv().splitlines() == ["estimate,lo,hi,null", "2.0,0.5,,0.0"]       # (a) not empty
    c = PlotCanvas()                                                                     # (b) a 0 bound on a log axis
    qtbot.addWidget(c)
    c.resize(400, 300)
    c.set_panel({"id": "f", "type": "forest", "title": "t", "labels": ["x"], "y": [1.5], "lo": [0.0], "hi": [3.0],
                 "null": 1.0, "log": True, "scale": "", "interval": ""})
    c.grab()
    assert any(m[0] == "interval" for m in c.marks)
    m = AnalysisResult(kind="glm_poisson", title="p", engine=EngineInfo("R", "x"), script="", inputs={}, n_used=2)
    m.values["plot_data"] = {"status": "ok", "kind": "model", "link": "log", "exposure": "omitted", "has_offset": True,
                             "observed": "omitted", "grid": {"x": [0.0, 1.0], "fit": [1.0, 2.0], "lo": [0.5, 1.5],
                                                             "hi": [1.5, 2.5], "predictor": "x"}}
    assert "ONE unit of exposure" in next(p for p in std.panels(m) if p["id"] == "fitted_line")["scale"]   # (c)
    rng = np.random.default_rng(13)
    x = rng.normal(0, 1, 120).round(4)
    yb = np.where(rng.uniform(size=120) < 1 / (1 + np.exp(-(0.2 + x))), "yes", "no")
    lg = _run(r_session, _load(tmp_path, pd.DataFrame({"y": yb, "x": x}), "lg.csv"), "logistic", {"event": "yes"},
              dependent="y", predictors="x")
    forest = next(p for p in std.panels(lg) if p["id"] == "coefficients")                               # (d)
    tab = lg.tables[0]
    assert forest["log"] and forest["y"][0] == tab.rows[1][tab.columns.index("odds_ratio")]


def test_aud9_11_quasipoisson_band_uses_t_and_the_pearson_dispersion(r_session, tmp_path):
    """Mutant M11: the quasi-Poisson band vs statsmodels (Pearson scale, t on the residual df)."""
    import scipy.stats as st
    import statsmodels.api as sm

    rng = np.random.default_rng(8)
    x = rng.normal(0, 1, 80).round(4)
    mu = np.exp(0.5 + 0.3 * x)
    y = rng.negative_binomial(3, 3 / (3 + mu)).astype(float)
    res = _run(r_session, _load(tmp_path, pd.DataFrame({"y": y, "x": x}), "q.csv"), "glm_quasipoisson",
               dependent="y", predictors="x")
    g = res.values["plot_data"]["grid"]
    m = sm.GLM(y, sm.add_constant(x), family=sm.families.Poisson()).fit(scale="X2")
    X0 = sm.add_constant(np.array(g["x"]))
    eta = X0 @ m.params
    se = np.sqrt(np.einsum("ij,jk,ik->i", X0, m.cov_params(), X0))
    q = st.t.ppf(0.975, m.df_resid)
    assert g["lo"] == pytest.approx(list(np.exp(eta - q * se)), rel=1e-6)
    assert g["hi"] == pytest.approx(list(np.exp(eta + q * se)), rel=1e-6)


# ---- AUD9-08 (P3): Copy copies the stored cells --------------------------------------------------------------------------------------
def test_aud9_08_copy_is_the_stored_values(qtbot):
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.widgets.result_actions import ResultTablesDialog

    t = Table("T", ["term", "n"], [["a", 3], ["b", None], ["c", 2 ** 60 + 1]])
    r = AnalysisResult(kind="t_welch", title="x", engine=EngineInfo("R", "R"), script="", inputs={}, tables=[t])
    dlg = ResultTablesDialog(r)
    qtbot.addWidget(dlg)
    dlg.copy()
    assert QApplication.clipboard().text().splitlines() == ["term\tn", "a\t3", "b\t", f"c\t{2 ** 60 + 1}"]


# ---- AUD9-09 (P3): the visualization view saves as a self-contained bundle -----------------------------------------------------------
def test_aud9_09_visualization_bundle_replays_after_the_session(r_session, tmp_path, groups3, monkeypatch, qtbot):
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from statexplore.core.project import Project
    from statexplore.gui.pages.eda import CodeDialog
    from statexplore.rbridge.locate import find_rscript

    df, _ds = groups3
    ds = _load(tmp_path, df[df.g != "c"].reset_index(drop=True), "v.csv")
    res = _run(r_session, ds, "t_welch", dependent="y", group="g")
    pr = Project(ds)
    pr.add_result(res)
    out = tmp_path / "bundle"
    out.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(out)))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: pytest.fail(str(a))))
    dlg = CodeDialog(res, None, dataset=ds, project=pr)
    qtbot.addWidget(dlg)
    dlg.mode.setCurrentIndex(dlg.mode.findData("visualization"))
    assert dlg._save_btn.isEnabled()
    dlg._save()
    script = next(p for p in dlg.saved if p.suffix == ".R")
    assert "standard plots from the fitted object" in script.read_text(encoding="utf-8")
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    run = subprocess.run([str(find_rscript()), "--vanilla", script.name], cwd=script.parent, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=600,
                         env=dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib)))
    assert run.returncode == 0, run.stderr[-2000:]


# ---- mutant M18: a comparison cannot be compared again ---------------------------------------------------------------------------------
def test_aud9_m18_comparison_is_not_compared_again(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    st_ = AppState()
    st_.settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    page = AnalysisBuilderPage(st_)
    qtbot.addWidget(page)
    cmp = AnalysisResult(kind="approach_comparison", title="c", engine=EngineInfo("R", "x"), script="", inputs={},
                         status=Status.OK, tables=[Table("T", ["a"], [[1]])])
    page._show(cmp, {})
    assert not page.compare_btn.isEnabled() and "already a comparison" in page.compare_btn.toolTip()
