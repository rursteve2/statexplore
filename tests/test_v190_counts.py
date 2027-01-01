"""v1.9.0 group B (zero-inflated, hurdle, zero-truncated counts) against independent values (tests/fixtures/v190/counts: numpy and scipy,
written before this code), and the refusals. Tolerances fixed beforehand (validation plan): 1e-5 for estimates, standard errors and
log-likelihoods, 1e-10 for direct calculations."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_v190_survival import data, table

from statexplore.analysis.counts import infinite_parts, recession, specs
from statexplore.analysis.framework import AnalysisInputError, run_analysis, validate

FX = Path(__file__).parent / "fixtures" / "v190" / "counts"
REF = json.loads((FX / "expected.json").read_text(encoding="utf-8"))
SPEC = {s.key: s for s in specs()}
CAT = ("group", "unit")
REASON = "Only nurses with at least one event were recorded"


def near(a, b, tol=1e-5):
    a, b = np.asarray(a, float), np.asarray(b, float)
    assert a.shape == b.shape and np.abs(a - b).max(initial=0) <= tol * max(1, np.abs(b).max(initial=0)), (a, b)


def load(tmp_path, name):
    return data(tmp_path, pd.read_csv(FX / f"{name}.csv"), CAT)


def run(s, ds, key, dist, preds, zero=(), **o):
    v = {"dependent": ["count"], "predictors": list(preds), "exposure": ["hours"]} | ({"zero_predictors": list(zero)} if zero else {})
    r, art = run_analysis(s, ds, SPEC[key], v, {"dist": dist, "unit": 100, "reason": REASON, **o} if key == "cnt_trunc" else {"dist": dist, "unit": 100, **o})
    assert r.status.value in ("ok", "warning"), r.messages
    return r, art


CASES = [("nurses", k, d, m, ["group"], ["group"]) for k, d, m in (
    ("cnt_zi", "poisson", "zip"), ("cnt_zi", "nb2", "zinb"), ("cnt_hurdle", "poisson", "hurdle_poisson"), ("cnt_hurdle", "nb2", "hurdle_nb2"))]
CASES += [("counts2", k, d, m, ["group", "x"], ["x", "unit"]) for _, k, d, m, _, _ in CASES]
CASES += [("truncated", "cnt_trunc", "poisson", "zt_poisson", ["group", "x", "unit"], []), ("truncated", "cnt_trunc", "nb2", "zt_nb2", ["group", "x", "unit"], [])]


@pytest.mark.r
@pytest.mark.parametrize("name,key,dist,model,preds,zero", CASES, ids=[f"{c[0]}-{c[3]}" for c in CASES])
def test_C04_to_C08_both_parts_likelihood_and_predictions(r_session, tmp_path, name, key, dist, model, preds, zero):
    r, art = run(r_session, load(tmp_path, name), key, dist, preds, zero)
    ref = REF["models"][name][model]
    assert len(art) == 1
    for part, t in (("count", "Count part"), ("zero", "Extra-zero part" if key == "cnt_zi" else "Any-event part")):
        want = [c for c in ref["coefficients"] if c["component"] == part or part == "zero" and c["component"] not in ("count",) and "theta" not in c["term"]
                and "theta" not in c["component"]]
        if want:
            got = table(r, t)
            near(got.B, [c["estimate"] for c in want])
            near(got.se, [c["se"] for c in want])
            near(got.p, [c["p"] for c in want])
            near(got.ci_low, [c["lower"] for c in want])
            near(got.ratio_ci_high[1:], np.exp([c["upper"] for c in want[1:]]))
    f = table(r, "Model fit").iloc[0]
    near([f.log_likelihood, f.AIC], [ref["loglik"], ref["aic"]])
    near([f.pearson_chi2], [ref["pearson_rss"]])
    assert f.parameters == ref["n_parameters"] and f.df_residual == ref["residual_df"] and f.n == ref["n"]
    if dist == "nb2":
        d = table(r, "Dispersion").iloc[0]
        near([d.theta, d.theta_ci_low, d.theta_ci_high], [ref["theta"], ref["theta_lower"], ref["theta_upper"]])
    d = table(r, "Observed and fitted counts")
    near(d.fitted, ref["distribution"]["fitted"]), near(d.observed, ref["distribution"]["observed"], 1e-10)
    # profiles: group 0 and 1, the others at the mean or reference level; the reference parameters and covariance give the values
    _profiles(r, ref, key, dist, name, preds, zero)
    c = table(r, "Models compared")
    if key != "cnt_trunc" and name == "nurses":
        near(c.log_likelihood[:2], [REF["models"]["nurses"]["poisson"]["loglik"], REF["models"]["nurses"]["nb2"]["loglik"]])


def _profiles(r, ref, key, dist, name, preds, zero):
    d = pd.read_csv(FX / f"{name}.csv")
    par, V = np.array([c["estimate"] for c in ref["coefficients"]]), np.array(ref["covariance"])
    nc = sum(c["component"] == "count" for c in ref["coefficients"])

    def row(vs, g):
        out = [1.0]
        for v in vs:
            out += [float(g)] if v == "group" else [d.x.mean()] if v == "x" else [0.0, 0.0]
        return np.array(out)

    def f(p, g):
        mu = d.hours.median() / 100 * np.exp(row(preds, g) @ p[:nc])
        th = np.exp(p[-1]) if dist == "nb2" else None
        f0 = np.exp(-mu) if th is None else (th / (th + mu)) ** th
        if key == "cnt_trunc":
            return np.log(mu / (1 - f0)), 0.0
        q = 1 / (1 + np.exp(-(row(zero, g) @ p[nc:nc + len(row(zero, g))])))
        return (np.log((1 - q) * mu), q + (1 - q) * f0) if key == "cnt_zi" else (np.log(q * mu / (1 - f0)), 1 - q)

    def se(h):
        g = np.array([(h(par + e) - h(par - e)) / 2e-5 for e in np.eye(len(par)) * 1e-5])
        return np.sqrt(g @ V @ g)

    t = table(r, "Predicted means")
    near(t["mean"], [np.exp(f(par, g)[0]) for g in (0, 1)])
    near(t.mean_ci_low, [np.exp(f(par, g)[0] - 1.959963984540054 * se(lambda p, g=g: f(p, g)[0])) for g in (0, 1)])
    near(t.probability_of_zero, [f(par, g)[1] for g in (0, 1)])
    if key != "cnt_trunc":
        near(t.se_probability, [se(lambda p, g=g: f(p, g)[1]) for g in (0, 1)])
    b = f(par, 1)[0] - f(par, 0)[0]
    s = se(lambda p: f(p, 1)[0] - f(p, 0)[0])
    near([t.overall_ratio[1], t.overall_ratio_ci_low[1]], [np.exp(b), np.exp(b - 1.959963984540054 * s)])


@pytest.mark.r
def test_C01_raw_rates(r_session, tmp_path):
    r, _ = run(r_session, load(tmp_path, "nurses"), "cnt_zi", "poisson", ["group"], ["group"])
    t = table(r, "Raw data by group")
    d = pd.read_csv(FX / "nurses.csv").groupby("group")
    assert t.n.tolist() == d.size().tolist() and t.events.tolist() == d["count"].sum().tolist()
    near(t.rate, 100 * d["count"].sum() / d["hours"].sum(), 1e-12)


@pytest.mark.r
def test_C02_exposure_unit_moves_only_the_count_intercept(r_session, tmp_path):
    ds = load(tmp_path, "counts2")
    a, _ = run(r_session, ds, "cnt_zi", "nb2", ["group", "x"], ["x", "unit"])
    b, _ = run(r_session, ds, "cnt_zi", "nb2", ["group", "x"], ["x", "unit"], unit=1)
    near(table(a, "Count part").B - table(b, "Count part").B, [np.log(100), 0, 0])
    near(table(a, "Extra-zero part").B, table(b, "Extra-zero part").B)
    near(table(a, "Predicted means")["mean"], table(b, "Predicted means")["mean"])      # for a person with the median exposure


@pytest.mark.r
def test_influence_is_close_to_leaving_the_row_out(r_session, tmp_path):
    d = pd.read_csv(FX / "counts2.csv")
    r, _ = run(r_session, data(tmp_path, d, CAT), "cnt_hurdle", "nb2", ["group", "x"], ["x"])
    t, full = table(r, "Influence").iloc[0], {}
    for k, x in (("all", d), ("out", d.drop(index=int(t["row"]) - 1))):
        q, _ = run(r_session, data(tmp_path, x, CAT), "cnt_hurdle", "nb2", ["group", "x"], ["x"])
        full[k] = np.r_[table(q, "Count part").B, table(q, "Any-event part").B, table(q, "Dispersion").log_theta]
        se = np.r_[table(q, "Count part").se, table(q, "Any-event part").se, table(q, "Dispersion").se_log_theta] if k == "all" else se
    assert np.abs(full["all"] - full["out"]).__truediv__(se).max() == pytest.approx(t.largest_change_in_se, rel=0.35)


def _vars(key, zero=("group",)):
    return {"dependent": ["count"], "predictors": ["group"], "exposure": ["hours"]} | ({"zero_predictors": list(zero)} if key != "cnt_trunc" else {})


@pytest.mark.parametrize("change,key,rid", [
    (lambda d: d.assign(count=[-1, *d["count"][1:]]), "cnt_zi", "n01.count.invalid"), (lambda d: d.assign(count=[1.5, *d["count"][1:]]), "cnt_hurdle", "n01.count.invalid"),
    (lambda d: d.assign(hours=[0, *d.hours[1:]]), "cnt_zi", "n01.exposure.invalid"), (lambda d: d.assign(hours=[None, *d.hours[1:]]), "cnt_zi", "n01.exposure.invalid"),
    (lambda d: d.assign(hours=[-3, *d.hours[1:]]), "cnt_trunc", "n01.exposure.invalid"), (lambda d: d, "cnt_trunc", "n03.trunc.zeros"),
    (lambda d: d[d["count"] > 0], "cnt_trunc", "n03.trunc.reason"), (lambda d: d[d["count"] > 0], "cnt_zi", "n02.zeros.none"),
    (lambda d: d[d["count"] > 0], "cnt_hurdle", "n02.zeros.none"), (lambda d: d.assign(count=0), "cnt_hurdle", "n02.zeros.all")])
def test_C08_to_C11_refusals(tmp_path, change, key, rid):
    d = change(pd.read_csv(FX / "nurses.csv"))
    ds = data(tmp_path, d, CAT)
    if rid == "n02.zeros.all":
        with pytest.raises(AnalysisInputError, match=rid):
            SPEC[key].check(ds, _vars(key), {"dist": "nb2"})
        return
    with pytest.raises(AnalysisInputError, match=rid) as e:
        validate(SPEC[key], ds, _vars(key), {"dist": "nb2"})
    if rid.startswith("n01"):
        assert "row 1." in str(e.value)


def test_C16_repeated_person(tmp_path):
    d = pd.read_csv(FX / "nurses.csv")
    d.loc[1, "id"] = d.loc[0, "id"]
    with pytest.raises(AnalysisInputError, match="n01.rows.repeated"):
        validate(SPEC["cnt_zi"], data(tmp_path, d, CAT), _vars("cnt_zi") | {"id": ["id"]}, {})


def test_C12_infinite_parts_are_found_before_the_fit(tmp_path):
    a = load(tmp_path, "edge_zero_group")
    assert infinite_parts("cnt_zi", a, _vars("cnt_zi"), {}) and infinite_parts("cnt_hurdle", a, _vars("cnt_hurdle"), {})
    b = load(tmp_path, "edge_no_zero_group")
    assert infinite_parts("cnt_zi", b, _vars("cnt_zi"), {}) == ["extra-zero part (a group has no zero)"]
    assert infinite_parts("cnt_hurdle", b, _vars("cnt_hurdle"), {}) == ["any-event part (a group has only zeros or no zero)"]
    assert infinite_parts("cnt_hurdle", b, _vars("cnt_hurdle", ()), {}) == []                    # fine without the group in the zero part
    for n in ("nurses", "counts2"):
        assert infinite_parts("cnt_zi", load(tmp_path, n), _vars("cnt_zi"), {}) == []
    d = pd.DataFrame({"count": [1, 1, 1, 2, 3, 1], "hours": 10, "group": [0, 0, 0, 1, 1, 1]})
    assert infinite_parts("cnt_trunc", data(tmp_path, d, CAT), _vars("cnt_trunc"), {})
    assert not recession(np.eye(2), np.ones((3, 2)))


@pytest.mark.r
@pytest.mark.parametrize("name,key,dist,text", [
    ("edge_p_to_zero", "cnt_zi", "poisson", "no extra zeros"), ("edge_theta_to_infinity", "cnt_hurdle", "nb2", "Choose the Poisson version"),
    ("edge_theta_to_infinity", "cnt_zi", "nb2", "Choose the Poisson version")])
def test_C12_estimates_at_the_edge_are_withheld(r_session, tmp_path, name, key, dist, text):
    d = pd.read_csv(FX / f"{name}.csv")
    d["group"] = np.arange(len(d)) % 2                              # the table has one group; any predictor will do
    ds = data(tmp_path, d, CAT)
    v = {"dependent": ["count"], "predictors": ["group"], "exposure": ["hours"]}
    r, _ = run_analysis(r_session, ds, SPEC[key], v, {"dist": dist, "unit": 100})
    assert r.status.value == "failed" and "Withheld" in " ".join(r.messages) and text in " ".join(r.messages), r.messages


@pytest.mark.r
def test_C14_notes_give_the_direction_of_the_zero_part(r_session, tmp_path):
    ds = load(tmp_path, "nurses")
    a, _ = run(r_session, ds, "cnt_zi", "poisson", ["group"], ["group"])
    b, _ = run(r_session, ds, "cnt_hurdle", "poisson", ["group"], ["group"])
    note = {t.name: t.notes for r in (a, b) for t in r.tables}
    assert "EXTRA zero" in note["Extra-zero part"] and "ANY event" in note["Any-event part"] and "not the ratio of the overall means" in note["Count part"]


@pytest.mark.r
def test_without_exposure_zero_predictors_and_with_interactions(r_session, tmp_path):
    ds = load(tmp_path, "counts2")
    v = {"dependent": ["count"], "predictors": ["group", "x"]}
    r, _ = run_analysis(r_session, ds, SPEC["cnt_zi"], v, {"dist": "nb2", "interactions": "two_way"})
    assert r.status.value in ("ok", "warning"), r.messages
    assert "count_ratio" in table(r, "Count part") and len(table(r, "Count part")) == 4 and len(table(r, "Extra-zero part")) == 1
