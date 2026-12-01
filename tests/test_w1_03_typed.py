"""Typed records for the remaining W1.03 kinds: sign (C28 / C29), exact binomial (C21), one proportion (C19), McNemar
(C25), Cochran's Q (C26), KS (C35), Dunn (C36), pairwise Wilcoxon (C37), TOST (C38) and noninferiority (C39). Effects
only where the A annex defines one (positive-sign probability, paired RD / matched OR, pair rank-biserial); otherwise
the record states that no effect is defined. Oracles: SciPy / statsmodels / own formulas."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core import registry as reg
from statexplore.core.schema import Status
from statexplore.core.typed_result import typed_record
from w103_util import errors, load, run


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def hyp(rec, key):
    (h,) = [h for h in rec["hypotheses"] if h["key"] == key]
    return h


@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(1103)
    n = 40
    d = pd.DataFrame({"y": rng.normal(0.3, 1, n), "z": rng.normal(0, 1, n), "w": rng.normal(0.2, 1, n),
                      "g": np.repeat(["a", "b"], 20), "h": np.tile(["p", "q", "r", "s"], 10),
                      "e1": rng.choice(["yes", "no"], n), "e2": rng.choice(["yes", "no"], n, p=[0.7, 0.3]),
                      "e3": rng.choice(["yes", "no"], n)})
    return d, load(tmp_path, d, {"y": "continuous", "z": "continuous", "w": "continuous"})


def test_sign_test_typed_with_positive_sign_effect(r_session, data):
    d, ds = data
    rec = typed_record(ok(run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"mu": 0.0})))
    k, n = int((d.y > 0).sum()), int((d.y != 0).sum())
    o = st.binomtest(k, n, 0.5)
    h = hyp(rec, "test")
    assert h["p_raw"] == pytest.approx(o.pvalue, rel=1e-9) and h["estimate"] == pytest.approx(k / n)
    ci = o.proportion_ci(method="exact")
    (e,) = rec["effects"]
    assert e["effect_id"] == "prob.positive_sign" and e["null"] == 0.5
    assert (e["ci"]["low"], e["ci"]["high"]) == (pytest.approx(ci.low, rel=1e-8), pytest.approx(ci.high, rel=1e-8))


@pytest.mark.parametrize("key", ["binom_exact", "prop_one"])
def test_one_proportion_has_no_effect_by_the_annex(r_session, data, key):
    from statsmodels.stats.proportion import proportion_confint

    d, ds = data
    rec = typed_record(ok(run(r_session, ds, key, {"outcome": ["e2"]}, {"event": "yes", "p0": 0.5})))
    k, n = int((d.e2 == "yes").sum()), len(d)
    h = hyp(rec, "test")
    if key == "binom_exact":
        assert h["p_raw"] == pytest.approx(st.binomtest(k, n, 0.5).pvalue, rel=1e-9)
        lo, hi = proportion_confint(k, n, method="beta")
    else:
        z = (k / n - 0.5) / np.sqrt(0.25 / n)
        assert h["statistic"]["value"] == pytest.approx(z * z, rel=1e-9)
        lo, hi = proportion_confint(k, n, method="wilson")
    assert (h["ci"]["low"], h["ci"]["high"]) == (pytest.approx(lo, rel=1e-7), pytest.approx(hi, rel=1e-7))
    assert rec["effects"] == [] and "defines no effect" in rec["effects_defined"]


def test_mcnemar_paired_effects_and_zero_discordance(r_session, data, tmp_path):
    d, ds = data
    rec = typed_record(ok(run(r_session, ds, "mcnemar", {"first": ["e1"], "second": ["e2"]}, {"event": "yes"})))
    b = int(((d.e1 == "yes") & (d.e2 == "no")).sum())
    c = int(((d.e1 == "no") & (d.e2 == "yes")).sum())
    assert hyp(rec, "test")["p_raw"] == pytest.approx(st.binomtest(b, b + c, 0.5).pvalue, rel=1e-9)
    eff = {e["effect_id"]: e for e in rec["effects"]}
    assert eff["diff.paired_risk_difference"]["estimate"] == pytest.approx((b - c) / len(d))
    assert eff["ratio.matched_or"]["estimate"] == pytest.approx(b / c)
    assert all(e["ci"]["status"] == "unavailable" and "C25" in e["ci"]["reason"] for e in eff.values())
    z = pd.DataFrame({"a": ["yes"] * 6 + ["no"] * 6, "b": ["yes"] * 6 + ["no"] * 6})
    z.loc[0, "b"] = "no"                                  # b = 1, c = 0: matched OR undefined
    r0 = typed_record(ok(run(r_session, load(tmp_path, z, name="z.csv"), "mcnemar", {"first": ["a"], "second": ["b"]},
                             {"event": "yes"})))
    mor = next(e for e in r0["effects"] if e["effect_id"] == "ratio.matched_or")
    assert mor["status"] == "nonestimable" and mor["estimate"] is None and mor["reason"]


def test_cochran_q_with_pairwise_family(r_session, data):
    from statsmodels.stats.multitest import multipletests

    d, ds = data
    rec = typed_record(ok(run(r_session, ds, "cochran_q", {"conditions": ["e1", "e2", "e3"]},
                              {"event": "yes", "pairwise": "mcnemar_exact"})))
    Y = (d[["e1", "e2", "e3"]] == "yes").to_numpy().astype(int)
    k = 3
    q = (k - 1) * (k * (Y.sum(0) ** 2).sum() - Y.sum() ** 2) / (k * Y.sum() - (Y.sum(1) ** 2).sum())
    assert hyp(rec, "test")["statistic"]["value"] == pytest.approx(q, rel=1e-12)
    raw = []
    for u, v in itertools.combinations(["e1", "e2", "e3"], 2):
        b = int(((d[u] == "yes") & (d[v] == "no")).sum()); c = int(((d[u] == "no") & (d[v] == "yes")).sum())
        raw.append(st.binomtest(b, b + c, 0.5).pvalue)
    adj = multipletests(raw, method="holm")[1]
    for (u, v), pr, pa in zip(itertools.combinations(["e1", "e2", "e3"], 2), raw, adj):
        h = hyp(rec, f"pair:{u} - {v}")
        assert h["p_raw"] == pytest.approx(pr, rel=1e-9) and h["p_adjusted"] == pytest.approx(pa, rel=1e-9)
        assert h["family"]["size"] == 3
    assert rec["effects"] == [] and "C26" in rec["effects_defined"]


def test_ks_dunn_typed(r_session, data):
    from statsmodels.stats.multitest import multipletests

    d, ds = data
    ks = typed_record(ok(run(r_session, ds, "ks_two_sample", {"dependent": ["y"], "group": ["g"]},
                             {"group1": "a", "group2": "b"})))
    o = st.ks_2samp(d.y[d.g == "a"], d.y[d.g == "b"], method="exact")
    assert hyp(ks, "test")["statistic"]["value"] == pytest.approx(o.statistic) and hyp(ks, "test")["p_raw"] == pytest.approx(o.pvalue, rel=1e-6)
    assert "C35" in ks["effects_defined"]
    du = typed_record(ok(run(r_session, ds, "dunn", {"dependent": ["y"], "group": ["h"]})))
    rk = st.rankdata(d.y)
    N = len(d)
    raw = []
    for u, v in itertools.combinations("pqrs", 2):
        ru, rv = rk[d.h == u], rk[d.h == v]
        z = (ru.mean() - rv.mean()) / np.sqrt(N * (N + 1) / 12 * (1 / len(ru) + 1 / len(rv)))
        h = hyp(du, f"pair:{u} - {v}")
        assert h["statistic"]["value"] == pytest.approx(z, rel=1e-9)
        raw.append(2 * st.norm.sf(abs(z)))
    for (u, v), pa in zip(itertools.combinations("pqrs", 2), multipletests(raw, method="holm")[1]):
        assert hyp(du, f"pair:{u} - {v}")["p_adjusted"] == pytest.approx(pa, rel=1e-8)


@pytest.mark.parametrize("design", ["independent", "paired"])
def test_pairwise_wilcoxon_pair_effects(r_session, data, design):
    d, ds = data
    if design == "independent":
        rec = typed_record(ok(run(r_session, ds, "pairwise_wilcoxon", {"dependent": ["y"], "group": ["h"]})))
        for u, v in itertools.combinations("pqrs", 2):
            a, b = d.y[d.h == u], d.y[d.h == v]
            U = st.mannwhitneyu(a, b).statistic
            e = next(x for x in rec["effects"] if x["hypothesis"] == f"pair:{u} - {v}")
            assert e["effect_id"] == "rank.rank_biserial" and e["estimate"] == pytest.approx(2 * U / (len(a) * len(b)) - 1)
    else:
        rec = typed_record(ok(run(r_session, ds, "pairwise_wilcoxon", {"conditions": ["y", "z", "w"]},
                                  {"design": "paired"})))
        for u, v in itertools.combinations(["y", "z", "w"], 2):
            diff = d[v] - d[u]
            r = st.rankdata(np.abs(diff))
            e = next(x for x in rec["effects"] if x["hypothesis"] == f"pair:{u} - {v}")
            assert e["effect_id"] == "rank.matched_rank_biserial"
            assert e["estimate"] == pytest.approx((r[diff > 0].sum() - r[diff < 0].sum()) / r.sum())
    assert rec["families"][0]["size"] == (6 if design == "independent" else 3)


def test_tost_and_noninferiority_typed(r_session, data):
    d, ds = data
    n, m, s = len(d), d.y.mean(), d.y.std(ddof=1)
    se = s / np.sqrt(n)
    t = typed_record(ok(run(r_session, ds, "equivalence_tost", {"dependent": ["y"]},
                            {"design": "one_sample", "lower": -0.5, "upper": 0.9})))
    pl, pu = st.t.sf((m + 0.5) / se, n - 1), st.t.cdf((m - 0.9) / se, n - 1)
    assert hyp(t, "tost:lower")["p_raw"] == pytest.approx(pl, rel=1e-8)
    assert hyp(t, "tost:upper")["p_raw"] == pytest.approx(pu, rel=1e-8)
    assert hyp(t, "tost")["p_raw"] == pytest.approx(max(pl, pu), rel=1e-8) and "C38" in t["effects_defined"]
    ni = typed_record(ok(run(r_session, ds, "noninferiority", {"dependent": ["y"]},
                             {"design": "one_sample", "margin": -0.4, "direction": "higher_better"})))
    assert ni["config_id"] == "C39:noninferiority:cfg1:direction=higher_better" and ni["estimand"]["alternative"] == "greater"
    assert hyp(ni, "ni")["p_raw"] == pytest.approx(st.t.sf((m + 0.4) / se, n - 1), rel=1e-8)
    with pytest.raises(reg.RegistryError):
        reg.configured("noninferiority", {"direction": "unstated"})
