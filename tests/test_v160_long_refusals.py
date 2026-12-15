"""v1.6.0 workstream F - every L06-L08 refusal / flag id: typed id, visible reason and supported alternative, raised
before anything reaches R (adverse controls on the PF115 / PF116 data)."""
from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from statexplore.analysis import long_struct as LS
from statexplore.analysis import mixed_struct as MS
from statexplore.analysis import model_builder as MB
from statexplore.core.derive import FilterSpec
from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused, lookup
from statexplore.extensions import ws_long

F115 = Path(__file__).parent / "fixtures" / "v160" / "PF115_within_growth"
F116 = Path(__file__).parent / "fixtures" / "v160" / "PF116_covariance"
IDS = {"pid", "sid", "subj", "arm", "plant", "unit"}


def load(tmp_path, folder, name):
    p = tmp_path / name
    shutil.copyfile(folder / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in IDS else "continuous")
    return ds


def refused(rid, fn, *a, **k):
    with pytest.raises(Refused) as e:
        fn(*a, **k)
    assert e.value.rid == rid, e.value.text()
    assert e.value.reason and e.value.alternative and f"[{rid}]" in e.value.text()
    return e.value


def v(ds, m, **lo):
    return MS.validate(ds, m, MS.StructOptions(plots=False, long=lo))


def test_L06_L08_every_declared_id_has_reason_and_alternative():
    for rid, (reason, alt) in ws_long.REFUSALS.items():
        assert rid.split(".")[0] in ("l06", "l07", "l08") and reason and alt
        assert lookup(rid).alternative == alt


# ---- L06 ----

def _wb(tmp_path, **kw):
    ds = load(tmp_path, F115, "wb.csv")
    d = LS.make_wb_variables(ds, "x", "pid", confirmed=True)
    return ds, d


def test_L06_level2_not_constant_refused(tmp_path):
    ds, d = _wb(tmp_path)
    m = LS.wb_model("y", [d], covariates=["zbad"], subject="pid", level2=[("zbad", "pid")])
    e = refused("l06.l2_not_constant", v, ds, m)
    assert "3 level(s)" in e.detail
    ok = LS.wb_model("y", [d], covariates=["z"], subject="pid", level2=[("z", "pid")])
    v(ds, ok)                                                        # positive control: z is constant


def test_L09_level2_moderator_varying_in_interaction_refused(tmp_path):
    ds, d = _wb(tmp_path)
    m = LS.wb_model("y", [d], covariates=["zbad"], subject="pid", level2=[("zbad", "pid")])
    m = replace(m, fixed=m.fixed + (MB.term(MB.Tok(d["within"]), MB.Tok("zbad")),))
    refused("l09.l2_varies_within", v, ds, m)


def test_L06_recentered_subset_refused_never_recomputed(tmp_path):
    ds, d = _wb(tmp_path)
    m = LS.wb_model("y", [d], covariates=["z"], subject="pid")
    v(ds, m)
    before = ds.column(d["between"]).copy()
    ds.add_filter(FilterSpec.from_dict({"variable": "visit", "op": "<=", "value": 5}))
    e = refused("l06.wb.recentered_subset", v, ds, m)
    assert "d04.center.stale_sample" in e.detail
    assert ds.column(d["between"]).equals(before)                   # nothing recomputed


def test_L06_inconsistent_declarations_refused(tmp_path):
    ds, d = _wb(tmp_path)
    refused("l06.wb.inconsistent", v, ds, LS.wb_model("y", [dict(d, group="visit")], subject="pid"))
    refused("l06.wb.inconsistent", v, ds, LS.wb_model("y", [dict(d, within="x")], subject="pid"))
    refused("l06.wb.inconsistent", v, ds, LS.wb_model("y", [dict(d, between=d["within"])], subject="pid"))
    m = LS.wb_model("y", [d], subject="pid")
    refused("l06.wb.inconsistent", v, ds, replace(m, fixed=m.fixed[:1]))          # between not a main effect


def test_L06_components_in_interactions_flagged_conditional(tmp_path):
    ds, d = _wb(tmp_path)
    m = LS.wb_model("y", [d], covariates=["z"], subject="pid", level2=[("z", "pid")])
    m = replace(m, fixed=m.fixed + (MB.term(MB.Tok(d["within"]), MB.Tok("z")),))
    _, _, flags = v(ds, m)
    assert "l06.wb.conditional" in [f.rid for f in flags]


def test_L06_wb_variables_need_confirmation(tmp_path):
    ds = load(tmp_path, F115, "wb.csv")
    with pytest.raises(LS.LongInputError):
        LS.make_wb_variables(ds, "x", "pid")
    assert "x_within_pid" not in ds.variables


# ---- L07 ----

def _g(ds, **kw):
    base = dict(time="week", units="weeks", subject="sid", form="linear")
    return LS.build(ds, "score", **{**base, **kw})


def test_L07_duplicate_time_refused(tmp_path):
    ds = load(tmp_path, F115, "growth_dup.csv")
    e = refused("l07.duplicate_time", v, ds, _g(ds))
    assert "1 analysed row" in e.detail


@pytest.mark.parametrize("knot", [0.0, 10.0, 12.5, -1.0])
def test_L07_knot_outside_range_refused(tmp_path, knot):
    ds = load(tmp_path, F115, "growth.csv")
    refused("l07.knot_outside_range", v, ds, _g(ds, form="piecewise", knots=[knot]))


def test_L07_spline_boundary_must_enclose_data(tmp_path):
    ds = load(tmp_path, F115, "growth.csv")
    refused("l07.knot_outside_range", v, ds, _g(ds, form="ns", knots=[5.0], boundary=[1.0, 10.0]))


@pytest.mark.parametrize("lo", [{"times": [10.5]}, {"times": [-0.5]}, {"times": [2.0], "derivative_at": [11.0]},
                                {"times": [2.0], "profiles": [{"arm": "C"}]}])
def test_L07_extrapolation_refused(tmp_path, lo):
    ds = load(tmp_path, F115, "growth.csv")
    m = _g(ds, form="quadratic", by=["arm"])
    if "profiles" not in lo:
        lo = dict(lo, profiles=[{"arm": "A"}])
    refused("l07.extrapolation", v, ds, m, **lo)


def test_L07_time_undeclared_refused(tmp_path):
    ds = load(tmp_path, F115, "growth.csv")
    refused("l07.time.undeclared", v, ds, _g(ds, units=""))
    refused("l07.time.undeclared", LS.build, ds, "score", time="arm", units="x", subject="sid", origin=0.0)
    m = _g(ds)
    refused("l07.time.undeclared", v, ds, replace(m, fixed=m.fixed + (MB.term(MB.Tok("week")),)))
    refused("l07.time.undeclared", v, ds, replace(m, growth=dict(m.growth, origin=1.0)))   # tokens != declaration


def test_L07_incomplete_time_basis_refused(tmp_path):
    ds = load(tmp_path, F115, "growth.csv")
    m = _g(ds, form="quadratic")
    refused("l01.terms.hierarchy", v, ds, replace(m, fixed=m.fixed[:1]))


# ---- L08 ----

def _r(ds, structure, file="balanced", **kw):
    tcol = "week" if file == "balanced" else "time"
    base = dict(time=tcol, units="weeks", subject="subj", form="linear", random="none", residual=structure)
    return LS.build(ds, "y", **{**base, **kw})


def test_L08_ar1_on_irregular_times_refused_car1_offered(tmp_path):
    ds = load(tmp_path, F116, "irregular.csv")
    for s in ("ar1", "ar1h", "toep"):
        e = refused("l08.resid.ar1_irregular", v, ds, _r(ds, s, "irregular"))
        assert "continuous-time" in e.alternative
    v(ds, _r(ds, "car1", "irregular"))                               # the alternative validates


def test_L08_unstructured_sparse_and_sparse_occasion_refused(tmp_path):
    ds = load(tmp_path, F116, "sparse.csv")
    m = LS.build(ds, "y", time="occasion", units="visits", subject="subj", form="linear", random="none",
                 residual="us")
    e = refused("l08.resid.us_sparse", v, ds, m)
    assert "observed together in 3 subject" in e.detail
    refused("l08.resid.sparse_occasion", v, ds, replace(m, residual=dict(m.residual, structure="csh")))
    v(ds, replace(m, residual=dict(m.residual, structure="cs")))      # homogeneous structure validates


@pytest.mark.parametrize("s", ["cs", "csh", "toep", "us"])
def test_L08_unidentified_random_plus_residual_refused(tmp_path, s):
    ds = load(tmp_path, F116, "balanced.csv")
    refused("l08.resid.unidentified_combo", v, ds, _r(ds, s, random="intercept", inference="z"))


def test_L08_unverified_combinations_refused(tmp_path):
    ds = load(tmp_path, F116, "balanced.csv")
    refused("l08.resid.combo_unverified", v, ds, _r(ds, "ar1h", random="intercept", inference="z"))
    refused("l08.resid.combo_unverified", v, ds, _r(ds, "hetero", random="intercept", inference="z"))
    m = _r(ds, "ar1", random="intercept", inference="z")
    refused("l08.resid.combo_unverified", v, ds, replace(m, random=(MB.RandomBlock(("arm",)),)))
    refused("l08.resid.combo_unverified", v, ds, replace(m, residual=dict(m.residual, structure="arma")))


def test_L08_duplicate_time_refused(tmp_path):
    ds = load(tmp_path, F115, "growth_dup.csv")
    m = MB.StructuredModel(outcome="score", fixed=(MB.term(MB.Tok("week")),), method="REML",
                           inference="satterthwaite", residual={"structure": "cs", "subject": "sid", "time": "week"})
    refused("l08.resid.duplicate_time", v, ds, m)


def test_L08_schedule_never_from_row_order(tmp_path):
    ds = load(tmp_path, F116, "balanced.csv")
    m = _r(ds, "cs")
    refused("d03.time.row_order_inferred", v, ds, replace(m, growth=None, residual=dict(m.residual, time=None),
                                                         fixed=(MB.term(MB.Tok("arm")),)))


def test_L08_non_gaussian_and_df_unavailable_refused(tmp_path):
    ds = load(tmp_path, F116, "balanced.csv")
    refused("l08.resid.non_gaussian", LS.check, ds, replace(_r(ds, "cs"), family="binomial"))
    refused("l08.df.unavailable", v, ds, _r(ds, "ar1", random="intercept", inference="satterthwaite"))
    refused("l08.df.unavailable", v, ds, _r(ds, "hetero", inference="kenward_roger"))
    refused("l11.kr.ml", v, ds, _r(ds, "us", method="ML", inference="kenward_roger"))


def test_L08_nonlinear_generic_and_reml_refused(tmp_path):
    ds = load(tmp_path, F116, "asymp.csv")
    ok = LS.nonlinear_model("height", time="day", units="days", subject="plant")
    v(ds, ok)
    refused("l08.nonlinear.generic", v, ds, LS.nonlinear_model("height", time="day", units="days", subject="plant",
                                                               model="SSgompertz"))
    refused("l08.nonlinear.generic", v, ds, LS.nonlinear_model("height", time="day", units="days", subject="plant",
                                                               random=("Asym", "R0")))
    refused("l08.nonlinear.generic", v, ds, replace(ok, fixed=(MB.term(MB.Tok("day")),)))
    e = refused("l08.nonlinear.reml_unverified", v, ds, replace(ok, method="REML"))
    assert "1.008403" in e.detail


def test_L08_post_fit_options_refused_with_nlme_mmrm(tmp_path):
    ds = load(tmp_path, F116, "balanced.csv")
    m = _r(ds, "cs")
    for o in (dict(vpc=True), dict(influence=True), dict(predict=[{"week": 2.0, "arm": "A", "subj": None}]),
              dict(contrasts=[{"label": "x", "weights": {"col:(Intercept)": 1}}])):
        refused("l08.option.unsupported", MS.validate, ds, m, MS.StructOptions(plots=False, **o))


def test_L07_L08_structured_dict_round_trip_and_inherited_layout(tmp_path):
    ds = load(tmp_path, F116, "balanced.csv")
    m = _r(ds, "ar1", random="intercept", inference="z")
    d = m.to_dict()
    assert MB.StructuredModel.from_dict(d) == m and d["residual"]["structure"] == "ar1"
    plain = MB.parse_formula("y ~ week + (1 | subj)", set(ds.variables), method="REML", inference="z")
    assert not set(LS_FIELDS) & set(plain.to_dict())                  # stored layouts without F fields unchanged


LS_FIELDS = ("growth", "residual", "wb", "level2", "nonlinear")
