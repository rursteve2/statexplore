"""PF108 (v1.6.0, workstream B): omega total, omega hierarchical and ordinal reliability.

Generator + expected values (numpy / scipy only, tests/v160_rel_oracle.py), computed before any application run.

Cases
  one500   congeneric one-factor, lambda = (.8, .75, .7, .6, .55, .5), n = 500 random draws
  heywood  3 items whose sample correlation matrix is EXACTLY [[1,.8,.8],[.8,1,.5],[.8,.5,1]] (n = 200): the one-factor
           solution has lambda_1^2 = .8 * .8 / .5 = 1.28 > 1 (Heywood)
  hier3    exact sample covariance = a higher-order population matrix: 3 group factors x 4 items, first-order loadings
           below, second-order loadings gamma = (.8, .7, .6); n = 1000
  hier4    exact higher-order matrix, 4 group factors x 3 items, gamma = (.8, .7, .6, .75); n = 1000
  bif3     exact bifactor matrix (general and group loadings not proportional), 3 groups x 4 items; n = 1000
  ord5     6 ordinal items, 5 categories, latent one-factor lambda = (.7, .6, .65, .75, .55, .6), n = 4000
  ord4     5 ordinal items, 4 categories, lambda = (.6, .7, .5, .65, .7), n = 3000
  bin5     5 binary items, lambda = (.6, .7, .5, .65, .7), thresholds (-.8, -.3, 0, .4, .9), n = 3000
  sparse   6 ordinal items, 5 categories, n = 60 (empty bivariate cells -> refusal)

Population values (true omega_h, true Green-Yang reliability) are recorded for the predeclared calibrations; the
sample-based expected values are the oracle's computations on the CSV values as written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import v160_rel_oracle as O  # noqa: E402


def write_csv(name: str, X: np.ndarray, cols: list[str], ints: bool = False) -> np.ndarray:
    fmt = (lambda v: str(int(v))) if ints else (lambda v: repr(float(f"{v:.17g}")))
    lines = [",".join(cols)] + [",".join(fmt(v) for v in row) for row in X]
    (HERE / f"{name}.csv").write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return np.loadtxt(HERE / f"{name}.csv", delimiter=",", skiprows=1)


def higher_order(P_blocks: list[np.ndarray], gamma: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    k = sum(len(b) for b in P_blocks)
    g = len(P_blocks)
    P = np.zeros((k, g))
    r = 0
    for f, b in enumerate(P_blocks):
        P[r:r + len(b), f] = b
        r += len(b)
    Phi = np.outer(gamma, gamma)
    np.fill_diagonal(Phi, 1)
    S = P @ Phi @ P.T
    np.fill_diagonal(S, 1)
    return S, P @ gamma, P


def omega_case(X: np.ndarray, w: np.ndarray) -> dict:
    S = np.cov(X, rowvar=False, ddof=1)
    R = np.corrcoef(X, rowvar=False)
    s = np.sqrt(np.diag(S))
    fit = O.ml_fit(R)
    lam, psi = fit["lambda"], fit["psi"]
    o_obs, o_mod = O.omega_from(lam * s, psi * s ** 2, S)
    so, sm = O.omega_from(lam, psi, R)
    wo, wm = O.omega_from(lam * s, psi * s ** 2, S, w)
    deleted = []
    for j in range(X.shape[1]):
        Xj = np.delete(X, j, axis=1)
        Sj = np.cov(Xj, rowvar=False, ddof=1)
        sj = np.sqrt(np.diag(Sj))
        fj = O.ml_fit(np.corrcoef(Xj, rowvar=False))
        deleted.append(O.omega_from(fj["lambda"] * sj, fj["psi"] * sj ** 2, Sj)[0])
    return {"n": int(X.shape[0]), "k": int(X.shape[1]), "lambda_std": lam.tolist(), "psi_std": psi.tolist(),
            "objective": fit["objective"], "omega_obs": o_obs, "omega_model": o_mod, "omega_std_obs": so,
            "omega_std_model": sm, "weights": w.tolist(), "omega_w_obs": wo, "omega_w_model": wm,
            "omega_if_deleted": deleted, "at_bound": fit["at_bound"]}


def ordinal_data(lam: np.ndarray, taus: list[np.ndarray], n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    f = rng.normal(size=n)
    Z = f[:, None] * lam + rng.normal(size=(n, len(lam))) * np.sqrt(1 - lam ** 2)
    return np.column_stack([1 + np.searchsorted(t, Z[:, j]) for j, t in enumerate(taus)]).astype(float)


def gy_population(lam: np.ndarray, taus: list[np.ndarray]) -> float:
    incr = [np.ones(len(t)) for t in taus]
    rho = np.outer(lam, lam)
    np.fill_diagonal(rho, 1)
    return O.green_yang(taus, incr, lam, rho)[0]


def gy_simulated(lam: np.ndarray, taus: list[np.ndarray], n: int, seed: int) -> tuple[float, float]:
    """Large-n observed-score reliability var(E[X | f]) / var(X), with a delta-method-free MC standard error from
    10 independent batches."""
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(10):
        f = rng.normal(size=n)
        e = rng.normal(size=(n, len(lam)))
        Z = f[:, None] * lam + e * np.sqrt(1 - lam ** 2)
        X = sum(np.searchsorted(t, Z[:, j]) for j, t in enumerate(taus))
        T = sum(stats.norm.cdf((lam[j] * f[:, None] - t[None, :]) / np.sqrt(1 - lam[j] ** 2)).sum(1)
                for j, t in enumerate(taus))
        vals.append(T.var() / X.var())
    v = np.array(vals)
    return float(v.mean()), float(v.std(ddof=1) / np.sqrt(len(v)))


def ordinal_case(X: np.ndarray, ncat: list[int]) -> dict:
    k = X.shape[1]
    tau = [O.thresholds(X[:, j], ncat[j]) for j in range(k)]
    rho = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            rho[i, j] = rho[j, i] = O.polychoric_pair(X[:, i], X[:, j], ncat[i], ncat[j])
    lam = O.uls_one_factor(rho)
    psi = 1 - lam ** 2
    oa = k / (k - 1) * (1 - k / rho.sum())
    ol = lam.sum() ** 2 / (lam.sum() ** 2 + psi.sum())
    gy, tv, sv = O.green_yang(tau, [np.ones(c - 1) for c in ncat], lam, rho)
    return {"n": int(X.shape[0]), "k": k, "ncat": ncat, "tau": [t.tolist() for t in tau], "rho": rho.tolist(),
            "lambda": lam.tolist(), "ordinal_alpha": oa, "omega_latent": ol, "green_yang": gy,
            "gy_true_var": tv, "gy_total_var": sv, "min_eigen": float(np.linalg.eigvalsh(rho).min())}


def main() -> None:
    exp: dict = {"cases": {}}
    rng = np.random.default_rng(108001)
    lam = np.array([.8, .75, .7, .6, .55, .5])
    f = rng.normal(size=500)
    X = write_csv("one500", f[:, None] * lam + rng.normal(size=(500, 6)) * np.sqrt(1 - lam ** 2),
                  [f"y{j + 1}" for j in range(6)])
    exp["cases"]["one500"] = omega_case(X, np.array([1, 1, 1, 2, 2, 2.0]))
    Rh = np.array([[1, .8, .8], [.8, 1, .5], [.8, .5, 1]])
    X = write_csv("heywood", O.exact_sample(Rh, 200, 108002), ["h1", "h2", "h3"])
    exp["cases"]["heywood"] = {"n": 200, "k": 3, "lambda1_sq_population": .8 * .8 / .5,
                               "at_bound": O.ml_fit(np.corrcoef(X, rowvar=False))["at_bound"]}
    blocks3 = [np.array([.7, .6, .65, .55]), np.array([.6, .7, .5, .65]), np.array([.55, .6, .7, .6])]
    for name, blocks, gamma, seed in (("hier3", blocks3, np.array([.8, .7, .6]), 108003),
                                      ("hier4", [np.array([.7, .6, .65]), np.array([.6, .7, .5]),
                                                 np.array([.55, .6, .7]), np.array([.65, .6, .7])],
                                       np.array([.8, .7, .6, .75]), 108004)):
        S, g, P = higher_order(blocks, gamma)
        X = write_csv(name, O.exact_sample(S, 1000, seed), [f"{name[:1]}{j + 1}" for j in range(S.shape[0])])
        grp = P * np.sqrt(1 - gamma ** 2)
        u2 = 1 - g ** 2 - (grp ** 2).sum(1)
        exp["cases"][name] = {"n": 1000, "k": S.shape[0], "groups": len(blocks), "population_general": g.tolist(),
                              "population": {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                                             for k, v in O.hier_stats(g, grp, S, u2).items()}}
    G = np.array([.7, .6, .5, .6, .65, .55, .6, .5, .6, .7, .55, .65])
    Gr = np.zeros((12, 3))
    Gr[0:4, 0] = [.3, .5, .6, .4]
    Gr[4:8, 1] = [.5, .35, .45, .55]
    Gr[8:12, 2] = [.4, .5, .3, .45]
    S = np.outer(G, G) + Gr @ Gr.T
    np.fill_diagonal(S, 1)
    u2 = 1 - G ** 2 - (Gr ** 2).sum(1)
    write_csv("bif3", O.exact_sample(S, 1000, 108005), [f"b{j + 1}" for j in range(12)])
    exp["cases"]["bif3"] = {"n": 1000, "k": 12, "groups": 3, "population_general": G.tolist(),
                            "population": {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                                           for k, v in O.hier_stats(G, Gr, S, u2).items()}}
    # ordinal
    base5 = np.array([-1.5, -.5, .4, 1.3])
    lam5 = np.array([.7, .6, .65, .75, .55, .6])
    taus5 = [base5 + d for d in (0, .2, -.2, .1, -.1, .3)]
    X = write_csv("ord5", ordinal_data(lam5, taus5, 4000, 108006), [f"o{j + 1}" for j in range(6)], ints=True)
    c = ordinal_case(X, [5] * 6)
    c["population_green_yang"] = gy_population(lam5, taus5)
    c["simulated_green_yang"], c["simulated_green_yang_mcse"] = gy_simulated(lam5, taus5, 200000, 108016)
    exp["cases"]["ord5"] = c
    lam4 = np.array([.6, .7, .5, .65, .7])
    taus4 = [np.array([-1.0, 0.0, 1.0]) + d for d in (0, .2, -.2, .1, -.1)]
    X = write_csv("ord4", ordinal_data(lam4, taus4, 3000, 108007), [f"p{j + 1}" for j in range(5)], ints=True)
    exp["cases"]["ord4"] = ordinal_case(X, [4] * 5)
    taub = [np.array([t]) for t in (-.8, -.3, 0, .4, .9)]
    X = write_csv("bin5", ordinal_data(lam4, taub, 3000, 108008) - 1, [f"d{j + 1}" for j in range(5)], ints=True)
    exp["cases"]["bin5"] = ordinal_case(X + 1, [2] * 5)
    write_csv("sparse", ordinal_data(lam5, taus5, 60, 108009), [f"s{j + 1}" for j in range(6)], ints=True)
    exp["cases"]["sparse"] = {"n": 60, "k": 6}
    (HERE / "expected.json").write_bytes((json.dumps(exp, indent=1, sort_keys=True) + "\n").encode("ascii"))


if __name__ == "__main__":
    main()
