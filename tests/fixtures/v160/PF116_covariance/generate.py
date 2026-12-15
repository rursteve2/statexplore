"""PF116 (v1.6.0, workstream F): residual covariance and nonlinear growth synthetic data. Seed 116001. Synthetic only.

balanced.csv   80 subjects x 5 equally spaced occasions (week 0, 2, 4, 6, 8), arm A/B, ~10 % of non-baseline
               visits missing (no subject below 2 visits); residuals from a heterogeneous AR-type covariance
               (SD 1.0, 1.2, 1.4, 1.6, 1.8; correlation 0.6^|lag| + 0.15 shared) plus nothing else.
irregular.csv  60 subjects, 4-7 visits at continuous times in [0, 12] (time 0 always), arm, random intercept
               (SD 1) + continuous-time AR(1) residual (sigma 1, phi 0.7 per time unit).
sparse.csv     40 subjects x occasions 1..6 where occasions 1 and 6 are observed together in 3 subjects and
               occasion 6 in 4 subjects (adverse: l08.resid.us_sparse, l08.resid.sparse_occasion).
asymp.csv      40 subjects, days 0..8: y = (20 + b) + (5 - 20 - b) exp(-exp(-0.7) t) + e, b ~ N(0, 2^2), e ~ N(0, 0.8^2).
logis.csv      40 subjects, days 0..14 step 1: y = (30 + b) / (1 + exp((6 - t) / 1.5)) + e, b ~ N(0, 3^2), e ~ N(0, 1).
Run: python generate.py (writes the CSVs next to this file, LF line endings)."""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def balanced(rng):
    T = np.array([0.0, 2, 4, 6, 8])
    sd = np.array([1.0, 1.2, 1.4, 1.6, 1.8])
    R = 0.85 * 0.6 ** np.abs(np.subtract.outer(np.arange(5), np.arange(5))) + 0.15
    np.fill_diagonal(R, 1.0)
    S = R * np.outer(sd, sd)
    rows = []
    for i in range(80):
        arm = "A" if i % 2 == 0 else "B"
        e = rng.multivariate_normal(np.zeros(5), S)
        keep = np.ones(5, bool)
        for j in range(1, 5):
            keep[j] = rng.uniform() > 0.10
        for j in range(5):
            if keep[j]:
                mu = 20 + 0.8 * T[j] + (0.4 * T[j] if arm == "B" else 0)
                rows.append({"subj": f"C{i + 1:03d}", "arm": arm, "week": T[j], "y": round(float(mu + e[j]), 4)})
    return pd.DataFrame(rows)


def irregular(rng):
    rows = []
    for i in range(60):
        arm = "A" if i % 2 == 0 else "B"
        k = int(rng.integers(4, 8))
        t = np.sort(np.concatenate([[0.0], np.round(rng.uniform(0.2, 12, size=k - 1), 2)]))
        t = np.unique(t)
        S = 0.7 ** np.abs(np.subtract.outer(t, t))
        e = rng.multivariate_normal(np.zeros(len(t)), S)
        b = rng.normal(0, 1)
        for j, tt in enumerate(t):
            mu = 5 + 0.5 * tt + (0.2 * tt if arm == "B" else 0)
            rows.append({"subj": f"R{i + 1:03d}", "arm": arm, "time": float(tt), "y": round(float(mu + b + e[j]), 4)})
    return pd.DataFrame(rows)


def sparse(rng):
    rows = []
    for i in range(40):
        occ = [1, 2, 3, 4, 5]
        if i < 3:
            occ = [1, 2, 3, 4, 5, 6]
        elif i == 3:
            occ = [2, 3, 4, 5, 6]
        for o in occ:
            rows.append({"subj": f"Q{i + 1:03d}", "occasion": float(o), "y": round(float(3 + 0.2 * o + rng.normal()), 4)})
    return pd.DataFrame(rows)


def asymp(rng):
    rows = []
    for i in range(40):
        b = rng.normal(0, 2)
        for t in range(9):
            y = (20 + b) + (5 - 20 - b) * np.exp(-np.exp(-0.7) * t) + rng.normal(0, 0.8)
            rows.append({"plant": f"A{i + 1:02d}", "day": float(t), "height": round(float(y), 4)})
    return pd.DataFrame(rows)


def logis(rng):
    rows = []
    for i in range(40):
        b = rng.normal(0, 3)
        for t in range(15):
            y = (30 + b) / (1 + np.exp((6 - t) / 1.5)) + rng.normal(0, 1)
            rows.append({"unit": f"L{i + 1:02d}", "day": float(t), "size": round(float(y), 4)})
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(116001)
    for name, fn in (("balanced", balanced), ("irregular", irregular), ("sparse", sparse), ("asymp", asymp),
                     ("logis", logis)):
        fn(rng).to_csv(HERE / f"{name}.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
