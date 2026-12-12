"""V15-PF07 independent oracle: per-imputation estimates, complete-data variances / covariances and complete-data df
of every configuration from closed forms (t tests), numpy least squares (OLS / ANCOVA) and Newton-Raphson iteratively
reweighted least squares run to full convergence (logistic, Poisson with / without offset). numpy / pandas only; no R
and no StatExplore code. Writes expected_python.csv (config, key, value).
Run with any Python that has numpy + pandas: python oracle_python.py
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
long = pd.read_csv(HERE / "PF07_completions.csv", float_precision="round_trip")
M = 5
rows: list[tuple[str, str, str]] = []


def put(cfg, key, v):
    rows.append((cfg, key, repr(float(v))))


def imp(i):
    return long[long[".imp"] == i].reset_index(drop=True)


def per(cfg, i, names, est, V, dfcom, n):
    for a, na in enumerate(names):
        put(cfg, f"imp{i}.{na}.est", est[a])
        for b, nb in enumerate(names):
            put(cfg, f"imp{i}.cov[{na},{nb}]", V[a, b])
    put(cfg, f"imp{i}.dfcom", dfcom)
    put(cfg, f"imp{i}.n", n)


for i in range(1, M + 1):
    d = imp(i)
    y = d.y.to_numpy()
    n = len(y)
    per("C01", i, ["mean"], [y.mean()], np.array([[y.var(ddof=1) / n]]), n - 1, n)
    a, b = y[d.grp == 1], y[d.grp == 2]
    n1, n2 = len(a), len(b)
    sp2 = ((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2)
    per("C02", i, ["difference"], [a.mean() - b.mean()], np.array([[sp2 * (1 / n1 + 1 / n2)]]), n1 + n2 - 2, n)
    v1, v2 = a.var(ddof=1) / n1, b.var(ddof=1) / n2
    welch_df = (v1 + v2) ** 2 / (v1 ** 2 / (n1 - 1) + v2 ** 2 / (n2 - 1))
    per("C03", i, ["difference"], [a.mean() - b.mean()], np.array([[v1 + v2]]), welch_df, n)
    dd = (d.post - d.pre).to_numpy()
    per("C04", i, ["mean_difference"], [dd.mean()], np.array([[dd.var(ddof=1) / n]]), n - 1, n)


def design(d, cols):
    X = [np.ones(len(d))]
    names = ["(Intercept)"]
    for c in cols:
        if c == "grp":
            X.append((d.grp == 2).astype(float).to_numpy())
            names.append("grpB")
        elif c == "arm3":
            X += [(d.arm3 == 2).astype(float).to_numpy(), (d.arm3 == 3).astype(float).to_numpy()]
            names += ["arm3Low", "arm3High"]
        else:
            X.append(d[c].to_numpy(dtype=float))
            names.append(c)
    return np.column_stack(X), names


def ols(cfg, i, d, cols, y):
    X, names = design(d, cols)
    q, r = np.linalg.qr(X)
    beta = np.linalg.solve(r, q.T @ y)
    res = y - X @ beta
    dfr = len(y) - X.shape[1]
    Rinv = np.linalg.inv(r)
    V = (res @ res / dfr) * (Rinv @ Rinv.T)
    per(cfg, i, names, beta, V, dfr, len(y))


def irls(cfg, i, d, cols, y, family, offset=None):
    X, names = design(d, cols)
    off = np.zeros(len(y)) if offset is None else offset
    beta = np.zeros(X.shape[1])
    if family == "poisson":
        beta[0] = np.log(y.mean() / np.exp(off).mean())
    for _ in range(100):
        eta = X @ beta + off
        if family == "binomial":
            mu = 1 / (1 + np.exp(-eta))
            w = mu * (1 - mu)
        else:
            mu = np.exp(eta)
            w = mu
        z = eta - off + (y - mu) / w
        new = np.linalg.solve(X.T @ (w[:, None] * X), X.T @ (w * z))
        if np.max(np.abs(new - beta)) < 1e-15 * max(1.0, np.max(np.abs(new))):
            beta = new
            break
        beta = new
    eta = X @ beta + off
    mu = 1 / (1 + np.exp(-eta)) if family == "binomial" else np.exp(eta)
    w = mu * (1 - mu) if family == "binomial" else mu
    V = np.linalg.inv(X.T @ (w[:, None] * X))
    per(cfg, i, names, beta, V, float("inf"), len(y))


for i in range(1, M + 1):
    d = imp(i)
    ols("C05", i, d, ["x1", "x2", "grp", "arm3"], d.y.to_numpy())
    dc = d.copy()
    dc["x1"] = dc.x1 - dc.x1.mean()
    ols("C06", i, dc, ["arm3", "x1"], d.y.to_numpy())
    irls("C07", i, d, ["x1", "grp"], (d.ybin == 1).astype(float).to_numpy(), "binomial")
    irls("C08", i, d, ["x1", "grp"], d["count"].to_numpy(dtype=float), "poisson", np.log(d.time.to_numpy()))
    irls("C09", i, d, ["x1", "grp"], d["count"].to_numpy(dtype=float), "poisson")

with (HERE / "expected_python.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["config", "key", "value"])
    w.writerows(rows)
print("rows:", len(rows))
