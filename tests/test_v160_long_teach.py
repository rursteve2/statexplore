"""v1.6.0 workstream F teaching (T01-T03, T02 SIM16): lessons method.L06-L08, worked examples ex.W06-ex.W08, exercises
groupLONG and the within / between simulation SIM16 (sign reversal).

Oracles are independent of the app: numpy formulas written here (lesson numbers, exercise answers, SIM16 data rebuilt
from the documented draw order and slopes recomputed by np.polyfit), the PF127 fixture's native R closed forms for
SIM16 (sim16_reference.R) and its native R worked-example references (examples_reference.R, committed before the app
comparison, f28ee72). Monte Carlo checks: 4.5 Monte Carlo SE (V15-PF14 rule, fixed before any run)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from statexplore import teaching_library as TL
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import schema as S
from statexplore.teaching_library import sim_long as SL
from statexplore.teaching_library import simulate as sim
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
LESSONS = ["method.L06", "method.L07", "method.L08"]
PF127 = Path(__file__).parent / "fixtures" / "v160" / "PF127_long_teaching"
CF = 1e-10


def close(a, b, tol=CF):
    return abs(a - b) <= tol * max(1.0, abs(b))


# ---------------------------------------------------------------------------------------------------- T01 lessons

def test_T01_long_routes_all_mapped_to_L06_L08():
    mine = [r for r in all_routes() if r.startswith(("long:", "registry:mixed_longitudinal"))]
    assert len(mine) > 40
    for r in mine:
        assert any(o in LESSONS for o in LIB.route_index.get(r, [])), r
    for lid in LESSONS:
        les = LIB.lessons[lid]
        assert les["status"] == "supported" and set(les["levels"]) == set(S.LEVELS)
        assert S.validate_lesson(les, routes=set(all_routes()), refs=set(LIB.references)) == []
        assert les["code"]["method_id"] == "mixed_longitudinal"
    assert TL.uncovered_routes(LIB) == []


_THRESH = re.compile(r"(icc|vpc|intraclass|correlation)[^.]{0,25}(>=|>|≥|above|at least|exceeds?)\s*0?\.\d", re.I)


PINNED = {   # facts the binding contract / production code pin (CONTRACTS.md section 5; analysis/long_struct.py)
    "method.L06": ["l06.wb.recentered_subset", "d04.center.stale_sample", "l06.l2_not_constant", "l09.l2_varies_within",
                   "person-weighted", "observation-weighted", "between - within", "mundlak", "l06.wb.conditional",
                   "associations", "no causal claim", "no universal threshold", "eligible rows"],
    "method.L07": ["6 significant digits", "aud19-04", "(t - k)_+", "l07.knot_outside_range", "l07.extrapolation",
                   "l07.duplicate_time", "l07.time.undeclared", "never from the order of the rows", "b1 + 2 b2 (t - o)",
                   "both sides", "never recomputed at prediction", "l01.terms.hierarchy"],
    "method.L08": ["l08.resid.ar1_irregular", "l08.resid.unidentified_combo", "l08.resid.combo_unverified",
                   "l08.resid.us_sparse", "at least 5 subjects", "l08.resid.sparse_occasion", "l08.resid.duplicate_time",
                   "l08.df.unavailable", "sp_exp", "l08.nonlinear.reml_unverified", "l08.nonlinear.generic",
                   "lindstrom-bates", "minimum eigenvalue", "separately"],
}


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_lessons_state_pinned_conventions(lid):
    from statexplore.analysis import long_struct as LS
    from statexplore.extensions import ws_long, ws_mixed, ws_infra

    les = LIB.lessons[lid]
    text = json.dumps(les).lower()
    for phrase in PINNED[lid]:
        assert phrase.lower() in text, (lid, phrase)
    body = json.dumps({k: v for k, v in les.items() if k not in ("mistakes", "reporting")})
    assert not _THRESH.search(body), _THRESH.search(body).group(0)
    known = set(ws_long.REFUSALS) | set(ws_mixed.REFUSALS) | set(ws_infra.REFUSALS) | {"d03.time.row_order_inferred"}
    for rid in re.findall(r"(?<![\w.])([ld]\d\d\.[a-z0-9_.]+[a-z0-9])", text):
        assert rid in known, rid                                                # every cited id exists
    assert LS.MIN_PAIR == 5 and LS.MIN_PER_OCCASION == 5 and LS.MMRM_COV["car1"] == "sp_exp"
    for st in S.STYLES:
        assert "caus" not in les["reporting"]["examples"][st].lower()


def _vals(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


def test_T01_lesson_numeric_examples_match_independent_numpy():
    v = _vals("method.L06")
    # independent: population moments of x = mu + w and y = bw w + bb mu by covariance algebra (numerical, not the
    # closed slope formulas): sample a huge fixed grid? -> exact Gaussian moments via matrices
    bw, bb, sb, sw, m = 0.6, -0.8, 1.5, 1.0, 5
    A = np.array([[1.0, 1.0], [bb, bw]])                 # (x, y) = A (mu, w)
    S_ = A @ np.diag([sb ** 2, sw ** 2]) @ A.T
    assert close(v["pooled"], S_[0, 1] / S_[0, 0])
    Am = np.array([[1.0, 1.0], [bb, bw]])                # means: (xbar, ybar) = A (mu, wbar), Var wbar = sw^2 / m
    Sm = Am @ np.diag([sb ** 2, sw ** 2 / m]) @ Am.T
    assert close(v["between_means"], Sm[0, 1] / Sm[0, 0]) and close(v["reliability"], sb ** 2 / Sm[0, 0])
    assert close(v["contextual"], bb - bw) and close(v["within"], bw) and close(v["between"], bb)
    v = _vals("method.L07")
    t = np.linspace(0, 12, 120001)
    mu = 20 + 4 * t - 3 * np.maximum(t - 4, 0)
    assert close(v["mean_t12"], mu[-1]) and close(v["mean_t4"], mu[40000])
    assert abs(v["slope_after"] - np.polyfit(t[t > 5], mu[t > 5], 1)[0]) < 1e-9
    q = lambda s: 0.5 * (s - 5) - 0.05 * (s - 5) ** 2  # noqa: E731
    assert abs(v["deriv_t8"] - (q(8 + 1e-6) - q(8 - 1e-6)) / 2e-6) < 1e-7
    tt = np.linspace(0, 20, 200001)
    assert abs(v["t_peak"] - tt[np.argmax(q(tt))]) < 1e-4
    v = _vals("method.L08")
    S8 = 36 * 0.6 ** np.abs(np.subtract.outer(np.arange(5), np.arange(5)))
    assert close(v["cov_lag2"], S8[0, 2]) and close(v["corr_lag3"], S8[0, 3] / 36)
    assert close(v["corr_car1"], math.exp(2.5 * math.log(0.7)))
    C = np.full((5, 5), 0.3 * 36) + np.eye(5) * 0.7 * 36
    assert close(v["var_mean_cs"], np.ones(5) @ C @ np.ones(5) / 25)
    V = 4 + S8
    assert close(v["corr_ri_ar1"], V[0, 1] / V[0, 0])


# ------------------------------------------------------------------------------- T03 examples, data, exercises

def test_T03_exercise_answers_independent():
    e = LIB.exercises
    assert close(e["exr.L06.contextual"]["answer"], -0.25)
    S_ = np.array([[1, 1], [-1, 1.0]]) @ np.diag([0.25, 4]) @ np.array([[1, 1], [-1, 1.0]]).T
    assert close(e["exr.L06.pooled"]["answer"], round(S_[0, 1] / S_[0, 0], 3))
    Sm = np.array([[1, 1], [-1, 1.0]]) @ np.diag([0.25, 2]) @ np.array([[1, 1], [-1, 1.0]]).T
    assert close(e["exr.L06.sim16"]["answer"], round(Sm[0, 1] / Sm[0, 0], 3))
    r = sim.run("SIM16", {"beta_w": 1.0, "beta_b": -1.0, "sd_b": 0.5, "sd_w": 2.0, "obs": 2, "reps": 100}, seed=1)
    assert abs(r.reference["between_means"]["value"] - e["exr.L06.sim16"]["answer"]) < 6e-4
    assert close(e["exr.L07.slope_after"]["answer"], 1.0) and close(e["exr.L07.derivative"]["answer"], 0.8)
    assert close(e["exr.L08.ar1_cov"]["answer"], 25 * 0.125)
    assert close(e["exr.L08.car1"]["answer"], round(math.exp(1.5 * math.log(0.8)), 3))
    for lid in LESSONS:
        modes = {x["mode"] for x in e.values() if lid in x["lessons"]}
        assert modes == {"choice", "numeric"}, lid
        assert set(LIB.lessons[lid]["exercises"]) == {k for k, x in e.items() if lid in x["lessons"]}


@pytest.mark.parametrize("ds_id", ("ds.typing_wb", "ds.hip_mobility", "ds.bp_visits"))
def test_T03_long_datasets_byte_pinned_to_PF127(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (PF127 / "data" / f"{ds_id}.csv").read_bytes()
    assert D.DATASETS[ds_id].domain in ("nursing", "clinical", "general")


def test_T03_long_datasets_designs():
    t = D.DATASETS["ds.typing_wb"].frame()
    assert t.groupby("typist")["experience"].nunique().eq(1).all()           # level-2 variable constant
    assert t.groupby("typist").size().between(4, 12).all() and t.groupby("typist").size().nunique() > 3
    h = D.DATASETS["ds.hip_mobility"].frame()
    assert h.groupby("patient")["week"].min().eq(0).all() and not h.duplicated(["patient", "week"]).any()
    assert h.groupby("patient")["week"].apply(lambda s: tuple(s)).nunique() > 30       # irregular schedules
    b = D.DATASETS["ds.bp_visits"].frame()
    assert sorted(b["month"].unique()) == list(range(6)) and b.groupby("patient")["arm"].nunique().eq(1).all()


def test_T03_worked_examples_expected_equal_PF127_reference():
    ref = json.loads((PF127 / "examples_expected.json").read_text(encoding="utf-8"))
    ids = {"ex.W06": "ex.L06", "ex.W07": "ex.L07", "ex.W08": "ex.L08"}     # PF127 keys (fixture f28ee72)
    mine = {ids[k]: X.expected()[k] for k in ids}
    assert mine == ref and {k for k in X.EXAMPLES if k.startswith("ex.W")} == set(ids)
    for eid in ids:
        e = X.EXAMPLES[eid]
        assert e.lesson in LESSONS and X.checks(eid) and {c.name for c in X.checks(eid)} <= set(ref[ids[eid]])
        assert X.TOLERANCE[eid][0] == 1e-4
    assert X.EXAMPLES["ex.W07"].key == "mixed_longitudinal" and X.EXAMPLES["ex.W08"].surface == "registry"
    assert X.EXAMPLES["ex.W06"].surface == "mixed" and X.EXAMPLES["ex.W06"].options["structured"]["wb"]


@pytest.mark.r
@pytest.mark.parametrize("eid", ["ex.W06", "ex.W07", "ex.W08"])
def test_T03_worked_examples_run_through_production_route(eid, r_session, tmp_path):
    res = X.run_example(X.EXAMPLES[eid], r_session, tmp_path)
    assert res.status.value in ("ok", "warning"), res.messages
    assert res.kind == "mixed_longitudinal"
    exp = X.expected()[eid]
    for c in X.checks(eid):
        got = X.find_cell(res, c)
        assert isinstance(got, (int, float)) and math.isfinite(got), (c, got)
        assert got == pytest.approx(exp[c.name], rel=1e-4, abs=1e-10), (eid, c.name, got, exp[c.name])


# --------------------------------------------------------------------------------------------------- T02 SIM16

REF16 = json.loads((PF127 / "sim16_reference.json").read_text(encoding="utf-8"))


def _p(name):
    return dict(REF16[name]["params"], tau=0.8, sigma=1.0, persons=40, reps=100)


@pytest.mark.parametrize("name", sorted(REF16))
def test_T02_SIM16_population_values_match_PF127_closed_forms(name):
    p = _p(name)
    pop = SL.population(sim.validate("SIM16", p))
    w = REF16[name]
    for k in ("pooled", "between_means", "within", "reliability_means"):
        assert close(pop[k], w[k]), (name, k, pop[k], w[k])
    if w.get("contextual") is None:
        assert pop["contextual"] is None and pop["between"] is None
    else:
        assert close(pop["contextual"], w["contextual"])
    r = sim.run("SIM16", p, seed=3)
    assert close(r.reference["between_means"]["value"], w["between_means"])
    assert close(r.reference["pooled"]["value"], w["pooled"])


def test_T02_SIM16_one_sample_rebuilt_independently():
    p = {"beta_w": 0.4, "beta_b": -1.1, "sd_b": 1.2, "sd_w": 0.7, "tau": 0.5, "sigma": 0.9, "persons": 13, "obs": 4,
         "reps": 100}
    r = sim.run("SIM16", p, seed=777)
    g = np.random.Generator(np.random.PCG64(777))
    z, u, e, eps = g.standard_normal(13), g.standard_normal(13), g.standard_normal((13, 4)), g.standard_normal((13, 4))
    mu = 1.2 * z
    x = mu[:, None] + 0.7 * e
    y = 0.4 * (x - mu[:, None]) - 1.1 * mu[:, None] + 0.5 * u[:, None] + 0.9 * eps
    assert np.allclose(r.one_sample["x"], x, atol=1e-12) and np.allclose(r.one_sample["y"], y, atol=1e-12)
    xc, yc = x - x.mean(1, keepdims=True), y - y.mean(1, keepdims=True)
    assert close(r.one_sample["within_slope"], np.polyfit(xc.ravel(), yc.ravel(), 1)[0], 1e-9)
    assert close(r.one_sample["between_means_slope"], np.polyfit(x.mean(1), y.mean(1), 1)[0], 1e-9)
    assert close(r.one_sample["pooled_slope"], np.polyfit(x.ravel(), y.ravel(), 1)[0], 1e-9)


@pytest.mark.parametrize("p", [{}, {"beta_w": 0.5, "beta_b": 0.5}, {"sd_b": 0.0}, {"obs": 2, "sd_b": 0.5, "sd_w": 2.0},
                               {"tau": 0.0, "persons": 3}, {"obs": 50, "persons": 10}])
def test_T02_SIM16_monte_carlo_matches_closed_form(p):
    r = sim.run("SIM16", dict(p, reps=3000), seed=20261215)
    pop = SL.population(sim.validate("SIM16", dict(p, reps=3000)))
    for k, want in (("mean_within", pop["within"]), ("mean_between_means", pop["between_means"])):
        q = r.empirical[k]
        assert abs(q["estimate"] - want) <= 4.5 * q["mc_se"], (k, q, want)
    assert r.reps_completed == 3000


def test_T02_SIM16_boundaries_and_dynamic_explanations():
    r = sim.run("SIM16", {"reps": 100}, seed=1)                                   # default: sign reversal
    assert any(n.startswith("Sign reversal") and "between-person direction" in n for n in r.notes)
    assert "sign reversal" in r.payload["title"] and r.reference["contextual"]["value"] == pytest.approx(-1.4)
    assert any("not causal effects" in n for n in r.notes)
    r = sim.run("SIM16", {"sd_b": 0.0, "reps": 100}, seed=1)                      # no between variation
    assert r.reference["contextual"]["value"] is None and "not identified" in r.reference["between"]["kind"]
    assert any("not identified" in n for n in r.notes) and not any("Sign reversal" in n for n in r.notes)
    assert close(r.reference["between_means"]["value"], 0.6)
    r = sim.run("SIM16", {"beta_w": 0.3, "beta_b": 0.3, "reps": 100}, seed=1)     # no contextual effect
    assert any("contextual effect is 0" in n for n in r.notes) and close(r.reference["pooled"]["value"], 0.3)
    r = sim.run("SIM16", {"beta_w": 1.0, "beta_b": -1.0, "sd_b": 0.5, "sd_w": 2.0, "reps": 100}, seed=1)
    assert any("within-person direction" in n for n in r.notes)                   # pooled follows the within sign
    r = sim.run("SIM16", {"beta_w": 1.0, "beta_b": -0.25, "sd_b": 2.0, "sd_w": 1.0, "reps": 100}, seed=1)
    assert close(r.reference["pooled"]["value"], 0.0) and any("cancel" in n for n in r.notes)
    r = sim.run("SIM16", {"tau": 0.0, "reps": 100}, seed=1)
    assert not any("random intercept of y" in n for n in r.notes)
    r1 = sim.run("SIM16", {"obs": 2, "reps": 100}, seed=1)
    r2 = sim.run("SIM16", {"obs": 40, "reps": 100}, seed=1)
    assert abs(r2.reference["between_means"]["value"] + 0.8) < abs(r1.reference["between_means"]["value"] + 0.8)
    assert not re.search(r"-0(\.0+)?[,}]", json.dumps({k: v["value"] for k, v in r.reference.items()}))


@pytest.mark.parametrize("bad,needle", [({"sd_w": 0.0}, "> 0"), ({"sigma": 0.0}, "> 0"), ({"sd_b": -0.1}, ">= 0"),
                                        ({"persons": 2}, ">= 3"), ({"obs": 1}, ">= 2"), ({"beta_w": 6.0}, "<= 5"),
                                        ({"beta_b": float("nan")}, "finite"), ({"obs": 2.5}, "whole number"),
                                        ({"persons": 500, "obs": 50, "reps": 2000}, "teaching budget"),
                                        ({"rho": 0.5}, "unknown control")])
def test_T02_SIM16_invalid_controls_refused(bad, needle):
    with pytest.raises(sim.SimError) as ei:
        sim.validate("SIM16", bad)
    assert needle in str(ei.value)


def test_T02_SIM16_registered_seeded_resettable_and_cancellable():
    assert "SIM16" in S.SIM_IDS and "SIM16" in sim.CATALOG
    defaults = {c.key: c.default for c in sim.CATALOG["SIM16"].controls}
    assert sim.validate("SIM16", {}) == defaults
    a, b = sim.run("SIM16", {"reps": 300}, seed=5), sim.run("SIM16", {"reps": 300}, seed=5)
    assert a.empirical == b.empirical and a.one_sample == b.one_sample and a.record() == b.record()
    assert a.payload == b.payload
    assert sim.run("SIM16", {"reps": 300}, seed=6).empirical != a.empirical
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 1
    with pytest.raises(sim.SimCancelled):
        sim.run("SIM16", {"reps": 2000}, seed=1, cancel=cancel)
    assert "SIM16" in LIB.lessons["method.L06"]["simulations"]
    kinds = {L["kind"] for L in a.payload["layers"]}
    assert kinds == {"points", "lines"} and a.payload["alt_text"]
