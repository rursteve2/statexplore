"""v1.6.0 workstream B teaching (T01-T03, T02 SIM12): reliability lessons, worked examples, exercises and the
alpha / omega simulation.

Oracles are independent of the app and of the native-R reference scripts: numpy formulas (tests/v160_rel_oracle.py)
recompute every lesson number, exercise answer and worked-example expected value; SIM12's population values are
recomputed from an explicitly constructed covariance matrix, and its Monte Carlo mean of sample alpha is checked against
the Feldt (1965) closed-form expectation within 4.5 Monte Carlo standard errors (the V15-PF14 MC rule, fixed before any
run). The inherited library tests additionally run every r_check in native R.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

import v160_rel_oracle as O
from statexplore import teaching_library as TL
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import schema as S
from statexplore.teaching_library import sim_reliability as SR
from statexplore.teaching_library import simulate as sim
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
REL_LESSONS = ["method.R01", "method.R02", "method.R03", "method.R05", "method.R06", "method.R07", "method.R08"]
D1 = np.array([[4, 3, 5, 2, 4, 3, 5, 2, 4, 3], [4, 2, 5, 2, 3, 3, 4, 1, 5, 2], [3, 3, 4, 1, 4, 2, 5, 2, 4, 3],
               [5, 3, 4, 2, 3, 4, 4, 1, 3, 3]], float).T
CF = 1e-10


def close(a, b, tol=CF):
    return abs(a - b) <= tol * max(1.0, abs(b))


# ---------------------------------------------------------------------------------------------------- T01 coverage

def test_T01_reliability_lessons_cover_every_rel_route():
    rel = [r for r in all_routes() if r.startswith("registry:rel_")]
    assert rel
    for r in rel:
        owners = LIB.route_index.get(r, [])
        assert any(o in REL_LESSONS for o in owners), r
    for lid in REL_LESSONS:
        les = LIB.lessons[lid]
        for r in les["routes"]:
            if "?" in r:
                assert les["options"][r].strip(), (lid, r)
            if r.endswith(("=wald", "=pairwise", "=max_search", "=cfa_bifactor", "=unrotated", "=each_own",
                           "=observed_from_latent")):
                assert re.search(r"Refused \(r\d\d\.", les["options"][r]), (lid, r)   # refusal id in the explanation


_CUTOFF = re.compile(r"(alpha|omega|reliability|kr-?20)[^.]{0,20}(>=|>|≥|above|at least|of at least)\s*[.0]?\.?[5-9]\d?",
                     re.I)


@pytest.mark.parametrize("lid", REL_LESSONS)
def test_T01_no_universal_cutoff_and_reliability_is_not_validity(lid):
    les = LIB.lessons[lid]
    body = json.dumps({k: v for k, v in les.items() if k not in ("mistakes", "reporting")})
    assert not _CUTOFF.search(body), _CUTOFF.search(body).group(0)
    text = json.dumps(les["levels"]).lower()
    assert "no universal cutoff" in text
    assert "not validity" in text or "validity" in text and "not" in text
    assert "unidimensional" in text or lid in ("method.R05", "method.R08")     # R05 / R08 state it via NO_CUTOFF too
    for st in S.STYLES:                                                      # reporting examples carry no cutoff
        assert not _CUTOFF.search(les["reporting"]["examples"][st])


PINNED = {   # facts the binding contract pins (CONTRACTS.md section 2) that the lesson must state
    "method.R01": ["same respondents", "changed sample", "r04.if_deleted.changed_sample", "never set to 0",
                   "(n - 1)(k - 1)", "sha-256"],
    "method.R02": ["observed", "model-implied", "heywood", "10 deterministic starts", "never clipped"],
    "method.R03": ["exploratory", "own-160-07", "r03.omega_h.cfa_bifactor", "2 group factors", "flip = false"],
    "method.R05": ["equal-length", "r05.split.search_max", "flanagan-rulon", "recorded seed"],
    "method.R06": ["latent", "green-yang", "observed sum", "correct = 0", "no smoothing", "r06.latent_as_observed",
                   "wlsmv"],
    "method.R07": ["equal item difficulty", "n - 1", "population variance", "r07.kr.non_binary", "not a relabelled alpha"],
    "method.R08": ["l'ecuyer-cmrg", "sha-256", "5 %", "never redrawn", "jackknife", "r08.compare.different_samples"],
}


@pytest.mark.parametrize("lid", REL_LESSONS)
def test_T01_lessons_state_the_pinned_conventions(lid):
    text = json.dumps(LIB.lessons[lid]).lower()
    for phrase in PINNED[lid]:
        assert phrase in text, (lid, phrase)


# ------------------------------------------------------------------------------- T03 numbers (independent numpy)

def _vals(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


def test_T03_rel_numeric_examples_match_independent_numpy():
    v = _vals("method.R01")
    assert close(v["raw_alpha"], O.alpha(D1)) and close(v["std_alpha"], O.alpha_std(D1))
    assert close(v["item_rest_1"], O.item_rest(D1)[0]) and close(v["alpha_drop_1"], O.alpha_if_deleted(D1)[0])
    assert close(v["sum_item_var"], D1.var(0, ddof=1).sum()) and close(v["total_var"], D1.sum(1).var(ddof=1))
    v = _vals("method.R05")
    oe, fl = O.split_half(D1, [0, 2]), O.split_half(D1, [0, 1])
    assert close(v["sb"], oe["spearman_brown"]) and close(v["fr"], oe["flanagan_rulon"]) and close(v["half_r"], oe["r"])
    assert close(v["sb_fl"], fl["spearman_brown"]) and close(v["fr_fl"], fl["flanagan_rulon"])
    v = _vals("method.R08")
    lo, hi = O.feldt(O.alpha(D1), 10, 4, 0.95)
    assert close(v["feldt_low"], lo, 1e-9) and close(v["feldt_high"], hi, 1e-9)
    assert close(v["diff"], O.alpha(D1) - O.alpha(D1[:, :3]))
    K = np.array([[1, 1, 1, 0, 1, 1, 0, 1, 1, 0], [1, 0, 1, 0, 1, 1, 0, 1, 0, 0], [1, 1, 1, 1, 1, 0, 0, 1, 1, 1],
                  [0, 0, 1, 0, 1, 1, 0, 1, 0, 0], [1, 0, 1, 0, 0, 1, 0, 1, 1, 0]], float).T
    v = _vals("method.R07")
    assert close(v["kr20"], O.kr20(K)) and close(v["kr21"], O.kr21(K)) and close(v["alpha"], O.alpha(K))
    assert v["kr21"] < v["kr20"]                                    # unequal difficulty: KR-21 is lower
    R = np.array([[1, .58, .46, .42], [.58, 1, .43, .33], [.46, .43, 1, .31], [.42, .33, .31, 1]])
    lam = np.array([.8, .7, .6, .5])
    v = _vals("method.R02")
    o, m = O.omega_from(lam, 1 - lam ** 2, R)
    assert close(v["omega_obs"], o) and close(v["omega_model"], m)
    assert close(v["omega_w_obs"], O.omega_from(lam, 1 - lam ** 2, R, np.array([1, 1, 2, 2.]))[0])
    g = np.array([.6, .55, .5, .6, .5, .45, .55, .5, .4])
    Sg = np.zeros((9, 3)); Sg[0:3, 0] = [.5, .45, .4]; Sg[3:6, 1] = [.4, .5, .45]; Sg[6:9, 2] = [.45, .4, .5]
    Rh = np.outer(g, g) + Sg @ Sg.T
    np.fill_diagonal(Rh, 1)
    hs = O.hier_stats(g, Sg, Rh, 1 - g ** 2 - (Sg ** 2).sum(1))
    v = _vals("method.R03")
    assert close(v["omega_h"], hs["omega_h"]) and close(v["omega_t"], hs["omega_t"]) and close(v["ecv"], hs["ecv"])
    assert close(v["omega_hs_1"], hs["omega_hs"][0])
    v = _vals("method.R06")
    gy = O.green_yang([np.array([0.0]), np.array([0.5])], [np.ones(1)] * 2, np.array([.8, .7]),
                      np.array([[1, .56], [.56, 1]]))
    assert close(v["gy"], gy[0], 1e-9) and close(v["gy_total"], gy[2], 1e-9)
    assert v["gy"] < v["omega_latent"]                              # observed-score reliability below the latent one


def test_T03_rel_exercise_answers_independent():
    e = LIB.exercises
    assert close(e["exr.R01.numeric"]["answer"], round(O.alpha(D1), 3))
    assert close(e["exr.R02.numeric"]["answer"], round(2.6 ** 2 / 9.06, 3))
    assert close(e["exr.R05.numeric"]["answer"], round(2 * .6 / 1.6, 3))
    assert close(e["exr.R07.numeric"]["answer"], round(10 / 9 * (1 - 6 * 4 / 40), 3))
    for lid in REL_LESSONS:
        assert any(x["mode"] == "choice" for x in e.values() if lid in x["lessons"]), lid


def _frame(ds_id):
    return D.DATASETS[ds_id].frame()


def test_T03_rel_worked_examples_expected_equal_numpy_oracle():
    exp = X.expected()
    wb = _frame("ds.wellbeing6")[[f"wb{i}" for i in range(1, 7)]].to_numpy(float)
    e = exp["ex.R01"]
    assert close(e["alpha"], O.alpha(wb)) and close(e["std_alpha"], O.alpha_std(wb))
    assert close(e["item_rest_1"], O.item_rest(wb)[0]) and close(e["alpha_drop_1"], O.alpha_if_deleted(wb)[0])
    lo, hi = O.feldt(O.alpha(wb), len(wb), 6, 0.95)
    assert close(e["feldt_low"], lo, 1e-9) and close(e["feldt_high"], hi, 1e-9)
    sh = O.split_half(wb, [0, 2, 4])
    assert close(exp["ex.R05"]["sb"], sh["spearman_brown"]) and close(exp["ex.R05"]["fr"], sh["flanagan_rulon"])
    e = exp["ex.R08"]
    assert close(e["diff"], O.alpha(wb) - O.alpha(wb[:, :5]))
    qz = _frame("ds.quiz8").iloc[:, 1:].to_numpy(float)
    assert close(exp["ex.R07"]["kr20"], O.kr20(qz)) and close(exp["ex.R07"]["kr21"], O.kr21(qz))
    S_ = np.cov(wb, rowvar=False)
    s = np.sqrt(np.diag(S_))
    f = O.ml_fit(np.corrcoef(wb, rowvar=False))
    o, m = O.omega_from(f["lambda"] * s, f["psi"] * s ** 2, S_)
    assert abs(exp["ex.R02"]["omega_obs"] - o) <= 1e-4 and abs(exp["ex.R02"]["omega_model"] - m) <= 1e-4   # PAR
    po = _frame("ds.pain_ordinal5").iloc[:, 1:].to_numpy(float) + 1
    k = po.shape[1]
    rho = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            rho[i, j] = rho[j, i] = O.polychoric_pair(po[:, i], po[:, j], 4, 4)
    assert abs(exp["ex.R06"]["ordinal_alpha"] - k / (k - 1) * (1 - k / rho.sum())) <= 1e-4       # PAR (polychoric)
    lam = O.uls_one_factor(rho)
    tau = [O.thresholds(po[:, j], 4) for j in range(k)]
    gy = O.green_yang(tau, [np.ones(3)] * k, lam, rho)[0]
    assert abs(exp["ex.R06"]["green_yang"] - gy) <= 1e-4


PF127 = Path(__file__).parent / "fixtures" / "v160" / "PF127_rel_teaching"
REL_DS = ("ds.wellbeing6", "ds.symptoms12", "ds.quiz8", "ds.pain_ordinal5")


@pytest.mark.parametrize("ds_id", REL_DS)
def test_T03_rel_datasets_byte_pinned_to_PF127(ds_id):
    assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (PF127 / "data" / f"{ds_id}.csv").read_bytes()


def test_T03_rel_shipped_expected_equals_PF127_native_R_reference():
    ref = json.loads((PF127 / "examples_expected.json").read_text(encoding="utf-8"))
    rel = {k: v for k, v in X.expected().items() if k.startswith("ex.R")}
    assert rel == ref and set(ref) == {k for k in X.EXAMPLES if k.startswith("ex.R")}


def test_T03_rel_examples_registered_with_checks_and_sandbox_datasets():
    for eid, key in (("ex.R01", "rel_alpha"), ("ex.R02", "rel_omega"), ("ex.R03", "rel_omega_h"),
                     ("ex.R05", "rel_split_half"), ("ex.R06", "rel_ordinal"), ("ex.R07", "rel_kr"),
                     ("ex.R08", "rel_compare")):
        e = X.EXAMPLES[eid]
        assert e.key == key and e.surface == "registry" and X.checks(eid)
        assert {c.name for c in X.checks(eid)} <= set(X.expected()[eid])
        assert D.DATASETS[e.dataset].domain in ("nursing", "clinical", "general")
    po = _frame("ds.pain_ordinal5").iloc[:, 1:].to_numpy()
    for i in range(5):                          # the ordinal example must not trip the sparse-cell refusal
        for j in range(i + 1, 5):
            t = np.zeros((4, 4))
            np.add.at(t, (po[:, i], po[:, j]), 1)
            assert (t > 0).all()


# --------------------------------------------------------------------------------------------------- T02 SIM12

def _sigma_independent(k, loading, spread, groups, phi, reversed_):
    """Independent construction of the population covariance (explicit loops)."""
    lam = [loading + (spread * (-1 + 2 * j / (k - 1)) if k > 1 else 0.0) for j in range(k)]
    lam = [-x if j < reversed_ else x for j, x in enumerate(lam)]
    grp = [j * groups // k for j in range(k)]
    S = np.eye(k)
    T = np.zeros((k, k))
    for i in range(k):
        for j in range(k):
            c = 1.0 if grp[i] == grp[j] else phi
            T[i, j] = lam[i] * lam[j] * c
            if i != j:
                S[i, j] = T[i, j]
    return S, T, np.array(lam)


SETTINGS = [dict(k=6, loading=0.6, spread=0.0, groups=1, phi=0.5, reversed=0),
            dict(k=8, loading=0.7, spread=0.2, groups=1, phi=0.5, reversed=0),
            dict(k=8, loading=0.6, spread=0.0, groups=2, phi=0.4, reversed=0),
            dict(k=12, loading=0.65, spread=0.1, groups=3, phi=0.3, reversed=0),
            dict(k=9, loading=0.5, spread=0.0, groups=1, phi=0.5, reversed=2),
            dict(k=3, loading=0.0, spread=0.0, groups=1, phi=0.5, reversed=0),
            dict(k=40, loading=0.95, spread=0.0, groups=1, phi=1.0, reversed=0)]


@pytest.mark.parametrize("p", SETTINGS)
def test_T02_SIM12_population_values_closed_form(p):
    S, T, lam = _sigma_independent(p["k"], p["loading"], p["spread"], p["groups"], p["phi"], p["reversed"])
    pop = SR.population(dict(p, n=100, reps=100))
    k = p["k"]
    assert close(pop["alpha"], k / (k - 1) * (1 - k / S.sum()))
    assert close(pop["reliability_sum"], T.sum() / S.sum())
    if p["groups"] == 2:
        assert pop["omega_h"] is None
    elif p["groups"] == 1:
        assert close(pop["omega_h"], pop["reliability_sum"])
    else:
        assert close(pop["omega_h"], (lam.sum() * math.sqrt(p["phi"])) ** 2 / S.sum())
    if p["groups"] == 1 and p["spread"] == 0 and p["reversed"] == 0 and p["loading"] > 0:
        r = p["loading"] ** 2                     # tau-equivalent: alpha = k r / (1 + (k - 1) r) = reliability
        assert close(pop["alpha"], k * r / (1 + (k - 1) * r)) and close(pop["alpha"], pop["reliability_sum"])
    if p["groups"] > 1 or p["spread"] > 0:
        assert pop["alpha"] < pop["reliability_sum"]          # alpha is a lower bound here


@pytest.mark.parametrize("k,loading,n", [(6, 0.6, 100), (3, 0.0, 20), (10, 0.4, 30), (4, 0.8, 8)])
def test_T02_SIM12_mean_sample_alpha_matches_feldt_expectation(k, loading, n):
    r = sim.run("SIM12", {"k": k, "loading": loading, "n": n, "reps": 4000}, seed=20261214)
    ref = r.reference["expected_sample_alpha"]["value"]
    a = k * loading ** 2 / (1 + (k - 1) * loading ** 2)
    assert close(ref, 1 - (1 - a) * (n - 1) / (n - 3))                 # independent closed form
    q = r.empirical["mean_sample_alpha"]
    assert abs(q["estimate"] - ref) <= 4.5 * q["mc_se"], (q, ref)


def test_T02_SIM12_boundaries_and_dynamic_explanations():
    r = sim.run("SIM12", {"k": 2, "reversed": 1, "reps": 200}, seed=1)
    assert r.reference["population_alpha"]["value"] < 0 and any("negatively keyed" in t for t in r.notes)
    assert not any("lower bound" in t for t in r.notes)                # no misleading lower-bound claim here
    r = sim.run("SIM12", {"k": 8, "groups": 2, "reps": 200}, seed=1)
    assert r.reference["omega_hierarchical"]["value"] is None
    assert any("r03.omega_h.two_group_factors" in t for t in r.notes)
    assert any("does not show that the items are unidimensional" in t for t in r.notes)
    r = sim.run("SIM12", {"loading": 0.0, "k": 3, "n": 20, "reps": 200}, seed=1)
    assert r.reference["population_alpha"]["value"] == 0 and any("no common variance" in t for t in r.notes)
    r = sim.run("SIM12", {"reps": 200}, seed=1)
    assert any("tau-equivalent and unidimensional" in t for t in r.notes)
    assert "omega_one_factor" in r.one_sample and r.labels["omega_one_factor"].startswith("sample omega")
    texts = [json.dumps(sim.run("SIM12", {"k": k, "reps": 100}, seed=2).payload["title"]) for k in (4, 9)]
    assert "k = 4" in texts[0] and "k = 9" in texts[1]


@pytest.mark.parametrize("bad,needle", [({"loading": 0.9, "spread": 0.2}, "above 0.95"),
                                        ({"groups": 5, "k": 4}, "cannot exceed"),
                                        ({"reversed": 7, "k": 6}, "cannot exceed"),
                                        ({"k": 1}, ">= 2"), ({"loading": 0.96}, "<= 0.95"),
                                        ({"k": 40, "n": 5000, "reps": 2000}, "teaching budget")])
def test_T02_SIM12_invalid_controls_refused(bad, needle):
    with pytest.raises(sim.SimError) as ei:
        sim.validate("SIM12", bad)
    assert needle in str(ei.value)


def test_T02_SIM12_registered_seeded_and_cancellable():
    assert "SIM12" in S.SIM_IDS and "SIM12" in sim.CATALOG
    a, b = sim.run("SIM12", {"reps": 300}, seed=5), sim.run("SIM12", {"reps": 300}, seed=5)
    assert a.empirical == b.empirical and a.one_sample == b.one_sample and a.record() == b.record()
    assert sim.run("SIM12", {"reps": 300}, seed=6).empirical != a.empirical
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 1
    with pytest.raises(sim.SimCancelled):
        sim.run("SIM12", {"reps": 2000}, seed=1, cancel=cancel)
    for lid in REL_LESSONS[:3]:
        assert "SIM12" in LIB.lessons[lid]["simulations"]
