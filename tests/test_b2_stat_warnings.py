"""Beta.2 directive section 6: independent check of the six statsmodels convergence / future warnings raised by the
TEST-SIDE oracles of the Beta.1 suite (docs/v1.4.0-beta.1/final_evidence/warnings_c311f9b.csv):

  W1 ConvergenceWarning x3  tests/test_a7_valid.py::test_owner_decision_1_ordinal_validation_metrics_match_independent_refits
                            (statsmodels OrderedModel, BFGS gtol 1e-10, per validation part)
  W2 ConvergenceWarning x2  tests/test_a5_screen.py::test_req_01_nb2_and_gamma_families (statsmodels NB2, BFGS gtol 1e-10)
  W3 FutureWarning x1       tests/test_alpha3_audit2_3.py::test_aud2_01_nb2_ordinary_theta_runs_cleanly
                            ('tol' is not a BFGS option: the oracle's intended 1e-12 control was silently ignored)

For each: rebuild the exact oracle fit, record whether it converged, establish a TRUSTWORTHY reference (fresh R with
tight control: MASS::polr reltol 1e-14 / MASS::glm.nb epsilon 1e-12, and statsmodels Newton), and show the original
assertion (same quantity, same tolerance) holds against the trustworthy reference -- i.e. the warnings did not hide a
wrong oracle. Tolerances are the original tests' own (atol 2e-5 probabilities; rel 1e-4 LR statistic; rel 1e-6 /
rel 1e-8 log-likelihood; rel 1e-3 alpha).
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pytest

from b2_stat_util import check, control, record, rjson, rpath, sha256

pytestmark = pytest.mark.r


def _fit_capture(fn):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        out = fn()
    return out, [f"{x.category.__name__}: {str(x.message)[:300]}" for x in w]


def test_w1_ordinal_validation_oracle_vs_tight_polr(tmp_path, r_session, request):
    from statsmodels.miscmodels.ordinal_model import OrderedModel

    import statexplore.discovery.validate as V
    from test_a7_valid import _ord_data, _probs, _row, _search

    ds, df = _ord_data(tmp_path)
    run, res = _search(ds, tmp_path, family="ordinal")
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "cv"], pipeline="fixed", k=3, seed=7,
                             candidate=int(_row(res, "x", "g")["idx"]))
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete", v["problems"]
    W = _probs(v)
    P = pd.DataFrame(v["predictions"])
    X = pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g})
    data = tmp_path / "ord_parts.csv"
    parts = []
    for (split, fold), g in P.groupby(["split", "fold"]):
        parts.append((split, fold, sorted(g["row_id"])))
    df.assign(row_id=np.arange(1, len(df) + 1)).to_csv(data, index=False)
    spec = ";".join(f"{s}|{f}|{','.join(map(str, rows))}" for s, f, rows in parts)
    o = rjson("library(MASS)\n"
              f"d <- read.csv('{rpath(data)}'); d$y <- factor(d$y, levels = 1:4, ordered = TRUE); d$xg <- d$x * d$g\n"
              f"sp <- strsplit(strsplit('{spec}', ';')[[1]], '\\\\|')\n"
              "out <- list(ver = paste(R.version.string, 'MASS', packageVersion('MASS')))\n"
              "for (p in sp) { test <- as.integer(strsplit(p[3], ',')[[1]])\n"
              "  m <- polr(y ~ x + g + xg, d[-test, ], method = 'logistic', Hess = TRUE,\n"
              "            control = list(maxit = 5000, reltol = 1e-14))\n"
              "  out[[paste(p[1], p[2], sep = ':')]] <- list(conv = m$convergence,\n"
              "    P = as.vector(t(predict(m, d[test, ], type = 'probs')))) }", tmp_path, "polr.R")
    common = dict(fixture="tests/test_a7_valid.py::_ord_data (n=360, seed 11) + its validation partition (seed 7)",
                  fixture_sha256=sha256(data), options="ordinal search, candidate x*g, holdout + 3-fold CV",
                  rt=f"statsmodels OrderedModel BFGS (oracle); {o['ver']}", node=request.node.nodeid)
    nonconv = 0
    for split, fold, test in parts:
        train = [i for i in range(len(df)) if i + 1 not in set(test)]
        fit, warns = _fit_capture(lambda: OrderedModel(df.y.iloc[train], X.iloc[train], distr="logit").fit(
            method="bfgs", disp=False, maxiter=5000, gtol=1e-10))
        conv = bool(fit.mle_retvals.get("converged"))
        nonconv += not conv
        oracle = np.asarray(fit.predict(X.iloc[[r - 1 for r in test]]))
        tight = np.array(o[f"{split}:{fold}"]["P"]).reshape(len(test), 4)
        got = W.loc[[(split, fold, r) for r in test]].to_numpy()
        record(requirement="WARN-W1", quantity=f"{split}/{fold}: statsmodels BFGS converged", kind="measurement",
               fixture=common["fixture"], fixture_sha256=common["fixture_sha256"], options=common["options"],
               oracle="statsmodels mle_retvals", rtol="", atol="", tolerance_source="", expected="", observed=str(conv),
               runtime=common["rt"], seed="7", node=common["node"], outcome="recorded",
               note="; ".join(warns) or "no warning")
        check("WARN-W1", f"{split}/{fold}: BFGS oracle vs tight polr (max |dP|)", float(np.abs(oracle - tight).max()),
              0.0, atol=2e-5, tol_source="test_a7_valid atol 2e-5 (probabilities)",
              oracle="fresh R MASS::polr(reltol 1e-14) [converged code %d]" % o[f"{split}:{fold}"]["conv"], **common)
        check("WARN-W1", f"{split}/{fold}: app vs tight polr (max |dP|)", float(np.abs(got - tight).max()), 0.0,
              atol=2e-5, tol_source="test_a7_valid atol 2e-5 (probabilities)",
              oracle="fresh R MASS::polr(reltol 1e-14)", **common)
    control("WARN-W1", "warnings reproduced: BFGS parts not converged", nonconv >= 1,
            expected=">= 1 non-converged BFGS oracle fit (Beta.1: 3 warnings)", observed=f"{nonconv} of {len(parts)}",
            oracle="statsmodels", kind="measurement", **common)


def test_w2_nb2_search_oracle_vs_tight_glm_nb(tmp_path, request):
    import statsmodels.api as sm
    from statsmodels.discrete.discrete_model import NegativeBinomial

    from test_a5_screen import _glm_data, _row, _search

    ds, df = _glm_data(tmp_path, "overdispersed")
    run, res = _search(ds, tmp_path, family="nb2")
    r = _row(res, "x", "g")
    data = tmp_path / "nb.csv"
    df.to_csv(data, index=False)
    o = rjson("library(MASS)\n"
              f"d <- read.csv('{rpath(data)}')\n"
              "f <- glm.nb(y ~ x + g + x:g, d, control = glm.control(epsilon = 1e-12, maxit = 200))\n"
              "r <- glm.nb(y ~ x + g, d, control = glm.control(epsilon = 1e-12, maxit = 200))\n"
              "out <- list(llf = as.numeric(logLik(f)), llr = as.numeric(logLik(r)), cf = f$converged, cr = r$converged,\n"
              "  ver = paste(R.version.string, 'MASS', packageVersion('MASS')))", tmp_path, "nb.R")
    common = dict(fixture="tests/test_a5_screen.py::_glm_data('overdispersed', n=500, seed 31)",
                  fixture_sha256=sha256(data), options="nb2 search; candidate x*g (theta re-estimated per model)",
                  rt=o["ver"], node=request.node.nodeid)
    X = lambda cols: sm.add_constant(pd.DataFrame({c: (df.x * df.g if c == "xg" else df[c]) for c in cols}))  # noqa
    for name, cols in (("full", ["x", "g", "xg"]), ("reduced", ["x", "g"])):
        f, warns = _fit_capture(lambda: NegativeBinomial(df.y, X(cols), loglike_method="nb2").fit(
            disp=False, method="bfgs", maxiter=5000, gtol=1e-10))
        nw, _ = _fit_capture(lambda: NegativeBinomial(df.y, X(cols), loglike_method="nb2").fit(
            disp=False, method="newton", maxiter=200, tol=1e-12))
        ref = o["llf"] if name == "full" else o["llr"]
        record(requirement="WARN-W2", quantity=f"{name}: statsmodels BFGS converged", kind="measurement",
               fixture=common["fixture"], fixture_sha256=common["fixture_sha256"], options=common["options"],
               oracle="statsmodels mle_retvals", rtol="", atol="", tolerance_source="", expected="",
               observed=str(bool(f.mle_retvals.get("converged"))), runtime=common["rt"], seed="31",
               node=common["node"], outcome="recorded", note="; ".join(warns) or "no warning")
        check("WARN-W2", f"{name}: BFGS oracle llf vs tight glm.nb", f.llf, ref, rtol=1e-6,
              tol_source="test_a5_screen rel 1e-6 (loglik)", oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)
        record(requirement="WARN-W2", quantity=f"{name}: statsmodels Newton llf (diagnostic only)", kind="measurement",
               fixture=common["fixture"], fixture_sha256=common["fixture_sha256"], options=common["options"],
               oracle="statsmodels NegativeBinomial(method = 'newton')", rtol="", atol="", tolerance_source="",
               expected=ref, observed=float(nw.llf), runtime=common["rt"], seed="31", node=common["node"],
               outcome="recorded", note="Newton is not used as the reference (it can fail: NaN)")
    check("WARN-W2", "app LR statistic vs tight glm.nb", r["statistic"], 2 * (o["llf"] - o["llr"]), rtol=1e-4,
          tol_source="test_a5_screen rel 1e-4 (LR statistic)", oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)
    check("WARN-W2", "app loglik vs tight glm.nb", r["loglik"], o["llf"], rtol=1e-6,
          tol_source="test_a5_screen rel 1e-6 (loglik)", oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)


def test_w3_nb2_theta_oracle_tol_is_ignored_tight_reference(r_session, tmp_path, request):
    import statsmodels.api as sm

    from test_alpha3_audit2_3 import _num, run, tab

    rng = np.random.default_rng(202)
    x = rng.normal(size=1500)
    mu = np.exp(1.0 + 0.4 * x)
    y = rng.negative_binomial(20, 20 / (20 + mu)).astype(float)
    data = tmp_path / "nbt.csv"
    pd.DataFrame({"y": y, "x": x}).to_csv(data, index=False)
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_nb2", {"dependent": ["y"],
                                                                                     "predictors": ["x"]})
    fit = tab(res, "Model fit")[0]
    orig, warns = _fit_capture(lambda: sm.NegativeBinomial(y, sm.add_constant(x), loglike_method="nb2").fit(
        disp=0, maxiter=200, tol=1e-12))
    newton, _ = _fit_capture(lambda: sm.NegativeBinomial(y, sm.add_constant(x), loglike_method="nb2").fit(
        disp=0, method="newton", maxiter=200, tol=1e-12))
    o = rjson("library(MASS)\n"
              f"d <- read.csv('{rpath(data)}')\n"
              "f <- glm.nb(y ~ x, d, control = glm.control(epsilon = 1e-12, maxit = 200))\n"
              "out <- list(theta = f$theta, llf = as.numeric(logLik(f)), conv = f$converged,\n"
              "  ver = paste(R.version.string, 'MASS', packageVersion('MASS')))", tmp_path, "nbt.R")
    common = dict(fixture="tests/test_alpha3_audit2_3.py::test_aud2_01 data (n=1500, seed 202, theta 20)",
                  fixture_sha256=sha256(data), options="glm_nb2 y ~ x", rt=o["ver"], node=request.node.nodeid)
    control("WARN-W3", "original oracle: 'tol' ignored by BFGS (FutureWarning)", any("tol" in w for w in warns),
            expected="FutureWarning naming 'tol'", observed="; ".join(warns) or "none", oracle="statsmodels",
            kind="measurement", **common)
    record(requirement="WARN-W3", quantity="statsmodels Newton tol 1e-12 llf (diagnostic only)", kind="measurement",
           fixture=common["fixture"], fixture_sha256=common["fixture_sha256"], options=common["options"],
           oracle="statsmodels NegativeBinomial(method = 'newton')", rtol="", atol="", tolerance_source="",
           expected=o["llf"], observed=float(newton.llf), runtime=common["rt"], seed="202", node=common["node"],
           outcome="recorded", note="")
    for lab, a, llf in (("original BFGS oracle", orig.params[-1], orig.llf),):
        check("WARN-W3", f"{lab}: alpha vs tight glm.nb", a, 1 / o["theta"], rtol=1e-3,
              tol_source="test_aud2_01 rel 1e-3 (alpha)", oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)
        check("WARN-W3", f"{lab}: llf vs tight glm.nb", llf, o["llf"], rtol=1e-8,
              tol_source="test_aud2_01 rel 1e-8 (loglik)", oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)
    check("WARN-W3", "app 1/theta vs tight glm.nb", 1 / fit["theta"], 1 / o["theta"], rtol=1e-3,
          tol_source="test_aud2_01 rel 1e-3 (alpha; MASS default control in the app)",
          oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)
    check("WARN-W3", "app loglik vs tight glm.nb", fit["log_likelihood"], o["llf"], rtol=1e-8,
          tol_source="test_aud2_01 rel 1e-8 (loglik)", oracle="fresh R MASS::glm.nb(epsilon 1e-12)", **common)
