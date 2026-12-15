"""PF125 (v1.6.0, workstream V / J): synthetic data for grouped / time-aware AMD search and validation.

Run: python generate.py  (writes the CSV files next to this script; byte-pinned in README.md, LF line endings).
Seed 125001; numpy PCG64; every draw in the documented order below. Synthetic only.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SEED = 125001


def _write(df: pd.DataFrame, name: str) -> None:
    (HERE / name).write_bytes(df.to_csv(index=False, lineterminator="\n", float_format="%.10g").encode())


def long_gauss(rng: np.random.Generator) -> pd.DataFrame:
    # 40 subjects x 6 occasions (time 0..5); trt subject-level; w time-varying
    n, T = 40, 6
    trt = rng.integers(0, 2, n)
    u0 = rng.normal(0, 1.0, n)
    u1 = rng.normal(0, 0.3, n)
    rows = []
    for i in range(n):
        for t in range(T):
            w = rng.normal(0, 1)
            e = rng.normal(0, 0.7)
            y = 1 + 0.5 * t - 0.05 * t * t + 0.8 * trt[i] + 0.3 * w + u0[i] + u1[i] * t + e
            rows.append((i + 1, t, int(trt[i]), w, y))
    return pd.DataFrame(rows, columns=["subj", "time", "trt", "w", "y"])


def long_count(rng: np.random.Generator) -> pd.DataFrame:
    # 40 subjects x 6 occasions; NB2 counts (theta 3) with a subject random intercept (SD 0.6)
    n, T, theta = 40, 6, 3.0
    trt = rng.integers(0, 2, n)
    u0 = rng.normal(0, 0.6, n)
    rows = []
    for i in range(n):
        for t in range(T):
            mu = np.exp(0.3 + 0.1 * t + 0.4 * trt[i] + u0[i])
            lam = rng.gamma(theta, mu / theta)
            rows.append((i + 1, t, int(trt[i]), int(rng.poisson(lam))))
    return pd.DataFrame(rows, columns=["subj", "time", "trt", "count"])


def clustered_binary(rng: np.random.Generator) -> pd.DataFrame:
    # 50 clusters x 8 rows; logit p = -0.8 + 0.6 x + u (SD 1.2)
    n, m = 50, 8
    u = rng.normal(0, 1.2, n)
    rows = []
    for j in range(n):
        for _ in range(m):
            x = rng.normal(0, 1)
            p = 1 / (1 + np.exp(-(-0.8 + 0.6 * x + u[j])))
            rows.append((j + 1, x, int(rng.random() < p)))
    return pd.DataFrame(rows, columns=["clinic", "x", "event"])


def clustered_ordinal(rng: np.random.Generator) -> pd.DataFrame:
    # 50 clusters x 8 rows; 4 ordered categories, cumulative logit thresholds (-1, 0.3, 1.5), slope 0.7, u SD 1
    n, m = 50, 8
    th = np.array([-1.0, 0.3, 1.5])
    u = rng.normal(0, 1.0, n)
    rows = []
    for j in range(n):
        for _ in range(m):
            x = rng.normal(0, 1)
            eta = 0.7 * x + u[j]
            cum = 1 / (1 + np.exp(-(th - eta)))
            r = rng.random()
            k = int(np.sum(r > cum)) + 1
            rows.append((j + 1, x, k))
    return pd.DataFrame(rows, columns=["clinic", "x", "grade"])


def crossed(rng: np.random.Generator) -> pd.DataFrame:
    # 12 raters x 20 items, fully crossed; y = 2 + 0.5 x + a_rater (SD 0.8) + b_item (SD 1) + e (SD 0.6)
    a = rng.normal(0, 0.8, 12)
    b = rng.normal(0, 1.0, 20)
    rows = []
    for r in range(12):
        for i in range(20):
            x = rng.normal(0, 1)
            rows.append((r + 1, 100 + i + 1, x, 2 + 0.5 * x + a[r] + b[i] + rng.normal(0, 0.6)))
    return pd.DataFrame(rows, columns=["rater", "item", "x", "y"])


def main() -> None:
    rng = np.random.Generator(np.random.PCG64(SEED))
    _write(long_gauss(rng), "long_gauss.csv")
    _write(long_count(rng), "long_count.csv")
    _write(clustered_binary(rng), "clustered_binary.csv")
    _write(clustered_ordinal(rng), "clustered_ordinal.csv")
    _write(crossed(rng), "crossed.csv")


if __name__ == "__main__":
    main()
