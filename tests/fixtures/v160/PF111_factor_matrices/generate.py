"""PF111 synthetic datasets (workstream D: matrices, PCA, extraction, KMO / Bartlett).

Deterministic: numpy default_rng with the per-dataset seeds in SEEDS. CSV: header of item names, one row per case
(1-based row order = row id), values rounded to 6 decimals ("" = missing), "\\n" line endings (write_bytes).
Run from the repository root:  python tests/fixtures/v160/PF111_factor_matrices/generate.py
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SEEDS = {"cont12": 111001, "cont24": 111002, "rankdef": 111003, "const": 111004, "ord8": 111005, "bin6": 111006,
         "mixed": 111007, "sparse": 111008, "pairwise_npd": 111009, "heywood": 111010, "null8": 111011,
         "tiny5": 111012}


def fmt(v: float) -> str:
    if np.isnan(v):
        return ""
    s = f"{v:.6f}"
    return "0.000000" if s == "-0.000000" else s


def write(name: str, cols: list[str], X: np.ndarray, integer: bool = False) -> None:
    lines = [",".join(cols)]
    for row in X:
        lines.append(",".join(("" if np.isnan(v) else str(int(v))) if integer else fmt(v) for v in row))
    (HERE / f"{name}.csv").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def names(p: int, prefix: str = "i") -> list[str]:
    return [f"{prefix}{j + 1:02d}" for j in range(p)]


def common(rng, n, L, Phi):
    p, m = L.shape
    F = rng.multivariate_normal(np.zeros(m), Phi, size=n)
    psi = 1 - np.diag(L @ Phi @ L.T)
    assert np.all(psi > 0)
    return F @ L.T + rng.standard_normal((n, p)) * np.sqrt(psi)


def cont12():
    rng = np.random.default_rng(SEEDS["cont12"])
    L = np.zeros((12, 3))
    L[0:4, 0] = [.8, .7, .6, .5]
    L[4:8, 1] = [.75, .65, .6, .55]
    L[8:12, 2] = [.7, .65, .6, .5]
    L[3, 1] = .25          # cross-loadings
    L[7, 2] = .20
    Phi = np.array([[1, .30, .20], [.30, 1, .25], [.20, .25, 1]])
    Y = common(rng, 500, L, Phi)
    mu = np.linspace(10, 32, 12)
    sd = 1 + 0.25 * np.arange(12)
    X = mu + sd * Y
    X = np.round(X, 6)
    cells = rng.choice(500 * 12, size=10, replace=False)
    for c in cells:
        X[c // 12, c % 12] = np.nan
    write("cont12", names(12), X)
    return {"Lambda": L.tolist(), "Phi": Phi.tolist(), "means": mu.tolist(), "sds": sd.tolist(),
            "missing_cells_0based": [[int(c // 12), int(c % 12)] for c in sorted(cells)]}


def cont24():
    rng = np.random.default_rng(SEEDS["cont24"])
    L = np.zeros((24, 4))
    base = [.8, .75, .7, .65, .6, .5]
    for f in range(4):
        L[6 * f:6 * f + 6, f] = base
    X = np.round(common(rng, 800, L, np.eye(4)) * 2 + 5, 6)
    write("cont24", names(24), X)
    return {"Lambda": L.tolist()}


def rankdef():
    rng = np.random.default_rng(SEEDS["rankdef"])
    L = np.array([[.7], [.6], [.5], [.6], [.4]])
    Y = np.round(common(rng, 200, L, np.eye(1)), 3)
    x6 = np.round(Y[:, 0] + Y[:, 1], 3)
    write("rankdef", names(6), np.column_stack([Y, x6]))
    return {"rule": "i06 = i01 + i02 (3-decimal values)"}


def const():
    rng = np.random.default_rng(SEEDS["const"])
    Y = np.round(common(rng, 100, np.array([[.7], [.6], [.5], [.6]]), np.eye(1)), 6)
    write("const", names(5), np.column_stack([Y, np.full(100, 3.0)]))
    return {"constant": "i05 = 3"}


def discretize(Z, cuts):
    return 1 + np.sum(Z[:, :, None] > np.asarray(cuts)[None, :, :], axis=2)


def no_empty(Xo):
    p = Xo.shape[1]
    for i, j in itertools.combinations(range(p), 2):
        ci, cj = np.unique(Xo[:, i]), np.unique(Xo[:, j])
        for a in ci:
            for b in cj:
                if not np.any((Xo[:, i] == a) & (Xo[:, j] == b)):
                    return False
    return True


def ord8():
    rng = np.random.default_rng(SEEDS["ord8"])
    L = np.zeros((8, 2))
    L[0:4, 0] = [.7, .65, .6, .55]
    L[4:8, 1] = [.7, .6, .55, .5]
    Z = common(rng, 600, L, np.array([[1, .3], [.3, 1]]))
    shift = np.linspace(-0.25, 0.25, 8)
    cuts = np.array([[-1.0, -0.3, 0.3, 1.0]] * 8) + shift[:, None]
    X = discretize(Z, cuts).astype(float)
    assert all(len(np.unique(X[:, j])) == 5 for j in range(8)), "unobserved category"
    assert no_empty(X), "empty bivariate cell in ord8"
    write("ord8", names(8), X, integer=True)
    return {"Lambda": L.tolist(), "Phi_offdiag": .3, "cuts": cuts.tolist()}


def bin6():
    rng = np.random.default_rng(SEEDS["bin6"])
    L = np.array([[.8], [.75], [.7], [.65], [.6], [.5]])
    Z = common(rng, 800, L, np.eye(1))
    cuts = np.array([-1.0, -0.5, 0.0, 0.3, 0.6, 1.0])
    X = (Z > cuts).astype(float)
    assert no_empty(X)
    write("bin6", names(6), X, integer=True)
    return {"Lambda": L.ravel().tolist(), "cuts": cuts.tolist()}


def mixed():
    rng = np.random.default_rng(SEEDS["mixed"])
    L = np.array([[.7], [.65], [.6], [.7], [.65], [.6]])
    Z = common(rng, 500, L, np.eye(1))
    cuts = np.array([[-0.8, 0.0, 0.8]] * 3)
    O = discretize(Z[:, 3:], cuts).astype(float)
    assert no_empty(O)
    C = np.round(Z[:, :3] * 3 + 50, 6)
    lines = ["c1,c2,c3,o1,o2,o3"] + [",".join([fmt(v) for v in C[i]] + [str(int(v)) for v in O[i]])
                                     for i in range(500)]
    (HERE / "mixed.csv").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return {"Lambda": L.ravel().tolist(), "cuts": cuts.tolist()}


def sparse():
    rng = np.random.default_rng(SEEDS["sparse"])
    Z = common(rng, 40, np.array([[.9], [.9], [.85], [.85]]), np.eye(1))
    X = discretize(Z, np.array([[-1.0, 0.0, 1.0]] * 4)).astype(float)
    assert not no_empty(X), "sparse dataset must have an empty bivariate cell"
    write("sparse", names(4), X, integer=True)
    return {"note": "n = 40, 4 categories, strong correlation: empty bivariate cells by design"}


def pairwise_npd():
    rng = np.random.default_rng(SEEDS["pairwise_npd"])
    X = np.full((90, 3), np.nan)

    def pair(r):
        return rng.multivariate_normal([0, 0], [[1, r], [r, 1]], size=30)
    X[0:30, [0, 1]] = pair(.9)
    X[30:60, [0, 2]] = pair(.9)
    X[60:90, [1, 2]] = pair(-.9)
    write("pairwise_npd", names(3), np.round(X, 6))
    return {"design": "rows 1-30 observe (i01,i02) r=.9; 31-60 (i01,i03) r=.9; 61-90 (i02,i03) r=-.9"}


def heywood():
    rng = np.random.default_rng(SEEDS["heywood"])
    L = np.zeros((6, 2))
    L[0:2, 1] = [0.99995, .70]            # i01: true uniqueness 1e-4 (near-perfect indicator of factor 2)
    L[2:6, 0] = [.7, .65, .6, .55]
    X = np.round(common(rng, 150, L, np.array([[1, .3], [.3, 1]])), 6)
    write("heywood", names(6), X)
    return {"Lambda": L.tolist(), "Phi_offdiag": .3}


def null8():
    rng = np.random.default_rng(SEEDS["null8"])
    write("null8", names(8), np.round(rng.standard_normal((300, 8)), 6))
    return {"design": "independent standard normals"}


def tiny5():
    rng = np.random.default_rng(SEEDS["tiny5"])
    write("tiny5", names(5), np.round(common(rng, 40, np.array([[.7], [.65], [.6], [.55], [.5]]), np.eye(1)), 6))
    return {"design": "one factor, loadings .7-.5"}


def corr12_matrix():
    import sys
    sys.path.insert(0, str(HERE.parents[2]))
    import v160_efa_oracle as O

    _, X = O.read_csv(HERE / "cont12.csv")
    _, Xc = O.listwise(X)
    R = O.cor(Xc)
    lines = [",".join(names(12))] + [",".join(f"{v:.17g}" for v in row) for row in R]
    (HERE / "corr12_matrix.csv").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return {"source": "Pearson listwise correlation matrix of cont12", "n_obs": int(Xc.shape[0])}


if __name__ == "__main__":
    truth = {}
    for f in (cont12, cont24, rankdef, const, ord8, bin6, mixed, sparse, pairwise_npd, heywood, null8, tiny5,
              corr12_matrix):
        truth[f.__name__] = f()
    (HERE / "generating_truth.json").write_bytes((json.dumps({"seeds": SEEDS, "truth": truth}, indent=1) + "\n")
                                                 .encode("utf-8"))
    print("ok")
