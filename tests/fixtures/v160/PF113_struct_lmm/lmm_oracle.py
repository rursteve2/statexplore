"""Independent Gaussian LMM oracle (numpy / scipy; does NOT import statexplore).

Model: y = X b + sum_b Z_b u_b + e, u_b ~ N(0, G_b) iid over levels, e ~ N(0, s2 I).
Relative covariance factors: G_b = s2 T_b T_b' (T_b lower triangular; diagonal for independent blocks).
Profiled (RE)ML deviance with V_t = I + Z L L' Z' (Woodbury identity, q x q algebra):
  ML:   -2 l = log|V_t| + n (1 + log(2 pi s2_hat)),           s2_hat = r' V_t^-1 r / n
  REML: -2 l = log|V_t| + log|X' V_t^-1 X| + (n - p)(1 + log(2 pi s2_hat)),  s2_hat = r' V_t^-1 r / (n - p)
Satterthwaite df for a contrast c: f(phi) = c' (X' V(phi)^-1 X)^-1 c, phi = (variance / covariance parameters,
residual variance); A = 2 H^-1 with H the numerical Hessian of the unprofiled deviance in phi; df = 2 f^2 / (g' A g)
(invariant to the parametrization of phi at the optimum).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize


@dataclass
class Block:
    labels: np.ndarray       # group label per row (any hashable -> strings)
    E: np.ndarray            # n x k effect columns (1 for an intercept, slope values)
    correlated: bool = True

    def __post_init__(self) -> None:
        self.levels, self.idx = np.unique(np.asarray(self.labels).astype(str), return_inverse=True)
        self.k = self.E.shape[1]

    @property
    def Z(self) -> np.ndarray:
        n, k, L = self.E.shape[0], self.k, len(self.levels)
        Z = np.zeros((n, L * k))
        for e in range(k):
            Z[np.arange(n), self.idx * k + e] = self.E[:, e]
        return Z

    def n_theta(self) -> int:
        return self.k * (self.k + 1) // 2 if self.correlated else self.k

    def T(self, th: np.ndarray) -> np.ndarray:
        T = np.zeros((self.k, self.k))
        if self.correlated:
            T[np.tril_indices(self.k)] = th
        else:
            T[np.diag_indices(self.k)] = th
        return T

    def theta_of_G(self, G: np.ndarray, s2: float) -> np.ndarray:
        C = np.linalg.cholesky(G / s2 + 1e-300 * np.eye(self.k)) if np.all(np.linalg.eigvalsh(G) > 0) else _psd_chol(G / s2)
        return C[np.tril_indices(self.k)] if self.correlated else np.diag(C)


def _psd_chol(A: np.ndarray) -> np.ndarray:
    k = A.shape[0]
    L = np.zeros_like(A)
    for i in range(k):
        for j in range(i + 1):
            s = A[i, j] - L[i, :j] @ L[j, :j]
            if i == j:
                L[i, i] = np.sqrt(max(s, 0.0))
            else:
                L[i, j] = s / L[j, j] if L[j, j] > 0 else 0.0
    return L


class LMM:
    def __init__(self, y, X, blocks: list[Block]):
        self.y, self.X, self.blocks = np.asarray(y, float), np.asarray(X, float), blocks
        self.Zs = [b.Z for b in blocks]
        self.n, self.p = self.X.shape
        self.nt = [b.n_theta() for b in blocks]

    def split(self, th):
        out, i = [], 0
        for b, k in zip(self.blocks, self.nt):
            out.append(np.asarray(th[i:i + k], float))
            i += k
        return out

    def Lam(self, th) -> np.ndarray:
        """Block-diagonal relative factor (q x q), kron(I_levels, T_b) per block."""
        mats = [np.kron(np.eye(len(b.levels)), b.T(t)) for b, t in zip(self.blocks, self.split(th))]
        q = sum(m.shape[0] for m in mats)
        L = np.zeros((q, q))
        i = 0
        for m in mats:
            k = m.shape[0]
            L[i:i + k, i:i + k] = m
            i += k
        return L

    def _cross(self):
        if not hasattr(self, "_Z"):
            self._Z = np.hstack(self.Zs)
            Z, X, y = self._Z, self.X, self.y
            self._ZZ, self._ZX, self._Zy = Z.T @ Z, Z.T @ X, Z.T @ y
            self._XX, self._Xy, self._yy = X.T @ X, X.T @ y, float(y @ y)
        return self

    def profile(self, th, reml: bool):
        """Woodbury form: V_t = I + Z L L' Z', A = I + L' Z'Z L, log|V_t| = log|A|,
        V_t^-1 = I - Z L A^-1 L' Z'."""
        self._cross()
        L = self.Lam(th)
        A = np.eye(L.shape[0]) + L.T @ self._ZZ @ L
        C = np.linalg.cholesky(A)
        CX = np.linalg.solve(C, L.T @ self._ZX)
        Cy = np.linalg.solve(C, L.T @ self._Zy)
        XtX = self._XX - CX.T @ CX
        Xty = self._Xy - CX.T @ Cy
        yty = self._yy - float(Cy @ Cy)
        b = np.linalg.solve(XtX, Xty)
        rss = yty - float(Xty @ b)
        ld = 2 * np.log(np.diag(C)).sum()
        if reml:
            s2 = rss / (self.n - self.p)
            dev = ld + np.linalg.slogdet(XtX)[1] + (self.n - self.p) * (1 + np.log(2 * np.pi * s2))
        else:
            s2 = rss / self.n
            dev = ld + self.n * (1 + np.log(2 * np.pi * s2))
        return dev, b, s2, XtX

    def deviance(self, th, reml: bool) -> float:
        return self.profile(th, reml)[0]

    def theta_of(self, Gs, s2) -> np.ndarray:
        return np.concatenate([b.theta_of_G(np.asarray(G, float), s2) for b, G in zip(self.blocks, Gs)])

    def fit(self, reml: bool, starts=None):
        lb = []
        for b in self.blocks:
            if b.correlated:
                lb += [0.0 if i == j else None for i in range(b.k) for j in range(i + 1)]
            else:
                lb += [0.0] * b.k
        bounds = [(l, None) for l in lb]
        nth = sum(self.nt)
        starts = starts or [np.array([1.0 if l == 0.0 else 0.0 for l in lb]), np.full(nth, 0.5) * [1 if l == 0.0 else 0
                                                                                                    for l in lb]]
        best = None
        for s0 in starts:
            r = minimize(self.deviance, s0, args=(reml,), method="L-BFGS-B", bounds=bounds,
                         options=dict(ftol=1e-15, gtol=1e-10, maxiter=5000))
            r2 = minimize(self.deviance, r.x, args=(reml,), method="Nelder-Mead",
                          options=dict(xatol=1e-9, fatol=1e-12, maxiter=4000))
            x = r2.x if r2.fun < r.fun else r.x
            x = np.array([max(v, 0.0) if lo == 0.0 else v for v, lo in zip(x, lb)])
            f = self.deviance(x, reml)
            if best is None or f < best[0]:
                best = (f, x)
        dev, b, s2, XtX = self.profile(best[1], reml)
        Gs = []
        for blk, t in zip(self.blocks, self.split(best[1])):
            T = blk.T(t)
            Gs.append(s2 * T @ T.T)
        vcov = s2 * np.linalg.inv(XtX)
        return dict(theta=best[1], deviance=dev, logLik=-dev / 2, beta=b, sigma2=s2, G=Gs, vcov=vcov)

    # ---- unprofiled deviance in variance parameters (for Satterthwaite) ----
    def V_full(self, phi) -> np.ndarray:
        V = np.eye(self.n) * phi[-1]
        i = 0
        for b, Z in zip(self.blocks, self.Zs):
            k = b.k
            G = np.zeros((k, k))
            if b.correlated:
                for a in range(k):
                    for c in range(a + 1):
                        G[a, c] = G[c, a] = phi[i]
                        i += 1
            else:
                for a in range(k):
                    G[a, a] = phi[i]
                    i += 1
            V += Z @ np.kron(np.eye(len(b.levels)), G) @ Z.T
        return V

    def phi_of(self, Gs, s2) -> np.ndarray:
        out = []
        for b, G in zip(self.blocks, Gs):
            G = np.asarray(G, float)
            if b.correlated:
                out += [G[a, c] for a in range(b.k) for c in range(a + 1)]
            else:
                out += [G[a, a] for a in range(b.k)]
        return np.array(out + [s2])

    def dev_full(self, phi, reml: bool) -> float:
        V = self.V_full(phi)
        C = np.linalg.cholesky(V)
        Xs, ys = np.linalg.solve(C, self.X), np.linalg.solve(C, self.y)
        XtX = Xs.T @ Xs
        b = np.linalg.solve(XtX, Xs.T @ ys)
        r = ys - Xs @ b
        d = 2 * np.log(np.diag(C)).sum() + float(r @ r)
        if reml:
            return d + np.linalg.slogdet(XtX)[1] + (self.n - self.p) * np.log(2 * np.pi)
        return d + self.n * np.log(2 * np.pi)

    def contrast_var(self, phi, c) -> float:
        V = self.V_full(phi)
        Xs = np.linalg.solve(np.linalg.cholesky(V), self.X)
        return float(c @ np.linalg.solve(Xs.T @ Xs, c))

    def satterthwaite(self, phi, c, reml: bool, h: float = 1e-4) -> float:
        phi = np.asarray(phi, float)
        k = len(phi)
        step = h * np.maximum(np.abs(phi), 1e-2)
        H = np.zeros((k, k))
        f0 = self.dev_full(phi, reml)
        for i in range(k):
            for j in range(i, k):
                ei, ej = np.eye(k)[i] * step[i], np.eye(k)[j] * step[j]
                if i == j:
                    H[i, i] = (self.dev_full(phi + ei, reml) - 2 * f0 + self.dev_full(phi - ei, reml)) / step[i] ** 2
                else:
                    H[i, j] = H[j, i] = (self.dev_full(phi + ei + ej, reml) - self.dev_full(phi + ei - ej, reml)
                                         - self.dev_full(phi - ei + ej, reml) + self.dev_full(phi - ei - ej, reml)) \
                        / (4 * step[i] * step[j])
        A = 2 * np.linalg.inv(H)
        g = np.array([(self.contrast_var(phi + np.eye(k)[i] * step[i], c)
                       - self.contrast_var(phi - np.eye(k)[i] * step[i], c)) / (2 * step[i]) for i in range(k)])
        f = self.contrast_var(phi, c)
        return 2 * f ** 2 / float(g @ A @ g)

    def blups(self, Gs, s2, beta):
        """Conditional modes u_hat = G Z' V^-1 (y - X b) and conditional variances (G^-1 + Z'Z / s2)^-1 per level
        (lme4's condVar: conditional on beta)."""
        V = self.V_full(self.phi_of(Gs, s2))
        r = np.linalg.solve(V, self.y - self.X @ beta)
        out = []
        for b, Z, G in zip(self.blocks, self.Zs, Gs):
            G = np.asarray(G, float)
            Gfull = np.kron(np.eye(len(b.levels)), G)
            u = Gfull @ Z.T @ r
            out.append(u.reshape(len(b.levels), b.k))
        return out
