"""Beta.3 re-audit corrections, workstream FXC: BETA3-RA-01, -02, -07, -14 (multinomial fitting rule 2, separation).

BETA3-RA-01: the separation linear program accepted lpSolve's noise (max|c| ~ 5e-8, max(Zc) ~ 2e-7 > 1e-7) as a
separating direction, so fits AT their finite maximum were flagged `multinom.fit.separation`.
BETA3-RA-02: lpSolve returned status 2 ("infeasible", although c = 0 is always feasible) on legitimate near-separated
data, so a fit at the maximum was flagged `multinom.fit.not_at_mle` ("the separation check failed").
Fix (analysis/multinom_rule.py): "separated" only for a returned point on the box whose certificate is re-verified in
double precision; "not separated" only for an optimum at the origin; anything else is re-solved with other solver
settings; if still inconclusive, a stationary full-rank fit is converged only when the information bound
(flatness > 2 K lambda^2 for every separated design, with margins) proves that the maximum exists.
BETA3-RA-07: the packages rule 2 runs (nnet, lpSolveAPI) are the ones recorded with new results; car is not called.
BETA3-RA-14: the C42 registry, the R reason text and the module docstring say what the check does.

Data: the re-auditor's generators (E: single crossing pair per category boundary; N: a category = a noisy cut of a
continuous score), re-implemented in R here with the same seeds. Oracle: an independent linear program written here
(capped-slack form, scipy HiGHS: no code shared with the app). Synthetic data only.
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from scipy import sparse  # noqa: E402
from scipy.optimize import linprog  # noqa: E402

from b2_stat_util import fit, load, rjson, table  # noqa: E402

NOT_AT_MLE = "multinom.fit.not_at_mle"
SEPARATION = "multinom.fit.separation"
FLAG = "[multinom.fit."
ROOT = Path(__file__).resolve().parents[1]

# the re-auditor's sets (aud2/sep): legitimate = the MLE exists (their oracle and own Newton); N508 is separated
RA01 = ["E080", "E148"]                  # false "separation" on solver noise
RA02 = ["E036", "E070", "E078", "N272"]  # lpSolve status 2 on a legitimate fit
SEPARATED = ["N508"]                     # lpSolve status 2 on a separated fit (was not_at_mle, not named)


def _helpers() -> str:
    from statexplore.analysis import multinom_rule as MR

    return MR.MULTINOM_R_HELPERS + MR.MULTINOM_TYPE2_R


GEN_R = r"""
genE <- function(s) { set.seed(5000 + s)          # aud2/sep/sweep.R family E, even s: ONE crossing pair per boundary
  n <- sample(c(200, 1000, 4000), 1); K <- sample(2:4, 1); x1 <- rnorm(n); x2 <- rnorm(n)
  y <- factor(paste0("L", pmin(K, 1 + floor(K * rank(x1) / (n + 1)))), levels = paste0("L", 1:K))
  for (k in 1:(K - 1)) { i <- which(y == paste0("L", k)); j <- which(y == paste0("L", k + 1)); a <- i[which.max(x1[i])]
    b2 <- j[which.min(x1[j])]; t <- x1[a]; x1[a] <- x1[b2] + 1e-6 * s; x1[b2] <- t - 1e-6 * s }
  list(d = data.frame(y = y, x1, x2), f = y ~ x1) }
genN <- function(s) { set.seed(9000 + s)          # aud2/sep/sweep.R family N: a category = a noisy cut of a score
  n <- sample(c(150, 400, 1000, 3000), 1); K <- sample(3:6, 1); x <- rnorm(n); z <- rnorm(n)
  g <- factor(sample(c("a", "b", "c"), n, TRUE)); noise <- 10^runif(1, -3.5, -1)
  y <- cut(x + noise * rnorm(n), quantile(x, 0:K / K) + c(-1, rep(0, K - 1), 1), labels = paste0("L", 1:K))
  list(d = data.frame(y = y, x, z, g), f = list(y ~ x, y ~ x + z, y ~ x + g, y ~ x * g, y ~ x + z + g)[[1 + s %% 5]]) }
gen <- function(tag) { s <- as.integer(substring(tag, 2)); if (substr(tag, 1, 1) == "E") genE(s) else genN(s) }
sx_Z <- function(U, yi, K) { r <- ncol(U); Z <- NULL
  for (a in seq_len(K)) for (k in seq_len(K)[-a]) { i <- which(yi == a); if (!length(i)) next
    z <- matrix(0, length(i), (K - 1L) * r); if (a > 1L) z[, (a - 2L) * r + seq_len(r)] <- U[i, , drop = FALSE]
    if (k > 1L) z[, (k - 2L) * r + seq_len(r)] <- -U[i, , drop = FALSE]; Z <- rbind(Z, z) }
  Z }
# the beta.3 (f5d1337) program as it was called: default lpSolve settings, no re-verification
sx_raw_lp <- function(Z) { lp <- lpSolveAPI::make.lp(nrow(Z), ncol(Z))
  for (j in seq_len(ncol(Z))) lpSolveAPI::set.column(lp, j, Z[, j])
  lpSolveAPI::set.objfn(lp, colSums(Z)); lpSolveAPI::set.constr.type(lp, rep(">=", nrow(Z)))
  lpSolveAPI::set.rhs(lp, numeric(nrow(Z))); lpSolveAPI::set.bounds(lp, lower = rep(-1, ncol(Z)), upper = rep(1, ncol(Z)))
  lpSolveAPI::lp.control(lp, sense = "max"); code <- solve(lp); cc <- lpSolveAPI::get.variables(lp)
  list(status = code, maxc = max(abs(cc)), maxzc = max(Z %*% cc)) }
"""


def _fits(tags: list[str], tmp_path: Path, mask_lp: bool = False, name: str = "fits.R") -> dict:
    """Fit every set with the app's rule-2 R text in a fresh R process; return verdicts, the raw default LP replay and
    the design (for the oracle)."""
    tl = ", ".join(f"'{t}'" for t in tags)
    mask = ('requireNamespace <- function(package, ...) if (identical(package, "lpSolveAPI")) FALSE else '
            'base::requireNamespace(package, ...)\n') if mask_lp else ""
    code = (".libPaths(Sys.getenv('R_LIBS')); suppressMessages(library(nnet))\n" + _helpers() + GEN_R + mask + f"""
out <- lapply(c({tl}), function(tag) {{
  o <- gen(tag); m <- suppressWarnings(sx_multinom(o$f, o$d)); s <- m$sx_mn
  mf <- stats::model.frame(o$f, o$d); X <- stats::model.matrix(attr(mf, "terms"), mf)
  yi <- as.integer(factor(as.character(stats::model.response(mf)), levels = m$lev)); K <- length(m$lev)
  raw <- if ({'FALSE' if mask_lp else 'TRUE'}) sx_raw_lp(sx_Z(sx_mn_basis(X), yi, K)) else NULL
  list(tag = tag, n = nrow(X), K = K, convergence = m$convergence, id = s$id, separation = s$separation,
       decrement = s$decrement, flatness = s$flatness, reason = s$reason, flag = sx_mn_flag(m),
       excluded = if (exists("sx_mn_sep_excluded")) sx_mn_sep_excluded(s$flatness, s$decrement, K) else NA, raw = raw, X = unname(X), y = yi)
}})
""")
    return {o["tag"]: o for o in rjson(code, tmp_path, name)}


def oracle(X: np.ndarray, y: np.ndarray, K: int) -> bool:
    """Independent existence check (Albert & Anderson 1984), capped-slack linear program on the column-scaled design:
    maximise sum(s) with s_ik <= z_ik.c, 0 <= s_ik <= 1, |c| <= 1e5. Optimum 0 iff the MLE exists; otherwise it is at
    least ~1 (a separating direction scaled up saturates a slack). If HiGHS fails or the optimum is in between, the
    program is solved again on an orthonormal basis of the design (pivoted QR); still in between fails the test."""
    X = np.asarray(X, float)
    const = np.ptp(X, axis=0) == 0
    Xs = X.copy()
    if (const & (X[0] != 0)).any():
        Xs[:, ~const] -= Xs[:, ~const].mean(0)
    sc = np.sqrt((Xs ** 2).mean(0))
    Xs = Xs[:, sc > 0] / sc[sc > 0]
    obj = _oracle_lp(Xs, y, K)
    if obj is None or 1e-6 <= obj <= 0.5:
        from scipy.linalg import qr

        Q, R, _piv = qr(Xs, mode="economic", pivoting=True)
        d = np.abs(np.diag(R))
        obj = _oracle_lp(Q[:, d > d[0] * 1e-9] * np.sqrt(len(Xs)), y, K)
    assert obj is not None and (obj < 1e-6 or obj > 0.5), f"oracle failed or ambiguous: {obj}"
    return obj > 0.5


def _oracle_lp(Xs: np.ndarray, y: np.ndarray, K: int) -> float | None:
    n, p = Xs.shape
    blocks = []
    for a in range(1, K + 1):
        idx = np.where(y == a)[0]
        for k in range(1, K + 1):
            if k == a or not len(idx):
                continue
            Z = np.zeros((len(idx), (K - 1) * p))
            if a > 1:
                Z[:, (a - 2) * p:(a - 1) * p] = Xs[idx]
            if k > 1:
                Z[:, (k - 2) * p:(k - 1) * p] -= Xs[idx]
            blocks.append(Z)
    Z = np.vstack(blocks)
    m, q = Z.shape
    A = sparse.hstack([sparse.csr_matrix(-Z), sparse.identity(m, format="csr")]).tocsr()
    r = linprog(np.r_[np.zeros(q), -np.ones(m)], A_ub=A, b_ub=np.zeros(m),
                bounds=[(-1e5, 1e5)] * q + [(0, 1)] * m, method="highs")
    return -r.fun if r.status == 0 else None


def _check_against_oracle(o: dict) -> bool:
    sep = oracle(np.array(o["X"], float), np.array(o["y"]), o["K"])
    if sep:
        assert o["convergence"] == 1 and o["id"] == SEPARATION and o["separation"] is True, o["reason"]
    else:
        # separation FALSE (check ran) or None (not needed: stationary, information not collapsed)
        assert o["convergence"] == 0 and o["id"] == "" and o["separation"] in (False, None) and o["flag"] == "", \
            (o["tag"], o["id"], o["reason"])
    return sep


@pytest.mark.r
def test_beta3_ra_01_solver_noise_is_not_reported_as_separation(tmp_path):
    """E080 / E148 (n = 1000, K = 4): at f5d1337 flagged "no finite maximum likelihood estimate exists" although the
    MLE exists (oracle; Newton decrement 5e-11). The trigger is still exercised: lpSolve's default solve returns a
    point far inside the box (max|c| < 1e-3) with max(Zc) above the old 1e-7 threshold. Now: converged, no flag."""
    out = _fits(RA01, tmp_path)
    for t in RA01:
        o = out[t]
        raw = o["raw"]
        assert raw["status"] == 0 and 0 < raw["maxc"] < 1e-3 and raw["maxzc"] > 1e-7, (t, raw)   # the RA-01 trigger
        assert o["decrement"] <= 1e-6 and o["flatness"] <= 1e-8, (t, o["decrement"], o["flatness"])  # check ran
        assert _check_against_oracle(o) is False, t


@pytest.mark.r
def test_beta3_ra_02_failed_solve_is_retried_and_decided(tmp_path):
    """E036 / E070 / E078 / N272 (legitimate) and N508 (separated): lpSolve's default solve returns status 2
    ("infeasible", although c = 0 is feasible). At f5d1337 all five were flagged not_at_mle ("the separation check
    failed"). Now the program is re-solved: the legitimate fits are converged, N508 is flagged as separation."""
    out = _fits(RA02 + SEPARATED, tmp_path)
    for t in RA02 + SEPARATED:
        assert out[t]["raw"]["status"] != 0, (t, out[t]["raw"])                               # the RA-02 trigger
        assert _check_against_oracle(out[t]) is (t in SEPARATED), t


@pytest.mark.r
def test_beta3_ra_02_inconclusive_check_decided_by_the_information_bound(tmp_path):
    """With the linear program unavailable (lpSolveAPI masked: the check cannot be completed), a stationary
    full-rank fit is still converged when the information bound proves that the maximum exists (flatness above
    2 K lambda^2 with margins - impossible for a separated design); a separated fit is never converged (not_at_mle with
    the reason). Same sets as above."""
    out = _fits(RA01 + RA02 + SEPARATED, tmp_path, mask_lp=True, name="masked.R")
    for t in RA01 + RA02:
        o = out[t]
        assert o["excluded"] is True and o["convergence"] == 0 and o["id"] == "" and o["separation"] is False, \
            (t, o["flatness"], o["decrement"], o["reason"])
    for t in SEPARATED:
        o = out[t]
        assert o["excluded"] is False and o["convergence"] == 1 and o["id"] == NOT_AT_MLE, (t, o["reason"])
        assert "the separation check failed: lpSolveAPI is not available" in o["reason"]


@pytest.mark.r
def test_beta3_ra_01_02_certificates_on_separated_and_legitimate_designs(tmp_path):
    """The re-verified certificate on the cases the audit used for AUD-02 (complete, quasi-complete with ties at the
    boundary, factor cell, K = 2) and a bound check: for every separated design the information bound never excludes
    separation (it is exact; the fallback can never clear a separated fit)."""
    code = (".libPaths(Sys.getenv('R_LIBS')); suppressMessages(library(nnet))\n" + _helpers() + r"""
set.seed(1); n <- 200; x <- rnorm(n); z <- rnorm(n); y <- factor(sample(3, n, TRUE))
xc <- ifelse(y == 3, abs(x) + .2, -abs(x) - .2)
xq <- ifelse(y == 3, abs(x), -abs(x)); xq[which(y != 3)[1:2]] <- 0; xq[which(y == 3)[1]] <- 0
g <- factor(sample(c("a", "b"), n, TRUE)); y2 <- y; y2[g == "a" & y2 == 3] <- 1
yb <- factor(ifelse(x > 0, "u", "v"))
cases <- list(complete = list(y ~ xc + z, data.frame(y, xc, z)), quasi = list(y ~ xq + z, data.frame(y, xq, z)),
              cell = list(y2 ~ g + z, data.frame(y2, g, z)), k2 = list(yb ~ x, data.frame(yb, x)),
              legit = list(y ~ x + z, data.frame(y, x, z)))
out <- lapply(names(cases), function(nm) { cs <- cases[[nm]]; m <- suppressWarnings(sx_multinom(cs[[1]], cs[[2]]))
  mf <- stats::model.frame(cs[[1]], cs[[2]]); X <- stats::model.matrix(attr(mf, "terms"), mf)
  yi <- as.integer(factor(as.character(stats::model.response(mf)), levels = m$lev))
  list(tag = nm, K = length(m$lev), convergence = m$convergence, id = m$sx_mn$id, separation = m$sx_mn$separation,
       lp = sx_mn_separated(sx_mn_basis(X), yi, length(m$lev)), flag = sx_mn_flag(m), reason = m$sx_mn$reason,
       excluded = if (exists("sx_mn_sep_excluded")) sx_mn_sep_excluded(m$sx_mn$flatness, m$sx_mn$decrement, length(m$lev)) else NA, X = unname(X), y = yi) })
""")
    out = {o["tag"]: o for o in rjson(code, tmp_path, "cert.R")}
    mask = ('requireNamespace <- function(package, ...) if (identical(package, "lpSolveAPI")) FALSE else '
            'base::requireNamespace(package, ...)\n')
    masked = {o["tag"]: o for o in rjson(code.replace("set.seed(1);", mask + "set.seed(1);").replace(
        "lp = sx_mn_separated(sx_mn_basis(X), yi, length(m$lev))", "lp = NA"), tmp_path, "cert_masked.R")}
    for t in ("complete", "quasi", "cell", "k2"):
        o = out[t]
        assert o["lp"] is True, (t, o["lp"])
        assert _check_against_oracle(o) is True, t
        assert "verified linear-programming certificate" in o["reason"]
        # the check cannot run: the fallback never clears a separated fit (not converged, reason given)
        assert masked[t]["convergence"] == 1 and masked[t]["id"] == NOT_AT_MLE, (t, masked[t]["reason"])
        assert "lpSolveAPI is not available" in masked[t]["reason"]
    assert out["legit"]["lp"] is False and _check_against_oracle(out["legit"]) is False
    assert masked["legit"]["convergence"] == 0


@pytest.mark.r
def test_beta3_ra_01_07_app_paths_converged_and_lpsolveapi_recorded(r_session, tmp_path):
    """E080 through the ordinary analysis, Model Comparison and Discovery: converged, no multinomial flag (f5d1337: the
    separation message on every path). The result records the version of lpSolveAPI (it decides the separation check)
    and no longer car (not called by rule 2); Discovery records it for every run but keys the fit identity on it only
    for the multinomial family, so rows of other families stay continuable / reusable."""
    from statexplore.analysis.comparison import compare
    from statexplore.analysis.models import ModelSpec
    from statexplore.discovery import engine as EN

    o = _fits(["E080"], tmp_path)["E080"]
    X = np.array(o["X"], float)
    lv = [f"L{i}" for i in range(1, o["K"] + 1)]
    rng = np.random.default_rng(80)
    df = pd.DataFrame({"y": [lv[i - 1] for i in o["y"]], "x1": X[:, 1], "x2": rng.normal(size=len(X)).round(6)})
    ds, _ = load(tmp_path, df, "e080.csv", {"x1": "continuous", "x2": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x1"])
    assert not [m for m in res.messages if FLAG in m], res.messages
    assert bool(table(res, "Model fit").iloc[0]["converged"]) is True
    sup = res.values["supplement"]["multinom_fit"]
    assert sup["converged"] is True and sup["separation"] is False and sup["id"] == ""
    pk = res.engine.packages
    assert pk.get("lpSolveAPI") not in (None, "", "not installed") and pk.get("nnet") and "car" not in pk, pk

    # the verdict of every model the other paths fit, from the oracle (adding x2 may separate the crossing pairs)
    yy = np.array(o["y"])
    one = np.ones((len(X), 1))
    expect = {"x1": False, "x2": oracle(np.c_[one, df["x2"]], yy, o["K"]),
              "x1+x2": oracle(np.c_[one, X[:, 1], df["x2"]], yy, o["K"])}
    assert _check_against_oracle(o) is False
    cres, _ = compare(r_session, ds, [ModelSpec("y", [("x1",)], "multinomial", label="small"),
                                      ModelSpec("y", [("x1",), ("x2",)], "multinomial", label="large")],
                      common_sample=True)
    ft = table(cres, "Model fit").set_index("model")
    assert bool(ft.loc["small", "converged"]) is True and not [m for m in cres.messages if "small" in m and FLAG in m]
    assert bool(ft.loc["large", "converged"]) is (not expect["x1+x2"]), (expect, cres.messages)
    assert bool([m for m in cres.messages if f"[{SEPARATION}]" in m]) is expect["x1+x2"], (expect, cres.messages)
    assert cres.engine.packages.get("lpSolveAPI") not in (None, "", "not installed"), cres.engine.packages

    from statexplore.discovery.space import SearchSettings

    run = EN.create_run(ds, SearchSettings(outcome="y", family="multinomial", candidates=["x1", "x2"], workers=1,
                                           max_models=None, max_minutes=None, strategy="main"))
    EN.execute(run, ds, workdir=tmp_path / "disc")
    fl = lambda r: r.get("flags") if isinstance(r.get("flags"), str) else " ".join(map(str, r.get("flags") or []))  # noqa: E731
    got = {"+".join(sorted(r["formula"].replace(" ", "").split("~")[1].split("+"))): fl(r) for r in run.rows}
    assert set(got) == set(expect), got
    for k, f in got.items():
        assert (f"[{SEPARATION}]" in f) is expect[k] and (FLAG in f) is expect[k], (k, f, expect)
    assert (run.engine.get("packages") or {}).get("lpSolveAPI") not in (None, "", "not installed"), run.engine
    # fit identity: other families exactly as before lpSolveAPI was recorded, multinomial keyed on it
    old = [k for k in EN.ENGINE_PACKAGES if k != "lpSolveAPI"]
    eng = {"r_version": "R 4.6.2", "packages": {k: "1" for k in EN.ENGINE_PACKAGES}, "fit_rules": EN.FIT_RULES}
    before = {"r_version": "R 4.6.2", "packages": {k: "1" for k in old}, "fit_rules": EN.FIT_RULES}
    assert "lpSolveAPI" in EN.ENGINE_PACKAGES
    assert EN._engine_id(eng, "gaussian") == EN._engine_id(before, "gaussian")
    assert EN._engine_id(eng, "multinomial") != EN._engine_id(before, "multinomial")
    assert EN._engine_id(eng) != EN._engine_id(before)          # workers compared on every recorded package


def test_beta3_ra_07_declared_packages():
    """The package lists of every multinomial path name lpSolveAPI; the ordinary analysis and C42 no longer name car
    (its Type II tests are sx_mn_type2: no car call in the generated R)."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.core.registry import capability

    assert list(BY_KEY["multinom_reg"].packages) == ["nnet", "lpSolveAPI"]
    assert capability("multinom_reg").packages == ("nnet", "lpSolveAPI")
    src = (ROOT / "src" / "statexplore" / "analysis" / "comparison.py").read_text(encoding="utf-8")
    assert '"multinomial": ["nnet", "lpSolveAPI"]' in src
    from statexplore.analysis import multinom_rule as MR

    assert "car::" not in MR.MULTINOM_R_HELPERS + MR.MULTINOM_TYPE2_R
    lock = (ROOT / "r" / "packages.lock.json").read_text(encoding="utf-8")
    assert '"lpSolveAPI"' in lock                                     # shipped, not a new dependency


def test_beta3_ra_14_separation_statements_agree():
    """C42 no longer says separation is 'refused' next to 'flagged'; no statement calls the check 'exact' any more;
    the R text, the docstring and the release notes describe the re-verified certificate and the inconclusive case."""
    from statexplore.analysis import multinom_rule as MR
    from statexplore.core.registry import capability

    cap = capability("multinom_reg")
    lim = " ".join(cap.limitations)
    assert "(sparse categories / separation) is refused" not in lim
    assert f"[{SEPARATION}]" in lim and "re-verified" in lim and f"[{NOT_AT_MLE}]" in lim
    assert "(car)" not in cap.inference
    h = MR.MULTINOM_R_HELPERS
    assert "exact linear-programming check" not in h and "verified linear-programming certificate" in h
    assert "max(Z %*% lpSolveAPI::get.variables(lp)) > 1e-7" not in h
    doc = " ".join(MR.__doc__.split())
    assert "BETA3-RA-01 / RA-02" in doc and "re-verified" in doc
    rn = ROOT / "docs" / "v1.4.0-beta.3" / "RELEASE_NOTES_v1.4.0-beta.3.md"
    if rn.is_file():
        txt = rn.read_text(encoding="utf-8")
        assert "exact linear-programming check" not in txt and "An exact linear program" not in txt
        assert "BETA3-RA-01 / RA-02" in txt and "BETA3-RA-07" in txt
