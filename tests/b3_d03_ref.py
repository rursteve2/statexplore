"""Independent maximum-likelihood reference for the baseline-category logit (B2-STAT-D03 tests).

Not the application's code and not nnet: Newton-Raphson in numpy (float64) on the exact log-likelihood, with every
non-intercept design column CENTRED and SCALED (well conditioned whatever the predictor scales), iterated until the
Newton decrement is < 1e-12, then back-transformed to the original columns (coefficients and covariance). The design
matrix is built here from the data (treatment-coded factors, products for interactions), not from R."""
from __future__ import annotations

import numpy as np
import pandas as pd


def design(df: pd.DataFrame, terms: list[tuple[str, ...]], levels: dict[str, list[str]] | None = None
           ) -> tuple[np.ndarray, list[str], list[int]]:
    """(X, column names in R's model.matrix naming, term index per column; 0 = intercept). Factor columns use
    treatment coding against the first of `levels[var]`; an interaction is the product of its variables' columns."""
    levels = levels or {}
    n = len(df)

    def cols(v: str) -> list[tuple[str, np.ndarray]]:
        if v in levels:
            return [(f"{v}{lv}", (df[v].astype(str) == lv).to_numpy(float)) for lv in levels[v][1:]]
        return [(v, df[v].to_numpy(float))]

    X, names, assign = [np.ones(n)], ["(Intercept)"], [0]
    for j, t in enumerate(terms, start=1):
        parts = [cols(v) for v in t]
        combo = parts[0]
        for nxt in parts[1:]:
            combo = [(f"{a}:{b}", x * z) for a, x in combo for b, z in nxt]
        for nm, x in combo:
            X.append(x)
            names.append(nm)
            assign.append(j)
    return np.column_stack(X), names, assign


def _newton(X: np.ndarray, y: np.ndarray, K: int, tol: float = 1e-12, maxit: int = 200):
    n, p = X.shape
    Y = np.zeros((n, K))
    Y[np.arange(n), y] = 1
    B = np.zeros((K - 1, p))
    eps = np.finfo(float).eps

    def state(B):
        eta = np.c_[np.zeros(n), X @ B.T]
        m = eta.max(1, keepdims=True)
        lse = m[:, 0] + np.log(np.exp(eta - m).sum(1))
        return float((Y * eta).sum() - lse.sum()), np.exp(eta - lse[:, None])

    def info(P):
        q = (K - 1) * p
        I = np.zeros((q, q))
        for k in range(K - 1):
            for l in range(K - 1):
                w = P[:, k + 1] * ((k == l) - P[:, l + 1])
                I[k * p:(k + 1) * p, l * p:(l + 1) * p] = X.T @ (X * w[:, None])
        return I

    ll, P = state(B)
    for _ in range(maxit):
        g = ((Y[:, 1:] - P[:, 1:]).T @ X).ravel()
        I = info(P)
        s = np.linalg.solve(I, g)
        dec = float(np.sqrt(max(g @ s, 0.0)))
        if dec < tol:
            break
        t = 1.0
        while True:
            B1 = B + t * s.reshape(K - 1, p)
            ll1, P1 = state(B1)
            if ll1 >= ll - 64 * eps * (1 + abs(ll)) or t < 1e-12:
                break
            t /= 2
        B, ll, P = B1, ll1, P1
    else:
        raise AssertionError("reference Newton did not converge")
    return B, np.linalg.inv(I), ll, dec


def mle(X: np.ndarray, y_codes: np.ndarray, K: int) -> dict:
    """Coefficients ((K-1) x p, category-major like R's coef()), covariance, SE, logLik, deviance, the Newton
    decrement reached, and a predictor for class probabilities. `y_codes` 0..K-1 with 0 = the reference category."""
    mu = X[:, 1:].mean(0)
    sd = X[:, 1:].std(0, ddof=1)
    sd[sd == 0] = 1.0
    Xs = np.c_[np.ones(len(X)), (X[:, 1:] - mu) / sd]
    A = np.eye(X.shape[1])                       # b_original = A @ b_standardized (per category)
    A[0, 1:] = -mu / sd
    A[np.arange(1, X.shape[1]), np.arange(1, X.shape[1])] = 1 / sd
    Bs, Vs, ll, dec = _newton(Xs, y_codes, K)
    B = Bs @ A.T
    Ab = np.kron(np.eye(K - 1), A)
    V = Ab @ Vs @ Ab.T

    def probs(Xn: np.ndarray) -> np.ndarray:
        eta = np.c_[np.zeros(len(Xn)), Xn @ B.T]
        e = np.exp(eta - eta.max(1, keepdims=True))
        return e / e.sum(1, keepdims=True)

    return {"B": B, "V": V, "se": np.sqrt(np.diag(V)).reshape(B.shape), "loglik": ll, "deviance": -2 * ll,
            "decrement": dec, "probs": probs}


def codes(y: pd.Series, order: list[str]) -> np.ndarray:
    m = {v: i for i, v in enumerate(order)}
    return y.astype(str).map(m).to_numpy()
