"""v1.6.0 workstream H teaching (T01-T03, T02 SIM17): lessons method.P01 / P03 / P04 / P05 / P06 for the simpower:
routes, the refitted-power simulation SIM17, worked examples ex.SP01 / ex.SP04, exercises groupSP and glossary terms.

Oracles are independent of the app: scipy / numpy / statsmodels formulas written here (lesson numbers, exercise answers,
SIM17 data rebuilt from the documented draw order, Wilson / Clopper-Pearson intervals), the PF127_power_teaching
fixture's native R (sim17_reference.R: power.t.test, pnorm, pf closed forms and lmerTest fits of R-generated datasets;
examples_reference.R: closed-form ANOVA / alpha). The app's own planning functions are compared with the lessons too
(the lesson must state what the app computes). Monte Carlo checks: 4.5 Monte Carlo SE (V15-PF14 rule, as SIM14),
fixed before any run. Predeclared tiers (CONTRACTS.md 0.1): closed forms CF 1e-10 / SF 1e-7; lmer vs cluster-level
test PAR (|log10 p| 1e-3, df relative 1e-3); worked example ex.SP01 PAR 1e-4 (iterative REML vs exact ANOVA solution).
"""
from __future__ import annotations

import csv
import json
import math
import re
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from statexplore import teaching_library as TL
from statexplore.design import planning as PL
from statexplore.design import simulate as DS
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import schema as S
from statexplore.teaching_library import sim_power as SP
from statexplore.teaching_library import simulate as sim
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
LESSONS = ["method.P01", "method.P03", "method.P04", "method.P05", "method.P06"]
PF127 = Path(__file__).parent / "fixtures" / "v160" / "PF127_power_teaching"
CF, SF = 1e-10, 1e-7


def close(a, b, tol=CF):
    return abs(a - b) <= tol * max(1.0, abs(b))


def rel(a, b, tol=SF):
    return abs(a - b) <= tol * abs(b)


def vals(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


# ---------------------------------------------------------------------------------------------------- T01 lessons

def test_T01_power_routes_all_mapped_to_lessons():
    from statexplore.extensions import ws_power

    mine = [r for r in all_routes() if r.startswith("simpower:")]
    assert mine == list(SP.ROUTES) == ws_power.TEACHING_ROUTES() and len(mine) == 20
    for r in mine:
        assert any(o in LESSONS for o in LIB.route_index.get(r, [])), r
    assert TL.uncovered_routes(LIB, tuple(mine)) == []
    for lid in LESSONS:
        les = LIB.lessons[lid]
        assert les["status"] == "supported" and set(les["levels"]) == set(S.LEVELS)
        assert les["browse"]["family"] == "Study planning (power)" and les["exercises"]
        assert S.validate_lesson(les, routes=set(all_routes()), refs=set(LIB.references), lessons=set(LIB.lessons),
                                 examples=set(X.example_ids()), exercises=set(LIB.exercises)) == []
    for r in [r for r in all_routes() if r.startswith("power:")]:          # inherited P01-P12 lessons untouched
        assert all(o.startswith("power.") for o in LIB.route_index[r]), r


PINNED = {
    "method.P01": ["p01.true_variance_in_analysis", "p01.design_effect_substitution", "p02.rare_outcome",
                   "own-160-09", "estimated in every replicate", "known-covariance", "type i error",
                   "satterthwaite", "kenward-roger", "boundary 0", "non-rejection", "p06.excess_failures"],
    "method.P03": ["p03.capacity_exceeded", "exact decimal", "v151-c-08", "mar", "mcar", "first visit is always observed",
                   "analysable", "recruited", "capacity"],
    "method.P04": ["p04.icc_type_incompatible", "bonett", "walter, eliasziw & donner", "feldt", "carkeet",
                   "icc(c,1)", "icc(a,1)", "undefined kappa", "no universal icc or kappa threshold"],
    "method.P05": ["p05.universal_ratio", "tucker congruence", "0.95", "heywood", "parallel analysis",
                   "p06.excess_failures"],
    "method.P06": ["p06.stop_on_power", "p06.excess_failures", "batches of 200", "at least 400", "at most 5000",
                   "0.02", "descriptive under adaptive stopping", "clopper-pearson", "wilson", "common random numbers",
                   "lower 95 % bound", "monotonicity is not assumed", "l'ecuyer-cmrg", "partial"],
}


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_lessons_state_pinned_conventions(lid):
    """Pinned facts of WS_POWER_NOTES / CONTRACTS section 7 are stated, agree with the production constants, and every
    cited refusal id exists in the registration module."""
    from statexplore.extensions import ws_power

    text = json.dumps(LIB.lessons[lid]).lower()
    for phrase in PINNED[lid]:
        assert phrase in text, (lid, phrase)
    s = DS.MCSettings()
    assert (s.batch, s.min_reps, s.max_reps, s.half_width, s.conf) == (200, 400, 5000, 0.02, 0.95)
    assert DS.FAIL_LIMIT == 0.10 and DS.RARE_MIN_EVENTS == 1.0 and "descriptive under adaptive stopping" in DS.ADAPTIVE_LABEL
    for rid in re.findall(r"(?<![\w.])(p0\d\.[a-z0-9_.]+[a-z0-9])", text):
        assert rid in ws_power.REFUSALS or rid == "p01.control.known_cov", rid      # (the roster route id)


def _sim17_p(**kw):
    return dict({"clusters": 8, "visits": 4, "icc": 0.05, "effect": 0.5, "alpha": 0.05, "reps": 100}, **kw)


def _t_power(J, T, icc, d, a):
    df = 2 * J - 2
    nc = abs(d) / math.sqrt(2 * (icc + (1 - icc) / T) / J)
    q = stats.t.ppf(1 - a / 2, df)
    return stats.nct.sf(q, df, nc) + stats.nct.cdf(-q, df, nc), nc


def test_T01_lesson_numbers_match_independent_formulas_and_app():
    # P01: noncentral t, normal, F (scipy, written here) and the app's SIM17 / known-covariance functions
    v = vals("method.P01")
    pt_, nc = _t_power(8, 4, 0.05, 0.5, 0.05)
    z = stats.norm.ppf(0.975)
    assert rel(v["power_t"], pt_) and close(v["power_t"], SP.power_t(_sim17_p()), 1e-9)
    assert close(v["power_z"], stats.norm.sf(z - nc) + stats.norm.cdf(-z - nc)) and close(v["power_z"], SP.power_z_known(_sim17_p()))
    assert close(v["design_effect"], 1.15) and v["df_cluster"] == 14
    assert rel(v["p_boundary"], stats.f.cdf(1 / (1 + 4 * 0.05 / 0.95), 14, 48)) and rel(v["p_boundary"], SP.p_boundary(_sim17_p()))
    G = np.array([[0.5, 0.05], [0.05, 0.1]])
    t = np.arange(5.0)
    Zm = np.column_stack([np.ones(5), t])
    Vi = np.linalg.inv(Zm @ G @ Zm.T + np.eye(5))
    M = sum(20 * np.column_stack([np.ones(5), np.full(5, g), t, g * t]).T @ Vi
            @ np.column_stack([np.ones(5), np.full(5, g), t, g * t]) for g in (0, 1))
    se = math.sqrt(np.linalg.inv(M)[3, 3])
    kc = DS.known_cov_power(40, [0, 1, 2, 3, 4], G.tolist(), 1.0, 0.25, "trt:time")
    assert close(v["kc_se"], se) and close(v["kc_se"], kc["se"])
    assert close(v["kc_power"], stats.norm.sf(z - 0.25 / se) + stats.norm.cdf(-z - 0.25 / se)) and close(v["kc_power"], kc["power"])
    assert v["power_z"] > v["power_t"]                                     # known variances overstate power
    # P03: exact rational arithmetic (Fraction) and the app's recruitment plan
    v = vals("method.P03")
    rp = PL.recruitment_plan([42, 64], 0.3, 12)["arms"]
    assert v["recruited"] == math.ceil(Fraction(42) / (1 - Fraction(3, 10))) == rp[0]["recruited"] == 60
    assert v["naive_float"] == math.ceil(42 / (1 - 0.3)) == 61
    assert (v["clusters"], v["capacity"]) == (rp[0]["clusters"], rp[0]["planned_capacity"]) == (5, 60)
    assert (v["recruited_2"], v["clusters_2"], v["capacity_2"]) == (rp[1]["recruited"], rp[1]["clusters"],
                                                                   rp[1]["planned_capacity"]) == (92, 8, 96)
    assert close(v["expected_rows"], 1 + 0.95 * sum(0.9 ** (t - 1) for t in (2, 3, 4)))
    # P04: the app's planning functions (each also checked natively in test_v160_power_educode / PF120)
    v = vals("method.P04")
    w = PL.icc_n_for_width(0.6, 3, 0.25)
    assert (v["icc_n"], v["icc_bonett_n"]) == (w["n"], w["bonett"]["n"]) and rel(v["icc_width"], w["expected_width"])
    pw = PL.icc_n_for_power(0.4, 0.7, 2, 0.8, 0.05)
    assert v["icc_power_n"] == pw["n"] and rel(v["icc_power"], pw["power"])
    al = PL.alpha_n_for_width(0.8, 10, 0.1)
    assert (v["alpha_n"], v["alpha_bonett_n"]) == (al["n"], al["bonett"]["n"]) and rel(v["alpha_width"], al["expected_width"])
    assert rel(v["loa_width"], PL.loa_expected_width(40, 1.5)["expected_width"])
    c = PL.kappa_cells(0.3, 0.6)
    assert close(v["kappa_p11"], c[0]) and close(v["kappa_p10"], c[1]) and close(v["kappa_p00"], c[3])
    assert close(c[0] + 2 * c[1] + c[3], 1.0)
    # P05: numpy and the app's factor design validation
    v = vals("method.P05")
    L = np.zeros((8, 2)); L[:4, 0] = L[4:, 1] = [0.7, 0.6, 0.5, 0.4]
    Phi = np.array([[1, 0.3], [0.3, 1]])
    info = PL.factor_validate(PL.FactorDesign(loadings=tuple(map(tuple, L)), phi=tuple(map(tuple, Phi)), n=200))
    h2 = np.diag(L @ Phi @ L.T)
    assert close(v["h2_first"], h2[0]) and close(v["h2_min"], h2.min()) and np.allclose(info["communalities"], h2)
    assert v["dof"] == ((8 - 2) ** 2 - (8 + 2)) / 2 == 13 and close(v["sigma_12"], info["Sigma"][0][4])
    est = np.array([0.68, 0.62, 0.45, 0.43, 0.05, -0.02, 0.08, 0.10])
    assert close(v["congruence"], est @ L[:, 0] / math.sqrt((est @ est) * (L[:, 0] @ L[:, 0])))
    # P06: statsmodels (independent) and the app's interval / stopping functions
    from statsmodels.stats.proportion import proportion_confint

    v = vals("method.P06")
    lo, hi = proportion_confint(330, 400, method="wilson")
    iv = DS.interval(330, 400)
    assert close(v["lo"], lo) and close(v["hi"], hi) and close(v["lo"], iv["low"]) and close(v["hi"], iv["high"])
    assert close(v["half_width"], (hi - lo) / 2) and close(v["mcse"], math.sqrt(0.825 * 0.175 / 400))
    cp = proportion_confint(0, 400, method="beta")[1]
    assert close(v["cp_upper_zero"], cp, 1e-9) and close(v["cp_upper_zero"], DS.interval(0, 400)["high"], 1e-9)
    n = next(n for n in range(200, 10001, 200) if DS.wilson_half_width(n // 2, n) <= 0.02)
    assert v["n_at_half"] == n == 2400 and not DS.adaptive_stop(1100, 2200, DS.MCSettings(max_reps=10000))
    assert DS.adaptive_stop(1200, 2400, DS.MCSettings(max_reps=10000))
    rows = [{"status": "valid", "reject": "1"}] * 700 + [{"status": "valid", "reject": "0"}] * 180 + \
        [{"status": "failed:error", "reject": "0"}] * 120
    sm = DS.summarize([dict(r, n_obs="1", n_units_obs="1") for r in rows], DS.MCSettings(mode="fixed"), DS.Analysis())
    assert close(v["unconditional"], sm["power_unconditional"]) and close(v["conditional"], sm["power_conditional"])
    assert close(v["failure_rate"], sm["failure_rate"]) and sm["failure_rate"] > DS.FAIL_LIMIT


_THRESH = re.compile(r"(icc|vpc|kappa|alpha)[^.]{0,25}(>=|>|≥|above|at least|exceeds?)\s*0?\.\d", re.I)
_RATIO = re.compile(r"\d+\s*(respondents|participants|subjects|cases|people)\s*(per|for each)\s*item", re.I)


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_no_rule_of_thumb_universal_threshold_or_causal_claim(lid):
    les = LIB.lessons[lid]
    body = json.dumps({k: v for k, v in les.items() if k not in ("mistakes", "reporting")})
    m = _THRESH.search(body)
    assert not m or "0.95" in m.group(0) or "power" in body[max(0, m.start() - 40):m.start()].lower(), m.group(0)
    assert not _RATIO.search(json.dumps(les)), _RATIO.search(json.dumps(les))
    assert "rule of thumb" not in json.dumps(les).lower()
    assert "no causal claim" in json.dumps(les["levels"]).lower()
    for st in S.STYLES:
        assert "caus" not in les["reporting"]["examples"][st].lower()


# ------------------------------------------------------------------------------------------------- T02 SIM17

REF17 = json.loads((PF127 / "sim17_reference.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(REF17))
def test_T02_SIM17_closed_forms_match_PF127_native_R(name):
    p = dict(REF17[name]["params"], reps=100)
    want = REF17[name]
    assert rel(SP.power_t(p), want["power_t"]) if p["effect"] else close(SP.power_t(p), p["alpha"], 1e-12)
    assert close(SP.power_z_known(p), want["power_z"]) and rel(SP.p_boundary(p), want["p_boundary"])
    assert close(SP.design_effect(p), want["design_effect"])
    r = sim.run("SIM17", p, seed=3)
    assert r.reference["power_t"]["value"] == SP.power_t(p) and r.reference["p_boundary"]["value"] == SP.p_boundary(p)


def test_T02_SIM17_one_sample_data_rebuilt_independently():
    p = _sim17_p(clusters=5, visits=3, icc=0.2, effect=-0.4, reps=100)
    r = sim.run("SIM17", p, seed=424242)
    g = np.random.Generator(np.random.PCG64(424242))
    zu, e = g.standard_normal(10), g.standard_normal((10, 3))
    trt = np.r_[np.zeros(5), np.ones(5)]
    y = -0.4 * trt[:, None] + math.sqrt(0.2) * zu[:, None] + math.sqrt(0.8) * e
    assert np.allclose(r.one_sample["y"], y, rtol=0, atol=1e-12)
    cm = y.mean(axis=1)
    tt = stats.ttest_ind(cm[5:], cm[:5], equal_var=True)
    assert close(r.one_sample["t"], tt.statistic) and close(r.one_sample["p"], tt.pvalue, 1e-9)
    assert close(r.one_sample["estimate"], cm[5:].mean() - cm[:5].mean()) and r.one_sample["df"] == 8
    msb = 3 * (np.var(cm[:5], ddof=1) * 4 + np.var(cm[5:], ddof=1) * 4) / 8
    msw = ((y - cm[:, None]) ** 2).sum() / (10 * 2)
    assert close(r.one_sample["msb"], msb) and close(r.one_sample["msw"], msw)
    assert r.one_sample["boundary"] == (msb <= msw) and close(r.one_sample["tau2_reml"], max(0.0, (msb - msw) / 3))


def test_T02_SIM17_lmer_equivalence_and_boundary_PF127():
    """The SIM17 analysis on R-generated datasets equals R's t.test on the cluster means (SF), equals lmerTest REML
    (Satterthwaite and Kenward-Roger) whenever the REML variance is interior (PAR), and its boundary flag equals
    lme4::isSingular; at the boundary the mixed model's test differs (Satterthwaite df N - 2)."""
    data: dict[int, list] = {}
    with (PF127 / "sim17_equivalence_data.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            data.setdefault(int(row["dataset"]), []).append(row)
    nat = {int(r["dataset"]): r for r in csv.DictReader((PF127 / "sim17_equivalence_native.csv").open(newline=""))}
    assert len(nat) == len(data) == 42
    n_int = n_bnd = n_diff = 0
    for k, rows in data.items():
        o = nat[k]
        J, T = int(o["clusters"]), int(o["visits"])
        Y = np.zeros((2 * J, T))
        for r in rows:
            Y[int(r["cluster"]) - 1, int(r["visit"]) - 1] = float(r["y"])
        assert [int(r["trt"]) for r in rows] == [int(c > J) for c in (int(r["cluster"]) for r in rows)]
        a = SP.analyse(Y, 0.05)
        assert close(a["estimate"], float(o["estimate_t"])) and close(a["t"], float(o["t_t"]))
        assert rel(a["p"], float(o["p_t"]), 1e-9) and close(a["msb"], float(o["msb"])) and close(a["msw"], float(o["msw"]))
        assert bool(a["boundary"]) == bool(int(o["singular"])), k
        if not a["boundary"]:
            n_int += 1
            for col_p, col_df in (("p_satt", "df_satt"), ("p_kr", "df_kr")):
                assert abs(math.log10(a["p"]) - math.log10(float(o[col_p]))) <= 1e-3, (k, col_p)
                assert abs(float(o[col_df]) - a["df"]) <= 1e-3 * a["df"], (k, col_df)
            assert close(float(o["estimate_lmer"]), float(a["estimate"]), 1e-6)
            assert abs(float(o["se_lmer"]) - a["se"]) <= 1e-3 * a["se"]
            assert abs(float(o["tau2_lmer"]) - a["tau2_reml"]) <= 1e-3 * max(1.0, a["tau2_reml"])
        else:
            n_bnd += 1
            assert float(o["tau2_lmer"]) < 1e-6
            assert abs(float(o["df_satt"]) - (2 * J * T - 2)) <= 1e-3 * (2 * J * T)
            n_diff += abs(math.log10(a["p"]) - math.log10(float(o["p_satt"]))) > 1e-3
    assert n_int >= 20 and n_bnd >= 10 and n_diff >= 5


@pytest.mark.parametrize("p", [{}, {"clusters": 3, "visits": 10, "icc": 0.1, "effect": 1.0},
                               {"clusters": 6, "visits": 5, "icc": 0.0, "effect": 0.4},
                               {"clusters": 10, "visits": 6, "icc": 0.2, "effect": 0.0},
                               {"clusters": 20, "visits": 2, "icc": 0.6, "effect": -0.8, "alpha": 0.01}])
def test_T02_SIM17_monte_carlo_matches_exact_power(p):
    q = _sim17_p(**p, reps=6000)
    r = sim.run("SIM17", q, seed=20261215)
    pw = r.empirical["power"]
    want = _t_power(q["clusters"], q["visits"], q["icc"], q["effect"], q["alpha"])[0] if q["effect"] else q["alpha"]
    assert abs(pw["estimate"] - want) <= 4.5 * math.sqrt(want * (1 - want) / pw["reps"]), (pw, want)
    b = r.empirical["boundary_share"]
    pb = stats.f.cdf(1 / (1 + q["visits"] * q["icc"] / (1 - q["icc"])), 2 * q["clusters"] - 2,
                     2 * q["clusters"] * (q["visits"] - 1))
    assert abs(b["estimate"] - pb) <= 4.5 * math.sqrt(pb * (1 - pb) / b["reps"]), (b, pb)
    if q["effect"] == 0:
        assert "Type I error" in r.labels["power"] and any("Type I error" in n for n in r.notes)


def test_T02_SIM17_interval_matches_pinned_mc_interval():
    from statsmodels.stats.proportion import proportion_confint

    r = sim.run("SIM17", _sim17_p(reps=500), seed=9)
    q = r.empirical["power"]
    lo, hi = proportion_confint(q["count"], q["reps"], method="wilson")
    assert q["method"] == "Wilson score" and close(q["lo"], lo) and close(q["hi"], hi)
    assert close(q["mc_se"], math.sqrt(q["estimate"] * (1 - q["estimate"]) / q["reps"]))
    r = sim.run("SIM17", _sim17_p(clusters=30, visits=10, icc=0.01, effect=3.0, reps=200), seed=9)   # all reject
    q = r.empirical["power"]
    assert q["count"] == q["reps"] == 200 and q["method"].startswith("Clopper-Pearson")
    assert close(q["lo"], proportion_confint(200, 200, method="beta")[0], 1e-9) and q["hi"] == 1.0 and q["mc_se"] == 0.0
    assert "Clopper-Pearson" in r.labels["power"]


def test_T02_SIM17_boundaries_and_dynamic_explanations():
    r = sim.run("SIM17", _sim17_p(), seed=1)
    assert "df 14" in r.labels["power"] and any("Design effect 1 + (T - 1) ICC = 1.150" in n for n in r.notes)
    assert any("overstates the power" in n for n in r.notes) and any("Satterthwaite df 62 instead of 14" in n
                                                                    for n in r.notes)
    assert any("Doubling the visits per cluster (T = 8)" in n for n in r.notes)
    r = sim.run("SIM17", _sim17_p(icc=0.0), seed=1)
    assert any(n.startswith("ICC 0:") for n in r.notes) and not any("Doubling" in n for n in r.notes)
    r = sim.run("SIM17", _sim17_p(effect=0.0), seed=1)
    assert r.labels["power"].startswith("simulated Type I error") and "Type I error" in r.labels["power_t"]
    r = sim.run("SIM17", _sim17_p(clusters=100, visits=2, icc=0.01, effect=0.3), seed=1)   # many clusters: z ~ t
    assert any("the two are close" in n for n in r.notes)
    assert r.payload["layers"][0]["kind"] == "hist" and len(r.payload["layers"]) == 3
    assert "df 198" in r.payload["xlab"] and r.payload["alt_text"].startswith("Rejected in")


@pytest.mark.parametrize("bad,needle", [({"clusters": 1}, ">= 2"), ({"visits": 1}, ">= 2"), ({"icc": 0.96}, "<= 0.95"),
                                        ({"icc": -0.1}, ">= 0"), ({"alpha": 0.5}, "<= 0.2"),
                                        ({"effect": float("nan")}, "finite"),
                                        ({"clusters": 100, "visits": 50, "reps": 2000}, "teaching budget")])
def test_T02_SIM17_invalid_controls_refused(bad, needle):
    with pytest.raises(sim.SimError) as ei:
        sim.validate("SIM17", bad)
    assert needle in str(ei.value)


def test_T02_SIM17_registered_seeded_resettable_and_cancellable():
    from statexplore.extensions import ws_power

    assert ws_power.SIM_IDS == ("SIM17",) and "SIM17" in S.SIM_IDS and "SIM17" in sim.CATALOG
    defaults = {c.key: c.default for c in sim.CATALOG["SIM17"].controls}
    assert sim.validate("SIM17", {}) == defaults                                       # reset = the defaults
    a, b = sim.run("SIM17", {"reps": 300}, seed=5), sim.run("SIM17", {"reps": 300}, seed=5)
    assert a.empirical == b.empirical and a.one_sample == b.one_sample and a.record() == b.record()
    assert a.payload == b.payload and a.notes == b.notes
    assert sim.run("SIM17", {"reps": 300}, seed=6).one_sample != a.one_sample
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 1
    with pytest.raises(sim.SimCancelled):
        sim.run("SIM17", {"reps": 2000}, seed=1, cancel=cancel)
    for lid in ("method.P01", "method.P06"):
        assert "SIM17" in LIB.lessons[lid]["simulations"]


# ------------------------------------------------------------------------------- T03 examples, data, exercises

def test_T03_exercise_answers_independent():
    e = LIB.exercises
    mine = {k: x for k, x in e.items() if k.startswith("exr.SP")}
    assert len(mine) == 16
    assert close(e["exr.SP01.design_effect"]["answer"], 1 + 5 * 0.08)
    pt_, nc = _t_power(5, 4, 0.1, 0.8, 0.05)
    assert close(e["exr.SP01.sim17"]["answer"], round(pt_, 3))
    assert close(SP.power_t(_sim17_p(clusters=5, visits=4, icc=0.1, effect=0.8)), pt_, 1e-9)
    pt4, nc4 = _t_power(4, 5, 0.1, 1.0, 0.05)
    z = stats.norm.ppf(0.975)
    pr = e["exr.SP01.known_variance"]["prompt"]
    assert f"{stats.norm.sf(z - nc4) + stats.norm.cdf(-z - nc4):.3f}" in pr and f"{pt4:.3f}" in pr
    assert e["exr.SP03.recruit"]["answer"] == math.ceil(Fraction(21) / Fraction(7, 10)) == PL.recruitment_plan(
        [21], 0.3, 10)["arms"][0]["recruited"] == 30 and math.ceil(21 / (1 - 0.3)) == 31
    assert e["exr.SP03.clusters"]["answer"] == PL.recruitment_plan([92], 0.0, 12)["arms"][0]["clusters"] == 8
    th0, th1 = 0.5 / 0.5, 0.8 / 0.2
    n = next(n for n in range(3, 1000) if stats.f.sf((1 + 3 * th0) / (1 + 3 * th1) * stats.f.ppf(0.95, n - 1, 2 * n),
                                                     n - 1, 2 * n) >= 0.8)
    assert e["exr.SP04.icc_power_n"]["answer"] == n == PL.icc_n_for_power(0.5, 0.8, 3, 0.8, 0.05)["n"]
    assert close(e["exr.SP04.loa_width"]["answer"], round(PL.loa_expected_width(60, 1.0)["expected_width"], 3))
    a, b = np.array([0.8, 0.7, 0.6, 0]), np.array([0.75, 0.72, 0.5, 0.2])
    assert close(e["exr.SP05.congruence"]["answer"], round(a @ b / math.sqrt((a @ a) * (b @ b)), 3))
    from statsmodels.stats.proportion import proportion_confint

    assert close(e["exr.SP06.wilson"]["answer"], round(proportion_confint(160, 200, method="wilson")[0], 3))
    assert close(e["exr.SP06.unconditional"]["answer"], 760 / 1000)
    pts = [{"n": 10, "power": 0.78, "low": 0.74, "final": True}, {"n": 12, "power": 0.84, "low": 0.81, "final": True},
           {"n": 14, "power": 0.82, "low": 0.79, "final": True}, {"n": 16, "power": 0.90, "low": 0.88, "final": True}]
    x = e["exr.SP06.search"]
    assert x["options"][x["correct"][0]] == str(DS.search(pts, 0.8)["n"]) == "12"
    for lid in LESSONS:
        modes = {y["mode"] for y in e.values() if lid in y["lessons"]}
        assert modes == {"choice", "numeric"}, lid


@pytest.mark.parametrize("ds_id", ("ds.pilot_wards", "ds.pilot_scale"))
def test_T03_power_datasets_byte_pinned_to_PF127(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (PF127 / "data" / f"{ds_id}.csv").read_bytes()
    df = D.DATASETS[ds_id].frame()
    assert 20 <= len(df) <= 500 and D.DATASETS[ds_id].domain in ("nursing", "general")
    if ds_id == "ds.pilot_wards":
        assert df.groupby("ward").size().eq(8).all() and df["ward"].nunique() == 12


def test_T03_worked_examples_expected_equal_PF127_reference():
    ref = json.loads((PF127 / "examples_expected.json").read_text(encoding="utf-8"))
    mine = {k: v for k, v in X.expected().items() if k.startswith("ex.SP")}
    assert mine == ref and set(ref) == {k for k in X.EXAMPLES if k.startswith("ex.SP")} == {"ex.SP01", "ex.SP04"}
    for eid in ref:
        e = X.EXAMPLES[eid]
        assert e.lesson in LESSONS and e.surface == "registry" and {c.name for c in X.checks(eid)} <= set(ref[eid])
        assert eid in LIB.lessons[e.lesson]["examples"]
    assert X.TOLERANCE["ex.SP01"][0] == 1e-4 and "ex.SP04" not in X.TOLERANCE      # SP04 closed form: default 1e-7
    # independent recomputation of the reference values from the pinned CSVs (numpy, here)
    w = D.DATASETS["ds.pilot_wards"].frame()
    cm = w.groupby("ward")["mobility"].mean()
    msb = 8 * cm.var(ddof=1)
    msw = ((w["mobility"] - w["ward"].map(cm)) ** 2).sum() / (12 * 7)
    assert close(ref["ex.SP01"]["var_ward"], (msb - msw) / 8) and close(ref["ex.SP01"]["sigma2"], msw)
    s = D.DATASETS["ds.pilot_scale"].frame()[[f"item{i}" for i in range(1, 7)]].to_numpy(float)
    assert close(ref["ex.SP04"]["alpha"], 6 / 5 * (1 - s.var(axis=0, ddof=1).sum() / s.sum(axis=1).var(ddof=1)))


@pytest.mark.r
@pytest.mark.parametrize("eid", ["ex.SP01", "ex.SP04"])
def test_T03_worked_examples_run_through_production_route(eid, r_session, tmp_path):
    from statexplore.core.schema import Status

    e = X.EXAMPLES[eid]
    res = X.run_example(e, r_session, tmp_path)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = X.expected()[eid]
    tol = X.TOLERANCE.get(eid, (1e-7, ""))[0]
    for c in X.checks(eid):
        got = X.find_cell(res, c)
        assert isinstance(got, (int, float)) and math.isfinite(got) and got == pytest.approx(exp[c.name], rel=tol), \
            (eid, c.name, got, exp[c.name])


def test_T03_glossary_terms_and_library_files_registered():
    terms = [g["term"] for g in LIB.glossary]
    new = ["Refitted power simulation", "Unconditional power (simulation)", "Monte Carlo standard error",
           "Precision stopping rule", "Common random numbers", "Known-covariance control", "Boundary replicate"]
    # v1.6.0 integration round 2: other workstreams' terms are appended after these at merge, so the block is looked
    # up by name: all 7 present once, contiguous and in this order (was: the last 7 entries of the file)
    assert len(set(terms)) == len(terms) and all(t in terms for t in new)
    i = terms.index(new[0])
    assert terms[i:i + 7] == new
    assert all(set(g["see"]) <= set(LESSONS) for g in LIB.glossary[i:i + 7])
    files = LIB.manifest["files"]
    for f in ["lessons/method.P01.json", "lessons/method.P03.json", "lessons/method.P04.json", "lessons/method.P05.json",
              "lessons/method.P06.json", "exercises/groupSP.json", "references/groupSP.json"]:
        assert f in files
    root = Path(TL.__file__).parent / "data"
    assert b"\r" not in (root / "glossary.json").read_bytes()                          # line endings kept (LF)
    raw = (root / "examples_expected.json").read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")                                       # CRLF kept
