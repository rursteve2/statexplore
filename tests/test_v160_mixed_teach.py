"""v1.6.0 workstream E teaching (T01-T03, T02 SIM14): structured mixed-model lessons method.L02 / method.L04, worked
examples ex.L02 / ex.L04, exercises groupL and the random intercept / slope trajectory simulation SIM14.

Oracles are independent of the app: numpy / scipy formulas written here (lesson numbers, exercise answers, SIM14 data
rebuilt from the documented draw order), the PF127 fixture's native R closed forms for SIM14 (sim14_reference.R, built
from an explicit G matrix) and its native R worked-example references (examples_reference.R, committed before the app
comparison). Monte Carlo checks: 4.5 Monte Carlo SE (V15-PF14 rule, fixed before any run). The inherited library tests
additionally run every r_check in native R and every worked example through the production route.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate, stats

from statexplore import teaching_library as TL
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import schema as S
from statexplore.teaching_library import sim_mixed as SM
from statexplore.teaching_library import simulate as sim
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
LESSONS = ["method.L02", "method.L04"]
PF127 = Path(__file__).parent / "fixtures" / "v160" / "PF127_mixed_teaching"
CF = 1e-10


def close(a, b, tol=CF):
    return abs(a - b) <= tol * max(1.0, abs(b))


# ---------------------------------------------------------------------------------------------------- T01 lessons

def test_T01_structured_routes_all_mapped_to_L02_L04():
    mine = [r for r in all_routes() if r.startswith(("mixedstruct:", "registry:mixed_structured"))]
    assert len(mine) > 40
    for r in mine:
        assert any(o in LESSONS for o in LIB.route_index.get(r, [])), r
    for lid in LESSONS:
        les = LIB.lessons[lid]
        assert les["status"] == "supported" and set(les["levels"]) == set(S.LEVELS)
        for r in les["routes"]:
            if "?" in r:
                assert les["options"][r].strip(), (lid, r)
    assert S.validate_lesson(LIB.lessons["method.L02"], routes=set(all_routes())) == []


_THRESH = re.compile(r"(icc|vpc|intraclass)[^.]{0,25}(>=|>|≥|above|at least|exceeds?)\s*0?\.\d", re.I)


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_no_universal_icc_threshold_and_no_causal_claim(lid):
    les = LIB.lessons[lid]
    body = json.dumps({k: v for k, v in les.items() if k not in ("mistakes", "reporting")})
    assert not _THRESH.search(body), _THRESH.search(body).group(0)
    lv = json.dumps(les["levels"]).lower()
    assert "no universal icc or vpc threshold" in lv
    assert "no causal claim" in lv
    for st in S.STYLES:
        assert not _THRESH.search(les["reporting"]["examples"][st])
        assert "caus" not in les["reporting"]["examples"][st].lower()


PINNED = {   # facts the binding contract / production code pin (CONTRACTS.md section 5; analysis/mixed_struct.py)
    "method.L02": ["(1 | ward) + (1 | ward:patient)", "l01.nesting.ambiguous", "l02.crossed.disconnected",
                   "l03.slope.factor_double_bar", "l11.kr.ml", "l11.compare.reml_different_fixed",
                   "l11.compare.boundary_naive", "50:50", "b = 1000", "l02.singular", "never simplified",
                   "tau00 + 2 t tau01 + t^2 tau11", "l10.vpc.universal_scalar", "fixed-effect uncertainty only",
                   "nsim = 250", "l12.recommend.auto_refit", "satterthwaite", "kenward-roger"],
    "method.L04": ["offset(log(patient_days))", "l04.exposure.twice", "l04.exposure.nonpositive", "q = 15",
                   "l04.compare.unlike_approximation", "l04.nb2.poisson_boundary", "never switched to poisson",
                   "l05.gamma.laplace_unverified", "pi^2/3", "pi^2/6", "ln(1 + 1/lambda)", "l10.icc.obs_scale_unverified",
                   "q = 30", "q = 60", "conditional", "marginal", "l11.df.glmm", "tolerance 1e-12",
                   "glmmadaptive", "l04.aghq.crossed"],
}


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_L02_lesson_states_the_pinned_conventions(lid):
    text = json.dumps(LIB.lessons[lid]).lower()
    for phrase in PINNED[lid]:
        assert phrase.lower() in text, (lid, phrase)


def test_T01_L04_lesson_states_the_pinned_conventions():
    """The pinned facts agree with the production constants they describe."""
    from statexplore.analysis import mixed_struct as MS
    from statexplore.analysis import model_builder as MB

    text = json.dumps(LIB.lessons["method.L04"]).lower()
    assert MB.DEFAULT_AGHQ == 15 and MS.Q_MARG == 30 and MS.Q_CHECK == 60
    assert "tolpwrss = 1e-12" in MS.GLMER_CONTROL.lower() and "tolerance 1e-12" in text
    assert MS.LATENT_VAR == {"logit": "pi^2 / 3", "probit": "1", "cloglog": "pi^2 / 6"}
    assert MB.FAMILY_LINKS["gamma"] == ("log",) and "log link" in text
    from statexplore.extensions import ws_mixed

    for rid in re.findall(r"(?<![\w.])(l\d\d\.[a-z0-9_.]+[a-z0-9])", text + json.dumps(LIB.lessons["method.L02"]).lower()):
        assert rid in ws_mixed.REFUSALS, rid                                   # every cited id exists


def _vals(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


def test_T01_lesson_numeric_examples_match_independent_numpy():
    v = _vals("method.L02")
    tw, G, s2 = 0.25, np.array([[1.0, -0.3 * 0.25], [-0.3 * 0.25, 0.0625]]), 0.36
    z = lambda t: np.array([1.0, t])  # noqa: E731
    var = lambda t: tw + z(t) @ G @ z(t) + s2  # noqa: E731
    assert close(v["var_t0"], var(0)) and close(v["var_t4"], var(4))
    assert close(v["vpc_ward_t0"], tw / var(0))
    assert close(v["vpc_patient_t0"], z(0) @ G @ z(0) / var(0)) and close(v["vpc_patient_t4"], z(4) @ G @ z(4) / var(4))
    ts = np.linspace(-5, 5, 100001)
    assert abs(v["t_min"] - ts[np.argmin([z(t) @ G @ z(t) for t in ts])]) <= 1e-4         # brute-force minimum
    assert close(v["cor_t0_t4"], (tw + z(0) @ G @ z(4)) / math.sqrt(var(0) * var(4)))
    v = _vals("method.L04")
    assert close(v["prob_cond"], 1 / (1 + math.e))
    pm = integrate.quad(lambda u: stats.norm.pdf(u) / (1 + math.exp(1 - u)), -40, 40, epsabs=1e-14, epsrel=1e-13)[0]
    assert close(v["prob_marg"], pm, 1e-9) and v["prob_marg"] > v["prob_cond"]
    assert close(v["vpc_latent"], 1 / (1 + math.pi ** 2 / 3))
    mm = integrate.quad(lambda u: 2 * math.exp(u) * stats.norm.pdf(u, 0, math.sqrt(0.3)), -20, 20, epsrel=1e-13)[0]
    assert close(v["mu_cond"], 2.0) and close(v["mu_marg"], mm, 1e-9)                 # E[exp(u)] = exp(s2 / 2)
    assert close(v["vpc_obs"], 0.3 / (0.3 + math.log1p(1 / mm)), 1e-9)


# ------------------------------------------------------------------------------- T03 examples, data, exercises

def test_T03_exercise_answers_independent():
    e = LIB.exercises
    G = np.array([[0.81, -0.054], [-0.054, 0.04]])
    v3 = np.array([1, 3.0]) @ G @ np.array([1, 3.0]) + 0.25
    assert close(e["exr.L02.var_curve"]["answer"], round(v3, 3))
    assert close(e["exr.L02.vpc_at_t"]["answer"], round((v3 - 0.25) / v3, 3))
    tau0, tau1, rho = 1.0, 0.3, -0.6
    ts = np.linspace(0, 4, 40001)
    assert abs(e["exr.L02.sim14"]["answer"] - ts[np.argmin(tau0 ** 2 + 2 * ts * rho * tau0 * tau1 + ts ** 2 * tau1 ** 2)]) < 1e-3
    r = sim.run("SIM14", {"tau0": tau0, "tau1": tau1, "rho": rho, "reps": 100}, seed=1)
    assert close(r.reference["t_min_variance"]["value"], e["exr.L02.sim14"]["answer"])
    assert close(e["exr.L04.latent_vpc"]["answer"], round(0.5 / (0.5 + math.pi ** 2 / 3), 3))
    df = D.DATASETS["ds.falls_wards"].frame()                                          # answer key from the data
    agg = df.groupby("programme")[["falls", "patient_days"]].sum()
    crude = (agg.loc["Yes", "falls"] / agg.loc["Yes", "patient_days"]) / (agg.loc["No", "falls"] / agg.loc["No", "patient_days"])
    assert close(e["exr.L04.crude_rr"]["answer"], round(crude, 3))
    assert str(int(agg.loc["Yes", "falls"])) in e["exr.L04.crude_rr"]["prompt"]
    for lid in LESSONS:
        modes = {x["mode"] for x in e.values() if lid in x["lessons"]}
        assert modes == {"choice", "numeric"}, lid


@pytest.mark.parametrize("ds_id", ("ds.pain_wards_long", "ds.falls_wards"))
def test_T03_mixed_datasets_byte_pinned_to_PF127(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (PF127 / "data" / f"{ds_id}.csv").read_bytes()
    assert D.DATASETS[ds_id].domain in ("nursing", "clinical")


def test_T03_pain_wards_patient_ids_restart_within_wards():
    df = D.DATASETS["ds.pain_wards_long"].frame()
    assert df.groupby("ward")["patient"].nunique().eq(8).all() and df["patient"].nunique() == 8
    assert len(df) == 400 and df.groupby(["ward", "patient"]).size().eq(5).all()
    assert df.groupby("ward")["arm"].nunique().eq(1).all()                             # arm is a ward-level variable


def test_T03_worked_examples_expected_equal_PF127_reference():
    ref = json.loads((PF127 / "examples_expected.json").read_text(encoding="utf-8"))
    mine = {k: v for k, v in X.expected().items() if k.startswith("ex.L")}
    assert mine == ref and set(ref) == {k for k in X.EXAMPLES if k.startswith("ex.L")}
    for eid in ref:
        e = X.EXAMPLES[eid]
        assert e.lesson in LESSONS and X.checks(eid) and {c.name for c in X.checks(eid)} <= set(ref[eid])
        assert X.TOLERANCE[eid][0] == 1e-4                                             # PAR tier, declared in PF127
    m = X.EXAMPLES["ex.L02"].options["structured"]
    assert [b["group"] for b in m["random"]] == [["ward"], ["ward", "patient"]]        # nesting written out
    assert X.EXAMPLES["ex.L04"].options["formula"].count("offset(log(patient_days))") == 1


# --------------------------------------------------------------------------------------------------- T02 SIM14

REF14 = json.loads((PF127 / "sim14_reference.json").read_text(encoding="utf-8"))


def _p(name):
    s = dict(REF14[name]["params"])
    return dict(s, slope=0.5, persons=30, reps=100)


@pytest.mark.parametrize("name", sorted(REF14))
def test_T02_SIM14_population_values_match_PF127_closed_forms(name):
    p = _p(name)
    pop = SM.population(p)
    want = REF14[name]
    wv = np.atleast_1d(np.asarray(want["var"], float))
    assert np.allclose(pop["var"], wv, rtol=CF, atol=CF)
    assert np.allclose(pop["vpc"], np.atleast_1d(np.asarray(want["vpc"], float)), rtol=CF, atol=CF)
    assert np.allclose(pop["t"], np.atleast_1d(np.asarray(want["t"], float)), atol=CF)
    if p["occasions"] > 1:
        assert close(pop["cov_first_last"], want["cov_first_last"])
    else:
        assert pop["cov_first_last"] is None
    if p["tau1"] > 0:
        assert close(pop["t_min"], want["t_min"])
    else:
        assert pop["t_min"] is None and want.get("t_min") is None
    r = sim.run("SIM14", dict(p, reps=100), seed=3)                   # reference block = the same closed forms
    assert close(r.reference["var_first"]["value"], wv[0])
    if p["occasions"] > 1:
        assert close(r.reference["var_last"]["value"], wv[-1])


def test_T02_SIM14_one_sample_data_rebuilt_independently():
    p = {"tau0": 0.9, "tau1": 0.4, "rho": -0.5, "sigma": 0.7, "slope": -0.2, "persons": 17, "occasions": 6,
         "origin": "centre", "reps": 100}
    r = sim.run("SIM14", p, seed=424242)
    g = np.random.Generator(np.random.PCG64(424242))
    z, e = g.standard_normal((17, 2)), g.standard_normal((17, 6))
    t = np.arange(6) - 2.5
    b0 = 0.9 * z[:, 0]
    b1 = 0.4 * (-0.5 * z[:, 0] + math.sqrt(0.75) * z[:, 1])
    y = -0.2 * t + b0[:, None] + b1[:, None] * t + 0.7 * e
    assert np.allclose(r.one_sample["y"], y, rtol=0, atol=1e-12) and np.allclose(r.one_sample["times"], t)
    assert np.allclose(r.one_sample["var_by_occasion"], y.var(axis=0, ddof=1), atol=1e-12)
    lines = [L for L in r.payload["layers"] if L["kind"] == "lines" and L["label"].startswith("person")]
    assert len(lines) == 12 and np.allclose(lines[0]["y"], -0.2 * t + b0[0] + b1[0] * t, atol=1e-12)


@pytest.mark.parametrize("p", [{"rho": -0.6}, {"rho": 1.0}, {"tau1": 0.0, "rho": 0.7}, {"origin": "centre", "rho": 0.5},
                               {"tau0": 0.0, "tau1": 0.5}, {"occasions": 1}])
def test_T02_SIM14_monte_carlo_matches_closed_form(p):
    r = sim.run("SIM14", dict(p, reps=3000), seed=20261214)
    pop = SM.population(sim.validate("SIM14", dict(p, reps=3000)))
    q = r.empirical["mean_var_first"]
    assert abs(q["estimate"] - pop["var"][0]) <= 4.5 * q["mc_se"], q
    if pop["cov_first_last"] is not None:
        for k, want in (("mean_var_last", pop["var"][-1]), ("mean_cov_first_last", pop["cov_first_last"])):
            q = r.empirical[k]
            assert abs(q["estimate"] - want) <= 4.5 * q["mc_se"], (k, q, want)
    else:
        assert set(r.empirical) == {"mean_var_first"}


def test_T02_SIM14_boundaries_and_dynamic_explanations():
    r = sim.run("SIM14", {"tau1": 0.0, "rho": 0.8, "reps": 100}, seed=1)              # zero slope SD
    assert r.reference["t_min_variance"]["value"] is None and "undefined" in r.reference["t_min_variance"]["kind"]
    assert any("parallel" in n and "no effect" in n for n in r.notes)
    assert not any("Fan" in n for n in r.notes)
    assert math.isclose(r.reference["vpc_first"]["value"], r.reference["vpc_last"]["value"])
    r = sim.run("SIM14", {"rho": 1.0, "reps": 100}, seed=1)                            # correlation +1
    assert any("singular" in n and "l02.singular" in n for n in r.notes)
    r = sim.run("SIM14", {"rho": -1.0, "tau0": 0.8, "tau1": 0.4, "occasions": 7, "origin": "centre", "reps": 100},
                seed=1)                                                                 # lines meet at t* = 2
    assert close(r.reference["t_min_variance"]["value"], 2.0)
    assert any("common point at t = 2" in n for n in r.notes) and any("Fan-in then fan-out" in n for n in r.notes)
    r = sim.run("SIM14", {"occasions": 1, "reps": 100}, seed=1)                       # one occasion
    assert set(r.reference) == {"var_first", "vpc_first"} and any("not identified" in n for n in r.notes)
    assert r.payload["layers"][0]["kind"] == "points" and "one occasion" in r.payload["title"]
    assert not any("ICC" in n for n in r.notes)
    r = sim.run("SIM14", {"rho": -0.9, "tau0": 1.2, "tau1": 0.2, "sigma": 0.7, "occasions": 6, "reps": 100}, seed=1)
    assert any(n.startswith("Fan-in:") for n in r.notes) and "fan-in" in r.payload["title"]
    r = sim.run("SIM14", {"reps": 100}, seed=1)
    assert any(n.startswith("Fan-out") for n in r.notes) and any("l10.vpc.universal_scalar" in n for n in r.notes)
    assert r.labels["var_first"] == "Var(y) at t = 0 (first occasion)" and "t = 4" in r.labels["var_last"]
    r = sim.run("SIM14", {"origin": "centre", "occasions": 3, "reps": 100}, seed=1)
    assert "t = -1 (first occasion)" in r.labels["var_first"] and any("time zero at the first occasion" in n
                                                                      for n in r.notes)
    assert "-0" not in json.dumps(sim.run("SIM14", {"reps": 100}, seed=1).reference["t_min_variance"])


@pytest.mark.parametrize("bad,needle", [({"tau0": 0.0, "tau1": 0.0}, "at least one must be > 0"),
                                        ({"rho": 1.01}, "<= 1"), ({"sigma": 0.0}, "> 0"),
                                        ({"occasions": 0}, ">= 1"), ({"persons": 1}, ">= 2"),
                                        ({"origin": "last"}, "not one of"),
                                        ({"persons": 500, "occasions": 20, "reps": 2000}, "teaching budget")])
def test_T02_SIM14_invalid_controls_refused(bad, needle):
    with pytest.raises(sim.SimError) as ei:
        sim.validate("SIM14", bad)
    assert needle in str(ei.value)


def test_T02_SIM14_registered_seeded_resettable_and_cancellable():
    assert "SIM14" in S.SIM_IDS and "SIM14" in sim.CATALOG
    defaults = {c.key: c.default for c in sim.CATALOG["SIM14"].controls}
    assert sim.validate("SIM14", {}) == defaults                                       # reset = the defaults
    a, b = sim.run("SIM14", {"reps": 300}, seed=5), sim.run("SIM14", {"reps": 300}, seed=5)
    assert a.empirical == b.empirical and a.one_sample == b.one_sample and a.record() == b.record()
    assert a.payload == b.payload
    assert sim.run("SIM14", {"reps": 300}, seed=6).empirical != a.empirical
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 1
    with pytest.raises(sim.SimCancelled):
        sim.run("SIM14", {"reps": 2000}, seed=1, cancel=cancel)
    for lid in LESSONS:
        assert "SIM14" in LIB.lessons[lid]["simulations"]
