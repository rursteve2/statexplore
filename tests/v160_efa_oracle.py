"""Independent numpy / scipy oracle for workstream D (PCA / EFA, F01-F08; fixtures PF111 / PF112).

Written from the published formulas (docs/v1.6.0/WS_EFA_NOTES.md section 1, CONTRACTS.md section 4), NOT from the
psych / GPArotation sources and never from application output. Nothing here imports statexplore.

Conventions (pinned in the notes):
- sample covariance / SD with the n - 1 denominator; eigenvectors reflected so their largest-|element| is positive
  (first on ties); eigenvalues in decreasing order.
- rotation criteria are the Bernaards-Jennrich (GPArotation) definitions, evaluated on Kaiser-normalized loadings
  (rows divided by their norm) when `normalize` is true.
- rotated solutions are post-processed: each factor reflected so its largest-|pattern loading| is positive, factors
  ordered by decreasing column sum of squared pattern loadings, Phi reflected / permuted accordingly.
"""
from __future__ import annotations

import itertools
import math
from pathlib import Path

import numpy as np
from scipy import integrate, optimize, stats

# ----------------------------------------------------------------------------------------------------------- data

def read_csv(path) -> tuple[list[str], np.ndarray]:
    """Header + numeric matrix (empty field / NA -> nan)."""
    lines = Path(path).read_bytes().decode("utf-8").splitlines()
    names = [s.strip().strip('"') for s in lines[0].split(",")]
    rows = []
    for ln in lines[1:]:
        if not ln.strip():
            continue
        rows.append([float(v) if v not in ("", "NA") else np.nan for v in ln.split(",")])
    return names, np.array(rows, dtype=float)


def listwise(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(mask of complete rows, complete-row matrix)."""
    m = ~np.isnan(X).any(axis=1)
    return m, X[m]


def cov(X: np.ndarray) -> np.ndarray:
    Xc = X - X.mean(axis=0)
    return Xc.T @ Xc / (X.shape[0] - 1)


def cor(X: np.ndarray) -> np.ndarray:
    S = cov(X)
    d = np.sqrt(np.diag(S))
    R = S / np.outer(d, d)
    np.fill_diagonal(R, 1.0)
    return R


def pairwise_cor(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pearson on pairwise complete observations; (R, per-pair n)."""
    p = X.shape[1]
    R = np.eye(p)
    N = np.zeros((p, p), dtype=int)
    for i in range(p):
        for j in range(p):
            ok = ~np.isnan(X[:, i]) & ~np.isnan(X[:, j])
            N[i, j] = int(ok.sum())
            if i < j:
                a, b = X[ok, i], X[ok, j]
                a, b = a - a.mean(), b - b.mean()
                R[i, j] = R[j, i] = float(a @ b / math.sqrt((a @ a) * (b @ b)))
    return R, N


# --------------------------------------------------------------------------------------------------------- eigen

def sign_fix(V: np.ndarray) -> np.ndarray:
    V = np.array(V, dtype=float, copy=True)
    if V.ndim == 1:
        V = V[:, None]
    for k in range(V.shape[1]):
        i = int(np.argmax(np.abs(V[:, k])))       # first index on ties
        if V[i, k] < 0:
            V[:, k] = -V[:, k]
    return V


def eig_desc(M: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    w, V = np.linalg.eigh((M + M.T) / 2)
    o = np.argsort(-w, kind="stable")
    return w[o], sign_fix(V[:, o])


def rank_info(M: np.ndarray, rel: float = 1e-10) -> dict:
    w, _ = eig_desc(M)
    zero = w <= rel * w[0]
    return {"eigenvalues": w.tolist(), "rank": int((~zero).sum()), "zero": zero.tolist(),
            "pd": bool(w[-1] > rel * w[0]), "min_eigen": float(w[-1])}


# ----------------------------------------------------------------------------------------------------------- PCA

def pca(X: np.ndarray, basis: str = "cor") -> dict:
    """Listwise X (complete). Correlation basis: Z standardized (n - 1 SD); covariance basis: Z centred."""
    n = X.shape[0]
    mu = X.mean(axis=0)
    sd = X.std(axis=0, ddof=1)
    M = cor(X) if basis == "cor" else cov(X)
    lam, V = eig_desc(M)
    load = V * np.sqrt(np.clip(lam, 0, None))
    if basis == "cov":
        load = load / sd[:, None]
    Z = (X - mu) / sd if basis == "cor" else X - mu
    scores = Z @ V
    with np.errstate(divide="ignore", invalid="ignore"):
        scores_std = scores / np.sqrt(lam)
    return {"n": n, "means": mu, "sds": sd, "M": M, "eig": lam, "V": V, "load_corr": load,
            "pct": 100 * lam / lam.sum(), "cum_pct": 100 * np.cumsum(lam) / lam.sum(), "Z": Z,
            "scores": scores, "scores_std": scores_std}


def biplot(Z: np.ndarray, V_ref: np.ndarray, k: int = 2) -> dict:
    """Gabriel biplot from the SVD Z = U D V' with V's columns sign-aligned to V_ref (the eigen sign rule).
    alpha = 1 (row principal / form): G = U D, H = V.  alpha = 0 (column principal / covariance): G = sqrt(n-1) U,
    H = V D / sqrt(n - 1)."""
    n = Z.shape[0]
    U, d, Vt = np.linalg.svd(Z, full_matrices=False)
    V = Vt.T
    for j in range(V.shape[1]):
        if V[:, j] @ V_ref[:, j] < 0:
            V[:, j], U[:, j] = -V[:, j], -U[:, j]
    U, d, V = U[:, :k], d[:k], V[:, :k]
    return {"alpha1_rows": U * d, "alpha1_cols": V, "alpha0_rows": math.sqrt(n - 1) * U,
            "alpha0_cols": V * d / math.sqrt(n - 1)}


# ------------------------------------------------------------------------------------------------ KMO / Bartlett

def kmo(R: np.ndarray) -> dict:
    Q = np.linalg.inv(R)
    d = np.sqrt(np.diag(Q))
    P = -Q / np.outer(d, d)
    np.fill_diagonal(P, 0.0)
    R0 = R.copy()
    np.fill_diagonal(R0, 0.0)
    r2, p2 = R0 ** 2, P ** 2
    return {"kmo": float(r2.sum() / (r2.sum() + p2.sum())),
            "msa": (r2.sum(axis=0) / (r2.sum(axis=0) + p2.sum(axis=0))).tolist(), "partial": P}


def chi2_logsf(x: float, df: float) -> float:
    """log P(chi2_df > x), accurate also far below the double range: scipy when representable, otherwise the
    Legendre continued fraction of the regularized upper incomplete gamma Q(a, z) (a = df/2, z = x/2), evaluated in
    log space with the modified Lentz method."""
    v = float(stats.chi2.logsf(x, df))
    if math.isfinite(v) and v > -700:
        return v
    a, z = df / 2.0, x / 2.0
    tiny = 1e-300
    b = z + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 100000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-16:
            break
    return -z + a * math.log(z) - math.lgamma(a) + math.log(h)


def bartlett(R: np.ndarray, n: int) -> dict:
    p = R.shape[0]
    sign, logdet = np.linalg.slogdet(R)
    chi2 = -(n - 1 - (2 * p + 5) / 6) * logdet
    df = p * (p - 1) // 2
    return {"chi2": float(chi2), "df": df, "log_p": chi2_logsf(chi2, df),
            "p": float(stats.chi2.sf(chi2, df)), "logdet": float(logdet)}


def smc(R: np.ndarray) -> np.ndarray:
    return 1 - 1 / np.diag(np.linalg.inv(R))


def reduced_eigen(R: np.ndarray) -> np.ndarray:
    Rr = R.copy()
    np.fill_diagonal(Rr, smc(R))
    return np.sort(np.linalg.eigvalsh((Rr + Rr.T) / 2))[::-1]


# ---------------------------------------------------------------------------------------------------------- MAP

def map_values(R: np.ndarray, power: int = 2, tiny: float = 1e-12) -> list[float | None]:
    """Velicer MAP (power 2) / O'Connor fourth-power variant, m = 0..p - 1 (None where diag(C) <= tiny)."""
    p = R.shape[0]
    lam, V = eig_desc(R)
    A = V * np.sqrt(np.clip(lam, 0, None))
    off = ~np.eye(p, dtype=bool)
    out = []
    for m in range(p):
        C = R - A[:, :m] @ A[:, :m].T
        dg = np.diag(C)
        if np.any(dg <= tiny):
            out.append(None)
            continue
        Rs = C / np.sqrt(np.outer(dg, dg))
        out.append(float(np.sum(np.abs(Rs[off]) ** power) / (p * (p - 1))))
    return out


def argmin_first(v: list[float | None]) -> int:
    best, arg = math.inf, -1
    for i, x in enumerate(v):
        if x is not None and x < best:
            best, arg = x, i
    return arg


# ---------------------------------------------------------------------------------------------- extraction: ML

def ml_concentrated(psi: np.ndarray, R: np.ndarray, m: int) -> tuple[float, np.ndarray]:
    """Concentrated ML discrepancy F(psi) and the corresponding loadings."""
    s = 1 / np.sqrt(psi)
    Ss = R * np.outer(s, s)
    e, V = np.linalg.eigh(Ss)
    o = np.argsort(-e)
    e, V = e[o], V[:, o]
    rest = e[m:]
    F = float(np.sum(rest - np.log(rest) - 1))
    L = np.sqrt(psi)[:, None] * V[:, :m] * np.sqrt(np.clip(e[:m] - 1, 0, None))
    return F, L


def ml_objective(L: np.ndarray, psi: np.ndarray, R: np.ndarray, Phi: np.ndarray | None = None) -> float:
    """F = log|Sigma| - log|R| + tr(Sigma^-1 R) - p with Sigma = L Phi L' + diag(psi)."""
    p = R.shape[0]
    Phi = np.eye(L.shape[1]) if Phi is None else Phi
    Sig = L @ Phi @ L.T + np.diag(psi)
    return float(np.linalg.slogdet(Sig)[1] - np.linalg.slogdet(R)[1] + np.trace(np.linalg.solve(Sig, R)) - p)


def _ml_grad(psi, R, m):
    _, L = ml_concentrated(psi, R, m)
    Sig = L @ L.T + np.diag(psi)
    Si = np.linalg.inv(Sig)
    return np.diag(Si @ (Sig - R) @ Si)


def fit_ml(R: np.ndarray, m: int, lower: float = 0.005, upper: float = 1.0, starts: int = 6, seed: int = 1) -> dict:
    p = R.shape[0]
    rng = np.random.default_rng(seed)
    s0 = [np.clip(1 - smc(R), lower, upper), np.full(p, 0.5)]
    s0 += [rng.uniform(0.1, 0.9, p) for _ in range(starts - 2)]
    best = None
    for x0 in s0:
        r = optimize.minimize(lambda x: ml_concentrated(x, R, m)[0], x0, jac=lambda x: _ml_grad(x, R, m),
                              method="L-BFGS-B", bounds=[(lower, upper)] * p,
                              options={"ftol": 1e-16, "gtol": 1e-12, "maxiter": 20000, "maxcor": 30})
        if best is None or r.fun < best.fun:
            best = r
    psi = best.x
    F, L = ml_concentrated(psi, R, m)
    h2 = (L ** 2).sum(axis=1)
    at = psi <= lower + 1e-6
    return {"F": F, "psi": psi, "h2": h2, "L": L, "LLt": L @ L.T, "at_bound": at.tolist(),
            "F_direct": ml_objective(L, psi, R)}


def ml_fit_stats(F: float, n: int, p: int, m: int, R: np.ndarray, conf: float = 0.90) -> dict:
    df = ((p - m) ** 2 - (p + m)) / 2
    chi2 = (n - 1 - (2 * p + 5) / 6 - 2 * m / 3) * F
    rmsea = math.sqrt(max((chi2 - df) / (df * (n - 1)), 0.0))
    lo_q, hi_q = (1 + conf) / 2, (1 - conf) / 2          # 0.95, 0.05

    def ncp_for(q):
        if stats.chi2.cdf(chi2, df) < q:
            return 0.0
        f = lambda lam: stats.ncx2.cdf(chi2, df, lam) - q if lam > 0 else stats.chi2.cdf(chi2, df) - q
        hi = max(10.0, chi2)
        while f(hi) > 0:
            hi *= 2
        return optimize.brentq(f, 0.0, hi, xtol=1e-14, rtol=1e-15, maxiter=500)

    lam_l, lam_u = ncp_for(lo_q), ncp_for(hi_q)
    F0 = -np.linalg.slogdet(R)[1]
    chi0 = (n - 1 - (2 * p + 5) / 6) * F0
    df0 = p * (p - 1) / 2
    tli = (chi0 / df0 - chi2 / df) / (chi0 / df0 - 1)
    return {"chi2": float(chi2), "df": df, "log_p": chi2_logsf(chi2, df),
            "p": float(stats.chi2.sf(chi2, df)), "rmsea": rmsea,
            "rmsea_lo": math.sqrt(lam_l / (df * (n - 1))), "rmsea_hi": math.sqrt(lam_u / (df * (n - 1))),
            "tli": float(tli), "bic": float(chi2 - df * math.log(n)), "chi2_null": float(chi0), "df_null": df0}


# ------------------------------------------------------------------------------------------ extraction: MINRES

def minres_loadings(psi: np.ndarray, R: np.ndarray, m: int) -> np.ndarray:
    Rs = R.copy()
    np.fill_diagonal(Rs, 1 - psi)
    e, V = np.linalg.eigh(Rs)
    o = np.argsort(-e)
    return V[:, o[:m]] * np.sqrt(np.clip(e[o[:m]], 0, None))


def minres_objective(psi: np.ndarray, R: np.ndarray, m: int) -> float:
    L = minres_loadings(psi, R, m)
    E = R - L @ L.T
    return float(np.sum(E[np.tril_indices_from(E, -1)] ** 2))


def fit_minres(R: np.ndarray, m: int, lower: float = 0.005, upper: float = 1.0) -> dict:
    p = R.shape[0]
    f = lambda x: minres_objective(x, R, m)

    def g(x, h=1e-7):
        out = np.empty(p)
        for i in range(p):
            a, b = x.copy(), x.copy()
            a[i] += h
            b[i] -= h
            out[i] = (f(a) - f(b)) / (2 * h)
        return out

    best = None
    for x0 in (np.clip(1 - smc(R), lower, upper), np.full(p, 0.5), np.full(p, 0.3)):
        r = optimize.minimize(f, x0, jac=g, method="L-BFGS-B", bounds=[(lower, upper)] * p,
                              options={"ftol": 1e-18, "gtol": 1e-13, "maxiter": 20000})
        if best is None or r.fun < best.fun:
            best = r
    psi = best.x
    L = minres_loadings(psi, R, m)
    return {"F": float(best.fun), "psi": psi, "h2": (L ** 2).sum(axis=1), "L": L, "LLt": L @ L.T,
            "at_bound": (psi <= lower + 1e-6).tolist()}


# --------------------------------------------------------------------------------------------- extraction: PAF

def fit_paf(R: np.ndarray, m: int, tol: float = 1e-6, max_iter: int = 1000) -> dict:
    """Iterated principal axis: diag <- SMC; repeat: eigen of reduced R, h2_new = row sums of squared loadings;
    stop when |sum h2_new - sum h2_old| <= tol (max_iter iterations)."""
    h2 = smc(R)
    comm = h2.sum()
    it, conv = 0, False
    while it < max_iter:
        Rs = R.copy()
        np.fill_diagonal(Rs, h2)
        e, V = np.linalg.eigh(Rs)
        o = np.argsort(-e)
        L = V[:, o[:m]] * np.sqrt(e[o[:m]])
        new = (L ** 2).sum(axis=1)
        it += 1
        err = abs(comm - new.sum())
        h2, comm = new, new.sum()
        if err <= tol:
            conv = True
            break
    E = R - L @ L.T
    return {"h2": h2, "psi": 1 - h2, "L": L, "LLt": L @ L.T, "iterations": it, "converged": conv,
            "rss": float(np.sum(E[np.tril_indices_from(E, -1)] ** 2))}


# ---------------------------------------------------------------------------------------- rotation criteria

def crit_varimax(L):
    Q = L ** 2 - (L ** 2).mean(axis=0)
    return -np.sum(Q ** 2) / 4, -L * Q


def crit_quartimax(L):
    return -np.sum(L ** 4) / 4, -L ** 3


def crit_oblimin(L, gam=0.0):
    p = L.shape[0]
    X = (L ** 2).sum(axis=1, keepdims=True) - L ** 2
    if gam:
        X = X - (gam / p) * X.sum(axis=0)
    return np.sum(L ** 2 * X) / 4, L * X


def crit_cf(L, kappa):
    L2 = L ** 2
    rowN = L2.sum(axis=1, keepdims=True) - L2
    colN = L2.sum(axis=0, keepdims=True) - L2
    f = (1 - kappa) * np.sum(L2 * rowN) / 4 + kappa * np.sum(L2 * colN) / 4
    return f, (1 - kappa) * L * rowN + kappa * L * colN


def crit_geomin(L, delta=0.01):
    k = L.shape[1]
    L2 = L ** 2 + delta
    pro = np.exp(np.log(L2).mean(axis=1))
    return float(pro.sum()), (2 / k) * (L / L2) * pro[:, None]


CRITERIA = {"varimax": crit_varimax, "quartimax": crit_quartimax, "oblimin": crit_oblimin,
            "equamax": None, "geominQ": crit_geomin, "geominT": crit_geomin}
OBLIQUE = {"oblimin": True, "geominQ": True, "varimax": False, "quartimax": False, "equamax": False,
           "geominT": False}


def criterion(name: str, L: np.ndarray, p: int | None = None):
    if name == "equamax":
        p_, m = L.shape
        return crit_cf(L, m / (2 * p_))
    return CRITERIA[name](L)


def kaiser_weights(A: np.ndarray) -> np.ndarray:
    return np.sqrt((A ** 2).sum(axis=1))


def criterion_value(name: str, L_rot: np.ndarray, normalize: bool = True) -> float:
    """Criterion at rotated loadings; Kaiser normalization divides each row by its communality root (row norm of the
    rotated pattern for orthogonal rotations = that of the unrotated loadings). For oblique solutions pass the
    normalized pattern explicitly via criterion(name, L)."""
    Ln = L_rot / kaiser_weights(L_rot)[:, None] if normalize else L_rot
    return float(criterion(name, Ln)[0])


def gpa_orth(A, crit, T0, eps=1e-9, maxit=5000):
    T = T0.copy()
    al = 1.0
    L = A @ T
    f, Gq = crit(L)
    G = A.T @ Gq
    conv = False
    for it in range(maxit):
        M = T.T @ G
        S = (M + M.T) / 2
        Gp = G - T @ S
        s = np.linalg.norm(Gp)
        if s < eps:
            conv = True
            break
        al *= 2
        for _ in range(60):
            X = T - al * Gp
            U, _, Vt = np.linalg.svd(X)
            Tt = U @ Vt
            Lt = A @ Tt
            ft, Gqt = crit(Lt)
            if ft < f - 0.5 * s * s * al:
                break
            al /= 2
        else:                       # no decrease representable in double precision: stationary point reached
            conv = s < 1e-6
            break
        T, L, f, Gq = Tt, Lt, ft, Gqt
        G = A.T @ Gq
    return {"T": T, "L": L, "f": float(f), "converged": conv, "Phi": np.eye(A.shape[1])}


def gpa_oblq(A, crit, T0, eps=1e-9, maxit=5000):
    T = T0.copy()
    al = 1.0
    Ti = np.linalg.inv(T)
    L = A @ Ti.T
    f, Gq = crit(L)
    G = -(L.T @ Gq @ Ti).T
    conv = False
    for it in range(maxit):
        Gp = G - T * np.sum(T * G, axis=0)
        s = np.linalg.norm(Gp)
        if s < eps:
            conv = True
            break
        al *= 2
        for _ in range(60):
            X = T - al * Gp
            Tt = X / np.sqrt(np.sum(X ** 2, axis=0))
            Tti = np.linalg.inv(Tt)
            Lt = A @ Tti.T
            ft, Gqt = crit(Lt)
            if ft < f - 0.5 * s * s * al:
                break
            al /= 2
        else:                       # no decrease representable in double precision: stationary point reached
            conv = s < 1e-6
            break
        T, L, f, Gq = Tt, Lt, ft, Gqt
        Ti = np.linalg.inv(T)
        G = -(L.T @ Gq @ Ti).T
    return {"T": T, "L": L, "f": float(f), "converged": conv, "Phi": T.T @ T}


def random_orth(m, rng):
    Q, Rq = np.linalg.qr(rng.standard_normal((m, m)))
    return Q * np.sign(np.diag(Rq))


def rotate(A: np.ndarray, name: str, starts: int = 50, seed: int = 1, normalize: bool = True) -> dict:
    """Multistart GPA (identity + `starts` random orthogonal starts); minimum criterion. Post-processed.
    Convergence: Frobenius norm of the projected gradient < 1e-9, or < 1e-6 when no further decrease of the
    criterion is representable (Armijo step search exhausted)."""
    m = A.shape[1]
    w = kaiser_weights(A) if normalize else np.ones(A.shape[0])
    An = A / w[:, None]
    crit = (lambda L: criterion(name, L))
    eng = gpa_oblq if OBLIQUE[name] else gpa_orth
    rng = np.random.default_rng(seed)
    best, fs = None, []
    for s in range(starts + 1):
        T0 = np.eye(m) if s == 0 else random_orth(m, rng)
        r = eng(An, crit, T0)
        fs.append(r["f"])
        if r["converged"] and (best is None or r["f"] < best["f"] - 1e-12):
            best = r
    P = best["L"] * w[:, None]
    P, Phi = postprocess(P, best["Phi"])
    return {"pattern": P, "Phi": Phi, "f": best["f"], "all_f": fs, "structure": P @ Phi}


def postprocess(P: np.ndarray, Phi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    P = P.copy()
    sg = np.ones(P.shape[1])
    for k in range(P.shape[1]):
        i = int(np.argmax(np.abs(P[:, k])))
        if P[i, k] < 0:
            sg[k] = -1
    P = P * sg
    Phi = Phi * np.outer(sg, sg)
    o = np.argsort(-(P ** 2).sum(axis=0), kind="stable")
    return P[:, o], Phi[np.ix_(o, o)]


def kaiser_varimax(x: np.ndarray, normalize: bool = True, eps: float = 1e-5) -> tuple[np.ndarray, np.ndarray]:
    """Kaiser's varimax by the SVD iteration (the algorithm stats::varimax documents): returns (loadings, rotmat)."""
    p, nc = x.shape
    if nc < 2:
        return x, np.eye(nc)
    sc = np.sqrt((x ** 2).sum(axis=1)) if normalize else np.ones(p)
    xn = x / sc[:, None]
    T = np.eye(nc)
    d = 0.0
    for _ in range(1000):
        z = xn @ T
        B = xn.T @ (z ** 3 - z @ np.diag((z ** 2).sum(axis=0)) / p)
        U, sv, Vt = np.linalg.svd(B)
        T = U @ Vt
        dpast, d = d, sv.sum()
        if d < dpast * (1 + eps):
            break
    return (xn @ T) * sc[:, None], T


def promax(A: np.ndarray, power: int = 4) -> dict:
    """Hendrickson-White promax from Kaiser varimax (normalize, eps 1e-5) as stats::promax(m = 4) defines it:
    target Q = V |V|^(m-1); least-squares U; columns rescaled by sqrt(diag((U'U)^-1)); Phi = (U_full' U_full)^-1."""
    V, T = kaiser_varimax(A)
    Q = V * np.abs(V) ** (power - 1)
    U = np.linalg.lstsq(V, Q, rcond=None)[0]
    d = np.diag(np.linalg.inv(U.T @ U))
    U = U @ np.diag(np.sqrt(d))
    Uf = T @ U
    P = A @ Uf
    Phi = np.linalg.inv(Uf.T @ Uf)
    P, Phi = postprocess(P, Phi)
    return {"pattern": P, "Phi": Phi, "structure": P @ Phi}


# --------------------------------------------------------------------------------------------------- alignment

def congruence(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    return (A.T @ B) / np.sqrt(np.outer((A ** 2).sum(axis=0), (B ** 2).sum(axis=0)))


def align(L: np.ndarray, ref: np.ndarray, Phi: np.ndarray | None = None):
    """Best permutation (maximum sum of |congruence|, exhaustive) and signs of L's columns to match ref.
    Returns (aligned L, aligned Phi, matched congruences, permutation)."""
    C = congruence(L, ref)
    m = ref.shape[1]
    best, bp = -1.0, None
    for perm in itertools.permutations(range(L.shape[1]), m):
        s = sum(abs(C[perm[k], k]) for k in range(m))
        if s > best + 1e-15:
            best, bp = s, perm
    sg = np.array([1.0 if C[bp[k], k] >= 0 else -1.0 for k in range(m)])
    La = L[:, list(bp)] * sg
    Pa = None if Phi is None else Phi[np.ix_(bp, bp)] * np.outer(sg, sg)
    return La, Pa, np.array([abs(C[bp[k], k]) for k in range(m)]), list(bp)


def procrustes(L: np.ndarray, ref: np.ndarray) -> np.ndarray:
    U, _, Vt = np.linalg.svd(L.T @ ref)
    return L @ (U @ Vt)


# ------------------------------------------------------------------------------------------------ factor scores

def _msqrt(M, inv=False):
    w, V = np.linalg.eigh((M + M.T) / 2)
    d = w ** (-0.5 if inv else 0.5)
    return (V * d) @ V.T


def score_weights(R: np.ndarray, P: np.ndarray, Phi: np.ndarray) -> dict:
    S = P @ Phi
    h2 = np.diag(P @ Phi @ P.T)
    Pi = np.diag(1 / (1 - h2))
    W_reg = np.linalg.solve(R, S)
    W_bart = Pi @ P @ np.linalg.inv(P.T @ Pi @ P)
    L = P @ _msqrt(Phi)
    Rm = _msqrt(R, inv=True)
    C = Rm @ L @ _msqrt(L.T @ np.linalg.inv(R) @ L, inv=True)
    W_tb = Rm @ C @ _msqrt(Phi)
    return {"regression": W_reg, "bartlett": W_bart, "tenberge": W_tb}


# ---------------------------------------------------------------------------------------- polychoric two-step

def thresholds(x: np.ndarray, cats: list | None = None) -> np.ndarray:
    cats = sorted(set(x.tolist())) if cats is None else cats
    cnt = np.array([(x == c).sum() for c in cats], dtype=float)
    cum = np.cumsum(cnt)[:-1] / cnt.sum()
    return stats.norm.ppf(cum)


def bvn_cdf(h: float, k: float, r: float) -> float:
    """P(X <= h, Y <= k) for the standard bivariate normal with correlation r (Plackett's identity, adaptive quad)."""
    if h == -np.inf or k == -np.inf:
        return 0.0
    if h == np.inf:
        return float(stats.norm.cdf(k))
    if k == np.inf:
        return float(stats.norm.cdf(h))
    f = lambda t: math.exp(-(h * h - 2 * t * h * k + k * k) / (2 * (1 - t * t))) / math.sqrt(1 - t * t)
    val, _ = integrate.quad(f, 0.0, r, epsabs=1e-15, epsrel=1e-13, limit=200)
    return float(stats.norm.cdf(h) * stats.norm.cdf(k) + val / (2 * math.pi))


def table2(x, y, cx, cy):
    return np.array([[np.sum((x == a) & (y == b)) for b in cy] for a in cx], dtype=float)


def polychoric_pair(x: np.ndarray, y: np.ndarray, tx: np.ndarray, ty: np.ndarray) -> float:
    cx, cy = sorted(set(x.tolist())), sorted(set(y.tolist()))
    N = table2(x, y, cx, cy)
    ax = np.concatenate([[-np.inf], tx, [np.inf]])
    ay = np.concatenate([[-np.inf], ty, [np.inf]])

    def nll(r):
        F = np.array([[bvn_cdf(a, b, r) for b in ay] for a in ax])
        P = F[1:, 1:] - F[:-1, 1:] - F[1:, :-1] + F[:-1, :-1]
        P = np.clip(P, 1e-300, None)
        return -float(np.sum(N * np.log(P)))

    r = optimize.minimize_scalar(nll, bounds=(-0.9999, 0.9999), method="bounded",
                                 options={"xatol": 1e-12, "maxiter": 500})
    return float(r.x)


def polychoric(X: np.ndarray) -> dict:
    p = X.shape[1]
    tau = [thresholds(X[:, j]) for j in range(p)]
    Rm = np.eye(p)
    for i in range(p):
        for j in range(i + 1, p):
            Rm[i, j] = Rm[j, i] = polychoric_pair(X[:, i], X[:, j], tau[i], tau[j])
    return {"rho": Rm, "tau": tau}


def empty_cells(X: np.ndarray) -> list[tuple[int, int, float, float]]:
    """(item i, item j, category of i, category of j) of every empty bivariate cell (0-based items)."""
    p = X.shape[1]
    out = []
    for i in range(p):
        for j in range(i + 1, p):
            ci, cj = sorted(set(X[:, i].tolist())), sorted(set(X[:, j].tolist()))
            N = table2(X[:, i], X[:, j], ci, cj)
            for a in range(len(ci)):
                for b in range(len(cj)):
                    if N[a, b] == 0:
                        out.append((i, j, ci[a], cj[b]))
    return out


def polyserial_ml(x: np.ndarray, y: np.ndarray) -> float:
    """Two-step ML polyserial (Olsson, Drasgow & Dorans 1982): x standardized (n - 1 SD), thresholds of y from its
    marginal, rho maximizing sum log[Phi((t_k - r z)/sqrt(1-r^2)) - Phi((t_{k-1} - r z)/sqrt(1-r^2))]."""
    z = (x - x.mean()) / x.std(ddof=1)
    cats = sorted(set(y.tolist()))
    t = np.concatenate([[-np.inf], thresholds(y), [np.inf]])
    k = np.array([cats.index(v) for v in y])

    def nll(r):
        s = math.sqrt(1 - r * r)
        pr = stats.norm.cdf((t[k + 1] - r * z) / s) - stats.norm.cdf((t[k] - r * z) / s)
        return -float(np.sum(np.log(np.clip(pr, 1e-300, None))))

    return float(optimize.minimize_scalar(nll, bounds=(-0.9999, 0.9999), method="bounded",
                                          options={"xatol": 1e-12}).x)


def polyserial_adhoc(x: np.ndarray, y: np.ndarray) -> float:
    """Olsson et al. (1982) ad hoc estimator: r_xy * sd(y) / sum phi(t_k), y scored by its category rank 1..K and sd(y)
    the ML (denominator n) standard deviation as in the published formula."""
    cats = sorted(set(y.tolist()))
    yr = np.array([cats.index(v) + 1 for v in y], dtype=float)
    rxy = np.corrcoef(x, yr)[0, 1]
    return float(rxy * yr.std(ddof=0) / np.sum(stats.norm.pdf(thresholds(y))))


# ------------------------------------------------------------------------------------------- parallel analysis

def quantile7(a: np.ndarray, q: float, axis=0) -> np.ndarray:
    return np.quantile(a, q, axis=axis, method="linear")       # = R type 7


def pa_from_nulls(obs: np.ndarray, nulls: np.ndarray, q: float = 0.95, use_mean: bool = False) -> dict:
    ref = nulls.mean(axis=0) if use_mean else quantile7(nulls, q, axis=0)
    k = 0
    while k < len(obs) and obs[k] > ref[k]:
        k += 1
    return {"reference": ref, "suggested": k}
