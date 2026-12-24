"""Ordinal pieces: marginal probit thresholds, two-step polychoric correlations, asymptotic covariance (NACOV)
of (thresholds, polychorics) from casewise estimating-equation scores, DWLS CFA and WLSMV-type corrections.

Bivariate normal CDF:  Phi2(h, k; rho) = Phi(h) Phi(k) + int_0^rho phi2(h, k; r) dr   (Plackett / Sheppard),
evaluated with 80-point Gauss-Legendre on [0, rho]; dPhi2/drho = phi2(h, k; rho) exactly,
dPhi2/dh = phi(h) Phi((k - rho h)/sqrt(1 - rho^2)).  Infinite thresholds are represented by +/-BIG (BIG = 40).
"""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize, special

BIG = 40.0
_GLX, _GLW = np.polynomial.legendre.leggauss(80)


def Phi(x):
    return special.ndtr(x)


def phi(x):
    return np.exp(-0.5 * np.asarray(x) ** 2) / math.sqrt(2 * math.pi)


def phi2(h, k, r):
    h, k = np.asarray(h, float), np.asarray(k, float)
    q = (h * h - 2 * r * h * k + k * k) / (2 * (1 - r * r))
    return np.exp(-q) / (2 * math.pi * math.sqrt(1 - r * r))


def Phi2(h, k, rho):
    h, k = np.broadcast_arrays(np.asarray(h, float), np.asarray(k, float))
    base = Phi(h) * Phi(k)
    if rho == 0:
        return base
    r = 0.5 * rho * (_GLX + 1)
    w = 0.5 * rho * _GLW
    acc = np.zeros(h.shape)
    for ri, wi in zip(r, w):
        acc = acc + wi * phi2(h, k, ri)
    return base + acc


def dPhi2_dh(h, k, rho):
    return phi(h) * Phi((k - rho * h) / math.sqrt(1 - rho * rho))


def ext(tau):
    return np.concatenate([[-BIG], tau, [BIG]])


# ------------------------------------------------------------------------------------------- univariate
def thresholds(x, ncat):
    """x: integer categories 1..ncat.  tau_c = Phi^-1(P(x <= c))."""
    n = len(x)
    counts = np.array([(x == c).sum() for c in range(1, ncat + 1)])
    cum = np.cumsum(counts)[:-1] / n
    return special.ndtri(cum), counts


def th_scores(x, tau):
    """Casewise scores of the univariate multinomial-probit loglik wrt each threshold."""
    t = ext(tau)
    n = len(x)
    p = Phi(t[x]) - Phi(t[x - 1])
    S = np.zeros((n, len(tau)))
    for c in range(len(tau)):          # threshold c (0-based) is upper bound of category c+1
        S[:, c] += np.where(x == c + 1, phi(tau[c]) / p, 0.0)
        S[:, c] -= np.where(x == c + 2, phi(tau[c]) / p, 0.0)
    return S


# ------------------------------------------------------------------------------------------- bivariate
def cell_probs(ti, tj, rho):
    a, b = ext(ti), ext(tj)
    C = Phi2(a[:, None], b[None, :], rho)          # (K+1) x (L+1) corner CDFs
    return C[1:, 1:] - C[:-1, 1:] - C[1:, :-1] + C[:-1, :-1]


def cell_dprob_drho(ti, tj, rho):
    a, b = ext(ti), ext(tj)
    D = phi2(a[:, None], b[None, :], rho)
    return D[1:, 1:] - D[:-1, 1:] - D[1:, :-1] + D[:-1, :-1]


def cell_dprob_dth(ti, tj, rho):
    """d P_ab / d tau_i[c]  -> array (Ki, K+1, L+1);  d P_ab / d tau_j[c] -> (Kj, K+1, L+1)."""
    a, b = ext(ti), ext(tj)
    Ki, Kj = len(ti), len(tj)
    # dC[r, s]/d a_r = dPhi2_dh(a_r, b_s)
    Da = dPhi2_dh(a[:, None], b[None, :], rho)
    Db = dPhi2_dh(b[None, :], a[:, None], rho)     # derivative wrt b_s
    dI = np.zeros((Ki,) + (Ki + 1, Kj + 1))
    for c in range(Ki):
        r = c + 1                                    # index in extended thresholds
        dC = np.zeros_like(Da)
        dC[r, :] = Da[r, :]
        dI[c] = dC[1:, 1:] - dC[:-1, 1:] - dC[1:, :-1] + dC[:-1, :-1]
    dJ = np.zeros((Kj,) + (Ki + 1, Kj + 1))
    for c in range(Kj):
        s = c + 1
        dC = np.zeros_like(Db)
        dC[:, s] = Db[:, s]
        dJ[c] = dC[1:, 1:] - dC[:-1, 1:] - dC[1:, :-1] + dC[:-1, :-1]
    return dI, dJ


def table(xi, xj, ki, kj):
    T = np.zeros((ki, kj))
    np.add.at(T, (xi - 1, xj - 1), 1)
    return T


def polychoric(xi, xj, ti, tj):
    T = table(xi, xj, len(ti) + 1, len(tj) + 1)
    score = lambda r: float(np.sum(T * cell_dprob_drho(ti, tj, r) / cell_probs(ti, tj, r)))
    rho = optimize.brentq(score, -0.9, 0.9, xtol=1e-15, rtol=1e-15, maxiter=500)
    ll = float(np.sum(T * np.log(cell_probs(ti, tj, rho))))
    return rho, ll, score(rho), T


def pair_scores(xi, xj, ti, tj, rho):
    """Casewise: d log P / d rho (n,), d log P / d tau_i (n, Ki), d log P / d tau_j (n, Kj)."""
    P = cell_probs(ti, tj, rho)
    dr = cell_dprob_drho(ti, tj, rho) / P
    dI, dJ = cell_dprob_dth(ti, tj, rho)
    a, b = xi - 1, xj - 1
    return dr[a, b], (dI / P)[:, a, b].T, (dJ / P)[:, a, b].T


# ------------------------------------------------------------------------------------------- NACOV
def nacov(Xc, ncat, a_type="outer"):
    """Asymptotic covariance (sqrt(n) scale) of s = (all thresholds var by var, polychorics in lavaan order
    (column-wise lower triangle: (2,1),(3,1),...,(p,1),(3,2),...)).

    Estimating equations psi = (univariate threshold scores, pairwise rho scores with thresholds plugged in).
    NACOV = n * A^-1 B A^-T, B = sum_i psi_i psi_i'.
    a_type 'outer'  : A blocks from outer products (information identity) -- A11 = sum s_th s_th' per variable,
                      A21 = sum s_rho s_th(bivariate)', A22 = diag(sum s_rho^2);
    a_type 'hessian': A = minus the actual Jacobian of the summed estimating equations."""
    n, p = Xc.shape
    taus = [thresholds(Xc[:, j], ncat)[0] for j in range(p)]
    K = [len(t) for t in taus]
    off = np.concatenate([[0], np.cumsum(K)])
    nth = off[-1]
    pairs = [(i, j) for j in range(p) for i in range(j + 1, p)]
    pairs = [(i, j) for (i, j) in pairs]
    rhos = []
    SC_th = np.hstack([th_scores(Xc[:, j], taus[j]) for j in range(p)])
    SC_rho = np.zeros((n, len(pairs)))
    A = np.zeros((nth + len(pairs), nth + len(pairs)))
    for j in range(p):
        S = SC_th[:, off[j]:off[j + 1]]
        if a_type == "outer":
            A[off[j]:off[j + 1], off[j]:off[j + 1]] = S.T @ S
        else:
            A[off[j]:off[j + 1], off[j]:off[j + 1]] = -_num_jac_th(Xc[:, j], taus[j])
    for q, (i, j) in enumerate(pairs):
        r, _, _, _ = polychoric(Xc[:, i], Xc[:, j], taus[i], taus[j])
        rhos.append(r)
        sr, sti, stj = pair_scores(Xc[:, i], Xc[:, j], taus[i], taus[j], r)
        SC_rho[:, q] = sr
        row = nth + q
        if a_type == "outer":
            A[row, off[i]:off[i + 1]] = sr @ sti
            A[row, off[j]:off[j + 1]] = sr @ stj
            A[row, row] = sr @ sr
        else:
            gi, gj, gr = _num_jac_rho(Xc[:, i], Xc[:, j], taus[i], taus[j], r)
            A[row, off[i]:off[i + 1]] = -gi
            A[row, off[j]:off[j + 1]] = -gj
            A[row, row] = -gr
    PSI = np.hstack([SC_th, SC_rho])
    B = PSI.T @ PSI
    Ai = np.linalg.inv(A)
    G = n * Ai @ B @ Ai.T
    return {"taus": taus, "rhos": np.array(rhos), "pairs": pairs, "NACOV": G, "nth": int(nth),
            "score_sums_max_abs": float(np.max(np.abs(PSI.sum(0))))}


def _num_jac_th(x, tau, h=1e-6):
    K = len(tau)
    J = np.zeros((K, K))
    for c in range(K):
        e = np.zeros(K)
        e[c] = h
        J[:, c] = (th_scores(x, tau + e).sum(0) - th_scores(x, tau - e).sum(0)) / (2 * h)
    return J


def _num_jac_rho(xi, xj, ti, tj, r, h=1e-6):
    f = lambda a, b, rr: pair_scores(xi, xj, a, b, rr)[0].sum()
    gi = np.array([(f(ti + h * e, tj, r) - f(ti - h * e, tj, r)) / (2 * h) for e in np.eye(len(ti))])
    gj = np.array([(f(ti, tj + h * e, r) - f(ti, tj - h * e, r)) / (2 * h) for e in np.eye(len(tj))])
    gr = (f(ti, tj, r + h) - f(ti, tj, r - h)) / (2 * h)
    return gi, gj, gr


# ------------------------------------------------------------------------------------------- DWLS CFA
def cfa_rho(theta, fac, nf):
    """std.lv delta parameterization: theta = (lambda_1..p, factor correlations lower triangle)."""
    p = len(fac)
    lam = theta[:p]
    Phi_ = np.eye(nf, dtype=theta.dtype)
    k = p
    for a in range(nf):
        for b in range(a):
            Phi_[a, b] = Phi_[b, a] = theta[k]
            k += 1
    L = np.zeros((p, nf), dtype=theta.dtype)
    for i in range(p):
        L[i, fac[i]] = lam[i]
    R = L @ Phi_ @ L.T
    return R


def dwls_fit(r_obs, w, pairs, fac, nf, start=None):
    p = len(fac)
    K = p + nf * (nf - 1) // 2
    th0 = np.full(K, 0.7) if start is None else start
    if start is None:
        th0[p:] = 0.3

    def resid(t):
        R = cfa_rho(t, fac, nf)
        return np.array([r_obs[q] - R[i, j] for q, (i, j) in enumerate(pairs)])

    def jac(t, h=1e-30):
        J = np.zeros((len(pairs), K))
        for k in range(K):
            tc = t.astype(complex)
            tc[k] += 1j * h
            R = cfa_rho(tc, fac, nf)
            J[:, k] = np.imag(np.array([R[i, j] for (i, j) in pairs])) / h
        return J

    sw = np.sqrt(w)
    r = optimize.least_squares(lambda t: sw * resid(t), th0, jac=lambda t: -sw[:, None] * jac(t),
                               xtol=1e-15, ftol=1e-15, gtol=1e-15, method="lm")
    t = r.x
    # Gauss-Newton polish (exact for the quadratic objective's stationarity)
    for _ in range(50):
        D = jac(t)
        e = resid(t)
        g = D.T @ (w * e)
        if np.max(np.abs(g)) < 1e-14:
            break
        t = t + np.linalg.solve(D.T @ (w[:, None] * D), g)
    D = jac(t)
    e = resid(t)
    return t, D, e, float(np.max(np.abs(D.T @ (w * e))))
