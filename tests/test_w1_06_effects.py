"""W1.06 standardized effect library (Milestone A section 7, D06, X03; owner decision A-06).

Library invariants (no R) and effect records produced through real analyses, checked against independent oracles
(SciPy noncentral t / own formulas): signed direction under reversed coding, small n (Hedges' J undefined), constant
data, negative unbiased estimates, ratio intervals on the log scale, Fisher-z intervals, explicit reasons for every
unavailable interval and the versioned reader for historical effects.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core import effects as fx
from statexplore.core import registry as reg
from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_result import TypedResultError, typed_record
from w103_util import errors, load, run

E = fx.EFFECTS


# ------------------------------------------------------------------------------------------------ library (no R)

def test_every_registry_effect_is_a_library_entry_with_complete_contract():
    for cap in reg.registry().values():
        for e in cap.effects:
            assert e.effect_id in E and E[e.effect_id] == e, (cap.production_key, e.measure)
    for e in E.values():
        assert e.estimand, e.effect_id
        assert e.denominator and e.orientation and e.hypothesis and e.scale and e.ci_method, e.effect_id
        assert e.ci_scale in fx.CI_SCALES
        if e.ci_status not in (fx.FeatureStatus.IMPLEMENTED_UNVERIFIED, fx.FeatureStatus.VERIFIED_SUPPORTED,
                               fx.FeatureStatus.RETAINED_LEGACY):
            assert e.ci_reason, e.effect_id                       # an interval not offered always says why
        assert e.ci_status is not fx.FeatureStatus.VERIFIED_SUPPORTED   # nothing verified before the W1.10 gate
        if e.scale == "ratio":                                  # an offered ratio interval lives on the log scale
            assert e.null == 1.0 and e.ci_scale in (("log",) if not e.ci_reason else ("log", "none")), e.effect_id
        if not e.signed:
            assert e.orientation == "nondirectional"
        text = " ".join((e.estimand, e.hypothesis, *e.limitations)).lower()
        assert not any(w in text for w in ("small effect", "medium effect", "large effect"))


def test_welch_and_repeated_effects_are_not_a_universal_d_from_t():
    pooled, unpooled, dz = E["smd.d.pooled"], E["smd.d.unpooled"], E["smd.dz.paired"]
    assert len({pooled.denominator, unpooled.denominator, dz.denominator}) == 3
    assert unpooled.ci_status is fx.FeatureStatus.PROPOSED and "C03" in unpooled.ci_reason
    assert reg.capability("t_welch").effects == (E["smd.d.unpooled"], E["smd.g.unpooled"])
    assert reg.capability("t_paired").effects == (E["smd.dz.paired"],)
    for key in ("anova_rm", "anova_mixed"):                  # repeated designs: term effects bound to the error stratum
        assert {e.effect_id for e in reg.capability(key).effects} >= {"var.partial_eta2", "var.generalized_eta2"}


def test_unsupported_interval_without_reason_cannot_be_declared():
    with pytest.raises(fx.EffectError, match="needs a reason"):
        fx.EffectDef("x", "x", "x", "nondirectional", "none", fx.FeatureStatus.UNSUPPORTED, effect_id="test.x")
    with pytest.raises(fx.EffectError, match="null 1"):
        fx.EffectDef("r", "r", "r", "x", "Wald", fx.FeatureStatus.IMPLEMENTED_UNVERIFIED, effect_id="test.r",
                     scale="ratio", null=0.0, ci_scale="log")


def test_negative_unbiased_estimate_is_retained_not_truncated():
    rec = fx.typed_effect(E["var.omega2.oneway"], -0.031, level=0.95)
    assert rec["estimate"] == -0.031 and rec["status"] == "ok" and "not truncated" in rec["notes"][0]
    assert rec["ci"]["status"] == "unavailable" and rec["ci"]["reason"]
    with pytest.raises(fx.EffectError, match="below its lower bound"):          # eta^2 can never be negative
        fx.typed_effect(E["var.eta2.oneway"], -0.01, level=0.95)
    adj = fx.typed_effect(E["var.adj_r2"], -0.2, level=0.95)
    assert adj["estimate"] == -0.2


def test_ratio_interval_is_carried_on_the_log_scale():
    rec = fx.typed_effect(E["ratio.or.logistic"], 2.0, 1.25, 3.2, level=0.95, method_label="profile likelihood")
    tr = rec["ci"]["transformed"]
    assert tr["scale"] == "log" and tr["estimate"] == pytest.approx(math.log(2.0))
    assert (tr["low"], tr["high"]) == (pytest.approx(math.log(1.25)), pytest.approx(math.log(3.2)))
    assert rec["null"] == 1.0
    for bad in ((0.0, None, None), (-1.0, None, None)):
        with pytest.raises(fx.EffectError):
            fx.typed_effect(E["ratio.or.logistic"], *bad, level=0.95)
    with pytest.raises(fx.EffectError, match="does not contain"):                # e.g. bounds of another term
        fx.typed_effect(E["ratio.or.logistic"], 2.0, 2.5, 3.0, level=0.95)


def test_fisher_z_interval_and_perfect_correlation_reason():
    r, n = 0.42, 30
    lo, hi = np.tanh(np.arctanh(r) + np.array([-1, 1]) * st.norm.ppf(0.975) / np.sqrt(n - 3))
    rec = fx.typed_effect(E["cor.pearson"], r, lo, hi, level=0.95)
    assert rec["ci"]["transformed"]["estimate"] == pytest.approx(np.arctanh(r))
    assert rec["ci"]["transformed"]["high"] - rec["ci"]["transformed"]["estimate"] == pytest.approx(
        st.norm.ppf(0.975) / np.sqrt(n - 3))
    one = fx.typed_effect(E["cor.pearson"], 1.0, level=0.95, ci_reason="|r| = 1: no interval")
    assert one["ci"]["status"] == "unavailable" and one["ci"]["reason"] == "|r| = 1: no interval"
    sp = fx.typed_effect(E["cor.spearman"], 0.3, level=0.95)
    assert sp["ci"]["status"] == "unavailable" and "C16" in sp["ci"]["reason"]


def test_missing_estimate_is_nonestimable_with_reason():
    rec = fx.typed_effect(E["smd.g.one_sample"], None, level=0.95, reason="Hedges' J undefined at df <= 1")
    assert rec["status"] == "nonestimable" and rec["reason"].startswith("Hedges") and rec["ci"]["low"] is None
    with pytest.raises(fx.EffectError, match="not finite"):
        fx.typed_effect(E["smd.d.one_sample"], float("inf"), level=0.95)


def test_historical_reader_keeps_the_old_definition():
    old = fx.historical_def("smd.d.pooled", "t_independent", 1)
    assert old.ci_method == fx.LEGACY_D_G_CI and old.ci_status is fx.FeatureStatus.UNSUPPORTED and old.version == 0
    rec = fx.typed_effect(old, 0.5, 0.1, 0.9, level=0.95)
    assert rec["ci"]["status"] == "unsupported" and rec["ci"]["low"] == 0.1 and "W0-D14" in rec["ci"]["reason"]
    assert fx.historical_def("var.partial_eta2", "anova_oneway", 1) == E["var.partial_eta2"]
    with pytest.raises(fx.EffectError):
        fx.historical_def("var.eta2.oneway", "anova_oneway", 1)      # eta^2 did not exist in that version


# ------------------------------------------------------------------------------------------------ through R

def _nct_ci(t, df, conf):
    from scipy.optimize import brentq

    f = lambda nc, p: st.nct.cdf(t, df, nc) - p          # noqa: E731
    return [brentq(f, t - 10, t + 10, args=(p,), xtol=1e-12) for p in (1 - (1 - conf) / 2, (1 - conf) / 2)]


def test_d_and_g_sign_follow_the_group_order(r_session, tmp_path):
    rng = np.random.default_rng(606)
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, 12), rng.normal(12, 2, 15)], "g": ["a"] * 12 + ["b"] * 15})
    ds = load(tmp_path, df, {"y": "continuous"})
    recs = {}
    for ref in ("a", "b"):
        ds.set_variable_field("g", "reference_level", ref)
        res = run(r_session, ds, "t_independent", {"dependent": ["y"], "group": ["g"]})
        assert res.status in (Status.OK, Status.WARNING), errors(res)
        recs[ref] = typed_record(res)
    first = recs["a"]["contrast"]["first"]
    d = {k: next(e for e in r["effects"] if e["effect_id"] == "smd.d.pooled") for k, r in recs.items()}
    assert d["a"]["estimate"] == pytest.approx(-d["b"]["estimate"], rel=1e-12)     # reversed coding flips the sign
    assert d["a"]["ci"]["low"] == pytest.approx(-d["b"]["ci"]["high"], rel=1e-9)
    a, b = df.y[df.g == "a"].to_numpy(), df.y[df.g == "b"].to_numpy()
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    want = (a.mean() - b.mean()) / sp if first == "a" else (b.mean() - a.mean()) / sp
    assert d["a"]["estimate"] == pytest.approx(want, rel=1e-10)
    hn = np.sqrt(1 / len(a) + 1 / len(b))
    lo, hi = _nct_ci(want / hn, len(a) + len(b) - 2, 0.95)
    assert (d["a"]["ci"]["low"], d["a"]["ci"]["high"]) == (pytest.approx(lo * hn, rel=1e-7), pytest.approx(hi * hn, rel=1e-7))


def test_pooled_g_at_df_one_is_not_estimable_with_reason(r_session, tmp_path):
    df = pd.DataFrame({"y": [1.0, 2.0, 4.5], "g": ["a", "b", "b"]})          # n1 + n2 - 2 = 1: Hedges' J undefined
    res = run(r_session, load(tmp_path, df, {"y": "continuous"}), "t_independent", {"dependent": ["y"], "group": ["g"]})
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    rec = typed_record(res)
    g = next(e for e in rec["effects"] if e["effect_id"] == "smd.g.pooled")
    d = next(e for e in rec["effects"] if e["effect_id"] == "smd.d.pooled")
    assert g["status"] == "nonestimable" and "J is undefined" in g["reason"] and g["ci"]["low"] is None
    sp = math.sqrt(((2.0 - 3.25) ** 2 + (4.5 - 3.25) ** 2) / 1)            # pooled SD from within-group SS
    assert d["estimate"] == pytest.approx((1.0 - 3.25) / sp, rel=1e-12) and d["status"] == "ok"


def test_constant_differences_are_nonestimable_no_effect_reported(r_session, tmp_path):
    df = pd.DataFrame({"a": [1.0, 2, 3, 4, 5], "b": [0.5, 1.5, 2.5, 3.5, 4.5]})
    res = run(r_session, load(tmp_path, df, {"a": "continuous", "b": "continuous"}), "t_paired",
              {"first": ["a"], "second": ["b"]})
    assert res.status is Status.FAILED
    rec = typed_record(res)
    assert rec["status"] == "nonestimable" and rec["effects"] == [] and rec["hypotheses"] == []


def test_effect_records_of_a_stored_04_record_still_verify(r_session, tmp_path):
    """Versioned reader: a 0.4 record (C01-C04, effects without library fields) verifies against the 0.4 projection."""
    from statexplore.core.typed_result import SCHEMA_04, _as_schema_04, verify_stored

    df = pd.DataFrame({"y": [3.1, 4.2, 5.0, 6.3, 2.2, 4.4]})
    res = run(r_session, load(tmp_path, df, {"y": "continuous"}), "t_one_sample", {"dependent": ["y"]}, {"mu": 3.0})
    rec04 = _as_schema_04(typed_record(res, origin="at_fit"))
    assert rec04["schema"] == SCHEMA_04 and set(rec04["effects"][0]) == set(
        ("measure", "estimand", "denominator", "orientation", "null", "estimate", "ci"))
    assert verify_stored(rec04, res)["schema"] != SCHEMA_04          # verified, returned in the current schema
    bad = dict(rec04, effects=[dict(rec04["effects"][0], estimate=9.9)] + rec04["effects"][1:])
    with pytest.raises(TypedResultError, match="differs"):
        verify_stored(bad, res)
    anova = AnalysisResult.from_dict(res.to_dict())
    anova.kind = "anova_oneway"
    with pytest.raises(TypedResultError):
        _as_schema_04(dict(rec04, capability_id="C05"))


def test_ratio_interval_on_log_scale_reproduces_pf026_woolf_odds_ratio():
    """PF026 or.wald (2 x 2 table 18 / 42 / 9 / 51): the library's log-scale record of the Woolf interval equals the
    independent formula log OR +- z sqrt(1/a + 1/b + 1/c + 1/d)."""
    from w103_util import pf_keys

    k = pf_keys("PF019_031/expected.csv", "PF026", "or.wald.")
    a, b, c, d = 18, 42, 9, 51
    rec = fx.typed_effect(E["ratio.odds_ratio.woolf"], k["or.wald.1"][0], k["or.wald.2"][0], k["or.wald.3"][0],
                          level=0.95)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    tr = rec["ci"]["transformed"]
    assert tr["estimate"] == pytest.approx(math.log(a * d / (b * c)), rel=1e-12)
    assert tr["high"] - tr["estimate"] == pytest.approx(st.norm.ppf(0.975) * se, rel=1e-8)
    assert tr["estimate"] - tr["low"] == pytest.approx(st.norm.ppf(0.975) * se, rel=1e-8)


def test_mixed_design_typing_between_vs_within_terms(r_session, tmp_path):
    rng = np.random.default_rng(909)
    n_per, k = 9, 3
    rows = []
    for grp, shift in (("ctl", 0.0), ("trt", 0.9)):
        for i in range(n_per):
            subj = rng.normal(0, 1.5)
            for j in range(k):
                rows.append({"id": f"{grp}{i}", "grp": grp, "time": f"t{j}", "y": subj + shift + 0.4 * j * (grp == "trt")
                             + rng.normal(0, 1)})
    d = pd.DataFrame(rows)
    res = run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_mixed",
              {"dependent": ["y"], "id": ["id"], "within": ["time"], "between": ["grp"]})
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    rec = typed_record(res)
    h_b = next(h for h in rec["hypotheses"] if h["key"] == "term:grp")
    h_w = next(h for h in rec["hypotheses"] if h["key"] == "term:time")
    assert h_b["correction"].startswith("none") and "corrections" not in h_b        # GG never on a between term
    assert h_w["correction"].startswith("Greenhouse-Geisser") and h_w["corrections"]["greenhouse_geisser"]["epsilon"] <= 1
    means = d.groupby(["id", "grp"]).y.mean().reset_index()                         # between effect = one-way ANOVA
    o = st.f_oneway(*[means.y[means.grp == g].to_numpy() for g in ("ctl", "trt")])   # on the participant means
    assert h_b["statistic"]["value"] == pytest.approx(o.statistic, rel=1e-9)
    assert h_b["p_raw"] == pytest.approx(o.pvalue, rel=1e-8)
    assert rec["sample"]["unit"] == "participants" and rec["sample"]["n_used"] == 2 * n_per
    pes = next(e for e in rec["effects"] if e["effect_id"] == "var.partial_eta2" and e["hypothesis"] == "term:grp")
    ss_b = o.statistic * 1 * (((means.y - means.groupby("grp").y.transform("mean")) ** 2).sum() / (2 * n_per - 2))
    ss_e = ((means.y - means.groupby("grp").y.transform("mean")) ** 2).sum()
    assert pes["estimate"] == pytest.approx(ss_b / (ss_b + ss_e), rel=1e-9)


def test_typed_records_of_new_kinds_persist_and_verify_on_reopen(r_session, tmp_path):
    import sqlite3
    import json

    from statexplore.core.project import Project
    from statexplore.core.typed_result import TYPED_SCHEMA, verify_stored
    rng = np.random.default_rng(910)
    d = pd.DataFrame({"y": rng.normal(0, 1, 36), "a": np.repeat(["p", "q"], 18), "b": np.tile(["r", "s", "t"], 12),
                      "x": rng.normal(0, 1, 36)})
    ds = load(tmp_path, d, {"y": "continuous", "x": "continuous"})
    proj = Project(ds)
    for key, vars_, opts in (("anova_factorial", {"dependent": ["y"], "factors": ["a", "b"]}, {"ss_type": "2"}),
                             ("lm", {"dependent": ["y"], "predictors": ["x", "a"]}, {"predict_at": "x = 0, 1"}),
                             ("cor_pair", {"x": ["x"], "y": ["y"]}, {"method": "kendall"})):
        res = run(r_session, ds, key, vars_, opts)
        assert res.status in (Status.OK, Status.WARNING), errors(res)
        proj.add_result(res)
        assert proj.typed[res.id]["schema"] == TYPED_SCHEMA and proj.typed[res.id]["origin"] == "at_fit"
    f = tmp_path / "p.sxp"
    proj.save(f)
    q = Project.open(f)
    for r in q.results:
        rec, how = q.typed_record(r)
        assert how == "stored" and rec == proj.typed[r.id]
    first = q.results[0]
    bad = json.loads(json.dumps(q.typed[first.id]))
    bad["effects"][0]["estimate"] = 0.5                                              # an edited effect is refused
    with pytest.raises(TypedResultError, match="differs"):
        verify_stored(bad, first)
    bad = json.loads(json.dumps(q.typed[first.id]))
    bad["config_id"] = "C07:anova_factorial:cfg1:ss_type=3"                           # another SS type: refused
    with pytest.raises(TypedResultError):
        verify_stored(bad, first)
