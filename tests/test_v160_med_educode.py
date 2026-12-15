"""v1.6.0 T04 for workstream G: 'Your analysis in R' of multilevel mediation / moderation (routes mlmed_mediation,
mlmed_moderation), generated from the recorded result, exported with consent (edu_data.export) and run in a FRESH
ordinary Rscript (pinned library, not the app worker). Its numbers must agree with the stored result at the REPLAY tier
(CONTRACTS.md 0.1: identical calls on identical data; equality of the 17-significant-digit values). Inputs: PF117."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from statexplore.analysis import mlmed as MED
from tests import v150_rcode_harness as H
from tests.test_v160_med_mediation import load, table

pytestmark = pytest.mark.r


@pytest.fixture(autouse=True)
def _random_paths_for_verification(monkeypatch):
    """The random-path route ships refused (OWN-160-09, m01.random_slopes.unverified); its implementation is still
    verified here against the oracles as developer evidence."""
    monkeypatch.setattr(MED, "RANDOM_PATHS_VERIFIED", True)
V = dict(outcome=["y"], predictor=["x"], mediator=["m"], cluster=["cluster"])
VW = dict(V, moderator=["w"])
TOL = 0.0

CASES = [   # (id, data, vars, options)
    ("111_bootstrap", "med111_opp", V, dict(interval="bootstrap", B=200, seed=11)),
    ("111_mc_independent", "med111_opp", V, dict(interval="mc_independent", R=5000, seed=12)),
    ("111_mc_joint_fixed", "med111_opp", V, dict(interval="mc_joint", R=5000, seed=13)),
    ("111_random_paths", "med111_rs", V, dict(paths="random", interval="mc_joint", R=5000, seed=14)),
    ("211_bootstrap", "med211", V, dict(design="211", interval="bootstrap", B=200, seed=15)),
    ("221_observation_weights", "med221", V, dict(design="221", weight="observation", interval="bootstrap", B=200,
                                                  seed=16)),
    ("modmed_first_L2", "modmed_first", VW, dict(stage="first", w_values="-1, 0, 1", interval="mc_independent",
                                                 R=5000, seed=17)),
    ("modmed_second_L1", "modmed_second", VW, dict(stage="second", w_values="-0.5, 0, 0.5", interval="bootstrap",
                                                   B=200, seed=18)),
]


def _app(res):
    mm = res.values["mlmed"]
    q = list(mm["quantities"])
    p = table(res, "Path coefficients")
    return ({"est": [mm["quantities"][k] for k in q], "lo": [mm["ci_low"][k] for k in q],
             "hi": [mm["ci_high"][k] for k in q], "paths": p.estimate.astype(float).tolist(),
             "se": p.se.astype(float).tolist()}, q)


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_T04_mlmed_mediation_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    name, data, vars_, opts = case
    ds, d = load(tmp_path, data)
    res, _ = MED.run(r_session, ds, MED.KIND_MED, vars_, opts)
    assert res.status.value in ("ok", "warning"), res.messages
    edu = for_result(res)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == [], check(edu.code)
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    app, q = _app(res)
    stacked = "fit$m" not in edu.code
    probes = {"est": f"est[{H_vec(q)}]", "lo": f"ci[{H_vec(q)}, 1]", "hi": f"ci[{H_vec(q)}, 2]",
              "paths": "b" if stacked else "c(coef_of(fit$m), coef_of(fit$y))",
              "se": "sqrt(diag(vcov(fit)))" if stacked else
                    "c(summary(fit$m)$coefficients[, 2], summary(fit$y)$coefficients[, 2])"}
    run = H.run_fresh(folder, probes)
    assert run.returncode == 0, run.stderr[-3000:]
    for k in probes:
        got = run.values[k]
        assert not isinstance(got, str), (k, got)
        g, w = np.asarray(got, float), np.asarray(app[k], float)
        assert g.shape == w.shape, (k, g, w)
        dmax = float(np.max(np.abs(g - w) / np.maximum(1.0, np.abs(w))))
        assert dmax <= TOL, (name, k, dmax, g, w)


def H_vec(q):
    return "c(" + ", ".join(f'"{k}"' for k in q) + ")"


MOD = [("cross_level_satterthwaite", "mod_cross", dict(outcome=["y"], predictor=["x"], moderator=["w"],
                                                         cluster=["cluster"]),
        dict(random_slope=True, w_values="-1, 0, 1")),
       ("glmm_binary", "mod_glmm", dict(outcome=["y"], predictor=["x"], moderator=["w"], cluster=["cluster"]),
        dict(family="binomial", random_slope=False, w_values="-1, 0, 1"))]


@pytest.mark.parametrize("case", MOD, ids=[c[0] for c in MOD])
def test_T04_mlmed_moderation_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result

    name, data, vars_, opts = case
    ds, d = load(tmp_path, data)
    if data == "mod_glmm":
        ds.set_variable_field("y", "measure", "nominal")
    res, _ = MED.run(r_session, ds, MED.KIND_MOD, vars_, opts)
    assert res.status.value in ("ok", "warning"), res.messages
    edu = for_result(res)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    ce = table(res, "Conditional effects of X (simple slopes)")
    probes = {"est": "cond[, 1]", "se": "cond[, 2]"}
    if opts.get("family", "gaussian") == "gaussian":
        probes["df"] = "cond[, 3]"
    run = H.run_fresh(folder, probes)
    assert run.returncode == 0, run.stderr[-3000:]
    for k, col in (("est", "estimate"), ("se", "se"), ("df", "df")):
        if k not in probes:
            continue
        g, w = np.asarray(run.values[k], float), ce[col].astype(float).to_numpy()
        dmax = float(np.max(np.abs(g - w) / np.maximum(1.0, np.abs(w))))
        assert dmax <= TOL, (name, k, dmax, g, w)


def test_T04_route_status_and_content(r_session, tmp_path):
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes import routes

    r = routes()
    assert r["mlmed_mediation"].status == EXACT_EQUIVALENT and r["mlmed_moderation"].status == EXACT_EQUIVALENT
    ds, d = load(tmp_path, "med111_opp")
    res, _ = MED.run(r_session, ds, MED.KIND_MED, V, dict(interval="bootstrap", B=200, seed=5))
    c = for_result(res).code
    for frag in ("m ~ xw + xb + (1 | g)", "y ~ mw + mb + xw + xb + (1 | g)", "RNGkind(\"L'Ecuyer-CMRG\"); set.seed(5L)",
                 "sample.int(J, J * B, replace = TRUE)", "a cluster drawn twice counts as two clusters",
                 "out[\"ind.within\"] <- unname(cm[\"xw\"]) * unname(cy[\"mw\"])"):
        assert frag in c, frag
