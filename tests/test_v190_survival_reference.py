"""v1.9.0 group A against independent reference values (tests/fixtures/v190/survival: numpy only, written without reading the
program or using R). Tolerances fixed before the run: 1e-10 for direct formulas, 1e-6 x max(1, |reference|) for fitted values."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from test_v190_survival import CODES, data, run, table

FX = Path(__file__).parent / "fixtures" / "v190" / "survival"
REF = json.loads((FX / "expected.json").read_text(encoding="utf-8"))
pytestmark = pytest.mark.r


def same(got, want, tol=1e-10, scale=False):
    if want is None:
        assert got is None or pd.isna(got), (got, want)
    else:
        assert got is not None and abs(got - want) <= tol * (max(1.0, abs(want)) if scale else 1.0), (got, want)


def cohort(tmp_path, name="cohort", cat=("status", "group", "unit")):
    return data(tmp_path, pd.read_csv(FX / f"{name}.csv"), cat)


@pytest.mark.parametrize("name", ["admissions", "cohort"])
@pytest.mark.parametrize("by", [False, True])
def test_kaplan_meier(r_session, tmp_path, name, by):
    r, _ = run(r_session, cohort(tmp_path, name), "surv_km", {"net_confirmed": True}, **({"group": "group"} if by else {}))
    cur, summ = table(r, "Survival curve"), table(r, "Survival summary")
    for g in summ.group:
        ref = REF["kaplan_meier"][name][f"group_{g}" if by else "overall"]
        s, c = summ[summ.group == g].iloc[0], cur[cur.group == g]
        assert (s.n, s.events, s.censored) == (ref["n"], ref["total_events"], ref["total_censored"]) and len(c) == len(ref["table"])
        for a, b in (("median", "median"), ("median_ci_low", "median_lower"), ("median_ci_high", "median_upper")):
            same(s[a], ref[b])
        for x, y in zip(c.itertuples(), ref["table"]):
            assert (x.time, x.at_risk, x.events, x.censored) == (y["time"], y["n_risk"], y["events"], y["censored"])
            same(x.estimate, y["survival"])
            if 0 < y["survival"] < 1:
                same(x.se, y["std_error"]), same(x.ci_low, y["lower"]), same(x.ci_high, y["upper"])


@pytest.mark.parametrize("name,by,key", [("admissions", "group", "admissions_group"), ("cohort", "group", "cohort_group"), ("cohort", "unit", "cohort_unit")])
def test_log_rank(r_session, tmp_path, name, by, key):
    r, _ = run(r_session, cohort(tmp_path, name), "surv_km", {"net_confirmed": True}, group=by)
    ref, t, g = REF["logrank"][key], table(r, "Log-rank test").iloc[0], table(r, "Log-rank groups")
    chi = next(ref[k] for k in ref if k.startswith("chi"))
    same(t.chi2, chi), same(t.p, next(ref[k] for k in ref if k in ("p", "p_value")))
    assert t.df == ref["df"] and list(g.n) == ref["n"]
    for i in range(len(g)):
        same(g.observed[i], ref["observed"][i]), same(g.expected[i], ref["expected"][i])


@pytest.mark.parametrize("name", ["admissions", "cohort"])
@pytest.mark.parametrize("by", [False, True])
def test_cumulative_incidence(r_session, tmp_path, name, by):
    r, _ = run(r_session, cohort(tmp_path, name), "surv_cif", **({"group": "group"} if by else {}))
    cur = table(r, "Cumulative incidence curve")
    for g in cur.group.unique():
        ref = REF["aalen_johansen"][name][f"group_{g}" if by else "overall"]
        for k in (1, 2):
            c = cur[(cur.group == g) & (cur.outcome == str(k))]
            assert len(c) == len(ref)
            for x, y in zip(c.itertuples(), ref):
                z = y[f"cause_{k}"]
                assert (x.time, x.at_risk, x.events) == (y["time"], y["n_risk"], y[f"events_{k}"])
                same(x.estimate, z["cif"]), same(x.event_free, y["event_free"])
                if 0 < z["cif"] < 1:
                    same(x.se, z["std_error"]), same(x.ci_low, z["lower_loglog"]), same(x.ci_high, z["upper_loglog"])


MODELS = {"cohort_group": (["group"], {}, {}), "cohort_group_age_unit": (["group", "age", "unit"], {}, {}),
          "cohort_group_age_strata_unit": (["group", "age"], {"strata": "unit"}, {}),
          "cohort_group_by_age": (["group", "age"], {}, {"interactions": "two_way"}),
          "cause2_cohort_group_age_unit": (["group", "age", "unit"], {}, {"event": 2, "competing": 1})}


@pytest.mark.parametrize("key", [k for k in REF["cox"] if k.split("__")[0] in MODELS])
def test_cox(r_session, tmp_path, key):
    model, ties = key.split("__")
    preds, slots, opts = MODELS[model]
    r, _ = run(r_session, cohort(tmp_path, cat=("status", "unit")), "surv_cox", {"ties": ties, **opts}, predictors=preds, **slots)
    ref, c = REF["cox"][key], table(r, "Coefficients")
    assert len(c) == len(ref["terms"])
    for i, term in enumerate(ref["terms"]):
        want = ref["coefficients"][term]
        same(c.B[i], want["coef"] if isinstance(want, dict) else want, 1e-6, True)
        same(c.se[i], ref["covariance"][i][i] ** 0.5, 1e-6, True)
    fit, tests = table(r, "Model fit").iloc[0], table(r, "Overall tests").set_index("test")
    same(fit.log_likelihood, next(ref[k] for k in ("loglik", "loglik_max", "loglik_maximum") if k in ref), 1e-6, True)
    for a, b in (("likelihood ratio", "likelihood_ratio"), ("Wald", "wald"), ("score", "score")):
        x = ref["tests"][b]
        same(tests.chi2[a], next(x[k] for k in x if k.startswith(("chi", "stat"))), 1e-6, True)


@pytest.mark.parametrize("key", list(REF["proportional_hazards"]))
def test_proportional_hazards(r_session, tmp_path, key):
    """Exact score test of the reference, Kaplan-Meier transform. Compared on terms with one coefficient and on the global test."""
    preds, slots, opts = MODELS[key.split("__")[0]]
    r, _ = run(r_session, cohort(tmp_path, cat=("status", "unit")), "surv_cox", opts, predictors=preds, **slots)
    t, ref = table(r, "Proportional hazards").set_index("term"), REF["proportional_hazards"][key]["tests"]["km"]
    same(t.chi2["GLOBAL"], find(ref, "global"), 1e-6, True)
    for name in t.index:
        if name != "GLOBAL":
            want = find(ref, name)
            if want is not None:
                same(t.chi2[name], want, 1e-6, True)


def find(ref, name):
    """chi-square of a named test in the reference, wherever it is listed."""
    for k, v in ref.items():
        if isinstance(v, dict):
            if k.lower() == name.lower():
                return next((v[c] for c in v if c.startswith(("chi", "stat"))), None)
            if (x := find(v, name)) is not None:
                return x
    return None


@pytest.mark.parametrize("g", [0, 1])
def test_adjusted_curves(r_session, tmp_path, g):
    """The program holds age at its mean; a shifted age with mean 0 at 70 years gives the reference profile."""
    d = pd.read_csv(FX / "cohort.csv")
    extra = pd.DataFrame({"id": [9001], "day": [0], "status": [0], "group": [0], "unit": ["A"], "age": [70 * (len(d) + 1) - d.age.sum()]})
    ds = data(tmp_path, pd.concat([d, extra[d.columns]]), ("status", "unit"))          # censored at 0: never at risk
    r, _ = run(r_session, ds, "surv_cox", predictors=["group", "age", "unit"])
    c, ref = table(r, "Adjusted survival curves"), REF["adjusted_survival"]["profiles"][f"group_{g}_age_70_unit_A"]["table"]
    c = c[c.group == f"group = {g}"]
    assert list(c.time) == [x["time"] for x in ref]
    lo, hi = ("lower_loglog", "upper_loglog")
    for x, y in zip(c.itertuples(), ref):
        same(x.estimate, y["survival"], 1e-6), same(x.ci_low, y[lo], 1e-6), same(x.ci_high, y[hi], 1e-6)
