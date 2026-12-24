"""Synthetic inputs of kit case S170 (SX-ACC-1.7.0-1), regenerated in the application that runs the kit.

The frozen kit has no tests tree, so every input is rebuilt here from its documented generator and checked byte for
byte against the SHA-256 pinned in s170_data.INPUT_SHA256 before any comparison is made:
  * the owner's delivered synthetic controls (handoff fixtures/generate.py, seed 170018: population_cov.csv,
    continuous.csv, ordinal.csv, ordinal_shift.csv, missing.csv, paths.csv) - a line-for-line port of generate.py;
  * the oracle-generated inputs of tools/oracle170 (case_b06_b08.py: b06_heywood / b06_underidentified / b06_nonpd /
    b08_second_order / b08_cross_loading / b08_residual_cov; case_c06_d04.py: c06_parallel / c06_serial /
    d04_groups) - the same Python `random.Random(seed).gauss` streams, NumPy linear algebra where the oracle used it,
    values rounded to 8 decimals, LF CSV.
Nothing here imports the code under test.
"""
from __future__ import annotations

import csv
import io
import math
import random
from fractions import Fraction

LOAD = [.8, .7, .6, .85, .75, .65]
LABELS = ["a1", "a2", "a3", "b1", "b2", "b3"]


def _csv(rows) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


# ---- the owner's generate.py (seed 170018) ---------------------------------------------------------------------------

def delivered() -> dict[str, bytes]:
    rng = random.Random(170018)
    load, labels = LOAD, LABELS
    cov = [[1 if i == j else round(x * y * (1 if i // 3 == j // 3 else .4), 8) for j, y in enumerate(load)]
           for i, x in enumerate(load)]
    out = {"population_cov.csv": _csv([["item"] + labels] + [[k] + r for k, r in zip(labels, cov)])}
    header = ["id", "group"] + labels
    continuous, ordinal, shifted = [header], [header], [header]

    def z():
        return rng.gauss(0, 1)

    def cat(v):
        return 1 + sum(v > t for t in [-1, -.3, .3, 1])

    for n in range(1200):
        a = z()
        b = .4 * a + math.sqrt(.84) * z()
        x = [round(k * (a if j < 3 else b) + math.sqrt(1 - k * k) * z(), 8) for j, k in enumerate(load)]
        group = "A" if n < 600 else "B"
        key = [n + 1, group]
        continuous.append(key + x)
        ordinal.append(key + list(map(cat, x)))
        shifted.append(key + [cat(v + (.8 if group == "B" and j == 1 else 0)) for j, v in enumerate(x)])
    out["continuous.csv"], out["ordinal.csv"], out["ordinal_shift.csv"] = _csv(continuous), _csv(ordinal), _csv(shifted)
    missing = [r.copy() for r in continuous]
    for n in range(10, 1201, 10):
        missing[n][2] = ""
    out["missing.csv"] = _csv(missing)
    rows = [["id", "x", "m", "y"]]
    for n in range(80):
        x, u, v = [1 if n & k else -1 for k in [1, 2, 4]]
        m = .5 * x + u
        rows.append([n + 1, x, m, round(.1 * x + .4 * m + v, 8)])
    out["paths.csv"] = _csv(rows)
    return out


# ---- tools/oracle170/case_b06_b08.py ----------------------------------------------------------------------------------

def _gauss_matrix(seed, n, p):
    import numpy as np

    rng = random.Random(seed)
    return np.array([[rng.gauss(0, 1) for _ in range(p)] for _ in range(n)])


def _exact_moment(seed, n, target):
    import numpy as np

    Z = _gauss_matrix(seed, n, target.shape[0])
    Z = Z - Z.mean(0)
    C = Z.T @ Z / n
    Z = Z @ np.linalg.inv(np.linalg.cholesky(C)).T
    return Z @ np.linalg.cholesky(target).T


def _rows_of(names, X):
    rows = [["id"] + names]
    for i, r in enumerate(X):
        rows.append([i + 1] + [round(float(v), 8) for v in r])
    return rows


def _gen_model(seed, n, L, Phi, Theta):
    import numpy as np

    rng = random.Random(seed)
    cP, cT = np.linalg.cholesky(Phi), np.linalg.cholesky(Theta)
    out = []
    for _ in range(n):
        eta = cP @ np.array([rng.gauss(0, 1) for _ in range(Phi.shape[0])])
        e = cT @ np.array([rng.gauss(0, 1) for _ in range(Theta.shape[0])])
        out.append(L @ eta + e)
    return np.array(out)


def oracle_b06_b08() -> dict[str, bytes]:
    import numpy as np

    out = {}
    T = np.array([[1, .8, .8], [.8, 1, .5], [.8, .5, 1]])
    out["b06_heywood.csv"] = _csv(_rows_of(["x1", "x2", "x3"], _exact_moment(170661, 300, T)))
    Z = _gauss_matrix(170662, 300, 3)
    U = np.column_stack([0.7 * Z[:, 0] + math.sqrt(.51) * Z[:, 1], 0.6 * Z[:, 0] + math.sqrt(.64) * Z[:, 2]])
    out["b06_underidentified.csv"] = _csv(_rows_of(["u1", "u2"], U))
    Z = _gauss_matrix(170663, 300, 3)
    rows = [["id", "v1", "v2", "v3", "v4"]]
    for i, r in enumerate(Z):
        v1, v2, v3 = (round(float(x), 8) for x in r)
        v4 = Fraction(str(v1)) + Fraction(str(v2))
        rows.append([i + 1, v1, v2, v3, f"{float(v4):.8f}".rstrip("0").rstrip(".")])
    out["b06_nonpd.csv"] = _csv(rows)
    lam = [.8, .7, .6]
    L = np.zeros((9, 3))
    for f in range(3):
        L[3 * f:3 * f + 3, f] = lam
    gam = np.array([.7, .6, .5])
    PhiF = np.outer(gam, gam) + np.diag(1 - gam ** 2)
    so = ["p1", "p2", "p3", "q1", "q2", "q3", "r1", "r2", "r3"]
    out["b08_second_order.csv"] = _csv(_rows_of(so, _gen_model(170681, 500, L, PhiF, 0.5 * np.eye(9))))
    L2 = np.zeros((6, 2))
    L2[:3, 0] = lam
    L2[3:, 1] = lam
    Phi2 = np.array([[1, .3], [.3, 1]])
    Lc = L2.copy()
    Lc[2, 1] = .3
    out["b08_cross_loading.csv"] = _csv(_rows_of(LABELS, _gen_model(170682, 500, Lc, Phi2, 0.5 * np.eye(6))))
    Th = 0.5 * np.eye(6)
    Th[1, 4] = Th[4, 1] = .2
    out["b08_residual_cov.csv"] = _csv(_rows_of(LABELS, _gen_model(170683, 500, L2, Phi2, Th)))
    return out


# ---- tools/oracle170/case_c06_d04.py ----------------------------------------------------------------------------------

_LOAD3 = (0.8, 0.7, 0.6)


def _indicators(rng, eta):
    return [round(lv * eta + math.sqrt(0.5) * rng.gauss(0, 1), 8) for lv in _LOAD3]


def _mediation(seed, serial, n=500):
    rng = random.Random(seed)
    rows = [["id", "x1", "x2", "x3", "m1", "m2", "m3", "w1", "w2", "w3", "y1", "y2", "y3"]]
    sd = math.sqrt(0.6)
    for i in range(n):
        X = rng.gauss(0, 1)
        M1 = 0.5 * X + sd * rng.gauss(0, 1)
        if serial:
            M2 = 0.4 * M1 + 0.2 * X + sd * rng.gauss(0, 1)
            Y = 0.3 * M1 + 0.4 * M2 + 0.1 * X + sd * rng.gauss(0, 1)
        else:
            M2 = 0.4 * X + sd * rng.gauss(0, 1)
            Y = 0.4 * M1 + 0.3 * M2 + 0.1 * X + sd * rng.gauss(0, 1)
        rows.append([i + 1] + _indicators(rng, X) + _indicators(rng, M1) + _indicators(rng, M2) + _indicators(rng, Y))
    return rows


def _groups(seed, n=400):
    rng = random.Random(seed)
    rows = [["id", "group", "x1", "x2", "x3", "y1", "y2", "y3"]]
    sd = math.sqrt(0.6)
    k = 0
    for g, beta in (("A", 0.5), ("B", 0.2)):
        for _i in range(n):
            X = rng.gauss(0, 1)
            Y = beta * X + sd * rng.gauss(0, 1)
            k += 1
            rows.append([k, g] + _indicators(rng, X) + _indicators(rng, Y))
    return rows


def oracle_c06_d04() -> dict[str, bytes]:
    return {"c06_parallel.csv": _csv(_mediation(170601, False)), "c06_serial.csv": _csv(_mediation(170602, True)),
            "d04_groups.csv": _csv(_groups(170604))}


def all_inputs() -> dict[str, bytes]:
    return {**delivered(), **oracle_b06_b08(), **oracle_c06_d04()}
