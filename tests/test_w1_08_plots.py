"""W1.08 B-07: standard plots from the native fit, validated against independent oracles.

The plot data is computed in the same R run as the fit; these tests check the stored coordinates and intervals against
SciPy / statsmodels (group-mean t intervals, OLS fitted values and confidence bands, HC3 bands, Poisson-with-offset
rate bands, logistic probabilities), check that the drawn marks are exactly the stored data, that opening / styling the
plots never runs R, that tampered data is flagged, that a legacy result is never refitted, and that the visualization
code view replays in a fresh Rscript.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402


def _load(tmp_path, df, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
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
    pd_ = res.values["plot_data"]
    assert pd_["status"] == "ok", pd_
    assert std.verify(res) == []
    return res


def _panel(res, pid):
    return next(p for p in std.panels(res) if p["id"] == pid)


@pytest.fixture
def groups(tmp_path):
    rng = np.random.default_rng(77)
    df = pd.DataFrame({"y": np.r_[rng.normal(5, 1, 25), rng.normal(6, 2, 25)].round(4), "g": ["a"] * 25 + ["b"] * 25})
    df.loc[[4, 30], "y"] = np.nan
    return df, _load(tmp_path, df)


def test_two_group_means_intervals_and_estimate_vs_scipy(r_session, groups):
    df, ds = groups
    res = _run(r_session, ds, "t_welch", {"conf": 0.9}, dependent="y", group="g")
    pd_ = res.values["plot_data"]
    p = _panel(res, "group_means")
    for i, lv in enumerate(("a", "b")):
        x = df.y[df.g == lv].dropna().to_numpy()
        lo, hi = st.t.interval(0.9, len(x) - 1, loc=x.mean(), scale=st.sem(x))
        assert p["x"][i] == lv and p["y"][i] == pytest.approx(x.mean(), rel=1e-12)
        assert (p["lo"][i], p["hi"][i]) == (pytest.approx(lo, rel=1e-10), pytest.approx(hi, rel=1e-10))
    assert sorted(pd_["raw_y"]) == sorted(df.y.dropna().tolist()) and pd_["n"] == res.n_used == 48
    a, b = df.y[df.g == "a"].dropna(), df.y[df.g == "b"].dropna()
    ci = st.ttest_ind(a, b, equal_var=False).confidence_interval(0.9)
    e = _panel(res, "estimate")
    assert (e["y"], e["lo"], e["hi"]) == (pytest.approx(a.mean() - b.mean(), rel=1e-10),
                                           pytest.approx(ci.low, rel=1e-8), pytest.approx(ci.high, rel=1e-8))
    assert "90% t interval" in e["interval"] and e["null"] == 0.0


def test_one_sided_interval_is_stored_open(r_session, groups):
    _df, ds = groups
    res = _run(r_session, ds, "t_one_sample", {"mu": 5.0, "alternative": "greater"}, dependent="y")
    e = _panel(res, "estimate")
    assert e["hi"] is None and e["lo"] is not None and e["null"] == 5.0     # +Inf bound: open, never a number


def test_linear_model_fitted_values_and_band_vs_statsmodels(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(2)
    x = rng.normal(0, 1, 60).round(4)
    y = (2 + 1.5 * x + rng.normal(0, 1, 60)).round(4)
    ds = _load(tmp_path, pd.DataFrame({"y": y, "x": x}))
    res = _run(r_session, ds, "lm", dependent="y", predictors="x")
    pd_ = res.values["plot_data"]
    ols = sm.OLS(y, sm.add_constant(x)).fit()
    assert pd_["observed"] == pytest.approx(list(y), rel=1e-12)
    assert pd_["fitted"] == pytest.approx(list(ols.fittedvalues), rel=1e-10)
    assert pd_["residual"] == pytest.approx(list(ols.resid), rel=1e-8, abs=1e-10)
    g = _panel(res, "fitted_line")
    pr = ols.get_prediction(sm.add_constant(np.array(g["x"]))).summary_frame(alpha=0.05)
    assert g["y"] == pytest.approx(list(pr["mean"]), rel=1e-10)
    assert g["lo"] == pytest.approx(list(pr["mean_ci_lower"]), rel=1e-9)
    assert g["hi"] == pytest.approx(list(pr["mean_ci_upper"]), rel=1e-9)
    assert min(g["x"]) == x.min() and max(g["x"]) == x.max() and "not a prediction interval" in g["interval"]
    coef = _panel(res, "coefficients")
    assert coef["labels"] == ["x"] and coef["y"][0] == pytest.approx(ols.params[1], rel=1e-10)


def test_robust_band_uses_the_results_hc3_covariance(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(6)
    x = rng.normal(0, 1, 70).round(4)
    y = (1 + 0.8 * x + rng.normal(0, 1, 70) * (1 + np.abs(x))).round(4)
    ds = _load(tmp_path, pd.DataFrame({"y": y, "x": x}))
    res = _run(r_session, ds, "lm_robust", dependent="y", predictors="x")
    g = _panel(res, "fitted_line")
    ols = sm.OLS(y, sm.add_constant(x)).fit()
    V = ols.get_robustcov_results("HC3").cov_params()
    X0 = sm.add_constant(np.array(g["x"]))
    se = np.sqrt(np.einsum("ij,jk,ik->i", X0, V, X0))
    q = st.t.ppf(0.975, ols.df_resid)
    fit = X0 @ ols.params
    assert g["lo"] == pytest.approx(list(fit - q * se), rel=1e-8) and g["hi"] == pytest.approx(list(fit + q * se), rel=1e-8)
    assert "HC robust covariance" in g["interval"]


def test_poisson_with_exposure_rates_and_band_vs_statsmodels(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(10)
    n = 120
    x = rng.normal(0, 1, n).round(4)
    expo = rng.uniform(0.5, 3, n).round(3)
    y = rng.poisson(expo * np.exp(0.2 + 0.5 * x)).astype(float)
    ds = _load(tmp_path, pd.DataFrame({"y": y, "x": x, "t": expo}))
    res = _run(r_session, ds, "glm_poisson", dependent="y", predictors="x", exposure="t")
    pd_ = res.values["plot_data"]
    glm = sm.GLM(y, sm.add_constant(x), family=sm.families.Poisson(), offset=np.log(expo)).fit()
    assert pd_["exposure"] == pytest.approx(list(expo), rel=1e-12)
    of = _panel(res, "observed_fitted")
    assert of["y"] == pytest.approx(list(y / expo), rel=1e-12)                     # observed RATES
    assert of["x"] == pytest.approx(list(glm.fittedvalues / expo), rel=1e-7)       # fitted rates
    assert "rate per unit of exposure" in of["scale"]
    g = _panel(res, "fitted_line")
    pr = glm.get_prediction(sm.add_constant(np.array(g["x"])), offset=np.zeros(len(g["x"]))).summary_frame(alpha=0.05)
    assert g["y"] == pytest.approx(list(pr["mean"]), rel=1e-7)
    assert g["lo"] == pytest.approx(list(pr["mean_ci_lower"]), rel=1e-6)
    assert g["hi"] == pytest.approx(list(pr["mean_ci_upper"]), rel=1e-6)
    assert "ONE unit of exposure" in g["scale"] and "inverse log link" in g["scale"]
    rr = _panel(res, "coefficients")
    assert rr["log"] and rr["null"] == 1.0 and rr["y"][0] == pytest.approx(np.exp(glm.params[1]), rel=1e-7)


def test_logistic_probabilities_vs_statsmodels(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(13)
    x = rng.normal(0, 1, 150).round(4)
    yb = (rng.uniform(size=150) < 1 / (1 + np.exp(-(0.3 + 1.1 * x)))).astype(int)
    ds = _load(tmp_path, pd.DataFrame({"y": np.where(yb == 1, "yes", "no"), "x": x}))
    res = _run(r_session, ds, "logistic", {"event": "yes"}, dependent="y", predictors="x")
    pd_ = res.values["plot_data"]
    m = sm.Logit(yb, sm.add_constant(x)).fit(disp=0, tol=1e-12)
    assert pd_["observed"] == list(map(float, yb))
    assert pd_["fitted"] == pytest.approx(list(m.predict()), rel=1e-6)
    g = _panel(res, "fitted_line")
    X0 = sm.add_constant(np.array(g["x"]))
    eta = X0 @ m.params
    se = np.sqrt(np.einsum("ij,jk,ik->i", X0, m.cov_params(), X0))
    inv = lambda z: 1 / (1 + np.exp(-z))  # noqa: E731
    assert g["lo"] == pytest.approx(list(inv(eta - 1.959963984540054 * se)), rel=1e-5)
    assert g["hi"] == pytest.approx(list(inv(eta + 1.959963984540054 * se)), rel=1e-5)


def test_drawn_marks_are_the_stored_data_and_styling_never_runs_r(r_session, groups, qtbot):
    from statexplore.gui.widgets.plot_view import PlotsDialog

    _df, ds = groups
    res = _run(r_session, ds, "t_welch", dependent="y", group="g")
    calls = []
    orig = r_session.worker.run
    r_session.worker.run = lambda *a, **k: calls.append(a) or orig(*a, **k)       # any R call would be recorded
    try:
        dlg = PlotsDialog(res)
        qtbot.addWidget(dlg)
        dlg.resize(800, 600)
        dlg.show()
        qtbot.waitExposed(dlg)
        dlg.canvas.grab()
        marks = dlg.canvas.marks
        est = [m for m in marks if m[0] == "estimate"]
        p = _panel(res, "group_means")
        assert [m[1] for m in est] == [(1, p["y"][0]), (2, p["y"][1])]
        raw = [m for m in marks if m[0] == "raw"]
        assert len(raw) == res.n_used
        ys = sorted(raw, key=lambda m: m[1][1])                         # pixel y decreases as the value increases
        assert all(a[2][1] >= b[2][1] for a, b in zip(ys, ys[1:]))
        dlg.size_box.setValue(9)
        dlg.ci_box.setChecked(False)
        dlg.canvas.grab()
        assert not [m for m in dlg.canvas.marks if m[0] == "interval"]
        dlg.choice.setCurrentIndex(1)
        dlg.canvas.grab()
        e = _panel(res, "estimate")
        assert [m[1] for m in dlg.canvas.marks if m[0] == "estimate"] == [(1, e["y"])]
        assert calls == []                                              # no fit, no R
    finally:
        r_session.worker.run = orig


def test_tampered_plot_data_is_flagged_and_legacy_results_are_not_refitted(r_session, groups, qtbot, tmp_path):
    from statexplore.gui.widgets.plot_view import PlotsDialog

    _df, ds = groups
    res = _run(r_session, ds, "t_welch", dependent="y", group="g")
    res.values["plot_data"]["est_lo"] += 0.01
    assert std.verify(res) and "ci_low" in std.verify(res)[0]
    dlg = PlotsDialog(res)
    qtbot.addWidget(dlg)
    assert "CHECK FAILED" in dlg.note.text()
    del res.values["plot_data"]
    assert std.panels(res) == [] and "not refitted" in std.unavailable(res)[0]


def test_visualization_view_replays_in_fresh_r(r_session, groups, tmp_path):
    from statexplore.export.code_views import visualization_view
    from statexplore.rbridge.locate import find_rscript

    _df, ds = groups
    res = _run(r_session, ds, "t_welch", dependent="y", group="g")
    v = visualization_view(res)
    assert v.available and v.text.startswith("# VISUALIZATION VIEW") and "sx_result$plot_data" in v.text
    run_dir = tmp_path / "fresh"
    run_dir.mkdir()
    (run_dir / "viz.R").write_text(v.text, encoding="utf-8")
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    run = subprocess.run([str(find_rscript()), "--vanilla", "viz.R"], cwd=run_dir, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=600,
                         env=dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib)))
    assert run.returncode == 0, run.stderr[-2000:]
    p = _panel(res, "group_means")
    rows = [ln.split() for ln in run.stdout.splitlines() if ln.split()[:1] in (["1"], ["2"])]
    got = {r[1]: float(r[2]) for r in rows}
    assert got == {"a": pytest.approx(p["y"][0], rel=1e-6), "b": pytest.approx(p["y"][1], rel=1e-6)}
