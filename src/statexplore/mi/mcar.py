"""Little's (1988) test of missing completely at random for continuous multivariate data (v1.5.0, M03).

Convention (predeclared, tests/fixtures/v150/mi_predeclared_defaults.json, schema sx-mi-defaults/1):

* mu and Sigma are the maximum-likelihood (divide-by-n) EM estimates under a multivariate normal model, computed from
  every usable row (rows with at least one observed selected variable); rows with every selected variable missing
  carry no information, are excluded and counted.
* d2 = sum_j n_j (ybar_j - mu_j)' Sigma_jj^-1 (ybar_j - mu_j) over the missingness patterns j (observed variables of
  the pattern), df = sum_j p_j - p, p = upper chi-square tail, log p from the log survival function (never 0 by
  underflow).
* EM convergence: max over mu and Sigma of |change| / max(1, |value|) < 1e-12 within 100,000 iterations.
* Numerics (v1.5.1, SX150-AUD-001 / -002): the EM and d2 are computed on the variables standardized by their observed
  mean and standard deviation (as norm::prelim.norm does), and mu / Sigma are transformed back. Convergence and the
  singularity check are therefore judged on that scale, so the statistic, df and p are invariant to a change of origin
  or units of any variable (raw second moments of shifted data no longer cancel catastrophically). A variable with
  constant observed values, and any covariance that cannot be solved, is refused (mi.mcar.singular_covariance).

This matches naniar::mcar_test / norm::em.norm (the native reference, V15-PF02) up to the EM convergence criterion.
Eligibility (stable capability ids, statexplore.mi.capabilities): continuous variables only (a Gaussian model is never
applied to nominal / ordinal / binary codes), >= 2 variables, no structural or invalid cells, each variable >= 3
observed values, >= p + 2 usable rows, at least two patterns (complete data: not applicable), df > 0, nonsingular
covariance (smallest / largest eigenvalue >= 1e-10), EM converged.

A significant result is evidence against MCAR for these variables under the model; a nonsignificant result does NOT
prove MCAR (low power, other departures), and no result distinguishes MAR from MNAR.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable

import numpy as np

from ..core.variables import Measure, Storage
from ..core.numfmt import fmt_num
from . import defaults as D
from .capabilities import MIRefusal
from .missingness import CellState, FrozenView

MCAR_SCHEMA = "sx-mi-mcar/1"
CONVENTION = ("ML (divide-by-n) EM estimates of mu and Sigma under multivariate normality; d2 summed over missingness "
              "patterns with >= 1 observed variable; df = sum of observed variables over patterns - p; upper "
              "chi-square tail; rows with every selected variable missing excluded and counted.")
CAVEAT = ("Little's test assesses one consequence of MCAR under a multivariate normal model. A small p is evidence "
          "against MCAR for these variables; a nonsignificant result does NOT prove MCAR (the test can have low power), "
          "and no test can distinguish MAR from MNAR.")


@dataclass
class EMEstimate:
    mu: np.ndarray
    sigma: np.ndarray
    iterations: int
    converged: bool
    max_change: float
    center: np.ndarray | None = None      # standardization of the EM (observed mean / SD per variable)
    scale: np.ndarray | None = None
    mu_std: np.ndarray | None = None      # mu / Sigma on the standardized scale (where the EM ran)
    sigma_std: np.ndarray | None = None


@dataclass
class MCARResult:
    """Typed result of Little's test. status: "ok" or "refused" (then capability_id / reason, no numbers)."""

    status: str
    variables: list[str]
    view_hash: str
    capability_id: str = ""
    reason: str = ""
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    log_p: float | None = None
    n_rows: int = 0
    n_used: int = 0
    n_all_missing_excluded: int = 0
    n_patterns: int = 0
    patterns: list[dict[str, Any]] = field(default_factory=list)
    mu: list[float] | None = None
    sigma: list[list[float]] | None = None
    em_iterations: int | None = None
    em_converged: bool | None = None
    em_tol: float = D.EM_TOL
    convention: str = CONVENTION
    caveat: str = CAVEAT

    @property
    def log10_p(self) -> float | None:
        return None if self.log_p is None else self.log_p / math.log(10)

    def to_dict(self) -> dict[str, Any]:
        return {"schema": MCAR_SCHEMA, "status": self.status, "variables": self.variables, "view_hash": self.view_hash,
                "capability_id": self.capability_id, "reason": self.reason, "statistic": self.statistic,
                "df": self.df, "p_value": self.p_value, "log_p": self.log_p, "log10_p": self.log10_p,
                "n_rows": self.n_rows, "n_used": self.n_used, "n_all_missing_excluded": self.n_all_missing_excluded,
                "n_patterns": self.n_patterns, "patterns": self.patterns, "mu": self.mu, "sigma": self.sigma,
                "em": {"iterations": self.em_iterations, "converged": self.em_converged, "tol": self.em_tol},
                "convention": self.convention, "caveat": self.caveat}


def _patterns(M: np.ndarray) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """(key, row indices, observed-variable mask) per pattern with >= 1 observed variable, sorted by key."""
    keys = ["".join("1" if m else "0" for m in r) for r in M]
    out = []
    for k in sorted(set(keys)):
        obs = np.array([c == "0" for c in k])
        if not obs.any():
            continue
        rows = np.array([i for i, kk in enumerate(keys) if kk == k], dtype=int)
        out.append((k, rows, obs))
    return out


def _pow2(A: np.ndarray) -> np.ndarray:
    """Per column a power of two 2^(e - 1) with max |A| = f 2^e, f in [0.5, 1) (1 for an all-zero / nonfinite column):
    dividing by it is exact and brings the column into [-2, 2)."""
    m = np.nanmax(np.abs(A), axis=0)
    ok = np.isfinite(m) & (m > 0)
    return np.ldexp(1.0, np.frexp(np.where(ok, m, 1.0))[1] - 1)


def _standardize(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(Z, center, scale): each column centred at its observed mean and divided by its observed (divide-by-n) SD.
    A column with constant observed values (SD 0) or a nonfinite moment is refused: its covariance is singular.
    G5-N3: the mean and the SD are computed on the column divided by a power of two of its magnitude, so the sum and
    the squares neither overflow nor underflow for data beyond about 1e+-154; scaling by a power of two is exact, so
    the result is bit-identical to the plain formulas wherever those do not over- / underflow."""
    s1 = _pow2(X)
    center = s1 * np.nanmean(X / s1, axis=0)
    dev = X - center
    s2 = _pow2(dev)
    dz = dev / s2
    scale = s2 * np.sqrt(np.nanmean(dz * dz, axis=0))
    bad = ~(np.isfinite(center) & np.isfinite(scale) & (scale > 0))
    if bad.any():
        raise MIRefusal("mi.mcar.singular_covariance",
                        "constant (or nonfinite) observed values in variable position(s) "
                        + ", ".join(str(int(j) + 1) for j in np.flatnonzero(bad)))
    return dev / scale, center, scale


def em_mvn(X: np.ndarray, tol: float = D.EM_TOL, max_iter: int = D.EM_MAX_ITER) -> EMEstimate:
    """ML estimates of mu / Sigma of a multivariate normal from incomplete rows (each row has >= 1 observed value).
    The EM runs on the standardized variables (origin / unit invariant convergence and conditioning) and mu / Sigma
    are transformed back; a covariance that cannot be solved is refused (mi.mcar.singular_covariance)."""
    X = np.asarray(X, dtype=float)
    Z, center, scale = _standardize(X)
    try:
        est = _em_core(Z, tol, max_iter)
    except np.linalg.LinAlgError as e:
        raise MIRefusal("mi.mcar.singular_covariance", f"linear algebra failure in the EM ({e})") from None
    est.center, est.scale, est.mu_std, est.sigma_std = center, scale, est.mu, est.sigma
    with np.errstate(over="ignore", under="ignore"):    # beyond the double range: withheld by the caller (G5-N3)
        est.mu = center + scale * est.mu_std
        est.sigma = est.sigma_std * np.outer(scale, scale)
    return est


def _em_core(X: np.ndarray, tol: float, max_iter: int) -> EMEstimate:
    n, p = X.shape
    M = np.isnan(X)
    pats = _patterns(M)
    mu = np.nanmean(X, axis=0)
    sigma = np.diag(np.nanvar(X, axis=0))
    change = math.inf
    for it in range(1, max_iter + 1):
        T1 = np.zeros(p)
        T2 = np.zeros((p, p))
        for _k, rows, obs in pats:
            Xo = X[np.ix_(rows, obs)]
            mis = ~obs
            if not mis.any():
                T1 += Xo.sum(axis=0)
                T2 += Xo.T @ Xo
                continue
            Soo = sigma[np.ix_(obs, obs)]
            Smo = sigma[np.ix_(mis, obs)]
            B = np.linalg.solve(Soo, Smo.T).T             # Smo Soo^-1
            Xhat = np.empty((len(rows), p))
            Xhat[:, obs] = Xo
            Xhat[:, mis] = mu[mis] + (Xo - mu[obs]) @ B.T
            C = np.zeros((p, p))
            C[np.ix_(mis, mis)] = sigma[np.ix_(mis, mis)] - B @ Smo.T
            T1 += Xhat.sum(axis=0)
            T2 += Xhat.T @ Xhat + len(rows) * C
        new_mu = T1 / n
        new_sigma = T2 / n - np.outer(new_mu, new_mu)
        new_sigma = (new_sigma + new_sigma.T) / 2
        change = max(float(np.max(np.abs(new_mu - mu) / np.maximum(1.0, np.abs(mu)))),
                     float(np.max(np.abs(new_sigma - sigma) / np.maximum(1.0, np.abs(sigma)))))
        mu, sigma = new_mu, new_sigma
        if not (np.all(np.isfinite(mu)) and np.all(np.isfinite(sigma))):
            raise MIRefusal("mi.mcar.singular_covariance", f"nonfinite EM estimate at iteration {it}")
        ev = np.linalg.eigvalsh(sigma)
        if not ev[-1] > 0 or ev[0] / ev[-1] < D.SINGULAR_REL_EIGEN:
            raise MIRefusal("mi.mcar.singular_covariance",
                            f"smallest / largest eigenvalue {fmt_num(ev[0] / ev[-1] if ev[-1] > 0 else 0.0)} at EM iteration {it}")
        if change < tol:
            return EMEstimate(mu, sigma, it, True, change)
    return EMEstimate(mu, sigma, max_iter, False, change)


def little_statistic(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> dict[str, Any]:
    """d2 and the pattern bookkeeping for GIVEN mu / Sigma (rows with every variable missing excluded). With the
    population parameters this is the fixed-parameter statistic (chi-square with sum_j p_j df under MCAR)."""
    X = np.asarray(X, dtype=float)
    M = np.isnan(X)
    pats = _patterns(M)
    d2 = 0.0
    sum_pj = 0
    rec = []
    for k, rows, obs in pats:
        ybar = X[np.ix_(rows, obs)].mean(axis=0)
        dv = ybar - np.asarray(mu)[obs]
        S = np.asarray(sigma)[np.ix_(obs, obs)]
        d2 += len(rows) * float(dv @ np.linalg.solve(S, dv))
        sum_pj += int(obs.sum())
        rec.append({"pattern": k, "rows": int(len(rows)), "observed_variables": int(obs.sum())})
    return {"statistic": d2, "sum_pj": sum_pj, "patterns": rec, "n_used": int((~M.all(axis=1)).sum()),
            "n_all_missing": int(M.all(axis=1).sum())}


def little_mcar(view: FrozenView, variables: Iterable[str] | None = None) -> MCARResult:
    """Little's MCAR test on `variables` of the frozen view (default: every non-key variable of the view; a
    categorical one is refused, never silently left out).
    Ineligible inputs return a refused result with a stable capability id (never a number)."""
    names = list(variables) if variables is not None else [v.name for v in view.variables if not v.is_key]
    res = MCARResult("refused", names, view.view_hash, n_rows=view.n_rows)
    try:
        _run(view, names, res)
    except MIRefusal as e:
        res.status, res.capability_id, res.reason = "refused", e.capability_id, e.reason
        res.statistic = res.df = res.p_value = res.log_p = None
        res.mu = res.sigma = None
    return res


def _run(view: FrozenView, names: list[str], res: MCARResult) -> None:
    from scipy import stats

    for n in names:
        v = view.var(n)
        if v.measure != Measure.CONTINUOUS.value or v.storage != Storage.NUMERIC.value:
            raise MIRefusal("mi.mcar.categorical_variable", f"{n} is {v.measure}")
    if len(names) < D.MCAR_MIN_VARIABLES:
        raise MIRefusal("mi.mcar.too_few_variables")
    S = np.column_stack([view.state(n) for n in names])
    if (S == CellState.INVALID).any():
        raise MIRefusal("mi.mcar.invalid_cells")
    if (S == CellState.STRUCTURAL).any():
        raise MIRefusal("mi.mcar.structural_cells")
    X = np.column_stack([view.values[n].to_numpy(dtype=float) for n in names])
    X[S != CellState.OBSERVED] = np.nan
    obs_per = (~np.isnan(X)).sum(axis=0)
    if (obs_per == 0).any():
        raise MIRefusal("mi.mcar.all_missing_variable", ", ".join(n for n, k in zip(names, obs_per) if k == 0))
    if not np.isnan(X).any():
        raise MIRefusal("mi.mcar.complete_data")
    usable = ~np.isnan(X).all(axis=1)
    p = len(names)
    if (obs_per < D.MCAR_MIN_OBS_PER_VARIABLE).any() or int(usable.sum()) < p + 2:
        raise MIRefusal("mi.mcar.too_few_observations", f"usable rows {int(usable.sum())}, observed per variable "
                        f"{dict(zip(names, map(int, obs_per)))}")
    Xu = X[usable]
    const = [n for j, n in enumerate(names) if np.nanmax(Xu[:, j]) == np.nanmin(Xu[:, j])]
    if const:                # zero observed variance: Sigma is singular, never solved (SX150-AUD-002)
        raise MIRefusal("mi.mcar.singular_covariance", "constant observed values: " + ", ".join(const))
    pats = _patterns(np.isnan(Xu))
    df = sum(int(o.sum()) for _k, _r, o in pats) - p
    if len(pats) < 2:
        raise MIRefusal("mi.mcar.complete_data")
    if df <= 0:
        raise MIRefusal("mi.mcar.too_few_patterns", f"df = {df}")
    em = em_mvn(Xu)
    if not em.converged:
        raise MIRefusal("mi.mcar.nonconvergence", f"{em.iterations} iterations, last change {fmt_num(em.max_change)}")
    try:      # d2 on the standardized scale (identical in exact arithmetic; no cancellation of a large origin)
        stat = little_statistic((Xu - em.center) / em.scale, em.mu_std, em.sigma_std)
    except np.linalg.LinAlgError as e:
        raise MIRefusal("mi.mcar.singular_covariance", f"linear algebra failure in d2 ({e})") from None
    d2 = stat["statistic"]
    if not math.isfinite(d2):
        raise MIRefusal("mi.mcar.singular_covariance", "nonfinite statistic")
    res.status = "ok"
    res.statistic = d2
    res.df = int(df)
    res.p_value = float(stats.chi2.sf(d2, df))
    res.log_p = float(stats.chi2.logsf(d2, df))
    res.n_used = int(usable.sum())
    res.n_all_missing_excluded = int((~usable).sum())
    res.n_patterns = len(stat["patterns"])
    res.patterns = stat["patterns"]
    # mu / Sigma in the original units: withheld (None) when an entry is beyond the double range (G5-N3: data around
    # 1e+-200 have variances near 1e+-400, which overflow or underflow); the statistic (standardized scale) is exact
    res.mu = em.mu.tolist() if np.all(np.isfinite(em.mu)) else None
    res.sigma = em.sigma.tolist() if (np.all(np.isfinite(em.sigma))
                                      and np.all(np.diag(em.sigma) >= np.finfo(float).tiny)) else None
    res.em_iterations = em.iterations
    res.em_converged = True
