"""PF126 (v1.6.0, workstream V / J): held-out perturbation data for training-only preprocessing / MI.

Run: python generate.py  (writes base.csv, perturbed_y.csv, perturbed_x.csv next to this script; LF line endings).
Seed 126001; numpy PCG64. Synthetic only.

base.csv: 30 subjects x 5 occasions (time 0..4); items q1..q4 (one-factor, loadings 0.8 0.7 0.6 0.5); x1 continuous
with ~20 % missing (MAR on x2); x2 continuous complete; grp 3-level categorical (codes 1..3) with ~15 % missing;
y = 0.5 + 0.4 x1 + 0.3 x2 + 0.6 f + 0.2 time + u (SD 0.8) + e (SD 0.6), f = the latent factor.
The perturbed files change ONLY rows of the subjects listed in perturb_subjects.txt (the held-out units of PF126's
declared partition: seed 126, K = 5, fold 1, see README.md): perturbed_y.csv adds 50 to y; perturbed_x.csv replaces
observed x1 / x2 / q1..q4 by 100 + 10 x (missingness pattern unchanged) and sets every observed grp to 3.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SEED = 126001
PART_SEED, K, FOLD = 126, 5, 1


def _write(df: pd.DataFrame, name: str) -> None:
    (HERE / name).write_bytes(df.to_csv(index=False, lineterminator="\n", float_format="%.10g").encode())


def base(rng: np.random.Generator) -> pd.DataFrame:
    n, T = 30, 5
    u = rng.normal(0, 0.8, n)
    lam = np.array([0.8, 0.7, 0.6, 0.5])
    rows = []
    for i in range(n):
        for t in range(T):
            f = rng.normal(0, 1)
            q = lam * f + rng.normal(0, 1, 4) * np.sqrt(1 - lam ** 2)
            x2 = rng.normal(0, 1)
            x1 = 0.5 * x2 + rng.normal(0, 1)
            grp = int(rng.integers(1, 4))
            y = 0.5 + 0.4 * x1 + 0.3 * x2 + 0.6 * f + 0.2 * t + u[i] + rng.normal(0, 0.6)
            miss1 = rng.random() < (0.1 if x2 < 0 else 0.3)
            missg = rng.random() < 0.15
            rows.append((i + 1, t, *q, None if miss1 else x1, x2, None if missg else grp, y))
    return pd.DataFrame(rows, columns=["subj", "time", "q1", "q2", "q3", "q4", "x1", "x2", "grp", "y"])


def heldout_subjects(subjects: list[int]) -> list[int]:
    """Fold FOLD of the declared K-fold unit partition (documented algorithm, README): units = sorted str keys,
    perm = PCG64([seed, 1]).permutation(n), fold = position % K + 1."""
    units = sorted(str(s) for s in subjects)
    perm = np.random.Generator(np.random.PCG64([PART_SEED, 1])).permutation(len(units))
    fold = {units[i]: (r % K) + 1 for r, i in enumerate(perm)}
    return sorted(int(u) for u, f in fold.items() if f == FOLD)


def main() -> None:
    rng = np.random.Generator(np.random.PCG64(SEED))
    d = base(rng)
    _write(d, "base.csv")
    held = heldout_subjects(sorted(d["subj"].unique().tolist()))
    (HERE / "perturb_subjects.txt").write_bytes((" ".join(map(str, held)) + "\n").encode())
    m = d["subj"].isin(held)
    py = d.copy()
    py.loc[m, "y"] = py.loc[m, "y"] + 50
    _write(py, "perturbed_y.csv")
    px = d.copy()
    for c in ("x1", "x2", "q1", "q2", "q3", "q4"):
        px.loc[m & px[c].notna(), c] = 100 + 10 * px.loc[m & px[c].notna(), c]
    px.loc[m & px["grp"].notna(), "grp"] = 3
    _write(px, "perturbed_x.csv")


if __name__ == "__main__":
    main()
