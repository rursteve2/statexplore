"""Independent numpy / scipy oracles for the v1.6.0 reliability routes (workstream B, PF107 / PF108).

Written from the published formulas, never from the application's R code. No function here calls R.
  - alpha / standardized alpha / item-rest / split-half / KR-20 / KR-21 / Feldt: direct formulas (CF tier)
  - BCa / percentile intervals from replicate values and jackknife values (BOOTFIX tier)
  - one-factor ML (the factanal objective on the correlation matrix) by scipy L-BFGS-B multistart (OBJ / PAR tiers)
  - Schmid-Leiman from a first-order oblique solution; bifactor (biquartimin) criterion (ROT tier)
  - bivariate normal CDF by Plackett's identity with adaptive quadrature; polychoric pair ML; ULS one-factor;
    Green & Yang (2009) categorical omega (SF / PAR tiers)
"""
from __future__ import annotations

import math

import numpy as np
from scipy import integrate, optimize, stats


# ------------------------------------------------------------------------------------------- direct formulas

def alpha(X: np.ndarray) -> float:
    X = np.asarray(X, float)
    k = X.shape[1]
    S = np.cov(X, rowvar=False, ddof=1)
    return k / (k - 1) * (1 - np.trace(S) / S.sum())


def alpha_std(X: np.ndarray) -> float:
    R = np.corrcoef(np.asarray(X, float), rowvar=False)
    k = R.shape[0]
    rbar = R[np.triu_indices(k, 1)].mean()
    return k * rbar / (1 + (k - 1) * rbar)


def item_rest(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, float)
    tot = X.sum(1)
    return np.array([np.corrcoef(X[:, j], tot - X[:, j])[0, 1] for j in range(X.shape[1])])


def alpha_if_deleted(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, float)
    return np.array([alpha(np.delete(X, j, axis=1)) for j in range(X.shape[1])])


def split_half(X: np.ndarray, first: list[int]) -> dict[str, float]:
    """`first`: 0-based columns of half 1."""
    X = np.asarray(X, float)
    second = [j for j in range(X.shape[1]) if j not in first]
    h1, h2 = X[:, first].sum(1), X[:, second].sum(1)
    r = np.corrcoef(h1, h2)[0, 1]
    fr = 2 * (1 - (h1.var(ddof=1) + h2.var(ddof=1)) / (h1 + h2).var(ddof=1))
    return {"r": r, "spearman_brown": 2 * r / (1 + r), "flanagan_rulon": fr}


def kr20(X: np.ndarray) -> float:
    X = np.asarray(X, float)
    k = X.shape[1]
    return k / (k - 1) * (1 - X.var(0, ddof=1).sum() / X.sum(1).var(ddof=1))


def kr21(X: np.ndarray) -> float:
    X = np.asarray(X, float)
    k = X.shape[1]
    t = X.sum(1)
    M = t.mean()
    s2 = ((t - M) ** 2).mean()
    return k / (k - 1) * (1 - M * (k - M) / (k * s2))


def feldt(a: float, n: int, k: int, conf: float) -> tuple[float, float]:
    a2 = (1 - conf) / 2
    df1, df2 = n - 1, (n - 1) * (k - 1)
    return 1 - (1 - a) * stats.f.ppf(1 - a2, df1, df2), 1 - (1 - a) * stats.f.ppf(a2, df1, df2)


# ------------------------------------------------------------------------------------------- bootstrap

def quantile7(v: np.ndarray, p: float) -> float:
    v = np.sort(np.asarray(v, float))
    h = (len(v) - 1) * p
    lo = math.floor(h)
    hi = min(lo + 1, len(v) - 1)
    return float(v[lo] + (h - lo) * (v[hi] - v[lo]))


def bca(est: float, reps: np.ndarray, jack: np.ndarray, conf: float) -> tuple[float, float]:
    reps = np.asarray(reps, float)
    v = reps[np.isfinite(reps)]
    z0 = stats.norm.ppf(np.mean(v < est))
    d = np.mean(jack) - np.asarray(jack, float)
    den = 6 * (d ** 2).sum() ** 1.5
    acc = (d ** 3).sum() / den if den > 0 else 0.0
    a2 = (1 - conf) / 2
    z = stats.norm.ppf([a2, 1 - a2])
    adj = stats.norm.cdf(z0 + (z0 + z) / (1 - acc * (z0 + z)))
    return quantile7(v, adj[0]), quantile7(v, adj[1])


def percentile(reps: np.ndarray, conf: float) -> tuple[float, float]:
    v = np.asarray(reps, float)
    v = v[np.isfinite(v)]
    a2 = (1 - conf) / 2
    return quantile7(v, a2), quantile7(v, 1 - a2)


def index_sha256(idx: np.ndarray) -> str:
    import hashlib

    text = "".join(",".join(str(int(x)) for x in row) + "\n" for row in np.asarray(idx))
    return hashlib.sha256(text.encode("ascii")).hexdigest()


# ------------------------------------------------------------------------------------- one-factor ML (factanal)

def ml_objective(R: np.ndarray, lam: np.ndarray, psi: np.ndarray) -> float:
    """F = log|Sigma| + tr(R Sigma^-1) - log|R| - p (the factanal criterion on a correlation matrix)."""
    Sig = np.outer(lam, lam) + np.diag(psi)
    _, ld = np.linalg.slogdet(Sig)
    _, ldr = np.linalg.slogdet(R)
    return ld + np.trace(R @ np.linalg.inv(Sig)) - ldr - R.shape[0]


def _lam_given_psi(R: np.ndarray, psi: np.ndarray, m: int = 1) -> np.ndarray:
    s = 1 / np.sqrt(psi)
    e, V = np.linalg.eigh(R * np.outer(s, s))
    order = np.argsort(e)[::-1][:m]
    return (np.sqrt(psi)[:, None] * V[:, order] * np.sqrt(np.maximum(e[order] - 1, 0)))


def ml_fit(R: np.ndarray, m: int = 1, lower: float = 0.005, starts: int = 12, seed: int = 11) -> dict:
    """ML m-factor fit of a correlation matrix, concentrated over the uniquenesses (independent optimisation)."""
    p = R.shape[0]

    def f(psi):
        L = _lam_given_psi(R, psi, m)
        Sig = L @ L.T + np.diag(psi)
        _, ld = np.linalg.slogdet(Sig)
        return ld + np.trace(R @ np.linalg.inv(Sig)) - np.linalg.slogdet(R)[1] - p

    rng = np.random.default_rng(seed)
    s0 = np.clip(1 / np.diag(np.linalg.inv(R)), 0.01, 0.99)
    best = None
    for s in range(starts):
        x0 = s0 if s == 0 else np.clip(s0 * np.exp(rng.normal(0, 0.3, p)), 0.01, 0.99)
        r = optimize.minimize(f, x0, method="L-BFGS-B", bounds=[(lower, 1.0)] * p,
                              options={"ftol": 1e-15, "gtol": 1e-11, "maxiter": 5000})
        if best is None or r.fun < best.fun:
            best = r
    psi = best.x
    L = _lam_given_psi(R, psi, m)
    if m == 1 and L[:, 0].sum() < 0:
        L = -L
    return {"psi": psi, "lambda": L[:, 0] if m == 1 else L, "objective": float(best.fun),
            "at_bound": bool(np.any(psi < lower + 1e-4))}


def omega_from(lam: np.ndarray, psi: np.ndarray, S: np.ndarray, w: np.ndarray | None = None) -> tuple[float, float]:
    w = np.ones(len(lam)) if w is None else np.asarray(w, float)
    num = (w @ lam) ** 2
    return num / (w @ S @ w), num / (num + (w ** 2 * psi).sum())


# ------------------------------------------------------------------------------- hierarchical / bifactor

def schmid_leiman(P: np.ndarray, Phi: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """General loadings, group loadings and second-order loadings from an oblique pattern P and factor correlations
    Phi, with the second-order loadings an ML one-factor fit of Phi (exactly identified for 3 factors)."""
    gam = ml_fit(Phi, 1, starts=6)["lambda"]
    if gam.sum() < 0:
        gam = -gam
    g = P @ gam
    grp = P * np.sqrt(np.maximum(1 - gam ** 2, 0))
    return g, grp, gam


def bifactor_criterion(L: np.ndarray) -> float:
    """GPArotation biquartimin bifactor criterion: sum_i[(sum_{c>=2} l_ic^2)^2 - sum_{c>=2} l_ic^4]."""
    L2 = np.asarray(L, float)[:, 1:] ** 2
    return float((L2.sum(1) ** 2).sum() - (L2 ** 2).sum())


def hier_stats(g: np.ndarray, grp: np.ndarray, R: np.ndarray, u2: np.ndarray) -> dict:
    Vt = R.sum()
    assign = np.argmax(np.abs(grp), axis=1)
    ohs = []
    for f in range(grp.shape[1]):
        j = np.where(assign == f)[0]
        ohs.append(grp[j, f].sum() ** 2 / R[np.ix_(j, j)].sum() if len(j) else float("nan"))
    return {"omega_h": g.sum() ** 2 / Vt, "omega_t": 1 - u2.sum() / Vt,
            "ecv": (g ** 2).sum() / ((g ** 2).sum() + (grp ** 2).sum()), "omega_hs": np.array(ohs)}


# --------------------------------------------------------------------------------------- bivariate normal

def phi2(a: float, b: float, r: float) -> float:
    """P(Z1 <= a, Z2 <= b) for a standard bivariate normal with correlation r (Plackett: d/dr Phi2 = phi2)."""
    if a == -math.inf or b == -math.inf:
        return 0.0
    if a == math.inf:
        return float(stats.norm.cdf(b))
    if b == math.inf:
        return float(stats.norm.cdf(a))
    if r >= 1:
        return float(stats.norm.cdf(min(a, b)))
    base = stats.norm.cdf(a) * stats.norm.cdf(b)
    if r == 0:
        return float(base)

    def dens(t):
        q = 1 - t * t
        return math.exp(-(a * a - 2 * t * a * b + b * b) / (2 * q)) / (2 * math.pi * math.sqrt(q))
    val, _ = integrate.quad(dens, 0.0, r, epsabs=1e-15, epsrel=1e-13, limit=200)
    return float(base + val)


def thresholds(x: np.ndarray, ncat: int) -> np.ndarray:
    """qnorm of the cumulative proportions of categories 1..ncat (codes 1..ncat)."""
    counts = np.array([(x == c).sum() for c in range(1, ncat + 1)], float)
    return stats.norm.ppf(np.cumsum(counts)[:-1] / counts.sum())


def polychoric_pair(x: np.ndarray, y: np.ndarray, cx: int, cy: int) -> float:
    """Two-step polychoric r: thresholds from the margins, then ML over r of the bivariate cell likelihood."""
    ta = np.concatenate([[-np.inf], thresholds(x, cx), [np.inf]])
    tb = np.concatenate([[-np.inf], thresholds(y, cy), [np.inf]])
    n = np.zeros((cx, cy))
    for i, j in zip(x.astype(int), y.astype(int)):
        n[i - 1, j - 1] += 1

    def nll(r):
        F = np.array([[phi2(a, b, r) for b in tb] for a in ta])
        P = F[1:, 1:] - F[:-1, 1:] - F[1:, :-1] + F[:-1, :-1]
        return -(n * np.log(np.maximum(P, 1e-300))).sum()
    res = optimize.minimize_scalar(nll, bounds=(-0.999999, 0.999999), method="bounded",
                                   options={"xatol": 1e-11, "maxiter": 500})
    return float(res.x)


def uls_one_factor(R: np.ndarray) -> np.ndarray:
    """One-factor ULS / MINRES loadings: minimise the squared off-diagonal residuals."""
    k = R.shape[0]
    iu = np.triu_indices(k, 1)

    def res(lam):
        return (R - np.outer(lam, lam))[iu]
    e, V = np.linalg.eigh(R)
    x0 = V[:, -1] * math.sqrt(e[-1])
    sol = optimize.least_squares(res, x0, xtol=1e-15, ftol=1e-15, gtol=1e-15, max_nfev=20000)
    lam = sol.x
    return -lam if lam.sum() < 0 else lam


def gy_cov(ta, tb, da, db, r) -> float:
    s = 0.0
    for c1, a in enumerate(ta):
        for c2, b in enumerate(tb):
            s += da[c1] * db[c2] * (phi2(a, b, r) - stats.norm.cdf(a) * stats.norm.cdf(b))
    return s


def green_yang(tau: list[np.ndarray], incr: list[np.ndarray], lam: np.ndarray, rho: np.ndarray) -> tuple[float, float, float]:
    k = len(tau)
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            num += gy_cov(tau[i], tau[j], incr[i], incr[j], lam[i] * lam[j])
            den += gy_cov(tau[i], tau[j], incr[i], incr[j], 1.0 if i == j else rho[i, j])
    return num / den, num, den


# --------------------------------------------------------------------------------------------- data helpers

def exact_sample(Sigma: np.ndarray, n: int, seed: int) -> np.ndarray:
    """n rows whose sample covariance (n - 1) is exactly Sigma (whitened draws; used for population checks)."""
    rng = np.random.default_rng(seed)
    Z = rng.normal(size=(n, Sigma.shape[0]))
    Z -= Z.mean(0)
    C = np.cov(Z, rowvar=False, ddof=1)
    W = np.linalg.cholesky(np.linalg.inv(C))   # Z W has identity sample covariance
    Z = Z @ W
    return Z @ np.linalg.cholesky(Sigma).T
