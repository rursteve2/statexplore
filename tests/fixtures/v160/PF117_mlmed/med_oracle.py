"""Independent numpy / scipy oracle for PF117 (multilevel mediation); does NOT import statexplore.

ClusterLMM: y = X b + Z_j u_j + e, u_j ~ N(0, G) (unstructured q x q), e_i ~ N(0, s2[k(i)]) with residual groups k
(varIdent by outcome for the stacked model). REML deviance computed cluster by cluster:
  -2 l_R = sum_j log|V_j| + log|X'V^-1 X| + r'V^-1 r + (n - p) log(2 pi),   b = (X'V^-1 X)^-1 X'V^-1 y.
Parameters for optimisation: log-Cholesky of G and log residual SDs. The nlme "natural" parametrisation (log SDs,
correlations as log((1 + r) / (1 - r)) in column-major lower-triangle order, log variance ratio, log sigma) is used for
the approximate covariance of the variance parameters: inverse of the numerical Hessian of -l_R (central differences).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def decomp(v, g):
    """Within = v - cluster mean; between = cluster mean - mean of the cluster means (each cluster once)."""
    s = pd.Series(np.asarray(v, float)).groupby(np.asarray(g))
    cm = s.transform("mean").to_numpy()
    return np.asarray(v, float) - cm, cm - s.mean().to_numpy().mean()


class ClusterLMM:
    def __init__(self, y, X, Z, cluster, rgroup=None):
        self.y, self.X, self.Z = np.asarray(y, float), np.asarray(X, float), np.asarray(Z, float)
        if self.Z.ndim == 1:
            self.Z = self.Z[:, None]
        self.n, self.p = self.X.shape
        self.q = self.Z.shape[1]
        self.rg = np.zeros(self.n, int) if rgroup is None else np.asarray(rgroup, int)
        self.K = int(self.rg.max()) + 1
        lab = np.asarray(cluster).astype(str)
        self.groups = [np.flatnonzero(lab == u) for u in pd.unique(lab)]

    # ---- parameter maps ----
    def unpack(self, th):
        q = self.q
        L = np.zeros((q, q))
        L[np.tril_indices(q)] = th[:q * (q + 1) // 2]
        L[np.diag_indices(q)] = np.exp(np.diag(L))
        s2 = np.exp(2 * np.asarray(th[q * (q + 1) // 2:], float))
        return L @ L.T, s2

    def pack(self, G, s2):
        L = np.linalg.cholesky(G)
        L[np.diag_indices(self.q)] = np.log(np.diag(L))
        return np.concatenate([L[np.tril_indices(self.q)], 0.5 * np.log(s2)])

    def gls(self, G, s2):
        ld, XtX, Xty, yty = 0.0, np.zeros((self.p, self.p)), np.zeros(self.p), 0.0
        for idx in self.groups:
            Zj, Xj, yj = self.Z[idx], self.X[idx], self.y[idx]
            V = Zj @ G @ Zj.T + np.diag(s2[self.rg[idx]])
            C = np.linalg.cholesky(V)
            ld += 2 * np.log(np.diag(C)).sum()
            Xs, ys = np.linalg.solve(C, Xj), np.linalg.solve(C, yj)
            XtX += Xs.T @ Xs
            Xty += Xs.T @ ys
            yty += ys @ ys
        b = np.linalg.solve(XtX, Xty)
        rss = yty - Xty @ b
        return ld, XtX, b, rss

    def dev(self, G, s2, reml=True):
        try:
            ld, XtX, b, rss = self.gls(G, s2)
        except np.linalg.LinAlgError:
            return 1e300
        d = ld + rss
        if reml:
            return d + np.linalg.slogdet(XtX)[1] + (self.n - self.p) * np.log(2 * np.pi)
        return d + self.n * np.log(2 * np.pi)

    def dev_th(self, th, reml=True):
        G, s2 = self.unpack(th)
        return self.dev(G, s2, reml)

    def fit(self, reml=True, starts=None):
        q = self.q
        if starts is None:
            s0 = []
            for sd_scale in (0.3, 1.0):
                G0 = np.eye(q) * (sd_scale * np.var(self.y)) * 0.3
                s20 = np.full(self.K, np.var(self.y) * 0.7)
                s0.append(self.pack(G0, s20))
            starts = s0
        best = None
        for s in starts:
            r = minimize(self.dev_th, s, args=(reml,), method="BFGS", options=dict(gtol=1e-9, maxiter=20000))
            r2 = minimize(self.dev_th, r.x, args=(reml,), method="Nelder-Mead",
                          options=dict(xatol=1e-10, fatol=1e-13, maxiter=40000, maxfev=80000))
            r3 = minimize(self.dev_th, r2.x, args=(reml,), method="BFGS", options=dict(gtol=1e-10, maxiter=20000))
            x = min((r.x, r2.x, r3.x), key=lambda t: self.dev_th(t, reml))
            f = self.dev_th(x, reml)
            if best is None or f < best[0]:
                best = (f, x)
        G, s2 = self.unpack(best[1])
        ld, XtX, b, rss = self.gls(G, s2)
        return dict(deviance=best[0], logLik=-best[0] / 2, beta=b, vcov=np.linalg.inv(XtX), G=G, s2=s2, theta=best[1])

    # ---- nlme natural parametrisation (for the approximate covariance of variance parameters) ----
    def natural(self, G, s2):
        sd = np.sqrt(np.diag(G))
        R = G / np.outer(sd, sd)
        cors = [R[i, j] for j in range(self.q) for i in range(j + 1, self.q)]
        out = list(np.log(sd)) + [np.log((1 + r) / (1 - r)) for r in cors]
        sig = np.sqrt(s2)
        out += [np.log(sig[k] / sig[0]) for k in range(1, self.K)] + [np.log(sig[0])]
        return np.array(out)

    def from_natural(self, nat):
        q = self.q
        sd = np.exp(nat[:q])
        R = np.eye(q)
        k = q
        for j in range(q):
            for i in range(j + 1, q):
                R[i, j] = R[j, i] = np.tanh(nat[k] / 2)
                k += 1
        ratios = np.concatenate([[1.0], np.exp(nat[k:k + self.K - 1])])
        sig0 = np.exp(nat[k + self.K - 1])
        return np.outer(sd, sd) * R, (sig0 * ratios) ** 2

    def natural_cov(self, G, s2, h=1e-4, reml=True):
        nat = self.natural(G, s2)
        k = len(nat)
        f = lambda v: self.dev(*self.from_natural(v), reml=reml) / 2.0   # noqa: E731   -l (constants irrelevant)
        H = np.zeros((k, k))
        f0 = f(nat)
        for i in range(k):
            for j in range(i, k):
                ei, ej = np.eye(k)[i] * h, np.eye(k)[j] * h
                if i == j:
                    H[i, i] = (f(nat + ei) - 2 * f0 + f(nat - ei)) / h ** 2
                else:
                    H[i, j] = H[j, i] = (f(nat + ei + ej) - f(nat + ei - ej) - f(nat - ei + ej) + f(nat - ei - ej)) / (4 * h * h)
        return nat, np.linalg.inv(H)


def sab_of_natural(nat, q=4, i=2, j=3):
    """Cov of random effects i and j (0-based) from natural parameters."""
    sd = np.exp(nat[:q])
    k = q
    for jj in range(q):
        for ii in range(jj + 1, q):
            if (ii, jj) == (j, i):
                return sd[i] * sd[j] * np.tanh(nat[k] / 2)
            k += 1
    raise ValueError


def grad(f, x, h=1e-6):
    x = np.asarray(x, float)
    return np.array([(f(x + np.eye(len(x))[i] * h) - f(x - np.eye(len(x))[i] * h)) / (2 * h) for i in range(len(x))])


def ols(y, X, w=None):
    """OLS / WLS with classical SE (df n - p)."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    XtW = X.T * w
    b = np.linalg.solve(XtW @ X, XtW @ y)
    r = y - X @ b
    df = len(y) - X.shape[1]
    s2 = float((w * r * r).sum() / df)
    V = s2 * np.linalg.inv(XtW @ X)
    return dict(beta=b, vcov=V, df=df, sigma=np.sqrt(s2))


def stacked(d: pd.DataFrame, mcols: dict, ycols: dict, random_slopes: tuple = ()):
    """Stacked data (M rows then Y rows): fixed columns M_<name> / Y_<name> (dicts name -> array), dv intercepts, random
    (0 + I_M + I_Y [+ I_M:xw + I_Y:mw] | cluster), residual group by dv."""
    n = len(d)
    z = np.concatenate([d.m.to_numpy(float), d.y.to_numpy(float)])
    sm = np.r_[np.ones(n), np.zeros(n)]
    sy = 1 - sm
    names = ["M_1"] + [f"M_{k}" for k in mcols] + ["Y_1"] + [f"Y_{k}" for k in ycols]
    cols = [sm] + [sm * np.r_[v, v] for v in mcols.values()] + [sy] + [sy * np.r_[v, v] for v in ycols.values()]
    X = np.column_stack(cols)
    Zc = [sm, sy] + [sm * np.r_[mcols[a], mcols[a]] if s == "M" else sy * np.r_[ycols[a], ycols[a]]
                     for s, a in random_slopes]
    return z, X, np.column_stack(Zc), np.r_[d.cluster.to_numpy(), d.cluster.to_numpy()], np.r_[np.zeros(n, int),
                                                                                               np.ones(n, int)], names


# ---------------------------------------------------------------------------------------------------------------------
# Addendum (append-only, 2026-12-15): restricted random part of the stacked model (see README addendum)
class BlockedClusterLMM(ClusterLMM):
    """Stacked model with G = blockdiag(unstructured over the LAST `k_sym` random effects, diagonal over the first
    q - k_sym). With stacked(..., random_slopes=(("M","xw"),("Y","mw"))) the random effects are ordered
    (I_M, I_Y, I_M:xw, I_Y:mw): intercepts diagonal, paths (a_j, b_j) unstructured. k_sym = 0: all diagonal."""

    def __init__(self, *a, k_sym: int = 2, **kw):
        super().__init__(*a, **kw)
        self.k_sym = k_sym
        self.k_diag = self.q - k_sym

    def unpack(self, th):
        kd, ks = self.k_diag, self.k_sym
        G = np.zeros((self.q, self.q))
        G[np.arange(kd), np.arange(kd)] = np.exp(2 * np.asarray(th[:kd], float))
        nsym = ks * (ks + 1) // 2
        if ks:
            L = np.zeros((ks, ks))
            L[np.tril_indices(ks)] = th[kd:kd + nsym]
            L[np.diag_indices(ks)] = np.exp(np.diag(L))
            G[kd:, kd:] = L @ L.T
        s2 = np.exp(2 * np.asarray(th[kd + nsym:], float))
        return G, s2

    def pack(self, G, s2):
        kd, ks = self.k_diag, self.k_sym
        out = list(0.5 * np.log(np.diag(G)[:kd]))
        if ks:
            L = np.linalg.cholesky(G[kd:, kd:])
            L[np.diag_indices(ks)] = np.log(np.diag(L))
            out += list(L[np.tril_indices(ks)])
        return np.concatenate([out, 0.5 * np.log(s2)])

    def natural(self, G, s2):
        """nlme order for pdBlocked(list(pdSymm(paths), pdDiag(intercepts))): log SDs of the paths, z(cor), log SDs
        of the intercepts, log variance ratio, log sigma."""
        kd = self.k_diag
        sdp = np.sqrt(np.diag(G)[kd:])
        r = G[kd, kd + 1] / (sdp[0] * sdp[1])
        sig = np.sqrt(s2)
        return np.array(list(np.log(sdp)) + [np.log((1 + r) / (1 - r))] + list(0.5 * np.log(np.diag(G)[:kd]))
                        + [np.log(sig[k] / sig[0]) for k in range(1, self.K)] + [np.log(sig[0])])

    def from_natural(self, nat):
        kd = self.k_diag
        G = np.zeros((self.q, self.q))
        sa, sb, r = np.exp(nat[0]), np.exp(nat[1]), np.tanh(nat[2] / 2)
        G[kd:, kd:] = [[sa * sa, r * sa * sb], [r * sa * sb, sb * sb]]
        G[np.arange(kd), np.arange(kd)] = np.exp(2 * nat[3:3 + kd])
        k = 3 + kd
        ratios = np.concatenate([[1.0], np.exp(nat[k:k + self.K - 1])])
        return G, (np.exp(nat[k + self.K - 1]) * ratios) ** 2


def sab_blocked(nat):
    return np.exp(nat[0]) * np.exp(nat[1]) * np.tanh(nat[2] / 2)
