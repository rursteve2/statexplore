"""W1.02 remainder (Milestone A C05-C12, C15-C17, C40-C42; owner decision A-01) with the W1.06 effect records.

Every expected value is independent of the application: archived Permanent Fixture keys (PF021 factorial / Welch /
repeated measures, PF026 / PF037 one-way effects, PF032 adjusted means, PF020 OLS predictions, PF023 correlations,
PF024 logit family) at the archive's own per-key tolerance, and statsmodels / SciPy / own-formula oracles for other
configurations and the adverse cases. Typed records are checked against the same oracles, never against the
application's own tables alone.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core import registry as reg
from statexplore.core.schema import Status
from statexplore.core.typed_result import typed_record
from w103_util import close, errors, load, pf_keys, pinned, run, tab

PF = "PF019_031/expected.csv"
SX001 = "PF019_031/SX001_Independent_Groups.csv"
SX002 = "PF019_031/SX002_Paired_Repeated.csv"
SX022 = "PF019_031/SX022_Factorial.csv"
SX022_SHA = "27cb78c94282daf43b9dee606eee48b37715e6a8da208ad72026be1917a3fd95"


def _pin_sx022():
    import hashlib

    from w103_util import A3
    p = A3 / SX022
    assert hashlib.sha256(p.read_bytes()).hexdigest() == SX022_SHA, "fixture bytes changed: SX022"
    return p


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def check(keys, key, got):
    value, atol, rtol = keys[key]
    assert close(got, value, atol, rtol), (key, got, value)


def eff(rec, effect_id, hypothesis=None):
    hits = [e for e in rec["effects"] if e["effect_id"] == effect_id and (hypothesis is None or e["hypothesis"] == hypothesis)]
    assert len(hits) == 1, (effect_id, hypothesis, [(e["effect_id"], e["hypothesis"]) for e in rec["effects"]])
    return hits[0]


def hyp(rec, key):
    hits = [h for h in rec["hypotheses"] if h["key"] == key]
    assert len(hits) == 1, (key, [h["key"] for h in rec["hypotheses"]])
    return hits[0]


def sx001(tmp_path):
    return load(tmp_path, pinned(SX001), {"Score": "continuous", "Stress": "continuous", "Age": "continuous"})


# ============================================================================================= C05 one-way ANOVA

def test_c05_eta2_omega2_and_eta2_interval_match_pf026_and_pf037(r_session, tmp_path):
    keys = pf_keys(PF, "PF026")
    res = ok(run(r_session, sx001(tmp_path), "anova_oneway", {"dependent": ["Score"], "factors": ["Group"]}))
    assert [t.name for t in res.tables] == ["ANOVA table", "Estimated marginal means: Group",
                                            "Pairwise comparisons: Group",
                                            "Levene's test (median-centred, across cells)"]   # ATA-003 inventory
    rec = typed_record(res)
    assert rec["config_id"] == "C05:anova_oneway:cfg1" and rec["feature_status"] == "implemented_unverified"
    eta = eff(rec, "var.eta2.oneway")
    check(keys, "anova.effects.1", eta["estimate"])
    check(keys, "anova.effects.2", eff(rec, "var.omega2.oneway")["estimate"])
    check(keys, "eta.ncf.lower", eta["ci"]["low"])
    check(keys, "eta.ncf.upper", eta["ci"]["high"])
    assert eta["ci"]["scale"] == "noncentral_f" and eta["ci"]["sides"] == "two.sided" and not eta["signed"]
    om = eff(rec, "var.omega2.oneway")
    assert om["ci"]["status"] == "unavailable" and "anchored" in om["ci"]["reason"]     # explicit reason, no interval
    pf037 = {r["key"]: float(r["expected"]) for r in __import__("w103_util").rows("PF032_041/accepted_comparisons.csv")
             if r["campaign"] == "PF037" and r["case"] == "effectsize_anova"}
    assert eta["estimate"] == pytest.approx(pf037["eta.1"], rel=2e-6)
    assert om["estimate"] == pytest.approx(pf037["omega.1"], rel=2e-6)


@pytest.mark.parametrize("conf", [0.9, 0.99])
def test_c05_eta2_interval_against_scipy_noncentral_f(r_session, tmp_path, conf):
    from scipy.optimize import brentq

    rng = np.random.default_rng(2101)
    g = np.repeat(["a", "b", "c", "d"], [7, 11, 9, 6])
    y = rng.normal(0, 1, len(g)) + np.select([g == "b", g == "d"], [0.8, -0.5], 0.0)
    res = ok(run(r_session, load(tmp_path, pd.DataFrame({"y": y, "g": g}), {"y": "continuous"}), "anova_oneway",
                 {"dependent": ["y"], "factors": ["g"]}, {"conf": conf}))
    e = eff(typed_record(res), "var.eta2.oneway")
    k, n = 4, len(g)
    F = st.f_oneway(*[y[g == lv] for lv in "abcd"]).statistic

    def bound(target):
        if st.f.cdf(F, k - 1, n - k) < target:
            return 0.0
        lam = brentq(lambda l: st.ncf.cdf(F, k - 1, n - k, l) - target, 1e-12, 50 + 20 * F * (k - 1), xtol=1e-12)
        return lam / (lam + n)
    assert e["ci"]["low"] == pytest.approx(bound(1 - (1 - conf) / 2), rel=1e-6, abs=1e-9)
    assert e["ci"]["high"] == pytest.approx(bound((1 - conf) / 2), rel=1e-6)
    assert e["ci"]["level"] == conf


def test_c05_negative_omega2_is_retained_and_labelled(r_session, tmp_path):
    g = np.repeat(["a", "b", "c"], 8)
    y = np.tile([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0], 3) + np.r_[np.zeros(8), np.zeros(8), np.full(8, 0.01)]
    res = ok(run(r_session, load(tmp_path, pd.DataFrame({"y": y, "g": g}), {"y": "continuous"}), "anova_oneway",
                 {"dependent": ["y"], "factors": ["g"]}))
    rec = typed_record(res)
    om = eff(rec, "var.omega2.oneway")
    ss_b = sum(8 * (y[g == lv].mean() - y.mean()) ** 2 for lv in "abc")
    ss_t = ((y - y.mean()) ** 2).sum()
    mse = (ss_t - ss_b) / (24 - 3)
    assert om["estimate"] == pytest.approx((ss_b - 2 * mse) / (ss_t + mse), rel=1e-9) and om["estimate"] < 0
    assert any("not truncated" in n for n in om["notes"])
    eta = eff(rec, "var.eta2.oneway")
    assert eta["ci"]["low"] == 0.0 and eta["estimate"] == pytest.approx(ss_b / ss_t, rel=1e-9)


def test_c05_zero_residual_variance_is_not_estimable_never_p_zero(r_session, tmp_path):
    df = pd.DataFrame({"y": [1.0, 1, 1, 2, 2, 2, 3, 3, 3], "g": list("aaabbbccc")})
    res = run(r_session, load(tmp_path, df, {"y": "continuous"}), "anova_oneway", {"dependent": ["y"], "factors": ["g"]})
    assert res.status is Status.FAILED and "Not estimable" in errors(res) and not res.tables
    rec = typed_record(res)
    assert rec["status"] == "nonestimable" and "residual variance is zero" in rec["unavailable_reason"]
    assert rec["hypotheses"] == [] and rec["effects"] == []


def test_c05_old_result_without_eta2_columns_is_read_by_its_own_version(r_session, tmp_path):
    from statexplore.core.schema import AnalysisResult

    res = ok(run(r_session, sx001(tmp_path), "anova_oneway", {"dependent": ["Score"], "factors": ["Group"]}))
    old = AnalysisResult.from_dict(res.to_dict())
    t = old.tables[0]
    keep = [i for i, c in enumerate(t.columns) if c not in ("eta2", "omega2", "SS_effect", "SS_total")]
    t.columns = [t.columns[i] for i in keep]
    t.rows = [[r[i] for i in keep] for r in t.rows]
    old.values.pop("supplement")
    rec = typed_record(old)
    assert rec["effect_version"] == 1
    assert {e["effect_id"] for e in rec["effects"]} == {"var.partial_eta2", "var.generalized_eta2", "diff.emm_pairwise"}


# ============================================================================================= C10 contrasts

@pytest.mark.parametrize("adjust,method", [("holm", "holm"), ("bonferroni", "bonferroni"), ("none", None)])
def test_c10_pairwise_contrasts_typed_against_pooled_t_oracle(r_session, tmp_path, adjust, method):
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(1010)
    sizes = {"a": 9, "b": 14, "c": 7, "d": 11}
    g = np.concatenate([[k] * n for k, n in sizes.items()])
    y = rng.normal(0, 1.3, len(g)) + np.select([g == "b", g == "c"], [1.0, -0.7], 0.0)
    res = ok(run(r_session, load(tmp_path, pd.DataFrame({"y": y, "g": g}), {"y": "continuous"}), "anova_oneway",
                 {"dependent": ["y"], "factors": ["g"]}, {"adjust": adjust, "conf": 0.9}))
    rec = typed_record(res)
    groups = {k: y[g == k] for k in sizes}
    df_e = len(y) - 4
    mse = sum(((v - v.mean()) ** 2).sum() for v in groups.values()) / df_e
    pairs = list(itertools.combinations("abcd", 2))
    raw = []
    for a, b in pairs:
        d = groups[a].mean() - groups[b].mean()
        se = np.sqrt(mse * (1 / sizes[a] + 1 / sizes[b]))
        h = hyp(rec, f"pair:g:{a} - {b}")
        assert h["estimate"] == pytest.approx(d, rel=1e-9) and h["statistic"]["value"] == pytest.approx(d / se, rel=1e-9)
        assert h["distribution"]["df"] == df_e and h["family"]["size"] == 6 and h["family"]["method"] == adjust
        raw.append(2 * st.t.sf(abs(d / se), df_e))
        e = eff(rec, "diff.emm_pairwise", f"pair:g:{a} - {b}")
        assert e["orientation"].startswith("earlier level minus later") and e["ci"]["level"] == 0.9
    adj = raw if method is None else multipletests(raw, method=method)[1]
    for (a, b), pr, pa in zip(pairs, raw, adj):
        h = hyp(rec, f"pair:g:{a} - {b}")
        assert h["p_adjusted"] == pytest.approx(pa, rel=1e-8)
        if adjust == "none":
            assert h["p_raw"] == pytest.approx(pr, rel=1e-8)
        else:                       # the stored table carries the adjusted p only: raw p is typed as not reported
            assert h["p_raw"] is None and "adjusted p only" in h["p_raw_status"]


# ============================================================================================= C06 Welch ANOVA

def test_c06_welch_omnibus_matches_pf021_and_is_typed(r_session, tmp_path):
    keys = pf_keys(PF, "PF021", "welch.")
    res = ok(run(r_session, sx001(tmp_path), "anova_welch", {"dependent": ["Score"], "factor": ["Group"]}))
    rec = typed_record(res)
    h = hyp(rec, "omnibus")
    check(keys, "welch.1", h["statistic"]["value"])
    check(keys, "welch.2", h["distribution"]["df"])
    check(keys, "welch.3", h["distribution"]["df2"])          # fractional df preserved
    check(keys, "welch.4", h["p_raw"])
    e = eff(rec, "var.eta2.welch_approx")
    assert e["ci"]["status"] == "retained_legacy" and "not an ordinary eta^2" in " ".join(
        reg.capability("anova_welch").effects[0].limitations)
    assert not [x for x in rec["effects"] if x["effect_id"].startswith("var.omega2")]     # no omega^2 from a Welch F
    fam = rec["families"][0]
    assert fam["size"] == 3 and fam["method"] == "holm"
    for x in rec["hypotheses"][1:]:
        assert x["log10_p"]["source"] == "direct log tail" and x["ci"]["adjustment"].startswith("unadjusted")


@pytest.mark.parametrize("case", ["zero_variance", "single_observation"])
def test_c06_welch_group_without_variance_is_not_estimable(r_session, tmp_path, case):
    y = [1.0, 2.5, 3.1, 4.0, 5.5, 4.4, 7.0, 7.0, 7.0] if case == "zero_variance" else [1.0, 2.5, 3.1, 4.0, 5.5, 4.4, 7.0]
    g = list("aaabbbccc")[:len(y)]
    res = run(r_session, load(tmp_path, pd.DataFrame({"y": y, "g": g}), {"y": "continuous"}), "anova_welch",
              {"dependent": ["y"], "factor": ["g"]})
    assert res.status is Status.FAILED and "Not estimable" in errors(res) and "c" in errors(res)
    assert typed_record(res)["status"] == "nonestimable"


# ============================================================================================= C07 factorial

def _sx022(tmp_path, scenario, order=("A", "B")):
    d = pd.read_csv(_pin_sx022())
    d = d[(d.scenario == scenario) & d.y.notna()][["y", *order]]
    return load(tmp_path, d, {"y": "continuous"}, name=f"{scenario}.csv")


@pytest.mark.parametrize("scenario", ["balanced", "unbalanced"])
@pytest.mark.parametrize("ss", ["1", "2", "3"])
def test_c07_ss_types_match_pf021(r_session, tmp_path, scenario, ss):
    keys = pf_keys(PF, "PF021", f"{scenario}.")
    res = ok(run(r_session, _sx022(tmp_path, scenario), "anova_factorial", {"dependent": ["y"], "factors": ["A", "B"]},
                 {"ss_type": ss}))
    rows = tab(res, "ANOVA table")
    assert [r["effect"] for r in rows] == ["A", "B", "A:B"]
    typ = {"1": "I", "2": "II", "3": "III"}[ss]
    for j, r in enumerate(rows, 1):
        check(keys, f"{scenario}.{typ}.{j}.1", r["F"] * r["MSE"] * r["df1"])      # SS = F x MSE x df1
        check(keys, f"{scenario}.{typ}.{j}.2", r["F"])
        check(keys, f"{scenario}.{typ}.{j}.3", r["p"])
        assert r["df2"] == keys[f"{scenario}.df"][0]
        sse = r["MSE"] * r["df2"]
        assert r["partial_eta2"] == pytest.approx(r["F"] * r["MSE"] * r["df1"] / (r["F"] * r["MSE"] * r["df1"] + sse),
                                                  rel=1e-9)
    rec = typed_record(res)
    assert rec["config_id"] == f"C07:anova_factorial:cfg1:ss_type={ss}"
    assert rec["estimand"]["quantity"].startswith({"1": "Type I", "2": "Type II", "3": "Type III"}[ss])
    assert hyp(rec, "term:A:B")["distribution"]["df"] == 2
    assert eff(rec, "var.partial_eta2", "term:A")["ci"]["status"] == "unavailable"


@pytest.mark.parametrize("scenario", ["balanced", "unbalanced"])
def test_c07_type1_is_order_sensitive_pf021_reverse(r_session, tmp_path, scenario):
    keys = pf_keys(PF, "PF021", f"{scenario}.reverse")
    res = ok(run(r_session, _sx022(tmp_path, scenario, ("B", "A")), "anova_factorial",
                 {"dependent": ["y"], "factors": ["B", "A"]}, {"ss_type": "1"}))
    rows = tab(res, "ANOVA table")
    assert [r["effect"] for r in rows][:2] == ["B", "A"]
    for j, r in enumerate(rows[:2], 1):
        check(keys, f"{scenario}.reverse.{j}", r["F"] * r["MSE"] * r["df1"])


@pytest.mark.parametrize("ss,typ", [("1", 1), ("2", 2), ("3", 3)])
def test_c07_three_factor_unbalanced_against_statsmodels(r_session, tmp_path, ss, typ):
    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    rng = np.random.default_rng(707)
    n = 90
    d = pd.DataFrame({"a": rng.choice(["a1", "a2"], n, p=[0.3, 0.7]), "b": rng.choice(["b1", "b2", "b3"], n),
                      "c": rng.choice(["c1", "c2"], n, p=[0.6, 0.4])})
    d["y"] = rng.normal(0, 1, n) + (d.a == "a2") * 0.8 + (d.b == "b3") * 0.5 + ((d.a == "a2") & (d.c == "c2")) * 0.9
    assert d.groupby(["a", "b", "c"]).size().min() > 0
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_factorial",
                 {"dependent": ["y"], "factors": ["a", "b", "c"]}, {"ss_type": ss}))
    fit = ols("y ~ C(a, Sum) * C(b, Sum) * C(c, Sum)", d).fit()
    oracle = sm.stats.anova_lm(fit, typ=typ)
    name = {"a": "C(a, Sum)", "b": "C(b, Sum)", "c": "C(c, Sum)"}
    for r in tab(res, "ANOVA table"):
        o = oracle.loc[":".join(name[x] for x in r["effect"].split(":"))]
        assert r["F"] == pytest.approx(o["F"], rel=1e-8), (typ, r["effect"])
        assert r["p"] == pytest.approx(o["PR(>F)"], rel=1e-7)


def test_c07_empty_cell_is_refused_as_not_estimable(r_session, tmp_path):
    d = pd.read_csv(_pin_sx022())
    d = d[(d.scenario == "empty_cell") & d.y.notna()][["y", "A", "B"]]
    assert d.groupby(["A", "B"]).size().reindex(pd.MultiIndex.from_product([["control", "treatment"],
                                                                            ["high", "low", "mid"]])).isna().any()
    for ss in ("1", "2", "3"):
        res = run(r_session, load(tmp_path, d, {"y": "continuous"}, name=f"e{ss}.csv"), "anova_factorial",
                  {"dependent": ["y"], "factors": ["A", "B"]}, {"ss_type": ss})
        assert res.status is Status.FAILED and not res.tables
        rec = typed_record(res)
        assert rec["status"] == "nonestimable" and "empty factor cell" in rec["unavailable_reason"]


def test_c07_perfect_fit_is_not_estimable(r_session, tmp_path):
    d = pd.DataFrame({"y": [1.0, 1, 2, 2, 3, 3, 4, 4], "a": list("ppppqqqq"), "b": list("rrssrrss")})
    res = run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_factorial",
              {"dependent": ["y"], "factors": ["a", "b"]}, {"ss_type": "2"})
    assert res.status is Status.FAILED and "Not estimable" in errors(res)
    assert typed_record(res)["status"] == "nonestimable"


def test_c07_undeclared_ss_type_is_refused_everywhere(tmp_path):
    with pytest.raises(reg.RegistryError):
        reg.configured("anova_factorial", {"ss_type": "4"})
    assert reg.configured("anova_factorial", {}).variant == "ss_type=3"      # Type III stays the default


# ============================================================================================= C08 ANCOVA

@pytest.mark.parametrize("weights", ["equal", "proportional"])
def test_c08_adjusted_means_and_contrast_match_pf032(r_session, tmp_path, weights):
    acc = {r["key"]: r for r in __import__("w103_util").rows("PF032_041/accepted_comparisons.csv")
           if r["campaign"] == "PF032" and r["case"] == "emmeans_equal_and_proportional"}

    def k(key):
        r = acc[f"{weights}.{key}"]
        return float(r["expected"]), float(r["atol"]), float(r["rtol"])
    d = pd.read_csv(_pin_sx022())
    d = d[(d.scenario == "unbalanced")][["y", "A", "B", "age"]].dropna()
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous", "age": "continuous"}), "ancova",
                 {"dependent": ["y"], "factors": ["A", "B"], "covariates": ["age"]}, {"emm_weights": weights}))
    rows = tab(res, "Estimated marginal means: A (adjusted for covariates)")
    assert [r["A"] for r in rows] == ["control", "treatment"]
    for i, r in enumerate(rows, 1):
        for key, col in (("means", "emmean"), ("SE", "SE"), ("lower", "lower.CL"), ("upper", "upper.CL")):
            v, a, rt = k(f"{key}.{i}")
            assert close(r[col], v, a, rt), (weights, key, i)
    (c,) = tab(res, "Pairwise comparisons: A")
    v, a, rt = k("contrast.1")
    assert c["contrast"] == "control - treatment" and close(-c["estimate"], v, a, rt)   # PF032: treatment - control
    v, a, rt = k("contrast.2")
    assert close(c["SE"], v, a, rt)
    rec = typed_record(res)
    assert rec["config_id"] == f"C08:ancova:cfg1:emm_weights={weights}" and rec["estimand"]["emm_weights"] == weights
    assert weights.upper() in rec["estimand"]["quantity"] or weights in rec["estimand"]["quantity"].lower()
    notes = next(t.notes for t in res.tables if t.name.startswith("Estimated marginal means: A"))
    assert "covariate means" in notes and weights in notes
    assert any(x["check"].startswith("Homogeneity of regression slopes") for x in rec["diagnostics"])


# ============================================================================================= C09 repeated measures

def test_c09_repeated_measures_match_pf021_and_type_the_corrections(r_session, tmp_path):
    keys = pf_keys(PF, "PF021", "rm.")
    w = pd.read_csv(pinned(SX002))
    long = pd.DataFrame({"id": np.repeat(w.ID.to_numpy(), 3), "visit": np.tile(["1 Pre", "2 Post", "3 Followup"], len(w)),
                         "y": w[["Pre", "Post", "Followup"]].to_numpy().ravel()})
    res = ok(run(r_session, load(tmp_path, long, {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["visit"]}))
    (wt,) = tab(res, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
    check(keys, "rm.3", wt["F"])
    assert (wt["df1"], wt["df2"]) == (keys["rm.4"][0], keys["rm.5"][0])
    check(keys, "rm.6", wt["p_uncorrected"])
    check(keys, "rm.7", wt["GG_epsilon"])
    check(keys, "rm.12", wt["p_GG"])
    (sph,) = tab(res, "Sphericity (Mauchly) and corrections")
    check(keys, "rm.9", sph["mauchly_W"])
    check(keys, "rm.11", sph["mauchly_p"])
    rec = typed_record(res)
    h = hyp(rec, "term:visit")
    assert h["correction"].startswith("Greenhouse-Geisser")
    assert h["p_raw"] == pytest.approx(keys["rm.12"][0], rel=2e-6)
    c = h["corrections"]
    assert c["uncorrected"]["df"] == [2, 238] and c["greenhouse_geisser"]["epsilon"] == pytest.approx(keys["rm.7"][0], rel=2e-6)
    assert rec["sample"]["unit"] == "participants" and rec["sample"]["n_used"] == 120
    assert any(x["check"].startswith("Mauchly") for x in rec["diagnostics"])


# ============================================================================================= C11 linear regression

def test_c11_mean_ci_and_prediction_interval_match_pf020(r_session, tmp_path):
    keys = pf_keys(PF, "PF020", "ols.")
    res = ok(run(r_session, sx001(tmp_path), "lm", {"dependent": ["Score"], "predictors": ["Stress", "Age"]},
                 {"predict_at": "Stress = -1, 0, 1; Age = 40, 50, 60"}))
    rows = tab(res, "Predictions: mean (confidence) and new-observation (prediction) intervals")
    assert [(r["Stress"], r["Age"]) for r in rows] == [(-1, 40), (0, 50), (1, 60)]
    for i, r in enumerate(rows, 1):
        check(keys, f"ols.fit.{i}", r["fit"])
        check(keys, f"ols.lwr.{i}", r["ci_low"])
        check(keys, f"ols.upr.{i}", r["ci_high"])
        check(keys, f"ols.pi.lwr.{i}", r["pi_low"])
        check(keys, f"ols.pi.upr.{i}", r["pi_high"])
    rec = typed_record(res)
    pr = rec["predictions"]["rows"]
    assert len(pr) == 3 and pr[0]["mean_ci"]["level"] == 0.95 and "new observation" in pr[0]["prediction_interval"]["type"]
    assert pr[1]["prediction_interval"]["low"] < pr[1]["mean_ci"]["low"]          # distinct quantities


def test_c11_typed_coefficients_and_intervals_against_statsmodels(r_session, tmp_path):
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(1111)
    n = 60
    d = pd.DataFrame({"x": rng.normal(0, 1, n), "grp": rng.choice(["a", "b", "c"], n)})
    d["y"] = 2 + 0.7 * d.x + (d.grp == "b") * 1.1 - (d.grp == "c") * 0.4 + rng.normal(0, 1, n)
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous", "x": "continuous"}), "lm",
                 {"dependent": ["y"], "predictors": ["x", "grp"]},
                 {"conf": 0.9, "predict_at": "x = -1, 0.5, 4; grp = a, c, b"}))
    rec = typed_record(res)
    fit = smf.ols("y ~ x + C(grp)", d).fit()
    ci = fit.conf_int(alpha=0.1)
    names = {"(Intercept)": "Intercept", "x": "x", "grp=b": "C(grp)[T.b]", "grp=c": "C(grp)[T.c]"}
    for term, sm in names.items():
        h = hyp(rec, f"coef:{term}")
        assert h["estimate"] == pytest.approx(fit.params[sm], rel=1e-9)
        assert h["se"] == pytest.approx(fit.bse[sm], rel=1e-9) and h["p_raw"] == pytest.approx(fit.pvalues[sm], rel=1e-7)
        assert h["distribution"]["df"] == fit.df_resid
        e = eff(rec, "coef.ols", f"coef:{term}")
        assert (e["ci"]["low"], e["ci"]["high"]) == (pytest.approx(ci.loc[sm, 0], rel=1e-9), pytest.approx(ci.loc[sm, 1], rel=1e-9))
    assert eff(rec, "var.r2")["estimate"] == pytest.approx(fit.rsquared, rel=1e-10)
    assert eff(rec, "var.adj_r2")["estimate"] == pytest.approx(fit.rsquared_adj, rel=1e-10)
    m = hyp(rec, "model")
    assert m["statistic"]["value"] == pytest.approx(fit.fvalue, rel=1e-9) and m["p_raw"] == pytest.approx(fit.f_pvalue, rel=1e-7)
    sb = eff(rec, "coef.std_beta", "coef:x")
    assert sb["ci"]["status"] == "unavailable" and "refit" in sb["ci"]["reason"]
    grid = pd.DataFrame({"x": [-1, 0.5, 4], "grp": ["a", "c", "b"]})
    sf = fit.get_prediction(grid).summary_frame(alpha=0.1)
    for r, (_, o) in zip(rec["predictions"]["rows"], sf.iterrows()):
        assert r["fit"] == pytest.approx(o["mean"], rel=1e-9)
        assert r["mean_ci"]["low"] == pytest.approx(o["mean_ci_lower"], rel=1e-9)
        assert r["prediction_interval"]["high"] == pytest.approx(o["obs_ci_upper"], rel=1e-9)
    assert [r["extrapolation"] for r in rec["predictions"]["rows"]] == [False, False, d.x.max() < 4]


@pytest.mark.parametrize("text,match", [("Stress -1", "must look like"), ("Nope = 1", "not a predictor"),
                                        ("Stress = 1, x", "needs numbers"), ("Stress = 1, 2; Age = 1, 2, 3", "same number"),
                                        ("Stress = 1; Stress = 2", "listed twice"), ("Stress = inf", "finite")])
def test_c11_malformed_prediction_points_are_refused_before_r(tmp_path, text, match):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import AnalysisInputError, run_analysis

    class NoR:
        def new_plot_path(self):
            return tmp_path / "p.png"

        def run(self, *a, **k):
            raise AssertionError("reached R")
    with pytest.raises(AnalysisInputError, match=match):
        run_analysis(NoR(), sx001(tmp_path), BY_KEY["lm"], {"dependent": ["Score"], "predictors": ["Stress", "Age"]},
                     {"predict_at": text})


def test_c11_perfect_fit_is_not_estimable_never_a_fake_p(r_session, tmp_path):
    x = np.arange(1.0, 9.0)
    d = pd.DataFrame({"y": 3 + 2 * x, "x": x})
    res = run(r_session, load(tmp_path, d, {"y": "continuous", "x": "continuous"}), "lm",
              {"dependent": ["y"], "predictors": ["x"]})
    assert res.status is Status.FAILED and "Not estimable" in errors(res) and not res.tables
    rec = typed_record(res)
    assert rec["status"] == "nonestimable" and rec["hypotheses"] == []


def test_c11_aliased_design_is_typed_nonestimable(r_session, tmp_path):
    rng = np.random.default_rng(1112)
    d = pd.DataFrame({"x": rng.normal(0, 1, 20)})
    d["x2"] = 2 * d.x
    d["y"] = d.x + rng.normal(0, 1, 20)
    res = run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "lm",
              {"dependent": ["y"], "predictors": ["x", "x2"]})
    assert res.status is Status.FAILED
    rec = typed_record(res)
    assert rec["status"] == "nonestimable" and "aliased" in rec["unavailable_reason"]


# ============================================================================================= C12 hierarchical

def test_c12_typed_steps_against_statsmodels(r_session, tmp_path):
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(1212)
    n = 50
    d = pd.DataFrame({"a": rng.normal(0, 1, n), "b": rng.normal(0, 1, n), "c": rng.normal(0, 1, n)})
    d["y"] = 0.5 * d.a + 0.3 * d.b + 0.2 * d.c + rng.normal(0, 1, n)
    res = ok(run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "lm_hierarchical",
                 {"dependent": ["y"], "block1": ["a"], "block2": ["b", "c"]}))
    rec = typed_record(res)
    m1, m2 = smf.ols("y ~ a", d).fit(), smf.ols("y ~ a + b + c", d).fit()
    rss0 = ((d.y - d.y.mean()) ** 2).sum()
    assert eff(rec, "var.delta_r2", "step:2")["estimate"] == pytest.approx(m2.rsquared - m1.rsquared, rel=1e-9)
    assert eff(rec, "var.partial_r2_step", "step:2")["estimate"] == pytest.approx((m1.ssr - m2.ssr) / m1.ssr, rel=1e-9)
    assert eff(rec, "f2.incremental", "step:2")["estimate"] == pytest.approx(
        (m2.rsquared - m1.rsquared) / (1 - m2.rsquared), rel=1e-9)
    assert eff(rec, "var.partial_r2_step", "step:1")["estimate"] == pytest.approx((rss0 - m1.ssr) / rss0, rel=1e-9)
    F = ((m1.ssr - m2.ssr) / 2) / (m2.ssr / m2.df_resid)
    h = hyp(rec, "step:2")
    assert h["statistic"]["value"] == pytest.approx(F, rel=1e-9) and h["distribution"]["df2"] == m2.df_resid
    assert h["log10_p"]["source"] == "direct log tail"
    assert h["log10_p"]["value"] == pytest.approx(np.log10(st.f.sf(F, 2, m2.df_resid)), rel=1e-8)


def test_c12_aliased_step_is_not_estimable(r_session, tmp_path):
    rng = np.random.default_rng(1213)
    d = pd.DataFrame({"a": rng.normal(0, 1, 30), "b": rng.normal(0, 1, 30)})
    d["c"] = d.a + d.b
    d["y"] = d.a + rng.normal(0, 1, 30)
    res = run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "lm_hierarchical",
              {"dependent": ["y"], "block1": ["a", "b"], "block2": ["c"]})
    assert res.status is Status.FAILED and "Not estimable: step 2" in errors(res)
    assert typed_record(res)["status"] == "nonestimable"


# ============================================================================================= C15-C18 correlations

def _sx001_ord(tmp_path):
    return load(tmp_path, pinned(SX001), {"Score": "continuous", "Stress": "continuous", "Age": "continuous",
                                          "OrdinalRating": "ordinal"})


def test_c15_c16_c18_typed_against_pf023(r_session, tmp_path):
    keys = pf_keys(PF, "PF023")
    ds = _sx001_ord(tmp_path)
    p = typed_record(ok(run(r_session, ds, "cor_pair", {"x": ["Stress"], "y": ["Score"]}, {"method": "pearson"})))
    assert p["capability_id"] == "C15" and p["config_id"] == "C15:cor_pair:cfg1:method=pearson"
    e = eff(p, "cor.pearson")
    check(keys, "pearson.1", e["estimate"])
    check(keys, "pearson.2", hyp(p, "association")["p_raw"])
    check(keys, "pearson.3", e["ci"]["low"])
    check(keys, "pearson.4", e["ci"]["high"])
    assert e["ci"]["scale"] == "fisher_z" and e["ci"]["transformed"]["estimate"] == pytest.approx(np.arctanh(e["estimate"]))
    s = typed_record(ok(run(r_session, ds, "cor_pair", {"x": ["Stress"], "y": ["OrdinalRating"]}, {"method": "spearman"})))
    assert s["capability_id"] == "C16"
    check(keys, "spearman.1", eff(s, "cor.spearman")["estimate"])
    check(keys, "spearman.2", hyp(s, "association")["p_raw"])
    assert eff(s, "cor.spearman")["ci"]["status"] == "unavailable" and "ties" in hyp(s, "association")["p_method"]
    k = typed_record(ok(run(r_session, ds, "cor_pair", {"x": ["Stress"], "y": ["OrdinalRating"]}, {"method": "kendall"})))
    assert k["capability_id"] == "C18" and hyp(k, "association")["statistic"]["name"] == "z"
    check(keys, "kendall.1", eff(k, "cor.kendall_tau_b")["estimate"])
    check(keys, "kendall.2", hyp(k, "association")["p_raw"])


def test_c15_perfect_correlation_has_no_interval_and_a_reason(r_session, tmp_path):
    d = pd.DataFrame({"x": np.arange(1.0, 11.0)})
    d["y"] = 5 - 2 * d.x
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "cor_pair",
                 {"x": ["x"], "y": ["y"]}))
    rec = typed_record(res)
    e = eff(rec, "cor.pearson")
    assert e["estimate"] == pytest.approx(-1.0) and e["ci"]["status"] == "unavailable" and "|r| = 1" in e["ci"]["reason"]
    assert hyp(rec, "association")["status"] == "degenerate"


def test_c17_partial_typed_against_pf023_with_df(r_session, tmp_path):
    keys = pf_keys(PF, "PF023", "partial.")
    res = ok(run(r_session, sx001(tmp_path), "cor_partial", {"x": ["Stress"], "y": ["Score"], "controls": ["Age"]}))
    (row,) = tab(res, "Partial correlation")
    rec = typed_record(res)
    h = hyp(rec, "association")
    check(keys, "partial.1", eff(rec, "cor.partial_pearson")["estimate"])
    check(keys, "partial.2", h["statistic"]["value"])
    check(keys, "partial.3", h["distribution"]["df"])
    check(keys, "partial.4", h["p_raw"])
    assert row["df"] == keys["partial.3"][0] == row["n"] - 3
    sp = typed_record(ok(run(r_session, _sx001_ord(tmp_path), "cor_partial",
                             {"x": ["Stress"], "y": ["OrdinalRating"], "controls": ["Age"]}, {"method": "spearman"})))
    e = eff(sp, "cor.partial_spearman")
    assert e["ci"]["status"] == "unavailable" and "C17" in e["ci"]["reason"]
    assert sp["config_id"] == "C17:cor_partial:cfg1:method=spearman"


@pytest.mark.parametrize("case", ["collinear_controls", "x_explained", "no_df"])
def test_c17_degenerate_controls_are_not_estimable(r_session, tmp_path, case):
    rng = np.random.default_rng(1717)
    n = 4 if case == "no_df" else 25
    d = pd.DataFrame({"z1": rng.normal(0, 1, n), "z2": rng.normal(0, 1, n), "y": rng.normal(0, 1, n)})
    d["x"] = rng.normal(0, 1, n) if case != "x_explained" else 1 + 2 * d.z1 - d.z2
    if case == "collinear_controls":
        d["z2"] = 3 * d.z1 + 1
    res = run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "cor_partial",
              {"x": ["x"], "y": ["y"], "controls": ["z1", "z2"]})
    assert res.status is Status.FAILED and "Not estimable" in errors(res), errors(res)
    assert typed_record(res)["status"] == "nonestimable"


# ============================================================================================= C40-C42 logit family

def _sx001_age10(tmp_path):
    d = pd.read_csv(pinned(SX001))
    d["age10"] = (d.Age - 50) / 10                      # PF024's own transformation of the archived input
    return load(tmp_path, d, {"Stress": "continuous", "age10": "continuous", "OrdinalRating": "ordinal",
                              "Score": "continuous", "Age": "continuous"}, name="sx001_age10.csv"), d


def test_c40_binary_logit_typed_against_pf024(r_session, tmp_path):
    keys = pf_keys(PF, "PF024", "binary.")
    ds, d = _sx001_age10(tmp_path)
    res = ok(run(r_session, ds, "logistic", {"dependent": ["Event"], "predictors": ["Stress", "age10"]},
                 {"event": 1.0}))
    assert [t.name for t in res.tables] == ["Coefficients", "Model fit", "Term tests (likelihood-ratio)",
                                            "Predicted probabilities"]                     # ATA-005 inventory kept
    rec = typed_record(res)
    for i, term in enumerate(["(Intercept)", "Stress", "age10"], 1):
        h = hyp(rec, f"coef:{term}")
        check(keys, f"binary.coef.{i}", h["estimate"])
        check(keys, f"binary.se.{i}", h["se"])
    check(keys, "binary.ic.2", rec["fit"]["metrics"]["AIC"]["value"])
    check(keys, "binary.ic.3", rec["fit"]["metrics"]["BIC"]["value"])
    assert rec["contrast"]["event"] == "1" and rec["contrast"]["reference"] == "0"
    assert rec["fit"]["or_ci_method"] == "profile likelihood" and rec["fit"]["separated_terms"] == []
    e = eff(rec, "ratio.or.logistic", "coef:Stress")
    assert e["estimate"] == pytest.approx(np.exp(hyp(rec, "coef:Stress")["estimate"]), rel=1e-12)
    assert e["ci"]["transformed"]["low"] == pytest.approx(np.log(e["ci"]["low"]), rel=1e-12) and e["null"] == 1.0
    lo, hi = _profile_ci(d, "Stress", 0.95)                  # independent profile-likelihood oracle (statsmodels)
    assert (e["ci"]["low"], e["ci"]["high"]) == (pytest.approx(np.exp(lo), rel=2e-4), pytest.approx(np.exp(hi), rel=2e-4))
    assert not [x for x in rec["effects"] if x["hypothesis"] == "coef:(Intercept)"]   # an intercept is no ratio effect


def _profile_ci(d, term, conf):
    import statsmodels.api as sm
    from scipy.optimize import brentq

    X = sm.add_constant(d[["Stress", "age10"]])
    y = d.Event
    full = sm.GLM(y, X, family=sm.families.Binomial()).fit(tol=1e-12)
    crit = st.chi2.ppf(conf, 1)
    rest = X.drop(columns=[term])

    def dev(b):
        return sm.GLM(y, rest, family=sm.families.Binomial(), offset=b * X[term]).fit(tol=1e-12).deviance - full.deviance - crit
    b, se = full.params[term], full.bse[term]
    return brentq(dev, b - 6 * se, b, xtol=1e-12), brentq(dev, b, b + 6 * se, xtol=1e-12)


def test_c40_separated_term_is_typed_not_estimable(r_session, tmp_path):
    rng = np.random.default_rng(4040)
    d = pd.DataFrame({"x": np.repeat([0.0, 1.0], 12), "z": rng.normal(0, 1, 24)})
    d["y"] = d.x.astype(int)                                   # PF040 complete separation: infinite positive slope
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "z": "continuous"}), "logistic",
                 {"dependent": ["y"], "predictors": ["x", "z"]}, {"event": 1.0}))
    assert res.status is Status.WARNING and "Separation" in errors(res)
    rec = typed_record(res)
    sep = rec["fit"]["separated_terms"]                      # detectseparation's own verdict (LP recession directions)
    assert "x" in sep and rec["fit"]["separation"] is True
    for term in sep:
        h = hyp(rec, f"coef:{term}")
        assert h["status"] == "nonestimable" and h["p_raw"] is None and h["estimate"] is None
        if term != "(Intercept)":
            e = eff(rec, "ratio.or.logistic", f"coef:{term}")
            assert e["status"] == "nonestimable" and e["estimate"] is None and "infinite" in e["reason"]
    (row,) = [r for r in tab(res, "Coefficients") if r["term"] == "x"]
    assert row["odds_ratio"] > 1e3          # the table still shows the diverged numbers (flagged); the typed record never


def test_c41_ordinal_typed_against_pf024_and_probabilities(r_session, tmp_path):
    keys = pf_keys(PF, "PF024", "ordinal.")
    ds, d = _sx001_age10(tmp_path)
    res = ok(run(r_session, ds, "ordinal_reg", {"dependent": ["OrdinalRating"], "predictors": ["Stress", "age10"]}))
    rec = typed_record(res)
    b = [hyp(rec, f"coef:{t}")["estimate"] for t in ("Stress", "age10")]
    for i, v in enumerate(b, 1):
        check(keys, f"ordinal.coef.{i}", v)
    th = [x["estimate"] for x in rec["contrast"]["thresholds"]]
    for i, v in enumerate(th, 1):
        check(keys, f"ordinal.thresholds.{i}", v)
    check(keys, "ordinal.ll", rec["fit"]["metrics"]["logLik"])
    assert rec["estimand"]["model"] == "logit P(Y <= j) = theta_j - x'B"
    e = eff(rec, "ratio.cumulative_or", "coef:Stress")
    assert e["estimate"] == pytest.approx(np.exp(b[0]), rel=1e-12) and e["ci"]["scale"] == "log"
    pr = rec["predictions"]
    assert pr["categories"] == ["1", "2", "3", "4", "5"]
    grid = np.linspace(d.Stress.min(), d.Stress.max(), 5)
    eta = np.array(b) @ np.vstack([grid, np.full(5, d.age10.mean())])
    thr = np.array([keys[f"ordinal.thresholds.{i}"][0] for i in range(1, 5)])
    bb = np.array([keys["ordinal.coef.1"][0], keys["ordinal.coef.2"][0]])
    eta = bb @ np.vstack([grid, np.full(5, d.age10.mean())])
    cum = 1 / (1 + np.exp(-(thr[None, :] - eta[:, None])))
    want = np.diff(np.c_[np.zeros(5), cum, np.ones(5)], axis=1)
    for row, w in zip(pr["rows"], want):
        assert list(row["probabilities"].values()) == pytest.approx(list(w), rel=5e-4, abs=1e-6)
        assert sum(row["probabilities"].values()) == pytest.approx(1.0, abs=1e-9)


def test_c42_multinomial_typed_against_pf024_and_reference_orientation(r_session, tmp_path):
    keys = pf_keys(PF, "PF024", "multi.")
    ds, d = _sx001_age10(tmp_path)
    res = ok(run(r_session, ds, "multinom_reg", {"dependent": ["Group"], "predictors": ["Stress", "age10"]}))
    rec = typed_record(res)
    assert rec["contrast"]["reference_category"] == "Control"
    i = 0
    for cat in ("Education", "Simulation"):
        for term in ("(Intercept)", "Stress", "age10"):
            i += 1
            check(keys, f"multi.coef.{i}", hyp(rec, f"coef:{cat}:{term}")["estimate"])
    check(keys, "multi.ic.1", rec["fit"]["metrics"]["logLik"])
    check(keys, "multi.ic.2", rec["fit"]["metrics"]["AIC"]["value"])
    check(keys, "multi.ic.3", rec["fit"]["metrics"]["BIC"]["value"])
    B = np.array([[keys[f"multi.coef.{3 * c + j}"][0] for j in (1, 2, 3)] for c in (0, 1)])
    grid = np.linspace(d.Stress.min(), d.Stress.max(), 5)
    X = np.c_[np.ones(5), grid, np.full(5, d.age10.mean())]
    ex = np.exp(X @ B.T)
    want = np.c_[np.ones(5), ex] / (1 + ex.sum(axis=1))[:, None]
    for row, w in zip(rec["predictions"]["rows"], want):
        assert [row["probabilities"][c] for c in ("Control", "Education", "Simulation")] == pytest.approx(list(w), rel=5e-4)
    e = eff(rec, "ratio.rrr.multinomial", "coef:Education:Stress")
    assert e["ci"]["transformed"]["estimate"] == pytest.approx(hyp(rec, "coef:Education:Stress")["estimate"], rel=1e-12)
    rec2 = typed_record(ok(run(r_session, ds, "multinom_reg", {"dependent": ["Group"], "predictors": ["Stress", "age10"]},
                               {"reference": "Education"})))
    assert rec2["contrast"]["reference_category"] == "Education"
    assert hyp(rec2, "coef:Control:Stress")["estimate"] == pytest.approx(-hyp(rec, "coef:Education:Stress")["estimate"],
                                                                         rel=1e-4)      # reversed reference flips B
