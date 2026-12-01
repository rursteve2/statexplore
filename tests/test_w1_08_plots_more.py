"""W1.08 B-07 (second part): ANOVA cell means / interaction, mixed-model trajectories and GEE marginal predictions,
from the native fit's stored plot data, verified against independent oracles:

- factorial ANOVA cell means and pooled-error intervals vs statsmodels OLS (full factorial: mean +- t(df_resid)
  sqrt(MSE / n_cell)); Welch-ANOVA per-group t intervals vs SciPy;
- lme4 random-intercept population trajectory vs an independent GLS computation from statsmodels MixedLM variance
  components ((X'V^-1 X)^-1), per-row population / subject fitted values vs statsmodels (X b, X b + BLUP);
- GEE (independence) marginal predictions and robust band vs statsmodels GEE, Gaussian and binomial (probability scale);
- the drawn marks are the stored data, and opening / styling never runs R.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.analysis.mixed import MixedSpec, normalize_gee  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402

Z975 = 1.959963984540054


def _ds(tmp_path, df, name="d.csv", cont=()):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in cont:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _panel(res, pid):
    return next(p for p in std.panels(res) if p["id"] == pid)


def _builder(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert res.values["plot_data"]["status"] == "ok", res.values["plot_data"]
    assert std.verify(res) == []
    return res


def test_factorial_cell_means_and_pooled_intervals_vs_statsmodels(r_session, tmp_path):
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(21)
    a = np.repeat(["a1", "a2", "a3"], 30)
    b = np.tile(np.repeat(["b1", "b2"], 15), 3)
    y = (np.where(a == "a2", 1.0, 0) + np.where((a == "a3") & (b == "b2"), 2.0, 0) + rng.normal(0, 1, 90)).round(4)
    df = pd.DataFrame({"y": y, "A": a, "B": b}).drop(index=[3, 50, 51]).reset_index(drop=True)   # unbalanced
    ds = _ds(tmp_path, df, cont=("y",))
    res = _builder(r_session, ds, "anova_factorial", {"conf": 0.9}, dependent="y", factors=["A", "B"])
    ols = smf.ols("y ~ C(A) * C(B)", df).fit()
    mse, dfr = ols.mse_resid, ols.df_resid
    p = _panel(res, "cell_means")
    assert p["categories"] == ["a1", "a2", "a3"] and [s["name"] for s in p["series"]] == ["b1", "b2"]
    q = st.t.ppf(0.95, dfr)
    for s_ in p["series"]:
        for i, lv in enumerate(p["categories"]):
            cell = df[(df.A == lv) & (df.B == s_["name"])].y
            m, h = cell.mean(), q * np.sqrt(mse / len(cell))
            assert s_["y"][i] == pytest.approx(m, rel=1e-10)
            assert (s_["lo"][i], s_["hi"][i]) == (pytest.approx(m - h, rel=1e-9), pytest.approx(m + h, rel=1e-9))
    pd_ = res.values["plot_data"]
    assert sum(pd_["raw_n"]) == res.n_used == 87 and pd_["df"] == [pytest.approx(dfr)] * 6
    assert "pooled error variance" in p["interval"] and "A × B" in p["title"]


def test_welch_anova_group_intervals_vs_scipy(r_session, tmp_path):
    rng = np.random.default_rng(4)
    df = pd.DataFrame({"y": np.r_[rng.normal(0, 1, 12), rng.normal(1, 3, 20), rng.normal(2, 0.5, 9)].round(4),
                       "g": ["x"] * 12 + ["y"] * 20 + ["z"] * 9})
    ds = _ds(tmp_path, df, cont=("y",))
    res = _builder(r_session, ds, "anova_welch", dependent="y", factor="g")
    p = _panel(res, "cell_means")
    for i, lv in enumerate(("x", "y", "z")):
        x = df.y[df.g == lv]
        lo, hi = st.t.interval(0.95, len(x) - 1, loc=x.mean(), scale=st.sem(x))
        assert (p["series"][0]["lo"][i], p["series"][0]["hi"][i]) == (pytest.approx(lo, rel=1e-10),
                                                                       pytest.approx(hi, rel=1e-10))
    assert "no pooled variance" in p["interval"]


def _long(seed=1, n=45, T=5, binary=False):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    t = np.tile(np.arange(T), n).astype(float)
    g = np.repeat(rng.choice(["ctl", "trt"], n), T)
    u = np.repeat(rng.normal(0, 1.0, n), T)
    eta = 0.2 + 0.3 * t + 0.6 * (g == "trt") + u
    y = ((rng.uniform(size=n * T) < 1 / (1 + np.exp(-(eta - 1)))).astype(float) if binary
         else (eta + rng.normal(0, 1, n * T)).round(4))
    df = pd.DataFrame({"id": ids, "t": t, "g": g, "y": y})
    return df.drop(index=np.random.default_rng(seed + 9).choice(len(df), 20, replace=False)).reset_index(drop=True)


def test_mixed_trajectory_vs_gls_oracle(r_session, tmp_path, qtbot):
    import statsmodels.formula.api as smf

    from statexplore.analysis import mixed
    from statexplore.gui.widgets.plot_view import PlotsDialog

    df = _long()
    ds = _ds(tmp_path, df, cont=("t", "y"))
    res, _ = mixed.run(r_session, ds, MixedSpec("y", "id", "t", predictors=["g"], interactions="none"))
    assert res.status in (Status.OK, Status.WARNING), res.messages
    pd_ = res.values["plot_data"]
    assert pd_["status"] == "ok", pd_
    assert std.verify(res) == []          # incl. the grid against the result's own "Population-level trajectory" table
    assert len(pd_["traj"]["fit"]) == len(next(t for t in res.tables if t.name == "Population-level trajectory").rows)
    m = smf.mixedlm("y ~ t + C(g)", df, groups=df["id"]).fit(reml=True)
    beta = m.fe_params[["Intercept", "t", "C(g)[T.trt]"]].to_numpy()   # X column order
    tau2, s2 = float(m.cov_re.iloc[0, 0]), float(m.scale)
    X = np.column_stack([np.ones(len(df)), df.t, (df.g == "trt").astype(float)])
    XtVX = np.zeros((3, 3))
    for _i, idx in df.groupby("id").indices.items():
        Xi = X[idx]
        Vi = s2 * np.eye(len(idx)) + tau2 * np.ones((len(idx), len(idx)))
        XtVX += Xi.T @ np.linalg.solve(Vi, Xi)
    cov = np.linalg.inv(XtVX)
    p = _panel(res, "trajectories")
    assert [s_["name"] for s_ in p["series"]] == ["ctl", "trt"]
    for s_ in p["series"]:
        X0 = np.column_stack([np.ones(len(s_["x"])), s_["x"], np.full(len(s_["x"]), float(s_["name"] == "trt"))])
        fit, se = X0 @ beta, np.sqrt(np.einsum("ij,jk,ik->i", X0, cov, X0))
        assert s_["y"] == pytest.approx(list(fit), rel=1e-5, abs=2e-6)   # lme4 vs statsmodels optimizers
        assert s_["lo"] == pytest.approx(list(fit - Z975 * se), rel=1e-4, abs=2e-6)
        assert s_["hi"] == pytest.approx(list(fit + Z975 * se), rel=1e-4, abs=2e-6)
    # per-row values (rows of the fit, ordered by participant and time)
    d = df.sort_values(["id", "t"], kind="stable").reset_index(drop=True)
    assert pd_["observed"] == pytest.approx(d.y.tolist(), rel=1e-12) and pd_["time"] == d.t.tolist()
    Xd = np.column_stack([np.ones(len(d)), d.t, (d.g == "trt").astype(float)])
    assert pd_["fitted_population"] == pytest.approx(list(Xd @ beta), rel=1e-5)
    blup = {k: float(v.iloc[0]) for k, v in m.random_effects.items()}
    assert pd_["fitted_subject"] == pytest.approx(list(Xd @ beta + d.id.map(blup)), rel=1e-4, abs=1e-6)
    assert "random effects = 0" in p["title"]
    import copy

    bad = copy.deepcopy(res)
    bad.values["plot_data"]["traj"]["hi"][3] += 0.01
    assert any("hi[3]" in b for b in std.verify(bad))
    calls = []
    orig = r_session.worker.run
    r_session.worker.run = lambda *a, **k: calls.append(a) or orig(*a, **k)
    try:
        dlg = PlotsDialog(res)
        qtbot.addWidget(dlg)
        dlg.resize(800, 600)
        dlg.canvas.grab()
        raw = [mk for mk in dlg.canvas.marks if mk[0] == "raw_trajectory"]
        assert len(raw) == df.id.nunique()
        lines = [mk[1] for mk in dlg.canvas.marks if mk[0] == "line"]
        assert [ln[0] for ln in lines] == ["ctl", "trt"]
        assert [y for _x, y in lines[0][1]] == p["series"][0]["y"]
        dlg.ci_box.setChecked(False)
        dlg.raw_box.setChecked(False)
        dlg.canvas.grab()
        assert not [mk for mk in dlg.canvas.marks if mk[0] in ("band", "raw_trajectory")]
        assert "series,x,y,lo,hi" in dlg.panel_csv()
        assert calls == []
    finally:
        r_session.worker.run = orig


@pytest.mark.parametrize("binary", [False, True])
def test_gee_marginal_predictions_vs_statsmodels(r_session, tmp_path, binary):
    import statsmodels.api as sm

    from statexplore.analysis import mixed

    df = _long(seed=7, binary=binary)
    ds = _ds(tmp_path, df, cont=("t",) if binary else ("t", "y"))
    spec = normalize_gee(MixedSpec("y", "id", "t", predictors=["g"], interactions="none", estimator="gee",
                                   gee_corstr="independence", family="binomial" if binary else "gaussian",
                                   event=1.0 if binary else None))
    res, _ = mixed.run(r_session, ds, spec)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert res.values["plot_data"]["status"] == "ok", res.values["plot_data"]
    d = df.sort_values(["id", "t"], kind="stable").reset_index(drop=True)
    X = np.column_stack([np.ones(len(d)), d.t, (d.g == "trt").astype(float)])
    fam = sm.families.Binomial() if binary else sm.families.Gaussian()
    o = sm.GEE(d.y, X, groups=d.id, family=fam, cov_struct=sm.cov_struct.Independence()).fit()
    p = _panel(res, "trajectories")
    assert "Marginal (population-average)" in p["title"] and "robust (sandwich)" in p["interval"]
    inv = (lambda z: 1 / (1 + np.exp(-z))) if binary else (lambda z: z)  # noqa: E731
    for s_ in p["series"]:
        X0 = np.column_stack([np.ones(len(s_["x"])), s_["x"], np.full(len(s_["x"]), float(s_["name"] == "trt"))])
        eta, se = X0 @ o.params, np.sqrt(np.einsum("ij,jk,ik->i", X0, o.cov_robust, X0))
        assert s_["y"] == pytest.approx(list(inv(eta)), rel=1e-6)
        assert s_["lo"] == pytest.approx(list(inv(eta - Z975 * se)), rel=1e-5)
        assert s_["hi"] == pytest.approx(list(inv(eta + Z975 * se)), rel=1e-5)
    assert res.values["plot_data"]["fitted_population"] == pytest.approx(list(o.fittedvalues), rel=1e-6)
    if binary:
        assert "probability of the event" in p["scale"]


def test_unsupported_engines_say_why(r_session, tmp_path):
    from statexplore.analysis import mixed

    df = _long(seed=2)
    ds = _ds(tmp_path, df, cont=("t", "y"))
    res, _ = mixed.run(r_session, ds, MixedSpec("y", "id", "t", predictors=["g"], interactions="none",
                                                time_type="categorical", residual="unstructured", random="none"))
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert res.values["plot_data"]["status"] == "unavailable" and not std.has_panels(res)
    assert "lme4, nlme, glmer or geepack" in std.unavailable(res)[0]
