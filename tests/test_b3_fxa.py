"""Beta.3 internal audit corrections, workstream FXA: BETA3-AUD-01 and BETA3-AUD-02 (multinomial fitting rule 2).

BETA3-AUD-01: with two observed outcome categories nnet fits one logistic output and stores p + 1 weights, not
K (p + 1); rule 2 refused to polish ("the design could not be rebuilt") and flagged every such fit
`multinom.fit.not_at_mle`. Model Comparison reaches it when the common sample keeps two categories; AMD validation
refits reach it when a training sample loses a category. Oracles: statsmodels Logit (binary logistic MLE, not R, not
the app) and the independent numpy Newton reference `b3_d03_ref.mle` with K = 2; R's glm(binomial) in the R-level test.

BETA3-AUD-02: under complete / quasi-complete separation no MLE exists, the Newton decrement also tends to 0, and the
rule reported converged = TRUE. Rule 2 now decides separation exactly (linear program) and flags it
`multinom.fit.separation`, never converged. Oracle: an independent scipy (HiGHS) linear program written here from the
definition (Albert & Anderson 1984) on a design built here; zero false flags on the D03 sweep generator (200 fits,
scale ratios 1..1e8, offsets), PF024 / SX001 and strong-but-overlapping data. Synthetic data only.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from scipy.optimize import linprog  # noqa: E402

from b2_stat_util import fit, load, rjson, rpath, table  # noqa: E402
from b3_d03_ref import codes, design, mle  # noqa: E402

NOT_AT_MLE = "multinom.fit.not_at_mle"
SEPARATION = "multinom.fit.separation"
FLAG = "[multinom.fit."


def _helpers() -> str:
    from statexplore.analysis import multinom_rule as MR

    return MR.MULTINOM_R_HELPERS + MR.MULTINOM_TYPE2_R


# ============================================================================================ independent LP oracle

def lp_separated(X: np.ndarray, y: np.ndarray, K: int) -> bool:
    """No finite baseline-category-logit MLE iff a direction D (D_0 = 0) with x_i'(D_{y_i} - D_k) >= 0 for all i and
    k != y_i, strictly for one, exists (Albert & Anderson 1984). LP: maximise the sum of those terms over the box
    [-1, 1] after removing the aliased directions (null space of the stacked constraint rows) and whitening, so a
    nonzero optimum is a genuine separating direction. y: codes 0..K-1."""
    n, p = X.shape
    rows = []
    for i in range(n):
        a = int(y[i])
        for k in range(K):
            if k == a:
                continue
            z = np.zeros((K - 1) * p)
            if a > 0:
                z[(a - 1) * p:a * p] += X[i]
            if k > 0:
                z[(k - 1) * p:k * p] -= X[i]
            rows.append(z)
    Z = np.array(rows)
    s = np.sqrt((Z ** 2).mean(0))
    Z = Z[:, s > 0] / s[s > 0]
    U, sv, Vt = np.linalg.svd(Z, full_matrices=False)
    r = int((sv > sv[0] * 1e-9).sum())
    Zw = Z @ Vt[:r].T / sv[:r] * math.sqrt(len(Z))          # whitened estimable coordinates
    res = linprog(-Zw.sum(0), A_ub=-Zw, b_ub=np.zeros(len(Zw)), bounds=[(-1, 1)] * r, method="highs")
    assert res.status == 0, res.message
    return bool((Zw @ res.x).max() > 1e-7)


def _rule_verdicts(cases: list[dict], tmp_path: Path, forced_lp: bool = False) -> list[dict]:
    """Fit every case with rule 2 in a fresh R process (the app's own R text)."""
    for c in cases:
        p = tmp_path / f"{c['tag']}.csv"
        c["df"].to_csv(p, index=False, float_format="%.17g")
        c["path"] = rpath(p)
    lst = ",\n".join(f"list(tag = '{c['tag']}', path = '{c['path']}', f = {c['formula']}, lev = c({', '.join(json.dumps(str(x)) for x in c['levels'])}))"
                     for c in cases)
    code = (".libPaths(Sys.getenv('R_LIBS')); suppressMessages(library(nnet))\n" + _helpers() + f"""
cases <- list({lst})
out <- lapply(cases, function(cs) {{
  d <- read.csv(cs$path, stringsAsFactors = FALSE); d$y <- factor(d$y, levels = cs$lev)
  for (v in names(d)) if (is.character(d[[v]])) d[[v]] <- factor(d[[v]])
  m <- suppressWarnings(sx_multinom(cs$f, d))
  lp <- NA
  if ({'TRUE' if forced_lp else 'FALSE'}) {{
    mf <- stats::model.frame(cs$f, d); X <- stats::model.matrix(attr(mf, "terms"), mf)
    yy <- factor(as.character(stats::model.response(mf)), levels = m$lev)
    lp <- sx_mn_separated(sx_mn_basis(X), as.integer(yy), length(m$lev))
  }}
  list(tag = cs$tag, convergence = m$convergence, id = m$sx_mn$id, separation = m$sx_mn$separation,
       flatness = m$sx_mn$flatness, decrement = m$sx_mn$decrement, newton_iter = m$sx_mn$newton_iter,
       reason = m$sx_mn$reason, flag = sx_mn_flag(m), lp_forced = lp, maxB = max(abs(coef(m))))
}})
""")
    return rjson(code, tmp_path, "verdicts.R")


# ============================================================================================ data generators

def _sep_cases() -> list[dict]:
    """Separated data: the auditor's generator (aud/d03/t2.R: complete and quasi-complete, x1 separating category 3)
    re-implemented here, K = 2 complete, a factor cell never containing a category (quasi), and a near-collinear
    design (x = 1000 + small: categories split by a threshold inside the data) that the Newton step cannot see."""
    out = []
    for s in range(1, 9):
        rng = np.random.default_rng(100 + s)
        n = 200
        x1, x2, y = rng.normal(size=n), rng.normal(size=n), rng.integers(1, 4, n)
        if s % 2:
            x1 = np.where(y == 3, np.abs(x1) + 0.5, -np.abs(x1) - 0.5)
        else:
            x1 = np.where(y == 3, np.abs(x1), -np.abs(x1) * (rng.uniform(size=n) > .02))
        out.append(dict(tag=f"sep{s}", df=pd.DataFrame({"y": [f"L{v}" for v in y], "x1": x1, "x2": x2}),
                        formula="y ~ x1 + x2", levels=["L1", "L2", "L3"], terms=[("x1",), ("x2",)]))
    rng = np.random.default_rng(9)
    x = rng.normal(size=100)
    out.append(dict(tag="k2complete", df=pd.DataFrame({"y": np.where(x > 0, "b", "a"), "x": x}), formula="y ~ x",
                    levels=["a", "b"], terms=[("x",)]))
    rng = np.random.default_rng(10)
    g = rng.choice(["u", "v", "w"], 90)
    y = np.where(g == "w", rng.choice(["a", "b"], 90), rng.choice(["a", "b", "c"], 90))   # c never in cell w
    out.append(dict(tag="emptycell", df=pd.DataFrame({"y": y, "x": rng.normal(size=90), "g": g}),
                    formula="y ~ x + g", levels=["a", "b", "c"], terms=[("x",), ("g",)], flv={"g": ["u", "v", "w"]}))
    rng = np.random.default_rng(11)
    x = np.sort(1000 + rng.normal(size=20))
    y = np.where(np.arange(20) < 8, rng.choice(["c1", "c2"], 20), rng.choice(["c3", "c4"], 20))
    out.append(dict(tag="nearcollinear", df=pd.DataFrame({"y": y, "x": x}), formula="y ~ x",
                    levels=["c1", "c2", "c3", "c4"], terms=[("x",)]))
    return out


def _overlap_cases() -> list[dict]:
    """MLE exists: strong but overlapping effects, sparse categories, ill-scaled / offset predictors, K = 2."""
    out = []
    for s in range(1, 4):
        rng = np.random.default_rng(200 + s)
        n = 1500
        x = rng.normal(size=n)
        eta = np.c_[np.zeros(n), 6 * x, -6 * x + 1]
        P = np.exp(eta)
        P /= P.sum(1, keepdims=True)
        y = np.array([rng.choice(["a", "b", "c"], p=p) for p in P])
        out.append(dict(tag=f"strong{s}", df=pd.DataFrame({"y": y, "x": x}), formula="y ~ x", levels=["a", "b", "c"],
                        terms=[("x",)]))
    for s, (mu, sd) in enumerate([(5e4, 1e3), (0.0, 1e-4), (2000.0, 3.0)], start=1):
        rng = np.random.default_rng(300 + s)
        n = 300
        z, w = rng.normal(size=n), rng.normal(size=n)
        eta = np.c_[np.zeros(n), .8 * z - .5 * w, -.6 * z + .9 * w]
        P = np.exp(eta)
        P /= P.sum(1, keepdims=True)
        y = np.array([rng.choice(["a", "b", "c"], p=p) for p in P])
        out.append(dict(tag=f"scaled{s}", df=pd.DataFrame({"y": y, "u": mu + sd * z, "w": w}), formula="y ~ u + w",
                        levels=["a", "b", "c"], terms=[("u",), ("w",)]))
    rng = np.random.default_rng(400)
    x = rng.normal(size=400)
    y = np.where(rng.uniform(size=400) < 1 / (1 + np.exp(-(0.5 + 1.2 * x))), "b", "a")
    out.append(dict(tag="k2overlap", df=pd.DataFrame({"y": y, "x": 1990 + 7 * x}), formula="y ~ x", levels=["a", "b"],
                    terms=[("x",)]))
    return out


def _random_cases(n_sets: int = 120) -> list[dict]:
    """Small random data sets (n 12..80, K 2..4, a factor in half of them): separation is frequent."""
    rng = np.random.default_rng(2026)
    out = []
    for r in range(n_sets):
        n = int(rng.choice([12, 20, 30, 50, 80]))
        K = int(rng.integers(2, 5))
        x = rng.normal(size=n) * 10.0 ** rng.integers(-3, 4) + rng.choice([0.0, 1e3])
        g = rng.choice(["u", "v", "w"], n)
        xs = (x - x.mean()) / x.std()
        sh = rng.uniform(0, 4)
        eta = np.column_stack([np.zeros(n)] + [sh * (k - 2.5) * xs + rng.normal() for k in range(2, K + 1)])
        P = np.exp(eta - eta.max(1, keepdims=True))
        P /= P.sum(1, keepdims=True)
        y = np.array([f"c{rng.choice(K, p=p) + 1}" for p in P])
        lev = sorted(set(y))
        if len(lev) < 2:
            continue
        withg = r % 2 == 1 and len(set(g)) == 3
        out.append(dict(tag=f"r{r:03d}", df=pd.DataFrame({"y": y, "x": x, "g": g}),
                        formula="y ~ x + g" if withg else "y ~ x", levels=lev,
                        terms=[("x",), ("g",)] if withg else [("x",)], flv={"g": ["u", "v", "w"]} if withg else {}))
    return out


def _oracle(c: dict) -> bool:
    X, _, _ = design(c["df"], c["terms"], c.get("flv"))
    return lp_separated(X, codes(c["df"]["y"], c["levels"]), len(c["levels"]))


# ============================================================================================ BETA3-AUD-01

def _two_category_comparison_data():
    rng = np.random.default_rng(2026)
    n = 500
    z, q = rng.normal(size=n), rng.normal(size=n)
    eta = np.c_[np.zeros(n), .7 * z - .3 * q, -.5 * z, .3 * q - .2]
    P = np.exp(eta)
    P /= P.sum(1, keepdims=True)
    y = np.array([rng.choice(["k1", "k2", "k3", "k4"], p=p) for p in P])
    m = np.where(np.isin(y, ["k1", "k2"]), rng.normal(size=n), np.nan)     # common sample: categories k1, k2 only
    return pd.DataFrame({"yr": 1990 + 7 * z, "m": m, "y": y})


@pytest.mark.r
def test_beta3_aud_01_two_category_comparison_is_the_converged_logistic_mle(r_session, tmp_path):
    """Red at ad0010f: both fits 'not converged to the maximum likelihood [multinom.fit.not_at_mle]: the design could
    not be rebuilt', converged = FALSE, unpolished estimates. Green: converged, no flag, logLik = the binary logistic
    MLE (statsmodels Logit and the independent numpy Newton with K = 2), nested LR = 2 (ll2 - ll1)."""
    import statsmodels.api as sm

    from statexplore.analysis.comparison import compare
    from statexplore.analysis.models import ModelSpec

    df = _two_category_comparison_data()
    ds, _ = load(tmp_path, df, "c2.csv", {"yr": "continuous", "m": "continuous", "y": "nominal"})
    res, _ = compare(r_session, ds, [ModelSpec("y", [("yr",)], "multinomial", label="small"),
                                     ModelSpec("y", [("yr",), ("m",)], "multinomial", label="large")],
                     common_sample=True)
    assert not any(FLAG in m for m in res.messages), res.messages
    ft = table(res, "Model fit").set_index("model")
    assert ft["converged"].astype(bool).all(), ft
    cs = df.dropna()
    yb = (cs["y"] == "k2").to_numpy(float)
    for label, cols in (("small", ["yr"]), ("large", ["yr", "m"])):
        X = np.column_stack([np.ones(len(cs))] + [cs[c].to_numpy(float) for c in cols])
        ll_sm = sm.Logit(yb, X).fit(method="newton", tol=1e-14, maxiter=200, disp=0).llf
        ll_np = mle(X, codes(cs["y"], ["k1", "k2"]), 2)["loglik"]
        assert abs(ll_sm - ll_np) <= 1e-8
        assert abs(ft.loc[label, "logLik"] - ll_sm) <= 1e-7, (label, ft.loc[label, "logLik"], ll_sm)
        assert int(ft.loc[label, "n"]) == len(cs) and int(ft.loc[label, "parameters"]) == X.shape[1]
    nest = table(res, "Nested model tests").iloc[0]
    assert abs(nest["statistic"] - 2 * (ft.loc["large", "logLik"] - ft.loc["small", "logLik"])) <= 1e-6


@pytest.mark.r
def test_beta3_aud_01_two_category_rule_equals_glm_binomial(tmp_path):
    """R level, every way the rule can meet two categories: a two-level factor outcome (ill-scaled predictor, so nnet's
    stop is off the maximum and the Newton stage must run), a three-level factor with one EMPTY level (validation
    training samples), a factor predictor. Each equals glm(binomial) (tight control) within 1e-6 SE, SE rel 1e-6, and
    the independent numpy reference; converged, decrement <= 1e-6, polished (Newton steps > 0 where nnet stopped
    early). Red at ad0010f: convergence 1, newton_iter 0, 'the design could not be rebuilt'."""
    rng = np.random.default_rng(7)
    n = 300
    x1, x2 = rng.normal(50, 10, n), rng.normal(size=n) * 1e-3
    yb = rng.uniform(size=n) < 1 / (1 + np.exp(-(-3 + 0.06 * x1 + 400 * x2)))
    g = rng.choice(["p", "q", "r"], n)
    df = pd.DataFrame({"y": np.where(yb, "b", "a"), "x1": x1, "x2": x2, "g": g})
    p = tmp_path / "k2.csv"
    df.to_csv(p, index=False, float_format="%.17g")
    code = (".libPaths(Sys.getenv('R_LIBS')); suppressMessages(library(nnet))\n" + _helpers() + f"""
d <- read.csv('{rpath(p)}', stringsAsFactors = TRUE)
one <- function(f, dd) {{
  m <- suppressWarnings(sx_multinom(f, dd, Hess = TRUE)); V <- sx_mn_vcov(m)
  gl <- stats::glm(f, data = dd, family = stats::binomial(), control = stats::glm.control(epsilon = 1e-14, maxit = 100))
  list(B = unname(coef(m)), se = unname(sqrt(diag(V))), Bg = unname(coef(gl)), seg = unname(sqrt(diag(stats::vcov(gl)))),
       ll = as.numeric(logLik(m)), llg = as.numeric(logLik(gl)), conv = m$convergence, sx = m$sx_mn, lev = m$lev,
       nw = length(m$wts))
}}
d3 <- d; d3$y <- factor(as.character(d3$y), levels = c("a", "b", "zz"))       # one empty level: nnet keeps 2
out <- list(two = one(y ~ x1 + x2, d), empty_level = one(y ~ x1 + x2, d3), factor = one(y ~ x1 + g, d))
""")
    out = rjson(code, tmp_path, "k2.R")
    yc = codes(df["y"], ["a", "b"])
    for key, terms, lv in (("two", [("x1",), ("x2",)], None), ("empty_level", [("x1",), ("x2",)], None),
                           ("factor", [("x1",), ("g",)], {"g": ["p", "q", "r"]})):
        o = out[key]
        X, _, _ = design(df, terms, lv)
        ref = mle(X, yc, 2)
        B, se, Bg, seg = (np.array(o[k], float) for k in ("B", "se", "Bg", "seg"))
        assert o["lev"] == ["a", "b"] and o["nw"] == X.shape[1] + 1, (key, o["lev"], o["nw"])
        assert o["conv"] == 0 and o["sx"]["converged"] is True and o["sx"]["decrement"] <= 1e-6, (key, o["sx"])
        assert o["sx"]["id"] == "" and o["sx"]["reason"] == "", (key, o["sx"])
        assert np.all(np.abs(B - Bg) <= 1e-6 * seg), (key, np.abs(B - Bg) / seg)
        assert np.all(np.abs(se / seg - 1) <= 1e-6), (key, se / seg - 1)
        assert np.all(np.abs(B - ref["B"][0]) <= 1e-6 * ref["se"][0]), key
        assert abs(o["ll"] - o["llg"]) <= 1e-8 and abs(o["ll"] - ref["loglik"]) <= 1e-7, key
    assert out["two"]["sx"]["newton_iter"] > 0          # nnet stopped early on the ill-scaled data: polished


@pytest.mark.r
def test_beta3_aud_01_other_entry_points_refuse_or_handle_two_categories(r_session, tmp_path):
    """The ordinary analysis keeps its controlled refusal (two observed categories: 'needs at least three observed
    categories'); Discovery keeps its invalid-row refusal; the rule itself (Model Comparison, validation refits,
    Type II reduced models, null models) handles K = 2 (test above)."""
    from statexplore.discovery import rcode

    df = _two_category_comparison_data().dropna()
    ds, _ = load(tmp_path, df[["yr", "y"]], "o2.csv", {"yr": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["yr"])
    assert res.status.value in ("invalid", "failed")
    assert "A multinomial outcome needs at least three observed categories." in " ".join(res.messages), res.messages
    src = Path(rcode.__file__).read_text(encoding="utf-8")
    assert 'if (sx_disc_family %in% c("ordinal", "multinomial", "clmm") && K < 3)' in src
    assert 'return(invalid(sprintf("only %d outcome categories observed in the analysed rows", K)))' in src


# ============================================================================================ BETA3-AUD-02

@pytest.mark.r
def test_beta3_aud_02_separation_is_flagged_and_agrees_with_an_independent_lp(tmp_path):
    """Every separated data set (auditor's complete / quasi-complete generator, K = 2, an empty factor cell, a
    near-collinear split) is flagged multinom.fit.separation and never converged; every overlapping set (strong
    effects, ill-scaled, K = 2) is converged and unflagged; 120 random small sets: the rule's verdict equals the
    independent LP for every set. Red at ad0010f: the separated sets are converged = TRUE."""
    sep, ovl, rnd = _sep_cases(), _overlap_cases(), _random_cases()
    got = {v["tag"]: v for v in _rule_verdicts(sep + ovl + rnd, tmp_path)}
    for c in sep:
        v = got[c["tag"]]
        assert _oracle(c) is True, c["tag"]
        assert v["convergence"] == 1 and v["id"] == SEPARATION and v["separation"] is True, (c["tag"], v)
        assert v["flag"].startswith(f"not converged to the maximum likelihood [{SEPARATION}]: no finite maximum"), v
    for c in ovl:
        v = got[c["tag"]]
        assert _oracle(c) is False, c["tag"]
        assert v["convergence"] == 0 and v["id"] == "" and v["flag"] == "", (c["tag"], v)
    n_sep = 0
    for c in rnd:
        v, o = got[c["tag"]], _oracle(c)
        n_sep += o
        assert (v["id"] == SEPARATION) is o, (c["tag"], o, v)
        if o:
            assert v["convergence"] == 1
    assert 20 <= n_sep <= len(rnd) - 20, n_sep       # both verdicts well represented
    print(f"random sets: {len(rnd)}, separated by the oracle: {n_sep}; all verdicts agree")


@pytest.mark.r
def test_beta3_aud_02_no_false_flags_on_the_d03_sweep_and_pf024(tmp_path):
    """Zero false flags: the D03 sweep generator (docs WS_D03_NOTES; ratios 1..1e8 x 20 seeds x centred / offset 50 SD,
    200 fits) and PF024's SX001 (Stress + age10, Stress + raw Age): every fit converged, no identifier, the exact LP
    (forced, screen bypassed) says the MLE exists, and the flatness screen is >= 1e4 times above its 1e-8 threshold."""
    from w103_util import pinned

    from statexplore.analysis import multinom_rule as MR

    sx = rpath(pinned("PF019_031/SX001_Independent_Groups.csv"))
    code = (".libPaths(Sys.getenv('R_LIBS')); suppressMessages(library(nnet))\n" + _helpers() + f"""
res <- list()
one <- function(tag, f, d) {{
  m <- sx_multinom(f, d)
  mf <- stats::model.frame(f, d); X <- stats::model.matrix(attr(mf, "terms"), mf)
  yy <- factor(as.character(stats::model.response(mf)), levels = m$lev)
  lp <- sx_mn_separated(sx_mn_basis(X), as.integer(yy), length(m$lev))
  res[[length(res) + 1]] <<- list(tag = tag, conv = m$convergence, id = m$sx_mn$id, flat = m$sx_mn$flatness,
                                  sep = m$sx_mn$separation, lp = lp)
}}
cfgs <- expand.grid(ratio = c(1, 1e2, 1e4, 1e6, 1e8), seed = 1:20, offset = c(0, 1))
for (i in seq_len(nrow(cfgs))) {{
  r <- cfgs$ratio[i]; set.seed(1000 + cfgs$seed[i]); n <- 300
  za <- rnorm(n); zb <- rnorm(n)
  P <- cbind(1, exp(0.8 * za - 0.5 * zb), exp(-0.6 * za + 0.9 * zb)); P <- P / rowSums(P)
  y <- apply(P, 1, function(p) sample(c("a", "b", "c"), 1, prob = p))
  d <- data.frame(a = sqrt(r) * za + cfgs$offset[i] * 50 * sqrt(r), b = zb / sqrt(r), y = factor(y))
  one(sprintf("sweep %g %d %d", r, cfgs$seed[i], cfgs$offset[i]), y ~ a + b, d)
}}
pf <- read.csv('{sx}', stringsAsFactors = TRUE); pf$Group <- stats::relevel(pf$Group, "Control")
pf$age10 <- (pf$Age - 50) / 10
one("PF024 age10", Group ~ Stress + age10, pf); one("PF024 raw Age", Group ~ Stress + Age, pf)
out <- res
""")
    out = rjson(code, tmp_path, "sweep.R")
    assert len(out) == 202
    bad = [o for o in out if o["conv"] != 0 or o["id"] != "" or o["lp"] is not False or o["sep"] is True]
    assert bad == [], bad[:5]
    flat = min(o["flat"] for o in out)
    assert flat >= 1e4 * MR.MN_FLAT_TOL, flat
    print(f"{len(out)} fits, 0 flagged, LP: MLE exists for all, min flatness {flat:.3g}")


@pytest.mark.r
def test_beta3_aud_02_app_paths_flag_separation_never_converged(r_session, r_worker, tmp_path):
    """Ordinary analysis, Model Comparison and Discovery on separated data: the stable identifier
    multinom.fit.separation in the check / flag, converged = FALSE in the table and the stored diagnostics; the inherited 'possible separation' warning stays. Red at ad0010f: converged TRUE, no identifier."""
    from statexplore.analysis.comparison import compare
    from statexplore.analysis.models import ModelSpec
    rng = np.random.default_rng(3)
    xs = np.r_[rng.normal(-5, .3, 10), rng.normal(0, .3, 10), rng.normal(5, .3, 10)]
    df = pd.DataFrame({"x": xs, "z": rng.normal(size=30), "y": ["a"] * 10 + ["b"] * 10 + ["c"] * 10})
    ds, _ = load(tmp_path, df, "sep.csv", {"x": "continuous", "z": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x"])
    assert res.status.value == "warning"
    assert any(m.startswith("Check: The model did not converge to the maximum likelihood [multinom.fit.separation]: "
                            "no finite maximum likelihood estimate exists") for m in res.messages), res.messages
    assert any("possible separation" in m for m in res.messages)
    assert bool(table(res, "Model fit").iloc[0]["converged"]) is False
    sup = res.values["supplement"]["multinom_fit"]
    assert sup["converged"] is False and sup["separation"] is True and sup["id"] == SEPARATION
    assert res.values["supplement"]["multinom_null_fit"]["converged"] is True      # the null model has an MLE

    cres, _ = compare(r_session, ds, [ModelSpec("y", [("z",)], "multinomial", label="small"),
                                      ModelSpec("y", [("z",), ("x",)], "multinomial", label="large")],
                      common_sample=True)
    ft = table(cres, "Model fit").set_index("model")
    assert bool(ft.loc["small", "converged"]) is True and bool(ft.loc["large", "converged"]) is False
    assert [m for m in cres.messages if f"[{SEPARATION}]" in m] and all(
        m.startswith("Check: large: ") for m in cres.messages if FLAG in m), cres.messages

    from statexplore.discovery.engine import create_run, execute
    from statexplore.discovery.space import SearchSettings

    run = create_run(ds, SearchSettings(outcome="y", family="multinomial", candidates=["x", "z"], workers=1,
                                        max_models=None, max_minutes=None, strategy="main"))
    execute(run, ds, workdir=tmp_path / "disc")
    rows = {r["formula"].replace(" ", ""): r for r in run.rows}
    fl = lambda r: r.get("flags") if isinstance(r.get("flags"), str) else " ".join(map(str, r.get("flags") or []))  # noqa: E731
    sep_rows = [f for f, r in rows.items() if "x" in f.split("~")[1].split("+")]
    assert sep_rows and all(f"[{SEPARATION}]" in fl(rows[f]) for f in sep_rows), {f: fl(r) for f, r in rows.items()}
    assert all(FLAG not in fl(r) for f, r in rows.items() if f not in sep_rows), {f: fl(r) for f, r in rows.items()}


def test_beta3_aud_02_statements_and_constants_agree():
    """The R text, the Python constants, the C42 registry limitation and the module docstring say the same thing."""
    from statexplore.analysis import multinom_rule as MR
    from statexplore.core.registry import capability

    h = MR.MULTINOM_R_HELPERS
    assert MR.SEPARATION == SEPARATION and f'sx_mn_sep_id <- "{SEPARATION}"' in h
    assert MR.MN_FLAT_TOL == 1e-8 and "sx_mn_flat_tol <- 1e-8" in h and "sx_mn_tol <- 1e-6" in h
    lim = capability("multinom_reg").limitations
    assert any(f"[{NOT_AT_MLE}]" in x for x in lim) and any(f"[{SEPARATION}]" in x for x in lim)
    doc = " ".join(MR.__doc__.split())
    assert "separation check (BETA3-AUD-02)" in doc and "flagged with SEPARATION, never converged" in doc
    assert "(e.g. complete separation: no MLE exists)" not in doc          # the beta.3 audit's untrue claim
    rn = (Path(__file__).resolve().parents[1] / "docs" / "v1.4.0-beta.3" / "RELEASE_NOTES_v1.4.0-beta.3.md")
    if rn.is_file():
        txt = rn.read_text(encoding="utf-8")
        assert f"`{SEPARATION}`" in txt
