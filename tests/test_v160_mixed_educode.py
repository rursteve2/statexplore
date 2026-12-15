"""v1.6.0 T04 for workstream E: 'Your analysis in R' of the structured mixed models (route mixed_structured), generated
from the recorded result, exported with consent (edu_data.export, the GUI's function) and run in a FRESH ordinary
Rscript (pinned library + the approved v1.6.0 addition library for GLMMadaptive; not the app worker). Its numbers must
agree with the stored result at the REPLAY tier (CONTRACTS.md 0.1: identical package calls on identical data, equality
of the values written with 17 significant digits); the assertion message reports the maximum difference.
Inputs: PF127 (teaching datasets, workspace and Analysis Builder paths) and PF114 (GLMM fixture data)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests import v150_rcode_harness as H
from statexplore.analysis import mixed as MX
from statexplore.analysis import mixed_struct as MS
from statexplore.analysis import model_builder as MB
from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
REPO = Path(__file__).resolve().parents[1]
PF127 = REPO / "tests" / "fixtures" / "v160" / "PF127_mixed_teaching" / "data"
PF114 = REPO / "tests" / "fixtures" / "v160" / "PF114_glmm"
LIB_V160 = (REPO / "r" / "library_v160").as_posix()
TOL = 0.0      # REPLAY: equality of the 17-significant-digit JSON values
GL = dict(method="ML", inference="z")

# probes: R expression in the exported script's environment -> app value(s)
UT = "function(g) g[upper.tri(g, diag = TRUE)]"
LMER_PROBES = {"beta": "lme4::fixef(fit)", "se": "ct[, \"Std. Error\"]",
               "vc": f"sort(c(unlist(lapply(lme4::VarCorr(fit), {UT})), sigma(fit)^2))",
               "ll": "as.numeric(logLik(fit))"}
GLMER_PROBES = {"beta": "est", "se": "se", "vc": f"sort(unlist(lapply(lme4::VarCorr(fit), {UT})))",
                "ll": "as.numeric(logLik(fit))"}
GA_PROBES = {"beta": "est", "se": "se", "vc": "sort(fit$D[upper.tri(fit$D, diag = TRUE)])",
             "ll": "as.numeric(logLik(fit))"}
CLMM_PROBES = {"beta": "fit$beta", "alpha": "fit$alpha", "ll": "as.numeric(logLik(fit))"}


def _ds(tmp_path, path, ordinal=()):
    """PF127 data through the teaching dictionary (to_dataset); PF114 data with numeric columns continuous except the
    grouping factor g (as tests/test_v160_mixed_builder.load)."""
    if path.parent == PF127:
        from statexplore.teaching_library.datasets import to_dataset

        return to_dataset(path.stem, tmp_path / path.stem)
    df = pd.read_csv(path)
    p = tmp_path / path.name
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for c in df.columns:
        ds.set_variable_field(c, "measure", "ordinal" if c in ordinal else "nominal" if c == "g" else "continuous")
    return ds


def _tab(res, name, col):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)[col].to_numpy()


def _app(res, eng, family):
    """App values from the stored result TABLES (same for the workspace and the Analysis Builder paths)."""
    out = {"beta": _tab(res, "Fixed effects", "estimate").astype(float),
           "ll": _tab(res, "Model fit", "logLik").astype(float)}
    if eng == "clmm":
        out["alpha"] = _tab(res, "Thresholds", "estimate").astype(float)
        return out
    out["se"] = _tab(res, "Fixed effects", "se").astype(float)
    out["vc"] = np.sort(_tab(res, "Random effects (variance components)", "variance_or_cov").astype(float))
    if family == "nb2":
        out["phi"] = _tab(res, "Model fit", "nb2_theta").astype(float)
    elif family == "gamma":
        out["phi"] = _tab(res, "Model fit", "gamma_shape").astype(float)
    return out


def _workspace(r_session, ds, formula, **kw):
    m = MB.parse_formula(formula, set(ds.variables), **kw)
    return MS.run(r_session, ds, MX.MixedSpec.from_model(m), MS.StructOptions(diagnostics=False))[0]


def _builder(r_session, ds, outcome, terms, **opts):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    o = {"formula": terms, "crossed": "", "link": "", "nagq": 15, **opts}
    return run_analysis(r_session, ds, BY_KEY["mixed_structured"], {"outcome": [outcome]}, o)[0]


CASES = [   # (id, data, loader kwargs, path, outcome / formula, fit kwargs, engine)
    ("lmer_nested_slope_reml_satt", PF127 / "ds.pain_wards_long.csv", {}, "workspace",
     "pain ~ week * arm + (1 | ward) + (1 + week | ward:patient)", dict(method="REML", inference="satterthwaite"),
     "lmer"),
    ("lmer_nested_kr_builder", PF127 / "ds.pain_wards_long.csv", {}, "builder",
     ("pain", "week * arm + (1 | ward/patient)"), dict(family="gaussian", method="REML", inference="kenward_roger",
                                                        approximation="laplace"), "lmer"),
    ("lmer_ml_z_independent_slope", PF127 / "ds.pain_wards_long.csv", {}, "workspace",
     "pain ~ week + arm + (1 + week || ward:patient)", dict(method="ML", inference="z"), "lmer"),
    ("glmer_pois_offset_laplace_builder", PF127 / "ds.falls_wards.csv", {}, "builder",
     ("falls", "programme + staffing + offset(log(patient_days)) + (1 | ward)"),
     dict(family="poisson", method="ML", inference="z", approximation="laplace"), "glmer"),
    ("glmer_pois_aghq_scalar", PF114 / "pois_ri.csv", {}, "workspace", "y ~ x + (1 | g) + offset(log(e))",
     dict(family="poisson", approximation="aghq", **GL), "glmer"),
    ("glmer_bin_probit", PF114 / "bin_probit.csv", {}, "workspace", "y ~ x + (1 | g)",
     dict(family="binomial", link="probit", approximation="laplace", **GL), "glmer"),
    ("glmer_bin_trials_aghq", PF114 / "bin_trials.csv", {}, "workspace", "cbind(k, n - k) ~ x + (1 | g)",
     dict(family="binomial", approximation="aghq", **GL), "glmer"),
    ("glmer_nb_laplace", PF114 / "nb2_ri.csv", {}, "workspace", "y ~ x + (1 | g) + offset(log(e))",
     dict(family="nb2", approximation="laplace", **GL), "glmer.nb"),
    ("glmmadaptive_pois_rs", PF114 / "pois_rs.csv", {}, "workspace", "y ~ x + (1 + x | g)",
     dict(family="poisson", approximation="aghq", **GL), "GLMMadaptive"),
    ("glmmadaptive_nb2_ri", PF114 / "nb2_ri.csv", {}, "workspace", "y ~ x + (1 | g) + offset(log(e))",
     dict(family="nb2", approximation="aghq", **GL), "GLMMadaptive"),
    ("glmmadaptive_gamma_ri", PF114 / "gamma_ri.csv", {}, "workspace", "y ~ x + (1 | g)",
     dict(family="gamma", approximation="aghq", **GL), "GLMMadaptive"),
    ("clmm_logit_rs", PF114 / "ordinal.csv", {"ordinal": ("y",)}, "workspace", "y ~ x + (1 + x | g)",
     dict(family="ordinal", link="logit", approximation="laplace", **GL), "clmm"),
]
PROBES = {"lmer": LMER_PROBES, "glmer": GLMER_PROBES, "glmer.nb": dict(GLMER_PROBES,
          phi="lme4::getME(fit, \"glmer.nb.theta\")"), "GLMMadaptive": GA_PROBES, "clmm": CLMM_PROBES}


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_T04_mixed_structured_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    name, path, lk, how, spec, kw, eng = case
    ds = _ds(tmp_path, path, **lk)
    res = _workspace(r_session, ds, spec, **kw) if how == "workspace" else _builder(r_session, ds, *spec, **kw)
    assert res.status.value in ("ok", "warning"), res.messages
    assert _tab(res, "Model fit", "engine")[0] == eng
    edu = for_result(res)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == [], check(edu.code)
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    (folder / "_wrap.R").write_text(f'.libPaths(c(.libPaths()[1], "{LIB_V160}", .libPaths()[-1]))\n'
                                    'source("analysis.R", local = globalenv(), encoding = "UTF-8")\n', encoding="utf-8")
    probes = dict(PROBES[eng])
    if eng == "GLMMadaptive" and kw["family"] in ("nb2", "gamma"):
        probes["phi"] = "exp(fit$phis)"
    run = H.run_fresh(folder, probes, script="_wrap.R")
    assert run.returncode == 0, run.stderr[-3000:]
    app = _app(res, eng, kw["family"] if "family" in kw else "gaussian")
    for k in probes:
        got = run.values[k]
        assert not isinstance(got, str), (k, got)
        g, w = np.asarray(got, float), np.asarray(app[k], float)
        assert g.shape == w.shape, (k, g, w)
        d = float(np.max(np.abs(g - w) / np.maximum(1.0, np.abs(w))))
        assert d <= TOL, (name, k, d, g, w)


def test_T04_route_status_by_engine(r_session, tmp_path):
    """The concise code carries the app's settings: nesting written out, offset once, REML flag, ddf, nAGQ, glmer
    PIRLS tolerance, GLMMadaptive control list and the Gamma start; comparison results point to the full code."""
    from statexplore.export.edu_code import EXACT_EQUIVALENT, NOT_AVAILABLE, for_result
    from statexplore.export.edu_code_routes import routes

    r = routes()
    assert r["mixed_structured"].status == EXACT_EQUIVALENT and r["mixed_struct_compare"].status == NOT_AVAILABLE
    ds = _ds(tmp_path, PF127 / "ds.pain_wards_long.csv")
    c = for_result(_workspace(r_session, ds, "pain ~ week * arm + (1 | ward/patient)", method="REML",
                              inference="kenward_roger")).code
    assert "(1 | ward_grp) + (1 | ward_patient_grp)" in c and "REML = TRUE" in c and 'ddf = "Kenward-Roger"' in c
    assert 'paste(as.character(your_data$ward), as.character(your_data$patient), sep = " / ")' in c
    ds = _ds(tmp_path, PF127 / "ds.falls_wards.csv")
    c = for_result(_workspace(r_session, ds, "falls ~ programme + offset(log(patient_days)) + (1 | ward)",
                              family="poisson", approximation="laplace", **GL)).code
    assert c.count("offset(log(patient_days))") == 1 and "tolPwrss = 1e-12" in c and "nAGQ = 1L" in c
    ds = _ds(tmp_path, PF114 / "gamma_ri.csv")
    c = for_result(_workspace(r_session, ds, "y ~ x + (1 | g)", family="gamma", approximation="aghq", **GL)).code
    for frag in ("iter_qN_outer = 200L", "tol3 = 1e-14", "numeric_deriv = \"cd\"", "update_GH_every = 1L",
                 "Gamma-log (StatExplore start)", "initial_values = list(betas = gstart)", "nAGQ = 15L"):
        assert frag in c, frag
