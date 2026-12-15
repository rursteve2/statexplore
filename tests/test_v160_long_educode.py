"""v1.6.0 T04 for workstream F: 'Your analysis in R' of the longitudinal routes (route mixed_longitudinal), generated
from the recorded result, exported with consent (edu_data.export, the GUI's function) and run in a FRESH ordinary
Rscript (pinned library; not the app worker). Its numbers must agree with the stored result at the REPLAY tier
(CONTRACTS.md 0.1: identical package calls on identical data; equality of the values written with 17 significant
digits). Inputs: PF127_long_teaching (teaching datasets; workspace and Analysis Builder paths), PF115 / PF116 data."""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests import v150_rcode_harness as H
from statexplore.analysis import long_struct as LS
from statexplore.analysis import mixed_struct as MS
from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
REPO = Path(__file__).resolve().parents[1]
PF127 = REPO / "tests" / "fixtures" / "v160" / "PF127_long_teaching" / "data"
F115 = REPO / "tests" / "fixtures" / "v160" / "PF115_within_growth"
F116 = REPO / "tests" / "fixtures" / "v160" / "PF116_covariance"
TOL = 0.0      # REPLAY: equality of the 17-significant-digit JSON values
IDS = {"pid", "sid", "subj", "arm", "plant", "unit"}


def _teach(tmp_path, ds_id):
    from statexplore.teaching_library.datasets import to_dataset

    return to_dataset(ds_id, tmp_path / ds_id)


def _fix(tmp_path, folder, name, binary=()):
    p = tmp_path / name
    shutil.copyfile(folder / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if (c in IDS or c in binary) else "continuous")
    return ds


def _tab(res, name, col):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)[col].to_numpy()


def _ws(r_session, ds, m, times=()):
    return MS.run(r_session, ds, m, MS.StructOptions(diagnostics=False, plots=False, long={"times": list(times)}))[0]


def _builder(r_session, ds, vars_, **opts):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    o = {"units": "u", "form": "linear", "origin": "", "knots": "", "random": "intercept", "residual": "none",
         "method": "REML", "inference": "satterthwaite", "times": "", "conf": 0.95, **opts}
    return run_analysis(r_session, ds, BY_KEY["mixed_longitudinal"], vars_, o)[0]


def case_growth_pw(r, tmp):
    ds = _teach(tmp, "ds.hip_mobility")
    return ds, _ws(r, ds, LS.build(ds, "mobility", time="week", units="weeks", subject="patient", form="piecewise",
                                   knots=[4.0], random="linear"), [0, 12])


def case_growth_ns_kr(r, tmp):
    ds = _fix(tmp, F115, "growth.csv")
    return ds, _ws(r, ds, LS.build(ds, "score", time="week", units="weeks", subject="sid", form="ns", knots=[3.0, 6.5],
                                   by=["arm"], inference="kenward_roger"))


def case_builder_pw(r, tmp):
    ds = _teach(tmp, "ds.hip_mobility")
    return ds, _builder(r, ds, {"outcome": ["mobility"], "time": ["week"], "subject": ["patient"]}, units="weeks",
                        form="piecewise", knots="4", random="linear", times="0; 12")


def case_wb(r, tmp):
    ds = _teach(tmp, "ds.typing_wb")
    d = LS.make_wb_variables(ds, "speed", "typist", confirmed=True)
    return ds, _ws(r, ds, LS.wb_model("errors", [d], covariates=["experience"], subject="typist",
                                      level2=[("experience", "typist")]))


def case_wb_glmm(r, tmp):
    ds = _fix(tmp, F115, "wb.csv", binary=("ybin",))
    d = LS.make_wb_variables(ds, "x", "pid", confirmed=True)
    return ds, _ws(r, ds, LS.wb_model("ybin", [dict(d, param="mundlak")], covariates=["z"], subject="pid", method="ML",
                                      inference="z", family="binomial", approximation="laplace"))


def case_mmrm_ar1_builder(r, tmp):
    ds = _teach(tmp, "ds.bp_visits")
    return ds, _builder(r, ds, {"outcome": ["sbp"], "time": ["month"], "subject": ["patient"], "by": ["arm"]},
                        units="months", random="none", residual="ar1", times="0; 5")


def _bal(tmp, st, **kw):
    ds = _fix(tmp, F116, "balanced.csv")
    return ds, LS.build(ds, "y", time="week", units="weeks", subject="subj", by=["arm"], random=kw.pop("random", "none"),
                        residual=st, **kw)


def case_mmrm_us_kr(r, tmp):
    ds, m = _bal(tmp, "us", inference="kenward_roger")
    return ds, _ws(r, ds, m)


def case_mmrm_csh_ml_z(r, tmp):
    ds, m = _bal(tmp, "csh", method="ML", inference="z")
    return ds, _ws(r, ds, m)


def case_mmrm_toep(r, tmp):
    ds, m = _bal(tmp, "toep")
    return ds, _ws(r, ds, m)


def case_mmrm_car1(r, tmp):
    ds = _fix(tmp, F116, "irregular.csv")
    return ds, _ws(r, ds, LS.build(ds, "y", time="time", units="months", subject="subj", by=["arm"], random="none",
                                   residual="car1"))


def case_gls_hetero(r, tmp):
    ds, m = _bal(tmp, "hetero", inference="z")
    return ds, _ws(r, ds, m)


def case_lme_ri_ar1(r, tmp):
    ds, m = _bal(tmp, "ar1", random="intercept", inference="z")
    return ds, _ws(r, ds, m)


def case_lme_rs_car1(r, tmp):
    ds = _fix(tmp, F116, "irregular.csv")
    return ds, _ws(r, ds, LS.build(ds, "y", time="time", units="months", subject="subj", random="linear",
                                   residual="car1", inference="z"))


def case_nlme_asymp(r, tmp):
    ds = _fix(tmp, F116, "asymp.csv")
    return ds, _ws(r, ds, LS.nonlinear_model("height", time="day", units="days", subject="plant"))


def case_nlme_logis(r, tmp):
    ds = _fix(tmp, F116, "logis.csv")
    return ds, _ws(r, ds, LS.nonlinear_model("size", time="day", units="days", subject="unit", model="SSlogis"))


LMER = {"beta": "lme4::fixef(fit)", "se": "ct[, \"Std. Error\"]", "ll": "as.numeric(logLik(fit))"}
CASES = {
    "lmer_piecewise_rs_workspace": (case_growth_pw, "lmer", LMER),
    "lmer_ns_by_kr_workspace": (case_growth_ns_kr, "lmer", LMER),
    "lmer_piecewise_builder": (case_builder_pw, "lmer", LMER),
    "lmer_within_between": (case_wb, "lmer", dict(LMER, wb="wb[, \"Estimate\"]")),
    "glmer_mundlak_laplace": (case_wb_glmm, "glmer", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))",
                                                     "wb": "wb[, \"estimate\"]"}),
    "mmrm_ar1_builder": (case_mmrm_ar1_builder, "mmrm", {"beta": "mmrm::component(fit, \"beta_est\")",
                                                        "se": "ct[, \"Std. Error\"]", "ll": "as.numeric(logLik(fit))",
                                                        "S": "as.numeric(mmrm::VarCorr(fit))"}),
    "mmrm_us_kr": (case_mmrm_us_kr, "mmrm", {"beta": "mmrm::component(fit, \"beta_est\")", "se": "ct[, \"Std. Error\"]",
                                            "ll": "as.numeric(logLik(fit))", "S": "as.numeric(mmrm::VarCorr(fit))"}),
    "mmrm_csh_ml_z": (case_mmrm_csh_ml_z, "mmrm", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))",
                                                  "S": "as.numeric(mmrm::VarCorr(fit))"}),
    "mmrm_toep": (case_mmrm_toep, "mmrm", {"beta": "mmrm::component(fit, \"beta_est\")", "se": "ct[, \"Std. Error\"]",
                                          "ll": "as.numeric(logLik(fit))", "S": "as.numeric(mmrm::VarCorr(fit))"}),
    "mmrm_car1_sp_exp": (case_mmrm_car1, "mmrm", {"beta": "mmrm::component(fit, \"beta_est\")",
                                                 "se": "ct[, \"Std. Error\"]", "ll": "as.numeric(logLik(fit))",
                                                 "car1": "{S <- as.matrix(mmrm::VarCorr(fit)); c(S[1, 1], S[1, 2] / S[1, 1])}"}),
    "gls_hetero": (case_gls_hetero, "gls", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))",
                                           "s2": "sigma(fit)^2"}),
    "lme_ri_ar1": (case_lme_ri_ar1, "lme", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))",
                                           "phi": "as.numeric(coef(fit$modelStruct$corStruct, unconstrained = FALSE))"}),
    "lme_rs_car1": (case_lme_rs_car1, "lme", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))",
                                             "phi": "as.numeric(coef(fit$modelStruct$corStruct, unconstrained = FALSE))"}),
    "nlme_ssasymp": (case_nlme_asymp, "nlme", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))"}),
    "nlme_sslogis": (case_nlme_logis, "nlme", {"beta": "est", "se": "se", "ll": "as.numeric(logLik(fit))"}),
}


def _app(res, eng, probes):
    out = {"beta": _tab(res, "Fixed effects", "estimate").astype(float),
           "se": _tab(res, "Fixed effects", "se").astype(float),
           "ll": _tab(res, "Model fit", "logLik").astype(float)}
    fv = res.values.get("fit") or {}
    if "S" in probes:                     # residual covariance matrix table (workspace and Analysis Builder results)
        t = next(t for t in res.tables if t.name == "Residual covariance matrix (by occasion)")
        df = pd.DataFrame(t.rows, columns=t.columns)
        out["S"] = df[[c for c in df.columns if c.startswith("occ") and c != "occasion"]].to_numpy(float).T.ravel()
    if "car1" in probes:
        out["car1"] = _tab(res, "Residual covariance structure", "estimate").astype(float)
    if "s2" in probes:
        out["s2"] = np.array([fv["sigma2"]])
    if "phi" in probes:
        out["phi"] = _tab(res, "Residual covariance structure", "estimate").astype(float)[1:]
    if "wb" in probes:
        t = pd.DataFrame(next(t for t in res.tables if t.name == "Within-between and contextual effects").rows,
                         columns=next(t for t in res.tables if t.name == "Within-between and contextual effects").columns)
        out["wb"] = t.set_index("contrast_id").loc[["wb1.within", "wb1.between", "wb1.contextual"], "estimate"] \
            .to_numpy(float)
    return out


@pytest.mark.parametrize("name", list(CASES))
def test_T04_long_route_agrees_in_fresh_R(name, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    fn, eng, probes = CASES[name]
    ds, res = fn(r_session, tmp_path)
    assert res.status.value in ("ok", "warning"), res.messages
    assert res.kind == "mixed_longitudinal" and _tab(res, "Model fit", "engine")[0] == eng
    edu = for_result(res)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == [], check(edu.code)
    assert "sx_B_" not in edu.code
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    run = H.run_fresh(folder, probes)
    assert run.returncode == 0, run.stderr[-3000:]
    app = _app(res, eng, probes)
    for k in probes:
        got = run.values[k]
        assert not isinstance(got, str), (k, got)
        g, w = np.asarray(got, float).ravel(), np.asarray(app[k], float).ravel()
        if k == "S" and eng == "mmrm" and g.size != w.size:
            pytest.fail(f"{name}: covariance size {g.size} vs {w.size}")
        assert g.shape == w.shape, (k, g, w)
        d = float(np.max(np.abs(g - w) / np.maximum(1.0, np.abs(w))))
        assert d <= TOL, (name, k, d, g, w)


def test_T04_long_route_statuses_and_content(r_session, tmp_path):
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes import routes

    assert routes()["mixed_longitudinal"].status == EXACT_EQUIVALENT
    ds, res = case_growth_pw(r_session, tmp_path)
    c = for_result(res).code
    assert "week_after_4 <- function(t) pmax(t - (4.0), 0)" in c and "week_lin(week)" in c
    assert "(1 + week_lin(week) | patient_grp)" in c and "REML = TRUE" in c
    ds, res = case_mmrm_car1(r_session, tmp_path)
    c = for_result(res).code
    assert "sp_exp(time_value | subject_f)" in c and "factr = 1e5" in c and "sort(unique(" in c
    ds, res = case_nlme_asymp(r_session, tmp_path)
    c = for_result(res).code
    assert "getInitial(" in c and "pnlsTol = ptol" in c and "random = Asym ~ 1 | subject_f" in c
