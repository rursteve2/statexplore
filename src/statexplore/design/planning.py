"""v1.6.0 planning routes (workstream H): P03 per-arm recruitment, P04 reliability / agreement precision and power,
P05 factor-analysis sample-size planning by simulated recovery (WS_POWER_NOTES.md 1.5-1.7).

P04 closed forms are exact under their stated normal models where noted, otherwise labelled approximations; every
search scans whole n (no monotonicity assumed beyond the scan). P05 runs through the P06 batch engine
(design.simulate.execute: dedicated worker, streams, batches, cancellation, journal).
"""
from __future__ import annotations

import hashlib
import json
import math
import threading
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable

from ..core.refusals import Flag, Refused
from .power import entered, inflate
from .simulate import (MCSettings, SimInputError, _h, _rv, execute, interval, Job, validate as _sim_validate)

N_MAX = 100_000


def _z(conf: float) -> float:
    from scipy.stats import norm

    return float(norm.ppf(1 - (1 - conf) / 2))


def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise SimInputError(msg)


# ============================================================================================ P03 recruitment

def recruitment_plan(analysable: list[int], attrition: float, capacity: int, max_clusters: list[int] | None = None
                     ) -> dict[str, Any]:
    """Per arm (unequal allocation allowed): analysable target, recruited = inflate(n_arm, attrition) (inherited exact
    rational rounding, V151-C-08), clusters = ceil(recruited / capacity) (exact integer), planned capacity = clusters x
    capacity. The four quantities are reported separately; a declared maximum number of clusters per arm that cannot
    hold the recruitment is refused (p03.capacity_exceeded)."""
    _check(len(analysable) >= 1 and all(isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 10 ** 9
                                        for n in analysable), "Analysable targets must be whole numbers >= 1.")
    a = entered(attrition)
    _check(0 <= a < 1, "Attrition must be in [0, 1).")
    _check(isinstance(capacity, int) and not isinstance(capacity, bool) and capacity >= 1, "Cluster capacity must be a whole number >= 1.")
    arms = []
    for i, n in enumerate(analysable):
        r = inflate(n, float(attrition))
        c = -(-r // capacity)
        row = {"arm": i, "analysable": n, "recruited": r, "clusters": c, "planned_capacity": c * capacity,
               "unused_places": c * capacity - r}
        if max_clusters is not None and c > max_clusters[i]:
            raise Refused("p03.capacity_exceeded", f"arm {i}: {c} clusters of {capacity} needed for {r} recruited, "
                                                   f"{max_clusters[i]} available")
        arms.append(row)
    return {"arms": arms, "total_analysable": sum(x["analysable"] for x in arms),
            "total_recruited": sum(x["recruited"] for x in arms), "total_clusters": sum(x["clusters"] for x in arms),
            "total_capacity": sum(x["planned_capacity"] for x in arms),
            "rule": "recruited = smallest whole r with r (1 - attrition) >= analysable (exact decimal arithmetic on the "
                    "entered attrition); clusters = ceil(recruited / capacity) per arm",
            "attrition_entered": str(a)}


# ============================================================================================ P04 closed forms

ICC_TYPES = {"ICC1": "ICC(1) one-way random", "ICC_C1": "ICC(C,1) two-way consistency"}


def _icc_type(planning: str, analysis: str | None) -> None:
    if planning not in ICC_TYPES:
        raise Refused("p04.icc_type_incompatible", f"planning type {planning!r} has no verified planning formula here")
    if analysis is not None and analysis != planning:
        raise Refused("p04.icc_type_incompatible", f"planning {planning}, analysis {analysis}")


def _icc_df2(t: str, n: int, k: int) -> int:
    return n * (k - 1) if t == "ICC1" else (n - 1) * (k - 1)


def icc_bonett_n(rho: float, k: int, width: float, conf: float = 0.95, icc_type: str = "ICC1",
                 analysis_type: str | None = None) -> dict[str, Any]:
    """Bonett (2002) large-sample n for a desired CI width w (approximation, labelled):
    n = ceil(8 z^2 (1 - rho)^2 (1 + (k - 1) rho)^2 / (k (k - 1) w^2) + 1)."""
    _icc_type(icc_type, analysis_type)
    _check(0 <= rho < 1 and isinstance(k, int) and k >= 2 and 0 < width < 2, "Need 0 <= rho < 1, k >= 2, 0 < w < 2.")
    z = _z(conf)
    raw = 8 * z * z * (1 - rho) ** 2 * (1 + (k - 1) * rho) ** 2 / (k * (k - 1) * width ** 2) + 1
    return {"n": max(2, math.ceil(raw)), "raw": raw, "method": "Bonett (2002) large-sample approximation",
            "icc_type": ICC_TYPES[icc_type]}


def icc_ci(F: float, n: int, k: int, conf: float, icc_type: str = "ICC1") -> tuple[float, float]:
    """Exact F-based CI of ICC(1) / ICC(C,1) (Shrout & Fleiss 1979; McGraw & Wong 1996) from the observed F."""
    from scipy.stats import f as fd

    d1, d2 = n - 1, _icc_df2(icc_type, n, k)
    a = 1 - conf
    FL = F / fd.ppf(1 - a / 2, d1, d2)
    FU = F * fd.ppf(1 - a / 2, d2, d1)
    return ((FL - 1) / (FL + k - 1), (FU - 1) / (FU + k - 1))


def icc_expected_width(rho: float, n: int, k: int, conf: float = 0.95, icc_type: str = "ICC1") -> float:
    """E[width] of the exact F CI under the normal model: F_obs = (1 + k theta) F(n - 1, df2), theta = rho / (1 - rho);
    expectation by adaptive quadrature over the F density (exact model, numerical integration)."""
    from scipy import integrate
    from scipy.stats import f as fd

    _check(0 <= rho < 1 and n >= 2 and k >= 2, "Need 0 <= rho < 1, n >= 2, k >= 2.")
    d1, d2 = n - 1, _icc_df2(icc_type, n, k)
    c = 1 + k * rho / (1 - rho)
    a = 1 - conf
    q1, q2 = fd.ppf(1 - a / 2, d1, d2), fd.ppf(1 - a / 2, d2, d1)

    def w(x: float) -> float:
        F = c * x
        FL, FU = F / q1, F * q2
        return ((FU - 1) / (FU + k - 1) - (FL - 1) / (FL + k - 1)) * fd.pdf(x, d1, d2)

    lo, hi = fd.ppf(1e-12, d1, d2), fd.ppf(1 - 1e-12, d1, d2)
    val, _err = integrate.quad(w, lo, hi, limit=500, epsabs=0.0, epsrel=1e-10,
                               points=[float(fd.ppf(q, d1, d2)) for q in (1e-6, 0.01, 0.5, 0.99, 1 - 1e-6)])
    return float(val)


def icc_n_for_width(rho: float, k: int, width: float, conf: float = 0.95, icc_type: str = "ICC1",
                    analysis_type: str | None = None, n_max: int = 5000) -> dict[str, Any]:
    """Smallest n (scan from 3) whose exact expected CI width <= width; Bonett's approximation shown alongside."""
    _icc_type(icc_type, analysis_type)
    b = icc_bonett_n(rho, k, width, conf, icc_type)
    n = 3
    while n <= n_max:
        e = icc_expected_width(rho, n, k, conf, icc_type)
        if e <= width:
            return {"n": n, "expected_width": e, "expected_width_previous": icc_expected_width(rho, n - 1, k, conf, icc_type),
                    "bonett": b, "method": "exact expected width of the F interval (normal model), scan over n"}
        n += 1
    return {"n": None, "bonett": b, "note": f"not reached up to n = {n_max}"}


def icc_power(rho0: float, rho1: float, n: int, k: int, alpha: float = 0.05, icc_type: str = "ICC1",
              analysis_type: str | None = None) -> dict[str, Any]:
    """Walter, Eliasziw & Donner (1998), exact under the normal model: one-sided F test of H0 rho = rho0 against
    rho1 > rho0; power = P(F(df1, df2) > (1 + k theta0)/(1 + k theta1) F_{1-alpha}(df1, df2))."""
    from scipy.stats import f as fd

    _icc_type(icc_type, analysis_type)
    _check(0 <= rho0 < rho1 < 1 and n >= 2 and k >= 2 and 0 < alpha < 0.5, "Need 0 <= rho0 < rho1 < 1, n, k >= 2.")
    d1, d2 = n - 1, _icc_df2(icc_type, n, k)
    t0, t1 = rho0 / (1 - rho0), rho1 / (1 - rho1)
    c = (1 + k * t0) / (1 + k * t1)
    p = float(fd.sf(c * fd.ppf(1 - alpha, d1, d2), d1, d2))
    return {"power": p, "df1": d1, "df2": d2, "critical_ratio": c,
            "method": "Walter, Eliasziw & Donner (1998) exact F (normal model)", "icc_type": ICC_TYPES[icc_type]}


def icc_n_for_power(rho0: float, rho1: float, k: int, target: float = 0.8, alpha: float = 0.05,
                    icc_type: str = "ICC1", analysis_type: str | None = None, n_max: int = 20000) -> dict[str, Any]:
    _icc_type(icc_type, analysis_type)
    for n in range(3, n_max + 1):
        p = icc_power(rho0, rho1, n, k, alpha, icc_type)["power"]
        if p >= target:
            return {"n": n, "power": p, "power_previous": icc_power(rho0, rho1, n - 1, k, alpha, icc_type)["power"]}
    return {"n": None, "note": f"not reached up to n = {n_max}"}


def alpha_bonett_n(alpha_c: float, k: int, width: float, conf: float = 0.95) -> dict[str, Any]:
    """Bonett (2002) n for Cronbach's alpha CI width w (approximation, labelled):
    n = ceil(8 k / (k - 1) (1 - alpha)^2 z^2 / w^2 + 2)."""
    _check(0 <= alpha_c < 1 and isinstance(k, int) and k >= 2 and 0 < width < 2, "Need 0 <= alpha < 1, k >= 2, 0 < w < 2.")
    z = _z(conf)
    raw = 8 * k / (k - 1) * (1 - alpha_c) ** 2 * z * z / width ** 2 + 2
    return {"n": math.ceil(raw), "raw": raw, "method": "Bonett (2002) large-sample approximation"}


def alpha_feldt_expected_width(alpha_c: float, n: int, k: int, conf: float = 0.95) -> float:
    """Exact E[width] of the Feldt interval (R08 default) under the compound-symmetric normal model:
    1 - alpha_hat = (1 - alpha) / F, F ~ F(n - 1, (n - 1)(k - 1)); width = (1 - alpha_hat)(F_{1-a/2} - F_{a/2}),
    E[1/F] = (n - 1)/(n - 3), so E[width] = (1 - alpha)(n - 1)/(n - 3) (F_{1-a/2} - F_{a/2}) (n > 3)."""
    from scipy.stats import f as fd

    _check(n > 3 and k >= 2, "Need n > 3 and k >= 2.")
    d1, d2 = n - 1, (n - 1) * (k - 1)
    a = 1 - conf
    return float((1 - alpha_c) * (n - 1) / (n - 3) * (fd.ppf(1 - a / 2, d1, d2) - fd.ppf(a / 2, d1, d2)))


def alpha_n_for_width(alpha_c: float, k: int, width: float, conf: float = 0.95, n_max: int = 100000) -> dict[str, Any]:
    b = alpha_bonett_n(alpha_c, k, width, conf)
    for n in range(4, n_max + 1):
        e = alpha_feldt_expected_width(alpha_c, n, k, conf)
        if e <= width:
            return {"n": n, "expected_width": e, "bonett": b,
                    "method": "exact expected Feldt-interval width (compound-symmetric normal model), scan over n"}
    return {"n": None, "bonett": b}


def _c4(n: int) -> float:
    return math.exp(0.5 * math.log(2 / (n - 1)) + math.lgamma(n / 2) - math.lgamma((n - 1) / 2))


def loa_expected_width(n: int, sigma: float = 1.0, z_p: float = 1.959963984540054, conf: float = 0.95) -> dict[str, Any]:
    """Exact CI of one Bland-Altman limit mu + z_p sigma (Carkeet 2015; noncentral t, df n - 1, ncp z_p sqrt(n)):
    [d + s t_lo / sqrt(n), d + s t_hi / sqrt(n)]; E[width] = sigma c4(n) (t_hi - t_lo) / sqrt(n) (exact)."""
    from scipy.stats import nct

    _check(n >= 3 and sigma > 0, "Need n >= 3 and sigma > 0.")
    a = 1 - conf
    df, nc = n - 1, z_p * math.sqrt(n)
    tl, th = float(nct.ppf(a / 2, df, nc)), float(nct.ppf(1 - a / 2, df, nc))
    return {"expected_width": sigma * _c4(n) * (th - tl) / math.sqrt(n), "t_low": tl, "t_high": th, "c4": _c4(n),
            "method": "exact noncentral-t interval of a limit of agreement (Carkeet 2015)"}


def loa_n_for_width(width: float, sigma: float = 1.0, conf: float = 0.95, n_max: int = 20000) -> dict[str, Any]:
    _check(width > 0, "Need a positive width.")
    for n in range(3, n_max + 1):
        e = loa_expected_width(n, sigma, conf=conf)["expected_width"]
        if e <= width:
            return {"n": n, "expected_width": e}
    return {"n": None}


def kappa_cells(prevalence: float, kappa: float) -> list[float]:
    """Two raters, binary, equal marginals pi: p11 = pi^2 + k pi(1 - pi), p00 = (1 - pi)^2 + k pi(1 - pi),
    p10 = p01 = pi(1 - pi)(1 - k) (order 11, 10, 01, 00)."""
    pi = prevalence
    q = pi * (1 - pi)
    cells = [pi * pi + kappa * q, q * (1 - kappa), q * (1 - kappa), (1 - pi) ** 2 + kappa * q]
    if min(cells) < 0:
        raise SimInputError("This kappa is impossible at this prevalence (a cell probability would be negative).")
    return cells


def kappa_fce(counts, conf: float = 0.95):
    """Cohen's kappa and the FCE (1969) non-null Wald CI from 2 x 2 counts (n11, n10, n01, n00) - the A01 default
    (analysis/agreement_r.py sx_ag_kappa, identity weights), vectorized over rows."""
    import numpy as np

    c = np.atleast_2d(np.asarray(counts, dtype=float))
    n = c.sum(axis=1)
    p11, p10, p01, p00 = (c[:, i] / n for i in range(4))
    r1, r0 = p11 + p10, p01 + p00          # rater A margins (1, 0)
    c1, c0 = p11 + p01, p10 + p00          # rater B margins
    po = p11 + p00
    pe = r1 * c1 + r0 * c0
    with np.errstate(divide="ignore", invalid="ignore"):
        k = (po - pe) / (1 - pe)
        # w = identity: ws[i, j] = c_i + r_j
        t = (p11 * (1 - (c1 + r1) * (1 - k)) ** 2 + p00 * (1 - (c0 + r0) * (1 - k)) ** 2
             + p10 * ((c1 + r0) * (1 - k)) ** 2 + p01 * ((c0 + r1) * (1 - k)) ** 2)
        v = (t - (k - pe * (1 - k)) ** 2) / (n * (1 - pe) ** 2)
    deg = (1 - pe) <= 1e-12
    se = np.sqrt(np.maximum(v, 0))
    z = _z(conf)
    return k, se, 2 * z * se, deg


def kappa_precision(prevalence: float, kappa: float, n: int, conf: float = 0.95, sims: int = 20000,
                    seed: int = 20261215) -> dict[str, Any]:
    """Expected width of the FCE Wald CI of kappa at n subjects (simulation, numpy PCG64 seeded); samples with an
    undefined kappa (all ratings in one category) are counted and excluded from the width mean (reported)."""
    import numpy as np

    _check(0 < prevalence < 1 and isinstance(n, int) and n >= 2 and 100 <= sims <= 10 ** 6, "Invalid kappa design.")
    cells = kappa_cells(prevalence, kappa)
    rng = np.random.Generator(np.random.PCG64(seed))
    counts = rng.multinomial(n, cells, size=sims)
    k, se, w, deg = kappa_fce(counts, conf)
    ok = ~deg
    m = float(w[ok].mean()) if ok.any() else None
    sd = float(w[ok].std(ddof=1)) if ok.sum() > 1 else None
    return {"expected_width": m, "mcse": sd / math.sqrt(ok.sum()) if sd is not None else None,
            "undefined": int(deg.sum()), "sims": sims, "seed": seed, "rng": "numpy PCG64",
            "method": "simulation of the FCE (1969) Wald interval (A01 default)", "cells": cells}


# ============================================================================================ P05 factor recovery

@dataclass(frozen=True)
class FactorDesign:
    loadings: tuple                 # p x m pattern (tuple of rows)
    phi: tuple = ()                 # m x m factor correlations (() = identity)
    n: int = 200
    thresholds: tuple = ()          # () continuous; else common thresholds -> ordinal items (polychoric)
    fm: str = "ml"
    rotate: str = "oblimin"
    congruence: float = 0.95        # recovery criterion per factor
    pa_sims: int = 100              # parallel-analysis null datasets per replicate (continuous only)
    per_item_rule: float | None = None   # a respondents-per-item rule -> refused (p05.universal_ratio)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["loadings"] = [list(r) for r in self.loadings]
        d["phi"] = [list(r) for r in self.phi]
        d["thresholds"] = list(self.thresholds)
        return d

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "FactorDesign":
        kw = dict(d)
        kw["loadings"] = tuple(tuple(float(x) for x in r) for r in kw["loadings"])
        kw["phi"] = tuple(tuple(float(x) for x in r) for r in kw.get("phi") or ())
        kw["thresholds"] = tuple(float(x) for x in kw.get("thresholds") or ())
        return FactorDesign(**kw)


FA_FIELDS = ["rep", "h1", "status", "heywood", "recovered", "min_congruence", "max_phi_error", "retained", "message"]


def factor_validate(d: FactorDesign) -> dict[str, Any]:
    import numpy as np

    if d.per_item_rule is not None:
        raise Refused("p05.universal_ratio", f"{d.per_item_rule:g} respondents per item requested as the criterion")
    L = np.array(d.loadings, dtype=float)
    _check(L.ndim == 2 and L.shape[0] >= 3 and 1 <= L.shape[1] <= 6, "Loadings must be a p x m matrix (p >= 3, m <= 6).")
    p, m = L.shape
    Phi = np.eye(m) if not d.phi else np.array(d.phi, dtype=float)
    _check(Phi.shape == (m, m) and np.allclose(Phi, Phi.T) and np.allclose(np.diag(Phi), 1)
           and np.linalg.eigvalsh(Phi).min() > 0, "Phi must be an m x m correlation matrix (positive definite).")
    h2 = np.einsum("ij,jk,ik->i", L, Phi, L)
    _check(bool(np.all(h2 < 1)) and bool(np.all(h2 > 0)), "Every communality must lie in (0, 1).")
    dof = ((p - m) ** 2 - (p + m)) / 2
    _check(dof >= 0, "Too many factors for the number of items (negative degrees of freedom).")
    _check(isinstance(d.n, int) and p + 1 < d.n <= 100000, "n must exceed the number of items + 1.")
    _check(d.fm in ("ml", "minres", "pa"), "fm: ml, minres or pa.")
    _check(d.rotate in ("oblimin", "varimax", "none") or m == 1, "rotation: oblimin, varimax or none.")
    th = list(d.thresholds)
    _check(all(b > a for a, b in zip(th, th[1:])), "Thresholds must increase.")
    _check(0 < d.congruence < 1, "The congruence criterion is in (0, 1).")
    _check(0 <= d.pa_sims <= 1000, "pa_sims in [0, 1000].")
    return {"p": p, "m": m, "communalities": h2.tolist(), "Sigma": (L @ Phi @ L.T + np.diag(1 - h2)).tolist()}


_FA_R = r"""
sx_fa_cong <- function(A, B) colSums(A * B) / sqrt(colSums(A^2) * colSums(B^2))
sx_fa_align <- function(Lh, L) {   # best permutation (max total |congruence|) and signs
  m <- ncol(L); perms <- if (m == 1) matrix(1L, 1, 1) else { P <- as.matrix(expand.grid(rep(list(seq_len(m)), m)))
    P[apply(P, 1, function(r) length(unique(r)) == m), , drop = FALSE] }
  best <- NULL; bs <- -Inf
  for (i in seq_len(nrow(perms))) { pr <- perms[i, ]; cg <- sx_fa_cong(Lh[, pr, drop = FALSE], L)
    if (sum(abs(cg)) > bs + 1e-12) { bs <- sum(abs(cg)); best <- pr } }
  sg <- sign(sx_fa_cong(Lh[, best, drop = FALSE], L)); sg[sg == 0] <- 1
  list(perm = best, sign = sg)
}
sx_fa_one <- function(i) {
  Z <- matrix(stats::rnorm(sx_fa_n * sx_fa_p), sx_fa_n, sx_fa_p) %*% sx_fa_ch
  X <- if (length(sx_fa_tau)) apply(Z, 2, function(z) 1L + as.integer(rowSums(outer(z, sx_fa_tau, ">")))) else Z
  out <- list(rep = i, h1 = sprintf("%.17g", sum(X * seq_along(X))), status = "valid", heywood = 0L, recovered = 0L,
              min_congruence = NA_character_, max_phi_error = NA_character_, retained = NA_integer_, message = "")
  # parallel analysis (continuous only; PCA eigenvalues, multivariate-normal null, 95th percentile type 7)
  if (!length(sx_fa_tau) && sx_fa_B > 0) {
    ev <- eigen(stats::cor(X), symmetric = TRUE, only.values = TRUE)$values
    nul <- t(vapply(seq_len(sx_fa_B), function(b) eigen(stats::cor(matrix(stats::rnorm(sx_fa_n * sx_fa_p), sx_fa_n, sx_fa_p)),
                                                          symmetric = TRUE, only.values = TRUE)$values, numeric(sx_fa_p)))
    q <- apply(nul, 2, stats::quantile, probs = 0.95, type = 7)
    ex <- ev > q; out$retained <- if (all(ex)) sx_fa_p else which(!ex)[1] - 1L
  }
  R <- tryCatch(if (length(sx_fa_tau)) psych::polychoric(X)$rho else stats::cor(X), error = function(e) e)
  if (inherits(R, "error")) { out$status <- "failed:matrix"; out$message <- substr(conditionMessage(R), 1, 300); return(out) }
  if (any(!is.finite(R)) || min(eigen(R, symmetric = TRUE, only.values = TRUE)$values) <= 0) {
    out$status <- "failed:non_pd"; return(out) }
  warns <- character()
  f <- tryCatch(withCallingHandlers(psych::fa(R, nfactors = sx_fa_m, n.obs = sx_fa_n, fm = sx_fa_fm, rotate = sx_fa_rot),
                warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") }),
                error = function(e) e)
  if (inherits(f, "error")) { out$status <- "failed:error"; out$message <- substr(conditionMessage(f), 1, 300); return(out) }
  if (length(warns)) out$message <- substr(warns[1], 1, 300)
  u <- f$uniquenesses; h <- f$communality
  if (any(u <= 0.005 + 1e-6) || any(h >= 1)) { out$status <- "failed:heywood"; out$heywood <- 1L; return(out) }
  if (any(grepl("converge", warns, ignore.case = TRUE))) { out$status <- "failed:nonconvergence"; return(out) }
  Lh <- unclass(f$loadings)[, seq_len(sx_fa_m), drop = FALSE]
  al <- sx_fa_align(Lh, sx_fa_L)
  La <- sweep(Lh[, al$perm, drop = FALSE], 2, al$sign, "*")
  cg <- sx_fa_cong(La, sx_fa_L)
  out$min_congruence <- sprintf("%.17g", min(cg)); out$recovered <- as.integer(all(cg >= sx_fa_crit))
  if (sx_fa_m > 1) { Ph <- if (is.null(f$Phi)) diag(sx_fa_m) else f$Phi
    Pa <- (Ph[al$perm, al$perm] * outer(al$sign, al$sign))
    out$max_phi_error <- sprintf("%.17g", max(abs(Pa - sx_fa_Phi))) }
  out
}
"""


def factor_script(d: FactorDesign, seed: int, first: int, last: int) -> str:
    import numpy as np

    info = factor_validate(d)
    p, m = info["p"], info["m"]
    L = np.array(d.loadings, dtype=float)
    Phi = np.eye(m) if not d.phi else np.array(d.phi, dtype=float)
    S = np.array(info["Sigma"])
    lines = [
        f"sx_fa_n <- {int(d.n)}L; sx_fa_p <- {p}L; sx_fa_m <- {m}L; sx_fa_B <- {int(d.pa_sims)}L",
        f"sx_fa_L <- matrix({_rv(L.flatten(order='F'))}, {p}L, {m}L)",
        f"sx_fa_Phi <- matrix({_rv(Phi.flatten(order='F'))}, {m}L, {m}L)",
        f"sx_fa_Sigma <- matrix({_rv(S.flatten(order='F'))}, {p}L, {p}L)",
        "sx_fa_ch <- chol(sx_fa_Sigma)",
        f"sx_fa_tau <- {_rv(d.thresholds) if d.thresholds else 'numeric()'}",
        f"sx_fa_fm <- {json.dumps(d.fm)}; sx_fa_rot <- {json.dumps(d.rotate if m > 1 else 'none')}; sx_fa_crit <- {_h(d.congruence)}",
        _FA_R,
        f"RNGkind(\"L'Ecuyer-CMRG\", \"Inversion\", \"Rejection\"); set.seed({int(seed)}L)",
        "sx_fa_s <- .Random.seed",
        f"for (k in seq_len({int(first)}L - 1L)) sx_fa_s <- parallel::nextRNGStream(sx_fa_s)",
        f"sx_fa_rows <- vector(\"list\", {int(last) - int(first) + 1}L)",
        f"for (sx_fa_i in {int(first)}L:{int(last)}L) {{",
        "  sx_fa_s <- parallel::nextRNGStream(sx_fa_s); assign(\".Random.seed\", sx_fa_s, envir = globalenv())",
        f"  sx_fa_rows[[sx_fa_i - {int(first)}L + 1L]] <- sx_fa_one(sx_fa_i)",
        "}",
        "sx_result <- list(rows = sx_fa_rows)",
    ]
    return "\n".join(lines) + "\n"


def factor_run(d: FactorDesign, settings: MCSettings | None = None, **kw: Any) -> dict[str, Any]:
    """P05: P(recovery) at n with a Wilson / Clopper-Pearson interval, Heywood / failure counts and (continuous) the
    parallel-analysis retention accuracy."""
    s = settings or MCSettings()
    _sim_validate_settings(s)
    info = factor_validate(d)
    pk = ["psych"] + (["GPArotation"] if info["m"] > 1 and d.rotate == "oblimin" else [])
    job = Job(header={"schema": "sx-sim-factor/1", "design": d.to_dict(),
                      "script_sha256": hashlib.sha256(_FA_R.encode()).hexdigest()},
              packages=pk, script=lambda a, b: factor_script(d, s.seed, a, b), fields=FA_FIELDS,
              success=lambda r: int(r["status"] == "valid" and r["recovered"] == "1"))
    ex = execute(job, s, **kw)
    rows = ex.rows
    n = len(rows)
    valid = [r for r in rows if r["status"] == "valid"]
    k = sum(int(r["recovered"]) for r in valid)
    fails: dict[str, int] = {}
    for r in rows:
        if r["status"] != "valid":
            fails[r["status"]] = fails.get(r["status"], 0) + 1
    ret = [r for r in rows if r["retained"] not in ("NA", "")]
    ret_ok = sum(1 for r in ret if int(r["retained"]) == info["m"])
    flags = []
    if ex.status == "partial":
        flags.append(Flag("p06.partial_result", ex.stop_reason).as_dict())
    if n and (n - len(valid)) / n > 0.10:
        flags.append(Flag("p06.excess_failures", f"{n - len(valid)} of {n}").as_dict())
    return {"status": ex.status, "final": ex.status == "complete", "design": d.to_dict(), "settings": asdict(s),
            "attempts": n, "valid": len(valid), "recovered": k, "failures_by_reason": fails,
            "heywood": sum(int(r["heywood"]) for r in rows),
            "p_recovery_unconditional": k / n if n else None,
            "interval_unconditional": interval(k, n, s.conf) if n else None,
            "p_recovery_conditional": k / len(valid) if valid else None,
            "interval_conditional": interval(k, len(valid), s.conf) if valid else None,
            "retention_correct": ret_ok, "retention_attempts": len(ret),
            "interval_retention": interval(ret_ok, len(ret), s.conf) if ret else None,
            "criterion": f"Tucker congruence >= {d.congruence:g} for every factor after sign / permutation alignment",
            "rows": rows, "flags": flags, "info": dict(ex.info, header=ex.header, communalities=info["communalities"]),
            "messages": ex.messages}


def _sim_validate_settings(s: MCSettings) -> None:
    from .simulate import DGP, Analysis, SimSpec

    _sim_validate(SimSpec(DGP(), Analysis(random=({"group": ["cluster"]},))), s)
