"""v1.7.0 path analysis, latent SEM and mediation (workstream path; tracker C05, C06, C08).

References: the exact rational values and the independent NumPy/SciPy ML references of workstream oracle
(tests/fixtures/v170/oracle/c05_paths.json, c06_latent_mediation.json, d04_group_structural.json; never lavaan).
Tolerances (docs/v1.7.0/PLAN.md, predeclared): algebra 1e-10; lavaan vs oracle estimates and SEs 1e-6; fit statistics
1e-6 relative. Variant (PLAN "Predeclared reference variants"): ML with information = "observed" -> compared with the
oracle's `se_observed` only.
"""
from __future__ import annotations

import copy
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

from statexplore.analysis.sem import Param, SemModel, SemOptions, SemRefused, emit, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import mediation as MED
from statexplore.analysis.sem import paths as P
from statexplore.analysis.sem import state as S
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
ORACLE_IN = ROOT / "tests" / "fixtures" / "v170" / "inputs_oracle"
ORACLE = ROOT / "tests" / "fixtures" / "v170" / "oracle"
TOL_EST = 1e-6
TOL_ALG = 1e-10
LAT4 = {"X": ("x1", "x2", "x3"), "M1": ("m1", "m2", "m3"), "M2": ("w1", "w2", "w3"), "Y": ("y1", "y2", "y3")}
C05_SYNTAX = "m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + a*b"


def _oracle(name: str) -> dict:
    return json.loads((ORACLE / name).read_text(encoding="utf-8"))


class NoR:
    def run(self, *a, **k):
        raise AssertionError("R must not run for a refused model")


# ---- route definition and recursive checks (no R) -------------------------------------------------------------------

def test_PATH_roles_of_a_full_latent_sem():
    m = parse("F =~ f1 + f2 + f3\nG =~ g1 + g2 + g3\nG ~ F + z\ny1 ~ G + z\ny2 ~ G\ny1 ~~ y2\nF ~~ z")
    r = P.roles(m)
    assert r["observed_predictors"] == ["z"] and r["latent_predictors"] == ["F"]
    assert r["mediators"] == ["G"] and r["endogenous_constructs"] == ["G"]
    assert r["outcomes"] == ["y1", "y2"]                                       # multiple outcomes
    assert r["covariances"] == ["y1 ~~ y2", "F ~~ z"] and r["recursive"] is True
    assert r["measurement"] == {"F": ["f1", "f2", "f3"], "G": ["g1", "g2", "g3"]}


ALLOWED = [
    "m1 ~ x\nm2 ~ x\ny ~ m1 + m2 + x\nm1 ~~ m2",                             # residuals of parallel mediators
    "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nB ~ A\na1 ~~ b1",                  # indicator residuals
    "y ~ x1 + x2\nx1 ~~ x2",                                                  # exogenous covariates
]
NONRECURSIVE = [
    ("m ~ x\ny ~ m\ny ~~ m", "sem.paths.disturbance_on_path"),               # bow on a direct path
    ("m ~ x\ny ~ m\nx ~~ y", "sem.paths.disturbance_on_path"),               # covariance along x -> m -> y
    ("A =~ a1 + a2 + a3\nA ~~ a1", "sem.paths.disturbance_on_path"),
    ("y ~ m\nm ~ y", "sem.model.nonrecursive"),                               # feedback loop (foundation)
    ("y ~ m\nm ~ x\nx ~ y", "sem.model.nonrecursive"),
]


@pytest.mark.parametrize("text", ALLOWED)
def test_PATH_recursive_models_with_covariances_are_accepted(text):
    assert parse(text).validate()


@pytest.mark.parametrize("text,rid", NONRECURSIVE)
def test_PATH_nonrecursive_models_are_refused(text, rid):
    with pytest.raises(SemRefused) as e:
        parse(text)
    assert e.value.rid == rid and e.value.alternative


def test_PATH_nonrecursive_refusal_runs_no_r_and_keeps_slot():
    slot = S.SemSlot(parse("m ~ x\ny ~ m"))
    before = slot.model
    with pytest.raises(SemRefused):
        slot.edit_syntax("m ~ x\ny ~ m\ny ~~ m")
    assert slot.model is before
    bad = SemModel((Param("~", "m", "x"), Param("~", "y", "m"), Param("~~", "y", "m")))      # builder, unvalidated
    res, _ = E.fit(NoR(), import_file(INPUTS / "paths.csv"), bad)
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.paths.disturbance_on_path"


# ---- mediation builder and expression algebra (no R) ------------------------------------------------------------------

def test_MED_parallel_and_serial_definitions():
    par = MED.build(MED.MediationSpec("x", ("m1", "m2"), "y", covariates=("z",), mediator_covariances=True))
    assert emit(par) == ("m1 ~ med_a1*x + z\nm2 ~ med_a2*x + z\ny ~ med_b1*m1 + med_b2*m2 + med_c*x + z\n"
                         "m1 ~~ m2\nind_1 := med_a1 * med_b1\nind_2 := med_a2 * med_b2\n"
                         "ind_total := ind_1 + ind_2\ndirect := med_c\ntotal := direct + ind_total\n")
    ser = MED.MediationSpec("x", ("m1", "m2", "m3"), "y", serial=True)
    assert MED.indirect_paths(ser) == [(1,), (2,), (3,), (1, 2), (1, 3), (2, 3), (1, 2, 3)]
    m = MED.build(ser)
    d = {x.name: x.expr for x in m.defined}
    assert d["ind_1_2_3"] == "med_a1 * med_d1_2 * med_d2_3 * med_b3"
    assert d["ind_total"] == " + ".join(f"ind_{'_'.join(map(str, s))}" for s in MED.indirect_paths(ser))
    assert m.meta["mediation"]["serial"] is True and parse(emit(m)) == m      # auditable, round-trips


@pytest.mark.parametrize("spec", [
    MED.MediationSpec("x", (), "y"), MED.MediationSpec("x", ("x",), "y"), MED.MediationSpec("x", ("m",), "m"),
    MED.MediationSpec("x", ("m",), "y", covariates=("m",)),
    MED.MediationSpec("x", ("m1", "m2"), "y", serial=True, mediator_covariances=True)])
def test_MED_bad_specs_are_refused(spec):
    with pytest.raises(SemRefused) as e:
        MED.build(spec)
    assert e.value.rid == "sem.mediation.bad_spec"


def test_MED_expression_evaluation_and_kinds():
    v = {"a": 2.0, "b": 3.0, "c": 0.5}
    assert MED.evaluate("-a^2", v) == -4.0 and MED.evaluate("2^3^2", v) == 512.0           # R precedence
    assert MED.evaluate("(a + b) * c - a / 4", v) == 2.0
    kinds: dict[str, str] = {}
    for name, expr, kind in [("i1", "a*b", "indirect"), ("i2", "a*c", "indirect"), ("d", "c", "direct"),
                             ("it", "i1 + i2", "indirect_total"), ("t", "d + it", "total"),
                             ("q", "a/b", "other"), ("k", "2*a", "other")]:
        kinds[name] = MED.classify(expr, {"a", "b", "c"}, kinds)
        assert kinds[name] == kind, name


def test_MED_verification_detects_a_wrong_defined_value():
    """Negative control: the product / sum check is not vacuous (a defined value off by 1e-8 fails)."""
    from statexplore.analysis.sem.binding import bind

    ds, tc = _paths_ds()
    b = bind(parse(C05_SYNTAX, SemOptions(treat_continuous=tc)), ds)
    ctx = E.Ctx(b, None)
    t = b.names.to_r
    raw = {"name": [t["ind"], t["tot"]], "expr": ["", ""], "est": [0.2, 0.3 + 1e-8], "se": [0.07, 0.12],
           "z": [1, 1], "pvalue": [0.1, 0.1], "ci_lower": [0, 0], "ci_upper": [1, 1], "std_all": [0.1, 0.2],
           "label": [t["a"], t["b"], t["cp"]], "label_op": ["~", "~", "~"], "label_est": [0.5, 0.4, 0.1],
           "reg_lhs": [], "reg_rhs": [], "reg_est": [], "reg_group": []}
    out = MED._effects_parse(raw, ctx)
    ok = {r["name"]: r["verified"] for r in out["effects"]}
    assert ok == {"ind": True, "tot": False} and out["verified"] is False


# ---- C08: latent interaction refused (syntax and imported models); nothing fitted --------------------------------------

INTERACTION_TEXT = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A + B + A:B\n"


@pytest.mark.parametrize("name", ["A:B", "A*B", "A XWITH B", "B : A"])
def test_C08_imported_latent_interaction_is_refused_and_source_preserved(name):
    src = parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\ny ~ A + B").to_dict()
    src["params"].append({"op": "~", "lhs": "y", "rhs": name, "value": None, "label": None, "start": None})
    src.pop("model_hash")
    frozen = copy.deepcopy(src)
    with pytest.raises(SemRefused) as e:
        SemModel.from_dict(src).validate()
    assert e.value.rid == "sem.model.latent_interaction"
    assert "deferred" in e.value.reason and "no reduced model" in e.value.reason
    assert src == frozen                                                       # the imported model is not altered
    payload = {"schema": S.STORE_SCHEMA, "models": [{"schema": S.SLOT_SCHEMA, "id": "s1", "name": "M",
                                                     "model": src, "fitted": None, "undo": []}]}
    with pytest.raises(SemRefused) as e2:
        S.SemStore.from_payload(payload)                                        # a project with it is refused whole
    assert e2.value.rid == "sem.model.latent_interaction" and src == frozen
    # the engine never fits it, and the refused result carries the source model unchanged (no reduced model)
    unvalidated = SemModel.from_dict(src)
    res, _ = E.fit(NoR(), import_file(INPUTS / "continuous.csv"), unvalidated)
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.model.latent_interaction"
    assert res.values["sem"]["model"]["params"] == frozen["params"] and "parameters" not in res.values["sem"]


def test_C08_syntax_interaction_keeps_previous_model_and_text():
    slot = S.SemSlot(parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nB ~ A"))
    before = slot.model
    with pytest.raises(SemRefused) as e:
        slot.edit_syntax(INTERACTION_TEXT)
    assert e.value.rid == "sem.model.latent_interaction" and slot.model is before
    assert e.value.text().count("NOT fitted") == 1


def test_C08_negative_control_product_name_without_factor_is_not_called_latent():
    """A stored name with ':' that involves no factor is a (possibly odd) variable name, not a latent interaction:
    it is resolved against the dataset (unknown here) instead of being mislabelled."""
    m = SemModel.from_dict({**{k: v for k, v in parse("y ~ x").to_dict().items() if k != "model_hash"},
                            "params": [{"op": "~", "lhs": "y", "rhs": "x1:x2", "value": None, "label": None,
                                        "start": None}]})
    m.validate()
    res, _ = E.fit(NoR(), import_file(INPUTS / "paths.csv"), m)
    assert res.values["refusal"]["id"] == "sem.model.unknown_name"


# ---- R: C05 observed mediation on paths.csv ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def r_sess(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    w = RWorker()
    w.start()
    try:
        yield RSession(w, tmp_path_factory.mktemp("sem_path"))
    finally:
        w.stop()


def _paths_ds():
    ds = import_file(INPUTS / "paths.csv")
    return ds, tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)


@pytest.fixture(scope="module")
def c05(r_sess):
    ds, tc = _paths_ds()
    res, _ = E.fit(r_sess, ds, parse(C05_SYNTAX, SemOptions(treat_continuous=tc)))
    assert res.status.value == "ok", res.messages
    return res


def _ps(c):
    return {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"]}


@pytest.mark.r
def test_C05_algebra_products_and_sums_exact(c05):
    o = _oracle("c05_paths.json")
    ex = {k: Fraction(v) for k, v in o["exact_rational"].items()}
    assert ex["a"] * ex["b"] == ex["indirect"] and ex["direct"] + ex["indirect"] == ex["total_c_plus_ab"]
    c = c05.values["sem"]
    ps = _ps(c)
    a, b, cp = ps[("m", "~", "x")]["est"], ps[("y", "~", "m")]["est"], ps[("y", "~", "x")]["est"]
    ind, tot = ps[("ind", ":=", "a*b")]["est"], ps[("tot", ":=", "cp+a*b")]["est"]
    assert abs(ind - a * b) <= TOL_ALG and abs(tot - (cp + a * b)) <= TOL_ALG     # app defined = product / sum
    eff = c["blocks"]["defined_effects"]
    assert eff["verified"] is True and eff["tolerance"] == TOL_ALG
    assert {r["name"]: r["kind"] for r in eff["effects"]} == {"ind": "indirect", "tot": "total"}
    assert all(r["abs_diff"] <= TOL_ALG for r in eff["effects"])


@pytest.mark.r
def test_C05_fitted_values_and_ml_se_vs_oracle(c05):
    o = _oracle("c05_paths.json")
    ps = _ps(c05.values["sem"])
    exact = o["exact_float"]
    for key, name in [(("m", "~", "x"), "a"), (("y", "~", "m"), "b"), (("y", "~", "x"), "direct"),
                      (("ind", ":=", "a*b"), "indirect"), (("tot", ":=", "cp+a*b"), "total_c_plus_ab")]:
        assert abs(ps[key]["est"] - exact[name]) <= TOL_EST, (key, ps[key]["est"])
    se2 = {k: float(Fraction(v)) for k, v in o["exact_more"]["ml_se_squared_exact"].items()}
    for key, name in [(("m", "~", "x"), "a"), (("y", "~", "m"), "b"), (("y", "~", "x"), "c")]:
        assert abs(ps[key]["se"] - math.sqrt(se2[name])) <= TOL_EST, key
    n = 0
    for p in o["ml"]["parameters"]:                                           # every oracle parameter (observed SE)
        k = _key(p["cells"][0]["lavaan"])
        if k is None or ps[k]["free"] == 0:
            continue                                     # intercepts; var(x) (fixed.x: not free, see oracle notes)
        assert abs(ps[k]["est"] - p["est"]) <= TOL_EST and abs(ps[k]["se"] - p["se_observed"]) <= TOL_EST, k
        n += 1
    assert n == 5
    # Sobel (first-order delta) SE of a*b from the app's SEs, and the app's delta SE, vs the oracle 41/8000
    a, b = ps[("m", "~", "x")], ps[("y", "~", "m")]
    sobel = math.sqrt(b["est"] ** 2 * a["se"] ** 2 + a["est"] ** 2 * b["se"] ** 2)
    assert abs(sobel - o["sobel_se_indirect_expected"]) <= TOL_EST
    assert abs(sobel - math.sqrt(41 / 8000)) <= TOL_EST
    assert abs(ps[("ind", ":=", "a*b")]["se"] - o["ml"]["defined"]["indirect"]["se_observed"]) <= TOL_EST
    assert abs(ps[("tot", ":=", "cp+a*b")]["se"] - o["ml"]["defined"]["total"]["se_observed"]) <= TOL_EST
    assert c05.values["sem"]["lavaan_options"]["information"][0] == "observed"


@pytest.mark.r
def test_C05_saturated_caveat_scale_and_language(c05):
    c = c05.values["sem"]
    s = c["blocks"]["path_summary"]
    assert c["fit"]["df"] == 0 and s["saturated"] is True
    assert P.SATURATED_CAVEAT in s["notes"] and "cannot demonstrate theoretical validity" in P.SATURATED_CAVEAT
    assert P.CAUSAL_CAVEAT in s["notes"] and "not proof of causation" in P.CAUSAL_CAVEAT
    eff = c["blocks"]["defined_effects"]
    assert eff["scale"].startswith("Unstandardized") and "std_all" in eff["scale"]
    assert "delta method" in eff["uncertainty"]
    tabs = {t.name: t for t in c05.tables}
    assert {"Path model", "Defined effects"} <= set(tabs)
    assert "cannot demonstrate theoretical validity" in tabs["Path model"].notes
    # language: every mention of causation in the shown texts is the disclaimer
    for text in [t.notes for t in c05.tables] + s["notes"] + eff["notes"]:
        low = text.lower()
        for i in range(len(low)):
            if low.startswith("caus", i):
                assert "not proof of caus" in low[max(0, i - 20): i + 10], text


@pytest.mark.r
def test_C05_negative_control_overidentified_model_has_no_saturation_caveat(r_sess):
    ds, tc = _paths_ds()
    res, _ = E.fit(r_sess, ds, parse("m ~ a*x\ny ~ b*m\nind := a*b", SemOptions(treat_continuous=tc)))
    s = res.values["sem"]["blocks"]["path_summary"]
    assert res.values["sem"]["fit"]["df"] == 1 and s["saturated"] is False and P.SATURATED_CAVEAT not in s["notes"]


# ---- R: C06 latent mediation (oracle datasets) -------------------------------------------------------------------------

def _key(lav: str) -> tuple[str, str, str] | None:
    for op in ("=~", "~~", "~1", "~"):
        if op in lav:
            lhs, rhs = (x.strip() for x in lav.split(op, 1))
            return None if op == "~1" else (lhs, op, rhs)
    raise AssertionError(lav)


C06 = [  # (oracle variant, dataset, spec kwargs, app defined name -> oracle defined name)
    ("parallel_lavaan_default", "c06_parallel.csv", {},
     {"ind_1": "ind_M1", "ind_2": "ind_M2", "ind_total": "indirect_total", "total": "total"}),
    ("parallel_with_M1_M2_residual_cov", "c06_parallel.csv", {"mediator_covariances": True},
     {"ind_1": "ind_M1", "ind_2": "ind_M2", "ind_total": "indirect_total", "total": "total"}),
    ("serial_lavaan_default", "c06_serial.csv", {"serial": True},
     {"ind_1": "ind_M1", "ind_2": "ind_M2", "ind_1_2": "ind_serial", "ind_total": "indirect_total", "total": "total"}),
]


@pytest.fixture(scope="module")
def c06_fits(r_sess):
    out = {}
    for variant, data, kw, _names in C06:
        m = MED.build(MED.MediationSpec("X", ("M1", "M2"), "Y", measurement=LAT4, **kw))
        res, _ = E.fit(r_sess, import_file(ORACLE_IN / data), m)
        out[variant] = res
    return out


@pytest.mark.r
@pytest.mark.parametrize("variant,data,kw,names", C06, ids=[c[0] for c in C06])
def test_C06_latent_mediation_vs_oracle(c06_fits, variant, data, kw, names):
    o = _oracle("c06_latent_mediation.json")[variant]
    res = c06_fits[variant]
    assert res.status.value == "ok", res.messages
    c = res.values["sem"]
    ps = _ps(c)
    n = 0
    for p in o["parameters"]:
        k = _key(p["cells"][0]["lavaan"])
        if k is None:
            continue                                     # intercepts (saturated; lavaan meanstructure = FALSE)
        if k not in ps and k[1] == "~~":
            k = (k[2], k[1], k[0])
        q = ps[k]
        assert abs(q["est"] - p["est"]) <= TOL_EST, (k, q["est"], p["est"])
        assert abs(q["se"] - p["se_observed"]) <= TOL_EST, (k, q["se"], p["se_observed"])
        n += 1
    assert n == len([p for p in o["parameters"] if "~1" not in p["cells"][0]["lavaan"]])
    assert abs(c["fit"]["chisq"] - o["chisq"]) <= TOL_EST * max(1, o["chisq"]) and c["fit"]["df"] == o["df"]
    eff = c["blocks"]["defined_effects"]
    by = {r["name"]: r for r in eff["effects"]}
    for app, orc in names.items():
        ref = o["defined"][orc]
        assert abs(by[app]["est"] - ref["est"]) <= TOL_EST, app
        assert abs(by[app]["se"] - ref["se_observed"]) <= TOL_EST, (app, by[app]["se"], ref["se_observed"])
    assert eff["verified"] is True and all(r["abs_diff"] <= TOL_ALG for r in eff["effects"])
    assert eff["reduced_form_total"]["verified"] is True
    assert abs(eff["reduced_form_total"]["value"] - by["total"]["est"]) <= TOL_ALG
    assert "marker indicator" in eff["scale"]
    r = c["blocks"]["path_summary"]["roles"]
    assert r["latent_predictors"] == ["X"] and r["endogenous_constructs"] == ["M1", "M2", "Y"]
    assert c["blocks"]["path_summary"]["saturated"] is False


@pytest.mark.r
def test_C06_negative_control_expected_information_variant_differs(c06_fits):
    """The comparison is sensitive to the predeclared variant: the oracle's expected-information delta SE of ind_M1
    differs from the app (observed information) by far more than the tolerance."""
    o = _oracle("c06_latent_mediation.json")["parallel_lavaan_default"]["defined"]["ind_M1"]
    app = {r["name"]: r for r in c06_fits["parallel_lavaan_default"].values["sem"]["blocks"]["defined_effects"]
           ["effects"]}["ind_1"]["se"]
    assert abs(app - o["se_expected"]) > 100 * TOL_EST


# ---- C08: other routes remain available after a refused interaction --------------------------------------------------

@pytest.mark.r
def test_C08_latent_mediation_and_group_comparison_remain_available(r_sess):
    slot = S.SemSlot(MED.build(MED.MediationSpec("X", ("M1", "M2"), "Y", measurement=LAT4)))
    with pytest.raises(SemRefused) as e:
        slot.edit_syntax(INTERACTION_TEXT.replace("a", "x").replace("b", "m"))
    assert e.value.rid == "sem.model.latent_interaction"       # v170/integ (review C P4-2): the id, not any refusal
    ds = import_file(ORACLE_IN / "c06_parallel.csv")
    res, _ = E.fit(r_sess, ds, slot.model)                                    # the kept model still fits
    assert res.status.value == "ok" and slot.record_fit(res, ds)
    assert res.values["sem"]["blocks"]["defined_effects"]["verified"] is True
    o = _oracle("d04_group_structural.json")["beta_free"]
    g = import_file(ORACLE_IN / "d04_groups.csv")
    mg = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X", SemOptions(group="group", group_equal=("loadings",)))
    res2, _ = E.fit(r_sess, g, mg)
    assert res2.status.value == "ok", res2.messages
    assert abs(res2.values["sem"]["fit"]["chisq"] - o["chisq"]) <= TOL_EST * o["chisq"]
    assert res2.values["sem"]["fit"]["df"] == o["df"]
