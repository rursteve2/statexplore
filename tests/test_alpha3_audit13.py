"""ALPHA3-AUD13 corrections (docs/w1/W1_02_06_REPORT.md, AUD13 section); each fails on 577908e unless marked as a
mutant guard (AUD13-11: passes there, kills a surviving mutant)."""
from __future__ import annotations

import hashlib
import itertools
import json

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core import registry as reg
from statexplore.core.assessment import assess_untyped
from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_result import TypedResultError, typed_record, verify_stored
from w103_util import A3, errors, load, run, tab


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def _long(Y, groups=None, ids=None):
    n, k = Y.shape
    d = pd.DataFrame({"id": np.repeat(np.arange(n) if ids is None else ids, k),
                      "t": np.tile([f"c{j}" for j in range(k)], n), "y": Y.ravel()})
    if groups is not None:
        d["g"] = np.repeat(groups, k)
    return d


def _gg(Y):
    n, k = Y.shape
    C = np.linalg.qr(np.c_[np.ones(k), np.eye(k)[:, :k - 1]])[0][:, 1:]
    S = np.cov(Y @ C, rowvar=False)
    return np.trace(S) ** 2 / ((k - 1) * np.trace(S @ S))


def _nonspherical(seed=1301, n=12):
    rng = np.random.default_rng(seed)
    return 50 + rng.normal(0, 3, (n, 1)) + np.array([0, 0.4, 1.0]) + rng.normal(0, 1, (n, 3)) * np.array([0.3, 1.0, 2.5])


# ------------------------------------------------------------------------------------------------ AUD13-01

def test_aud13_01_sphericity_is_scale_invariant(r_session, tmp_path):
    Y = _nonspherical()
    out = {}
    for scale in (1.0, 1e-5, 1e-8):
        res = ok(run(r_session, load(tmp_path, _long(Y * scale), {"y": "continuous"}, f"s{scale}.csv"), "anova_rm",
                     {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
        assert res.status is Status.OK and res.messages == [], res.messages          # M09: a clean RM stays clean
        (w,) = tab(res, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
        (s,) = tab(res, "Sphericity (Mauchly) and corrections")
        (a,) = tab(res, "ANOVA table")
        out[scale] = (w["GG_epsilon"], w["p_GG"], w["HF_epsilon"], s["mauchly_p"], a["df1"], a["p"])
        assert w["GG_epsilon"] == pytest.approx(_gg(Y), rel=1e-9) and a["p"] == pytest.approx(w["p_GG"], rel=1e-12)
        rec = typed_record(res)
        h = next(h for h in rec["hypotheses"] if h["key"] == "term:t")
        assert h["correction"].startswith("Greenhouse-Geisser")
    for scale in (1e-5, 1e-8):
        assert out[scale] == pytest.approx(out[1.0], rel=1e-8)


def test_aud13_01_uncomputed_sphericity_is_never_trivial():
    """Typed layer: a 3-level within term without sphericity output is 'not computed', never 'two levels'."""
    raw = json.loads((A3 / "r41491ee" / "r41491ee_records.json").read_text(encoding="utf-8"))
    res = AnalysisResult.from_dict(raw["anova_rm"]["result"])
    res.tables = [t for t in res.tables if not t.name.startswith(("Sphericity", "Within-subject tests"))]
    rec = typed_record(res, origin="migrated")
    h = next(h for h in rec["hypotheses"] if h["key"] == "term:t")
    assert "could not be computed" in h["correction"] and h["within_df"] == 2
    s = next(x for x in rec["assessment"] if x["check"] == "Sphericity: t")
    assert s["status"] == "not_assessable" and "uncorrected" in s["reason"]


# ------------------------------------------------------------------------------------------------ AUD13-02

def test_aud13_02_within_pairs_from_the_exact_error(r_session, tmp_path):
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(1302)
    n = 12
    Y = rng.normal(0, 1e7, (n, 1)) + np.array([0, 0.05, 0.12]) + rng.normal(0, 0.1, (n, 3))
    res = ok(run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    rows = {r["contrast"]: r for r in tab(res, "Pairwise comparisons: t")}
    raw = []
    for i, j in itertools.combinations(range(3), 2):
        dd = Y[:, i] - Y[:, j]
        se = dd.std(ddof=1) / np.sqrt(n)
        r = rows[f"c{i} - c{j}"]
        assert r["estimate"] == pytest.approx(dd.mean(), rel=1e-6) and r["SE"] == pytest.approx(se, rel=1e-6)
        raw.append(2 * st.t.sf(abs(dd.mean() / se), n - 1))
    for (i, j), pa in zip(itertools.combinations(range(3), 2), multipletests(raw, method="holm")[1]):
        assert rows[f"c{i} - c{j}"]["p.value"] == pytest.approx(pa, rel=1e-5)
    gm = Y.mean()                                                    # M03: generalized eta^2 from the exact strata
    ss_t = n * ((Y.mean(0) - gm) ** 2).sum()
    ss_s = 3 * ((Y.mean(1) - gm) ** 2).sum()
    E = Y - Y.mean(1, keepdims=True) - Y.mean(0) + gm
    ss_e = (E ** 2).sum()
    (a,) = tab(res, "ANOVA table")
    assert a["generalized_eta2"] == pytest.approx(ss_t / (ss_t + ss_s + ss_e), rel=1e-6, abs=0)


# ------------------------------------------------------------------------------------------------ AUD13-03

R41 = A3 / "r41491ee" / "r41491ee_records.json"
R41_SHA = "d0ce99cfa3055a5f461465fd866da7bc8d5f82a19ed5f78bc6c18d68a907a143"


@pytest.mark.parametrize("case", ["lm_two_way", "lm_predict_at", "cor_perfect", "cor_plain", "anova_oneway", "lm_plain",
                                  "ancova", "factorial", "logistic", "glm_poisson", "glm_nb2", "t_independent",
                                  "anova_welch", "anova_rm", "anova_mixed"])
def test_aud13_03_genuine_06_records_verify(case):
    assert hashlib.sha256(R41.read_bytes()).hexdigest() == R41_SHA, "fixture bytes changed"
    d = json.loads(R41.read_text(encoding="utf-8"))[case]
    res, rec = AnalysisResult.from_dict(d["result"]), d["typed"]
    assert rec["schema"] == "sx-typed-result/0.6-provisional"
    assert verify_stored(rec, res)["result_id"] == res.id
    if rec.get("assessment"):
        bad = json.loads(json.dumps(rec))
        bad["assessment"][0]["status"] = "serious_concern" if bad["assessment"][0]["status"] != "serious_concern" \
            else "no_detected_concern"
        with pytest.raises(TypedResultError):
            verify_stored(bad, res)


# ------------------------------------------------------------------------------------------------ AUD13-04 / -05

def test_aud13_04_mcnemar_b_zero_is_typed(r_session, tmp_path):
    a = ["no"] * 5 + ["yes"] * 10 + ["no"] * 10
    b = ["yes"] * 5 + ["yes"] * 10 + ["no"] * 10                    # b = 0 (event first only), c = 5
    rec = typed_record(ok(run(r_session, load(tmp_path, pd.DataFrame({"a": a, "b": b})), "mcnemar",
                              {"first": ["a"], "second": ["b"]}, {"event": "yes"})))
    eff = {e["effect_id"]: e for e in rec["effects"]}
    assert eff["diff.paired_risk_difference"]["estimate"] == pytest.approx(-5 / 25)
    assert eff["ratio.matched_or"]["status"] == "nonestimable" and "b = 0" in eff["ratio.matched_or"]["reason"]
    assert rec["hypotheses"][0]["p_raw"] == pytest.approx(st.binomtest(0, 5, 0.5).pvalue)


@pytest.mark.parametrize("direction,margin,alt", [("higher_better", -0.4, "greater"), ("lower_better", 0.4, "less")])
def test_aud13_05_noninferiority_side_margin_and_decision(r_session, tmp_path, direction, margin, alt):
    rng = np.random.default_rng(1305)
    y = rng.normal(0.05, 1, 40)
    rec = typed_record(ok(run(r_session, load(tmp_path, pd.DataFrame({"y": y}), {"y": "continuous"}), "noninferiority",
                              {"dependent": ["y"]}, {"design": "one_sample", "margin": margin, "direction": direction,
                                                     "alpha": 0.10})))
    n, m, se = len(y), y.mean(), y.std(ddof=1) / np.sqrt(len(y))
    tq = st.t.ppf(0.90, n - 1)
    assert rec["estimand"]["alternative"] == alt and rec["config_id"].endswith(f"direction={direction}")
    h = rec["hypotheses"][0]
    assert h["margin"] == margin                                                     # W14
    if alt == "greater":
        p, bound, side = st.t.sf((m - margin) / se, n - 1), m - tq * se, "lower"
        ni = bound > margin
    else:
        p, bound, side = st.t.cdf((m - margin) / se, n - 1), m + tq * se, "upper"
        ni = bound < margin
    assert h["p_raw"] == pytest.approx(p, rel=1e-8) and h["decision"]["bound"] == pytest.approx(bound, rel=1e-8)
    assert h["decision"]["side"] == side and h["decision"]["noninferior"] == ni     # W08


# ------------------------------------------------------------------------------------------------ AUD13-06 / -07 / -08

@pytest.mark.parametrize("sd", [1e-6, 1e-7])
def test_aud13_06_high_snr_is_not_refused(r_session, tmp_path, sd):
    rng = np.random.default_rng(1306)
    Y = rng.normal(0, 5, (12, 1)) + np.array([0, 1.0, 2.5]) + rng.normal(0, sd, (12, 3))
    res = ok(run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    (w,) = tab(res, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
    gm = Y.mean()
    E = Y - Y.mean(1, keepdims=True) - Y.mean(0) + gm
    F = (12 * ((Y.mean(0) - gm) ** 2).sum() / 2) / ((E ** 2).sum() / 22)
    assert w["F"] == pytest.approx(F, rel=1e-6)


def test_aud13_07_one_data_warning_with_the_users_values(r_session, tmp_path):
    Y = _nonspherical(1307)
    d = _long(Y)
    d.loc[4, "y"] = np.nan
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    miss = [m for m in res.messages if "Missing values" in m]
    assert len(miss) == 1, res.messages
    assert f"{Y[1, 0]:.4f}"[:6] in miss[0] or f"{Y[1, 2]:.4f}"[:6] in miss[0]       # raw values, not centred ones


@pytest.mark.parametrize("key,msg", [
    ("sign_one_sample", "Not estimable (no_nonzero_differences): every difference is 0, so the test is undefined."),
    ("ks_two_sample", "Not estimable (all_values_identical): every value is the same, so the test is undefined."),
    ("equivalence_tost", "Not estimable (zero_se): the standard error of the difference is 0."),
    ("prop_two", "Not estimable (no_outcome_variation): no row has the event.")])
def test_aud13_08_w103_guards_are_typed_nonestimable(key, msg):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.core.schema import EngineInfo

    opts = {o.key: o.default for o in BY_KEY[key].options}
    if key == "equivalence_tost":
        opts.update(lower=-1.0, upper=1.0)
    res = AnalysisResult(kind=key, title="x", engine=EngineInfo("R", "R"), script="",
                         inputs={"analysis": key, "variables": {}, "options": opts}, status=Status.FAILED,
                         messages=[f"R error: {msg}"])
    rec = typed_record(res)
    assert rec["status"] == "nonestimable" and rec["unavailable_reason"] == msg


def test_aud13_08_sign_all_zero_real_run(r_session, tmp_path):
    res = run(r_session, load(tmp_path, pd.DataFrame({"x": [1.0, 2, 3, 4, 5, 6], "z": [1.0, 2, 3, 4, 5, 6]}),
                              {"x": "continuous", "z": "continuous"}), "sign_paired", {"first": ["x"], "second": ["z"]})
    assert res.status is Status.FAILED
    rec = typed_record(res)
    assert rec["status"] == "nonestimable" and "no_nonzero_differences" in rec["unavailable_reason"]


# ------------------------------------------------------------------------------------------------ AUD13-09 / -10

def test_aud13_09_families_count_tested_pairs_only(r_session, tmp_path):
    rng = np.random.default_rng(1309)
    e1 = rng.choice(["yes", "no"], 40)
    d = pd.DataFrame({"e1": e1, "e2": e1, "e3": rng.choice(["yes", "no"], 40, p=[0.8, 0.2])})
    rec = typed_record(ok(run(r_session, load(tmp_path, d), "cochran_q", {"conditions": ["e1", "e2", "e3"]},
                              {"event": "yes", "pairwise": "mcnemar_exact", "adjust": "BH"})))
    fam = rec["families"][0]
    assert fam["size"] == 2 and "e1 - e2" not in fam["members"] and fam["method"] == "BH"      # W12
    h = next(h for h in rec["hypotheses"] if h["key"] == "pair:e1 - e2")
    assert h["family"] is None and h["status"] == "nonestimable"
    from statsmodels.stats.multitest import multipletests
    tested = [h for h in rec["hypotheses"] if h["key"].startswith("pair:") and h["family"]]
    adj = multipletests([h["p_raw"] for h in tested], method="fdr_bh")[1]
    assert [h["p_adjusted"] for h in tested] == pytest.approx(list(adj), rel=1e-9)


def _mixed_result(r_session, tmp_path):
    from statexplore.analysis import mixed

    rng = np.random.default_rng(1310)
    n, T = 30, 4
    d = pd.DataFrame({"pid": np.repeat(np.arange(n), T), "time": np.tile(np.arange(T), n), "x": rng.normal(size=n * T)})
    d["y"] = np.repeat(rng.normal(0, 1, n), T) + 0.3 * d.time + rng.normal(0, 1, n * T)
    ds = load(tmp_path, d, {"y": "continuous", "x": "continuous", "time": "continuous"})
    spec = mixed.MixedSpec(outcome="y", id="pid", time="time", predictors=["x"], interactions="none",
                           terms=[["time"], ["x"]], time_type="continuous", random="intercept", residual="independent",
                           cluster=None, method="REML", force_nlme=False, family="gaussian", estimator="mixed")
    res, _ = mixed.run(r_session, ds, spec)
    return ok(res)


def test_aud13_10_boundary_rules_spare_residual_and_correlation_singularity(r_session, tmp_path):
    res = _mixed_result(r_session, tmp_path)
    bad = AnalysisResult.from_dict(res.to_dict())
    t = next(t for t in bad.tables if t.name.startswith("Random effects"))
    cols = t.columns
    proto = t.rows[0]
    slope = list(proto)
    slope[cols.index("term")] = "time"
    slope[cols.index("variance_or_cov")] = 0.232
    corr = list(proto)
    corr[cols.index("term")] = "(Intercept)"
    corr[cols.index("with")] = "time"
    corr[cols.index("sd_or_corr")] = -1.0
    resid = list(proto)
    resid[cols.index("group")] = "Residual"
    resid[cols.index("variance_or_cov")] = 0.00268
    t.rows = [proto, slope, corr, resid]
    f = next(t for t in bad.tables if t.name == "Model fit")
    f.rows[0][f.columns.index("singular")] = True
    rec = assess_untyped(bad)
    by = {x["check"]: x for x in rec["items"]}
    assert by["Random-effect variance at the boundary: pid: time"]["status"] == "no_detected_concern"
    assert by["Random-effect variance at the boundary: Residual: (Intercept)"]["status"] == "no_detected_concern"
    assert by["Random-effect correlation at the boundary: pid: (Intercept) with time"]["status"] == "serious_concern"   # B03
    assert by["Singular fit"]["status"] == "serious_concern"
    assert by["Convergence"]["status"] == "no_detected_concern"


# ------------------------------------------------------------------------------------------------ AUD13-11 (guards)

def test_aud13_11_rule_thresholds_rechecked_at_their_boundaries(r_session, tmp_path):
    """A21-A24: each value rule re-checked from tampered numbers just across its declared threshold."""
    rng = np.random.default_rng(1311)
    d = pd.DataFrame({"x": rng.normal(0, 1, 30)})
    d["y"] = d.x + rng.normal(0, 1, 30)
    res = ok(run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "lm", {"dependent": ["y"], "predictors": ["x"]}))

    def with_row(check, **kv):
        bad = AnalysisResult.from_dict(res.to_dict())
        for row in bad.values["supplement"]["assessment"]:
            if row["check"].startswith(check):
                row.update(kv)
        return bad
    typed_record(with_row("Leverage", value=0.7, status="no_detected_concern"))                    # A22
    with pytest.raises(TypedResultError):
        typed_record(with_row("Leverage", value=0.7, status="serious_concern"))
    with pytest.raises(TypedResultError):
        typed_record(with_row("Outlying", p=0.2, status="review_recommended"))                     # A21
    typed_record(with_row("Outlying", p=0.04, status="review_recommended"))
    lg = pd.DataFrame({"x": rng.normal(0, 1, 60)})
    lg["y"] = (rng.random(60) < 1 / (1 + np.exp(-lg.x))).astype(int)
    lr = ok(run(r_session, load(tmp_path, lg, {"x": "continuous"}, "l.csv"), "logistic", {"dependent": ["y"], "predictors": ["x"]},
                {"event": 1.0}))
    bad = AnalysisResult.from_dict(lr.to_dict())
    a = bad.values["supplement"]["assessment"]
    row = a[0] if isinstance(a, list) else a
    row.update(value=2.0, status="review_recommended")                                             # A23: 1 < 2 < 4
    typed_record(bad)
    cnt = pd.DataFrame({"x": rng.normal(0, 1, 80)})
    cnt["y"] = rng.poisson(np.exp(0.4 + 0.3 * cnt.x))
    pr = ok(run(r_session, load(tmp_path, cnt, {"x": "continuous", "y": "continuous"}, "c.csv"), "glm_poisson",
                {"dependent": ["y"], "predictors": ["x"]}))
    bad = AnalysisResult.from_dict(pr.to_dict())
    t = next(t for t in bad.tables if t.name == "Assumption assessment")
    for r in t.rows:
        if r[t.columns.index("check")] == "Excess zeros":
            r[t.columns.index("statistic")] = 2.2                                                    # A24: 1.96 < 2.2 < 2.576
            r[t.columns.index("status")] = "review_recommended"
    typed_record(bad)


def test_aud13_11_mixed_gee_rules(r_session, tmp_path):
    res = _mixed_result(r_session, tmp_path)
    bad = AnalysisResult.from_dict(res.to_dict())
    g = next(t for t in bad.tables if t.name == "Grouping levels")
    g.rows[0][g.columns.index("groups")] = 4                                                         # B02: < 5
    rec = assess_untyped(bad)
    assert next(x for x in rec["items"] if x["check"].startswith("Number of groups"))["status"] == "review_recommended"
    failed = AnalysisResult.from_dict(res.to_dict())
    failed.status = Status.FAILED
    assert assess_untyped(failed)["items"] == []                                                      # B08
    nc = AnalysisResult.from_dict(res.to_dict())
    f = next(t for t in nc.tables if t.name == "Model fit")
    f.columns = f.columns + ["converged"]
    f.rows[0] = f.rows[0] + [False]
    assert next(x for x in assess_untyped(nc)["items"] if x["check"] == "Convergence")["status"] == "serious_concern"   # B09
    from statexplore.analysis import mixed
    rng = np.random.default_rng(1312)
    d = pd.DataFrame({"pid": np.repeat(np.arange(30), 4), "time": np.tile(np.arange(4), 30), "x": rng.normal(size=120)})
    d["y"] = np.repeat(rng.normal(0, 1, 30), 4) + rng.normal(0, 1, 120)
    ds = load(tmp_path, d, {"y": "continuous", "x": "continuous", "time": "continuous"}, "gee.csv")
    gee, _ = mixed.run(r_session, ds, mixed.MixedSpec(outcome="y", id="pid", time="time", predictors=["x"],
                                                      interactions="none", terms=[["time"], ["x"]], random="none",
                                                      method="ML", estimator="gee", gee_corstr="exchangeable"))
    bad = AnalysisResult.from_dict(gee.to_dict())
    w = next(t for t in bad.tables if t.name == "Working correlation")
    w.rows[0][w.columns.index("estimate")] = 1.2                                                     # B04
    assert next(x for x in assess_untyped(bad)["items"] if x["check"].startswith("Working correlation"))["status"] == \
        "serious_concern"


def test_aud13_11_w103_semantics(r_session, tmp_path):
    rng = np.random.default_rng(1313)
    y = np.r_[rng.normal(0.3, 1, 30), np.zeros(4)]
    d = pd.DataFrame({"y": y, "g": np.repeat(["a", "b"], 17), "h": np.tile(["p", "q"], 17)})
    d["t"] = np.round(rng.normal(0, 1, 34), 0)                                                      # ties for KS
    ds = load(tmp_path, d, {"y": "continuous", "t": "continuous"})
    s = typed_record(ok(run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"alternative": "greater"})))
    k, n = int((y > 0).sum()), int((y != 0).sum())
    ci = st.binomtest(k, n, 0.5, alternative="greater").proportion_ci(method="exact")
    e = s["effects"][0]
    assert e["ci"]["sides"] == "greater" and e["ci"]["low"] == pytest.approx(ci.low, rel=1e-8) and e["ci"]["high"] == 1  # W01/W02
    assert s["hypotheses"][0]["counts"]["zeros"] == 4 and s["estimand"]["alternative"] == "greater"   # W15
    ks = typed_record(ok(run(r_session, ds, "ks_two_sample", {"dependent": ["t"], "group": ["g"]},
                             {"group1": "a", "group2": "b", "method": "asymptotic"})))
    assert ks["hypotheses"][0]["ties"] is True                                                         # W11
    du = typed_record(ok(run(r_session, ds, "dunn", {"dependent": ["y"], "group": ["h"]})))
    rk = st.rankdata(y)
    h = next(h for h in du["hypotheses"] if h["key"] == "pair:p - q")
    assert h["estimate"] == pytest.approx(rk[d.h == "p"].mean() - rk[d.h == "q"].mean())               # W06
    tost = typed_record(ok(run(r_session, ds, "equivalence_tost", {"dependent": ["y"]},
                               {"design": "one_sample", "lower": -0.2, "upper": 0.9, "alpha": 0.10})))
    m, se, nn = y.mean(), y.std(ddof=1) / np.sqrt(34), 34
    pl, pu = st.t.sf((m + 0.2) / se, nn - 1), st.t.cdf((m - 0.9) / se, nn - 1)
    th = next(h for h in tost["hypotheses"] if h["key"] == "tost")
    assert th["decision"]["equivalent"] == (max(pl, pu) < 0.10) and th["ci"]["level"] == pytest.approx(0.8)  # W07 / W13
    assert th["margins"] == [-0.2, 0.9]
