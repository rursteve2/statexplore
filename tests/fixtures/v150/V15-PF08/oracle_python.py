"""V15-PF08 independent oracle (numpy / scipy / pandas only; no R, no StatExplore): per-completion estimates,
covariances and complete-data df of the conditional routes, from closed forms and fully converged Newton / IRLS /
direct likelihood maximisation. Writes expected_python.csv. Run: python oracle_python.py
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special

HERE = Path(__file__).parent
long = pd.read_csv(HERE / "PF08_completions.csv")
M = 5
rows: list[tuple[str, str, str]] = []


def put(cfg, key, v):
    rows.append((cfg, key, repr(float(v))))


def per(cfg, i, names, est, V, dfcom, n):
    for a, na in enumerate(names):
        put(cfg, f"imp{i}.{na}.est", est[a])
        for b, nb in enumerate(names):
            put(cfg, f"imp{i}.cov[{na},{nb}]", V[a, b])
    put(cfg, f"imp{i}.dfcom", dfcom)
    put(cfg, f"imp{i}.n", n)


def X_of(d, cols, sum_coding=False):
    X, names = [np.ones(len(d))], ["(Intercept)"]
    for c in cols:
        if c == "grp":
            X.append(np.where(d.grp == 1, 1.0, -1.0) if sum_coding else (d.grp == 2).astype(float).to_numpy())
            names.append("grp1" if sum_coding else "grpB")
        elif c == "arm3":
            if sum_coding:
                X += [np.where(d.arm3 == 1, 1.0, np.where(d.arm3 == 3, -1.0, 0.0)),
                      np.where(d.arm3 == 2, 1.0, np.where(d.arm3 == 3, -1.0, 0.0))]
                names += ["arm31", "arm32"]
            else:
                X += [(d.arm3 == 2).astype(float).to_numpy(), (d.arm3 == 3).astype(float).to_numpy()]
                names += ["arm3Low", "arm3High"]
        else:
            X.append(d[c].to_numpy(dtype=float))
            names.append(c)
    return np.column_stack(X), names


def irls(X, y, family, off):
    beta = np.zeros(X.shape[1])
    beta[0] = np.log(np.mean(y) / np.mean(np.exp(off)))
    for _ in range(200):
        eta = X @ beta + off
        mu = np.exp(eta)
        w = mu if family == "poisson" else np.ones_like(mu)          # Gamma log link: working weight 1
        z = eta - off + (y - mu) / mu
        new = np.linalg.solve(X.T @ (w[:, None] * X), X.T @ (w * z))
        done = np.max(np.abs(new - beta)) < 1e-15 * max(1.0, np.max(np.abs(new)))
        beta = new
        if done:
            break
    mu = np.exp(X @ beta + off)
    w = mu if family == "poisson" else np.ones_like(mu)
    var = mu if family == "poisson" else mu ** 2
    dfr = len(y) - X.shape[1]
    phi = np.sum((y - mu) ** 2 / var) / dfr
    return beta, phi * np.linalg.inv(X.T @ (w[:, None] * X)), dfr


for i in range(1, M + 1):
    d = long[long[".imp"] == i].reset_index(drop=True)
    n = len(d)
    off = np.log(d.time.to_numpy())
    # G1 NB2: maximise the joint likelihood over (beta, log theta); covariance of beta conditional on theta
    X, names = X_of(d, ["x1", "grp"])
    y = d.ynb.to_numpy(dtype=float)

    def nll(par):
        b, th = par[:-1], np.exp(par[-1])
        mu = np.exp(X @ b + off)
        return -np.sum(special.gammaln(y + th) - special.gammaln(th) - special.gammaln(y + 1)
                       + th * np.log(th / (th + mu)) + y * np.log(mu / (th + mu)))
    b0, _, _ = irls(X, y, "poisson", off)
    res = optimize.minimize(nll, np.r_[b0, 0.0], method="BFGS", options={"gtol": 1e-11, "maxiter": 10000})
    res = optimize.minimize(nll, res.x, method="Nelder-Mead", options={"xatol": 1e-13, "fatol": 1e-15, "maxiter": 40000})
    b, th = res.x[:-1], np.exp(res.x[-1])
    mu = np.exp(X @ b + off)
    w = mu / (1 + mu / th)
    per("G1", i, names, b, np.linalg.inv(X.T @ (w[:, None] * X)), float("inf"), n)
    put("G1", f"imp{i}.theta", th)
    b, V, dfr = irls(X, y, "poisson", off)
    per("G2", i, names, b, V, dfr, n)
    Xg, ng = X_of(d, ["x1", "grp"])
    b, V, dfr = irls(Xg, d.ygam.to_numpy(dtype=float), "gamma", np.zeros(n))
    per("G3", i, ng, b, V, dfr, n)
    # H1 / H2 HC3 / HC1
    Xh, nh = X_of(d, ["x1", "grp", "arm3"])
    yh = d.y.to_numpy()
    XtXi = np.linalg.inv(Xh.T @ Xh)
    bh = XtXi @ Xh.T @ yh
    e = yh - Xh @ bh
    h = np.einsum("ij,jk,ik->i", Xh, XtXi, Xh)
    dfr = n - Xh.shape[1]
    for cfg, wts in (("H1", e ** 2 / (1 - h) ** 2), ("H2", e ** 2 * n / dfr)):
        per(cfg, i, nh, bh, XtXi @ (Xh.T * wts) @ Xh @ XtXi, dfr, n)
    # A1 / A2 sum-coded OLS
    for cfg, cols in (("A1", ["grp", "arm3"]), ("A2", ["arm3"])):
        Xa, na = X_of(d, cols, sum_coding=True)
        if cfg == "A1":
            Xa = np.column_stack([Xa, Xa[:, 1] * Xa[:, 2], Xa[:, 1] * Xa[:, 3]])
            na = na + ["grp1:arm31", "grp1:arm32"]
        XtXi = np.linalg.inv(Xa.T @ Xa)
        ba = XtXi @ Xa.T @ yh
        dfr = n - Xa.shape[1]
        s2 = np.sum((yh - Xa @ ba) ** 2) / dfr
        per(cfg, i, na, ba, s2 * XtXi, dfr, n)
    # N1 multinomial (reference 1): Newton on the full likelihood
    Xm, nm = X_of(d, ["x1", "grp"])
    Y = np.column_stack([(d.ynom == 2).to_numpy(float), (d.ynom == 3).to_numpy(float)])
    B = np.zeros((2, Xm.shape[1]))
    for _ in range(100):
        eta = np.column_stack([np.zeros(n), Xm @ B.T])
        P = np.exp(eta - special.logsumexp(eta, axis=1, keepdims=True))[:, 1:]
        g = ((Y - P).T @ Xm).ravel()
        H = np.zeros((2 * Xm.shape[1],) * 2)
        k = Xm.shape[1]
        for a in range(2):
            for c in range(2):
                wac = P[:, a] * ((a == c) - P[:, c])
                H[a * k:(a + 1) * k, c * k:(c + 1) * k] = Xm.T @ (wac[:, None] * Xm)
        step = np.linalg.solve(H, g)
        B = B + step.reshape(2, k)
        if np.max(np.abs(step)) < 1e-15:
            break
    per("N1", i, [f"{cat}:{t}" for cat in ("2", "3") for t in nm], B.ravel(), np.linalg.inv(H), float("inf"), n)
    # R1 Fisher z; P1 logit proportion; X1 Pearson chi-square; E1 / E2 Welch
    r = np.corrcoef(d.x1, d.y)[0, 1]
    per("R1", i, ["r"], [np.arctanh(r)], np.array([[1 / (n - 3)]]), float("inf"), n)
    k3 = int((d.ynom == 3).sum())
    per("P1", i, ["proportion"], [np.log(k3 / (n - k3))], np.array([[n / (k3 * (n - k3))]]), float("inf"), n)
    tab = pd.crosstab(d.ynom, d.arm3).to_numpy(float)
    ex = tab.sum(1, keepdims=True) * tab.sum(0, keepdims=True) / tab.sum()
    put("X1", f"imp{i}.chisq", np.sum((tab - ex) ** 2 / ex))
    a, bb = yh[d.grp == 1], yh[d.grp == 2]
    v1, v2 = a.var(ddof=1) / len(a), bb.var(ddof=1) / len(bb)
    for cfg in ("E1", "E2"):
        per(cfg, i, ["difference"], [a.mean() - bb.mean()], np.array([[v1 + v2]]),
            (v1 + v2) ** 2 / (v1 ** 2 / (len(a) - 1) + v2 ** 2 / (len(bb) - 1)), n)

with (HERE / "expected_python.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["config", "key", "value"])
    w.writerows(rows)
print("rows:", len(rows))
