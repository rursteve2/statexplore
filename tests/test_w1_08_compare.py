"""W1.08 B-03: compare approaches from existing results, and Model Comparison's same-rows rule.

Oracles: SciPy (Student / Welch t, Mann-Whitney U), statsmodels (OLS, Poisson and NB2 likelihoods), pandas masks for
the common sample and its SHA-256 row identity. Real R throughout; the original result is checked byte for byte.
"""
from __future__ import annotations

import hashlib
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import compare_approaches as ca  # noqa: E402
from statexplore.analysis.approaches import GROUPS, check_registry  # noqa: E402
from statexplore.core import registry as reg  # noqa: E402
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
    return res


def _sha(mask: pd.Series) -> str:
    pos = [i + 1 for i, k in enumerate(mask.to_numpy()) if k]
    return hashlib.sha256(",".join(map(str, pos)).encode()).hexdigest()


def _tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def test_registry_lists_compatible_approaches():
    check_registry()
    labels = [a.label for a in reg.compatible_approaches("t_welch")]
    assert labels == ["Student t (pooled variance)", "Mann-Whitney U (rank based)", "Bootstrap difference in means"]
    assert reg.compatible_approaches("anova_factorial") == [] and not reg.allows("anova_factorial", "comparison")
    assert [a.options["method"] for a in reg.compatible_approaches("cor_pair", {"method": "kendall"})] == \
        ["pearson", "spearman"]
    assert reg.compatible_approaches("lm_robust", {"hc_type": "HC1"}) == []      # only the registered HC3 config
    with pytest.raises(reg.RegistryError):
        reg.compatible_approaches("t_trimmed")
    assert all(len(g.members) >= 2 for g in GROUPS)


@pytest.fixture
def two_groups(tmp_path):
    rng = np.random.default_rng(42)
    n = 70
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, 35), rng.normal(11, 3.5, 35)].round(4),
                       "g": ["a"] * 35 + ["b"] * 35, "x": rng.normal(0, 1, n).round(4)})
    df.loc[[2, 50], "y"] = np.nan
    return df, _load(tmp_path, df)


def test_common_sample_refits_keep_the_original_and_report_overlap(r_session, two_groups):
    from statexplore.core.derive import FilterSpec

    df, ds = two_groups
    src = _run(r_session, ds, "t_welch", dependent="y", group="g")
    before = json.dumps(src.to_dict(), sort_keys=True, default=str)
    ds.add_filter(FilterSpec("x", ">", -1.5))            # the data view changed after the original fit
    p = ca.plan(src, ds)
    assert [i.label for i in p.items] == [a.label for a in GROUPS[0].members]
    mw = next(i for i in p.items if i.approach.key == "mann_whitney")
    assert (mw.options["group1"], mw.options["group2"]) == ("a", "b") and not mw.refused
    out = ca.run(r_session, p)
    fits, cmp = out[:-1], out[-1][0]
    assert json.dumps(src.to_dict(), sort_keys=True, default=str) == before     # the original is untouched
    assert len(fits) == 4 and cmp.kind == "approach_comparison" and cmp.id not in {r.id for r, _ in fits}
    # the common sample, independently: rows passing the filter with y and g present
    keep = (df.x > -1.5) & df.y.notna() & df.g.notna()
    sha = _sha(keep)
    roster = _tab(cmp, "Approaches compared (exact roster)")
    assert roster.loc[0, "sample"] == "original (as recorded)" and roster.loc[0, "result_id"] == src.id
    assert (roster.rows_sha256[1:] == sha).all() and (roster.n[1:] == keep.sum()).all()
    assert cmp.values["comparison"]["common_rows_sha256"] == sha and cmp.n_used == keep.sum()
    assert cmp.values["comparison"]["selection"].startswith("none")
    ov = _tab(cmp, "Sample overlap and exclusions")
    orig = ov[ov["sample"] == "original result (as recorded)"].iloc[0]
    assert orig["n"] == src.n_used == 68 and not orig["same_rows_as_common"]
    assert pd.isna(orig["rows_in_common_sample"])           # not re-derivable: not computed, never guessed
    for r, _a in fits:                                      # the restriction is explicit in each fit
        assert any("is not missing" in f or "not missing" in f for f in r.inputs["filters"])
    d = df[keep]
    a, b = d.y[d.g == "a"].to_numpy(), d.y[d.g == "b"].to_numpy()
    side = _tab(cmp, "Estimates side by side")
    stud = side[(side.approach == "Student t (pooled variance)") & side.statistic_name.eq("t")].iloc[0]
    welch = side[(side.approach == "Welch t (unequal variances)") & side.statistic_name.eq("t")].iloc[0]
    assert stud.statistic == pytest.approx(st.ttest_ind(a, b).statistic, rel=1e-9)
    assert welch.statistic == pytest.approx(st.ttest_ind(a, b, equal_var=False).statistic, rel=1e-9)
    assert stud.estimate == pytest.approx(welch.estimate, rel=1e-12) == pytest.approx(a.mean() - b.mean(), rel=1e-9)
    mwrow = side[side.approach == "Mann-Whitney U (rank based)"]
    mw_p = mwrow.p.dropna().iloc[0]
    assert mw_p == pytest.approx(st.mannwhitneyu(a, b, method="exact").pvalue, rel=1e-9)   # untied, both groups < 50: exact (A-02)
    crit = _tab(cmp, "Fit criteria (commensurate likelihoods only)")
    assert crit.delta_AIC.isna().all() and crit.not_available_reason.str.contains("not a likelihood").all()
    cols = {c.lower() for t in cmp.tables for c in t.columns}
    assert not {"best", "rank", "winner", "selected"} & cols


def test_original_sample_mode_uses_own_complete_cases(r_session, two_groups):
    df, ds = two_groups
    src = _run(r_session, ds, "t_welch", dependent="y", group="g")
    out = ca.run(r_session, ca.plan(src, ds, [("t_welch", ()), ("t_independent", ())], mode="original"))
    cmp = out[-1][0]
    assert len(out) == 3 and all(not r.inputs["filters"] for r, _ in out[:-1])
    ov = _tab(cmp, "Sample overlap and exclusions")
    orig = ov[ov["sample"] == "original result (as recorded)"].iloc[0]
    assert orig["rows_in_common_sample"] == 68 and orig["rows_excluded_from_common_sample"] == 0
    assert _tab(cmp, "Approaches compared (exact roster)").rows_sha256.nunique() == 1   # unchanged data: same rows


def test_count_models_aic_only_between_ordinary_likelihoods(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(9)
    n = 150
    x = rng.normal(0, 1, n).round(4)
    mu = np.exp(0.5 + 0.4 * x)
    y = rng.negative_binomial(2, 2 / (2 + mu)).astype(float)
    ds = _load(tmp_path, pd.DataFrame({"y": y, "x": x}))
    src = _run(r_session, ds, "glm_poisson", dependent="y", predictors="x")
    cmp = ca.run(r_session, ca.plan(src, ds))[-1][0]
    crit = _tab(cmp, "Fit criteria (commensurate likelihoods only)").set_index("approach")
    X = sm.add_constant(x)
    pois = sm.GLM(y, X, family=sm.families.Poisson()).fit()
    nb = sm.NegativeBinomial(y, X).fit(method="newton", disp=0, maxiter=500)
    assert crit.loc["Poisson (log link)", "AIC"] == pytest.approx(pois.aic, rel=1e-9)
    assert crit.loc["Negative binomial NB2 (log link)", "AIC"] == pytest.approx(nb.aic, rel=1e-6)
    assert crit.loc["Negative binomial NB2 (log link)", "delta_AIC"] == 0 or \
        crit.loc["Poisson (log link)", "delta_AIC"] == 0
    assert crit.loc["Poisson (log link)", "delta_AIC"] == pytest.approx(pois.aic - min(pois.aic, nb.aic), abs=1e-4)
    q = crit.loc["Quasi-Poisson (log link)"]
    assert pd.isna(q.AIC) and pd.isna(q.delta_AIC) and "quasi" in q.not_available_reason
    assert "boundary" in next(t for t in cmp.tables if t.name.startswith("Fit criteria")).notes


def test_classical_and_robust_lm_share_coefficients_not_criteria(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(4)
    x = rng.normal(0, 1, 90).round(4)
    y = (1 + 0.7 * x + rng.normal(0, 1, 90) * (1 + np.abs(x))).round(4)
    ds = _load(tmp_path, pd.DataFrame({"y": y, "x": x}))
    src = _run(r_session, ds, "lm", dependent="y", predictors="x")
    cmp = ca.run(r_session, ca.plan(src, ds))[-1][0]
    side = _tab(cmp, "Estimates side by side")
    ols = sm.OLS(y, sm.add_constant(x)).fit()
    rob = ols.get_robustcov_results("HC3")
    cl = side[(side.approach == "OLS, classical SE") & (side.row == "x") & side.statistic_name.notna()].iloc[0]
    hc = side[(side.approach == "OLS, HC3 robust SE") & (side.row == "x")].iloc[0]
    assert cl.estimate == pytest.approx(hc.estimate, rel=1e-12) == pytest.approx(ols.params[1], rel=1e-9)
    assert hc.statistic == pytest.approx(rob.tvalues[1], rel=1e-8) and cl.statistic == pytest.approx(ols.tvalues[1], rel=1e-9)
    crit = _tab(cmp, "Fit criteria (commensurate likelihoods only)").set_index("approach")
    assert "same fitted model" in crit.loc["OLS, HC3 robust SE", "not_available_reason"]
    assert crit.loc["OLS, classical SE", "not_available_reason"] == "only one likelihood fit"


def test_sources_that_cannot_be_compared_are_refused_before_r(r_session, tmp_path, two_groups):
    df, ds = two_groups
    rng = np.random.default_rng(1)
    d2 = pd.DataFrame({"y": rng.normal(0, 1, 40), "x": rng.normal(0, 1, 40), "z": rng.normal(0, 1, 40)})
    ds2 = _load(tmp_path, d2, "nl.csv")
    nl = _run(r_session, ds2, "lm", dependent="y", predictors="x", nonlinear="z")
    with pytest.raises(ca.CompareError, match="different model"):
        ca.plan(nl, ds2)
    src = _run(r_session, ds, "t_welch", dependent="y", group="g")
    with pytest.raises(ca.CompareError, match="at least two"):
        ca.plan(src, ds, [("t_welch", ())])


@pytest.mark.r
def test_model_comparison_needs_the_same_rows_not_the_same_n(r_session, tmp_path):
    """Red on the pre-B-03 code: two models with EQUAL n but DIFFERENT rows got a nested F test and AIC differences
    (the check compared n only)."""
    from statexplore.analysis import comparison
    from statexplore.analysis.models import ModelSpec

    rng = np.random.default_rng(12)
    n = 120
    df = pd.DataFrame({"y": rng.normal(0, 1, n), "x": rng.normal(0, 1, n), "c": rng.normal(0, 1, n),
                       "s": rng.normal(0, 1, n)})
    df.loc[:9, "s"] = np.nan          # model a's sample variable: rows 1-10 out
    df.loc[10:19, "c"] = np.nan       # model b's term: rows 11-20 out -> both n = 110, different rows
    ds = _load(tmp_path, df)
    a = ModelSpec("y", [("x",)], "gaussian", label="a", sample_vars=["s"])
    b = ModelSpec("y", [("x",), ("c",)], "gaussian", label="b")
    res, _ = comparison.compare(r_session, ds, [a, b], common_sample=False)
    fit = _tab(res, "Model fit")
    assert fit.n.tolist() == [110, 110]
    assert not any(t.name.startswith("Nested") for t in res.tables)
    assert fit.delta_AIC.isna().all() and fit.delta_BIC.isna().all()
    assert res.status is Status.WARNING and any("same n but different rows" in m for m in res.messages)
    res2, _ = comparison.compare(r_session, ds, [a, b], common_sample=True)       # control: same rows -> tested
    assert any(t.name.startswith("Nested") for t in res2.tables) and not _tab(res2, "Model fit").delta_AIC.isna().any()


def test_builder_compare_action_reasons_and_late_results(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.core.project import Project
    from statexplore.core.schema import AnalysisResult, EngineInfo, Table
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    rng = np.random.default_rng(3)
    df = pd.DataFrame({"y": rng.normal(0, 1, 20).round(3), "g": ["a", "b"] * 10})
    ds = _load(tmp_path, df)
    state = AppState()
    state.settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    state.calls = []
    state.run_r = lambda fn, ok, err: state.calls.append((fn, ok, err))
    page = AnalysisBuilderPage(state)
    qtbot.addWidget(page)
    state.set_project(Project(ds))
    fact = AnalysisResult(kind="anova_factorial", title="F", engine=EngineInfo("R", "x"), script="", inputs={},
                          tables=[Table("T", ["a"], [[1]])])
    page._show(fact, {})
    assert not page.compare_btn.isEnabled() and "no compatible approaches" in page.compare_btn.toolTip()
    src = AnalysisResult(kind="t_welch", title="Welch", engine=EngineInfo("R", "x"), script="", status=Status.OK,
                         inputs={"variables": {"dependent": [{"name": "y"}], "group": [{"name": "g"}]},
                                 "options": {"alternative": "two.sided", "conf": 0.95}},
                         tables=[Table("T", ["a"], [[1]])], n_used=20)
    page._show(src, {})
    assert page.compare_btn.isEnabled()
    assert page.start_comparison(src, None, "common") and len(state.calls) == 1
    assert not page.start_comparison(src, None, "common") and len(state.calls) == 1  # pending: no 2nd submission
    page._compare()                                                                    # ignored while pending
    assert len(state.calls) == 1
    _fn, ok, _err = state.calls[0]
    state.set_project(Project(_load(tmp_path, df, "other.csv")))
    ok([(src, {})])
    assert state.project.results == []                                                # late: not recorded
