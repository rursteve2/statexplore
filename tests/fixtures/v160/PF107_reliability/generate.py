"""PF107 (v1.6.0, workstream B): alpha, KR, split-half, item analysis, intervals.

Generator + expected values. Run once with the project's Python (numpy / scipy); it writes the data CSVs and
expected.json next to this file. Expected values come ONLY from tests/v160_rel_oracle.py (numpy / scipy direct
formulas), computed before any application run. Seeds are fixed below; the CSVs are written with 17 significant digits
and "\n" line endings, and the expected values are computed from the values AS WRITTEN (re-read).

Cases
  tau300     multivariate normal, tau-equivalent (lambda = .7, psi = .51), n = 300, k = 6; item 3 has 5 and item 5 has 2
             missing cells (item-specific missingness -> changed-N deletion table)
  cong50     congeneric lambda = (.9, .8, .7, .6, .5, .4), n = 50, k = 6, complete
  rasch300   0/1 items, Rasch-like P = logistic(theta - b), b = linspace(-1.5, 1.5, 8), n = 300, k = 8
  rasch_eq   0/1 items with equal difficulty b = 0, n = 300, k = 6 (KR-21 spread check)
  negcov     k = 3 with negative inter-item covariance (negative alpha), n = 100
  const      k = 4, item 4 constant (= 3), n = 40 (standardized alpha refused, raw reported)
  zerotot    k = 2 with x2 = 10 - x1 (constant total; refusal), n = 20
  unequal5   k = 5 (odd: first/last and odd/even halves unequal), from cong50 items 1-5
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))           # tests/
import v160_rel_oracle as O  # noqa: E402

CONF = 0.95


def write_csv(name: str, X: np.ndarray, cols: list[str]) -> np.ndarray:
    lines = [",".join(cols)]
    for row in X:
        lines.append(",".join("" if np.isnan(v) else repr(float(f"{v:.17g}")) for v in row))
    (HERE / f"{name}.csv").write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    back = np.array([[np.nan if c == "" else float(c) for c in ln.split(",")]
                     for ln in (HERE / f"{name}.csv").read_text().splitlines()[1:]])
    return back


def mvn(lam: np.ndarray, n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    f = rng.normal(size=n)
    return f[:, None] * lam + rng.normal(size=(n, len(lam))) * np.sqrt(1 - lam ** 2)


def describe(X: np.ndarray, first_user: list[int]) -> dict:
    k = X.shape[1]
    out = {"n": int(X.shape[0]), "k": k, "raw_alpha": O.alpha(X), "std_alpha": O.alpha_std(X),
           "item_rest": O.item_rest(X).tolist(), "alpha_if_deleted": O.alpha_if_deleted(X).tolist(),
           "feldt": list(O.feldt(O.alpha(X), X.shape[0], k, CONF)),
           "means": X.mean(0).tolist(), "sds": X.std(0, ddof=1).tolist(),
           "inter_item": np.corrcoef(X, rowvar=False).tolist()}
    halves = {"odd_even": list(range(0, k, 2)), "first_last": list(range(0, (k + 1) // 2)), "user": first_user}
    out["split"] = {name: {"first": [j + 1 for j in a], **O.split_half(X, a)} for name, a in halves.items()}
    return out


def main() -> None:
    exp: dict = {"conf": CONF, "cases": {}}
    # tau300 with item-specific missingness
    X = mvn(np.full(6, 0.7), 300, 107001)
    X[[3, 17, 44, 120, 250], 2] = np.nan
    X[[17, 99], 4] = np.nan
    X = write_csv("tau300", X, [f"t{j + 1}" for j in range(6)])
    cc = X[~np.isnan(X).any(1)]
    d = describe(cc, [0, 1, 5])
    d["n_rows"] = 300
    changed = []
    for j in range(6):
        rest = np.delete(X, j, axis=1)
        rows = ~np.isnan(rest).any(1)
        if rows.sum() != cc.shape[0]:
            changed.append({"item": j + 1, "n": int(rows.sum()), "alpha": O.alpha(rest[rows])})
    d["changed_n"] = changed
    exp["cases"]["tau300"] = d
    # cong50
    X = write_csv("cong50", mvn(np.array([.9, .8, .7, .6, .5, .4]), 50, 107002), [f"c{j + 1}" for j in range(6)])
    exp["cases"]["cong50"] = describe(X, [0, 3, 4])
    # rasch300 / rasch_eq
    for name, b, k, seed in (("rasch300", np.linspace(-1.5, 1.5, 8), 8, 107003), ("rasch_eq", np.zeros(6), 6, 107004)):
        rng = np.random.default_rng(seed)
        th = rng.normal(size=300)
        P = 1 / (1 + np.exp(-(th[:, None] - b)))
        X = write_csv(name, (rng.uniform(size=P.shape) < P).astype(float), [f"q{j + 1}" for j in range(k)])
        p = X.mean(0)
        exp["cases"][name] = {"n": 300, "k": k, "kr20": O.kr20(X), "kr21": O.kr21(X), "raw_alpha": O.alpha(X),
                              "p": p.tolist(), "spread": float(p.max() - p.min()),
                              "feldt": list(O.feldt(O.kr20(X), 300, k, CONF))}
    # negcov
    rng = np.random.default_rng(107005)
    z = rng.normal(size=100)
    X = np.column_stack([z + rng.normal(0, .5, 100), -z + rng.normal(0, .5, 100), rng.normal(0, 1, 100)])
    X = write_csv("negcov", X, ["n1", "n2", "n3"])
    exp["cases"]["negcov"] = {"n": 100, "k": 3, "raw_alpha": O.alpha(X), "std_alpha": O.alpha_std(X),
                              "item_rest": O.item_rest(X).tolist()}
    # const
    rng = np.random.default_rng(107006)
    X = np.column_stack([rng.integers(1, 6, 40), rng.integers(1, 6, 40), rng.integers(1, 6, 40), np.full(40, 3)]).astype(float)
    X[:, 1] = np.clip(X[:, 0] + rng.integers(-1, 2, 40), 1, 5)
    X = write_csv("const", X, ["k1", "k2", "k3", "k4"])
    exp["cases"]["const"] = {"n": 40, "k": 4, "raw_alpha": O.alpha(X)}
    # zerotot
    x1 = np.random.default_rng(107007).integers(0, 11, 20).astype(float)
    write_csv("zerotot", np.column_stack([x1, 10 - x1]), ["z1", "z2"])
    exp["cases"]["zerotot"] = {"n": 20, "k": 2}
    # unequal5: first five items of cong50
    X5 = np.loadtxt(HERE / "cong50.csv", delimiter=",", skiprows=1)[:, :5]
    exp["cases"]["unequal5"] = {"n": 50, "k": 5, "source": "cong50 items c1-c5",
                                "split": {"odd_even": {"first": [1, 3, 5], **O.split_half(X5, [0, 2, 4])},
                                          "first_last": {"first": [1, 2, 3], **O.split_half(X5, [0, 1, 2])}}}
    (HERE / "expected.json").write_bytes((json.dumps(exp, indent=1, sort_keys=True) + "\n").encode("ascii"))


if __name__ == "__main__":
    main()
