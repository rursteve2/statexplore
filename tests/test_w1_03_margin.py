"""W1.03 C38 equivalence (TOST) and C39 noninferiority, raw-unit margins (Milestone A section 4.2, owner decision A-02).

R0 anchors (exact configuration, archived per-key tolerance):
  - PF005 (SX021): paired_equiv, paired_narrow, welch_equiv, welch_lower, welch_upper, boundary, zero, small, bad_margin
    -- every archived key and status (paired = post minus pre; Welch = treatment minus control; one-sample vs 0;
    alpha .05; modes tost / lower / upper);
  - PF027 (SX002 Post minus Pre): boundary.1-3 (margins at the 90% CI limits -/+ 1e-5 x SE), ni.greater.1-2,
    ni.less.1-2;
  - PF037 TOSTER_paired_raw (Post minus Pre, margins -6 / 6): both component p values and the ordinary t-test p.
Independent oracle: SciPy shifted t tests (ttest_1samp / ttest_rel / ttest_ind(equal_var=False)) and t quantiles for
designs, directions and margins the archives do not cover. Expected values are never taken from application output.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
from w103_util import close, errors, load, pf_keys, pinned, rows, run, tab

from statexplore.analysis.framework import AnalysisInputError
from statexplore.core.derive import FilterSpec
from statexplore.core.schema import Status

TOST_T = "Equivalence test (TOST, raw-unit margins)"
NI_T = "Noninferiority test (raw-unit margin)"
CTX_T = "Conventional test of no difference (context only)"


def test_fixture_files_are_pinned():
    for rel in ("PF005/SX021_Equivalence.csv", "PF005/SX021_Cases.csv", "PF005/PF005_expected.csv",
                "PF019_031/expected.csv", "PF019_031/SX002_Paired_Repeated.csv", "PF032_041/accepted_comparisons.csv"):
        pinned(rel)


# ------------------------------------------------------------------------------------------------------------- PF005

def _sx021(tmp_path, group=None):
    ds = load(tmp_path, pinned("PF005/SX021_Equivalence.csv"),
              {"pre": "continuous", "post": "continuous", "y": "continuous"})
    if group:
        ds.add_filter(FilterSpec("group", "==", group))
    return ds


def _pf005_run(session, tmp_path, case):
    """(primary result, TOST result with the case's lower/upper) for one PF005 case configuration."""
    c = next(r for r in rows("PF005/SX021_Cases.csv") if r["case"] == case)
    lo, hi, alpha = float(c["lower"]), float(c["upper"]), float(c["alpha"])
    if c["design"] == "paired":
        ds, vars_, base = _sx021(tmp_path), {"first": ["post"], "second": ["pre"]}, {"design": "paired"}
    elif c["design"] == "welch":
        ds, vars_ = _sx021(tmp_path), {"dependent": ["y"], "group": ["group"]}
        base = {"design": "welch", "first_group": "treatment", "second_group": "control"}
    else:
        ds, vars_, base = _sx021(tmp_path, c["group"]), {"dependent": ["y"]}, {"design": "one_sample", "mu": 0.0}
    base["alpha"] = alpha
    tost = run(session, ds, "equivalence_tost", vars_, {**base, "lower": lo, "upper": hi})
    if c["mode"] == "tost":
        return c, tost, tost
    ni = run(session, ds, "noninferiority", vars_, {**base, "margin": lo if c["mode"] == "lower" else hi,
                                                     "direction": "higher_better" if c["mode"] == "lower" else "lower_better"})
    return c, ni, tost


def _pf005_expected():
    out: dict[str, dict[str, tuple]] = {}
    for r in rows("PF005/PF005_expected.csv"):
        out.setdefault(r["case"], {})[r["metric"]] = (r["kind"], r["value"], float(r["abs_tol"]), float(r["rel_tol"]))
    return out


@pytest.mark.parametrize("case", ["paired_equiv", "paired_narrow", "welch_equiv", "welch_lower", "welch_upper",
                                  "boundary"])
def test_pf005_valid_cases_every_archived_key(r_session, tmp_path, case):
    c, res, tost = _pf005_run(r_session, tmp_path, case)
    assert res.status is Status.OK, errors(res)
    t = tab(tost, TOST_T)[0]
    desc = tab(res, "Descriptives")
    got: dict[str, object] = {"state": "valid", "estimate": t["estimate"], "se": t["se"], "df": t["df"],
                              "t_lower": t["t_lower"], "t_upper": t["t_upper"], "ci_lower": t["ci_low"],
                              "ci_upper": t["ci_high"], "p_lower": t["p_lower"], "p_upper": t["p_upper"]}
    if c["design"] == "welch":
        by = {d["group"]: d["n"] for d in desc}
        got.update(n1=by["treatment"], n2=by["control"])
    else:
        got["n1"] = desc[0]["n"]
    if c["mode"] == "tost":
        got.update(primary_p=t["p_tost"], reject=int(t["equivalent"]))
    else:
        n = tab(res, NI_T)[0]
        side = "lower" if c["mode"] == "lower" else "upper"
        # the NI test is exactly the archived component of its own margin (raw keys from the NI result itself)
        got.update({f"t_{side}": n["t"], f"p_{side}": n["p"], "primary_p": n["p"], "reject": int(n["noninferior"]),
                    "estimate": n["estimate"], "se": n["se"], "df": n["df"], "ci_lower": n["ci_low"], "ci_upper": n["ci_high"]})
        assert n["decision_bound"] == pytest.approx(n["ci_low"] if side == "lower" else n["ci_high"], rel=1e-14)
    exp = _pf005_expected()[case]
    assert set(exp) <= set(got), set(exp) - set(got)
    for metric, (kind, value, atol, rtol) in exp.items():
        g = got[metric]
        if kind == "status":
            assert g == value, (metric, g)
        elif kind == "integer":
            assert g == int(value), (metric, g)
        else:
            assert close(g, float(value), atol, rtol), f"{case} {metric}: app {g!r} vs PF005 {value}"


def test_pf005_boundary_estimate_on_margin_is_p_half_and_not_equivalent(r_session, tmp_path):
    _c, res, _ = _pf005_run(r_session, tmp_path, "boundary")
    t = tab(res, TOST_T)[0]
    assert t["estimate"] == 1.0 and t["lower_margin"] == 1.0 and t["p_lower"] == 0.5
    assert t["equivalent"] is False and t["lower_test"] == "not_rejected" and "not demonstrated" in t["decision"]
    assert t["ci_inside_margins"] is False


@pytest.mark.parametrize("case,status,n", [("zero", "zero_se", 5), ("small", "insufficient_n", 1)])
def test_pf005_nonestimable_statuses(r_session, tmp_path, case, status, n):
    exp = _pf005_expected()[case]
    assert exp["state"][1] == status
    _c, res, _ = _pf005_run(r_session, tmp_path, case)
    assert res.status is Status.FAILED and not res.tables
    msg = errors(res)
    assert f"Not estimable ({status})" in msg, msg
    if case == "small":
        assert "1 complete observation" in msg and int(_pf005_expected()["small"].get("n1", ("", "1"))[1]) == n
    else:
        assert int(exp["n1"][1]) == n
        ds = _sx021(tmp_path, "zero_variance")
        assert len(ds.analysis_frame(["y"]).dropna()) == n


def test_pf005_bad_margin_refused_before_r(tmp_path):
    exp = _pf005_expected()["bad_margin"]
    assert exp["state"][1] == "invalid_margin"
    sess = _NoR()
    with pytest.raises(AnalysisInputError, match=r"invalid_margin"):
        run(sess, _sx021(tmp_path), "equivalence_tost", {"first": ["post"], "second": ["pre"]},
            {"design": "paired", "lower": 1.0, "upper": -1.0})
    with pytest.raises(AnalysisInputError, match=r"invalid_margin"):         # equal margins are no interval either
        run(sess, _sx021(tmp_path), "equivalence_tost", {"first": ["post"], "second": ["pre"]},
            {"design": "paired", "lower": 0.5, "upper": 0.5})
    assert sess.calls == 0


class _NoR:
    calls = 0

    def new_plot_path(self):
        raise AssertionError

    def run(self, *a, **k):
        self.calls += 1
        raise AssertionError("a refused configuration reached R")


# ------------------------------------------------------------------------------------------------------------- PF027

def _sx002(tmp_path):
    return load(tmp_path, pinned("PF019_031/SX002_Paired_Repeated.csv"), {"Pre": "continuous", "Post": "continuous"})


def test_pf027_boundary_margins_at_the_ci_limits(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF027", "boundary.")
    ds = _sx002(tmp_path)
    for j in (1, 2, 3):
        k = {i: keys[f"boundary.{j}.{i}"] for i in range(1, 8)}
        res = run(r_session, ds, "equivalence_tost", {"first": ["Post"], "second": ["Pre"]},
                  {"design": "paired", "lower": k[1][0], "upper": k[2][0], "alpha": 0.05})
        t = tab(res, TOST_T)[0]
        for i, col in ((3, "p_lower"), (4, "p_upper"), (5, "p_tost"), (6, "ci_low"), (7, "ci_high")):
            assert close(t[col], *k[i]), f"boundary.{j}.{i} {col}: {t[col]!r} vs {k[i][0]!r}"
        want = {1: ("not_rejected", False), 2: ("boundary", False), 3: ("reject", True)}[j]
        assert (t["lower_test"], t["upper_test"], t["equivalent"]) == (want[0], want[0], want[1]), (j, t)


@pytest.mark.parametrize("direction,app_dir", [("greater", "higher_better"), ("less", "lower_better")])
def test_pf027_noninferiority_both_directions(r_session, tmp_path, direction, app_dir):
    keys = pf_keys("PF019_031/expected.csv", "PF027", f"ni.{direction}.")
    ds = _sx002(tmp_path)
    for j in (1, 2):
        bound, tval, p = (keys[f"ni.{direction}.{j}.{i}"] for i in (1, 2, 3))
        res = run(r_session, ds, "noninferiority", {"first": ["Post"], "second": ["Pre"]},
                  {"design": "paired", "margin": bound[0], "direction": app_dir})
        n = tab(res, NI_T)[0]
        assert close(n["t"], *tval) and close(n["p"], *p), (j, n)
        # j = 1: p just above .05 (not noninferior); j = 2: just below (noninferior) -- PF027 is built around .05
        assert n["noninferior"] is (j == 2) and n["bound_beyond_margin"] is (j == 2)


# ------------------------------------------------------------------------------------------------------------- PF037

def test_pf037_toster_raw_paired(r_session, tmp_path):
    acc = {r["key"]: (float(r["expected"]), float(r["atol"]), float(r["rtol"]))
           for r in rows("PF032_041/accepted_comparisons.csv")
           if r["campaign"] == "PF037" and r["case"] == "TOSTER_paired_raw"}
    assert set(acc) == {"two_one_sided_p.1", "two_one_sided_p.2", "ordinary_p.1"}
    res = run(r_session, _sx002(tmp_path), "equivalence_tost", {"first": ["Post"], "second": ["Pre"]},
              {"design": "paired", "lower": -6.0, "upper": 6.0, "alpha": 0.05})
    t, c = tab(res, TOST_T)[0], tab(res, CTX_T)[0]
    assert close(t["p_lower"], *acc["two_one_sided_p.1"]) and close(t["p_upper"], *acc["two_one_sided_p.2"])
    assert close(c["p"], *acc["ordinary_p.1"])
    assert t["log10_p_lower"] == pytest.approx(math.log10(acc["two_one_sided_p.1"][0]), abs=1e-9)


# ---------------------------------------------------------------------------------------------- SciPy oracle variants

RNG = np.random.default_rng(1403)


def _scipy_components(design, x, z, lo, hi, mu=0.0):
    if design == "welch":
        pl = st.ttest_ind(x - lo, z, equal_var=False, alternative="greater").pvalue
        pu = st.ttest_ind(x - hi, z, equal_var=False, alternative="less").pvalue
        v1, v2, n1, n2 = x.var(ddof=1), z.var(ddof=1), len(x), len(z)
        se = math.sqrt(v1 / n1 + v2 / n2)
        df = se ** 4 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
        est = x.mean() - z.mean()
    else:
        d = x - z if design == "paired" else x - mu
        pl = st.ttest_1samp(d, lo, alternative="greater").pvalue
        pu = st.ttest_1samp(d, hi, alternative="less").pvalue
        se, df, est = d.std(ddof=1) / math.sqrt(len(d)), len(d) - 1, d.mean()
    return est, se, df, pl, pu


@pytest.mark.parametrize("design,lo,hi,alpha", [("one_sample", -0.4, 1.3, 0.05), ("paired", -0.5, 2.0, 0.05),
                                                ("welch", -3.0, 0.7, 0.025), ("paired", 0.2, 0.9, 0.1)])
def test_tost_asymmetric_margins_and_designs_vs_scipy(r_session, tmp_path, design, lo, hi, alpha):
    n = 23
    a, b = RNG.normal(10.4, 2.0, n), RNG.normal(10.0, 2.5, n + (6 if design == "welch" else 0))
    mu = 9.8 if design == "one_sample" else 0.0
    if design == "welch":
        df = pd.DataFrame({"y": np.r_[a, b], "g": ["new"] * n + ["old"] * len(b)})
        vars_, opts = {"dependent": ["y"], "group": ["g"]}, {"first_group": "new", "second_group": "old"}
        x, z = a, b
    elif design == "paired":
        df = pd.DataFrame({"a": a, "b": b})
        vars_, opts, x, z = {"first": ["a"], "second": ["b"]}, {}, a, b
    else:
        df = pd.DataFrame({"y": a})
        vars_, opts, x, z = {"dependent": ["y"]}, {"mu": mu}, a, None
    ds = load(tmp_path, df, {c: "continuous" for c in df.columns if c != "g"})
    res = run(r_session, ds, "equivalence_tost", vars_, {"design": design, "lower": lo, "upper": hi, "alpha": alpha, **opts})
    assert res.status is Status.OK, errors(res)
    t = tab(res, TOST_T)[0]
    est, se, dfree, pl, pu = _scipy_components(design, x, z, lo, hi, mu)
    assert t["estimate"] == pytest.approx(est, rel=1e-12, abs=1e-12) and t["se"] == pytest.approx(se, rel=1e-12)
    assert t["df"] == pytest.approx(dfree, rel=1e-10)
    assert t["p_lower"] == pytest.approx(pl, rel=1e-9) and t["p_upper"] == pytest.approx(pu, rel=1e-9)
    assert t["p_tost"] == pytest.approx(max(pl, pu), rel=1e-9) and t["alpha"] == alpha
    crit = st.t.ppf(1 - alpha, dfree)
    assert t["ci_low"] == pytest.approx(est - crit * se, rel=1e-9, abs=1e-12)
    assert t["ci_high"] == pytest.approx(est + crit * se, rel=1e-9, abs=1e-12)
    assert t["ci_level"] == pytest.approx(1 - 2 * alpha)
    eq = bool(pl < alpha and pu < alpha)
    assert t["equivalent"] is eq and t["ci_inside_margins"] is bool(est - crit * se > lo and est + crit * se < hi) is eq
    assert t["log10_p_lower"] == pytest.approx(math.log10(pl), rel=1e-9)
    assert not errors(res), res.messages                          # native shifted t.test cross-check agreed


@pytest.mark.parametrize("design", ["one_sample", "paired", "welch"])
@pytest.mark.parametrize("direction", ["higher_better", "lower_better"])
def test_noninferiority_every_design_and_direction_vs_scipy(r_session, tmp_path, design, direction):
    n = 31
    a, b = RNG.normal(5.0, 1.0, n), RNG.normal(5.3, 1.2, n + (4 if design == "welch" else 0))
    margin = -0.8 if direction == "higher_better" else 0.8
    if design == "welch":
        df = pd.DataFrame({"y": np.r_[a, b], "g": ["A"] * n + ["B"] * len(b)})
        vars_, opts, x, z = {"dependent": ["y"], "group": ["g"]}, {}, a, b        # two levels: category order A, B
    elif design == "paired":
        df = pd.DataFrame({"a": a, "b": b[:n]})
        vars_, opts, x, z = {"first": ["a"], "second": ["b"]}, {}, a, b[:n]
    else:
        df = pd.DataFrame({"y": a})
        vars_, opts, x, z = {"dependent": ["y"]}, {"mu": 5.2}, a, None
    ds = load(tmp_path, df, {c: "continuous" for c in df.columns if c != "g"})
    res = run(r_session, ds, "noninferiority", vars_, {"design": design, "margin": margin, "direction": direction, **opts})
    assert res.status is Status.OK, errors(res)
    r = tab(res, NI_T)[0]
    est, se, dfree, pl, pu = _scipy_components(design, x, z, margin, margin, 5.2)
    p = pl if direction == "higher_better" else pu
    assert r["p"] == pytest.approx(p, rel=1e-9) and r["t"] == pytest.approx((est - margin) / se, rel=1e-10)
    crit = st.t.ppf(0.95, dfree)
    bound = est - crit * se if direction == "higher_better" else est + crit * se
    assert r["decision_bound"] == pytest.approx(bound, rel=1e-9, abs=1e-12)
    assert r["bound_side"] == ("lower" if direction == "higher_better" else "upper")
    assert r["noninferior"] is bool(p < 0.05) is r["bound_beyond_margin"]
    assert ("not evidence of inferiority" in r["decision"]) is bool(p >= 0.05)


def test_effect_sign_follows_the_stated_orientation(r_session, tmp_path):
    df = pd.DataFrame({"a": [5.1, 6.0, 7.2, 6.6, 5.9, 6.4], "b": [4.0, 5.2, 6.0, 5.1, 5.0, 5.5]})
    ds = load(tmp_path, df, {"a": "continuous", "b": "continuous"})
    ab = tab(run(r_session, ds, "equivalence_tost", {"first": ["a"], "second": ["b"]},
                 {"design": "paired", "lower": -2.0, "upper": 2.0}), TOST_T)[0]
    ba = tab(run(r_session, ds, "equivalence_tost", {"first": ["b"], "second": ["a"]},
                 {"design": "paired", "lower": -2.0, "upper": 2.0}), TOST_T)[0]
    assert ab["estimate"] == pytest.approx(-ba["estimate"]) and ab["estimate"] > 0
    assert ab["p_lower"] == pytest.approx(ba["p_upper"], rel=1e-12) and ab["p_tost"] == pytest.approx(ba["p_tost"])
    # a wrong-side NI margin: higher_better with the margin above the estimate is not noninferior (p > .5)
    r = tab(run(r_session, ds, "noninferiority", {"first": ["a"], "second": ["b"]},
                {"design": "paired", "margin": 2.5, "direction": "higher_better"}), NI_T)[0]
    assert r["p"] > 0.5 and r["noninferior"] is False


def test_extreme_tail_log10_is_direct(r_session, tmp_path):
    a = np.linspace(100.0, 100.01, 40)
    ds = load(tmp_path, pd.DataFrame({"a": a, "b": a - 0.5 + np.linspace(0, 1e-3, 40)}), {"a": "continuous", "b": "continuous"})
    t = tab(run(r_session, ds, "equivalence_tost", {"first": ["a"], "second": ["b"]},
                {"design": "paired", "lower": -1e6, "upper": 1e6}), TOST_T)[0]
    d = a - (a - 0.5 + np.linspace(0, 1e-3, 40))
    # SciPy's t.logsf underflows to -inf here; independent closed form instead: sf(t) = I_x(nu/2, 1/2) / 2 with
    # x = nu / (nu + t^2) and I_x(a, b) = x^a 2F1(a, 1 - b; a + 1; x) / (a B(a, b)), 2F1 = 1 + a(1 - b) x / (a + 1) + O(x^2)
    from scipy.special import betaln
    tt, nu = (d.mean() + 1e6) / (d.std(ddof=1) / math.sqrt(40)), 39
    x, a = nu / (nu + tt * tt), nu / 2
    want = (math.log(0.5) + a * math.log(x) - math.log(a) - betaln(a, 0.5) + math.log1p(a * 0.5 / (a + 1) * x)) / math.log(10)
    assert t["p_lower"] == 0.0 and math.isfinite(t["log10_p_lower"]) and t["log10_p_lower"] < -330
    assert t["log10_p_lower"] == pytest.approx(want, rel=1e-6)
    assert t["equivalent"] is True


def test_welch_zero_se_and_small_groups(r_session, tmp_path):
    ds = load(tmp_path, pd.DataFrame({"y": [1.0, 1.0, 1.0, 2.0, 2.0], "g": ["a", "a", "a", "b", "b"]}), {"y": "continuous"})
    res = run(r_session, ds, "equivalence_tost", {"dependent": ["y"], "group": ["g"]},
              {"design": "welch", "lower": -1.0, "upper": 1.0})
    assert res.status is Status.FAILED and "Not estimable (zero_se)" in errors(res)
    ds = load(tmp_path, pd.DataFrame({"y": [1.0, 1.4, 1.1, 2.0], "g": ["a", "a", "a", "b"]}), {"y": "continuous"})
    res = run(r_session, ds, "noninferiority", {"dependent": ["y"], "group": ["g"]},
              {"design": "welch", "margin": -1.0, "direction": "higher_better"})
    assert res.status is Status.FAILED and "Not estimable (insufficient_n)" in errors(res)


@pytest.mark.parametrize("key,vars_,opts,match", [
    ("equivalence_tost", {"dependent": ["y"]}, {"design": "paired", "lower": -1.0, "upper": 1.0}, "needs the slot 'first'"),
    ("equivalence_tost", {"first": ["y"], "second": ["z"], "dependent": ["w"]}, {"design": "paired", "lower": -1.0,
                                                                                  "upper": 1.0}, "not used by"),
    ("noninferiority", {"dependent": ["y"]}, {"design": "one_sample", "direction": "higher_better"}, "margin of 0"),
    ("noninferiority", {"dependent": ["y"]}, {"design": "one_sample", "margin": -1.0}, "State which direction"),
    ("equivalence_tost", {"dependent": ["y"]}, {"design": "one_sample"}, "invalid_margin"),       # defaults 0 / 0
    ("equivalence_tost", {"dependent": ["y"], "group": ["g3"]}, {"design": "welch", "lower": -1.0, "upper": 1.0},
     "choose the first and second groups"),
    ("equivalence_tost", {"dependent": ["y"], "group": ["g3"]}, {"design": "welch", "lower": -1.0, "upper": 1.0,
                                                                 "first_group": "p", "second_group": "p"}, "must differ"),
    ("noninferiority", {"dependent": ["y"]}, {"design": "one_sample", "margin": float("nan")}, "finite"),
    ("noninferiority", {"dependent": ["y"]}, {"design": "one_sample", "margin": 1.0, "alpha": 0.5}, "between"),
])
def test_invalid_configurations_refused_before_r(tmp_path, key, vars_, opts, match):
    df = pd.DataFrame({"y": [1.0, 2.0, 3.5, 2.2, 4.1, 3.3], "z": [1.5, 2.0, 3.0, 2.5, 4.0, 3.0],
                       "w": [0.5, 1.0, 1.5, 2.0, 2.5, 3.5], "g3": list("pqrpqr")})
    ds = load(tmp_path, df, {"y": "continuous", "z": "continuous", "w": "continuous"})
    sess = _NoR()
    with pytest.raises(AnalysisInputError, match=match):
        run(sess, ds, key, vars_, opts)
    assert sess.calls == 0


def test_rationale_recorded_and_context_test_labelled(r_session, tmp_path):
    ds = load(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 3.5, 2.2, 4.1, 3.3]}), {"y": "continuous"})
    res = run(r_session, ds, "equivalence_tost", {"dependent": ["y"]},
              {"design": "one_sample", "mu": 2.5, "lower": -1.0, "upper": 1.5, "rationale": "Smallest effect of interest: 1 point"})
    t = next(x for x in res.tables if x.name == TOST_T)
    assert "Smallest effect of interest: 1 point" in t.notes and "not verified" in t.notes
    c = next(x for x in res.tables if x.name == CTX_T)
    assert "never evidence of equivalence" in c.notes
    assert res.values.get("interpretation", "") == ""          # no generic 'significant / not significant' sentence
