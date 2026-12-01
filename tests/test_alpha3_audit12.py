"""ALPHA3-AUD12 corrections (docs/w1/W1_02_06_REPORT.md, AUD12 section); each fails on 41491ee / 239c43c.

AUD12-01 repeated / mixed ANOVA: no false refusal for genuine data on a large mean or with a huge between-participant
         spread; exact F / p against an independent multivariate (orthonormal-contrast) oracle; exact zeros refused.
AUD12-02 genuine schema-0.5 records made by a82cda5 (tests/fixtures/a3/a82cda5) verify.
AUD12-03 every assessment rule is re-checked (leverage, outlier, NB2 excess zeros), not only the p rule.
AUD12-04 the unit-leverage message is one line; no plot warnings from non-finite standardized residuals.
AUD12-05 assessment items carry n and the package; real reasons; consistent kinds; historical omissions listed.
AUD12-06 tests that kill the surviving mutants A07, A09, A13, A14, A15, T02.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_result import TypedResultError, typed_record, verify_stored
from w103_util import A3, errors, load, run, tab


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


# ------------------------------------------------------------------------------------------------ AUD12-01

def _mlm_oracle(Y, groups=None):
    """Uncorrected univariate within-subject F / p from orthonormal contrasts of the wide data: Z = Y C cancels every
    participant's level exactly (no cross-product of the raw data). Returns {term: (F, p)}."""
    n, k = Y.shape
    C = np.linalg.qr(np.c_[np.ones(k), np.eye(k)[:, :k - 1]])[0][:, 1:]     # orthonormal, orthogonal to 1
    Z = Y @ C
    if groups is None:
        X = np.ones((n, 1))
        terms = {"t": np.array([[1.0]])}
    else:
        lv = sorted(set(groups))
        X = np.c_[np.ones(n), np.where(np.array(groups) == lv[0], 1.0, -1.0)]
        terms = {"t": np.array([[1.0, 0.0]]), "g:t": np.array([[0.0, 1.0]])}
    B, *_ = np.linalg.lstsq(X, Z, rcond=None)
    R = Z - X @ B
    E = R.T @ R
    XtXi = np.linalg.inv(X.T @ X)
    dfe = n - X.shape[1]
    out = {}
    for name, L in terms.items():
        LB = L @ B
        H = LB.T @ np.linalg.inv(L @ XtXi @ L.T) @ LB
        q = L.shape[0] * (k - 1)
        F = (np.trace(H) / q) / (np.trace(E) / (dfe * (k - 1)))
        out[name] = (F, st.f.sf(F, q, dfe * (k - 1)))
    return out


def _long(Y, groups=None):
    n, k = Y.shape
    d = pd.DataFrame({"id": np.repeat(np.arange(n), k), "t": np.tile([f"c{j}" for j in range(k)], n), "y": Y.ravel()})
    if groups is not None:
        d["g"] = np.repeat(groups, k)
    return d


CASES = [("off1e9_sd10", 1e9, 10.0, 5.0), ("off1e9_sd1", 1e9, 1.0, 5.0), ("off1e6_sd1e-3", 1e6, 1e-3, 5.0),
         ("off1e3_sd1e-4", 1e3, 1e-4, 5.0), ("between_sd1e6", 0.0, 0.1, 1e6)]


@pytest.mark.parametrize("label,off,sd,subj_sd", CASES)
def test_aud12_01_rm_genuine_data_is_analysed_exactly(r_session, tmp_path, label, off, sd, subj_sd):
    rng = np.random.default_rng(1201)
    n, k = 12, 3
    Y = off + 50 + rng.normal(0, subj_sd, (n, 1)) + np.array([0, 1.0, 2.0]) + rng.normal(0, 1, (n, k)) * sd
    res = ok(run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    F, p = _mlm_oracle(Y)["t"]
    (w,) = tab(res, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
    assert w["F"] == pytest.approx(F, rel=1e-7) and w["p_uncorrected"] == pytest.approx(p, rel=1e-6, abs=1e-300)
    (a,) = tab(res, "ANOVA table")
    assert a["F"] == pytest.approx(F, rel=1e-7)
    emm = tab(res, "Estimated marginal means: t")
    assert [r["emmean"] for r in emm] == pytest.approx(list(Y.mean(0)), rel=1e-12)   # the mean is added back


@pytest.mark.parametrize("off,sd", [(1e6, 0.1), (1e9, 5.0), (0.0, 1.0)])
def test_aud12_01_mixed_unbalanced_genuine_data(r_session, tmp_path, off, sd):
    rng = np.random.default_rng(1202)
    g = np.array(["a"] * 5 + ["b"] * 9)
    Y = off + 20 + rng.normal(0, 3, (14, 1)) + np.array([0, 1.0, 2.0]) + (g == "b")[:, None] * 2 + \
        rng.normal(0, 1, (14, 3)) * sd
    res = ok(run(r_session, load(tmp_path, _long(Y, g), {"y": "continuous"}), "anova_mixed",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["g"]}))
    oracle = _mlm_oracle(Y, list(g))
    within = {r["effect"]: r for r in tab(res, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")}
    for term in ("t", "g:t"):
        assert within[term]["F"] == pytest.approx(oracle[term][0], rel=1e-7), term
        assert within[term]["p_uncorrected"] == pytest.approx(oracle[term][1], rel=1e-6, abs=1e-300)
    means = Y.mean(1)
    o = st.f_oneway(means[g == "a"], means[g == "b"])                   # between effect: participant means
    b = next(r for r in tab(res, "ANOVA table") if r["effect"] == "g")
    assert b["F"] == pytest.approx(o.statistic, rel=1e-6)


def test_aud12_01_generalized_eta2_matches_bakeman_formula(r_session, tmp_path):
    rng = np.random.default_rng(1203)
    Y = 10 + rng.normal(0, 2, (15, 1)) + np.array([0, 0.5, 1.5, 1.0]) + rng.normal(0, 1, (15, 4))
    res = ok(run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    n, k = Y.shape
    gm = Y.mean()
    ss_t = n * ((Y.mean(0) - gm) ** 2).sum()
    ss_s = k * ((Y.mean(1) - gm) ** 2).sum()
    ss_e = ((Y - gm) ** 2).sum() - ss_t - ss_s
    (a,) = tab(res, "ANOVA table")
    assert a["generalized_eta2"] == pytest.approx(ss_t / (ss_t + ss_s + ss_e), rel=1e-9)
    assert a["partial_eta2"] == pytest.approx(ss_t / (ss_t + ss_e), rel=1e-9)


@pytest.mark.parametrize("off", [0.0, 1e6, 1e9])
def test_aud12_01_exact_zero_stays_not_estimable(r_session, tmp_path, off):
    rng = np.random.default_rng(1204)
    Y = off + 50 + rng.normal(0, 5, (12, 1)) + np.array([0, 1.0, 2.0])
    res = run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
              {"dependent": ["y"], "id": ["id"], "within": ["t"]})
    assert res.status is Status.FAILED and "Not estimable" in errors(res)
    assert typed_record(res)["status"] == "nonestimable"


# ------------------------------------------------------------------------------------------------ AUD12-02

A82 = A3 / "a82cda5" / "a82_records.json"
A82_SHA = "1a5305d0d4480cb1e754da71d1b5572bd669fe2b0631a51a15d0843d65330922"


@pytest.mark.parametrize("case", ["lm_two_way", "lm_predict_at", "cor_perfect", "cor_plain", "anova_oneway", "lm_plain"])
def test_aud12_02_genuine_05_records_verify(case):
    assert hashlib.sha256(A82.read_bytes()).hexdigest() == A82_SHA, "fixture bytes changed"
    d = json.loads(A82.read_text(encoding="utf-8"))[case]
    res = AnalysisResult.from_dict(d["result"])
    rec = d["typed"]
    assert rec["schema"] == "sx-typed-result/0.5-provisional"
    fresh = verify_stored(rec, res)
    assert fresh["result_id"] == res.id
    bad = json.loads(json.dumps(rec))
    bad["hypotheses"][0]["estimate"] = 123.0 if bad["hypotheses"][0]["estimate"] is not None else 1.0
    with pytest.raises(TypedResultError):
        verify_stored(bad, res)


# ------------------------------------------------------------------------------------------------ AUD12-03 / -04 / -05

def _unit_leverage(r_session, tmp_path):
    rng = np.random.default_rng(705)
    d = pd.DataFrame({"x": rng.normal(0, 1, 12), "g": ["a"] * 6 + ["b"] * 5 + ["c"]})
    d["y"] = d.x + rng.normal(0, 1, 12)
    return ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "lm",
                  {"dependent": ["y"], "predictors": ["x", "g"]}))


def test_aud12_03_value_rule_statuses_are_rechecked(r_session, tmp_path):
    res = _unit_leverage(r_session, tmp_path)
    for check, new in (("Leverage (largest hat value)", "no_detected_concern"),
                       ("Rank / aliasing", "review_recommended")):
        bad = AnalysisResult.from_dict(res.to_dict())
        for row in bad.values["supplement"]["assessment"]:
            if row["check"] == check:
                row["status"] = new
        with pytest.raises(TypedResultError, match="does not follow its rule"):
            typed_record(bad)
    bad = AnalysisResult.from_dict(res.to_dict())
    bad.values["supplement"]["assessment"][0]["rule"] = "anything goes"
    with pytest.raises(TypedResultError, match="undeclared assessment rule"):
        typed_record(bad)


def test_aud12_03_nb2_excess_zero_status_rechecked(r_session, tmp_path):
    rng = np.random.default_rng(1206)
    d = pd.DataFrame({"x": rng.normal(0, 1, 80)})
    d["y"] = rng.negative_binomial(2, 2 / (2 + np.exp(0.5 + 0.4 * d.x)))
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "glm_nb2",
                 {"dependent": ["y"], "predictors": ["x"]}))
    bad = AnalysisResult.from_dict(res.to_dict())
    t = next(t for t in bad.tables if t.name == "Assumption assessment")
    i, j = t.columns.index("check"), t.columns.index("status")
    for r in t.rows:
        if r[i] == "Excess zeros":
            r[j] = "serious_concern"
    with pytest.raises(TypedResultError, match="does not follow its rule"):
        typed_record(bad)


def test_aud12_04_unit_leverage_message_and_no_plot_warnings(r_session, tmp_path):
    res = _unit_leverage(r_session, tmp_path)
    lev = [m for m in res.messages if "leverage 1" in m]
    assert len(lev) == 1 and "standardized residual are undefined" in lev[0]
    assert not [m for m in res.messages if "non-finite" in m or "Removed" in m]
    rec = typed_record(res)
    out = next(x for x in rec["assessment"] if x["check"].startswith("Outlying"))
    assert out["status"] == "not_assessable" and "leverage 1" in out["reason"]          # AUD12-05: a real reason


def test_aud12_05_items_carry_n_package_and_consistent_kind(r_session, tmp_path):
    rng = np.random.default_rng(1207)
    d = pd.DataFrame({"y": rng.normal(0, 1, 30), "g": np.repeat(["a", "b", "c"], 10)})
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_oneway",
                              {"dependent": ["y"], "factors": ["g"]})))
    lev = next(x for x in rec["assessment"] if x["check"].startswith("Equal variances"))
    assert lev["n"] == 30 and lev["package"]["name"] == "car" and lev["package"]["version"]
    rn = next(x for x in rec["assessment"] if x["check"] == "Residual normality")
    assert rn["kind"] == "assumption" and rn["package"]["name"] == "stats"


def test_aud12_05_historical_results_list_omitted_checks():
    raw = json.loads((A3 / "alpha2" / "alpha2_results.json").read_text(encoding="utf-8"))
    anc = typed_record(AnalysisResult.from_dict(raw["ancova"]), origin="migrated")
    slopes = [x for x in anc["assessment"] if x["check"] == "Homogeneity of regression slopes"]
    assert len(slopes) == 1 and slopes[0]["status"] in ("no_detected_concern", "review_recommended")
    rn = [x for x in anc["assessment"] if x["check"] == "Residual normality"]
    assert rn and rn[0]["status"] == "unavailable" and "version" in rn[0]["reason"]


def test_aud12_05_missing_logistic_columns_are_unavailable(r_session, tmp_path):
    rng = np.random.default_rng(1208)
    d = pd.DataFrame({"x": rng.normal(0, 1, 60)})
    d["y"] = (rng.random(60) < 1 / (1 + np.exp(-d.x))).astype(int)
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous"}), "logistic", {"dependent": ["y"], "predictors": ["x"]},
                 {"event": 1.0}))
    bad = AnalysisResult.from_dict(res.to_dict())
    t = next(t for t in bad.tables if t.name == "Model fit")
    keep = [i for i, c in enumerate(t.columns) if c not in ("separation", "events_per_parameter")]
    t.columns = [t.columns[i] for i in keep]
    t.rows = [[r[i] for i in keep] for r in t.rows]
    rec = typed_record(bad)
    for c in ("Separation", "Events per parameter"):
        assert next(x for x in rec["assessment"] if x["check"] == c)["status"] == "unavailable"


# ------------------------------------------------------------------------------------------------ AUD12-06

def test_aud12_06_a07_nb2_expected_zeros_against_own_formula(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(1209)
    d = pd.DataFrame({"x": rng.normal(0, 1, 120)})
    d["y"] = rng.negative_binomial(1.5, 1.5 / (1.5 + np.exp(0.3 + 0.5 * d.x)))
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "glm_nb2",
                 {"dependent": ["y"], "predictors": ["x"]}))
    theta = tab(res, "Model fit")[0]["theta"]
    f = sm.GLM(d.y, sm.add_constant(d.x), family=sm.families.NegativeBinomial(alpha=1 / theta)).fit(tol=1e-13)
    mu = f.fittedvalues
    p0 = (theta / (theta + mu)) ** theta
    z = ((d.y == 0).sum() - p0.sum()) / np.sqrt((p0 * (1 - p0)).sum())
    row = next(r for r in tab(res, "Assumption assessment") if r["check"] == "Excess zeros")
    assert row["statistic"] == pytest.approx(z, rel=1e-5)


def test_aud12_06_a09_events_per_parameter_boundary(r_session, tmp_path):
    rng = np.random.default_rng(1210)
    d = pd.DataFrame({"x": rng.normal(0, 1, 40)})
    d["y"] = 0
    d.loc[rng.choice(40, 7, replace=False), "y"] = 1                     # 7 events / 1 slope: EPP 7 (between 5 and 10)
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"x": "continuous"}), "logistic",
                              {"dependent": ["y"], "predictors": ["x"]}, {"event": 1.0})))
    e = next(x for x in rec["assessment"] if x["check"] == "Events per parameter")
    assert e["value"] == 7 and e["status"] == "review_recommended"


def test_aud12_06_a13_gvif_for_a_factor_against_determinant_formula(r_session, tmp_path):
    rng = np.random.default_rng(1211)
    n = 90
    d = pd.DataFrame({"x": rng.normal(0, 1, n), "g": rng.choice(["a", "b", "c"], n)})
    d["x"] += (d.g == "b") * 1.5
    d["y"] = d.x + rng.normal(0, 1, n)
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "lm",
                              {"dependent": ["y"], "predictors": ["x", "g"]})))
    X = np.c_[d.x, (d.g == "b").astype(float), (d.g == "c").astype(float)]
    R = np.corrcoef(X, rowvar=False)
    det = np.linalg.det
    gvif_x = det(R[:1, :1]) * det(R[1:, 1:]) / det(R)
    gvif_g = det(R[1:, 1:]) * det(R[:1, :1]) / det(R)
    want = max(gvif_x, gvif_g ** (1 / (2 * 2)) ** 2)                        # (GVIF^(1/(2 df)))^2, df(g) = 2
    vif = next(x for x in rec["assessment"] if x["check"].startswith("Multicollinearity"))
    assert vif["value"] == pytest.approx(want, rel=1e-8)


def test_aud12_06_a14_mixed_box_m_is_unavailable(r_session, tmp_path):
    rng = np.random.default_rng(1212)
    g = np.array(["a"] * 6 + ["b"] * 6)
    Y = 10 + rng.normal(0, 2, (12, 1)) + np.array([0, 1.0, 2.0]) + rng.normal(0, 1, (12, 3))
    rec = typed_record(ok(run(r_session, load(tmp_path, _long(Y, g), {"y": "continuous"}), "anova_mixed",
                              {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["g"]})))
    x = next(x for x in rec["assessment"] if x["check"].startswith("Equal covariance matrices"))
    assert x["status"] == "unavailable" and "Box" in x["reason"]


@pytest.mark.parametrize("tamper", ["not_converged", "ratio_ci"])
def test_aud12_06_a15_t02_glm_convergence_and_ratio_interval(r_session, tmp_path, tamper):
    rng = np.random.default_rng(1213)
    d = pd.DataFrame({"x": rng.normal(0, 1, 60)})
    d["y"] = rng.poisson(np.exp(0.4 + 0.3 * d.x))
    res = ok(run(r_session, load(tmp_path, d, {"x": "continuous", "y": "continuous"}), "glm_poisson",
                 {"dependent": ["y"], "predictors": ["x"]}))
    bad = AnalysisResult.from_dict(res.to_dict())
    if tamper == "not_converged":
        t = next(t for t in bad.tables if t.name == "Model fit")
        t.rows[0][t.columns.index("converged")] = False
        c = next(x for x in typed_record(bad)["assessment"] if x["check"] == "Convergence")
        assert c["status"] == "serious_concern"
    else:
        t = next(t for t in bad.tables if t.name == "Coefficients")
        t.rows[1][t.columns.index("ratio_ci_low")] *= 0.9
        with pytest.raises(TypedResultError, match="exp of the log-scale interval"):
            typed_record(bad)
