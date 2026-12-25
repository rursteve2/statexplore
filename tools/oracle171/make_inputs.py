"""Seeded synthetic inputs of the v1.7.1 numerical references (docs/v1.7.1/NUMERICAL_PROTOCOL.md section 1).

The approved fixtures have equal groups (600 / 600), one missing-data pattern and models that fit almost perfectly, so
they cannot show a wrong group weight, a wrong pattern weight or a wrong robust index (CFI = 1, RMSEA = 0 for any
correction). Two files with unequal groups, misfit and non-normality are added; no other synthetic input is used.

* num_fiml.csv: a1-a3, b1-b3, groups A (350) and B (520), skewed factors and errors, a residual covariance and a
  cross-loading that the fitted model omits, one loading / intercept / residual variance that differs in B, and several
  missing patterns (a1 depends on b1: MAR; the others at random). No row is empty and every item pair is observed.
* num_ordinal.csv: six four-category items, groups A (400) and B (650), the same kind of misfit, thresholds of b2, the
  loading of a3 and the residual variance of b3 differ in B.
Protocol extension 1 (three groups, NUMERICAL_PROTOCOL.md section 8):
* num_fiml3.csv: groups A (220), B (300), C (410); num_ordinal3.csv: A (300), B (450), C (600), four categories. Groups A
  and B as above; C has other factor moments and a different a2 intercept / thresholds of a2.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "oracle170"))
from common import write_csv_bytes  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "tests" / "fixtures" / "v171" / "num" / "inputs"
ITEMS = ["a1", "a2", "a3", "b1", "b2", "b3"]


def skew(r, k=6):
    """Standardized sum of k squared normals (skewness sqrt(8 / k))."""
    return (sum(r.gauss(0, 1) ** 2 for _ in range(k)) - k) / math.sqrt(2 * k)


def latent_row(r, g, draw):
    b, c = g == "B", g == "C"
    u, v = draw(r), draw(r)
    fa, fb = u, 0.45 * u + math.sqrt(1 - 0.45 ** 2) * v
    if b:
        fa, fb = 0.3 + 1.15 * fa, -0.2 + 0.9 * fb
    if c:
        fa, fb = -0.25 + 0.85 * fa, 0.35 + 1.2 * fb
    e = [draw(r) for _ in range(6)]
    e[3] = 0.35 * e[0] + math.sqrt(1 - 0.35 ** 2) * e[3]            # omitted residual covariance a1, b1
    lam = [0.80, 0.70, 0.45 if b else 0.65, 0.85, 0.70, 0.60]
    sd = [0.60, 0.70, 0.75, 0.55, 0.70, 1.05 if b else 0.80]
    y = [lam[i] * (fa if i < 3 else fb) + sd[i] * e[i] for i in range(6)]
    y[2] += 0.18 * fb                                               # omitted cross-loading B -> a3
    return y


def continuous():
    r = random.Random(1710601)
    rows = [["id", "group", *ITEMS]]
    for i in range(870):
        g = "A" if i < 350 else "B"
        y = latent_row(r, g, skew)
        y[4] += 0.25 if g == "B" else 0.0
        miss = [r.random() < p for p in (0.05 + (0.30 if y[3] > 0.5 else 0.0), 0.06, 0.10, 0.0, 0.12, 0.08)]
        y = [y[k] + (1.0, 2.0, 0.0, -1.0, 0.5, 3.0)[k] for k in range(6)]
        rows.append([str(i + 1), g, *("" if m else f"{v:.8f}" for v, m in zip(y, miss))])
    return rows


def ordinal():
    r = random.Random(1710902)
    cuts = [(-1.0, 0.1, 1.1), (-0.8, 0.0, 0.9), (-1.2, -0.2, 0.8), (-0.9, 0.2, 1.2), (-0.7, 0.3, 1.0), (-1.1, 0.0, 1.0)]
    cut_b2_group_b = (-0.4, 0.3, 1.5)
    rows = [["id", "group", *ITEMS]]
    for i in range(1050):
        g = "A" if i < 400 else "B"
        y = latent_row(r, g, lambda q: q.gauss(0, 1))
        cs = [cut_b2_group_b if (k == 4 and g == "B") else cuts[k] for k in range(6)]
        rows.append([str(i + 1), g, *(str(1 + sum(v > c for c in cs[k])) for k, v in enumerate(y))])
    return rows


def continuous3():
    r = random.Random(1710603)
    rows = [["id", "group", *ITEMS]]
    for i in range(930):
        g = "A" if i < 220 else "B" if i < 520 else "C"
        y = latent_row(r, g, skew)
        y[4] += 0.25 if g == "B" else 0.0
        y[1] += 0.30 if g == "C" else 0.0
        miss = [r.random() < p for p in (0.05 + (0.30 if y[3] > 0.5 else 0.0), 0.06, 0.10, 0.0, 0.12, 0.08)]
        rows.append([str(i + 1), g, *("" if m else f"{v:.8f}" for v, m in zip(y, miss))])
    return rows


def ordinal3():
    r = random.Random(1710903)
    cuts = [(-1.0, 0.1, 1.1), (-0.8, 0.0, 0.9), (-1.2, -0.2, 0.8), (-0.9, 0.2, 1.2), (-0.7, 0.3, 1.0), (-1.1, 0.0, 1.0)]
    other = {("B", 4): (-0.4, 0.3, 1.5), ("C", 1): (-1.1, -0.4, 0.8)}
    rows = [["id", "group", *ITEMS]]
    for i in range(1350):
        g = "A" if i < 300 else "B" if i < 750 else "C"
        y = latent_row(r, g, lambda q: q.gauss(0, 1))
        rows.append([str(i + 1), g, *(str(1 + sum(v > c for c in other.get((g, k), cuts[k]))) for k, v in enumerate(y))])
    return rows


if __name__ == "__main__":
    import hashlib

    for name, rows in (("num_fiml.csv", continuous()), ("num_ordinal.csv", ordinal()),
                       ("num_fiml3.csv", continuous3()), ("num_ordinal3.csv", ordinal3())):
        p = write_csv_bytes(OUT / name, rows)
        print(hashlib.sha256(p.read_bytes()).hexdigest(), name, len(rows) - 1)
