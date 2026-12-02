"""W1.08 B-05 (second part): result-specific key facts for the analyses beyond C01-C04, read from each result's own
tables and checked against independent oracles (SciPy / statsmodels / numpy). A fact exists only when the result holds
the value (no padding): removing a table removes its facts.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import reporting as rep  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402

F = rep.fmt_number


@pytest.fixture(scope="module")
def frame():
    rng = np.random.default_rng(11)
    n = 96
    g = rng.choice(["a", "b", "c"], n)
    df = pd.DataFrame({"y": (np.where(g == "c", 0.8, 0) + rng.normal(0, 1, n)).round(4), "x": rng.normal(0, 1, n).round(4),
                       "g": g, "h": rng.choice(["u", "v"], n), "b": rng.choice(["no", "yes"], n)})
    return df


@pytest.fixture
def ds(tmp_path, frame):
    from statexplore.core.importers import import_file

    p = tmp_path / "d.csv"
    frame.to_csv(p, index=False)
    d = import_file(p)
    for v in ("y", "x"):
        d.set_variable_field(v, "measure", "continuous")
    return d


def _facts(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    facts = rep.key_facts(rep.gather(res, None, ds))
    sec = rep.render(res, "beginner", "apa", dataset=ds).sections
    assert sec["Key facts (from this result)"] == "\n".join(f"- {x}" for x in facts)      # shown at every level
    return res, "\n".join(facts)


def test_oneway_anova_facts_vs_scipy(r_session, ds, frame):
    res, text = _facts(r_session, ds, "anova_oneway", dependent="y", factors="g")
    groups = [frame.y[frame.g == lv] for lv in ("a", "b", "c")]
    f = st.f_oneway(*groups)
    assert f"F(2, 93) = {F(f.statistic)}, {rep.fmt_p_text(f.pvalue)}" in text
    ss_b = sum(len(x) * (x.mean() - frame.y.mean()) ** 2 for x in groups)
    ss_t = ((frame.y - frame.y.mean()) ** 2).sum()
    assert f"eta2 = {F(ss_b / ss_t)}" in text
    assert "3 comparisons; p-values adjusted: holm" in text


def test_chi_square_facts_vs_scipy(r_session, ds, frame):
    _res, text = _facts(r_session, ds, "assoc_table", row="g", col="h")
    tab = pd.crosstab(frame.g, frame.h)
    chi2, p, dof, _ = st.chi2_contingency(tab, correction=False)
    v = np.sqrt(chi2 / (tab.to_numpy().sum() * (min(tab.shape) - 1)))
    assert f"statistic({dof}) = {F(chi2)}, {rep.fmt_p_text(p)}" in text and f"Cramer's V = {F(v)}" in text
    assert "Rows: g; columns: h." in text


def test_logistic_facts_vs_statsmodels(r_session, ds, frame):
    import statsmodels.api as sm

    _res, text = _facts(r_session, ds, "logistic", {"event": "yes"}, dependent="b", predictors="x")
    yb = (frame.b == "yes").astype(int)
    m = sm.Logit(yb, sm.add_constant(frame.x)).fit(disp=0, tol=1e-12)
    assert "Modelled event: b = yes." in text
    assert f"events = {yb.sum()}, non_events = {len(yb) - yb.sum()}" in text
    assert f"odds_ratio = {F(np.exp(m.params['x']))}" in text and f"AIC = {F(m.aic)}" in text
    assert f"z = {F(m.tvalues['x'])}" in text                     # the first test is the slope, not the intercept


def test_rank_tests_facts_vs_scipy(r_session, ds, frame):
    _res, text = _facts(r_session, ds, "kruskal_wallis", dependent="y", group="g")
    h = st.kruskal(*[frame.y[frame.g == lv] for lv in ("a", "b", "c")])
    eps = (h.statistic - 3 + 1) / (len(frame) - 3)
    assert f"H(2) = {F(h.statistic)}, {rep.fmt_p_text(h.pvalue)}" in text and f"epsilon_squared = {F(eps)}" in text
    counts = frame.g.value_counts()
    assert f"a n = {counts['a']}, b n = {counts['b']}, c n = {counts['c']}" in text
    _res, text = _facts(r_session, ds, "mann_whitney", {"group1": "u", "group2": "v"}, dependent="y", group="h")
    assert f"n1 = {(frame.h == 'u').sum()}, n2 = {(frame.h == 'v').sum()}" in text
    assert "Oriented u relative to v" in text and "method = " in text


def test_bootstrap_and_tost_facts_state_settings_and_decision(r_session, ds, frame):
    _res, text = _facts(r_session, ds, "boot_mean", {"boot_draws": 1000, "seed": 9}, dependent="y")
    assert "draws_requested = 1000" in text and "seed = 9" in text and "unit = rows" in text
    res, text = _facts(r_session, ds, "equivalence_tost", {"lower": -0.3, "upper": 0.6}, dependent="y")
    x = frame.y
    se = x.std(ddof=1) / np.sqrt(len(x))
    p_lo = st.t.sf((x.mean() + 0.3) / se, len(x) - 1)
    p_hi = st.t.cdf((x.mean() - 0.6) / se, len(x) - 1)
    assert f"lower_margin = {F(-0.3)}, upper_margin = {F(0.6)}" in text
    assert f"p_lower = {F(p_lo)}, p_upper = {F(p_hi)}" in text and "decision = " in text
    assert "context only" not in text.split("First test")[-1].split("\n")[0]   # never the 'no difference' t test


def test_mixed_model_facts(r_session, tmp_path):
    from statexplore.analysis import mixed
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(2)
    n, T = 30, 4
    df = pd.DataFrame({"id": np.repeat(np.arange(n), T), "t": np.tile(np.arange(T), n).astype(float)})
    df["y"] = (0.4 * df.t + np.repeat(rng.normal(0, 1, n), T) + rng.normal(0, 1, n * T)).round(4)
    p = tmp_path / "l.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("t", "y"):
        ds.set_variable_field(v, "measure", "continuous")
    gee = mixed.normalize_gee(mixed.MixedSpec("y", "id", "t", estimator="gee"))
    res, _ = mixed.run(r_session, ds, gee)
    text = "\n".join(rep.key_facts(rep.gather(res, None, ds)))
    assert "population-average" in text.lower() and f"participants = {n}" in text and "QIC = " in text


def test_no_padding_facts_follow_the_tables():
    from statexplore.core.schema import AnalysisResult, EngineInfo, Table

    fit = Table("Model fit", ["n", "R2", "AIC"], [[50, 0.25, 101.5]])
    coef = Table("Coefficients", ["term", "estimate", "ci_low", "ci_high", "t", "df", "p"],
                 [["(Intercept)", 1.0, 0.5, 1.5, 4.0, 48.0, 0.0002], ["x", 0.4, 0.1, 0.7, 2.6, 48.0, 0.012]])
    r = AnalysisResult(kind="lm", title="lm", engine=EngineInfo("R", "x"), script="", inputs={}, n_used=50,
                       tables=[coef, fit])
    facts = rep.key_facts(rep.gather(r))
    assert any(f.startswith("First test (Coefficients: x): t(48) = 2.600") for f in facts)
    assert "Model fit: AIC = 101.500" in facts and any("R2 = 0.250" in f for f in facts)
    r.tables = [coef]
    facts2 = rep.key_facts(rep.gather(r))
    assert not any("AIC" in f or "R2" in f for f in facts2) and len(facts2) == 1
    r.tables = []
    assert rep.key_facts(rep.gather(r)) == [] and "Key facts (from this result)" not in rep.render(r).sections
