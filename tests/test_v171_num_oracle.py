"""Internal validation of the v1.7.1 references (docs/v1.7.1/NUMERICAL_PROTOCOL.md section 6): no R, no application code.
The committed values are regenerated and compared, the oracle's derivatives and optima are checked, and known limits
(complete data, one group, v1.7.0 references) are reproduced."""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "oracle171"
EXPECTED = ROOT / "tests" / "fixtures" / "v171" / "num" / "expected"
V170 = ROOT / "tests" / "fixtures" / "v170" / "oracle"
NAMES = ("ml_missing", "ml_num_fiml", "ml_continuous", "ml_num_fiml_listwise", "wls_ordinal", "wls_ordinal_shift",
         "wls_num_ordinal", "ml_num_fiml3", "wls_num_ordinal3", "wls_constraints",
         "ml_constraints", "ml_constraints_fiml")
ML, WLS = ([n for n in NAMES if n.startswith(k) and "constraints" not in n] for k in ("ml", "wls"))
STEPS = ("configural", "metric", "scalar", "strict")
SHA = {"num_fiml": "5432081a7a300af1e3f3680b424a6137bd8343c2da83659cb73aa9a179734c21",
       "num_ordinal": "a6659a996857aece799565aa6a4e50d534bb4e239e5160329d79127bba5207b7",
       "num_fiml3": "be4d820a36f9077ebd9574e6adeb79113f918cea42b9bbe951940dcaa79d63eb",
       "num_ordinal3": "aeb47291623407ba0d257541b6e75bde4d6b10dffe4ddb215affc884afdad5b1"}


def _j(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def orc():
    """The oracle modules (their plain names must not stay importable for other tests)."""
    before, path = set(sys.modules), list(sys.path)
    sys.path.insert(0, str(TOOLS))
    try:
        import base
        import case_b03
        import case_constraints
        import case_constraints_fiml
        import case_fiml
        import case_ordinal
        import contcore
        import ordinal
        import semcore

        yield type("O", (), dict(base=base, cc=contcore, od=ordinal, sc=semcore, b03=case_b03, fiml=case_fiml,
                                 cat=case_ordinal, con=case_constraints, conf=case_constraints_fiml))
    finally:
        sys.path[:] = path
        for m in set(sys.modules) - before:
            if "oracle17" in str(getattr(sys.modules[m], "__file__", "") or ""):
                del sys.modules[m]


def _close(a, b, where="", tol=1e-8):
    if isinstance(b, dict):
        assert set(a) == set(b), where
        for k in b:
            if k not in ("provenance", "convergence", "grad_max_abs_per_N", "score_sums_max_abs"):
                _close(a[k], b[k], f"{where}/{k}", tol)
    elif isinstance(b, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{where}[{i}]", tol)
    elif isinstance(b, float) or isinstance(a, float):
        assert abs(a - b) <= tol * max(1.0, abs(b)), (where, a, b)
    else:
        assert a == b, (where, a, b)


def test_committed_values_are_regenerated_by_the_committed_code(orc, tmp_path):
    orc.fiml.main(tmp_path)
    orc.cat.main(tmp_path)
    orc.con.main(tmp_path)
    orc.conf.main(tmp_path)
    assert {p.stem for p in EXPECTED.glob("*.json")} == set(NAMES)
    for n in NAMES:
        old, new = _j(EXPECTED / f"{n}.json"), _j(tmp_path / f"{n}.json")
        _close(new, old, n)
        for k in ("script_sha256_lf", "inputs", "independence"):
            assert old["provenance"][k] == new["provenance"][k], (n, k)


def test_inputs_are_the_predeclared_files():
    text = (ROOT / "docs" / "v1.7.1" / "NUMERICAL_PROTOCOL.md").read_text(encoding="utf-8")
    for n in ("continuous", "missing", "ordinal", "ordinal_shift", *SHA):
        p = ROOT / "tests" / "fixtures" / ("v171/num/inputs" if n in SHA else "v170/inputs") / f"{n}.csv"
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        assert h in text and SHA.get(n, h) == h, n


def test_reference_code_never_uses_the_engine():
    for p in [*TOOLS.glob("*.py"), *(ROOT / "tools" / "oracle170" / m for m in ("semcore.py", "ordcore.py", "case_b03.py",
                                                                                 "common.py"))]:
        names = set()
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names |= {a.name for a in n.names} if isinstance(n, ast.Import) else {n.module} if isinstance(
                n, ast.ImportFrom) else set()
        assert not {x for x in names if x and x.split(".")[0] in ("statexplore", "subprocess", "rpy2", "lavaan")}, p


def test_every_optimum_is_stationary_and_a_minimum():
    for n in ML:
        d = _j(EXPECTED / f"{n}.json")
        for s in (*STEPS, "single"):
            c = d[s]["convergence"]
            assert c["grad_max_abs_per_N"] < 1e-9 and c["neg_hessian_min_eig"] > 1, (n, s, c)
        assert max(d["h1"]["grad_max_abs_per_N"]) < 1e-9
    for n in WLS:
        d = _j(EXPECTED / f"{n}.json")
        for r in [*d["delta"]["steps"].values(), *d["theta"]["steps"].values(), d["single"]]:
            assert r["convergence"]["grad_max_abs"] < 1e-12 and r["convergence"]["hessian_min_eig"] > 1e-4, n


@pytest.mark.parametrize("name", ["wls_constraints", "ml_constraints"])
def test_constrained_references_are_stationary_and_consistent(name):
    m = _j(EXPECTED / f"{name}.json")["models"]
    if name == "ml_constraints":                      # the inactive constraint gives the v1.7.0 ML reference
        o = _j(V170 / "b02_continuous.json")["single_marker"]
        assert abs(m["inactive_inequality"]["chisq"] - o["chisq"]) < 1e-8
    assert all(v["grad_max_abs_per_N"] < 1e-9 for v in m.values())
    assert [m[k]["holds_at_the_unconstrained_solution"] for k in ("active_bound", "active_inequality",
                                                                 "inactive_inequality")] == [False, False, True]
    free = m["inactive_inequality"]["chisq"]                  # a constraint never improves the discrepancy
    assert free < min(v["chisq"] for k, v in m.items() if k != "inactive_inequality")


def test_constrained_mlr_fiml_references_and_their_limits():
    d = _j(EXPECTED / "ml_constraints_fiml.json")
    for r in ("listwise_1", "fiml_1", "fiml_2"):
        assert all(d[r]["constraints_bind"].values())
        assert all(v["grad_max_abs_per_N"] < 1e-9 for k, v in d[r].items() if k != "constraints_bind")
    m = _j(EXPECTED / "ml_constraints.json")["models"]                      # another algorithm (moments, no means)
    assert all(abs(d["listwise_1"][k]["chisq"] - m[k]["chisq"]) < 1e-8 for k in m)
    for r, n in (("listwise_1", "ml_continuous"), ("fiml_1", "ml_num_fiml")):  # an inactive constraint changes nothing
        o, x = _j(EXPECTED / f"{n}.json")["single"], d[r]["inactive_inequality"]
        assert abs(x["chisq"] - o["standard"]["chisq"]) < 1e-9
        assert abs(x["chisq.scaling.factor"] - o["scaled"]["chisq.scaling.factor"]) < 1e-9


def _num(f, x, h=1e-6):
    return np.array([(f(x + h * e) - f(x - h * e)) / (2 * h) for e in np.eye(len(x))])


def test_fiml_derivatives_analytic_vs_numeric(orc):
    Xs = orc.base.load("num_fiml")
    bl = orc.sc.blocks_fiml(Xs)
    for s in ("configural", "strict"):
        m = orc.cc.step_model(Xs, s)
        t = m.start + 0.05 * np.sin(np.arange(m.K))
        g = np.real(orc.sc.gradient(m, t, bl))
        assert np.max(np.abs(_num(lambda x: orc.sc.loglik(m, x, bl), t) - g)) < 1e-4 * np.max(np.abs(g))
        H = _num(lambda x: np.real(orc.sc.gradient(m, x, bl)), t)
        assert np.max(np.abs(H - orc.sc.hessian(m, t, bl))) < 1e-5 * np.max(np.abs(H))
        assert np.max(np.abs(orc.sc.casewise_scores(m, t, bl).sum(0) - g)) < 1e-8 * np.max(np.abs(g))


@pytest.mark.parametrize("par", ["delta", "theta"])
def test_ordinal_derivatives_analytic_vs_numeric(orc, par):
    smp = [orc.od.sample(X, 4) for X in orc.base.load("num_ordinal", int)]
    for s in orc.od.STEPS:
        m = orc.od.Ordinal(s, par, 4)
        t = m.start(smp) + 0.05 * np.cos(np.arange(m.K))
        for g in (0, 1):
            J = _num(lambda x: m.moments(x, g)[0], t).T
            assert np.max(np.abs(J - m.moments(t, g)[1])) < 1e-8, (s, g)
    r = orc.od.fit(m, smp)
    assert np.max(np.abs(_num(r["objective"], t) - r["gradient"](t))) < 1e-8


def test_unrestricted_fiml_newton_equals_em(orc):
    for n in ("missing", "num_fiml", "num_fiml3"):
        h = _j(EXPECTED / f"ml_{n}.json")["h1"]
        for g, X in enumerate(orc.base.load(n)):
            mu, S, _it, _d = orc.b03.em_saturated(X, tol=1e-12)
            assert np.max(np.abs(mu - h["mu"][g])) < 1e-9 and np.max(np.abs(S - h["Sigma"][g])) < 1e-9, (n, g)


def test_complete_data_limit_is_the_v170_reference():
    d, o = _j(EXPECTED / "ml_continuous.json"), _j(V170 / "b02_continuous.json")
    for s, v in [*((s, o["mg_" + s]) for s in STEPS), ("single", o["single_marker"])]:
        y = v["mlr"]["scaling_variants"]["lavaan_yb_mplus"]
        for a, b in ((d[s]["standard"]["chisq"], v["chisq"]), (d[s]["scaled"]["chisq.scaling.factor"],
                     y["scaling_factor"]), (d[s]["scaled"]["cfi.scaled"], y["cfi_scaled"]),
                     (d[s]["scaled"]["baseline.chisq.scaling.factor"], y["baseline_scaling_factor"]),
                     (d[s]["parts"]["T_C"], v["chisq"]), (d[s]["parts"]["T_Cb"], v["baseline_chisq"])):
            assert abs(a - b) <= 1e-9 * max(1, abs(b)), s
        # without missing data and under normal theory the FIML-C correction vanishes: c (V6) = 1
        assert abs(d[s]["parts"]["c_v6"] - 1) < 1e-10 and abs(d[s]["parts"]["cb_v6"] - 1) < 1e-10
    b7 = _j(V170 / "b07_nested.json")["comparisons"]
    for a, b in zip(STEPS[1:], STEPS[:-1]):
        assert abs(d["differences"][f"{a}|{b}"]["sb2001"] -
                   b7[f"{a}_vs_{b}"]["sb2001"]["lavaan_yb_mplus"]["T_scaled_diff"]) < 1e-9
    m, o3 = _j(EXPECTED / "ml_missing.json"), _j(V170 / "b03_missing.json")
    assert abs(m["configural"]["standard"]["chisq"] - o3["two_group_fiml_ML"]["chisq"]) < 1e-9
    assert abs(m["single"]["standard"]["chisq"] - o3["single_fiml_ML"]["chisq"]) < 1e-9


def test_single_group_wlsmv_is_the_v170_reference():
    r = _j(EXPECTED / "wls_ordinal.json")["single"]
    o = _j(V170 / "b04_ordinal.json")["wlsmv_variants"]["lavaan_wlsmv_observed_bread"]
    for a, b in ((r["fit"]["chisq"], o["chisq"]), (r["fit"]["chisq.scaled"], o["scaled_shifted"]["chisq"]),
                 (r["fit"]["baseline.chisq.scaled"], o["baseline"]["scaled_shifted_chisq"]),
                 (r["fit"]["cfi.scaled"], o["cfi_scaled"]), (r["rmsea_as_predeclared_with_N"]["rmsea.scaled"],
                                                                 o["rmsea_scaled"])):     # DEV-171-N2
        assert abs(a - b) < 1e-9 * max(1, abs(b))
    se = {(p["op"], p["rhs"]): p["se"] for p in r["params"] if p["op"] == "=~"}
    for q in o["parameters_stdlv"][:6]:
        assert abs(se[("=~", q["label"][-2:])] - q["se_robust"]) < 1e-9


@pytest.mark.parametrize("name", WLS)
def test_delta_and_theta_are_the_same_model_for_the_common_steps(name):
    """Equivalent parameterizations: equal npar, statistics and difference tests (not the residual step)."""
    d = _j(EXPECTED / f"{name}.json")
    for s, r in d["delta"]["steps"].items():
        _close(d["theta"]["steps"][s]["fit"], r["fit"], s, 1e-9)
    for k, v in d["delta"]["differences"].items():
        _close(d["theta"]["differences"][k], v, k, 1e-8)
    npar = [r["fit"]["npar"] for r in d["theta"]["steps"].values()]
    assert npar == {"wls_num_ordinal": [50, 44, 40, 36, 30], "wls_num_ordinal3": [75, 63, 55, 47, 35]}.get(
        name, [62, 50, 46, 42, 36])
    strict = d["theta"]["steps"]["residuals"]["fit"]["chisq"]
    assert abs(strict - d["control_unit_scales_residual_step"]["fit"]["chisq"]) > 1e-3


def test_null_model_correction_sums_the_group_traces(orc):
    """C8 / protocol 2 (i), checked by simulation: for independent ordinal items the mean of sum_g n_g r_g'r_g (the leading
    term of the null discrepancy) is sum_g tr(Gamma_g), not sum_g (N / n_g) tr(Gamma_g)."""
    rng, n, cut = np.random.default_rng(17107), (150, 300), np.array([-0.8, 0.1, 0.9])
    T, right, wrong, reps = 0.0, 0.0, 0.0, 60
    for _ in range(reps):
        for m in n:
            x = 1 + np.searchsorted(cut, rng.standard_normal((m, 6)))
            g = orc.od.sample(x, 4)
            tr, r = float(np.trace(g["Gamma"][g["nth"]:, g["nth"]:])), g["s"][g["nth"]:]
            T, right, wrong = T + m * float(r @ r), right + tr, wrong + sum(n) / m * tr
    assert abs(T / right - 1) < 0.1 and T / wrong < 0.6, (T / reps, right / reps, wrong / reps)
