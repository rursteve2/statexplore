"""v1.5.1 corrective workstream `routes` (pooled MI routes): SX150-AUD-007, -008, -009, -011, -012, -013, -014.

Every finding has a test that is red on the released v1.5.0 source (241076d) and green on the candidate, with an
oracle independent of the application: SciPy t tails / numpy Rubin algebra written here, native R (stats::t.test,
lm, mice::pool.scalar, p.adjust) pinned in tests/fixtures/v151/SX150-AUD-007 and SX150-AUD-014 (generator scripts
and how they were run in their README), the actual R worker for R NA serialization, and math.exp / mpmath for
representability. Positive controls keep the valid cases' numbers unchanged.
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import pooling as P
from statexplore.mi import records
from statexplore.mi import results as RS
from statexplore.mi import routes as R
from statexplore.mi import sensitivity as S

FX = Path(__file__).parent / "fixtures" / "v151"
PF07 = Path(__file__).parent / "fixtures" / "v150" / "V15-PF07"


def _ds(raw: pd.DataFrame, cat=(), labels=None) -> Dataset:
    metas = []
    for i, c in enumerate(raw):
        is_cat = c in cat
        storage = Storage.STRING if is_cat and raw[c].dtype == object else Storage.NUMERIC
        metas.append(VariableMeta(c, make_alias(i), storage, Measure.NOMINAL if is_cat else Measure.CONTINUOUS))
    ds = Dataset(raw, metas, SourceInfo(path="synthetic.csv", format="csv"))
    for c, lab in (labels or {}).items():
        ds.var(c).value_labels = dict(lab)
    return ds


class _NoR:
    """A worker that must not be reached (the route refuses before R)."""

    def run(self, *a, **k):  # pragma: no cover - reaching it is the failure
        raise AssertionError("R reached although the route must refuse first")


# ---- independent Rubin / Barnard-Rubin algebra (written here, not the app's pooling module) -----------------------

def _rubin(Q, U, dfcom):
    Q, U = np.asarray(Q, float), np.asarray(U, float)
    m = len(Q)
    qbar, ubar = Q.mean(), U.mean()
    b = Q.var(ddof=1)
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t
    nu_old = (m - 1) / lam ** 2
    nu_obs = (dfcom + 1) / (dfcom + 3) * dfcom * (1 - lam)
    return qbar, math.sqrt(t), 1 / (1 / nu_old + 1 / nu_obs)


# ===================================================================================================== SX150-AUD-007

def _aud007_case(alt, mu=3.3, level=0.95):
    d = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8., 9., np.nan]}))
    frames = [d.raw.fillna({"y": v}) for v in (4., 6.)]
    q = [float(np.mean(f.y)) for f in frames]
    u = [float(np.var(f.y, ddof=1) / len(f)) for f in frames]
    fits = [{"status": "ok", "rows": [str(i) for i in f.index], "n": len(f), "est": [a], "V": [[b]], "df_com": len(f) - 1,
             "levels": {}} for f, a, b in zip(frames, q, u)]
    spec = R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": mu, "alternative": alt, "conf": level},
                            level=level)
    prep = R.prepare(d, spec, frames)
    rec = R.assemble(d, spec, prep["route"], {"fits": fits}, R.SetIdentity(), 2)
    return rec, q, u


@pytest.mark.parametrize("alt", ["greater", "less", "two.sided"])
def test_SX150_AUD_007_pooled_p_and_bound_follow_the_selected_alternative_scipy_oracle(alt):
    rec, q, u = _aud007_case(alt)
    qbar, se, df = _rubin(q, u, 9)
    st = (qbar - 3.3) / se
    p = {"greater": stats.t.sf(st, df), "less": stats.t.cdf(st, df), "two.sided": 2 * stats.t.sf(abs(st), df)}[alt]
    t = rec["terms"][0]
    assert rec["status"] == "ok" and t["alternative"] == alt and rec.get("alternative") == alt
    assert t["p"] == pytest.approx(p, rel=1e-12)
    if alt == "greater":
        assert t["ci_low"] == pytest.approx(qbar - stats.t.ppf(0.95, df) * se, rel=1e-12) and t["ci_high"] == "Inf"
    elif alt == "less":
        assert t["ci_low"] == "-Inf" and t["ci_high"] == pytest.approx(qbar + stats.t.ppf(0.95, df) * se, rel=1e-12)
    else:
        assert [t["ci_low"], t["ci_high"]] == pytest.approx([qbar - stats.t.ppf(0.975, df) * se,
                                                             qbar + stats.t.ppf(0.975, df) * se], rel=1e-12)
    # the decision at 0.05 reverses for 'greater' (one-sided p 0.041 vs the two-sided 0.082 the release reported)
    if alt == "greater":
        assert t["p"] < 0.05 < 2 * t["p"]
    # display and stored / exported tables label the sidedness; notes state H1 and the bound convention
    disp = records.display(records.seal(rec))
    cols = disp["pooled"]["columns"]
    if alt == "two.sided":
        assert cols[3] == "95% CI" and cols[6] == "p"
    else:
        assert cols[3] == f"95% one-sided CI ({alt})" and cols[6] == f"p (one-sided, {alt})"
        assert any(f"Alternative hypothesis as selected: {alt}" in n for n in disp["notes"])
        assert ("[L, Inf)" if alt == "greater" else "(-Inf, U]") in t["interval"]
        tab = RS._tables(disp)[0]
        assert tab.columns[3] == cols[3] and ("∞" in tab.rows[0][3] or "Inf" in tab.rows[0][3])


def test_SX150_AUD_007_boundary_and_deep_tail_beta_oracle():
    from scipy import special
    # exact boundary: estimate == null -> one-sided p = 0.5 in both directions
    rec, q, u = _aud007_case("greater", mu=5.0)
    assert rec["terms"][0]["stat"] == 0.0 and rec["terms"][0]["p"] == 0.5
    rec, q, u = _aud007_case("less", mu=5.0)
    assert rec["terms"][0]["p"] == 0.5
    # deep tail ('greater' p ~ 1e-13, 'less' p ~ 1): log p against the incomplete-beta form of the t tail,
    # P(T > t) = I_{df / (df + t^2)}(df / 2, 1 / 2) / 2 (an identity the app's tail code does not use)
    rec, q, u = _aud007_case("greater", mu=-60.0)
    qbar, se, df = _rubin(q, u, 9)
    st = (qbar + 60.0) / se
    lp = math.log(special.betainc(df / 2, 0.5, df / (df + st * st)) / 2)
    assert lp < math.log(1e-10)
    t = rec["terms"][0]
    assert t["log_p"] == pytest.approx(lp, rel=1e-9)
    rec2, *_ = _aud007_case("less", mu=-60.0)
    assert rec2["terms"][0]["log_p"] == pytest.approx(math.log1p(-math.exp(lp)), abs=1e-15)


@pytest.fixture(scope="module")
def pf07(tmp_path_factory):
    from tests.test_v150_pool_routes_core import _completed, _dataset

    tmp = tmp_path_factory.mktemp("pf07v151")
    ds = _dataset(tmp)
    return ds, _completed(ds), tmp


AUD007 = json.loads((FX / "SX150-AUD-007" / "expected.json").read_text(encoding="utf-8"))
_SPEC007 = {"t_one_sample": {"dependent": ["y"]}, "t_independent": {"dependent": ["y"], "group": ["grp"]},
            "t_welch": {"dependent": ["y"], "group": ["grp"]}, "t_paired": {"first": ["post"], "second": ["pre"]},
            "prop_one": {"outcome": ["ybin"]}}


def _spec007(c):
    opts = {"alternative": c["alt"], "conf": c["level"]}
    if "mu" in c:
        opts["mu"] = c["mu"]
    if "p0" in c:
        opts.update(p0=c["p0"], event=1)
    return R.MIAnalysisSpec(c["key"], _SPEC007[c["key"]], opts, level=c["level"])


def _num(x):
    return {"Inf": math.inf, "-Inf": -math.inf}.get(x, x)


@pytest.mark.r
@pytest.mark.parametrize("cid", sorted(AUD007))
def test_SX150_AUD_007_native_R_pooled_one_sided_and_complete_case(r_worker, pf07, cid):
    """Real fits of the production body on the fixed mice completions vs plain t.test + mice::pool.scalar + pt/qt
    (pooled) and t.test(alternative, conf.level) on the complete cases (the inherited single-fit convention)."""
    ds, comp, tmp = pf07
    c = AUD007[cid]
    spec = _spec007(c)
    rec = R.run(r_worker, ds, spec, comp, R.SetIdentity(set_id="PF07"), workdir=tmp / f"a7{cid}")
    assert rec["status"] in ("ok", "warning"), rec.get("message")
    t = rec["terms"][0]
    o = c["pooled"]
    assert t["alternative"] == c["alt"] and t["level"] == c["level"]
    for k in ("qbar", "se", "df"):
        assert t[k] == pytest.approx(o[k], rel=1e-9), k
    assert t["log_p"] == pytest.approx(o["log_p"], rel=1e-9, abs=1e-12)
    for k in ("ci_low", "ci_high"):
        if isinstance(o[k], str):
            assert t[k] == o[k]
        else:
            assert t[k] == pytest.approx(o[k], rel=1e-9), k
    cc = R.complete_case(r_worker, ds, spec, workdir=tmp / f"a7cc{cid}")
    assert cc["status"] == "ok", cc.get("message")
    ct, oc = cc["terms"][0], c["complete_case"]
    assert ct["estimate"] == pytest.approx(oc["estimate"], rel=1e-9) and cc.get("alternative") == c["alt"]
    assert ct["p"] == pytest.approx(oc["p"], rel=1e-9)
    for k in ("ci_low", "ci_high"):
        assert _num(ct[k]) == (_num(oc[k]) if isinstance(oc[k], str) else pytest.approx(oc[k], rel=1e-9)), k


# ===================================================================================================== SX150-AUD-008

def _group_data():
    g = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8.], "g": ["A", "A", "A", "B", "B", "B", "A", None]}), ("g",))
    return g, [g.raw.fillna({"g": v}) for v in ("A", "B")]


@pytest.mark.parametrize("key,opts", [("t_independent", {}), ("t_welch", {}),
                                      ("equivalence_tost", {"design": "welch", "lower": -1.0, "upper": 1.0}),
                                      ("noninferiority", {"design": "welch", "margin": -1.0})])
def test_SX150_AUD_008_imputed_group_membership_is_refused_with_typed_id(key, opts):
    g, frames = _group_data()
    spec = R.MIAnalysisSpec(key, {"dependent": ["y"], "group": ["g"]}, opts)
    with pytest.raises(R.RouteRefusal) as e:
        R.prepare(g, spec, frames)
    assert (e.value.reason, e.value.capability_id) == ("group_imputed", "mi.option.group_imputed")
    assert "never imputed" in e.value.message and "g" in e.value.message
    rec = R.run(_NoR(), g, spec, frames, R.SetIdentity())
    assert (rec["status"], rec["capability_id"]) == ("refused", "mi.option.group_imputed")
    from statexplore.core import registry

    assert "never imputed" in registry.refusal_id("mi.option.group_imputed")


def test_SX150_AUD_008_positive_control_observed_group_with_imputed_outcome_is_accepted():
    g = _ds(pd.DataFrame({"y": [1., 2., np.nan, 4., 5., 6., 7., 8.], "g": ["A", "A", "A", "B", "B", "B", "A", "B"]}),
            ("g",))
    frames = [g.raw.fillna({"y": v}) for v in (2.5, 3.5)]
    for key in ("t_independent", "t_welch"):
        prep = R.prepare(g, R.MIAnalysisSpec(key, {"dependent": ["y"], "group": ["g"]}), frames)
        assert len(prep["frames"]) == 2
    # a factor of a regression / ANOVA is a predictor, not group membership: imputing it stays allowed (contract)
    gg, fr = _group_data()
    R.prepare(gg, R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["g"]}), fr)


# ===================================================================================================== SX150-AUD-009

class _Recorder:
    def __init__(self, w):
        self.w, self.raw = w, None

    def run(self, *a, **k):
        resp = self.w.run(*a, **k)
        self.raw = copy.deepcopy(resp.result)
        return resp


@pytest.mark.r
def test_SX150_AUD_009_native_R_NA_estimate_gives_typed_nonestimable_result(r_worker, tmp_path):
    # prop_one: every observed value is 'No' and every imputation imputes 'No' (k = 0 in every completed dataset:
    # the logit is not finite; the factor levels agree, so the levels check does not catch it)
    d = _ds(pd.DataFrame({"b": [0.] * 10 + [np.nan, np.nan]}), ("b",), {"b": {0: "No", 1: "Yes"}})
    spec = R.MIAnalysisSpec("prop_one", {"outcome": ["b"]}, {"event": 1, "p0": 0.5})
    frames = [d.raw.fillna({"b": 0.}), d.raw.fillna({"b": 0.})]
    w = _Recorder(r_worker)
    rec = R.run(w, d, spec, frames, R.SetIdentity(), workdir=tmp_path / "p")
    # the actual worker serialization of R NA_real_ (jsonlite na = "null")
    assert w.raw["fits"][0]["status"] == "ok" and w.raw["fits"][0]["est"] == [None] and w.raw["fits"][0]["V"] == [[None]]
    assert (rec["status"], rec["reason"], rec.get("affected_imputations")) == ("nonestimable", "nonfinite", [1, 2]), rec
    assert "terms" not in rec and "withheld" in rec["message"] and "proportion of 0 or 1" in rec["message"]
    p1 = rec["per_imputation"][0]
    assert p1["nonestimable"] == ["estimate", "variance"] and p1["estimates"] == {"proportion": None}
    records.seal(rec)                                     # storable typed record
    # mixed case (k = 0 in dataset 1 only): the event category is absent there, a typed refusal already in v1.5.0
    w = _Recorder(r_worker)
    mixed = R.run(w, d, spec, [d.raw.fillna({"b": 0.}), d.raw.fillna({"b": 1.})], R.SetIdentity(),
                  workdir=tmp_path / "p2")
    assert w.raw["fits"][0]["est"] == [None] and w.raw["fits"][1]["est"][0] is not None
    assert (mixed["status"], mixed["reason"]) == ("refused", "incompatible_coding")
    # perfect correlation in completed dataset 1 (|r| = 1: Fisher z not finite)
    x = [float(i) for i in range(1, 11)]
    c = _ds(pd.DataFrame({"x": x, "y": [2 * v for v in x[:8]] + [np.nan, np.nan]}))
    cf = [c.raw.fillna({"y": pd.Series({8: 18., 9: 20.})}), c.raw.fillna({"y": pd.Series({8: 15., 9: 25.})})]
    w = _Recorder(r_worker)
    rc = R.run(w, c, R.MIAnalysisSpec("cor_pair", {"x": ["x"], "y": ["y"]}, {"method": "pearson"}), cf,
               R.SetIdentity(), workdir=tmp_path / "c")
    assert w.raw["fits"][0]["est"] == [None]
    assert (rc["status"], rc["reason"], rc["affected_imputations"]) == ("nonestimable", "nonfinite", [1])


def test_SX150_AUD_009_null_variance_df_and_statistic_are_nonestimable_not_TypeError():
    g = _ds(pd.DataFrame({"y": [1., 2., 3.]}))
    base = {"status": "ok", "rows": ["0", "1", "2"], "n": 3, "levels": {}}
    sp = R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]})
    for bad in ({"est": [None], "V": [[None]], "df_com": 2}, {"est": [1.0], "V": [[None]], "df_com": 2},
                {"est": [1.0], "V": [[0.1]], "df_com": None}, {"est": [1.0], "V": [], "df_com": 2},
                {"est": [1.0], "V": [[0.1, 0.2]], "df_com": 2}):
        ok = {**base, "est": [1.1], "V": [[0.1]], "df_com": 2}
        r = R.assemble(g, sp, R.route_for("t_one_sample"), {"fits": [ok, {**base, **bad}]}, R.SetIdentity(), 2)
        assert (r["status"], r["reason"], r["affected_imputations"]) == ("nonestimable", "nonfinite", [2]), bad
    chi = {**base, "stat": None, "stat_df": 1, "dims": [2, 2], "min_expected": 5}
    r = R.assemble(g, R.MIAnalysisSpec("assoc_table", {"row": ["y"], "col": ["y"]}, {"test": "chisq"}),
                   R.route_for("assoc_table"), {"fits": [chi, chi]}, R.SetIdentity(), 2)
    assert (r["status"], r["affected_imputations"]) == ("nonestimable", [1, 2])
    # positive control: finite values pool exactly as before
    ok = {**base, "est": [1.0], "V": [[0.1]], "df_com": 2}
    ok2 = {**base, "est": [1.2], "V": [[0.12]], "df_com": 2}
    r = R.assemble(g, sp, R.route_for("t_one_sample"), {"fits": [ok, ok2]}, R.SetIdentity(), 2)
    qbar, se, df = _rubin([1.0, 1.2], [0.1, 0.12], 2)
    assert r["status"] == "ok" and r["terms"][0]["qbar"] == pytest.approx(qbar) and r["terms"][0]["df"] == \
        pytest.approx(df, rel=1e-12)


# ===================================================================================================== SX150-AUD-011

def _term(level, lo, hi, status="ok"):
    t = {"term": "mean", "term_r": "mean", "status": status, "qbar": 1., "ci_low": lo, "ci_high": hi, "null": 0.,
         "fmi": .1, "level": level, "alternative": "two.sided"}
    return t if status == "ok" else {**t, "qbar": None, "ci_low": None, "ci_high": None, "fmi": None}


def test_SX150_AUD_011_plan_comparison_requires_the_complete_specification():
    a = {"status": "ok", "level": .90, "spec": R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, level=.90).to_dict(),
         "terms": [_term(.90, .1, 1.9)]}
    b = {"status": "ok", "level": .99, "spec": R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, level=.99).to_dict(),
         "terms": [_term(.99, -.4, 2.4)]}
    out = S.compare_plans(a, b)
    assert (out["status"], out["reason"]) == ("refused", "different_analysis") and "confidence level" in out["message"]
    for field, va, vb in (("contrasts", {}, {"c": {"mean": 1}}), ("joint_tests", {}, {"j": ["mean"]}),
                          ("prediction_grid", [], [{"x": 1}]), ("options", {"alternative": "two.sided"},
                                                                 {"alternative": "greater"})):
        aa, bb = copy.deepcopy(a), copy.deepcopy(a)
        aa["spec"][field], bb["spec"][field] = va, vb
        assert S.compare_plans(aa, bb)["status"] == "refused", field
    # different analysis view (sample flow) is refused too
    aa, bb = copy.deepcopy(a), copy.deepcopy(a)
    aa["sample_flow"] = {"rows_in_view": 80, "complete_cases_original": 50, "missing_cells": {"y": 30}}
    bb["sample_flow"] = {"rows_in_view": 79, "complete_cases_original": 50, "missing_cells": {"y": 29}}
    assert "analysis view" in S.compare_plans(aa, bb)["message"]
    # same complete specification: compared; a nonestimable term row is reported, never arithmetic on None
    bb = copy.deepcopy(a)
    bb["terms"] = [_term(.90, None, None, status="nonestimable")]
    out = S.compare_plans(a, bb)
    assert out["status"] == "ok" and out["terms"][0]["status"] == "nonestimable"
    assert out["terms"][0]["conclusion_agrees"] is None and "identical complete analysis specification" in out["note"]
    tab = RS.sensitivity_tables({**out, "kind": "alternative_plan"})[0]
    assert tab.rows[0][-1] == "n/e"


@pytest.mark.r
def test_SX150_AUD_011_native_sealed_records_with_different_levels_are_not_compared(r_worker, pf07):
    ds, comp, tmp = pf07
    a = R.run(r_worker, ds, R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 4.0}, level=.90),
              comp[:3], R.SetIdentity(set_id="A"), workdir=tmp / "a11a")
    b = R.run(r_worker, ds, R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 4.0}, level=.99),
              comp[2:], R.SetIdentity(set_id="B"), workdir=tmp / "a11b")
    out = S.compare_plans(records.verify(records.seal(a)), records.verify(records.seal(b)))
    assert out["status"] == "refused" and "confidence level" in out["message"]
    c = R.run(r_worker, ds, R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 4.0}, level=.90),
              comp[2:], R.SetIdentity(set_id="C"), workdir=tmp / "a11c")
    ok = S.compare_plans(records.verify(records.seal(a)), records.verify(records.seal(c)))
    assert ok["status"] == "ok" and ok["terms"][0]["estimate_a"] == a["terms"][0]["qbar"]


def test_SX150_AUD_011_locked_grid_is_bound_to_its_base_result_term_and_analysis():
    spec = R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x"]})
    rec = {"record_digest": "d1", "identity": {"set_id": "s1"}}
    plan = S.SensitivityPlan("y", "outcome_units", (-1.0, 0.0, 1.0), binding=S.plan_binding(rec, spec, "x"))
    legacy = S.SensitivityPlan("y", "outcome_units", (-1.0, 0.0, 1.0), created_at=plan.created_at)
    assert plan.plan_hash() != legacy.plan_hash() and plan.to_dict()["binding"]["term"] == "x"
    assert "binding" not in legacy.to_dict()                       # v1.5.0 plans hash and serialize as before
    assert S.binding_mismatch(plan, rec, spec, "x") == ""
    assert "compared term" in S.binding_mismatch(plan, rec, spec, "(Intercept)")
    assert "pooled result" in S.binding_mismatch(plan, {**rec, "record_digest": "d2"}, spec, "x")
    assert "imputation set" in S.binding_mismatch(plan, {**rec, "identity": {"set_id": "s2"}}, spec, "x")
    spec2 = R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x"]}, level=.9)
    assert "fixed analysis" in S.binding_mismatch(plan, rec, spec2, "x")
    assert S.binding_mismatch(legacy, rec, spec, "x")              # an unbound plan is never applied silently
    # the API refuses a bound plan for another analysis / term before anything runs
    d = _ds(pd.DataFrame({"y": [1., np.nan, 3.], "x": [1., 2., 3.]}))
    out = S.delta_sensitivity(_NoR(), d, spec, plan, [S.Scenario(v, []) for v in (-1.0, 0.0, 1.0)], term="(Intercept)")
    assert (out["status"], out["reason"]) == ("refused", "plan_binding")


# ===================================================================================================== SX150-AUD-012

def test_SX150_AUD_012_back_transformation_uses_the_true_double_limit():
    s = P.ScalarPool(status="ok", qbar=709.5, ci_low=709.1, ci_high=709.7)
    r = R._transform("log", "ratio", s)
    from decimal import Decimal, localcontext

    with localcontext() as ctx:                          # 50-digit decimal exp: independent of the float exp used
        ctx.prec = 50
        exp = {k: float(Decimal(v).exp()) for k, v in (("estimate", 709.5), ("ci_low", 709.1), ("ci_high", 709.7))}
    assert {k: r[k] for k in exp} == pytest.approx(exp, rel=1e-15) and "overflow" not in r
    lim = math.log(np.finfo(float).max)
    s = P.ScalarPool(status="ok", qbar=lim - 1e-12, ci_low=700.0, ci_high=lim + 1e-9)
    r = R._transform("log", "ratio", s)
    assert math.isfinite(r["estimate"]) and r["ci_high"] == "Inf" and r["overflow"] == ["ci_high"]
    s = P.ScalarPool(status="ok", qbar=1.0, ci_low=0.0, ci_high=math.inf)       # unbounded interval: not overflow
    r = R._transform("log", "ratio", s)
    assert r["ci_high"] == "Inf" and "overflow" not in r and r["estimate"] == math.e


def test_SX150_AUD_012_prediction_response_scale_limits():
    # log link just below the limit is finite; above it is an overflow labelled as such (link value kept)
    vp = P.pool_vector([[709.4], [709.6]], [[[1e-6]], [[1e-6]]], 50, ["(Intercept)"])
    sp = R.MIAnalysisSpec("glm_poisson", {}, prediction_grid=[{"x": 0.0}])
    pred = {"pred": {"coef": ["(Intercept)"], "X": [[1.0]], "offset": None}}
    d = _ds(pd.DataFrame({"x": [0.0, 1.0]}))
    (pr,) = R.predictions(d, sp, [pred, pred], vp)
    assert pr["response"]["estimate"] == pytest.approx(math.exp(709.5), rel=1e-12)
    assert pr["link_estimate"] == pytest.approx(709.5)
    vp2 = P.pool_vector([[709.7], [709.9]], [[[1e-6]], [[1e-6]]], 50, ["(Intercept)"])
    (pr2,) = R.predictions(d, sp, [pred, pred], vp2)
    assert pr2["response"]["estimate"] == "Inf" and "estimate" in pr2["response"]["overflow"]
    # logit link with an unbounded pooled interval: the probability bounds stay in [0, 1]
    vp3 = P.pool_vector([[1.0], [1.2]], [[[0.1]], [[0.1]]], 1e-3, ["(Intercept)"])
    assert vp3.scalars[0].ci_high == math.inf
    (pr3,) = R.predictions(d, R.MIAnalysisSpec("logistic", {}, prediction_grid=[{"x": 0.0}]), [pred, pred], vp3)
    assert pr3["response"]["ci_low"] == 0.0 and pr3["response"]["ci_high"] == 1.0


# ===================================================================================================== SX150-AUD-013

def _margin_rec(key, opts, est=0.05, v=0.01):
    g = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8.], "g": ["A"] * 4 + ["B"] * 4}), ("g",))
    sp = R.MIAnalysisSpec(key, {"dependent": ["y"], "group": ["g"]}, {"design": "welch", "alpha": .05, **opts})
    f = {"status": "ok", "rows": [str(i) for i in range(8)], "n": 8, "est": [est], "V": [[v]], "df_com": 6, "levels": {}}
    f2 = {**f, "est": [est + 0.02]}
    return R.assemble(g, sp, R.route_for(key), {"fits": [f, f2]}, R.SetIdentity(), 2, df_rule="min")


@pytest.mark.parametrize("key,opts", [("equivalence_tost", {"lower": -1.0, "upper": 1.0}),
                                      ("equivalence_tost", {"lower": -0.1, "upper": 0.1}),
                                      ("noninferiority", {"margin": -0.5, "direction": "higher_better"}),
                                      ("noninferiority", {"margin": 0.5, "direction": "lower_better"}),
                                      ("noninferiority", {"margin": 0.3, "direction": "higher_better"})])
def test_SX150_AUD_013_margin_test_is_on_the_standard_display_and_export_tables(key, opts):
    from statexplore.core import numfmt

    rec = _margin_rec(key, opts)
    qbar, se, df = _rubin([0.05, 0.07], [0.01, 0.01], 6)
    disp = records.display(records.seal(rec))
    names = [t.name for t in RS._tables(disp)]
    assert "Equivalence / noninferiority test (pooled)" in names
    row = disp["margin_test"]["rows"][0]
    if key == "equivalence_tost":
        pl = stats.t.sf((qbar - opts["lower"]) / se, df)
        pu = stats.t.cdf((qbar - opts["upper"]) / se, df)
        assert row[4] == numfmt.fmt_p(pl, log10_p=math.log10(pl)) and row[5] == numfmt.fmt_p(pu, log10_p=math.log10(pu))
        assert row[6] == numfmt.fmt_p(max(pl, pu), log10_p=math.log10(max(pl, pu)))
        assert "90% CI" in disp["margin_test"]["columns"][7]
        assert row[-1] == ("equivalence demonstrated (both one-sided pooled tests reject)" if max(pl, pu) < .05
                           else "equivalence not demonstrated")
    else:
        hb = opts["direction"] == "higher_better"
        z = (qbar - opts["margin"]) / se
        p = stats.t.sf(z, df) if hb else stats.t.cdf(z, df)
        assert row[4] == numfmt.fmt_p(p, log10_p=math.log10(p))
        bound = qbar - stats.t.ppf(.95, df) * se if hb else qbar + stats.t.ppf(.95, df) * se
        assert row[5] == numfmt.fmt_num(bound) and ("95% one-sided " + ("lower" if hb else "upper")) in \
            disp["margin_test"]["columns"][5]
        assert row[-1].startswith("noninferiority demonstrated" if p < .05 else "noninferiority not demonstrated")
    assert any("Nonsignificance of the ordinary test is never equivalence" in n for n in disp["notes"])
    # stored values unchanged (only displayed)
    assert rec["margin_test"]["status"] == "ok"


def test_SX150_AUD_013_nonestimable_margin_test_and_records_without_extras_display_as_before():
    rec = _margin_rec("equivalence_tost", {"lower": -1.0, "upper": 1.0}, v=0.0, est=0.05)
    rec["margin_test"] = {"status": "nonestimable", "reason": "zero_total_variance"}
    disp = records.display(rec)
    assert disp["margin_test"]["rows"][0][1:] == ["nonestimable", "zero_total_variance"]
    plain, *_ = _aud007_case("two.sided")
    assert [t.name for t in RS._tables(records.display(records.seal(plain)))] == [
        "Pooled estimates (Rubin's rules)", "Variance components", "Per-imputation estimates"]


def test_SX150_AUD_013_adjacent_contrasts_marginal_means_and_predictions_are_displayed():
    rec = {"production_key": "anova_oneway", "m": 2, "status": "ok", "level": .95, "terms": [],
           "contrasts": [{"name": "c1", "status": "ok", "qbar": 1.0, "se": .5, "ci_low": 0.0, "ci_high": 2.0, "df": 10.0,
                          "p": .07, "log_p": math.log(.07)},
                         {"name": "c2", "status": "refused", "reason": "unknown_terms", "terms": ["z"]}],
           "marginal_means": [{"factor": "g", "adjust": "bonferroni", "adjustment": "Bonferroni over ...",
                               "means": [{"category": "A", "status": "ok", "qbar": 1.0, "se": .1, "ci_low": .8,
                                          "ci_high": 1.2, "df": 9.0, "p": 1e-5, "log_p": math.log(1e-5)}],
                               "pairwise": [{"contrast": "A - B", "status": "ok", "qbar": .3, "se": .1, "ci_low": .1,
                                             "ci_high": .5, "df": 9.0, "p": .01, "log_p": math.log(.01),
                                             "p_bonferroni": .03, "p_adjusted": .03}]}],
           "predictions": [{"values": {"x": 1}, "status": "ok", "link_estimate": 0.5, "offset": 0.0, "ci_low": .1,
                            "ci_high": .9, "response": {"estimate": .62, "ci_low": .52, "ci_high": .71}}]}
    disp = records.display(rec)
    assert [r[0] for r in disp["contrasts"]["rows"]] == ["c1", "c2"] and disp["contrasts"]["rows"][1][1] == "n/e"
    assert disp["pairwise"]["rows"][0][7] == "0.0300" and disp["pairwise"]["rows"][0][6] == "0.0100"
    assert disp["marginal_means"]["rows"][0][:2] == ["g", "A"] and disp["predictions"]["rows"][0][0] == "x = 1"
    assert {"Pooled contrasts", "Pooled marginal means", "Pooled pairwise contrasts",
            "Pooled predictions (MI-R17)"} <= {t.name for t in RS._tables(disp)}


# ===================================================================================================== SX150-AUD-014

@pytest.mark.parametrize("key,variables", [("anova_oneway", {"dependent": ["y"], "factors": ["g"]}),
                                           ("anova_factorial", {"dependent": ["y"], "factors": ["g", "h"]})])
def test_SX150_AUD_014_tukey_is_refused_at_prepare_and_not_offered(key, variables):
    from statexplore.analysis.builders import BY_KEY

    d = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8., 9., 10., 11., 12.],
                          "g": ["A", "A", "B", "B", "C", "C"] * 2, "h": ["u"] * 6 + ["v"] * 6}), ("g", "h"))
    frames = [d.raw.copy(), d.raw.copy()]
    with pytest.raises(R.RouteRefusal) as e:
        R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": "tukey"}), frames)
    assert e.value.capability_id == "mi.option.posthoc_tukey" and "Tukey" in e.value.message
    for adj in ("holm", "bonferroni", "none"):
        R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": adj}), frames)
    adjust = next(o for o in BY_KEY[key].options if o.key == "adjust")
    assert [c[0] for c in R.mi_option_choices(key, "adjust", adjust.choices)] == ["holm", "bonferroni", "none"]
    assert len(R.mi_option_choices("ancova", "adjust", adjust.choices)) == 4     # not an MI-R09 post-hoc option


AUD014 = json.loads((FX / "SX150-AUD-014" / "expected.json").read_text(encoding="utf-8"))


@pytest.mark.r
@pytest.mark.parametrize("adjust", ["holm", "bonferroni", "none"])
def test_SX150_AUD_014_native_R_selected_adjustment_matches_p_adjust(r_worker, pf07, adjust):
    ds, comp, tmp = pf07
    rec = R.run(r_worker, ds, R.MIAnalysisSpec("anova_oneway", {"dependent": ["y"], "factors": ["arm3"]},
                                               {"adjust": adjust}), comp, R.SetIdentity(), workdir=tmp / f"a14{adjust}")
    assert rec["status"] in ("ok", "warning"), rec.get("message")
    (fac,) = rec["marginal_means"]
    assert fac["adjust"] == adjust and adjust.capitalize()[:4] in fac["adjustment"].capitalize()
    got = {p["contrast"]: p for p in fac["pairwise"]}
    for o in AUD014["pairwise"]:
        p = got[o["contrast"]]
        assert p["qbar"] == pytest.approx(o["qbar"], rel=1e-9) and p["df"] == pytest.approx(o["df"], rel=1e-9)
        assert p["p"] == pytest.approx(o["p"], rel=1e-9)
        if adjust == "none":
            assert "p_adjusted" not in p and "p_holm" not in p
        else:
            assert p["p_adjusted"] == pytest.approx(o[f"p_{adjust}"], rel=1e-9)
    disp = records.display(records.seal(rec))
    assert "Pooled pairwise contrasts" in [t.name for t in RS._tables(disp)]


# ===================================================================================================== educational code

@pytest.mark.r
def test_SX150_AUD_007_educational_code_tests_the_selected_alternative(r_worker, pf07):
    """The concise educational code's one-sided lines, evaluated on StatExplore's own completions (as.mids of the
    long export), give the app's pooled one-sided p and bound."""
    from statexplore.export.edu_code_routes import mi as EM
    from statexplore.mi import edu_binding

    ds, comp, tmp = pf07
    c = AUD007["A"]
    spec = _spec007(c)
    rec = R.run(r_worker, ds, spec, comp, R.SetIdentity(), workdir=tmp / "edu")
    an = edu_binding.analysis_of(spec, ds, {})
    assert an["alternative"] == "greater" and an["mu"] == 4.0
    lines = EM._test_lines(an, "pooled")
    long = (PF07 / "PF07_completions.csv").as_posix()
    data = (PF07 / "PF07_data.csv").as_posix()
    script = "\n".join([
        f"obs <- utils::read.csv({json.dumps(data)}); long <- utils::read.csv({json.dumps(long)})",
        "orig <- cbind(.imp = 0L, .id = obs$id, obs); long <- rbind(orig, long[, names(orig)])",
        "imp <- mice::as.mids(long, .imp = \".imp\", .id = \".id\")",
        "fit <- with(imp, lm(y ~ 1)); pooled <- mice::pool(fit)", *lines,
        "sx_result <- list(p = p_value, bound = lower_bound)"])
    resp = r_worker.run(script, packages=["mice"], timeout=300, isolate=True)
    t = rec["terms"][0]
    assert resp.result["p"] == pytest.approx(t["p"], rel=1e-9)
    assert resp.result["bound"] == pytest.approx(t["ci_low"], rel=1e-9)


# ===================================================================================================== V150-PF17-01

def test_V150_PF17_01_pmm_recommendation_states_the_known_limitation_without_changing_the_default():
    from statexplore.mi import plan as PL
    from statexplore.mi.missingness import freeze_view

    raw = pd.read_csv(Path(__file__).parent / "fixtures" / "v150" / "V15-PF04" / "pf04_categorical.csv")
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC,
                          {"grp": Measure.NOMINAL, "b": Measure.BINARY}.get(c, Measure.CONTINUOUS))
             for i, c in enumerate(raw.columns)]
    ds = Dataset(raw, metas, SourceInfo(path="t.csv", format="csv"))
    rec = PL.recommend(freeze_view(ds, ["x", "grp", "b", "z"]), ["b", "z"], auxiliaries=["x", "grp"])
    rat = dict(rec.plan.rationale)
    assert {t.name: t.method for t in rec.plan.targets} == {"b": "logreg", "z": "pmm"}     # defaults unchanged
    assert "V150-PF17-01" in rat["method:z"] and "norm" in rat["method:z"] and "tail" in rat["method:z"]
    assert "interaction" in rat["method:z"] and "V150-PF17-01" not in rat["method:b"]
    assert rec.plan.plan_id == rec.plan.with_changes(rationale=()).plan_id                # text is not identity
