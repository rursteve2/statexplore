"""Typed records added after W1.02 / W1.06: cor_matrix (C15 / C16 matrix route), the conditional slopes of lm,
likert_sensitivity (legacy, typed), and typed effect records for the W1.03 rank / categorical tests and the W1.05
GLMs. Oracles: SciPy / statsmodels / own formulas and PF022 keys; never the application's own output."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core import registry as reg
from statexplore.core.schema import Status
from statexplore.core.typed_result import typed_record
from w103_util import errors, load, pf_keys, run


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def eff(rec, effect_id, hypothesis=None):
    hits = [e for e in rec["effects"] if e["effect_id"] == effect_id and (hypothesis is None or e["hypothesis"] == hypothesis)]
    assert len(hits) == 1, (effect_id, hypothesis, [(e["effect_id"], e["hypothesis"]) for e in rec["effects"]])
    return hits[0]


def hyp(rec, key):
    (h,) = [h for h in rec["hypotheses"] if h["key"] == key]
    return h


def test_cor_matrix_pairs_typed_against_scipy_with_pairwise_n(r_session, tmp_path):
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(801)
    n = 40
    d = pd.DataFrame({"a": rng.normal(0, 1, n), "b": rng.normal(0, 1, n), "c": rng.normal(0, 1, n)})
    d["b"] += 0.6 * d.a
    d.loc[:4, "a"] = np.nan
    d.loc[30:, "c"] = np.nan
    res = ok(run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "cor_matrix",
                 {"variables": ["a", "b", "c"]}, {"adjust": "holm"}))
    rec = typed_record(res)
    assert rec["config_id"] == "C15:cor_matrix:cfg1:method=pearson" and rec["sample"]["per_pair_n"]
    raw = []
    for u, v in itertools.combinations("abc", 2):
        m = d[[u, v]].dropna()
        r, p = st.pearsonr(m[u], m[v])
        h = hyp(rec, f"pair:{u} ~ {v}")
        assert h["n"] == len(m) and h["estimate"] == pytest.approx(r, rel=1e-9) and h["p_raw"] == pytest.approx(p, rel=1e-7)
        raw.append(p)
        e = eff(rec, "cor.pearson", f"pair:{u} ~ {v}")
        z = np.arctanh(r) + np.array([-1, 1]) * st.norm.ppf(0.975) / np.sqrt(len(m) - 3)
        assert (e["ci"]["low"], e["ci"]["high"]) == (pytest.approx(np.tanh(z[0]), rel=1e-9), pytest.approx(np.tanh(z[1]), rel=1e-9))
    for (u, v), pa in zip(itertools.combinations("abc", 2), multipletests(raw, method="holm")[1]):
        assert hyp(rec, f"pair:{u} ~ {v}")["p_adjusted"] == pytest.approx(pa, rel=1e-7)
    sp = typed_record(ok(run(r_session, load(tmp_path, d, {c: "continuous" for c in d}, "s.csv"), "cor_matrix",
                             {"variables": ["a", "b", "c"]}, {"method": "spearman"})))
    assert sp["capability_id"] == "C16" and all(e["ci"]["status"] == "unavailable" for e in sp["effects"])


def test_lm_conditional_slopes_typed_against_statsmodels(r_session, tmp_path):
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(802)
    n = 70
    d = pd.DataFrame({"x": rng.normal(0, 1, n), "m": rng.choice(["p", "q", "r"], n)})
    d["y"] = 1 + 0.5 * d.x + (d.m == "q") * 0.4 + (d.m == "r") * d.x * 0.9 + rng.normal(0, 1, n)
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "lm",
                 {"dependent": ["y"], "predictors": ["x", "m"]}, {"interactions": "two_way"}))
    rec = typed_record(res)
    fit = smf.ols("y ~ x * C(m)", d).fit()
    V = fit.cov_params()
    for lev in ("p", "q", "r"):
        L = pd.Series(0.0, index=fit.params.index)
        L["x"] = 1
        if lev != "p":
            L[f"x:C(m)[T.{lev}]"] = 1
        est, se = L @ fit.params, np.sqrt(L @ V @ L)
        h = hyp(rec, f"slope:x|m={lev}")
        assert h["estimate"] == pytest.approx(est, rel=1e-9) and h["se"] == pytest.approx(se, rel=1e-9)
        assert h["p_raw"] == pytest.approx(2 * st.t.sf(abs(est / se), fit.df_resid), rel=1e-7)
        e = eff(rec, "coef.conditional_slope", f"slope:x|m={lev}")
        assert e["ci"]["method_label"].startswith("unadjusted") and e["estimate"] == pytest.approx(est, rel=1e-9)


def test_likert_sensitivity_keeps_two_estimands_apart(r_session, tmp_path):
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(803)
    n = 90
    d = pd.DataFrame({"x": rng.normal(0, 1, n)})
    d["y"] = np.clip(np.round(3 + 0.8 * d.x + rng.normal(0, 1, n)), 1, 5).astype(int)
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "ordinal"}), "likert_sensitivity",
                              {"dependent": ["y"], "predictors": ["x"]})))
    assert rec["capability_id"].startswith("L") and rec["feature_status"] == "retained_legacy"
    g = eff(rec, "coef.ols", "gaussian:x")
    assert g["estimate"] == pytest.approx(smf.ols("y ~ x", d).fit().params["x"], rel=1e-9)
    o = eff(rec, "ratio.cumulative_or", "ordinal:x")
    assert o["estimate"] == pytest.approx(np.exp(hyp(rec, "ordinal:x")["estimate"]), rel=1e-12)
    assert g["ci"]["status"] == o["ci"]["status"] == "unavailable" and "comparison table" in g["ci"]["reason"]
    assert g["scale"] != o["scale"]


def test_rank_effects_typed_against_scipy(r_session, tmp_path):
    rng = np.random.default_rng(804)
    d = pd.DataFrame({"y": np.r_[rng.normal(0, 1, 15), rng.normal(0.8, 1, 18)], "g": ["a"] * 15 + ["b"] * 18})
    d["z"] = rng.normal(0, 1, 33)
    d["w"] = d.z + rng.normal(0.3, 1, 33)
    ds = load(tmp_path, d, {c: "continuous" for c in ("y", "z", "w")})
    mw = typed_record(ok(run(r_session, ds, "mann_whitney", {"dependent": ["y"], "group": ["g"]},
                             {"group1": "a", "group2": "b"})))
    u = st.mannwhitneyu(d.y[d.g == "a"], d.y[d.g == "b"]).statistic
    assert eff(mw, "rank.prob_superiority")["estimate"] == pytest.approx(u / (15 * 18), rel=1e-12)
    assert eff(mw, "rank.rank_biserial")["estimate"] == pytest.approx(2 * u / (15 * 18) - 1, rel=1e-12)
    assert eff(mw, "rank.rank_biserial")["ci"]["status"] == "unavailable"
    wp = typed_record(ok(run(r_session, ds, "wilcoxon_paired", {"first": ["w"], "second": ["z"]})))
    diff = d.w - d.z
    rk = st.rankdata(np.abs(diff))
    wplus, wminus = rk[diff > 0].sum(), rk[diff < 0].sum()
    assert eff(wp, "rank.matched_rank_biserial")["estimate"] == pytest.approx((wplus - wminus) / (wplus + wminus))
    assert hyp(wp, "test")["statistic"]["value"] == pytest.approx(wplus)
    g3 = pd.DataFrame({"y": np.tile([1.0, 2.0, 3.0, 4.0, 5.0], 3) + np.r_[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .01, 0, 0, 0, 0],
                       "g": np.repeat(["a", "b", "c"], 5)})
    kw = typed_record(ok(run(r_session, load(tmp_path, g3, {"y": "continuous"}, "kw.csv"), "kruskal_wallis",
                             {"dependent": ["y"], "group": ["g"]})))
    H = st.kruskal(*[g3.y[g3.g == k] for k in "abc"]).statistic
    e = eff(kw, "rank.epsilon2_kw")
    assert e["estimate"] == pytest.approx((H - 3 + 1) / (15 - 3), rel=1e-9, abs=1e-12) and e["estimate"] < 0
    assert any("not truncated" in x for x in e["notes"])
    fr = typed_record(ok(run(r_session, ds, "friedman", {"conditions": ["y", "z", "w"]})))
    Q = st.friedmanchisquare(d.y, d.z, d.w).statistic
    assert eff(fr, "rank.kendall_w")["estimate"] == pytest.approx(Q / (33 * 2), rel=1e-9)


def test_goodness_of_fit_cohen_w(r_session, tmp_path):
    d = pd.DataFrame({"c": ["x"] * 18 + ["y"] * 30 + ["z"] * 12})
    rec = typed_record(ok(run(r_session, load(tmp_path, d), "gof_chisq", {"variable": ["c"]}, {"probs": "0.25, 0.5, 0.25"})))
    x2 = st.chisquare([18, 30, 12], [15, 30, 15]).statistic
    assert eff(rec, "assoc.cohen_w")["estimate"] == pytest.approx(np.sqrt(x2 / 60), rel=1e-12)


def test_two_proportion_effects_match_pf022_and_zero_cell_reason(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF022")
    d = pd.DataFrame({"g": ["a"] * 60 + ["b"] * 60, "e": ["yes"] * 18 + ["no"] * 42 + ["yes"] * 9 + ["no"] * 51})
    rec = typed_record(ok(run(r_session, load(tmp_path, d), "prop_two", {"outcome": ["e"], "group": ["g"]},
                              {"event": "yes", "group1": "a", "group2": "b"})))
    rd = [e for e in rec["effects"] if e["effect_id"] == "diff.risk_difference"]
    wald = next(e for e in rd if e["ci"]["method_label"].startswith("Wald"))
    for i, v in ((1, wald["estimate"]), (3, wald["ci"]["low"]), (4, wald["ci"]["high"])):
        val, at, rt = keys[f"rd.{i}"]
        assert abs(v - val) <= at + rt * abs(val), (i, v, val)
    rr = eff(rec, "ratio.risk_ratio")
    for i, v in ((1, rr["estimate"]), (2, rr["ci"]["low"]), (3, rr["ci"]["high"])):
        val, at, rt = keys[f"rr.{i}"]
        assert abs(v - val) <= at + rt * abs(val)
    assert rr["ci"]["transformed"]["scale"] == "log"
    z = pd.DataFrame({"g": ["a"] * 20 + ["b"] * 20, "e": ["no"] * 20 + ["yes"] * 5 + ["no"] * 15})
    rec0 = typed_record(ok(run(r_session, load(tmp_path, z, name="z.csv"), "prop_two", {"outcome": ["e"], "group": ["g"]},
                               {"event": "yes", "group1": "a", "group2": "b"})))
    for eid in ("ratio.risk_ratio", "ratio.odds_ratio.woolf"):
        e = eff(rec0, eid)
        assert e["status"] == "nonestimable" and ("no events" in e["reason"] or "zero cell" in e["reason"])


@pytest.mark.parametrize("family", ["glm_poisson", "glm_gamma"])
def test_glm_ratio_effects_on_the_log_scale_against_statsmodels(r_session, tmp_path, family):
    import statsmodels.api as sm

    rng = np.random.default_rng(805)
    n = 70
    d = pd.DataFrame({"x": rng.normal(0, 1, n)})
    mu = np.exp(0.3 + 0.5 * d.x)
    d["y"] = rng.poisson(mu) if family == "glm_poisson" else rng.gamma(3.0, mu / 3.0)
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), family,
                              {"dependent": ["y"], "predictors": ["x"]})))
    fam = sm.families.Poisson() if family == "glm_poisson" else sm.families.Gamma(sm.families.links.Log())
    f = sm.GLM(d.y, sm.add_constant(d.x), family=fam).fit(tol=1e-13, scale="X2" if family == "glm_gamma" else None)
    e = eff(rec, "ratio.rate_ratio.glm" if family == "glm_poisson" else "ratio.mean_ratio.gamma")
    assert e["estimate"] == pytest.approx(np.exp(f.params["x"]), rel=2e-6) and e["null"] == 1.0
    tr = e["ci"]["transformed"]
    assert tr["high"] - tr["estimate"] == pytest.approx(tr["estimate"] - tr["low"], rel=1e-9)   # Wald: symmetric on log
    assert {x["check"] for x in rec["assessment"]} >= {"Convergence"}
    assert reg.capability(family).effects[0].ci_scale == "log"
