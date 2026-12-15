"""Independent GLMM likelihood oracle (numpy / scipy; does NOT import statexplore).

One grouping factor, random effects of dimension d in {1, 2}: u_i ~ N(0, G), eta = X b + Z u + offset.
Per group i, h_i(u) = sum_j log f(y_ij | eta_ij) + log phi(u; 0, G); mode u_hat by Newton (observed Hessian).
  * adaptive Gauss-Hermite with Q nodes per dimension: log int exp(h) =
      log( |2 H^-1|^{1/2} sum_k w_k exp(h(u_hat + sqrt(2) C x_k) + |x_k|^2) ),  C C' = H^-1, H = -h''(u_hat)
  * Laplace (observed information): h(u_hat) + d/2 log(2 pi) - 1/2 log|H|
  * Laplace (lme4 / PIRLS convention): as above with H = Z' W Z + G^-1, W the expected (IRLS) weights at u_hat
    (identical to the observed version for canonical links: Poisson-log, binomial-logit).
Families: poisson (log), nb2 (log; Var = mu + mu^2/theta), gamma (log; shape nu, Var = mu^2/nu), binomial
(logit / probit / cloglog; events of n trials), with exact normalising constants.
"""
from __future__ import annotations

import numpy as np
from scipy.special import gammaln, expit, ndtr, log_ndtr
from scipy.optimize import minimize

SQ2PI = np.log(2 * np.pi)


def _p(link, eta):
    """p, dp/deta, d2p/deta2, log p, log(1-p)."""
    if link == "logit":
        p = expit(eta)
        return p, p * (1 - p), p * (1 - p) * (1 - 2 * p), -np.logaddexp(0, -eta), -np.logaddexp(0, eta)
    if link == "probit":
        p = ndtr(eta)
        d = np.exp(-eta ** 2 / 2) / np.sqrt(2 * np.pi)
        return p, d, -eta * d, log_ndtr(eta), log_ndtr(-eta)
    if link == "cloglog":
        e = np.exp(eta)
        p = -np.expm1(-e)
        d = e * np.exp(-e)
        return p, d, d * (1 - e), np.log(p), -e
    raise ValueError(link)


class Family:
    def __init__(self, name: str, link: str = "log", phi: float | None = None):
        self.name, self.link, self.phi = name, link, phi     # phi: NB2 theta or Gamma shape

    def ll(self, y, eta, n):
        f, ph = self.name, self.phi
        if f == "poisson":
            return y * eta - np.exp(eta) - gammaln(y + 1)
        if f == "nb2":
            mu = np.exp(eta)
            return (gammaln(y + ph) - gammaln(ph) - gammaln(y + 1) + ph * (np.log(ph) - np.log(ph + mu))
                    + y * (eta - np.log(ph + mu)))
        if f == "gamma":
            return ph * np.log(ph) - ph * eta - gammaln(ph) + (ph - 1) * np.log(y) - ph * y * np.exp(-eta)
        if f == "binomial":
            _, _, _, lp, lq = _p(self.link, eta)
            return y * lp + (n - y) * lq + gammaln(n + 1) - gammaln(y + 1) - gammaln(n - y + 1)
        raise ValueError(f)

    def d12(self, y, eta, n):
        """first and second derivative of ll in eta (observed)."""
        f, ph = self.name, self.phi
        if f == "poisson":
            mu = np.exp(eta)
            return y - mu, -mu
        if f == "nb2":
            mu = np.exp(eta)
            return y - (y + ph) * mu / (ph + mu), -(y + ph) * ph * mu / (ph + mu) ** 2
        if f == "gamma":
            r = y * np.exp(-eta)
            return ph * (r - 1), -ph * r
        p, d1, d2, _, _ = _p(self.link, eta)
        p = np.clip(p, 1e-300, 1 - 1e-16)
        a = y / p - (n - y) / (1 - p)
        return d1 * a, d2 * a - d1 ** 2 * (y / p ** 2 + (n - y) / (1 - p) ** 2)

    def w_expected(self, eta, n):
        f, ph = self.name, self.phi
        if f == "poisson":
            return np.exp(eta)
        if f == "nb2":
            mu = np.exp(eta)
            return ph * mu / (ph + mu)
        if f == "gamma":
            return np.full_like(eta, ph)
        p, d1, _, _, _ = _p(self.link, eta)
        return n * d1 ** 2 / (p * (1 - p))


def gh(Q):
    x, w = np.polynomial.hermite.hermgauss(Q)
    return x, w


class GLMM:
    def __init__(self, y, X, Z, groups, fam: Family, offset=None, n=None):
        self.y, self.X, self.Z = np.asarray(y, float), np.asarray(X, float), np.asarray(Z, float)
        self.fam = fam
        self.off = np.zeros(len(self.y)) if offset is None else np.asarray(offset, float)
        self.n = np.ones(len(self.y)) if n is None else np.asarray(n, float)
        lab = np.asarray(groups).astype(str)
        self.levels, idx = np.unique(lab, return_inverse=True)
        self.rows = [np.flatnonzero(idx == k) for k in range(len(self.levels))]
        self.d = self.Z.shape[1]

    def _mode(self, r, eta0, Gi):
        u = np.zeros(self.d)
        y, Z, n = self.y[r], self.Z[r], self.n[r]
        for _ in range(100):
            g1, g2 = self.fam.d12(y, eta0 + Z @ u, n)
            grad = Z.T @ g1 - Gi @ u
            H = -(Z.T * g2) @ Z + Gi
            step = np.linalg.solve(H, grad)
            u = u + step
            if np.max(np.abs(step)) < 1e-12:
                break
        g1, g2 = self.fam.d12(y, eta0 + Z @ u, n)
        return u, -(Z.T * g2) @ Z + Gi

    def _h(self, r, eta0, u, Gi, ldG):
        """h at one or many u (rows)."""
        U = np.atleast_2d(u)
        eta = eta0[None, :] + U @ self.Z[r].T
        ll = self.fam.ll(self.y[r][None, :], eta, self.n[r][None, :]).sum(axis=1)
        q = np.einsum("ij,jk,ik->i", U, Gi, U)
        return ll - 0.5 * q - 0.5 * ldG - self.d / 2 * SQ2PI

    def loglik(self, beta, G, method="aghq", Q=30):
        G = np.atleast_2d(np.asarray(G, float))
        Gi = np.linalg.inv(G)
        ldG = np.linalg.slogdet(G)[1]
        eta_all = self.X @ np.asarray(beta, float) + self.off
        x, w = gh(Q)
        if self.d == 1:
            X_ = x[:, None]
            lw = np.log(w) + x ** 2
        else:
            X_ = np.array([[a, b] for a in x for b in x])
            lw = np.array([np.log(wa) + np.log(wb) for wa in w for wb in w]) + (X_ ** 2).sum(axis=1)
        tot = 0.0
        for r in self.rows:
            eta0 = eta_all[r]
            u, H = self._mode(r, eta0, Gi)
            if method == "aghq":
                C = np.linalg.cholesky(np.linalg.inv(H))
                pts = u[None, :] + np.sqrt(2) * X_ @ C.T
                v = self._h(r, eta0, pts, Gi, ldG) + lw
                m = v.max()
                tot += m + np.log(np.exp(v - m).sum()) + self.d / 2 * np.log(2) + np.log(np.diag(C)).sum()
            else:
                if method == "laplace_pirls":
                    W = self.fam.w_expected(eta0 + self.Z[r] @ u, self.n[r])
                    H = (self.Z[r].T * W) @ self.Z[r] + Gi
                tot += self._h(r, eta0, u, Gi, ldG)[0] + self.d / 2 * SQ2PI - 0.5 * np.linalg.slogdet(H)[1]
        return float(tot)

    # ---- independent optimisation ----
    def unpack(self, par, p):
        beta = par[:p]
        if self.d == 1:
            G = np.array([[np.exp(2 * par[p])]])
            k = p + 1
        else:
            L = np.array([[np.exp(par[p]), 0.0], [par[p + 1], np.exp(par[p + 2])]])
            G = L @ L.T
            k = p + 3
        phi = np.exp(par[k]) if self.fam.name in ("nb2", "gamma") else None
        return beta, G, phi

    def fit(self, method="aghq", Q=30, start=None):
        p = self.X.shape[1]
        npar = p + (1 if self.d == 1 else 3) + (1 if self.fam.name in ("nb2", "gamma") else 0)
        x0 = np.zeros(npar) if start is None else np.asarray(start, float)
        if start is None and self.d == 2:
            x0[p:p + 3] = [np.log(0.5), 0.0, np.log(0.3)]

        def nll(par):
            beta, G, phi = self.unpack(par, p)
            if phi is not None:
                self.fam.phi = phi
            try:
                return -self.loglik(beta, G, method, Q)
            except np.linalg.LinAlgError:
                return 1e10
        r = minimize(nll, x0, method="BFGS", options=dict(gtol=1e-7, maxiter=2000))
        r2 = minimize(nll, r.x, method="Nelder-Mead", options=dict(xatol=1e-8, fatol=1e-11, maxiter=6000))
        best = r2 if r2.fun < r.fun else r
        r3 = minimize(nll, best.x, method="BFGS", options=dict(gtol=1e-9, maxiter=2000))
        best = r3 if r3.fun <= best.fun else best
        beta, G, phi = self.unpack(best.x, p)
        if phi is not None:
            self.fam.phi = phi
        return dict(beta=beta.tolist(), G=G.tolist(), phi=phi, logLik=-float(best.fun), par=best.x.tolist())
