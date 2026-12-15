"""PF115 (v1.6.0, workstream F): within-between and growth synthetic data. Seed 115001. Synthetic only.

wb.csv      50 persons, unbalanced 2-12 observations, opposite-sign within (+0.6) and between (-0.8) effects of x,
            level-2 z (constant within person), zbad (= z, but varying within 3 persons: adverse), visit 1..n_i,
            y missing on ~3 % of rows (means over all rows with x; the model analyses fewer rows), binary ybin.
growth.csv  60 subjects, arm A/B, irregular schedules: 4-8 visits at half-week times in [0, 10] (time 0 always),
            true mean piecewise (slope 1.2 before week 4, 0.4 after), arm B slope -0.3, random intercept + slope.
growth_dup.csv  growth.csv with one (subject, time) row duplicated (adverse: l07.duplicate_time).
Run: python generate.py (writes the CSVs next to this file, LF line endings)."""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def wb(rng):
    rows = []
    for i in range(50):
        n = int(rng.integers(2, 13))
        m = rng.normal(0, 1.5)
        z = round(float(rng.normal(0, 1)), 3)
        u = rng.normal(0, 0.8)
        ub = rng.normal(0, 0.7)
        for v in range(1, n + 1):
            x = m + rng.normal(0, 1)
            y = 2 + 0.6 * (x - m) - 0.8 * m + 0.5 * z + u + rng.normal(0, 1)
            eta = -0.3 + 0.5 * (x - m) - 0.4 * m + ub
            ybin = int(rng.uniform() < 1 / (1 + np.exp(-eta)))
            rows.append({"pid": f"P{i + 1:03d}", "visit": v, "x": round(float(x), 4), "y": round(float(y), 4),
                         "ybin": ybin, "z": z, "zbad": z})
    d = pd.DataFrame(rows)
    miss = rng.choice(len(d), size=int(round(0.03 * len(d))), replace=False)
    d.loc[miss, "y"] = np.nan
    for pid in ("P004", "P017", "P033"):           # zbad varies within these persons
        idx = d.index[d.pid == pid]
        d.loc[idx[-1], "zbad"] = d.loc[idx[-1], "zbad"] + 0.5
    return d


def growth(rng):
    rows = []
    grid = np.arange(0.5, 10.01, 0.5)
    for i in range(60):
        arm = "A" if i % 2 == 0 else "B"
        k = int(rng.integers(4, 9))
        ts = np.sort(np.concatenate([[0.0], rng.choice(grid, size=k - 1, replace=False)]))
        b0, b1 = rng.multivariate_normal([0, 0], [[1.5 ** 2, -0.3 * 1.5 * 0.15], [-0.3 * 1.5 * 0.15, 0.15 ** 2]])
        for t in ts:
            mu = 10 + 1.2 * min(t, 4) + 0.4 * max(t - 4, 0) + (0.5 - 0.3 * t if arm == "B" else 0)
            y = mu + b0 + b1 * t + rng.normal(0, 1)
            rows.append({"sid": f"S{i + 1:03d}", "arm": arm, "week": float(t), "score": round(float(y), 4)})
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(115001)
    w = wb(rng)
    g = growth(rng)
    w.to_csv(HERE / "wb.csv", index=False, lineterminator="\n")
    g.to_csv(HERE / "growth.csv", index=False, lineterminator="\n")
    dup = pd.concat([g, g.iloc[[7]]], ignore_index=True)
    dup.loc[len(dup) - 1, "score"] = dup.loc[len(dup) - 1, "score"] + 0.25
    dup.to_csv(HERE / "growth_dup.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
