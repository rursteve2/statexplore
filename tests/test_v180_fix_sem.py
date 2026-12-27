"""v1.8.0 work package F: the SEM limits carried over from v1.7.1 (docs/v1.8.0/PLAN_v1.8.0.md section 2, validation rows MA-037
and MA-038). Every reference is an equivalent model or the same data in ordinary units."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from tests.test_v171_pre_fits import (CFA, FAR, _far_data, _same_solution, _unit, fit, frame,  # noqa: F401
                                      sess)  # noqa: F401  (sess: the R session fixture)

pytestmark = pytest.mark.r

FIXED = "A =~ a1 + {}a2 + a3\nB =~ b1 + b2 + b3\n"
DETERMINED = {                                   # one parameter fixed by constraints; what it is equivalent to
    "value": ("l2*", "l2 == 0.8\n"), "expression": ("l2*", "2*l2 == 1.6\n"), "group": ("c(p,q)*", "p == 0.8\nq == p\n")}


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("case", DETERMINED)
def test_PRE_R3_5_a_constraint_that_fixes_a_parameter_equals_the_fixed_value(case, estimator, sess, tmp_path):  # noqa: F811
    label, rule = DETERMINED[case]
    opt = {"missing": "listwise", "group": "group" if case == "group" else None, "estimator": estimator}
    c = fit(sess, tmp_path, frame(), FIXED.format(label) + rule, **opt)[1]
    base = fit(sess, tmp_path, frame(), FIXED.format("0.8*"), **opt)[1]
    assert base["admissibility"]["interpretable"]
    _same_solution(c, base, {})
    assert c["fit"]["npar"] == base["fit"]["npar"] and c["fit"]["aic"] == pytest.approx(base["fit"]["aic"], rel=1e-9)
    mine = [p for p in c["parameters"] if p["op"] == "=~" and p["rhs"] == "a2"]
    theirs = [p for p in base["parameters"] if p["op"] == "=~" and p["rhs"] == "a2"]
    for p, q in zip(mine, theirs):
        assert p["est"] == pytest.approx(0.8, abs=1e-9)
        assert {k: p[k] for k in ("z", "pvalue")} == {k: q[k] for k in ("z", "pvalue")} and p["se"] == q["se"] == 0


def test_PRE_R3_5_a_parameter_without_sampling_variance_for_another_reason_still_fails(sess, tmp_path):  # noqa: F811
    """The rule leaves out only what the equalities determine: an unidentified model with such a constraint stays refused."""
    text = "A =~ a1 + l2*a2\nB =~ b1 + b2 + b3\nA ~~ 0*B\nl2 == 0.8\n"
    ad = fit(sess, tmp_path, frame(), text, missing="listwise", group=None)[1]["admissibility"]
    assert ad["interpretable"] is True                                 # 2 items, one loading fixed: just identified
    text = "A =~ a1 + l2*a2 + a3\nB =~ b1 + b2\nA ~~ 0*B\nl2 == 0.8\n"
    ad = fit(sess, tmp_path, frame(), text, missing="listwise", group=None)[1]["admissibility"]
    assert ad["interpretable"] is False and ad["identified"] is False


# ---- CR-1: chi-square with equal regressions and group means of a predictor far apart ---------------------------------------

LATENT = "F =~ y1 + y2 + y3 + y4\nF ~ x\n"
ALL_EQUAL = ("loadings", "intercepts", "regressions")
REL = 1e-6                                                             # predeclared (MA-037)


def two_groups(mean_a=0.0, mean_b=0.0, scale=1.0):
    """The completion review's measured data: 300 rows per group, 70 values of y4 missing; x moved by SDs per group. The moved
    model is equivalent: the mean of F in B and the common intercepts absorb the shift."""
    r = np.random.default_rng(7105)
    rows = []
    for g, name in enumerate("AB"):
        x = r.normal(size=300)
        f = (0.5 + 0.2 * g) * x + r.normal(size=300) + 0.3 * g
        rows.append(pd.DataFrame({"group": name, "x": x, **{
            f"y{i + 1}": [1.0, 0.8, 1.2, 0.9][i] * f + [0.7, 0.8, 0.6, 0.9][i] * r.normal(size=300) + i for i in range(4)}}))
    d = pd.concat(rows, ignore_index=True)
    d.loc[r.choice(len(d), 70, replace=False), "y4"] = np.nan
    sd = d["x"].std()
    d["x"] = (d["x"] + np.where(d["group"] == "A", mean_a, mean_b) * sd) * scale
    return d


def saturated_loglik(d, outcomes=("y1", "y2", "y3", "y4")):
    """Unrestricted log-likelihood given x, exactly: only y4 has gaps, so the likelihood is a product of regressions, each
    on the rows that observe its outcome (ordinary least squares, no iteration, no R)."""
    total = 0.0
    for _g, part in d.groupby("group"):
        for i, y in enumerate(outcomes):
            p = part.dropna(subset=[y])
            z = p[["x", *outcomes[:i]]]
            design = np.column_stack([np.ones(len(p)), (z - z.mean()) / z.std()])
            e = p[y].to_numpy() - design @ np.linalg.lstsq(design, p[y].to_numpy(), rcond=None)[0]
            total -= len(p) / 2 * (np.log(2 * np.pi * float(e @ e) / len(p)) + 1)
    return total


CR1 = [(0, 1900, 1.0, ALL_EQUAL, "fiml"), (-750, 750, 1.0, ALL_EQUAL, "fiml"), (1500, 0, 1000.0, ALL_EQUAL, "fiml"),
       (0, 1900, 1.0, ALL_EQUAL, "listwise"), (-750, 750, 1.0, ALL_EQUAL, "listwise"),
       (-750, 750, 1.0, ("regressions",), "fiml"), (0, 1900, 1.0, ("regressions",), "fiml"),
       (1000, 100, 1.0, ALL_EQUAL, "fiml"), (300, -300, 1.0, ALL_EQUAL, "fiml"), (1500, 1500, 1.0, ALL_EQUAL, "fiml")]
_REFERENCE: dict = {}


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("a, b, scale, equal, missing", CR1, ids=lambda v: "+".join(v) if isinstance(v, tuple) else str(v))
def test_MA037_chi_square_of_the_shifted_model(a, b, scale, equal, missing, estimator, sess, tmp_path):  # noqa: F811
    opt = {"missing": missing, "group_equal": equal, "estimator": estimator}
    key = (equal, missing, estimator)
    if key not in _REFERENCE:
        _REFERENCE[key] = fit(sess, tmp_path, two_groups(), LATENT, **opt)[1]
    base = _REFERENCE[key]
    d = two_groups(a, b, scale)
    c = fit(sess, tmp_path, d, LATENT, **opt)[1]
    assert c["state"] == "fitted" and c["admissibility"]["interpretable"], c["admissibility"]["explanations"]
    m, n = (x["blocks"]["fit_full"]["measures"] for x in (c, base))
    for k in ("chisq", "chisq.scaled", "cfi", "tli", "rmsea", "srmr"):
        if n.get(k) is not None:
            assert m[k] == pytest.approx(n[k], rel=REL, abs=REL), k
    assert m["df"] == n["df"]
    # the statistic is what it is defined as, from the reported solution and from an independent saturated likelihood
    assert m["chisq"] == pytest.approx(2 * (m["unrestricted.logl"] - m["logl"]), rel=REL)
    used = d if missing == "fiml" else d.dropna()
    assert m["chisq"] == pytest.approx(2 * (saturated_loglik(used) - m["logl"]), rel=REL)


# ---- PRE-R4-1: equal loadings and intercepts with a predictor far from zero ------------------------------------------------

def _free_of_intercepts(c):
    c["parameters"] = [p for p in c["parameters"] if p["op"] != "~1"]            # they move with the predictor's origin
    return c


@pytest.mark.parametrize("missing", ["fiml", "listwise"])
@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("mean", [1000, 1300, 1990, -1990])
def test_PRE_R4_1_equal_intercepts_with_a_far_predictor(mean, estimator, missing, sess, tmp_path):  # noqa: F811
    df = _far_data()
    df.loc[np.random.default_rng(5).choice(len(df), 90, replace=False), "y2"] = np.nan
    shift = mean * min(x[x.group == g]["x1"].std() for g in "AB" for x in (df, df.dropna()))       # below 2,000 either way
    d = df.assign(x1=df["x1"] + shift)
    opt = {"estimator": estimator, "missing": missing, "group_equal": ("loadings", "intercepts")}
    base = fit(sess, tmp_path, df.assign(x1=d["x1"] - shift), FAR, **opt)[1]
    c = fit(sess, tmp_path, d, FAR, **opt)[1]
    a, b = (x["admissibility"]["information"] for x in (c, base))
    for k in ("observed_ratio", "expected_ratio"):               # the information does not depend on the origin of x1
        assert a[k] == pytest.approx(b[k], rel=1e-3), k
    _same_solution(_free_of_intercepts(c), _free_of_intercepts(base), {})


UNIDENTIFIED = {                     # equal loadings and intercepts; each has one direction the data do not determine
    "factor means free": FAR + "F ~ c(m1,m2)*1\n", "tied": FAR + "F ~ c(m,m)*1\n",
    "slopes": FAR + "".join(f"y{i} ~ x1\n" for i in range(1, 5)), "factor": FAR + "H =~ w1 + w2\nH ~~ 0*F\n"}


@pytest.mark.parametrize("mean", [0, 1990])
@pytest.mark.parametrize("case", UNIDENTIFIED)
def test_PRE_R4_1_singular_models_stay_refused(case, mean, sess, tmp_path):  # noqa: F811
    df = _far_data()
    df["x1"] += mean * min(df[df.group == g]["x1"].std() for g in "AB")
    ad = fit(sess, tmp_path, df, UNIDENTIFIED[case], missing="listwise", group_equal=("loadings", "intercepts"))[1]["admissibility"]
    assert ad["interpretable"] is False, (ad["information"], ad["checks"])


# ---- PRE-R4-2: nested comparison of models with very different units --------------------------------------------------------

MIXED = {"1e6": {"a1": 1e3, "a2": 1e3, "b2": 1e-3}, "1e11": {"a1": 9e6, "b2": 2e-4}}


@pytest.fixture(scope="module")
def unit_scale(sess, tmp_path_factory):  # noqa: F811
    """estimator -> (difference, p) of the comparison in ordinary units"""
    from statexplore.analysis.sem import nested as N

    out = {}
    for est in ("ML", "MLR"):
        opt = {"estimator": est}
        metric, ds = fit(sess, tmp_path_factory.mktemp("u"), frame("missing.csv"), group_equal=("loadings",), **opt)[::2]
        scalar = E.fit(sess, ds, parse(CFA, SemOptions(missing="fiml", group="group", group_equal=("loadings", "intercepts"), **opt)))[0]
        c = N.compare(sess, ds, scalar, metric)[0].values[N.KIND]
        out[est] = (c["lavaan"]["diff"], c["lavaan"]["pvalue"])
    return out


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("units", [{}, *MIXED.values()], ids=["same", *MIXED])
def test_PRE_R4_2_nested_comparison_in_any_units(units, estimator, unit_scale, sess, tmp_path):  # noqa: F811
    from statexplore.analysis.sem import nested as N

    df = frame("missing.csv").assign(**{k: frame("missing.csv")[k] * v for k, v in units.items()})
    metric, ds = fit(sess, tmp_path, df, estimator=estimator, group_equal=("loadings",))[::2]
    model = lambda *eq: E.fit(sess, ds, parse(CFA, SemOptions(missing="fiml", group="group", estimator=estimator,  # noqa: E731
                                                              group_equal=eq)))[0]
    out = N.compare(sess, ds, model("loadings", "intercepts"), metric)[0]
    c = out.values[N.KIND]
    assert c["state"] == "computed", out.messages
    assert c["nesting"]["net"]["nested"] is True and c["nesting"]["net"]["method"] == "net"            # lavaan's own check ran
    assert (c["lavaan"]["diff"], c["lavaan"]["pvalue"]) == pytest.approx(unit_scale[estimator], rel=REL)
    # not nested (more degrees of freedom, but intercepts free): still refused as such, not as unverified
    bad = N.compare(sess, ds, model("loadings", "residuals"), model("loadings", "intercepts"))[0]
    assert bad.values["refusal"]["id"] == "sem.nested.not_nested" and bad.tables == [], bad.messages


def test_PRE_R4_2_a_check_that_cannot_run_is_still_unverified(sess, tmp_path, monkeypatch):  # noqa: F811
    from statexplore.analysis.sem import nested as N
    from statexplore.analysis.sem import numerics

    metric, ds = fit(sess, tmp_path, frame("missing.csv"), group_equal=("loadings",))[::2]
    scalar = E.fit(sess, ds, parse(CFA, SemOptions(missing="fiml", group="group", group_equal=("loadings", "intercepts"))))[0]
    monkeypatch.setattr(numerics, "_R", numerics._R.replace("    lav_test_net_implied = sx_num_replace(sx_num_old$lav_test_net_implied, ",
                                                            "    lav_test_net_implied = (function(...) function(...) NULL)("))
    out = N.compare(sess, ds, scalar, metric)[0]
    assert out.values["refusal"]["id"] == "sem.nested.nesting_unverified" and out.tables == [], out.messages
    assert "does not mean that they are not nested" in out.messages[0] and "similar units" in out.messages[0]


# ---- PRE-R4-3: a limit together with a linear equality between very different units ----------------------------------------

BOUNDED = "A =~ a1 + l2*a2 + a3\nB =~ b1 + m2*b2 + b3\na2 ~~ c(t1,t2)*a2\nb2 ~~ c(u1,u2)*b2\n"


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("a, b", [(1.0, 1.0), (30.0, 0.03), (1e3, 1e-3), (1e6, 1e-3), (1e-3, 1e4)],
                         ids=["1", "1e6", "1e12", "1e18", "1e-14"])
def test_PRE_R4_3_limit_with_an_equality_between_units(a, b, estimator, sess, tmp_path):  # noqa: F811
    """The limit is inactive, so the reference is the model without it (another optimizer, unit scale)."""
    opt, key = {"estimator": estimator, "group_equal": ("loadings",)}, ("bounded", estimator)
    if key not in _REFERENCE:
        _REFERENCE[key] = fit(sess, tmp_path, frame("missing.csv"), BOUNDED + "t1 == 2*u2\n", **opt)[1]
    base, df = _REFERENCE[key], frame("missing.csv")
    df["a2"] *= a
    df["b2"] *= b
    c = fit(sess, tmp_path, df, BOUNDED + f"t1/{a ** 2!r} == 2*u2/{b ** 2!r}\nl2 > {0.01 * a!r}\n", **opt)[1]
    assert c["lavaan_options"]["optim.method"] == "nlminb"
    _same_solution(c, base, {"a2": a, "b2": b})
    for p, q in zip(c["parameters"], base["parameters"]):
        if q["free"]:
            assert p["est"] / _unit(p, {"a2": a, "b2": b}, {}) == pytest.approx(q["est"], rel=REL, abs=REL), (p["lhs"], p["op"], p["rhs"])
    label = {p["label"]: p["est"] for p in c["parameters"]}
    assert label["t1"] / a ** 2 == pytest.approx(2 * label["u2"] / b ** 2, rel=1e-12)          # the equality holds exactly
    m = c["blocks"]["fit_full"]["measures"]
    assert m["chisq"] == pytest.approx(2 * (m["unrestricted.logl"] - m["logl"]), rel=REL)


@pytest.mark.parametrize("a, b", [(1.0, 1.0), (1e3, 1e-3)], ids=["1", "1e12"])
def test_PRE_R4_3_an_active_limit_is_held_and_not_interpretable(a, b, sess, tmp_path):  # noqa: F811
    df = frame("missing.csv")
    df["a2"] *= a
    df["b2"] *= b
    c = fit(sess, tmp_path, df, BOUNDED + f"t1/{a ** 2!r} == 2*u2/{b ** 2!r}\nl2 > {0.9 * a!r}\n", group_equal=("loadings",))[1]
    assert next(p["est"] for p in c["parameters"] if p["label"] == "l2") / a == pytest.approx(0.9, rel=1e-6)
    assert c["fit"]["chisq"] == pytest.approx(51.036164867, rel=1e-6) and c["admissibility"]["interpretable"] is False
    assert "is active" in " ".join(c["admissibility"]["explanations"])


# ---- FIX180-1: groups of unequal size, FIML, parameters shared by the groups, a factor on a predictor away from zero ------

@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("equal", [("loadings",), ("loadings", "intercepts"), ("loadings", "regressions")], ids="+".join)
@pytest.mark.parametrize("mean", [12, 400, 1900])
def test_FIX180_1_unequal_groups_with_a_predictor_away_from_zero(mean, equal, estimator, sess, tmp_path):  # noqa: F811
    """v1.7.1 withheld the right solution ("0.25 standard errors away from a maximum"): its last steps weighted the groups by
    their size twice. Every earlier test had groups of equal size, where that has no effect."""
    df = _far_data()
    df = df[(df["group"] == "A") | (df.index % 6 == 0)].reset_index(drop=True)
    df.loc[np.random.default_rng(5).choice(len(df), 60, replace=False), "y2"] = np.nan
    assert df["group"].value_counts().to_dict() == {"A": 300, "B": 100}
    shift = mean * min(df[df["group"] == g]["x1"].std() for g in "AB")
    d, opt = df.assign(x1=df["x1"] + shift), {"estimator": estimator, "group_equal": equal}
    base = fit(sess, tmp_path, df.assign(x1=d["x1"] - shift), FAR, **opt)[1]
    c = fit(sess, tmp_path, d, FAR, **opt)[1]
    _same_solution(_free_of_intercepts(c), _free_of_intercepts(base), {})
    assert c["blocks"]["admissibility"]["solution"]["distance"] < 1e-6


def test_PRE_R4_3_a_limit_beside_equal_labels_reaches_the_maximum(sess, tmp_path):  # noqa: F811
    """Equal labels in two groups are linear equalities too. The limit is inactive: same solution as without it."""
    text = "A =~ a1 + l2*a2 + l3*a3\nB =~ b1 + m2*b2 + b3\n"
    c, base = (fit(sess, tmp_path, frame("missing.csv"), text + rule)[1] for rule in ("l3 > l2 - 5\n", ""))
    assert c["blocks"]["admissibility"]["solution"]["distance"] < 1e-6
    _same_solution(c, base, {})


# ---- review P3-2: no verdict on identification from a missing spectrum ------------------------------------------------------

@pytest.mark.parametrize("equal", [(), ("loadings", "intercepts")], ids=["free", "equal"])
@pytest.mark.parametrize("identified", [True, False])
def test_FIX180_2_information_is_judged_when_the_solution_check_fails(identified, equal, sess, tmp_path, monkeypatch):  # noqa: F811
    from statexplore.analysis.sem import numerics

    head = "sx_solution <- function(fit, H = NULL) {"
    assert numerics._R.count(head) == 1
    text = CFA if identified else CFA + "B ~~ 0*A\n" + "A ~ c(q1,q2)*1\na1 ~ c(p1,p2)*1\na2 ~ c(p3,p4)*1\na3 ~ c(p5,p6)*1\n"
    whole = fit(sess, tmp_path, frame(), text, missing="listwise", group_equal=equal)[1]["admissibility"]
    monkeypatch.setattr(numerics, "_R", numerics._R.replace(head, head + ' stop("made to fail")'))
    ad = fit(sess, tmp_path, frame(), text, missing="listwise", group_equal=equal)[1]["admissibility"]
    assert whole["interpretable"] is identified and ad["interpretable"] is False
    a, b = ad["information"], whole["information"]
    assert a["basis"] == b["basis"] == "expected" and a["full_rank"] is b["full_rank"] is identified, (a, b)
    assert a["dim"] == b["dim"] and a["observed_ratio"] is not None


def test_FIX180_2_missing_spectrum_is_no_full_rank():
    import copy
    from types import SimpleNamespace

    from statexplore.analysis.sem import cfa

    assert cfa.information_check({})["full_rank"] is False
    ok = {"eigen": [1.5, 1.0, 0.5], "nonpositive_diagonal": 0, "dim": 3, "projected": False}
    c = {"convergence": {"converged": True, "iterations": 9, "post_check": True}, "parameters": [], "fit": {"df": 2},
         "lavaan_options": {}, "blocks": {"admissibility": {
             "solution": {"distance": 1e-6, "min_eigen": 0.3, "asymmetry": 1e-9}, "df": 2, "info_dim": 3, "vcov_ok": True,
             "vcov_finite": True, "info_eigen": [1.0, 0.7, 0.4], "info_expected_eq": ok, "info_observed_eq": ok, "vcov_eq": ok}}}
    b = SimpleNamespace(model=SimpleNamespace(latents=lambda: [], constraints=(), defined=()))
    assert cfa.admissibility(c, b)["interpretable"] is True
    bad = copy.deepcopy(c)
    bad["blocks"]["admissibility"].update(info_eigen=[], info_expected_eq=None, info_observed_eq=None)
    ad = cfa.admissibility(bad, b)
    assert ad["interpretable"] is False and ad["identified"] is None and ad["information"]["full_rank"] is False
    assert "could not be checked" in ad["explanations"][0] and "is not identified" not in " ".join(ad["explanations"])
