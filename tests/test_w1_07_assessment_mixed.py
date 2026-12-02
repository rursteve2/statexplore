"""W1.07 B-01 for the analyses outside the typed registry: mixed models (lme4 / nlme / glmer), GEE and survey.
Checks singular fit, convergence, random-effect variances / correlations at the boundary, number of groups, GEE
cluster count and working correlation, survey design knowledge and design df. Oracles: counts / design df computed from
the data, the result's own stored fit numbers for the boundary rules, and the status vocabulary rules."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import mixed, survey
from statexplore.core.assessment import AssessmentError, assess_untyped
from statexplore.core.project import Project
from statexplore.core.schema import Status
from w103_util import errors, load, tab


def _data(tmp_path, n=30, T=4, sd_subject=1.0, seed=4):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"pid": np.repeat(np.arange(n), T), "time": np.tile(np.arange(T), n), "x": rng.normal(size=n * T)})
    d["y"] = np.repeat(rng.normal(0, sd_subject, n), T) + 0.3 * d.time + 0.5 * d.x + rng.normal(0, 1, n * T)
    d["ev"] = (rng.random(n * T) < 1 / (1 + np.exp(-d.x))).astype(int)
    return d, load(tmp_path, d, {"y": "continuous", "x": "continuous", "time": "continuous"})


def _spec(**kw):
    base = dict(outcome="y", id="pid", time="time", predictors=["x"], interactions="none", terms=[["time"], ["x"]],
                time_type="continuous", random="intercept", residual="independent", cluster=None, method="REML",
                force_nlme=False, family="gaussian", estimator="mixed", gee_corstr="exchangeable")
    base.update(kw)
    return mixed.MixedSpec(**base)


def items(rec, prefix):
    hits = [x for x in rec["items"] if x["check"].startswith(prefix)]
    assert hits, (prefix, [x["check"] for x in rec["items"]])
    return hits


def test_lme4_random_intercept_assessment(r_session, tmp_path):
    d, ds = _data(tmp_path)
    res, _ = mixed.run(r_session, ds, _spec())
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    rec = assess_untyped(res)
    assert rec["fit"] and all(x["fit"] == rec["fit"] for x in rec["items"])
    assert items(rec, "Singular fit")[0]["status"] == "no_detected_concern"
    assert items(rec, "Convergence")[0]["status"] == "no_detected_concern"
    (v,) = items(rec, "Random-effect variance at the boundary: pid")
    assert v["status"] == "no_detected_concern" and v["value"] == tab(res, "Random effects (variance components)")[0]["variance_or_cov"]
    (g,) = items(rec, "Number of groups")
    assert g["value"] == d.pid.nunique() and g["status"] == "no_detected_concern"
    assert items(rec, "Residual autocorrelation")[0]["status"] == "not_assessable"
    assert items(rec, "Independence")[0]["kind"] == "design_knowledge"


def test_glmer_singular_fit_is_a_serious_concern(r_session, tmp_path):
    d, ds = _data(tmp_path, sd_subject=0.0)
    res, _ = mixed.run(r_session, ds, _spec(outcome="ev", family="binomial", method="ML"))
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    sing = tab(res, "Model fit")[0]["singular"]
    rec = assess_untyped(res)
    (s,) = [x for x in rec["items"] if x["check"] == "Singular fit"]
    assert s["status"] == ("serious_concern" if sing else "no_detected_concern")
    re = tab(res, "Random effects (variance components, logit scale)")[0]["variance_or_cov"]
    if sing:
        assert re < 1e-6 and items(rec, "Random-effect variance at the boundary: pid")[0]["status"] == "serious_concern"
        assert any(x["kind"] == "native_warning" and "Singular" in x["check"] for x in rec["items"])


def test_nlme_has_no_singular_flag_and_says_so(r_session, tmp_path):
    _d, ds = _data(tmp_path)
    res, _ = mixed.run(r_session, ds, _spec(force_nlme=True))
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    (s,) = items(assess_untyped(res), "Singular fit")
    if tab(res, "Model fit")[0].get("singular") is None:
        assert s["status"] == "not_assessable" and "nlme" in s["reason"]


@pytest.mark.parametrize("corstr", ["exchangeable", "independence"])
def test_gee_clusters_and_working_correlation(r_session, tmp_path, corstr):
    d, ds = _data(tmp_path)
    res, _ = mixed.run(r_session, ds, _spec(estimator="gee", random="none", gee_corstr=corstr, method="ML"))
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    rec = assess_untyped(res)
    (k,) = items(rec, "Number of clusters")
    assert k["value"] == d.pid.nunique() == 30 and k["status"] == "review_recommended"     # < 40: inherited rule
    (w,) = items(rec, "Working correlation")
    if corstr == "exchangeable":
        alpha = tab(res, "Working correlation")[0]["estimate"]
        assert w["value"] == alpha and abs(alpha) <= 1 and w["status"] == "no_detected_concern"
    else:
        assert w["status"] == "not_applicable"
    assert not [x for x in rec["items"] if x["check"].startswith("Singular fit")]       # GEE has no random effects


def test_survey_design_knowledge_and_design_df(r_session, tmp_path):
    rng = np.random.default_rng(5)
    d = pd.DataFrame({"y": rng.normal(size=120), "x": rng.normal(size=120), "w": rng.uniform(1, 3, 120),
                      "psu": np.arange(120) % 10, "st": (np.arange(120) % 10) % 2})
    ds = load(tmp_path, d, {"y": "continuous", "x": "continuous", "w": "continuous"})
    des = survey.SurveyDesign(weight="w", psu="psu", strata="st", nest=True)
    res, _ = survey.run(r_session, ds, des, "mean", ["y"])
    rec = assess_untyped(res)
    assert len([x for x in rec["items"] if x["kind"] == "design_knowledge"]) >= 3
    (ddf,) = items(rec, "Design degrees of freedom")
    assert ddf["value"] == d.psu.nunique() - d.st.nunique() == 8 and ddf["status"] == "review_recommended"
    lin, _ = survey.run(r_session, ds, des, "linear", ["x"], outcome="y")
    assert items(assess_untyped(lin), "Model residual checks")[0]["status"] == "unavailable"


def test_project_assessment_for_typed_and_untyped_kinds(r_session, tmp_path):
    from w103_util import run

    _d, ds = _data(tmp_path)
    proj = Project(ds)
    m, _ = mixed.run(r_session, ds, _spec())
    t = run(r_session, ds, "lm", {"dependent": ["y"], "predictors": ["x"]})
    proj.add_result(m)
    proj.add_result(t)
    assert proj.assessment(m)["kind"] == "mixed_model"
    a = proj.assessment(t)
    assert a["fit"] == proj.typed[t.id]["test_id"] and a["items"]
    with pytest.raises(AssessmentError):
        assess_untyped(t)
