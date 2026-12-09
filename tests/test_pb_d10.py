"""Pre-beta workstream D10 (REQ-10 / D-10 under owner decision 42A-03, labels under 42A-01).

The stored-prediction-basis route (alpha.7) gains, for every eligible class: standardized (row-averaged) targets,
contrasts of standardized means and of class probabilities, and slopes (central differences through the stored basis);
mmrm, clmm and mblogit fits store a basis too. Every new route is checked against an INDEPENDENT native-R computation on
a refit from the CSV: R's own predict() (lm, glmer, clm, multinom, mblogit, svyglm) or a hand-built X b from the refit's
own terms, averaged over the analysed rows, with numDeriv Jacobians (Richardson extrapolation) for the delta-method SEs
and numDeriv::grad for the slopes; the survey target against survey::svypredmeans (its coefficient part). Refusals are
checked by their stable PRED-* identifiers. Exported prediction code is replayed in a fresh Rscript.

What is and is not rebuilt in Python is asserted from `payload.verification`: with plain terms every analysed row is
rebuilt and averaged in Python; with spline / I() terms the row averages come from R through the stored basis (declared)
and the R-side refit oracle is the independent check.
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
from statexplore.viz import predict_basis as PB  # noqa: E402
from statexplore.viz import render as R  # noqa: E402
from statexplore.viz import style as S  # noqa: E402

from test_a5_viz import _draw, _load, _page, _run  # noqa: E402

SMALL = {"dpi": 72, "width": 4.0, "height": 3.0}


@pytest.fixture
def pdata(tmp_path):
    """48 participants x 5 occasions (the alpha.7 fixture): numeric x, factor g, time, survey weight / PSU, Gaussian y
    with a participant effect, a binary event, a 3-category outcome o (codes 1 < 2 < 3)."""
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


def _csv(path):
    return str(path).replace("\\", "/")


def _oracle(r_worker, code: str, packages=()):
    resp = r_worker.run("sx_result <- local({\n" + code + "\n})", packages=list(packages), timeout=300)
    assert isinstance(resp.result, dict), resp
    return resp.result


def _drawn_ok(r_worker, pay, tmp_path):
    s = S.effective(plot=SMALL)
    assert P.check(pay) == [] and P.prediction_problems(pay) == []
    for eng in ("ggplot2", "base"):
        r_ = R.render(r_worker, pay, s, eng, tmp_path / f"{eng}_{pay.payload_id[:8]}")
        assert R.verify_layers(pay, s, r_["drawn"]) == [], eng


def _mixed(r_session, ds, **kw):
    from statexplore.analysis import mixed

    res, _ = mixed.run(r_session, ds, mixed.MixedSpec(**kw))
    assert res.status.value in ("ok", "warning"), res.messages
    return res


def _rows(out, interval=None):
    return [r for r in out["table"] if interval is None or r["interval"] == interval]


def _num(v):
    return "c(" + ", ".join(repr(float(x)) for x in v) + ")"


# R helpers of the oracles: numerical Jacobians (numDeriv, Richardson) of hand / predict-based averages
_NUM = """
jac <- function(f, b) numDeriv::jacobian(f, b)
dse <- function(J, V) sqrt(diag(J %*% V %*% t(J)))
"""


# ==== (1) spline lm: standardized target, standardized contrast and slopes ==========================================

@pytest.mark.r
def test_req_10_standardized_spline_predictions_slopes_and_contrasts_match_an_independent_r_refit(
        r_session, r_worker, pdata, tmp_path):
    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    spl = _run(r_session, ds, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
    grid = [-2.0, -0.5, 0.0, 1.2]
    # red on alpha.7: PRED-BASIS-AVERAGE refused this target
    out = PR.build(r_worker, spl, PR.GridSpec(values=grid, focal=x, target="average", contrast=(0.0, 1.0)))
    cond = PR.build(r_worker, spl, PR.GridSpec(values=grid, focal=x, settings={g: "b"}))
    lev = PR.build(r_worker, spl, PR.GridSpec(values=["a", "c"], focal=g, target="average", contrast=("a", "c")))
    h = PB.step(PR.assess(spl), x)
    assert h == pytest.approx(1e-5 * (df.x.max() - df.x.min()), rel=1e-12)
    ora = _oracle(r_worker, _NUM + f"""
        d <- utils::read.csv("{_csv(path)}"); d$g <- factor(d$g)
        f <- stats::lm(y ~ g + splines::ns(x, df = 2), data = d)
        tt <- stats::delete.response(stats::terms(f)); V <- stats::vcov(f); b0 <- stats::coef(f)
        at <- function(v, var = "x") {{ nd <- d; nd[[var]] <- if (var == "g") factor(v, levels(d$g)) else v; nd }}
        avg <- function(v, b = b0, var = "x") mean(stats::model.matrix(tt, at(v, var)) %*% b)
        grid <- {_num(grid)}
        est <- sapply(grid, function(v) mean(stats::predict(f, at(v))))        # R's own predict(), averaged
        se <- sapply(grid, function(v) dse(jac(function(b) avg(v, b), b0), V))
        sl <- sapply(grid, function(v) numDeriv::grad(function(z) mean(stats::predict(f, at(z))), v))
        sls <- sapply(grid, function(v) dse(jac(function(b) numDeriv::grad(function(z) avg(z, b), v), b0), V))
        # the ANALYTIC derivative of the natural-spline basis (ns() = B-splines projected on the natural constraint)
        ns0 <- splines::ns(d$x, df = 2); kn <- attr(ns0, "knots"); bk <- attr(ns0, "Boundary.knots")
        Ak <- sort(c(rep(bk, 4), kn)); qc <- qr(t(splines::splineDesign(Ak, bk, 4, c(2, 2))[, -1, drop = FALSE]))
        nsd <- function(z, k) t(qr.qty(qc, t(splines::splineDesign(Ak, z, 4, rep(k, length(z)))[, -1, drop = FALSE])))[,
                                                                                               -(1:2), drop = FALSE]
        ic <- grep("ns(", names(b0), fixed = TRUE); D <- nsd(grid, 1)
        asl <- drop(D %*% b0[ic]); asls <- sqrt(rowSums((D %*% V[ic, ic]) * D))
        same <- max(abs(nsd(grid, 0) - stats::predict(ns0, grid)))           # the formula reproduces ns()
        csl <- sapply(grid, function(v) numDeriv::grad(function(z) stats::predict(f, data.frame(x = z, g = "b")), v))
        et <- as.data.frame(summary(emmeans::emtrends(f, ~ g, var = "x", at = list(x = 1.2, g = "b"))))
        con <- avg(1) - avg(0); cse <- dse(jac(function(b) avg(1, b) - avg(0, b), b0), V)
        lv <- sapply(c("a", "c"), function(v) mean(stats::predict(f, at(v, "g"))))
        lse <- sapply(c("a", "c"), function(v) dse(jac(function(b) avg(v, b, "g"), b0), V))
        list(est = est, se = se, sl = sl, sls = sls, csl = csl, et = et$x.trend[1], ets = et$SE[1], con = con,
             cse = cse, lv = unname(lv), lse = unname(lse), df = stats::df.residual(f), asl = asl, asls = asls,
             same = same)""", ["emmeans", "numDeriv"])
    rows = _rows(out)
    assert [r["x"] for r in rows] == grid and all(r["interval"] == "confidence (standardized mean)" for r in rows)
    assert [r["estimate"] for r in rows] == pytest.approx(ora["est"], rel=1e-9)
    assert [r["se"] for r in rows] == pytest.approx(ora["se"], rel=1e-7)
    q = sst.t.ppf(0.975, ora["df"])
    assert [r["upper"] - r["estimate"] for r in rows] == pytest.approx([q * s for s in ora["se"]], rel=1e-7)
    me = out["marginal"]
    assert me["x"] == grid and "central difference" in me["method"]
    assert ora["same"] < 1e-12
    assert me["effect"] == pytest.approx(ora["asl"], rel=1e-7)           # analytic derivative (truncation O(h^2))
    assert me["se"] == pytest.approx(ora["asls"], rel=1e-7)
    assert me["effect"] == pytest.approx(ora["sl"], rel=1e-6)            # numDeriv (Richardson) on R's predict()
    assert me["se"] == pytest.approx(ora["sls"], rel=1e-5)
    assert cond["marginal"]["effect"] == pytest.approx(ora["csl"], rel=1e-7, abs=1e-9)
    # emtrends: a third, coarser implementation (its own difference step, 0.001 x range): agreement to its truncation
    assert cond["marginal"]["effect"][-1] == pytest.approx(ora["et"], rel=5e-3)
    assert cond["marginal"]["se"][-1] == pytest.approx(ora["ets"], rel=5e-3)
    c = out["contrast"]
    assert c["measure"].startswith("difference of the standardized means") and c["estimate"] == pytest.approx(
        ora["con"], rel=1e-9) and c["se"] == pytest.approx(ora["cse"], rel=1e-7)
    assert [r["estimate"] for r in _rows(lev)] == pytest.approx(ora["lv"], rel=1e-9)
    assert [r["se"] for r in _rows(lev)] == pytest.approx(ora["lse"], rel=1e-7)
    assert lev["marginal"] is None                                       # no slope of a factor
    pay = out["payload"]
    assert "standardized" in pay.title and "average of the inverse link" in pay.title
    # declared: spline rows and their row averages are not rebuilt in Python (the refit above is the check)
    assert any("NOT rebuilt in Python" in v and "standardized averages" in v for v in pay.verification)
    assert P.effect_problems(pay, out["contrast"], out["marginal"]) == []
    _drawn_ok(r_worker, pay, tmp_path)
    _drawn_ok(r_worker, lev["payload"], tmp_path)


# ==== (2) mixed (fixed part), GEE, MMRM: standardized, contrasts, slopes; 42A-01 labels ===========================

@pytest.mark.r
def test_req_10_mixed_gee_and_mmrm_standardized_slopes_contrasts_match_refits_with_42a_01_labels(
        r_session, r_worker, pdata, tmp_path):
    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    lmer = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x", "g"])
    glmer = _mixed(r_session, ds, outcome="ev", id="id", time="time", predictors=["x"], family="binomial")
    gee = _mixed(r_session, ds, outcome="y", id="id", time="time", predictors=["x", "g"], estimator="gee",
                 random="none")
    mmrm = _mixed(r_session, ds, outcome="y", id="id", time="time", time_type="categorical", predictors=["x"],
                  residual="unstructured", random="none")
    assert PR.assess(mmrm).ok and PR.assess(mmrm).basis["class"] == "mmrm"   # red on alpha.7: PRED-MIXED (no basis)
    tv = [0.0, 1.5, 4.0]
    common = _NUM + f"d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)\n"
    avg_r = """
        at <- function(v, var) { nd <- d; nd[[var]] <- v; nd }
        avg <- function(v, b, var) mean(INV(stats::model.matrix(FF, at(v, var)) %*% b))
        est <- sapply(grid, function(v) avg(v, b0, VAR))
        se <- sapply(grid, function(v) dse(jac(function(b) avg(v, b, VAR), b0), V))
        sl <- sapply(grid, function(v) numDeriv::grad(function(z) avg(z, b0, VAR), v))
        sls <- sapply(grid, function(v) dse(jac(function(b) numDeriv::grad(function(z) avg(z, b, VAR), v), b0), V))
        con <- avg(grid[3], b0, VAR) - avg(grid[1], b0, VAR)
        cse <- dse(jac(function(b) avg(grid[3], b, VAR) - avg(grid[1], b, VAR), b0), V)
        list(est = est, se = se, sl = sl, sls = sls, con = con, cse = cse, b = unname(b0), nat = NAT)"""
    cases = (
        (lmer, "sx_time", tv, "m <- lme4::lmer(y ~ time * (x + g) + (1 | id), data = d); b0 <- lme4::fixef(m); "
         "V <- as.matrix(stats::vcov(m)); FF <- ~ time * (x + g); INV <- identity",
         "time", "mean(stats::predict(m, at(grid[2], 'time'), re.form = NA))", 1e-4, "lmer"),
        (glmer, "sx_time", tv, "m <- lme4::glmer(ev ~ time * x + (1 | id), data = d, family = stats::binomial()); "
         "b0 <- lme4::fixef(m); V <- as.matrix(stats::vcov(m)); FF <- ~ time * x; INV <- stats::plogis",
         "time", "mean(stats::predict(m, at(grid[2], 'time'), re.form = NA, type = 'response'))", 1e-4, "glmer"),
        (gee, x, [-1.0, 0.0, 1.0], "m <- geepack::geeglm(y ~ time * (x + g), id = id, data = d, corstr = "
         "'exchangeable', waves = time + 1); b0 <- stats::coef(m); V <- m$geese$vbeta; FF <- ~ time * (x + g); "
         "INV <- identity", "x", "mean(stats::predict(m, at(grid[2], 'x'), type = 'response'))", 1e-5, "geeglm"),
        (mmrm, x, [-1.0, 0.0, 1.0], "d$sx_time <- factor(d$time); d$sx_id <- factor(d$id); "
         "m <- mmrm::mmrm(y ~ sx_time * x + us(sx_time | sx_id), data = d); b0 <- stats::coef(m); "
         "V <- as.matrix(stats::vcov(m)); FF <- ~ sx_time * x; INV <- identity",
         "x", "avg(grid[2], b0, 'x')", 1e-4, "mmrm"),
    )
    for res, focal, grid, fit, var, nat, tol, cls in cases:
        e = PR.assess(res)
        assert e.ok and e.basis["class"] == cls, e.reason
        out = PR.build(r_worker, res, PR.GridSpec(values=grid, focal=focal, target="average",
                                                  contrast=(grid[0], grid[2])))
        ora = _oracle(r_worker, common + fit + f"\ngrid <- {_num(grid)}\n"
                      + avg_r.replace("VAR", repr(var)).replace("NAT", nat),
                      ["lme4", "geepack", "mmrm", "numDeriv"])
        assert sorted(e.basis["coef"]) == pytest.approx(sorted(ora["b"]), rel=2e-5, abs=1e-7)   # the same model
        rows = _rows(out)
        assert [r["estimate"] for r in rows] == pytest.approx(ora["est"], rel=tol, abs=1e-6), cls
        assert rows[1]["estimate"] == pytest.approx(ora["nat"], rel=tol, abs=1e-6), cls     # R's own predict()
        assert [r["se"] for r in rows] == pytest.approx(
            [s / (m * (1 - m)) if cls == "glmer" else s for s, m in zip(ora["se"], ora["est"])], rel=10 * tol), cls
        assert out["marginal"]["effect"] == pytest.approx(ora["sl"], rel=tol, abs=1e-6), cls
        assert out["marginal"]["se"] == pytest.approx(ora["sls"], rel=10 * tol), cls
        assert out["contrast"]["estimate"] == pytest.approx(ora["con"], rel=tol, abs=1e-6), cls
        assert out["contrast"]["se"] == pytest.approx(ora["cse"], rel=10 * tol), cls
        pay = out["payload"]
        notes = " ".join(pay.notes)
        assert "standardized" in pay.title and all(r["df"] is None for r in rows)      # normal quantile, stated
        # 42A-01: labelled model-based / robust z interval, no false exact small-sample claim, no PI
        assert "normal-quantile (z)" in notes and "not an exact small-sample interval" in notes, cls
        if cls == "glmer":
            assert "NOT marginal over the random effects" in pay.title
        if cls == "lmer":
            assert "identity link: the population-averaged mean" in pay.title
        if cls == "geeglm":
            assert "robust (sandwich)" in notes and "robust sandwich" in pay.interval
        with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
            PR.validate(res, PR.GridSpec(values=grid, focal=focal, interval="prediction"))
        assert P.effect_problems(pay, out["contrast"], out["marginal"]) == []
        _drawn_ok(r_worker, pay, tmp_path)
    # MMRM conditional and population targets (identity link: the same numbers, labelled) against the refit
    o1 = PR.build(r_worker, mmrm, PR.GridSpec(values=[-1.0, 1.0], focal=x, settings={"sx_time": "2"},
                                              contrast=(-1.0, 1.0)))
    o2 = PR.build(r_worker, mmrm, PR.GridSpec(values=[-1.0, 1.0], focal=x, settings={"sx_time": "2"},
                                              target="population"))
    oc = _oracle(r_worker, common + """
        d$sx_time <- factor(d$time); d$sx_id <- factor(d$id)
        m <- mmrm::mmrm(y ~ sx_time * x + us(sx_time | sx_id), data = d)
        e <- as.data.frame(summary(emmeans::emmeans(m, ~ x, at = list(x = c(-1, 1), sx_time = "2"))))
        list(est = e$emmean, se = e$SE)""", ["mmrm", "emmeans"])
    for o in (o1, o2):
        assert [r["estimate"] for r in _rows(o)] == pytest.approx(oc["est"], rel=1e-4)
        assert [r["se"] for r in _rows(o)] == pytest.approx(oc["se"], rel=1e-3)
    assert "population-averaged" in o2["payload"].title and "marginal model" in " ".join(o2["payload"].notes)
    # lmer slope in time is linear: the central difference equals the analytic slope (b_time + b_time:x x + ...)
    e = PR.assess(lmer)
    lo = PR.build(r_worker, lmer, PR.GridSpec(values=tv, focal="sx_time", settings={x: 0.3, g: "c"}))
    b = dict(zip(e.basis["X_names"], e.basis["coef"]))
    exact = b["sx_time"] + 0.3 * b[f"sx_time:{x}"] + b[f"sx_time:{g}c"]
    assert lo["marginal"]["effect"] == pytest.approx([exact] * 3, rel=1e-9)
    # glmer / clmm / mblogit population target: refused (no automatic random-effect integration)
    with pytest.raises(P.PayloadError, match="PRED-MIXED-MARGINAL"):
        PR.validate(glmer, PR.GridSpec(values=tv, focal="sx_time", target="population"))


# ==== (3) survey-weighted standardized predictions =================================================================

@pytest.mark.r
def test_req_10_survey_standardized_predictions_match_svypredmeans_coefficient_part_and_design_df(
        r_session, r_worker, pdata, tmp_path):
    from statexplore.analysis import survey as SV

    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    d = SV.SurveyDesign(weight="w", psu="psu")
    common = _NUM + f"d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)\n" \
                    "des <- survey::svydesign(ids = ~psu, weights = ~w, data = d)\n"
    for kind, resp, fam, inv in (("linear", "y", "stats::gaussian()", "identity"),
                                 ("logistic", "ev", "stats::quasibinomial()", "stats::plogis")):
        res, _ = SV.run(r_session, ds, d, kind, ["x", "g"], outcome=resp)
        e = PR.assess(res)
        assert e.ok and len(e.basis["row_weights"]) == len(df)
        lev = PR.build(r_worker, res, PR.GridSpec(values=["a", "b", "c"], focal=g, target="average",
                                                  contrast=("a", "c")))
        num = PR.build(r_worker, res, PR.GridSpec(values=[-1.0, 0.5], focal=x, target="average"))
        ora = _oracle(r_worker, common + f"""
            m <- survey::svyglm({resp} ~ x + g, design = des, family = {fam})
            m0 <- survey::svyglm({resp} ~ x, design = des, family = {fam})
            pm <- survey::svypredmeans(m0, ~g)                        # Korn-Graubard predictive margins
            vv <- attr(pm, "var"); part <- attr(vv, "parts")[[1]]     # its coefficient (model) part
            o <- match(c("a", "b", "c"), names(pm))
            w <- stats::weights(des, "sampling"); b0 <- stats::coef(m); V <- stats::vcov(m)
            tt <- stats::delete.response(stats::terms(m))
            avg <- function(v, b) {{ nd <- d; nd$x <- v; sum(w * {inv}(stats::model.matrix(tt, nd) %*% b)) / sum(w) }}
            est <- sapply(c(-1, 0.5), function(v) {{ nd <- d; nd$x <- v
              sum(w * stats::predict(m, nd, type = "response")) / sum(w) }})
            se <- sapply(c(-1, 0.5), function(v) dse(jac(function(b) avg(v, b), b0), V))
            list(pm = unname(as.numeric(pm)[o]), part = unname(sqrt(diag(part))[o]),
                 full = unname(sqrt(diag(vv))[o]), est = est, se = se, df = m$df.residual)""",
                      ["survey", "numDeriv"])
        rows = _rows(lev)
        assert [r["estimate"] for r in rows] == pytest.approx(ora["pm"], rel=1e-9)
        sresp = [(r["estimate"] * (1 - r["estimate"]) if kind == "logistic" else 1.0) * r["se"] for r in rows]
        assert sresp == pytest.approx(ora["part"], rel=1e-7)          # = the svypredmeans coefficient part
        assert all(a < b for a, b in zip(ora["part"], ora["full"]))   # the full design variance is larger: not claimed
        assert [r["estimate"] for r in _rows(num)] == pytest.approx(ora["est"], rel=1e-9)
        nr = _rows(num)
        nresp = [(r["estimate"] * (1 - r["estimate"]) if kind == "logistic" else 1.0) * r["se"] for r in nr]
        assert nresp == pytest.approx(ora["se"], rel=1e-6)
        assert all(r["df"] == ora["df"] for r in nr)                    # t on the residual design df
        pay = num["payload"]
        assert "weighted by the fit's survey weights" in pay.title and "PRED-SURVEY-MARGIN-VARIANCE" in pay.interval
        assert "residual design df" in pay.interval
        assert P.effect_problems(lev["payload"], lev["contrast"], lev["marginal"]) == []
        _drawn_ok(r_worker, pay, tmp_path)
    # an alpha.7 survey basis (no row weights) is refused for this target, not silently averaged unweighted
    old = copy.deepcopy(res)
    del old.values["pred_basis"]["row_weights"]
    with pytest.raises(P.PayloadError, match="PRED-SURVEY-AVERAGE"):
        PR.validate(old, PR.GridSpec(values=[0.0], focal=x, target="average"))
    assert PR.validate(old, PR.GridSpec(values=[0.0], focal=x))[0].ok              # conditional unchanged


# ==== (4) ordinal / multinomial: standardized class probabilities, class contrasts and class slopes ===============

_CLASS_R = """
Pr <- function(th, nd) {                       # class probabilities from the refit's parameter vector (hand-built)
  X <- stats::model.matrix(~ x + g, nd)
  if (KIND == "clm") { k1 <- length(m$alpha); a <- th[1:k1]; b <- th[-(1:k1)]
    F <- stats::plogis(outer(-drop(X[, -1, drop = FALSE] %*% b), a, "+")); cbind(F, 1) - cbind(0, F)
  } else { B <- matrix(th, nrow = 2, byrow = TRUE); E <- cbind(0, X %*% t(B)); exp(E) / rowSums(exp(E)) }
}
at <- function(v, var) { nd <- d; nd[[var]] <- if (var == "g") factor(v, levels(d$g)) else v; nd }
avgP <- function(th, v, var) colMeans(Pr(th, at(v, var)))
nat <- function(v, var) { nd <- at(v, var)
  colMeans(if (KIND == "clm") stats::predict(m, newdata = nd[, c("x", "g")], type = "prob")$fit else
           stats::predict(m, nd, type = "probs")) }
cov <- function(v, var) { J <- jac(function(t) avgP(t, v, var), th0); J %*% V %*% t(J) }
"""


@pytest.mark.r
def test_req_10_class_probabilities_standardized_contrasts_and_slopes_match_refits_with_joint_covariance(
        r_session, r_worker, pdata, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    df, ds, path = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    ds.set_variable_field("o", "measure", "ordinal")
    clm, _ = run_analysis(r_session, ds, BY_KEY["ordinal_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    ds.set_variable_field("o", "measure", "nominal")
    mn, _ = run_analysis(r_session, ds, BY_KEY["multinom_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    for res, kind, fit in (
            (clm, "clm", "d$o <- factor(d$o, ordered = TRUE); m <- ordinal::clm(o ~ x + g, data = d); "
                         "th0 <- c(m$alpha, m$beta); V <- stats::vcov(m)[names(th0), names(th0)]"),
            # B2-STAT-D03 (beta.3): the oracle is the maximum-likelihood fit (nnet's default reltol 1e-8 stop, which this
            # oracle used, is ~1e-6 off in a probability; the app now fits to the maximum); tolerances unchanged
            (mn, "multinom", "d$o <- factor(d$o); m <- nnet::multinom(o ~ x + g, data = d, trace = FALSE, Hess = TRUE, "
                             "maxit = 5000, reltol = 1e-14); th0 <- as.vector(t(stats::coef(m))); V <- stats::vcov(m)")):
        avg = PR.build(r_worker, res, PR.GridSpec(values=[-1.0, 0.5], focal=x, target="average", contrast=(-1.0, 0.5)))
        con = PR.build(r_worker, res, PR.GridSpec(values=[-1.0, 0.5], focal=x, settings={g: "b"},
                                                  contrast=(-1.0, 0.5)))
        lev = PR.build(r_worker, res, PR.GridSpec(values=["a", "c"], focal=g, target="average", contrast=("a", "c")))
        ora = _oracle(r_worker, _NUM + f"d <- utils::read.csv('{_csv(path)}'); d$g <- factor(d$g)\n" + fit
                      + _CLASS_R.replace("KIND", repr(kind)) + """
            S1 <- cov(-1, "x"); S2 <- cov(0.5, "x")
            Jd <- jac(function(t) avgP(t, 0.5, "x") - avgP(t, -1, "x"), th0)
            Jc <- jac(function(t) colMeans(Pr(t, data.frame(x = 0.5, g = factor("b", levels(d$g))))) -
                                  colMeans(Pr(t, data.frame(x = -1, g = factor("b", levels(d$g))))), th0)
            Jl <- jac(function(t) avgP(t, "c", "g") - avgP(t, "a", "g"), th0)
            slo <- function(v) jac(function(z) avgP(th0, z, "x"), v)           # d P / d x, standardized (Richardson)
            sls <- function(v) dse(jac(function(t) drop(jac(function(z) avgP(t, z, "x"), v)), th0), V)
            list(p1 = nat(-1, "x"), p2 = nat(0.5, "x"), h1 = avgP(th0, -1, "x"), se1 = sqrt(diag(S1)),
                 se2 = sqrt(diag(S2)), rs = max(abs(rowSums(S1))), dif = nat(0.5, "x") - nat(-1, "x"),
                 dse = dse(Jd, V), cdse = dse(Jc, V), cdif = colMeans(Pr(th0, data.frame(x = 0.5,
                 g = factor("b", levels(d$g))))) - colMeans(Pr(th0, data.frame(x = -1, g = factor("b", levels(d$g))))),
                 ldif = nat("c", "g") - nat("a", "g"), ldse = dse(Jl, V), sl = drop(slo(-1)), sls = sls(-1))""",
                      ["ordinal", "nnet", "numDeriv"])
        assert ora["p1"] == pytest.approx(ora["h1"], rel=1e-10)          # hand-built P = R's own predict()
        assert ora["rs"] < 1e-12                                          # the oracle's joint covariance: rows sum 0
        rows = _rows(avg)
        assert [(r["x"], r["class"]) for r in rows] == [(v, c) for v in (-1.0, 0.5) for c in ("1", "2", "3")]
        assert [r["estimate"] for r in rows] == pytest.approx(ora["p1"] + ora["p2"], rel=1e-5, abs=1e-7)
        assert [r["se"] for r in rows] == pytest.approx(ora["se1"] + ora["se2"], rel=1e-3, abs=1e-6)
        for v in (-1.0, 0.5):
            assert abs(math.fsum(r["estimate"] for r in rows if r["x"] == v) - 1) < 1e-13
        for out, dif, dse in ((avg, ora["dif"], ora["dse"]), (con, ora["cdif"], ora["cdse"]),
                              (lev, ora["ldif"], ora["ldse"])):
            c = out["contrast"]
            assert [k["class"] for k in c["classes"]] == ["1", "2", "3"]            # explicit stored class order
            assert [k["estimate"] for k in c["classes"]] == pytest.approx(dif, rel=1e-5, abs=1e-7)
            assert [k["se"] for k in c["classes"]] == pytest.approx(dse, rel=1e-3, abs=1e-6)
            assert abs(math.fsum(k["estimate"] for k in c["classes"])) < 1e-13         # differences sum to zero
            assert P.effect_problems(out["payload"], c, out["marginal"]) == []
        me = avg["marginal"]
        assert me["class"][:3] == ["1", "2", "3"] and me["x"][:3] == [-1.0] * 3
        assert me["effect"][:3] == pytest.approx(ora["sl"], rel=1e-5, abs=1e-7)
        assert me["se"][:3] == pytest.approx(ora["sls"], rel=1e-3, abs=1e-6)
        assert abs(math.fsum(me["effect"][:3])) < 1e-9
        assert any("Jacobian columns sum to zero" in v for v in avg["payload"].verification)
        assert any("every analysed row rebuilt and averaged in Python" in v for v in avg["payload"].verification)
        _drawn_ok(r_worker, avg["payload"], tmp_path)
        _drawn_ok(r_worker, lev["payload"], tmp_path)
    # an edited Jacobian entry / class contrast of R's output is refused by the independent recomputation
    e, gs = PR.validate(clm, PR.GridSpec(values=[-1.0, 0.5], focal=x, target="average", contrast=(-1.0, 0.5)))
    raw = r_worker.run(PB.r_code(clm, e, gs), packages=[]).result
    PB.verify_output(clm, e, gs, raw)
    for path_, delta in ((("J", 0, 3), 1e-7), (("contrast", "response", 0), 1e-9)):
        bad = copy.deepcopy(raw)
        node = bad
        for k in path_[:-1]:
            node = node[k]
        node[path_[-1]] += delta
        with pytest.raises(P.PayloadError, match="PRED-OUTPUT"):
            PB.verify_output(clm, e, gs, bad)


# ==== (5) clmm and mblogit: class probabilities with random effects = 0 (new bases) =================================

@pytest.mark.r
def test_req_10_clmm_and_mblogit_fixed_part_class_probabilities_match_refits(r_session, r_worker, pdata, tmp_path):
    df, ds, path = pdata
    x = _a(ds, "x")
    ds.set_variable_field("o", "measure", "ordinal")
    clmm = _mixed(r_session, ds, outcome="o", id="id", time="time", predictors=["x"], family="ordinal")
    ds.set_variable_field("o", "measure", "nominal")
    mbl = _mixed(r_session, ds, outcome="o", id="id", time="time", predictors=["x"], family="multinomial")
    common = _NUM + f"d <- utils::read.csv('{_csv(path)}')\n"
    for res, cls, fit in (
            (clmm, "clmm", "d$o <- factor(d$o, ordered = TRUE); m <- ordinal::clmm(o ~ time * x + (1 | id), data = d, "
                           "link = 'logit'); th0 <- c(m$alpha, m$beta); V <- as.matrix(stats::vcov(m))[names(th0), "
                           "names(th0)]; nat <- NULL"),
            (mbl, "mblogit", "d$o <- factor(d$o); m <- mclogit::mblogit(o ~ time * x, random = ~ 1 | id, data = d, "
                             "method = 'PQL'); B0 <- m$coefmat; nm <- paste0(rep(rownames(B0), each = ncol(B0)), '~', "
                             "rep(colnames(B0), nrow(B0))); th0 <- as.vector(t(B0)); V <- as.matrix(stats::vcov(m))"
                             "[nm, nm]")):
        e = PR.assess(res)
        assert e.ok and e.basis["class"] == cls, e.reason                    # red on alpha.7: PRED-MIXED
        out = PR.build(r_worker, res, PR.GridSpec(values=[-1.0, 1.0], focal=x, settings={"sx_time": 2.0},
                                                  contrast=(-1.0, 1.0)))
        avg = PR.build(r_worker, res, PR.GridSpec(values=[-1.0, 1.0], focal=x, target="average"))
        ora = _oracle(r_worker, common + fit + f"""
            K <- 3
            Pr <- function(th, nd) {{ X <- stats::model.matrix(~ time * x, nd)
              if ({cls!r} == "clmm") {{ a <- th[1:2]; b <- th[-(1:2)]
                F <- stats::plogis(outer(-drop(X[, -1, drop = FALSE] %*% b), a, "+")); cbind(F, 1) - cbind(0, F)
              }} else {{ B <- matrix(th, nrow = 2, byrow = TRUE); E <- cbind(0, X %*% t(B)); exp(E) / rowSums(exp(E)) }} }}
            one <- function(v) data.frame(time = 2, x = v)
            p <- lapply(c(-1, 1), function(v) drop(Pr(th0, one(v))))
            se <- lapply(c(-1, 1), function(v) dse(jac(function(t) drop(Pr(t, one(v))), th0), V))
            at <- function(v) {{ nd <- d; nd$x <- v; nd }}
            pa <- lapply(c(-1, 1), function(v) colMeans(Pr(th0, at(v))))
            sa <- lapply(c(-1, 1), function(v) dse(jac(function(t) colMeans(Pr(t, at(v))), th0), V))
            cd <- p[[2]] - p[[1]]; cs <- dse(jac(function(t) drop(Pr(t, one(1))) - drop(Pr(t, one(-1))), th0), V)
            np <- if ({cls!r} == "mblogit") as.vector(t(stats::predict(m, newdata = cbind(one(c(-1, 1)), id = 1),
                    type = "response", conditional = FALSE))) else NULL     # mclogit's own predict, RE not included
            list(p = unlist(p), se = unlist(se), pa = unlist(pa), sa = unlist(sa), cd = cd, cs = cs, np = np,
                 th = unname(th0))""", ["ordinal", "mclogit", "numDeriv"])
        rows = _rows(out)
        assert [r["estimate"] for r in rows] == pytest.approx(ora["p"], rel=1e-4, abs=1e-6), cls
        assert [r["se"] for r in rows] == pytest.approx(ora["se"], rel=2e-3, abs=1e-6), cls
        if cls == "mblogit":
            assert [r["estimate"] for r in rows] == pytest.approx(ora["np"], rel=1e-4, abs=1e-6)   # predict(), RE 0
        assert [r["estimate"] for r in _rows(avg)] == pytest.approx(ora["pa"], rel=1e-4, abs=1e-6), cls
        assert [r["se"] for r in _rows(avg)] == pytest.approx(ora["sa"], rel=2e-3, abs=1e-6), cls
        c = out["contrast"]["classes"]
        assert [k["estimate"] for k in c] == pytest.approx(ora["cd"], rel=1e-4, abs=1e-6)
        assert [k["se"] for k in c] == pytest.approx(ora["cs"], rel=2e-3, abs=1e-6)
        pay = out["payload"]
        assert "random effects = 0" in pay.title and "NOT marginal over the random effects" in pay.title
        assert "normal-quantile (z)" in " ".join(pay.notes)
        assert pay.series_order == ["1", "2", "3"]
        for bad in (PR.GridSpec(values=[0.0], focal=x, target="population"),):
            with pytest.raises(P.PayloadError, match="PRED-MIXED-MARGINAL"):
                PR.validate(res, bad)
        with pytest.raises(P.PayloadError, match="PRED-PI-UNSUPPORTED"):
            PR.validate(res, PR.GridSpec(values=[0.0], focal=x, interval="prediction"))
        _drawn_ok(r_worker, pay, tmp_path)
        _drawn_ok(r_worker, avg["payload"], tmp_path)


# ==== (6) enumerated refusals (42A-03): each individually, with its stable id and reason ===========================

@pytest.mark.r
def test_42a_03_remaining_refusals_are_individual_with_stable_ids_and_no_hidden_fit(r_session, r_worker, pdata):
    from statexplore.core.schema import AnalysisResult, EngineInfo

    from test_a6_viz import _Spy

    df, ds, _ = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    # historical records without a basis: kept unchanged, refused per engine; an explicit refit is a separate result
    for eng in ("mmrm", "clmm", "mblogit", "lme4"):
        r = AnalysisResult(kind="mixed_model", title=eng, engine=EngineInfo("R", ""), script="",
                           inputs={"spec": {"engine": eng}})
        el = PR.assess(r)
        assert el.capability == "PRED-MIXED" and ("historical" in el.reason and "never refits" in el.reason)
        assert el.reason.startswith(f"this {eng} fit") == (eng != "lme4")
    for kind, cap in (("ordinal_reg", "PRED-CLASS-PROB"), ("multinom_reg", "PRED-CLASS-PROB"),
                      ("survey", "PRED-SURVEY")):
        assert PR.assess(AnalysisResult(kind=kind, title=kind, engine=EngineInfo("R", ""), script="",
                                        inputs={})).capability == cap
    gee = AnalysisResult(kind="mixed_model", title="g", engine=EngineInfo("R", ""), script="",
                         inputs={"spec": {"engine": "geepack"}})
    assert PR.assess(gee).capability == "PRED-GEE"
    # more than 20,000 analysed rows: rows not stored -> the basis cannot be checked (budget refusal), every target
    spl = _run(r_session, ds, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
    big = copy.deepcopy(spl)
    big.values["pred_basis"]["rows"] = "omitted"
    assert PR.assess(big).capability == "PRED-NO-ROWS" and "storage limit" in PR.assess(big).reason
    # the standardized row budget
    with pytest.raises(P.PayloadError, match="PRED-BUDGET"):
        PR.validate(spl, PR.GridSpec(values=[float(i) / 1000 for i in range(1000)], focal=x, target="average"))
    # a standardized request with other predictors set, a PI of a standardized mean: refused before R
    spy = _Spy()
    for bad, cap in ((PR.GridSpec(values=[0.0], focal=x, target="average", settings={g: "b"}), "PRED-REQUEST"),
                     (PR.GridSpec(values=[0.0], focal=x, target="average", interval="prediction"),
                      "PRED-PI-UNSUPPORTED"),
                     (PR.GridSpec(values=[0.0], focal=x, target="population"), "PRED-REQUEST")):
        with pytest.raises(P.PayloadError, match=cap):
            PR.build(spy, spl, bad)
    assert spy.calls == 0                                       # nothing reached R; no fit at all on this route
    for code in (PB.r_code(spl, *PR.validate(spl, PR.GridSpec(values=[0.0, 1.0], focal=x, target="average",
                                                              contrast=(0.0, 1.0)))),):
        assert not any(f in code for f in ("lm(", "glm(", "lmer(", "read.csv", "svyglm(", "update("))


# ==== (7) replay: the exported prediction code of the new routes in a fresh Rscript ===============================

@pytest.mark.r
def test_req_10_standardized_contrast_and_slope_code_replays_in_a_fresh_rscript(r_session, r_worker, pdata, tmp_path):
    from statexplore.analysis import survey as SV
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.rbridge.locate import DEFAULT_R_LIB, find_rscript
    from statexplore.viz import export as X

    df, ds, _ = pdata
    x, g = _a(ds, "x"), _a(ds, "g")
    spl = _run(r_session, ds, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
    ds.set_variable_field("o", "measure", "ordinal")
    clm, _ = run_analysis(r_session, ds, BY_KEY["ordinal_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    svy, _ = SV.run(r_session, ds, SV.SurveyDesign(weight="w", psu="psu"), "logistic", ["x", "g"], outcome="ev")
    mmrm = _mixed(r_session, ds, outcome="y", id="id", time="time", time_type="categorical", predictors=["x"],
                  residual="unstructured", random="none")
    env = dict(os.environ, R_LIBS=str(DEFAULT_R_LIB), R_LIBS_USER=str(DEFAULT_R_LIB))
    cases = ((spl, PR.GridSpec(values=[-1.0, 0.0, 1.0], focal=x, target="average", contrast=(0.0, 1.0))),
             (clm, PR.GridSpec(values=["a", "c"], focal=g, target="average", contrast=("a", "c"))),
             (clm, PR.GridSpec(values=[-1.0, 0.5], focal=x, settings={g: "b"}, contrast=(-1.0, 0.5))),
             (svy, PR.GridSpec(values=[-1.0, 1.0], focal=x, target="average")),
             (mmrm, PR.GridSpec(values=[-1.0, 1.0], focal=x, target="population")))
    for k, (res, gs) in enumerate(cases):
        out = PR.build(r_worker, res, gs)
        folder = tmp_path / f"replay{k}"
        folder.mkdir()
        (folder / "predict.R").write_text(out["code"] + "\ncat(jsonlite::toJSON(sx_result, digits = I(17), "
                                          "auto_unbox = TRUE, null = 'null'), file = 'out.json')\n", encoding="utf-8")
        r = subprocess.run([str(find_rscript()), "--vanilla", "predict.R"], cwd=folder, capture_output=True, text=True,
                           env=env, timeout=300)
        assert r.returncode == 0, r.stderr
        fresh = json.loads((folder / "out.json").read_text(encoding="utf-8"))
        e, gsv = PR.validate(res, gs)
        again = PB.verify_output(res, e, gsv, fresh)
        asm = PB.assemble(res, e, gsv, again)
        assert asm["payload"].payload_id == out["payload"].payload_id
        assert json.dumps(asm["contrast"], sort_keys=True) == json.dumps(out["contrast"], sort_keys=True)
        assert json.dumps(asm["marginal"], sort_keys=True) == json.dumps(out["marginal"], sort_keys=True)
        if k in (0, 1):
            ex = X.export(r_worker, out["payload"], S.effective(plot=SMALL), "ggplot2", folder, "png",
                          include_data=True, consent=True)
            (ex["folder"] / "figure.png").unlink()
            r2 = subprocess.run([str(find_rscript()), "--vanilla", "draw_figure.R"], cwd=ex["folder"],
                                capture_output=True, text=True, env=env, timeout=180)
            assert r2.returncode == 0, r2.stderr
            assert (ex["folder"] / "figure.png").is_file()


# ==== (8) Studio: the existing target / contrast controls reach the new routes (real Qt signals) ==================

@pytest.mark.r
def test_req_10_studio_standardized_class_contrast_and_slopes_through_existing_controls(qtbot, pdata):
    from PySide6.QtCore import Qt

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    df, ds, _ = pdata
    ds.set_variable_field("o", "measure", "ordinal")
    st, page = _page(qtbot, ds)
    sess = st.r_session()
    clm, _ = run_analysis(sess, ds, BY_KEY["ordinal_reg"], {"dependent": ["o"], "predictors": ["x", "g"]}, {})
    st.add_result(clm, {})
    page.mode.setCurrentIndex(page.mode.findData("result"))
    page.result_combo.setCurrentIndex(page.result_combo.findData(clm.id))
    page.panel_combo.setCurrentIndex(page.panel_combo.findData("grid"))
    page.grid_focal.setCurrentIndex(page.grid_focal.findData(_a(ds, "x")))
    page.grid_target.setFocus()
    page.grid_target.setCurrentIndex(page.grid_target.findData("average"))       # the existing target combo
    page.grid_n.setValue(4)
    qtbot.keyClicks(page.grid_c1, "-1")
    qtbot.keyClicks(page.grid_c2, "1")
    _draw(qtbot, page)
    p = page.last["payload"]
    assert page.last["problems"] == [[]] and p.spec["grid"]["target"] == "average" and "standardized" in p.title
    html = page.teach.toHtml()
    assert "difference in class probability" in html and "category" in html and "central difference" in html
    ct = page.grid_out["contrast"]
    assert [c["class"] for c in ct["classes"]] == ["1", "2", "3"]
    # the conditional target by the same combo: settings are used again; the payload changes identity
    page.grid_target.setCurrentIndex(page.grid_target.findData("conditional"))
    assert "settings changed" in page.snapshot_problem()
    _draw(qtbot, page)
    assert page.last["payload"].spec["grid"]["target"] == "conditional" and page.last["payload"].payload_id != \
        p.payload_id
    st.cleanup()
    del Qt


# ==== (9) payload checks of the new effects (pure Python) ===========================================================

def test_req_10_effect_checks_cover_class_contrasts_slopes_and_standardized_labels():
    L = P.Layer
    rows = {"series": ["1", "2", "3"], "x": [1.0] * 3, "y": [0.2, 0.3, 0.5], "lo": [0.1] * 3, "hi": [0.9] * 3}
    pay = P.Payload("fitted_prediction_grid", "fitted", "t standardized", {},
                    {"classes": ["1", "2", "3"], "grid": {"values": [1.0], "target": "average"}},
                    [L("band", "ribbon", "model", "b", {k: rows[k] for k in ("series", "x", "lo", "hi")}),
                     L("fit", "line", "model", "f", {k: rows[k] for k in ("series", "x", "y")})],
                    series_order=["1", "2", "3"], scale="probability scale", interval="95% ...")

    def con(ests=(-0.1, 0.04, 0.06), classes=("1", "2", "3")):
        return {"classes": [{"class": c, "estimate": e, "se": 0.01, "lo": e - 0.02, "hi": e + 0.02}
                            for c, e in zip(classes, ests)]}

    def me(eff=(-0.1, 0.04, 0.06), cls=("1", "2", "3"), xs=(1.0, 1.0, 1.0)):
        return {"x": list(xs), "class": list(cls), "effect": list(eff), "lo": [e - 1 for e in eff],
                "hi": [e + 1 for e in eff]}
    assert P.effect_problems(pay, con(), me()) == []
    assert any("sum to zero" in b for b in P.effect_problems(pay, con(ests=(-0.1, 0.04, 0.07)), None))
    assert any("stored order" in b for b in P.effect_problems(pay, con(classes=("2", "1", "3")), None))
    assert any("[-1, 1]" in b for b in P.effect_problems(pay, con(ests=(-1.5, 0.75, 0.75)), None))
    assert any("sum to zero" in b for b in P.effect_problems(pay, None, me(eff=(-0.1, 0.04, 0.5))))
    assert any("grid values" in b for b in P.effect_problems(pay, None, me(xs=(2.0, 2.0, 2.0))))
    bad = me()
    bad["lo"][0] = 0.0
    assert any("outside its interval" in b for b in P.effect_problems(pay, None, bad))
    unl = copy.deepcopy(pay)
    unl.title = "t"
    assert any("not labelled as standardized" in b for b in P.effect_problems(unl, None, None))
    mean = {"estimate": 1.0, "lo": 1.5, "hi": 2.0}
    assert any("outside its interval" in b for b in P.effect_problems(pay, mean, None))
