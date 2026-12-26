"""V171-07 (WLSMV part), V171-09 and V171-10: ordinal multigroup invariance (Wu & Estabrook 2016, delta and theta),
scaled-shifted statistics, per-step difference tests, strict invariance under theta and robust indices, against the
independent references of tools/oracle171 (docs/v1.7.1/NUMERICAL_PROTOCOL.md, committed before the comparison)."""
from __future__ import annotations

import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import invariance as I
from tests.v171_num_common import CFA, ITEMS, ORDERED, Compare, app_session, dataset, must_miss, ref

FILES = ("ordinal", "ordinal_shift", "num_ordinal", "num_ordinal3")
CHI = dict.fromkeys(("chisq", "chisq.scaled", "baseline.chisq", "baseline.chisq.scaled"), "E5")
STEP_KEYS = ("npar", "df", "chisq", "chisq.scaled", "pvalue.scaled", "chisq.scaling.factor",
             "baseline.chisq", "baseline.df", "cfi", "tli", "rmsea", "rmsea.ci.lower", "rmsea.ci.upper", "srmr",
             "cfi.scaled", "tli.scaled", "rmsea.scaled")
WLS = {"estimator": "WLSMV", "ordered": ITEMS}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    yield from app_session(tmp_path_factory, "num_ord")


def _seq(app, data, par):
    return app.invariance(data, ORDERED if par == "theta" else ORDERED[:4], par, **WLS)


def _steps(res):
    return {s["name"]: s for s in res.values[I.KIND]["steps"]}


def _compare_steps(cmp, res, o, steps):
    st = _steps(res)
    for s in steps:
        f, r = st[s]["fit"], o["steps"][s]["fit"]
        cmp.measures(s, f, {k: r[k] for k in STEP_KEYS}, "E4", other=CHI)
        cmp(f"{s}.shift", f.get("chisq.shift.parameters"), r["chisq.shift.parameters"], "E4")      # recorded (NUM-4)
        cmp(f"{s}.nobs", st[s]["nobs"], o["steps"][s]["n_per_group"], "exact")
        cmp(f"{s}.interpretable", st[s]["interpretable"], True, "exact")


def _compare_tests(cmp, res, o, steps):
    for k in res.values[I.KIND]["comparisons"]:
        if k["restricted"] not in steps:
            continue
        d, n = o["differences"][f"{k['restricted']}|{k['unrestricted']}"], k["restricted"]
        cmp(f"{n}.available", k["available"], True, "exact")
        cmp(f"{n}.df_diff", k["df_diff"], d["df"], "exact")
        for a, b in (("chisq_diff", "statistic"), ("scale", "a"), ("shift", "shift"), ("pvalue", "p")):
            cmp(f"{n}.{a}", k.get(a), d[b], "E6")


@pytest.mark.r
@pytest.mark.parametrize("par", ["delta", "theta"])
@pytest.mark.parametrize("data", FILES)
def test_V171_09_threshold_loading_intercept_steps(app, data, par):
    cmp, o, res = Compare(f"V171-09.{data}.{par}"), ref(f"wls_{data}")[par], _seq(app, data, par)
    _compare_steps(cmp, res, o, ORDERED[:4])
    _compare_tests(cmp, res, o, ORDERED[1:4])
    cmp.finish()


@pytest.mark.r
@pytest.mark.parametrize("par", ["delta", "theta"])
@pytest.mark.parametrize("data", FILES)
def test_V171_09_10_estimates_se_and_intervals(app, data, par):
    """Every free cell of every step. Red before the optimizer change of NUM-2: lavaan's default nlminb stopped up to 1e-3
    before the minimum under theta."""
    cmp, o, res = Compare(f"V171-09-10.{data}.{par}.params"), ref(f"wls_{data}")[par], _seq(app, data, par)
    st = _steps(res)
    for s, r in o["steps"].items():
        cmp.params(s, st[s]["parameters"], r["params"], "se", "E4")
    cmp.finish()


@pytest.mark.r
@pytest.mark.parametrize("data", FILES)
def test_V171_10_strict_ordinal_invariance_theta(app, data):
    cmp, o, res = Compare(f"V171-10.{data}"), ref(f"wls_{data}")["theta"], _seq(app, data, "theta")
    _compare_steps(cmp, res, o, ("residuals",))
    _compare_tests(cmp, res, o, ("residuals",))
    cmp.params("residuals", _steps(res)["residuals"]["parameters"], o["steps"]["residuals"]["params"], "se", "E4")
    c = res.values[I.KIND]
    th = {(p["lhs"], p["group"]): p for p in _steps(res)["residuals"]["parameters"] if p["op"] == "~~" and
          p["lhs"] == p["rhs"] and p["lhs"] in ITEMS}
    for (i, g), p in th.items():
        cmp(f"residuals.theta.{i}.g{g}", (p["est"], p["free"]), (1, 0), "exact")
    assert len(th) == 6 * len(c["groups"]) and c["spec"]["parameterization"] == "theta"
    assert {s["lavaan_options"]["parameterization"] for s in c["steps"]} == {"theta"}
    cmp.finish()


def test_V171_10_delta_refuses_the_residual_step_before_r():
    """Residual variances are not parameters under delta: the request is refused, nothing is fitted or reinterpreted."""
    base = parse(CFA, SemOptions(group="group", **WLS))
    for steps in (ORDERED, ("configural", "residuals")):
        spec = I.InvarianceSpec(steps=steps, parameterization="delta")
        with pytest.raises(SemRefused) as e:
            I.plan(base, spec)
        assert e.value.rid == "sem.invariance.bad_sequence" and "theta" in e.value.detail

        class NoR:
            def run(self, *a, **k):
                raise AssertionError("R was called")

        res = I.run(NoR(), dataset("ordinal", True), base, spec)
        assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.invariance.bad_sequence"
        assert "steps" not in res.values[I.KIND]
    assert I.plan(base, I.InvarianceSpec(steps=ORDERED, parameterization="theta")).steps[-1]["name"] == "residuals"


@pytest.mark.r
@pytest.mark.parametrize("data", FILES)
def test_V171_07_wlsmv_single_group_fit_and_robust_indices(app, data):
    o, cmp = ref(f"wls_{data}")["single"], Compare(f"V171-07.{data}.WLSMV.single")
    res = app.fit(data, scaling="unit_variance", **WLS)
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    cmp.measures("single", fm, {k: v for k, v in o["fit"].items() if k != "chisq.shift.parameters"}, "E4", other=CHI)
    cmp.measures("single", fm, o["robust"]["measures"], "E4")
    shift = next(t["shift"] for t in res.values["sem"]["blocks"]["fit_full"]["tests"] if t["test"] == "scaled.shifted")
    cmp("single.shift", shift, o["fit"]["chisq.shift.parameters"], "E4")
    cmp.params("single", res.values["sem"]["parameters"], o["params"], "se", "E4", groups=("A",))
    cmp.finish()


WITHHELD = ("cfi.robust", "tli.robust", "nnfi.robust", "rni.robust")


def _withheld(cmp, res):
    """NUM-1 / OWN-171-10: none of the four indices is reported; each is listed as unavailable with the reason."""
    c = res.values["sem"]
    fm = c["blocks"]["fit_full"]["measures"]
    listed = {u["quantity"]: u["reason"] for u in c["fit_report"]["unavailable"]}
    for k in WITHHELD:
        cmp(f"withheld.{k}", fm.get(k), None, "exact")
        cmp(f"listed.{k}", "null-model correction" in listed.get(k.replace(".robust", " (robust)"), ""), True, "exact")


@pytest.mark.r
@pytest.mark.parametrize("route", ["configural", "equal_loadings"])
@pytest.mark.parametrize("data", FILES)
def test_V171_07_wlsmv_multigroup_fit_robust_rmsea_and_withheld_indices(app, data, route):
    """engine.fit with groups, free thresholds: standard, scaled and robust RMSEA against the reference (the equal-loadings
    fit has no other independent check), robust CFI / TLI / NNFI / RNI withheld with the reason."""
    j = ref(f"wls_{data}")
    o = j["equal_loadings"] if route == "equal_loadings" else j["delta"]["steps"]["configural"]
    rob = (o if route == "equal_loadings" else {"robust": j["robust_configural"]})["robust"]["measures"]
    cmp = Compare(f"V171-07.{data}.WLSMV.{route}")
    res = app.fit(data, group="group", scaling="unit_variance",
                  group_equal=("loadings",) if route == "equal_loadings" else (), **WLS)
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    cmp.measures(route, fm, {k: v for k, v in o["fit"].items() if k != "chisq.shift.parameters"}, "E4", other=CHI)
    cmp.measures(route, fm, {k: v for k, v in rob.items() if k.startswith("rmsea")}, "E4")
    cmp.params(route, res.values["sem"]["parameters"], o["params"], "se", "E4")
    _withheld(cmp, res)
    cmp.finish()


@pytest.mark.r
@pytest.mark.parametrize("data", ["num_ordinal", "num_ordinal3"])
def test_V171_07_no_robust_index_under_equal_thresholds(app, data):
    """C8 is defined for unrestricted thresholds only: with equal thresholds no robust index is shown, scaled ones are."""
    cmp = Compare(f"V171-07.{data}.WLSMV.equal_thresholds")
    res = app.fit(data, group="group", group_equal=("loadings", "thresholds"), **WLS)
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    for k in ("rmsea.robust", "rmsea.ci.lower.robust", "rmsea.ci.upper.robust"):
        cmp(k, fm.get(k), None, "exact")
    listed = {u["quantity"] for u in res.values["sem"]["fit_report"]["unavailable"]}
    cmp("listed.rmsea", "rmsea (robust)" in listed, True, "exact")
    _withheld(cmp, res)
    for k in ("cfi.scaled", "tli.scaled", "rmsea.scaled"):
        cmp(f"{k}.present", isinstance(fm.get(k), float), True, "exact")
    cmp.finish()


def _items(folder, name, n, lam, cuts, seed):
    """Seeded six-item two-factor data (factor correlation .4)."""
    import math
    import random

    r, rows = random.Random(seed), ["group,i1,i2,i3,i4,i5,i6"]
    for _ in range(n):
        c = r.gauss(0, 1)
        f = [math.sqrt(.4) * c + math.sqrt(.6) * r.gauss(0, 1) for _ in range(2)]
        y = [lam[k] * f[k // 3] + math.sqrt(1 - lam[k] ** 2) * r.gauss(0, 1) for k in range(6)]
        rows.append("A," + ",".join(str(1 + sum(v > c for c in cuts[k])) for k, v in enumerate(y)))
    path = folder / f"{name}.csv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    from statexplore.core.importers import import_file
    from statexplore.core.variables import Measure

    ds = import_file(path)
    for k in range(1, 7):
        ds.set_variable_field(f"i{k}", "measure", Measure.ORDINAL)
    return ds


@pytest.mark.r
def test_NUM2_optimizer_converges_on_sparse_items_and_never_presents_an_improper_solution(app, tmp_path):
    """The BFGS pin of ML / MLR did not converge on the first file under theta; the second has no finite solution under
    theta (Heywood), which must stay NOT INTERPRETABLE whatever the optimizer reports."""
    from statexplore.analysis.sem import engine as E

    model = "A =~ i1 + i2 + i3\nB =~ i4 + i5 + i6\n"
    sparse = _items(tmp_path, "sparse", 250, [.8, .7, .6, .85, .75, .65],
                    [(-2.2, -1.6, 1.5, 2.1), (.9, 1.5, 1.9, 2.3)] * 3, 2)
    improper = _items(tmp_path, "improper", 220, [.985, .5, .45, .97, .55, .4], [(-1.2, -.4, .4, 1.2)] * 6, 3)

    def fit(ds, **o):
        opts = SemOptions(estimator="WLSMV", ordered=tuple(f"i{k}" for k in range(1, 7)), **o)
        return E.fit(app.sess, ds, parse(model, opts))[0].values["sem"]

    chi = []
    for par in ("delta", "theta"):
        for scaling in ("marker", "unit_variance"):
            c = fit(sparse, parameterization=par, scaling=scaling)
            assert c["convergence"]["converged"] and c["admissibility"]["interpretable"], (par, scaling)
            assert c["lavaan_options"]["optim.method"].upper() == "GN"
            chi.append(c["fit"]["chisq"])
            assert fit(improper, parameterization=par, scaling=scaling)["admissibility"]["interpretable"] is False
    assert max(chi) - min(chi) <= 1e-6 * max(chi)
    limited = fit(sparse, iter_max=2)                 # an explicit iteration limit still works (nlminb) and is flagged
    assert limited["convergence"]["converged"] is False and limited["admissibility"]["interpretable"] is False


@pytest.mark.r
def test_V171_09_10_negative_controls(app):
    o = ref("wls_num_ordinal")
    st = {p: _steps(_seq(app, "num_ordinal", p)) for p in ("delta", "theta")}
    cf = st["delta"]["configural"]["fit"]
    for k, v in o["control_hessian_nacov_configural"].items():
        must_miss(f"C5.hessian_nacov.{k}", cf[k], v, CHI.get(k, "E4"))
    for par in ("delta", "theta"):
        for s, r in o[par]["steps"].items():
            must_miss(f"C5.{par}.{s}.N", st[par][s]["fit"]["chisq"], r["controls"]["chisq_N_instead_of_N_minus_1"], "E5")
            must_miss(f"E5.{par}.{s}.moved", st[par][s]["fit"]["chisq"], r["fit"]["chisq"] * (1 + 20e-6), "E5")
            must_miss(f"C5.{par}.{s}.rmsea_N", st[par][s]["fit"]["rmsea.scaled"],
                      r["rmsea_as_predeclared_with_N"]["rmsea.scaled"], "E4")
            x = max(r["params"], key=lambda q: abs(q["se"] - q["control_se_expected_bread"]))
            p = next(q for q in st[par][s]["parameters"] if (q["lhs"], q["op"], q["rhs"], q["group_label"]) ==
                     (x["lhs"], x["op"], x["rhs"], x["group"]))
            must_miss(f"C5.{par}.{s}.expected_bread", p["se"], x["control_se_expected_bread"], "E4")
            must_miss(f"E4.{par}.{s}.moved", p["est"], x["est"] + 20e-5, "E4")
        for k in _seq(app, "num_ordinal", par).values[I.KIND]["comparisons"]:
            naive = (st[par][k["restricted"]]["fit"]["chisq.scaled"] - st[par][k["unrestricted"]]["fit"]["chisq.scaled"])
            must_miss(f"C7.{par}.{k['restricted']}.naive", k["chisq_diff"], naive, "E6")
            d = o[par]["differences"][f"{k['restricted']}|{k['unrestricted']}"]
            must_miss(f"E6.{par}.{k['restricted']}.moved", k["chisq_diff"], d["statistic"] * (1 + 20e-5), "E6")
    wrong = o["control_unit_scales_residual_step"]
    strict = st["theta"]["residuals"]["fit"]
    must_miss("V171-10.unit_delta_scales.chisq", strict["chisq"], wrong["fit"]["chisq"], "E5")
    k = _seq(app, "num_ordinal", "theta").values[I.KIND]["comparisons"][-1]
    must_miss("V171-10.unit_delta_scales.difference", k["chisq_diff"], wrong["difference"]["statistic"], "E6")
    fm = app.measures("num_ordinal", scaling="unit_variance", **WLS)
    must_miss("C8.naive_scaled", fm["cfi.robust"], o["single"]["fit"]["cfi.scaled"], "E4")
