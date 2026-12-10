"""Beta.3 second re-audit corrections, workstream FXE: BETA3-RB-01, -05 (documentation), -06.

BETA3-RB-01: sx_mn_separated took a later attempt's "origin" answer as "not separated" after an earlier attempt had
returned a point on the box whose certificate failed the re-check. A quasi-separated fit with a nearly aliased
predictor pair (J502, K444: x4 = x1-like with relative noise 1e-9, at the basis rank cut) was then reported converged
(max|coef| ~ 4e14) in Model Comparison. Fix (analysis/multinom_rule.py): once an attempt returned a box point, an
origin is a contradiction (inconclusive), never "not separated"; plus a guard: a fit whose information has collapsed
to the rounding level (flatness <= 1e-15) is never converged unless a verified certificate names it separated.
BETA3-RB-06: the portable candidate bundle of the multinomial family declared only nnet, although the rule-2 text
calls lpSolveAPI; now both are declared and checked in new exports (bundles already written are not touched).

Data: the re-auditor's generators (aud3/sep sweep2.R family J, sweep3.R family K, sweep2.R family I) re-implemented in
R here with the same seeds. Oracle: the independent linear program of tests/test_b3_fxc.py. Synthetic data only.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from b2_stat_util import load, rjson, table  # noqa: E402
from test_b3_fxc import oracle  # noqa: E402

NOT_AT_MLE = "multinom.fit.not_at_mle"
SEPARATION = "multinom.fit.separation"
FLAG = "[multinom.fit."
CONTRADICTION = "the origin was returned after another attempt returned a point on the box"
GUARD = "the information has collapsed to the rounding level"


def _helpers() -> str:
    from statexplore.analysis import multinom_rule as MR

    return MR.MULTINOM_R_HELPERS + MR.MULTINOM_TYPE2_R


GEN_R = r"""
genJ <- function(s) { set.seed(23000 + s)          # aud3/sep/sweep2.R family J (separated, ill-conditioned)
  n <- sample(c(40, 120, 500), 1); K <- sample(2:5, 1); z1 <- rnorm(n); z2 <- rnorm(n); y <- sample(K, n, TRUE); q <- s %% 2 == 0
  z1 <- ifelse(y == K, abs(z1) + (if (q) 0 else runif(1, 0, .3)), -abs(z1) - (if (q) 0 else runif(1, 0, .3)))
  if (q) { z1[sample(which(y != K), min(2, sum(y != K)))] <- 0; z1[sample(which(y == K), 1)] <- 0 }
  off <- 10^sample(0:8, 1) * sample(0:1, 1); sc <- 10^sample(-6:6, 1); x1 <- sc * (z1 + off)
  col <- 10^-sample(1:10, 1); x3 <- z2 + col * rnorm(n); x4 <- z1 + col * rnorm(n)
  data.frame(y = factor(y), x1, x2 = z2, x3, x4) }
genK <- function(s) { set.seed(26000 + s)          # aud3/sep/sweep3.R family K (separated + nearly aliased pair)
  n <- sample(c(60, 200, 500), 1); K <- sample(2:5, 1); z1 <- rnorm(n); z2 <- rnorm(n); y <- sample(K, n, TRUE)
  kind <- c("quasi", "complete", "legit")[1 + s %% 3]
  if (kind != "legit") z1 <- ifelse(y == K, abs(z1) + (kind == "complete") * runif(1, 0, .2), -abs(z1) - (kind == "complete") * runif(1, 0, .2))
  if (kind == "quasi") { z1[sample(which(y != K), min(2, sum(y != K)))] <- 0; z1[sample(which(y == K), 1)] <- 0 }
  ce <- 5 + (s %/% 3) %% 9; x1 <- z1 * 10^sample(-3:3, 1); x4 <- z1 + 10^-ce * rnorm(n)
  data.frame(y = factor(y), x1, x2 = z2, x4) }
genI <- function(s) { set.seed(22000 + s)          # aud3/sep/sweep2.R family I (one crossing pair per boundary)
  n <- c(200, 1000)[1 + s %% 2]; K <- 2 + s %% 5; k <- 2 + (s %/% 10) %% 14; x1 <- rnorm(n); x2 <- rnorm(n)
  y <- factor(paste0("L", pmin(K, 1 + floor(K * rank(x1) / (n + 1)))), levels = paste0("L", 1:K))
  for (j in 1:(K - 1)) { a <- which(y == paste0("L", j)); b <- which(y == paste0("L", j + 1)); ia <- a[which.max(x1[a])]
    ib <- b[which.min(x1[b])]; mid <- (x1[ia] + x1[ib]) / 2; x1[ia] <- mid + 10^-k / 2; x1[ib] <- mid - 10^-k / 2 }
  data.frame(y, x1, x2) }
SETS <- list(J502 = list(genJ(502), y ~ x1 + x2 + x4), K444 = list(genK(444), y ~ x1 + x2 + x4),
             J502_x1 = list(genJ(502), y ~ x1), J502_x1x2 = list(genJ(502), y ~ x1 + x2),
             I065 = list(genI(65), y ~ x1))     # legitimate (MLE exists), the smallest flatness of the converged sweep fits
sx_attempts <- function(U, yi, K) {   # what each solver setting returns (the RB-01 trigger), no re-verification
  r <- ncol(U); Z <- NULL
  for (a in seq_len(K)) for (k in seq_len(K)[-a]) { i <- which(yi == a); if (!length(i)) next
    z <- matrix(0, length(i), (K - 1L) * r); if (a > 1L) z[, (a - 2L) * r + seq_len(r)] <- U[i, , drop = FALSE]
    if (k > 1L) z[, (k - 2L) * r + seq_len(r)] <- -U[i, , drop = FALSE]; Z <- rbind(Z, z) }
  lapply(list(list(), list(scaling = "none", simplextype = c("primal", "primal")), list(pivoting = "steepestedge"),
              list(simplextype = c("primal", "primal"))), function(ctl) {
    lp <- lpSolveAPI::make.lp(nrow(Z), ncol(Z)); for (j in seq_len(ncol(Z))) lpSolveAPI::set.column(lp, j, Z[, j])
    lpSolveAPI::set.objfn(lp, colSums(Z)); lpSolveAPI::set.constr.type(lp, rep(">=", nrow(Z))); lpSolveAPI::set.rhs(lp, numeric(nrow(Z)))
    lpSolveAPI::set.bounds(lp, lower = rep(-1, ncol(Z)), upper = rep(1, ncol(Z)))
    do.call(lpSolveAPI::lp.control, c(list(lp, sense = "max"), ctl)); code <- solve(lp)
    list(status = code, maxc = max(abs(lpSolveAPI::get.variables(lp)))) }) }
"""


def _fits(tags: list[str], tmp_path: Path, lp_false: bool = False, name: str = "fits.R") -> dict:
    """Fit each set with the app's rule-2 R text in a fresh R process. `lp_false`: the linear program is replaced by an
    unverified "not separated" answer (what the RB-01 defect produced), to exercise the guard on its own."""
    tl = ", ".join(f"'{t}'" for t in tags)
    mask = "sx_mn_separated <- function(U, yi, K) FALSE\n" if lp_false else ""
    code = (".libPaths(Sys.getenv('R_LIBS')); suppressMessages(library(nnet))\n" + _helpers() + GEN_R + f"""
real_sep <- sx_mn_separated
{mask}out <- lapply(c({tl}), function(tag) {{
  d <- SETS[[tag]][[1]]; f <- SETS[[tag]][[2]]; m <- suppressWarnings(sx_multinom(f, d)); s <- m$sx_mn
  mf <- stats::model.frame(f, d); X <- stats::model.matrix(attr(mf, "terms"), mf)
  yi <- as.integer(factor(as.character(stats::model.response(mf)), levels = m$lev)); K <- length(m$lev); U <- sx_mn_basis(X)
  list(tag = tag, K = K, convergence = m$convergence, id = s$id, separation = s$separation, flatness = s$flatness,
       decrement = s$decrement, reason = s$reason, flag = sx_mn_flag(m), maxcoef = max(abs(coef(m))),
       lp = real_sep(U, yi, K), attempts = sx_attempts(U, yi, K), X = unname(X), y = yi, data = d)
}})
""")
    return {o["tag"]: o for o in rjson(code, tmp_path, name)}


@pytest.mark.r
def test_beta3_rb_01_origin_after_a_box_point_is_inconclusive(tmp_path):
    """J502 / K444 (quasi-separated, nearly aliased pair at the basis cut; the oracle confirms separation): an attempt
    returns a box vertex that fails the certificate re-check and a later attempt returns the origin. At fef4274 the
    origin was accepted ("not separated") and the fit reported converged with max|coef| ~ 1e11-4e14. Now the check is
    inconclusive and the fit is not converged (not_at_mle, with the reason). The sub-models that separate cleanly keep
    their verified certificate."""
    out = _fits(["J502", "K444", "J502_x1", "J502_x1x2"], tmp_path)
    for t in ("J502", "K444"):
        o = out[t]
        at = o["attempts"]
        first_box = next(i for i, a in enumerate(at) if a["status"] == 0 and a["maxc"] >= 1 - 1e-6)
        assert any(a["status"] == 0 and a["maxc"] <= 1e-3 for a in at[first_box + 1:]), (t, at)   # the RB-01 trigger
        assert oracle(np.array(o["X"], float), np.array(o["y"]), o["K"]) is True, t
        assert isinstance(o["lp"], str) and CONTRADICTION in o["lp"], (t, o["lp"])
        assert o["convergence"] == 1 and o["id"] == NOT_AT_MLE and o["separation"] is None, (t, o["reason"])
        assert CONTRADICTION in o["reason"] and o["flag"].startswith("not converged to the maximum likelihood"), t
    for t in ("J502_x1", "J502_x1x2"):
        o = out[t]
        assert o["lp"] is True and o["convergence"] == 1 and o["id"] == SEPARATION, (t, o["reason"])


@pytest.mark.r
def test_beta3_rb_01_guard_collapsed_information_is_never_converged(tmp_path):
    """Defence in depth: even if the linear program wrongly answered "not separated", a fit whose information has
    collapsed to the rounding level (flatness <= 1e-15: probabilities saturated, coefficients diverging) is not
    presented as converged. Positive control: I065 (legitimate, MLE exists per the oracle; the smallest flatness of all
    converged fits in the re-audit sweeps, 6.4e-14) stays converged under the same replacement."""
    out = _fits(["J502", "K444", "I065"], tmp_path, lp_false=True, name="guard.R")
    for t in ("J502", "K444"):
        o = out[t]
        assert o["flatness"] <= 1e-15 and o["decrement"] <= 1e-6, (t, o["flatness"], o["decrement"])
        assert o["convergence"] == 1 and o["id"] == NOT_AT_MLE and GUARD in o["reason"], (t, o["reason"])
    o = out["I065"]
    assert oracle(np.array(o["X"], float), np.array(o["y"]), o["K"]) is False
    assert 1e-15 < o["flatness"] <= 1e-8, o["flatness"]
    assert o["convergence"] == 0 and o["id"] == "" and o["flag"] == "", o["reason"]


@pytest.mark.r
def test_beta3_rb_01_app_paths_do_not_report_j502_converged(r_session, tmp_path):
    """J502 through Model Comparison (fef4274: 'large … converged: True', no message) and Discovery: the full model is
    never presented as converged; the separated sub-models are named."""
    from statexplore.analysis.comparison import compare
    from statexplore.analysis.models import ModelSpec
    from statexplore.discovery import engine as EN
    from statexplore.discovery.space import SearchSettings

    o = _fits(["J502"], tmp_path)["J502"]
    d = pd.DataFrame(o["data"])
    df = pd.DataFrame({"y": [f"c{int(v)}" for v in d["y"]], "x1": d["x1"], "x2": d["x2"], "x4": d["x4"]})
    ds, _ = load(tmp_path, df, "j502.csv", {"x1": "continuous", "x2": "continuous", "x4": "continuous", "y": "nominal"})
    cres, _ = compare(r_session, ds, [ModelSpec("y", [("x2",)], "multinomial", label="small"),
                                      ModelSpec("y", [("x1",), ("x2",), ("x4",)], "multinomial", label="large")],
                      common_sample=True)
    ft = table(cres, "Model fit").set_index("model")
    assert bool(ft.loc["small", "converged"]) is True
    assert bool(ft.loc["large", "converged"]) is False, cres.messages
    assert [m for m in cres.messages if "large" in m and FLAG in m], cres.messages

    run = EN.create_run(ds, SearchSettings(outcome="y", family="multinomial", candidates=["x1", "x2", "x4"], workers=1,
                                           max_models=None, max_minutes=None, strategy="main"))
    EN.execute(run, ds, workdir=tmp_path / "disc")
    rows = {r["formula"].replace(" ", ""): r for r in run.rows}
    fl = lambda r: r.get("flags") if isinstance(r.get("flags"), str) else " ".join(map(str, r.get("flags") or []))  # noqa: E731
    for f in ("y~x1", "y~x1+x2"):
        assert f"[{SEPARATION}]" in fl(rows[f]), (f, rows[f].get("flags"))
    for f in ("y~x1+x4", "y~x1+x2+x4"):     # never an unflagged usable fit: refused (rank-deficient) or flagged
        r = rows[f]
        assert r.get("status") == "invalid" or FLAG in fl(r), (f, r.get("status"), r.get("flags"))


def test_beta3_rb_06_family_packages_declare_lpsolveapi():
    """The multinomial portable bundle declares the packages the builders declare."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.export.exporters import FAMILY_PACKAGES

    assert FAMILY_PACKAGES["multinomial"] == list(BY_KEY["multinom_reg"].packages) == ["nnet", "lpSolveAPI"]


@pytest.mark.r
def test_beta3_rb_06_portable_candidate_bundle_checks_lpsolveapi(r_session, tmp_path):
    """A rule-2 multinomial candidate bundle (Discovery 'Save portable bundle' route: FAMILY_PACKAGES of the run's
    family) declares and checks lpSolveAPI (fef4274: only nnet)."""
    from statexplore.analysis.descriptor import from_discovery, provenance
    from statexplore.discovery import engine as EN
    from statexplore.discovery.detail import candidate_from_row
    from statexplore.discovery.rcode import candidate_script
    from statexplore.discovery.space import SearchSettings, view
    from statexplore.export.exporters import FAMILY_PACKAGES, write_portable

    rng = np.random.default_rng(6)
    n = 150
    x = rng.normal(size=n).round(6)
    eta = np.c_[np.zeros(n), 0.8 * x, -0.6 * x]
    p = np.exp(eta) / np.exp(eta).sum(1, keepdims=True)
    y = [f"c{int(rng.choice(3, p=pi)) + 1}" for pi in p]
    ds, _ = load(tmp_path, pd.DataFrame({"y": y, "x": x}), "mn.csv", {"x": "continuous", "y": "nominal"})
    run = EN.create_run(ds, SearchSettings(outcome="y", family="multinomial", candidates=["x"], workers=1,
                                           max_models=None, max_minutes=None, strategy="main"))
    EN.execute(run, ds, workdir=tmp_path / "disc")
    row = next(r for r in run.rows if r["formula"].replace(" ", "") == "y~x")
    v = view(ds, run.settings)
    r_session.ensure_data(v)
    prov = provenance(from_discovery(run, row))
    got = {}
    for rule in (run.engine["fit_rules"], 4):
        script = candidate_script(r_session.load_script, v, run.settings, run.family, candidate_from_row(run, row), [],
                                  expected=row, adjusted=[], provenance=prov, fit_rules=rule)
        out = write_portable(script, tmp_path / f"b{rule}", ds, provenance=prov, identity=row.get("identity"),
                             engine=run.engine, packages=FAMILY_PACKAGES[run.family], include_data=True)[0].parent
        man = json.loads((out / "analysis_manifest.json").read_text(encoding="utf-8"))
        txt = (out / "analysis.R").read_text(encoding="utf-8")
        got[rule] = (man["r_packages"], txt)
    assert run.engine["fit_rules"] == 5
    pk5, txt5 = got[5]
    assert pk5 == ["lpSolveAPI", "nnet"], pk5
    assert 'sx_needed <- c("lpSolveAPI", "nnet")' in txt5 and "lpSolveAPI::make.lp" in txt5
    # a historical rule-1 row re-exported now: the regenerated setup text defines the rule-2 helpers too (the fitter is
    # chosen at run time from sx_disc_fit_rules), so the same packages are declared; bundles already written keep
    # their own manifests
    pk4, txt4 = got[4]
    assert pk4 == ["lpSolveAPI", "nnet"] and "fit-rules-4" in txt4 and "fit-rules-5" in txt5, pk4
