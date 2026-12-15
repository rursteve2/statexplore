"""v1.6.0 T04 for workstream H: 'Your analysis in R' of the model-refitting power simulation (route sim_power) and the
deterministic planning closed forms (plan_recruitment, plan_icc_precision, plan_icc_power, plan_alpha_precision,
plan_loa_precision) plus the kappa expected width (plan_kappa_precision).

The generated code is parsed and run in a FRESH ordinary Rscript (--vanilla, the pinned library + the approved v1.6.0
addition library; not the app worker). Predeclared criteria (CONTRACTS.md 0.1 / 7, fixed before the first comparison):
- simulation loop (ILLUSTRATIVE_TEMPLATE): with the same seed, every replicate's dataset identity (h1, h2 at 17 significant
  digits, n_obs) EXACT and every decision (valid + reject) EXACT against the app's design.simulate.run rows; p values are
  reported (the app and the concise code call the same package functions on the same data);
- planning closed forms (EXACT_EQUIVALENT): n / counts EXACT, widths and powers SF (relative 1e-7) against
  design.planning;
- kappa (EQUIVALENT_ESTIMAND_DIFFERENT_METHOD): the exact enumeration of the concise code vs the app's simulation (20000
  draws): |app - exact| <= 3 MCSE (MC tier).
"""
from __future__ import annotations

import json
import math
import subprocess
from dataclasses import asdict
from pathlib import Path

import pytest

from statexplore.design import planning as PL
from statexplore.design import simulate as S
from statexplore.export.edu_code_routes import power as EP
from statexplore.export.edu_code_routes.static import check

REPO = Path(__file__).resolve().parents[1]
RSCRIPT = Path(r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe")
LIBS = [(REPO / "r" / "library").as_posix(), (REPO / "r" / "library_v160").as_posix()]
SF = 1e-7
SEED = 160917


def _rscript(code: str, tmp: Path, name: str) -> dict:
    """Run `code` in a fresh --vanilla Rscript after parse(); the code must end by printing one SXOUT JSON line."""
    if not RSCRIPT.is_file():
        pytest.fail("R is required: the references are native R (never a skip)")
    f = tmp / f"{name}.R"
    f.write_text(f".libPaths(c({json.dumps(LIBS[0])}, {json.dumps(LIBS[1])}))\ninvisible(parse(text = readLines("
                 f"{json.dumps(str((tmp / (name + '_body.R')).as_posix()))})))\n"
                 f"source({json.dumps(str((tmp / (name + '_body.R')).as_posix()))})\n", encoding="utf-8")
    (tmp / f"{name}_body.R").write_text(code, encoding="utf-8")
    out = subprocess.run([str(RSCRIPT), "--vanilla", str(f)], capture_output=True, text=True, timeout=900, cwd=tmp)
    assert out.returncode == 0, out.stderr[-3000:]
    line = [x for x in out.stdout.splitlines() if x.startswith("SXOUT ")]
    assert len(line) == 1, out.stdout[-2000:]
    return json.loads(line[0][6:])


# ------------------------------------------------------------------------------------------------ routes

def test_T04_routes_registered_with_contract_status():
    from statexplore.export.edu_code import STATUSES
    from statexplore.export.edu_code_routes import routes

    R = routes()
    want = {"sim_power": "ILLUSTRATIVE_TEMPLATE", "plan_recruitment": "EXACT_EQUIVALENT",
            "plan_icc_precision": "EXACT_EQUIVALENT", "plan_icc_power": "EXACT_EQUIVALENT",
            "plan_alpha_precision": "EXACT_EQUIVALENT", "plan_loa_precision": "EXACT_EQUIVALENT",
            "plan_kappa_precision": "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"}
    for k, st in want.items():
        assert R[k].status == st and st in STATUSES and R[k].build is not None and R[k].method_ids, k
    # integration round 2: qualified v1.6 requirement ids (the bare P01-P06 are v1.5 coverage-matrix power ids)
    assert R["sim_power"].method_ids == ("v1.6:P01", "v1.6:P02", "v1.6:P03", "v1.6:P06")


# ------------------------------------------------------------------------------------------------ simulation loop

def _spec(dgp: dict, analysis: dict) -> S.SimSpec:
    return S.SimSpec(S.DGP.from_dict(dgp), S.Analysis.from_dict(analysis))


RI = {"group": ["cluster"]}
DESIGNS = {
    "ri_satterthwaite": ({"arms": [6, 6], "sizes": [4], "beta": {"trt": 0.5}, "G": [[0.25]], "sigma": 1.0},
                         {"fixed": [["trt"]], "random": [RI], "target": ["trt"]}),
    "rs_mar_kr_trt_time": ({"arms": [7, 7], "times": [0, 1, 2, 3], "beta": {"intercept": 1.0, "time": -0.2,
                                                                             "trt_time": 0.3},
                            "G": [[0.5, 0.05], [0.05, 0.1]], "sigma": 0.8,
                            "attrition": {"mar_a": -2.5, "mar_b": 0.4, "intermittent": 0.05}},
                           {"fixed": [["trt"], ["time"], ["trt", "time"]], "inference": "kenward_roger",
                            "random": [{"group": ["cluster"], "slopes": ["time"]}], "target": ["trt", "time"]}),
    "binomial_laplace": ({"family": "binomial", "arms": [10, 10], "sizes": [8], "beta": {"intercept": -0.5, "trt": 0.7},
                          "G": [[0.4]]}, {"fixed": [["trt"]], "random": [RI], "target": ["trt"]}),
    "nested3_site": ({"structure": "three_level", "arms": [3, 3], "sites": 6, "clusters_per_site": 3, "sizes": [4],
                      "sd3": 0.3, "beta": {"trt": 0.6}, "G": [[0.2]]},
                     {"fixed": [["trt"]], "random": [{"group": ["site", "cluster"], "nested": True}], "target": ["trt"]}),
    "crossed_ri": ({"structure": "crossed", "arms": [5, 5], "items": 6, "reps": 1, "sd_item": 0.4,
                    "beta": {"trt": 0.5}, "G": [[0.3]]},
                   {"fixed": [["trt"]], "random": [{"group": ["subject"]}, {"group": ["item"]}],
                    "crossed": [["subject", "item"]], "target": ["trt"]}),
    "known_cov_control": ({"arms": [5, 5], "times": [0, 1, 2], "beta": {"trt_time": 0.4},
                           "G": [[0.5, 0.05], [0.05, 0.1]], "sigma": 1.0},
                          {"engine": "known_cov", "fixed": [["trt"], ["time"], ["trt", "time"]],
                           "target": ["trt", "time"]}),
    "gee_binary": ({"family": "binomial", "arms": [8, 8], "sizes": [6], "beta": {"trt": 0.8}, "G": [[0.3]]},
                   {"engine": "gee", "fixed": [["trt"]], "target": ["trt"]}),
    "poisson_offset": ({"family": "poisson", "arms": [6, 6], "sizes": [5], "beta": {"intercept": 0.2, "trt": -0.4},
                        "G": [[0.2]], "exposure": [0.5, 2.0]},
                       {"fixed": [["trt"]], "random": [RI], "offset": True, "target": ["trt"]}),
    "nb2_offset": ({"family": "nb2", "arms": [6, 6], "sizes": [6], "beta": {"intercept": 0.5, "trt": 0.5},
                    "G": [[0.2]], "theta": 2.0, "exposure": [1.0, 3.0]},
                   {"fixed": [["trt"]], "random": [RI], "offset": True, "target": ["trt"]}),
    "ordinal_clmm": ({"family": "ordinal", "arms": [8, 8], "sizes": [5], "beta": {"trt": 0.8}, "G": [[0.5]],
                      "thresholds": [-1.0, 0.5, 1.5]}, {"fixed": [["trt"]], "random": [RI], "target": ["trt"]}),
    "ar1_covariate_dropout": ({"arms": [5, 5], "times": [0, 1, 2, 3], "rho": 0.4, "covariate": True,
                               "beta": {"trt": 0.4, "x": 0.3, "time": 0.1}, "G": [[0.3]], "sigma": 1.0,
                               "attrition": {"dropout": 0.1}},
                              {"fixed": [["trt"], ["time"], ["x"]], "random": [RI], "inference": "z",
                               "target": ["trt"]}),
}

READ_OUT = """
cat("SXOUT", jsonlite::toJSON(list(rep = res$rep, h1 = res$h1, h2 = res$h2, n_obs = res$n_obs, status = res$status,
  reject = res$reject, p = sprintf("%.17g", res$p)), auto_unbox = FALSE), "\\n")
"""


@pytest.mark.r
@pytest.mark.parametrize("name", sorted(DESIGNS))
def test_T04_sim_code_reproduces_app_datasets_and_decisions(name, tmp_path):
    spec = _spec(*DESIGNS[name])
    st = S.MCSettings(mode="fixed", replicates=5, batch=5, seed=SEED)
    app = S.run(spec, tmp_path / "app", st)
    assert app.status == "complete" and len(app.rows) == 5
    s = EP.sim_code(spec.to_dict(), asdict(st))
    code = s.render()
    assert check(code) == [], check(code)                                   # static safety scan (fail closed)
    assert s.status == "ILLUSTRATIVE_TEMPLATE" and "nextRNGStream" in code and "set.seed(seed)" in code
    nat = _rscript(code + READ_OUT, tmp_path, "sim")
    rows = app.rows
    assert [int(r["rep"]) for r in rows] == nat["rep"] == [1, 2, 3, 4, 5]
    assert [r["h1"] for r in rows] == nat["h1"], (name, "dataset identity h1")
    assert [r["h2"] for r in rows] == nat["h2"], (name, "dataset identity h2")
    assert [int(r["n_obs"]) for r in rows] == nat["n_obs"]
    valid_app = [r["status"] == "valid" for r in rows]
    valid_nat = [x == "valid" for x in nat["status"]]
    assert valid_app == valid_nat, (name, [r["status"] for r in rows], nat["status"])
    assert [int(r["reject"]) for r in rows] == nat["reject"], (name, [r["p"] for r in rows], nat["p"])
    # the same package call on the same data: p values agree (reported; the decision above is the criterion)
    for r, pn in zip(rows, nat["p"]):
        if r["status"] == "valid":
            pa, pn = float(r["p"]), float(pn)
            assert abs(math.log10(pa) - math.log10(pn)) <= 1e-3, (name, pa, pn)


def test_T04_sim_code_adaptive_rule_and_refusals():
    spec = _spec(*DESIGNS["ri_satterthwaite"])
    code = EP.sim_code(spec.to_dict(), {"mode": "adaptive", "seed": 7}).render()
    assert "batch <- 200; min_reps <- 400; max_reps <- 5000; half_width <- 0.02" in code
    assert "exact_at_ends = FALSE" in code and "power_value" not in code
    assert "descriptive under adaptive stopping" in code and check(code) == []
    d, a = DESIGNS["ri_satterthwaite"]
    with pytest.raises(EP.SimCodeError, match="p01.true_variance_in_analysis"):
        EP.sim_code(_spec(d, dict(a, true_variance=True)).to_dict(), {})
    with pytest.raises(EP.SimCodeError, match="p06.stop_on_power"):
        EP.sim_code(spec.to_dict(), {"stop_when_power": 0.8})
    kc = EP.sim_code(_spec(*DESIGNS["known_cov_control"]).to_dict(), {"mode": "fixed", "replicates": 10}).render()
    assert "CONTROL, not a refitted analysis" in kc and "lmer" not in kc


# ------------------------------------------------------------------------------------------------ planning closed forms

def _out(expr: str) -> str:
    return f'\ncat("SXOUT", jsonlite::toJSON({expr}, digits = I(17), auto_unbox = TRUE), "\\n")\n'


def _rel(a, b):
    return abs(a - b) <= SF * max(abs(b), 1e-300)


@pytest.mark.r
def test_T04_planning_closed_forms_match_design_planning_SF(tmp_path):
    cases = []
    # P03 recruitment (exact decimal rounding: 42 / (1 - 0.3) is 60; the float division would round up to 61)
    rp = PL.recruitment_plan([42, 64, 48], 0.3, 12)
    code = EP.recruitment_code([42, 64, 48], "0.3", 12).render()
    cases.append(("recruit", code + _out("as.list(data.frame(recruited, clusters, capacity = clusters * capacity))"),
                  lambda o: (o["recruited"] == [a["recruited"] for a in rp["arms"]] == [60, 92, 69]
                             and o["clusters"] == [a["clusters"] for a in rp["arms"]]
                             and o["capacity"] == [a["planned_capacity"] for a in rp["arms"]])))
    for t in ("ICC1", "ICC_C1"):
        app = PL.icc_n_for_width(0.6, 3, 0.25, icc_type=t)
        cases.append((f"icc_w_{t}", EP.icc_precision_code(0.6, 3, 0.25, icc_type=t).render()
                      + _out("list(n = n, w = expected_width(n), b = bonett_n)"),
                      lambda o, app=app: (o["n"] == app["n"] and o["b"] == app["bonett"]["n"]
                                          and _rel(o["w"], app["expected_width"]))))
        appp = PL.icc_n_for_power(0.4, 0.7, 2, 0.8, 0.05, icc_type=t)
        at = PL.icc_power(0.4, 0.7, 25, 2, 0.05, icc_type=t)["power"]
        cases.append((f"icc_p_{t}", EP.icc_power_code(0.4, 0.7, 2, 0.05, 0.8, icc_type=t, n=25).render()
                      + _out("list(n = n, pw = power_at(n), at = power_at(25))"),
                      lambda o, appp=appp, at=at: (o["n"] == appp["n"] and _rel(o["pw"], appp["power"])
                                                   and _rel(o["at"], at))))
    aa = PL.alpha_n_for_width(0.8, 10, 0.1)
    cases.append(("alpha", EP.alpha_precision_code(0.8, 10, 0.1).render()
                  + _out("list(n = n, w = expected_width(n), b = bonett_n, w50 = expected_width(50))"),
                  lambda o: (o["n"] == aa["n"] and o["b"] == aa["bonett"]["n"] and _rel(o["w"], aa["expected_width"])
                             and _rel(o["w50"], PL.alpha_feldt_expected_width(0.8, 50, 10)))))
    la = PL.loa_n_for_width(1.0, 1.5)
    cases.append(("loa", EP.loa_precision_code(1.0, 1.5, n=40).render()
                  + _out("list(n = n, w = expected_width(n), w40 = expected_width(40))"),
                  lambda o: (o["n"] == la["n"] and _rel(o["w"], la["expected_width"])
                             and _rel(o["w40"], PL.loa_expected_width(40, 1.5)["expected_width"]))))
    bad = []
    for name, code, ok in cases:
        assert check(code.split("\ncat(\"SXOUT\"")[0]) == [], name
        o = _rscript(code, tmp_path, name)
        if not ok(o):
            bad.append((name, o))
    assert bad == []


@pytest.mark.r
def test_T04_kappa_exact_enumeration_vs_app_simulation_MC(tmp_path):
    app = PL.kappa_precision(0.3, 0.6, 30, sims=20000, seed=11)
    s = EP.kappa_precision_code(0.3, 0.6, 30)
    assert s.status == "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
    o = _rscript(s.render() + _out("list(w = sum(P[ok] * w[ok]) / sum(P[ok]), pu = sum(P[!ok]))"), tmp_path, "kappa")
    assert abs(app["expected_width"] - o["w"]) <= 3 * app["mcse"], (app, o)
    assert abs(app["undefined"] / app["sims"] - o["pu"]) <= 3 * math.sqrt(max(o["pu"], 1e-6) / app["sims"]) + 1e-12
