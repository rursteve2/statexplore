"""PF118 independent oracle for predictions and variance partitions (numpy / scipy; no statexplore import).
Marginal means integrate g^-1(eta + z'u) over N(0, G) with scipy.integrate (adaptive QUADPACK; 1-D quad, 2-D dblquad)
- a different numerical method from the app's Gauss-Hermite rule. Gaussian quantities are closed forms."""
from __future__ import annotations

import numpy as np
from scipy import integrate, stats
from scipy.special import expit

GINV = {"identity": lambda e: e, "log": np.exp, "logit": expit, "probit": stats.norm.cdf,
        "cloglog": lambda e: 1 - np.exp(-np.exp(e))}
LATENT = {"logit": np.pi ** 2 / 3, "probit": 1.0, "cloglog": np.pi ** 2 / 6}


def marginal(eta: float, z, G, link: str) -> float:
    g = GINV[link]
    z, G = np.atleast_1d(np.asarray(z, float)), np.atleast_2d(np.asarray(G, float))
    if len(z) == 1:
        s = np.sqrt(G[0, 0] * z[0] ** 2)
        if s == 0:
            return float(g(eta))
        f = lambda v: g(eta + v) * stats.norm.pdf(v, 0, s)  # noqa: E731
        return integrate.quad(f, -12 * s, 12 * s, epsabs=1e-13, epsrel=1e-12, limit=200)[0]
    # 2-D: the linear predictor shift v = z'u is N(0, z'Gz): reduces to 1-D exactly; integrate in 2-D anyway as a check
    Gi = np.linalg.inv(G)
    det = np.linalg.det(G)
    sd = np.sqrt(np.diag(G))

    def f(u2, u1):
        u = np.array([u1, u2])
        return g(eta + z @ u) * np.exp(-0.5 * u @ Gi @ u) / (2 * np.pi * np.sqrt(det))
    return integrate.dblquad(f, -10 * sd[0], 10 * sd[0], -10 * sd[1], 10 * sd[1], epsabs=1e-12, epsrel=1e-10)[0]


def vpc_gaussian(z_list, G_list, sigma2):
    v = [float(np.asarray(z) @ np.asarray(G) @ np.asarray(z)) for z, G in zip(z_list, G_list)]
    tot = sum(v) + sigma2
    return [x / tot for x in v], sum(v) / tot


def vpc_latent(v, link):
    return v / (v + LATENT[link])


def vpc_poisson_obs(v, eta_fixed):
    """Nakagawa, Johnson & Schielzeth (2017): distribution-specific variance ln(1 + 1/lambda),
    lambda = exp(eta + v / 2)."""
    lam = np.exp(eta_fixed + v / 2)
    return v / (v + np.log1p(1 / lam))
