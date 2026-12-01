"""W1.07 B-01 assumption assessment (Milestone B annex B-01, capability X01).

Each assessment item is checked against an independent computation of its diagnostic (SciPy / statsmodels / own
formula: Shapiro-Wilk on the right quantity, Brown-Forsythe Levene, Koenker Breusch-Pagan n R^2, Bonferroni outlier
test, leverage, Cook's distance, Pearson dispersion, expected zeros) and against the declared status rule. Also: the
status vocabulary (unavailable vs not applicable vs not assessable), design knowledge never inferred from data,
native warnings carried, frozen table inventories kept, and a tampered status refused.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_result import TypedResultError, typed_record
from w103_util import errors, load, pf_keys, pinned, run, tab


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def items(rec, prefix):
    hits = [x for x in rec["assessment"] if x["check"].startswith(prefix)]
    assert hits, (prefix, [x["check"] for x in rec["assessment"]])
    return hits


def rule(p):
    return "review_recommended" if p < 0.05 else "no_detected_concern"


def test_paired_t_assesses_the_differences_and_states_design_knowledge(r_session, tmp_path):
    rng = np.random.default_rng(701)
    a = rng.normal(10, 2, 25)
    d = pd.DataFrame({"pre": a, "post": a + rng.exponential(1.0, 25)})
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"pre": "continuous", "post": "continuous"}), "t_paired",
                              {"first": ["post"], "second": ["pre"]})))
    (sw,) = items(rec, "Normality of the paired differences")
    o = st.shapiro(d.post - d.pre)
    assert sw["statistic"]["value"] == pytest.approx(o.statistic, rel=1e-6) and sw["p"] == pytest.approx(o.pvalue, rel=1e-5)
    assert sw["status"] == rule(o.pvalue) and sw["kind"] == "assumption" and "not show" in sw["limitations"][0]
    for x in items(rec, "Pairing") + items(rec, "Independence"):
        assert x["kind"] == "design_knowledge" and x["status"] == "not_assessable" and x["reason"]
    assert all(x["fit"] == rec["test_id"] for x in rec["assessment"])


@pytest.mark.parametrize("key", ["t_independent", "t_welch"])
def test_equal_variances_is_an_assumption_only_for_student(r_session, tmp_path, key):
    rng = np.random.default_rng(702)
    d = pd.DataFrame({"y": np.r_[rng.normal(0, 1, 20), rng.normal(0, 3, 20)], "g": ["a"] * 20 + ["b"] * 20})
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), key, {"dependent": ["y"], "group": ["g"]})))
    (lev,) = items(rec, "Equal variances")
    o = st.levene(d.y[d.g == "a"], d.y[d.g == "b"], center="median")
    assert lev["p"] == pytest.approx(o.pvalue, rel=1e-6)
    if key == "t_independent":
        assert lev["status"] == rule(o.pvalue) == "review_recommended"
    else:
        assert lev["status"] == "not_applicable" and "Welch" in lev["reason"]
    for g in ("a", "b"):
        (sw,) = items(rec, f"Normality within group {g}")
        assert sw["p"] == pytest.approx(st.shapiro(d.y[d.g == g]).pvalue, rel=1e-5)


def test_anova_residual_normality_new_table_or_supplement(r_session, tmp_path):
    from statsmodels.formula.api import ols

    rng = np.random.default_rng(703)
    d = pd.DataFrame({"a": np.repeat(["p", "q"], 24), "b": np.tile(["r", "s", "t"], 16)})
    d["y"] = rng.normal(0, 1, 48) ** 3 + (d.a == "q")
    ds = load(tmp_path, d, {"y": "continuous"})
    fac = ok(run(r_session, ds, "anova_factorial", {"dependent": ["y"], "factors": ["a", "b"]}))
    rows = tab(fac, "Assumption assessment")
    o = st.shapiro(ols("y ~ C(a) * C(b)", d).fit().resid)
    (r,) = [x for x in rows if x["check"] == "Residual normality"]
    assert r["p"] == pytest.approx(o.pvalue, rel=1e-5) and r["status"] == rule(o.pvalue) == "review_recommended"
    one = ok(run(r_session, ds, "anova_oneway", {"dependent": ["y"], "factors": ["a"]}))
    assert "Assumption assessment" not in [t.name for t in one.tables]          # ATA-003 inventory kept
    (x,) = items(typed_record(one), "Residual normality")
    assert x["p"] == pytest.approx(st.shapiro(ols("y ~ C(a)", d).fit().resid).pvalue, rel=1e-5)
    (lev,) = items(typed_record(one), "Equal variances")
    assert lev["p"] == pytest.approx(st.levene(d.y[d.a == "p"], d.y[d.a == "q"], center="median").pvalue, rel=1e-6)


def test_lm_breusch_pagan_outliers_leverage_against_own_formulas(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(704)
    n = 60
    d = pd.DataFrame({"x": rng.normal(0, 1, n), "z": rng.normal(0, 1, n)})
    d["y"] = 1 + d.x + rng.normal(0, 1, n) * (1 + np.abs(d.x))
    d.loc[5, "y"] += 8
    res = ok(run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "lm",
                 {"dependent": ["y"], "predictors": ["x", "z"]}))
    assert [t.name for t in res.tables][:3] == ["Coefficients", "Model fit", "Term tests (nested model comparison)"]
    assert "Assumption assessment" not in [t.name for t in res.tables]          # backward-compatible inventory
    rec = typed_record(res)
    X = sm.add_constant(d[["x", "z"]])
    fit = sm.OLS(d.y, X).fit()
    e2 = fit.resid ** 2
    aux = sm.OLS(e2, X).fit()
    bp = n * aux.rsquared                                         # Koenker studentized BP (PF016 convention), df = 2
    (h,) = items(rec, "Constant residual variance")
    assert h["statistic"]["value"] == pytest.approx(bp, rel=1e-8) and h["p"] == pytest.approx(st.chi2.sf(bp, 2), rel=1e-7)
    infl = fit.get_influence()
    rs = infl.resid_studentized_external
    bonf = min(1.0, n * 2 * st.t.sf(np.abs(rs).max(), n - 3 - 1))
    (o,) = items(rec, "Outlying observation")
    assert o["statistic"]["value"] == pytest.approx(np.abs(rs).max(), rel=1e-8) and o["p"] == pytest.approx(bonf, rel=1e-6)
    assert o["status"] == rule(bonf)
    (lv,) = items(rec, "Leverage")
    assert lv["value"] == pytest.approx(infl.hat_matrix_diag.max(), rel=1e-9) and lv["status"] == "no_detected_concern"
    (vif,) = items(rec, "Multicollinearity")
    assert vif["status"] == "no_detected_concern" and vif["value"] < 2


def test_lm_unit_leverage_is_a_serious_concern(r_session, tmp_path):
    rng = np.random.default_rng(705)
    d = pd.DataFrame({"x": rng.normal(0, 1, 12), "g": ["a"] * 6 + ["b"] * 5 + ["c"]})   # one row in level c: hat = 1
    d["y"] = d.x + rng.normal(0, 1, 12)
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "lm",
                              {"dependent": ["y"], "predictors": ["x", "g"]})))
    (lv,) = items(rec, "Leverage")
    assert lv["status"] == "serious_concern" and lv["value"] == pytest.approx(1.0)
    (ck,) = items(rec, "Influence")                     # Cook's distance of the hat = 1 row is undefined: skipped, not NaN
    assert ck["status"] in ("no_detected_concern", "review_recommended") and np.isfinite(ck["value"])
    assert any(x["kind"] == "native_warning" and "leverage 1" in x["check"] for x in rec["assessment"])


def test_repeated_measures_sphericity_pf021_and_two_levels_not_applicable(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF021", "rm.")
    w = pd.read_csv(pinned("PF019_031/SX002_Paired_Repeated.csv"))
    long = pd.DataFrame({"id": np.repeat(w.ID.to_numpy(), 3), "visit": np.tile(["1 Pre", "2 Post", "3 Followup"], len(w)),
                         "y": w[["Pre", "Post", "Followup"]].to_numpy().ravel()})
    rec = typed_record(ok(run(r_session, load(tmp_path, long, {"y": "continuous"}), "anova_rm",
                              {"dependent": ["y"], "id": ["id"], "within": ["visit"]})))
    (s,) = items(rec, "Sphericity: visit")
    assert s["p"] == pytest.approx(keys["rm.11"][0], rel=2e-6) and s["status"] == rule(keys["rm.11"][0])
    assert s["value"] == pytest.approx(keys["rm.7"][0], rel=2e-6)            # GG epsilon applied regardless
    two = long[long.visit != "3 Followup"]
    rec2 = typed_record(ok(run(r_session, load(tmp_path, two, {"y": "continuous"}, "two.csv"), "anova_rm",
                               {"dependent": ["y"], "id": ["id"], "within": ["visit"]})))
    (s2,) = items(rec2, "Sphericity: visit")
    assert s2["status"] == "not_applicable" and "two levels" in s2["reason"]


def test_logistic_separation_influence_and_native_warning(r_session, tmp_path):
    import statsmodels.api as sm

    d = pd.DataFrame({"x": np.repeat([0.0, 1.0], 12), "z": np.random.default_rng(706).normal(0, 1, 24)})
    d["y"] = d.x.astype(int)
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"x": "continuous", "z": "continuous"}), "logistic",
                              {"dependent": ["y"], "predictors": ["x", "z"]}, {"event": 1.0})))
    (sep,) = [x for x in rec["assessment"] if x["check"] == "Separation"]
    assert sep["status"] == "serious_concern"
    assert any(x["kind"] == "native_warning" and "Separation" in x["check"] for x in rec["assessment"])
    (lin,) = items(rec, "Linearity on the logit scale")
    assert lin["status"] == "unavailable" and lin["reason"]
    rng = np.random.default_rng(707)
    d2 = pd.DataFrame({"x": rng.normal(0, 1, 80)})
    d2["y"] = (rng.random(80) < 1 / (1 + np.exp(-d2.x))).astype(int)
    rec2 = typed_record(ok(run(r_session, load(tmp_path, d2, {"x": "continuous"}, "l2.csv"), "logistic",
                               {"dependent": ["y"], "predictors": ["x"]}, {"event": 1.0})))
    g = sm.GLM(d2.y, sm.add_constant(d2.x), family=sm.families.Binomial()).fit()
    (ck,) = items(rec2, "Influence")
    assert ck["value"] == pytest.approx(g.get_influence().cooks_distance[0].max(), rel=1e-6)
    assert [x for x in rec2["assessment"] if x["check"] == "Separation"][0]["status"] == "no_detected_concern"


@pytest.mark.parametrize("family", ["glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma"])
def test_count_and_gamma_assessment_rows(r_session, tmp_path, family):
    import statsmodels.api as sm

    rng = np.random.default_rng(708)
    n = 80
    d = pd.DataFrame({"x": rng.normal(0, 1, n)})
    mu = np.exp(0.5 + 0.4 * d.x)
    d["y"] = rng.negative_binomial(2, 2 / (2 + mu)) if family != "glm_gamma" else rng.gamma(2.0, mu / 2.0)
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), family,
                 {"dependent": ["y"], "predictors": ["x"]}))
    rows = {r["check"]: r for r in tab(res, "Assumption assessment")}
    if family == "glm_poisson":
        f = sm.GLM(d.y, sm.add_constant(d.x), family=sm.families.Poisson()).fit(tol=1e-12)
        x2 = f.pearson_chi2
        assert rows["Overdispersion"]["statistic"] == pytest.approx(x2, rel=1e-6)
        assert rows["Overdispersion"]["p"] == pytest.approx(st.chi2.sf(x2, n - 2), rel=1e-5)
        assert rows["Overdispersion"]["status"] == "review_recommended"              # NB data: real overdispersion
        p0 = np.exp(-f.fittedvalues)
        z = ((d.y == 0).sum() - p0.sum()) / np.sqrt((p0 * (1 - p0)).sum())
        assert rows["Excess zeros"]["statistic"] == pytest.approx(z, rel=1e-5)
    elif family == "glm_nb2":
        assert rows["Overdispersion"]["status"] == "not_applicable" and "Excess zeros" in rows
    elif family == "glm_quasipoisson":
        assert rows["Overdispersion"]["status"] == "not_applicable"
        assert rows["Excess zeros"]["status"] == "not_assessable"
    else:
        assert rows["Positive support"]["status"] == "no_detected_concern" and "eligibility" in rows["Positive support"]["rule"]


def test_unavailable_not_applicable_and_design_knowledge_are_distinct(r_session, tmp_path):
    rng = np.random.default_rng(709)
    d = pd.DataFrame({"a": rng.normal(0, 1, 30), "b": rng.normal(0, 1, 30)})
    d["y"] = d.a + rng.normal(0, 1, 30)
    ds = load(tmp_path, d, {c: "continuous" for c in d})
    h = typed_record(ok(run(r_session, ds, "lm_hierarchical", {"dependent": ["y"], "block1": ["a"], "block2": ["b"]})))
    assert {x["status"] for x in items(h, "Residual normality")} == {"unavailable"}
    p = typed_record(ok(run(r_session, ds, "cor_pair", {"x": ["a"], "y": ["y"]})))
    s = typed_record(ok(run(r_session, ds, "cor_pair", {"x": ["a"], "y": ["y"]}, {"method": "spearman"})))
    assert items(p, "Linearity")[0]["status"] == "unavailable" and items(s, "Linearity")[0]["status"] == "not_applicable"
    assert items(p, "Independence")[0]["kind"] == "design_knowledge"


def test_a_tampered_assessment_status_is_refused(r_session, tmp_path):
    rng = np.random.default_rng(710)
    d = pd.DataFrame({"y": rng.normal(0, 1, 30), "g": np.repeat(["a", "b", "c"], 10)})
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_oneway", {"dependent": ["y"], "factors": ["g"]}))
    bad = AnalysisResult.from_dict(res.to_dict())
    a = bad.values["supplement"]["assessment"]
    row = a[0] if isinstance(a, list) else a
    row["status"] = "review_recommended" if row["status"] == "no_detected_concern" else "no_detected_concern"
    with pytest.raises(TypedResultError, match="does not follow the p rule"):
        typed_record(bad)
