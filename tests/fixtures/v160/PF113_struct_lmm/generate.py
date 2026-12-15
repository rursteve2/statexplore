"""PF113 - structured builder, nested / crossed / multi-slope Gaussian LMM (v1.6.0 workstream E).

Synthetic data only. Run with the project venv: python generate.py  (writes the CSVs next to this file).
Generators, seeds and true parameters are fixed here; expected.json is produced by expected.py (independent numpy
oracle, no statexplore import) and reference.R (native lme4 / lmerTest / pbkrtest in a separate R session).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SEED = 113001


def nested(rng: np.random.Generator) -> pd.DataFrame:
    """12 sites x 15 persons with LOCAL person IDs 1..15 reused in every site, 4 visits each (some dropped)."""
    rows = []
    for s in range(1, 13):
        us = rng.normal(0, 0.8)
        w = rng.normal()                         # site-level covariate (constant within site)
        for p in range(1, 16):
            up = rng.normal(0, 0.6)
            for v in range(4):
                if rng.random() < 0.1:
                    continue
                x = rng.normal()
                rows.append(dict(site=s, person=p, x=round(x, 6), w=round(w, 6),
                                 y=round(1.0 + 0.5 * x + 0.3 * w + us + up + rng.normal(0, 1.0), 6)))
    return pd.DataFrame(rows)


def crossed(rng: np.random.Generator) -> pd.DataFrame:
    """30 raters x 25 items, about 60 % of the cells observed (connected), random effects for both."""
    ur, ui = rng.normal(0, 0.7, 30), rng.normal(0, 0.5, 25)
    rows = []
    for r in range(30):
        for i in range(25):
            if rng.random() < 0.4:
                continue
            x = rng.normal()
            rows.append(dict(rater=r + 1, item=i + 1, x=round(x, 6),
                             y=round(2.0 + 0.3 * x + ur[r] + ui[i] + rng.normal(0, 1.0), 6)))
    return pd.DataFrame(rows)


def slopes(rng: np.random.Generator) -> pd.DataFrame:
    """40 groups x 8 obs; correlated random intercept + slope on x1 (G = [[1, .3], [.3, .25]]); second factor
    'clinic' (10 levels, crossed with group) with a random slope on x2."""
    G = np.array([[1.0, 0.3], [0.3, 0.25]])
    Gc = np.array([[0.4, 0.0], [0.0, 0.16]])
    ug = rng.multivariate_normal([0, 0], G, 40)
    uc = rng.multivariate_normal([0, 0], Gc, 10)
    rows = []
    for g in range(40):
        for _ in range(8):
            c = int(rng.integers(0, 10))
            x1, x2 = rng.normal(), rng.normal()
            y = 0.5 + 1.0 * x1 - 0.5 * x2 + ug[g, 0] + ug[g, 1] * x1 + uc[c, 0] + uc[c, 1] * x2 + rng.normal(0, 0.8)
            rows.append(dict(group=g + 1, clinic=c + 1, x1=round(x1, 6), x2=round(x2, 6), y=round(y, 6)))
    return pd.DataFrame(rows)


def singular(rng: np.random.Generator) -> pd.DataFrame:
    """8 groups x 10 obs with NO between-group variance (boundary)."""
    rows = []
    for g in range(8):
        for _ in range(10):
            x = rng.normal()
            rows.append(dict(g=g + 1, x=round(x, 6), y=round(0.2 + 0.4 * x + rng.normal(0, 1.0), 6)))
    return pd.DataFrame(rows)


def rankdef(rng: np.random.Generator) -> pd.DataFrame:
    """x3 = x1 + x2 exactly: a rank-deficient fixed design."""
    rows = []
    for g in range(20):
        u = rng.normal(0, 0.7)
        for _ in range(6):
            x1, x2 = round(rng.normal(), 6), round(rng.normal(), 6)
            rows.append(dict(g=g + 1, x1=x1, x2=x2, x3=round(x1 + x2, 6),
                             y=round(1 + x1 - x2 + u + rng.normal(0, 1.0), 6)))
    return pd.DataFrame(rows)


def disconnected(rng: np.random.Generator) -> pd.DataFrame:
    """Two separate blocks of raters x items (raters 1-10 only rate items 1-8, raters 11-20 only items 9-16)."""
    rows = []
    for blk in range(2):
        for r in range(10):
            for i in range(8):
                rows.append(dict(rater=blk * 10 + r + 1, item=blk * 8 + i + 1, y=round(rng.normal(), 6)))
    return pd.DataFrame(rows)


def main() -> None:
    rng = np.random.default_rng(SEED)
    for name, fn in (("nested", nested), ("crossed", crossed), ("slopes", slopes), ("singular", singular),
                     ("rankdef", rankdef), ("disconnected", disconnected)):
        df = fn(rng)
        (HERE / f"{name}.csv").write_bytes(df.to_csv(index=False, lineterminator="\n").encode())


if __name__ == "__main__":
    main()
