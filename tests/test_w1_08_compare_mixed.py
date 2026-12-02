"""W1.08 B-03 (repeated measures): mixed (REML / explicit ML refit) vs GEE as explicit new fits.

Oracles: statsmodels MixedLM (ML log-likelihood and fixed effects), statsmodels GEE with an independence working
correlation (coefficients = OLS, robust sandwich SE). Rules checked: REML likelihoods are never compared (reason
stated), ML only against ML on identical rows, GEE has no likelihood, the conditional / marginal caution is shown,
the original result is unchanged, rows are verified identical, nothing is ranked.
"""
from __future__ import annotations

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import compare_mixed as cm  # noqa: E402
from statexplore.analysis.mixed import MixedSpec, normalize_gee  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402


def _long(seed=1, n=50, T=4, binary=False):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    t = np.tile(np.arange(T), n).astype(float)
    g = np.repeat(rng.integers(0, 2, n), T).astype(float)
    u = np.repeat(rng.normal(0, 1.2, n), T)
    eta = 0.3 + 0.4 * t + 0.7 * g + u
    if binary:
        y = (rng.uniform(size=n * T) < 1 / (1 + np.exp(-(eta - 1)))).astype(float)
    else:
        y = (eta + rng.normal(0, 1, n * T)).round(4)
    return pd.DataFrame({"id": ids, "t": t, "g": g, "y": y})


def _ds(tmp_path, df, name="long.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("t", "g", "y"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def test_registered_approaches_and_refusals():
    from dataclasses import replace

    base = MixedSpec("y", "id", "t", predictors=["g"], interactions="none")
    got = cm.approaches(base)
    assert [k for _l, _s, k in got] == ["mixed_reml", "mixed_ml", "gee", "gee"]
    assert got[0][1].method == "REML" and got[1][1].method == "ML"
    assert {s.gee_corstr for _l, s, k in got if k == "gee"} == {"exchangeable", "independence"}
    assert all(s.random == "none" for _l, s, k in got if k == "gee")
    for _l, s, _k in got:                                     # the same mean model in every approach
        assert (s.outcome, s.id, s.time, s.predictors, s.interactions) == ("y", "id", "t", ["g"], "none")
    b = cm.approaches(replace(base, family="binomial"))
    assert [k for _l, _s, k in b] == ["mixed_ml", "gee", "gee"]
    g = cm.approaches(normalize_gee(replace(base, estimator="gee", gee_corstr="ar1")))
    assert [k for _l, _s, k in g] == ["gee", "mixed_ml", "gee", "gee"] and g[1][1].method == "ML"
    for bad, word in ((replace(base, family="ordinal"), "ordinal"), (replace(base, residual="unstructured"), "mmrm"),
                      (replace(base, cluster="c"), "three-level"), (replace(base, residual="ar1"), "residual-correlation")):
        with pytest.raises(cm.CompareMixedError, match=word):
            cm.approaches(bad)


def test_gaussian_mixed_vs_gee_explicit_refits_vs_statsmodels(r_session, tmp_path):
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    from statexplore.analysis import mixed

    df = _long().drop(index=np.random.default_rng(5).choice(200, 17, replace=False)).reset_index(drop=True)  # unbalanced
    ds = _ds(tmp_path, df)
    base = MixedSpec("y", "id", "t", predictors=["g"], interactions="none")
    src, _ = mixed.run(r_session, ds, base)
    assert src.status in (Status.OK, Status.WARNING), src.messages
    before = json.dumps(src.to_dict(), sort_keys=True, default=str)
    out = cm.run(r_session, ds, src, cm.spec_of(src))
    assert json.dumps(src.to_dict(), sort_keys=True, default=str) == before        # original unchanged
    fits, cmp = [r for r, _ in out[:-1]], out[-1][0]
    assert len(fits) == 4 and all(r.status in (Status.OK, Status.WARNING) for r in fits)
    assert len({r.id for r in fits} | {src.id, cmp.id}) == 6                        # every fit is a new result
    roster = _tab(cmp, "Approaches compared (exact roster)")
    assert roster.rows_sha256.nunique() == 1 and roster.n.tolist() == [183] * 5     # verified same rows
    crit = _tab(cmp, "Fit criteria (commensurate only)").set_index("approach")
    reml = crit.loc["Mixed model (REML, as fitted)"]
    assert reml.estimation == "REML" and pd.isna(reml.delta_AIC) and "REML likelihood" in reml.not_compared_reason
    ml = crit.loc["Mixed model (ML, explicit refit)"]
    mlm = smf.mixedlm("y ~ t + g", df, groups=df["id"]).fit(reml=False)
    assert ml.logLik == pytest.approx(mlm.llf, rel=1e-6) and "only ML likelihood" in ml.not_compared_reason
    gee_rows = crit[crit.estimation.str.startswith("GEE")]
    assert gee_rows.AIC.isna().all() and gee_rows.logLik.isna().all() and gee_rows.delta_QIC.notna().all()
    assert (gee_rows.delta_QIC == 0).sum() >= 1 and (gee_rows.delta_QIC >= 0).all(), gee_rows[["QIC", "delta_QIC"]]
    assert gee_rows.QIC.tolist() and (gee_rows.QIC - gee_rows.QIC.min()).tolist() == gee_rows.delta_QIC.tolist()
    side = _tab(cmp, "Fixed effects side by side")
    ind = side[side.approach == "GEE (independence working correlation)"].set_index("term")
    X = sm.add_constant(df[["t", "g"]])
    oracle = sm.GEE(df.y, X, groups=df.id, cov_struct=sm.cov_struct.Independence()).fit()
    assert ind.loc["t", "estimate"] == pytest.approx(oracle.params["t"], rel=1e-9)
    se_app = (ind.loc["g", "ci_high"] - ind.loc["g", "estimate"]) / 1.959963984540054
    assert se_app == pytest.approx(oracle.bse["g"], rel=1e-6)
    mlrow = side[side.approach == "Mixed model (ML, explicit refit)"].set_index("term")
    assert mlrow.loc["g", "estimate"] == pytest.approx(mlm.fe_params["g"], rel=1e-5)
    assert set(side.estimand) == {"conditional (subject-specific)", "marginal (population-average)"}
    assert cm.CAUTION in cmp.values["notes"] and cmp.values["comparison"]["selection"].startswith("none")
    cols = {c.lower() for t in cmp.tables for c in t.columns}
    assert not {"best", "rank", "winner", "selected"} & cols
    from statexplore.export.code_views import sensitivity_view
    from types import SimpleNamespace

    view = sensitivity_view(src, SimpleNamespace(results=[src, *fits, cmp]))
    assert view.available and view.text.count("# ====") == 4


def test_binary_mixed_vs_gee_runs_with_the_marginal_caution(r_session, tmp_path):
    from statexplore.analysis import mixed

    ds = _ds(tmp_path, _long(seed=3, n=60, binary=True), "bin.csv")
    base = MixedSpec("y", "id", "t", predictors=["g"], interactions="none", family="binomial")
    src, _ = mixed.run(r_session, ds, base)
    assert src.status in (Status.OK, Status.WARNING), src.messages
    out = cm.run(r_session, ds, src, cm.spec_of(src))
    cmp = out[-1][0]
    crit = _tab(cmp, "Fit criteria (commensurate only)")
    assert crit.delta_AIC.isna().all() and "logit link" in cmp.values["comparison"]["caution"]


def test_mixed_page_button_states_its_reason(qtbot):
    from statexplore.core.schema import AnalysisResult, EngineInfo
    from statexplore.gui.pages.mixed import MixedPage
    from statexplore.gui.state import AppState

    page = MixedPage(AppState())
    qtbot.addWidget(page)
    assert not page.approaches_btn.isEnabled()
    r = AnalysisResult(kind="mixed_model", title="m", engine=EngineInfo("R", "x"), script="",
                       inputs={"spec": MixedSpec("y", "id", "t", family="ordinal").to_dict()})
    page.current = r
    page._sync_approaches()
    assert not page.approaches_btn.isEnabled() and "ordinal" in page.approaches_btn.toolTip()
    r.inputs["spec"] = MixedSpec("y", "id", "t").to_dict()
    page._sync_approaches()
    assert page.approaches_btn.isEnabled()
