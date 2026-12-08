"""Alpha.7 workstream P (prediction grids, REQ-10 / D-10 under owner decision 3): one test per route group.

Every new route is checked against an INDEPENDENT recomputation: a hand-built X b / x'Vx in numpy (exact), and an
independent refit in R with R's own predict() / emmeans() (the estimand and covariance choice: model-based, robust
sandwich, design-based, class probabilities). Refusals are checked by their stable PRED-* identifiers. Tests marked
`r` use the bundled R; the GUI test drives the Studio with real Qt signals (checkbox click, Generate).
"""
from __future__ import annotations

import copy
import json
import math
import os
import subprocess

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as sst  # noqa: E402

from statexplore.viz import payload as P  # noqa: E402
from statexplore.viz import predict as PR  # noqa: E402
from statexplore.viz import render as R  # noqa: E402
from statexplore.viz import style as S  # noqa: E402

from test_a5_viz import _draw, _load, _page, _run  # noqa: E402

SMALL = {"dpi": 72, "width": 4.0, "height": 3.0}


@pytest.fixture
def pdata(tmp_path):
    """48 participants x 5 occasions: numeric x, factor g, time, survey weight / PSU, Gaussian y with a participant
    effect, a binary event, an ordinal / nominal 3-category outcome o (codes 1 < 2 < 3)."""
    rng = np.random.default_rng(5)
    n = 240
    df = pd.DataFrame({"x": rng.normal(size=n).round(4), "g": rng.choice(["a", "b", "c"], n),
                       "id": np.repeat(np.arange(1, 49), 5), "time": np.tile(np.arange(5), 48),
                       "w": rng.uniform(0.5, 2, n).round(3), "psu": np.repeat(np.arange(1, 25), 10)})
    u = rng.normal(size=48)[df.id - 1]
    df["y"] = (np.sin(df.x) + 0.5 * (df.g == "b") + 0.2 * df.time + u + rng.normal(size=n)).round(4)
    df["ev"] = (rng.uniform(size=n) < 1 / (1 + np.exp(-(0.3 * df.x + 0.2 * df.time + 0.6 * u)))).astype(int)
    df["o"] = np.digitize(df.y, [0.0, 1.0]) + 1
    ds = _load(tmp_path, df, "p.csv")
    return df, ds, tmp_path / "p.csv"


def _a(ds, name):
    return ds.var(name).alias


def _oracle(r_worker, code: str, packages=()):
    """An independent R computation (own refit from the CSV) returning sx_result."""
    resp = r_worker.run("sx_result <- local({\n" + code + "\n})", packages=list(packages), timeout=180)
    assert isinstance(resp.result, dict), resp
    return resp.result


def _csv(path):
    return str(path).replace("\\", "/")


def _drawn_ok(r_worker, pay, tmp_path):
    s = S.effective(plot=SMALL)
    assert P.check(pay) == []
    for eng in ("ggplot2", "base"):
        r_ = R.render(r_worker, pay, s, eng, tmp_path / f"{eng}_{pay.payload_id[:8]}")
        assert R.verify_layers(pay, s, r_["drawn"]) == [], eng


def _mixed(r_session, ds, **kw):
    from statexplore.analysis import mixed

    res, _ = mixed.run(r_session, ds, mixed.MixedSpec(**kw))
    assert res.status.value in ("ok", "warning"), res.messages
    return res


# ==== (d) splines through the stored basis + (f) opt-in prediction interval =========================================

@pytest.mark.r
def test_req_10_spline_basis_predictions_and_prediction_interval_match_r_predict_on_a_refit(
        r_session, r_worker, pdata, tmp_path):
    from statexplore.viz.design import DesignError, DesignSpec

    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    spl = _run(r_session, ds, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
    # red on alpha.6: its design route cannot rebuild a natural-spline term (knots not stored) and refused it
    with pytest.raises(DesignError) as ei:
        DesignSpec.from_plot_data(spl.values["plot_data"])
    assert ei.value.capability == "PRED-TERM-UNSUPPORTED"
    e = PR.assess(spl)
    assert e.ok and e.route == "basis" and "splines::ns" in e.basis["predvars"] and "knots" in e.basis["predvars"]
    grid = [-2.5, -1.0, 0.0, 0.7, 2.0, 3.5]               # 3.5 lies beyond the boundary knot (linear extrapolation)
    out = PR.build(r_worker, spl, PR.GridSpec(values=grid, focal=x, settings={g: "b"}, interval="prediction",
                                              contrast=(0.0, 1.0)))
    ora = _oracle(r_worker, f"""
        d <- utils::read.csv("{_csv(path)}"); d$g <- factor(d$g)
        f <- stats::lm(y ~ g + splines::ns(x, df = 2), data = d)
        nd <- data.frame(x = c({', '.join(map(repr, grid))}), g = "b")
        pc <- stats::predict(f, nd, se.fit = TRUE, interval = "confidence")
        pp <- stats::predict(f, nd, interval = "prediction")
        c2 <- stats::predict(f, data.frame(x = c(0, 1), g = "b"), se.fit = TRUE)
        list(fit = pc$fit[, 1], se = pc$se.fit, lo = pc$fit[, 2], hi = pc$fit[, 3], plo = pp[, 2], phi = pp[, 3],
             con = diff(c2$fit), coef = unname(stats::coef(f)))""")
    assert spl.values["plot_data"]["coef"] == pytest.approx(ora["coef"], rel=1e-10)
    rows = [r for r in out["table"] if r["interval"] == "confidence (mean)"]
    prows = [r for r in out["table"] if r["interval"] == "prediction (new observation)"]
    assert [r["x"] for r in rows] == grid and len(prows) == len(grid)
    for k, key in (("estimate", "fit"), ("se", "se"), ("lower", "lo"), ("upper", "hi")):
        assert [r[k] for r in rows] == pytest.approx(ora[key], rel=1e-9, abs=1e-12), k
    assert [r["lower"] for r in prows] == pytest.approx(ora["plo"], rel=1e-9)
    assert [r["upper"] for r in prows] == pytest.approx(ora["phi"], rel=1e-9)
    assert out["contrast"]["estimate"] == pytest.approx(ora["con"], rel=1e-9)
    assert all(r["df"] == len(df) - 5 for r in rows)                  # t on the residual df (5 coefficients)
    pay = out["payload"]
    assert "PREDICTION interval" in pay.interval and [ly.id for ly in pay.layers] == ["pband", "band", "fit"]
    assert any("extrapolations" in n for n in pay.notes) and any("NOT rebuilt in Python" in v for v in pay.verification)
    _drawn_ok(r_worker, pay, tmp_path)
    # spline terms are offered by the linear-regression builder only (its "nonlinear" option); no other model class
    # through the basis may draw a prediction interval
    lmer = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x"])
    with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
        PR.build(r_worker, lmer, PR.GridSpec(values=[0.0], focal="sx_time", interval="prediction"))
    # pre-beta (42A-03, intended change): the standardized target is now offered on the basis route
    # (tests/test_pb_d10.py); a prediction interval of a standardized mean stays refused
    with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
        PR.validate(spl, PR.GridSpec(values=[0.0], focal=x, target="average", interval="prediction"))


@pytest.mark.r
def test_req_10_lm_prediction_interval_is_opt_in_matches_statsmodels_and_needs_a_variance_source(
        r_session, r_worker, pdata, tmp_path):
    import statsmodels.api as sm

    df, ds, _ = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    lm = _run(r_session, ds, "lm", dependent="y", predictors=["x", "g"])
    plain = PR.build(r_worker, lm, PR.GridSpec(values=[-1.0, 0.0, 2.0], focal=x, settings={g: "c"}))
    assert all(r["interval"] == "confidence (mean)" for r in plain["table"])       # no default PI
    assert "prediction interval" in plain["payload"].interval and "not a prediction interval" in plain["payload"].interval
    assert plain["request"].get("interval") is None                               # alpha.6 request identity kept
    out = PR.build(r_worker, lm, PR.GridSpec(values=[-1.0, 0.0, 2.0], focal=x, settings={g: "c"},
                                             interval="prediction"))
    Xc = sm.add_constant(pd.get_dummies(df[["x", "g"]], columns=["g"], drop_first=True).astype(float)).to_numpy()
    ols = sm.OLS(df.y.to_numpy(), Xc).fit()
    fr = ols.get_prediction(np.array([[1, v, 0, 1] for v in (-1.0, 0.0, 2.0)])).summary_frame(alpha=0.05)
    prows = [r for r in out["table"] if r["interval"].startswith("prediction")]
    assert [r["lower"] for r in prows] == pytest.approx(fr["obs_ci_lower"].tolist(), rel=1e-9)
    assert [r["upper"] for r in prows] == pytest.approx(fr["obs_ci_upper"].tolist(), rel=1e-9)
    assert lm.values["plot_data"]["sigma"] == pytest.approx(math.sqrt(ols.scale), rel=1e-12)
    pay = out["payload"]
    assert "PREDICTION interval" in pay.interval and pay.layers[0].id == "pband"
    assert out["request"]["interval"] == "prediction" and pay.payload_id != plain["payload"].payload_id
    fac = PR.build(r_worker, lm, PR.GridSpec(values=["a", "b", "c"], focal=g, interval="prediction"))
    assert [ly.id for ly in fac["payload"].layers] == ["pred", "pi"]
    for p in (pay, fac["payload"]):
        _drawn_ok(r_worker, p, tmp_path)
    # an edited prediction bound is refused (independent recomputation), as is a PI that was not requested
    e, gs = PR.validate(lm, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))
    raw = r_worker.run(PR.r_code(lm, e, gs), packages=[]).result
    bad = copy.deepcopy(raw)
    bad["phi"] = raw["phi"] * 1.0001 if not isinstance(raw["phi"], list) else [v * 1.0001 for v in raw["phi"]]
    with pytest.raises(P.PayloadError, match="PRED-OUTPUT"):
        PR.verify_output(lm, e, gs, bad)
    e0, gs0 = PR.validate(lm, PR.GridSpec(values=[0.0], focal=x))
    with pytest.raises(P.PayloadError, match="not requested"):
        PR.verify_output(lm, e0, gs0, raw)
    # no variance source / not an eligible predictive target
    old = copy.deepcopy(lm)
    old.values["plot_data"]["sigma"] = None                         # fitted before alpha.7
    with pytest.raises(P.PayloadError, match="PRED-PI-NO-VARIANCE"):
        PR.validate(old, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))
    wrong = copy.deepcopy(lm)
    wrong.values["plot_data"]["sigma"] *= 1.01                      # disagrees with the stored residuals
    with pytest.raises(P.PayloadError, match="PRED-PI-NO-VARIANCE"):
        PR.validate(wrong, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))
    with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
        PR.validate(lm, PR.GridSpec(values=[0.0], focal=x, interval="prediction", target="average"))
    for kind, kw in (("lm_robust", {"dependent": "y", "predictors": ["x"]}),
                     ("glm_poisson", {"dependent": "o", "predictors": ["x"]}),
                     ("logistic", {"dependent": "ev", "predictors": ["x"]})):
        r = _run(r_session, ds, kind, **kw)
        with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
            PR.validate(r, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))


# ==== (a) linear mixed / GLMM: population-level (random effects = 0) predictions ===================================

@pytest.mark.r
def test_req_10_mixed_population_level_predictions_match_hand_built_and_emmeans_refits(
        r_session, r_worker, pdata, tmp_path):
    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    lmer = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x", "g"])
    lme = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x"], force_nlme=True)
    glmer = _mixed(r_session, ds, outcome="ev", id="id", time="time", predictors=["x"], family="binomial")
    tv = [0.0, 1.5, 4.0]
    common = f"d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)"
    em = ("e <- as.data.frame(summary(emmeans::emmeans(m, ~ time, at = list(time = c(0, 1.5, 4), x = 0.3{gat})"
          "{extra})))\nlist(est = e$emmean, se = e$SE, b = unname({F}(m)))")
    for res, cls, fit_code, F, extra in (
            (lmer, "lmer", "m <- lme4::lmer(y ~ time * (x + g) + (1 | id), data = d)", "lme4::fixef", ", lmer.df = 'asymptotic'"),
            (lme, "lme", "m <- nlme::lme(y ~ time * x, random = ~ 1 | id, data = d)", "nlme::fixef", ""),
            (glmer, "glmer", "m <- lme4::glmer(ev ~ time * x + (1 | id), data = d, family = stats::binomial())",
             "lme4::fixef", "")):
        e = PR.assess(res)
        assert e.ok and e.route == "basis" and e.basis["class"] == cls, e.reason
        settings = {x: 0.3, **({g: "b"} if cls == "lmer" else {})}
        out = PR.build(r_worker, res, PR.GridSpec(values=tv, focal="sx_time", settings=settings, contrast=(0.0, 4.0)))
        b = np.array(e.basis["coef"]); V = np.array(e.basis["vcov"]); xn = e.basis["X_names"]
        val = {"(Intercept)": lambda t: 1.0, "sx_time": lambda t: t, x: lambda t: 0.3,
               f"{g}b": lambda t: 1.0, f"{g}c": lambda t: 0.0, f"sx_time:{x}": lambda t: 0.3 * t,
               f"sx_time:{g}b": lambda t: t, f"sx_time:{g}c": lambda t: 0.0}
        Xh = np.array([[val[n](t) for n in xn] for t in tv])         # hand-built design rows (numpy)
        eta, se = Xh @ b, np.sqrt(np.einsum("ij,jk,ik->i", Xh, V, Xh))
        z = sst.norm.ppf(0.975)
        inv = (lambda v: v) if cls != "glmer" else (lambda v: 1 / (1 + np.exp(-v)))
        rows = out["table"]
        assert [r["estimate"] for r in rows] == pytest.approx(inv(eta).tolist(), rel=1e-12)
        assert [r["se"] for r in rows] == pytest.approx(se.tolist(), rel=1e-11)
        assert [r["lower"] for r in rows] == pytest.approx(inv(eta - z * se).tolist(), rel=1e-11, abs=1e-14)
        assert all(r["df"] is None for r in rows)                                    # normal quantile, stated
        ora = _oracle(r_worker, common + "\n" + fit_code + "\n" + em.format(extra=extra, F=F,
                                                                          gat=", g = 'b'" if cls == "lmer" else ""),
                      ["lme4", "nlme", "emmeans"])
        assert sorted(b) == pytest.approx(sorted(ora["b"]), rel=2e-5, abs=1e-7)     # the same model, refitted
        assert [float(v) for v in eta] == pytest.approx(ora["est"], rel=1e-4, abs=1e-6)
        assert [float(v) for v in se] == pytest.approx(ora["se"], rel=1e-4)
        pay = out["payload"]
        assert "random effects" in pay.title and any("not a prediction interval" in n or "NOT marginal" in pay.title
                                                    or "not the population-averaged" in n for n in pay.notes)
        _drawn_ok(r_worker, pay, tmp_path)
    # the centred quadratic time of new fits (Priority 25E): the stored centring constant is applied to original time
    quad = _mixed(r_session, ds, outcome="y", id="id", time="time", time_type="quadratic", predictors=["x"],
                  centre_time=True)
    e = PR.assess(quad)
    assert e.ok and "sx_time - " in e.basis["formula"] and e.design.spec is None     # I() terms: rows from the basis
    qo = PR.build(r_worker, quad, PR.GridSpec(values=tv, focal="sx_time", settings={x: 0.3}))
    oq = _oracle(r_worker, common + """
        m <- lme4::lmer(y ~ (time + I(time^2)) * x + (1 | id), data = d)       # the RAW polynomial: same fitted model
        e <- as.data.frame(summary(emmeans::emmeans(m, ~ time, at = list(time = c(0, 1.5, 4), x = 0.3),
                                                    lmer.df = 'asymptotic')))
        list(est = e$emmean, se = e$SE)""", ["lme4", "emmeans"])
    assert [r["estimate"] for r in qo["table"]] == pytest.approx(oq["est"], rel=1e-4, abs=1e-6)
    assert [r["se"] for r in qo["table"]] == pytest.approx(oq["se"], rel=1e-3)
    assert any("NOT rebuilt in Python" in v for v in qo["payload"].verification)
    # targets and intervals that are not defined for these classes are refused with their ids
    with pytest.raises(P.PayloadError, match="PRED-MIXED-MARGINAL"):
        PR.validate(glmer, PR.GridSpec(values=tv, focal="sx_time", target="population"))
    lp = PR.build(r_worker, lmer, PR.GridSpec(values=tv, focal="sx_time", settings={x: 0.3, g: "b"},
                                             target="population"))     # identity link: the same numbers, labelled
    assert "population-averaged" in lp["payload"].title
    for r in (lmer, lme, glmer):
        with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
            PR.validate(r, PR.GridSpec(values=tv, focal="sx_time", interval="prediction"))
        # pre-beta (42A-03, intended change): standardized (row-averaged, random effects = 0) is now offered
        assert PR.validate(r, PR.GridSpec(values=tv, focal="sx_time", target="average"))[1].target == "average"


# ==== (b) GEE: population-averaged mean with the robust covariance ================================================

@pytest.mark.r
def test_req_10_gee_marginal_predictions_use_the_robust_sandwich_covariance(r_session, r_worker, pdata, tmp_path):
    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    gee = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x", "g"], estimator="gee",
                 random="none")
    e = PR.assess(gee)
    assert e.ok and e.basis["class"] == "geeglm"
    out = PR.build(r_worker, gee, PR.GridSpec(values=["a", "b", "c"], focal=g, settings={"sx_time": 2.0, x: -0.5},
                                              contrast=("a", "c")))
    ora = _oracle(r_worker, f"""
        d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)
        m <- geepack::geeglm(y ~ time * (x + g), id = id, data = d, corstr = 'exchangeable', waves = time + 1)
        e <- as.data.frame(summary(emmeans::emmeans(m, ~ g, at = list(time = 2, x = -0.5))))
        X <- stats::model.matrix(~ time * (x + g), data.frame(time = 2, x = -0.5, g = factor(c('a','b','c'))))
        list(est = e$emmean, se = e$SE, se_naive = sqrt(diag(X %*% m$geese$vbeta.naiv %*% t(X))))""",
                  ["geepack", "emmeans"])
    rows = out["table"]
    assert [r["estimate"] for r in rows] == pytest.approx(ora["est"], rel=1e-5)
    assert [r["se"] for r in rows] == pytest.approx(ora["se"], rel=1e-4)           # emmeans uses vbeta (robust)
    assert [r["se"] for r in rows] != pytest.approx(ora["se_naive"], rel=1e-3)      # not the model-based covariance
    assert "robust sandwich" in out["payload"].interval and "population-averaged" in out["payload"].title
    assert out["contrast"]["measure"] == "difference in the mean"
    _drawn_ok(r_worker, out["payload"], tmp_path)
    with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
        PR.validate(gee, PR.GridSpec(values=["a"], focal=g, interval="prediction"))


# ==== (c) survey-weighted regression: design-based covariance and design df =======================================

@pytest.mark.r
def test_req_10_survey_predictions_use_the_design_covariance_and_design_df(r_session, r_worker, pdata, tmp_path):
    from statexplore.analysis import survey as SV

    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    d = SV.SurveyDesign(weight="w", psu="psu")
    res, _ = SV.run(r_session, ds, d, "linear", ["x", "g"], outcome="y")
    lg, _ = SV.run(r_session, ds, d, "logistic", ["x", "g"], outcome="ev")
    common = f"d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)\n" \
             "des <- survey::svydesign(ids = ~psu, weights = ~w, data = d)\n"
    for r, fam, resp in ((res, "stats::gaussian()", "y"), (lg, "stats::quasibinomial()", "ev")):
        e = PR.assess(r)
        assert e.ok and e.basis["class"] == "svyglm", e.reason
        out = PR.build(r_worker, r, PR.GridSpec(values=[-1.0, 0.0, 1.0], focal=x, settings={g: "b"}))
        ora = _oracle(r_worker, common + f"""
            m <- survey::svyglm({resp} ~ x + g, design = des, family = {fam})
            p <- stats::predict(m, data.frame(x = c(-1, 0, 1), g = 'b'), type = 'link')
            ci <- stats::confint(m)
            list(eta = unname(as.numeric(p)), se = unname(as.numeric(survey::SE(p))), df = m$df.residual,
                 qci = unname((ci[2, 2] - stats::coef(m)[2]) / survey::SE(m)[2]))""", ["survey"])
        rows = out["table"]
        inv = (lambda v: v) if resp == "y" else (lambda v: 1 / (1 + math.exp(-v)))
        assert [r_["estimate"] for r_ in rows] == pytest.approx([inv(v) for v in ora["eta"]], rel=1e-9)
        assert [r_["se"] for r_ in rows] == pytest.approx(ora["se"], rel=1e-8)
        assert all(r_["df"] == ora["df"] for r_ in rows)                           # residual design df (degf - p + 1)
        q = sst.t.ppf(0.975, ora["df"])
        assert q == pytest.approx(ora["qci"], rel=1e-8)                              # = the result's own coefficient CI
        assert rows[0]["lower"] == pytest.approx(inv(ora["eta"][0] - q * ora["se"][0]), rel=1e-9)
        assert "design-based" in out["payload"].interval and "weights" in " ".join(out["payload"].notes)
        _drawn_ok(r_worker, out["payload"], tmp_path)
    r90, _ = SV.run(r_session, ds, d, "linear", ["x", "g"], outcome="y", conf=0.9)   # the result's own level
    o90 = PR.build(r_worker, r90, PR.GridSpec(values=[0.0], focal=x))
    row = o90["table"][0]
    assert "90%" in o90["payload"].interval
    assert row["upper"] - row["estimate"] == pytest.approx(sst.t.ppf(0.95, row["df"]) * row["se"], rel=1e-9)
    # pre-beta (42A-03, intended change): survey-weighted standardized predictions are offered for fits that store
    # their row weights (tests/test_pb_d10.py); an alpha.7 basis without them is refused with the same id
    old = copy.deepcopy(res)
    old.values["pred_basis"].pop("row_weights", None)
    with pytest.raises(P.PayloadError, match="PRED-SURVEY-AVERAGE"):
        PR.validate(old, PR.GridSpec(values=[0.0], focal=x, target="average"))
    with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
        PR.validate(res, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))
    rank, _ = SV.run(r_session, ds, d, "rank", ["g"], outcome="y")              # no basis: refused, as before
    assert PR.assess(rank).capability == "PRED-SURVEY"


# ==== (e) ordinal / multinomial class probabilities ==============================================================

@pytest.mark.r
def test_req_10_ordinal_and_multinomial_class_probabilities_sum_to_one_and_match_emmeans(
        r_session, r_worker, pdata, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    ds.set_variable_field("o", "measure", "ordinal")
    clm, _ = run_analysis(r_session, ds, BY_KEY["ordinal_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    ds.set_variable_field("o", "measure", "nominal")
    mn, _ = run_analysis(r_session, ds, BY_KEY["multinom_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    common = f"d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)\n"
    for res, cls, fit in ((clm, "clm", "d$o <- factor(d$o, ordered = TRUE); m <- ordinal::clm(o ~ x + g, data = d)"),
                          (mn, "multinom", "d$o <- factor(d$o); m <- nnet::multinom(o ~ x + g, data = d, trace = FALSE, "
                                           "Hess = TRUE, maxit = 1000)")):
        e = PR.assess(res)
        assert e.ok and e.basis["class"] == cls, e.reason
        assert e.basis["classes"] == ["1", "2", "3"]
        for focal, vals, at in ((x, [-1.0, 0.5], "x = c(-1, 0.5), g = 'b'"), (g, ["c", "a"], "x = 0.25, g = c('c', 'a')")):
            settings = {g: "b"} if focal == x else {x: 0.25}
            out = PR.build(r_worker, res, PR.GridSpec(values=vals, focal=focal, settings=settings))
            by = "x" if focal == x else "g"
            ora = _oracle(r_worker, common + fit + f"""
                e <- as.data.frame(summary(emmeans::emmeans(m, ~ o | {by}, mode = 'prob', at = list({at}))))
                e <- e[order(match(as.character(e${by}), as.character(c({', '.join(repr(v) for v in vals)}))), e$o), ]
                list(p = e$prob, se = e$SE)""", ["ordinal", "nnet", "emmeans"])
            rows = out["table"]
            assert [(r["x"], r["class"]) for r in rows] == [(v, c) for v in vals for c in ("1", "2", "3")]
            assert [r["estimate"] for r in rows] == pytest.approx(ora["p"], rel=1e-5, abs=1e-7)
            assert [r["se"] for r in rows] == pytest.approx(ora["se"], rel=1e-3, abs=1e-6)
            for v in vals:
                ps = [r["estimate"] for r in rows if r["x"] == v]
                assert abs(math.fsum(ps) - 1) < 1e-14
            assert all(0 < r["lower"] < r["estimate"] < r["upper"] < 1 for r in rows)    # bounded (logit scale)
            pay = out["payload"]
            assert pay.series_order == ["1", "2", "3"] and "sum to one" in pay.scale
            _drawn_ok(r_worker, pay, tmp_path)
        # pre-beta (42A-03, intended change): class-probability contrasts are offered (tests/test_pb_d10.py)
        assert PR.validate(res, PR.GridSpec(values=[0.0, 1.0], focal=x, contrast=(0.0, 1.0)))[1].contrast
        with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
            PR.validate(res, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))
    # an edited class probability is refused by the independent recomputation
    e, gs = PR.validate(clm, PR.GridSpec(values=[0.0, 1.0], focal=x))
    from statexplore.viz import predict_basis as PB

    raw = r_worker.run(PB.r_code(clm, e, gs), packages=[]).result
    assert PB.verify_output(clm, e, gs, raw)["classes"] == ["1", "2", "3"]
    bad = copy.deepcopy(raw)
    bad["p"][0][0] += 1e-6
    bad["p"][0][1] -= 1e-6                     # still sums to one
    with pytest.raises(P.PayloadError, match="PRED-OUTPUT"):
        PB.verify_output(clm, e, gs, bad)


# ==== negative controls: basis identity, binding, refusals of classes without a basis ==============================

@pytest.mark.r
def test_req_10_basis_route_refuses_tampered_unbound_or_missing_bases_with_capability_ids(
        r_session, r_worker, pdata):
    from statexplore.core.schema import AnalysisResult, EngineInfo

    df, ds, _ = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    spl = _run(r_session, ds, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
    gs = PR.GridSpec(values=[0.0, 1.0], focal=x)
    assert PR.build(r_worker, spl, gs)["payload"]
    knot = copy.deepcopy(spl)                  # a changed knot: the stored terms no longer rebuild the fit's design
    pv = knot.values["pred_basis"]["predvars"]
    i = pv.index("knots = ") + len("knots = ")
    knot.values["pred_basis"]["predvars"] = pv[:i] + "0.01 + " + pv[i:]
    with pytest.raises(P.PayloadError, match="PRED-BASIS-MISMATCH"):
        PR.build(r_worker, knot, gs)
    other = copy.deepcopy(spl)
    other.values["pred_basis"]["binding"]["result_id"] = "someone_else"
    assert PR.assess(other).capability == "PRED-NO-BASIS"
    rows = copy.deepcopy(spl)
    rows.values["pred_basis"]["rows"] = "omitted"
    assert PR.assess(rows).capability == "PRED-NO-ROWS"
    cov = copy.deepcopy(spl)
    cov.values["pred_basis"]["vcov"][0][0] = -1.0
    assert PR.assess(cov).capability == "PRED-NO-COVARIANCE"
    unav = copy.deepcopy(spl)
    unav.values["pred_basis"] = {"schema": "sx-pred-basis/1", "status": "unavailable", "reason": "x"}
    assert PR.assess(unav).capability == "PRED-NO-BASIS"
    script = copy.deepcopy(spl)                # the result's own verification still applies first
    script.script += "\n# edited"
    with pytest.raises(P.PayloadError, match="PRED-UNVERIFIED"):
        PR.build(r_worker, script, gs)
    # results without a stored basis (earlier fits, engines without one) keep their alpha.6 refusals
    for kind, cap in (("mixed_model", "PRED-MIXED"), ("ordinal_reg", "PRED-CLASS-PROB"),
                      ("multinom_reg", "PRED-CLASS-PROB"), ("survey", "PRED-SURVEY")):
        r = AnalysisResult(kind=kind, title=kind, engine=EngineInfo("R", ""), script="", inputs={})
        assert PR.assess(r).capability == cap
    # nothing reaches R for an invalid request on the basis route
    from test_a6_viz import _Spy

    spy = _Spy()
    for bad in (PR.GridSpec(values=[float("inf")], focal=x), PR.GridSpec(values=["zz"], focal=g),
                PR.GridSpec(values=[0.0], focal=x, exposure=2.0), PR.GridSpec(values=[0.0, 0.0], focal=x)):
        with pytest.raises(P.PayloadError, match="PRED-REQUEST"):
            PR.build(spy, spl, bad)
    assert spy.calls == 0


# ==== replay: prediction code and renderer code in a fresh Rscript =================================================

@pytest.mark.r
def test_req_10_basis_prediction_code_and_figure_replay_in_a_fresh_rscript(r_session, r_worker, pdata, tmp_path):
    from statexplore.rbridge.locate import DEFAULT_R_LIB, find_rscript
    from statexplore.viz import export as X
    from statexplore.viz import predict_basis as PB

    df, ds, _ = pdata
    x = _a(ds, "x")
    ds.set_variable_field("o", "measure", "ordinal")
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    clm, _ = run_analysis(r_session, ds, BY_KEY["ordinal_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    lmer = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x"])
    env = dict(os.environ, R_LIBS=str(DEFAULT_R_LIB), R_LIBS_USER=str(DEFAULT_R_LIB))
    for k, (res, gs) in enumerate(((clm, PR.GridSpec(values=[-1.0, 0.0, 1.0], focal=x)),
                                   (lmer, PR.GridSpec(values=[0.0, 2.0, 4.0], focal="sx_time")))):
        out = PR.build(r_worker, res, gs)
        folder = tmp_path / f"replay{k}"
        folder.mkdir()
        (folder / "predict.R").write_text(out["code"] + "\ncat(jsonlite::toJSON(sx_result, digits = I(17), "
                                          "auto_unbox = TRUE, null = 'null'), file = 'out.json')\n", encoding="utf-8")
        r = subprocess.run([str(find_rscript()), "--vanilla", "predict.R"], cwd=folder, capture_output=True, text=True,
                           env=env, timeout=180)
        assert r.returncode == 0, r.stderr
        fresh = json.loads((folder / "out.json").read_text(encoding="utf-8"))
        e, gsv = PR.validate(res, gs)
        again = PB.verify_output(res, e, gsv, fresh)          # the fresh numbers pass the same verification ...
        assert PB.assemble(res, e, gsv, again)["payload"].payload_id == out["payload"].payload_id   # ... identically
        ex = X.export(r_worker, out["payload"], S.effective(plot=SMALL), "ggplot2", folder, "png", include_data=True,
                      consent=True)
        (ex["folder"] / "figure.png").unlink()
        r2 = subprocess.run([str(find_rscript()), "--vanilla", "draw_figure.R"], cwd=ex["folder"], capture_output=True,
                            text=True, env=env, timeout=180)
        assert r2.returncode == 0, r2.stderr
        assert (ex["folder"] / "figure.png").is_file()


# ==== GUI: the Studio lists basis results, PI by a real checkbox click, refusal shown ==============================

@pytest.mark.r
def test_req_10_studio_predicts_class_probabilities_and_an_opt_in_prediction_interval_by_real_clicks(qtbot, pdata):
    from PySide6.QtCore import Qt

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    df, ds, _ = pdata
    ds.set_variable_field("o", "measure", "ordinal")
    st, page = _page(qtbot, ds)
    sess = st.r_session()
    clm, _ = run_analysis(sess, ds, BY_KEY["ordinal_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    lm = _run(sess, ds, "lm", dependent="y", predictors=["x", "g"])
    for r in (clm, lm):
        st.add_result(r, {})
    page.mode.setCurrentIndex(page.mode.findData("result"))
    assert page.result_combo.findData(clm.id) >= 0                   # listed although it has no plot data
    page.result_combo.setCurrentIndex(page.result_combo.findData(clm.id))
    page.panel_combo.setCurrentIndex(page.panel_combo.findData("grid"))
    assert page.grid_box.isVisibleTo(page) and page.grid_focal.findData(_a(ds, "x")) >= 0
    assert page.grid_focal.itemText(page.grid_focal.findData(_a(ds, "x"))) == "x"
    page.grid_focal.setCurrentIndex(page.grid_focal.findData(_a(ds, "x")))
    page.grid_n.setValue(5)
    _draw(qtbot, page)
    p = page.last["payload"]
    assert p.plot_type == "fitted_prediction_grid" and p.series_order == ["1", "2", "3"]
    assert page.last["problems"] == [[]]
    # the PI checkbox is a real click; for the ordinal model it is refused with its id and nothing is drawn
    page.grid_pi.click()
    assert page.grid_pi.isChecked() and "settings changed" in page.snapshot_problem()
    page.generate()
    qtbot.waitUntil(lambda: "PRED-PI-UNSUPPORTED" in page.status.text(), timeout=60000)
    # the Gaussian lm: the same click gives a labelled prediction interval
    page.result_combo.setCurrentIndex(page.result_combo.findData(lm.id))
    page.panel_combo.setCurrentIndex(page.panel_combo.findData("grid"))
    page.grid_focal.setCurrentIndex(page.grid_focal.findData(_a(ds, "x")))
    assert page.grid_pi.isChecked()
    _draw(qtbot, page)
    p = page.last["payload"]
    assert "PREDICTION interval" in p.interval and p.layers[0].id == "pband" and page.last["problems"] == [[]]
    page.grid_pi.click()
    assert not page.grid_pi.isChecked() and "settings changed" in page.snapshot_problem()
    st.cleanup()
    del Qt


# ==== payload checks of the new classes (pure Python) ===============================================================

def test_req_10_prediction_payload_checks_cover_class_probabilities_and_prediction_intervals():
    L = P.Layer

    def probs(y=(0.2, 0.3, 0.5), series=("1", "2", "3"), order=("1", "2", "3"), lo=0.1, hi=0.9):
        rows = {"series": list(series), "x": [1.0] * 3, "y": list(y), "lo": [lo] * 3, "hi": [hi] * 3}
        rows["lo"] = [min(lo, v) for v in y]
        rows["hi"] = [max(hi, v) for v in y]
        return P.Payload("fitted_prediction_grid", "fitted", "t", {}, {"classes": ["1", "2", "3"], "grid": {}},
                         [L("band", "ribbon", "model", "b", {k: rows[k] for k in ("series", "x", "lo", "hi")}),
                          L("fit", "line", "model", "f", {k: rows[k] for k in ("series", "x", "y")})],
                         series_order=list(order), scale="probability scale", interval="95% ...")
    assert P.prediction_problems(probs()) == []
    assert any("sum to one" in b for b in P.prediction_problems(probs(y=(0.2, 0.3, 0.6))))
    assert any("stored order" in b for b in P.prediction_problems(probs(order=("2", "1", "3"))))
    assert any("unknown class" in b for b in P.prediction_problems(probs(series=("1", "2", "4"))))

    def mean(pi=True, req="prediction", plo=-3.0):
        lay = [L("band", "ribbon", "model", "b", {"x": [0.0, 1.0], "lo": [-1.0, -1.0], "hi": [1.0, 1.0]}),
               L("fit", "line", "model", "f", {"x": [0.0, 1.0], "y": [0.0, 0.0]})]
        if pi:
            lay.insert(0, L("pband", "ribbon", "model", "p", {"x": [0.0, 1.0], "lo": [plo, -3.0], "hi": [3.0, 3.0]}))
        return P.Payload("fitted_prediction_grid", "fitted", "t", {}, {"grid": {"interval": req} if req else {}}, lay,
                         scale="response scale", interval="95% ...")
    assert P.prediction_problems(mean()) == [] and P.prediction_problems(mean(pi=False, req=None)) == []
    assert any("without being requested" in b for b in P.prediction_problems(mean(req=None)))
    assert any("not drawn" in b for b in P.prediction_problems(mean(pi=False)))
    assert any("enclose" in b for b in P.prediction_problems(mean(plo=-0.5)))
    unl = mean(pi=False, req=None)
    unl.interval = "none"
    assert any("scale and interval" in b for b in P.prediction_problems(unl))
