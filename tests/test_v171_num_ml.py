"""V171-06, V171-07 (ML / MLR part) and V171-08: the app's ML / MLR multigroup fits, FIML and listwise, against the
independent references of tools/oracle171 (protocol docs/v1.7.1/NUMERICAL_PROTOCOL.md, committed before the comparison)."""
from __future__ import annotations

import pytest

from statexplore.analysis.sem import invariance as I
from tests.v171_num_common import CONTINUOUS, EQUAL, Compare, app_session, must_miss, ref

pytestmark = pytest.mark.r
FIML = ("missing", "num_fiml", "num_fiml3")
STEP_KEYS = ("npar", "df", "chisq", "pvalue", "baseline.chisq", "baseline.df", "cfi", "tli", "rmsea", "srmr", "logl", "aic",
             "bic")                      # what the invariance step record carries; CI ends: test_..._rmsea_interval_ends
STEP_SCALED = ("chisq.scaled", "df.scaled", "pvalue.scaled", "chisq.scaling.factor", "cfi.scaled", "tli.scaled",
               "rmsea.scaled")


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    yield from app_session(tmp_path_factory, "num_ml")


def _steps(res):
    return {s["name"]: s for s in res.values[I.KIND]["steps"]}


@pytest.mark.parametrize("est", ["ML", "MLR"])
@pytest.mark.parametrize("data", FIML)
def test_V171_06_fiml_invariance_sequence(app, data, est):
    o, cmp = ref(f"ml_{data}"), Compare(f"V171-06.{data}.{est}")
    res = app.invariance(data, CONTINUOUS, estimator=est, missing="fiml")
    st = _steps(res)
    for s in CONTINUOUS:
        f = st[s]["fit"]
        cmp.measures(s, f, {k: o[s]["standard"][k] for k in STEP_KEYS}, "E2")
        if est == "MLR":
            cmp.measures(s, f, {k: o[s]["scaled"][k] for k in STEP_SCALED}, "E2")
        cmp.params(s, st[s]["parameters"], o[s]["params"], "se_ml" if est == "ML" else "se_mlr", "E1")
        cmp(f"{s}.nobs", st[s]["nobs"], o[s]["n_per_group"], "exact")
        cmp(f"{s}.interpretable", st[s]["interpretable"], True, "exact")
    for k in res.values[I.KIND]["comparisons"]:
        d, n = o["differences"][f"{k['restricted']}|{k['unrestricted']}"], k["restricted"]
        cmp(f"{n}.available", k["available"], True, "exact")
        cmp(f"{n}.df_diff", k["df_diff"], d["df"], "exact")
        cmp(f"{n}.diff", k["chisq_diff"], d["lr" if est == "ML" else "sb2001"], "E3")
        cmp(f"{n}.p", k["pvalue"], d["lr_p" if est == "ML" else "sb2001_p"], "E3")
        if est == "MLR":
            cmp(f"{n}.cd", k["recomputed"]["cd"], d["cd"], "E3")
    cmp.finish()


def _no_ci(d):
    return {k: v for k, v in d.items() if ".ci." not in k}


def _robust_case(app, cmp, data, tag, est, missing):
    """engine.fit, single group and the four equality steps: every standard, scaled and robust index."""
    o = ref(f"ml_{tag}")
    for s in ("single", *CONTINUOUS):
        opts = {} if s == "single" else {"group": "group", "group_equal": EQUAL[s]}
        res = app.fit(data, estimator=est, missing=missing, **opts)
        fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
        cmp.measures(s, fm, _no_ci(o[s]["standard"]), "E2")
        if est == "MLR":
            cmp.measures(s, fm, _no_ci(o[s]["scaled"]), "E2")
        cmp.measures(s, fm, _no_ci(o[s]["robust_mlr" if est == "MLR" else "robust_ml"]), "E2")
        cmp.params(s, res.values["sem"]["parameters"], o[s]["params"], "se_ml" if est == "ML" else "se_mlr", "E1")
    cmp.finish()


@pytest.mark.parametrize("data,tag", [("continuous", "continuous"), ("num_fiml", "num_fiml_listwise")])
def test_V171_07_robust_indices_complete_data_mlr(app, data, tag):
    _robust_case(app, Compare(f"V171-07.{tag}.MLR"), data, tag, "MLR", "listwise")


@pytest.mark.parametrize("est", ["ML", "MLR"])
@pytest.mark.parametrize("data", FIML)
def test_V171_07_08_scaled_test_and_robust_indices_with_fiml(app, data, est):
    _robust_case(app, Compare(f"V171-07-08.{data}.{est}.fiml"), data, data, est, "fiml")


NUM3 = pytest.mark.xfail(strict=True, raises=AssertionError, reason="OPEN DEVIATION NUM-3, owner decision OWN-171-11 (not a pass): lavaan's root "
                         "search leaves 9 RMSEA confidence limits up to 3.4e-6 relative from the reference (1e-6 required)")


@pytest.mark.parametrize("data,tag,missing,est", [
    ("continuous", "continuous", "listwise", "MLR"),
    pytest.param("num_fiml", "num_fiml_listwise", "listwise", "MLR", marks=NUM3),
    ("missing", "missing", "fiml", "ML"), ("missing", "missing", "fiml", "MLR"),
    ("num_fiml", "num_fiml", "fiml", "ML"), pytest.param("num_fiml", "num_fiml", "fiml", "MLR", marks=NUM3),
    ("num_fiml3", "num_fiml3", "fiml", "ML"), ("num_fiml3", "num_fiml3", "fiml", "MLR")])
def test_V171_06_07_08_rmsea_interval_ends(app, data, tag, missing, est):
    """90% CI ends of the standard, scaled and robust RMSEA. lavaan searches the noncentrality with uniroot's default
    tolerance (1.2e-4); where that is not enough for 1e-6 relative this test fails (WS_NUM_NOTES.md, finding NUM-3)."""
    o, cmp = ref(f"ml_{tag}"), Compare(f"V171-06-07-08.{tag}.{est}.rmsea_ci")
    for s in ("single", *CONTINUOUS):
        opts = {} if s == "single" else {"group": "group", "group_equal": EQUAL[s]}
        fm = app.measures(data, estimator=est, missing=missing, **opts)
        for part in ("standard", *(("scaled", "robust_mlr") if est == "MLR" else ("robust_ml",))):
            cmp.measures(s, fm, {k: v for k, v in o[s][part].items() if ".ci." in k}, "E2")
    cmp.finish(accepted=3.5)


def test_V171_06_07_08_negative_controls(app):
    """Section 5: a wrong convention or a value moved by 20 tolerances is rejected by the same tolerance."""
    o = ref("ml_num_fiml")
    seq = {e: app.invariance("num_fiml", CONTINUOUS, estimator=e, missing="fiml") for e in ("ML", "MLR")}
    st, ml = _steps(seq["MLR"]), _steps(seq["ML"])
    for s in CONTINUOUS:
        c, f = o["controls"][s], st[s]["fit"]
        for k in ("c_A1_expected", "c_h1_structured", "c_h1_trace_group_weighted"):
            must_miss(f"C2.{s}.{k}", f["chisq.scaling.factor"], c[k], "E2")
        must_miss(f"C1.{s}.equal_group_weights", f["chisq"], c["chisq_equal_group_weights"], "E2")
        first = o[s]["params"][0]
        p = next(q for q in ml[s]["parameters"] if (q["lhs"], q["op"], q["rhs"], q["group"]) ==
                 (first["lhs"], first["op"], first["rhs"], 1))
        must_miss(f"C1.{s}.listwise_estimate", p["est"], c["listwise_first_estimate"], "E1")
        must_miss(f"C1.{s}.h1_information_se", p["se"], c["se_h1_information_first"], "E1")
        fm = app.measures("num_fiml", estimator="MLR", missing="fiml", group="group", group_equal=EQUAL[s])
        must_miss(f"C4.{s}.naive_scaled", fm["cfi.robust"], o[s]["scaled"]["cfi.scaled"], "E2")
        must_miss(f"C4.{s}.V6_for_V3", fm["cfi.robust"], c["cfi_naive_V6_for_V3"], "E2")
        must_miss(f"C4.{s}.T_for_T_C", fm["cfi.robust"], c["cfi_T_instead_of_T_C"], "E2")
        must_miss(f"E1.{s}.moved", p["est"], first["est"] + 20e-6, "E1")
        must_miss(f"E2.{s}.moved", f["chisq"], o[s]["standard"]["chisq"] * (1 + 20e-6), "E2")
    for k in seq["MLR"].values[I.KIND]["comparisons"]:
        d = o["differences"][f"{k['restricted']}|{k['unrestricted']}"]
        must_miss(f"LR.{k['restricted']}.naive", k["chisq_diff"], d["control_naive_scaled_difference"], "E3")
        must_miss(f"E3.{k['restricted']}.moved", k["chisq_diff"], d["sb2001"] + 20e-6 * max(1, d["sb2001"]), "E3")
