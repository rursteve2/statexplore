"""Synthetic data for the v1.5.0 MI workspace tests and the V15-PF15 MI cases (migui). Seeded; no real data.

`mi_frame(seed, n)` columns:
  x      continuous predictor, ~10 % MCAR missing
  g      two groups "a" / "b" (text), complete
  y      continuous outcome 1 + 0.5 x + 0.8 [g = b] + N(0, 1), ~25 % missing, MAR on x
  y2     second measurement of y (paired), y + 0.3 + N(0, 0.5), ~10 % MCAR missing
  ev     binary "no" / "yes", logit P(yes) = -0.3 + 0.9 x + 0.6 [g = b], ~15 % missing, MAR on g
  cnt    count ~ Poisson(expo * exp(0.2 + 0.3 x)), ~15 % MCAR missing
  expo   exposure (complete, positive, 1 / 2 / 3)
Values are rounded to 3 decimals (exact decimal text in the CSV); missing cells are empty.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

MEASURES = {"g": "nominal", "ev": "binary"}


def mi_frame(seed: int = 1555, n: int = 80) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n)
    g = rng.choice(["a", "b"], n)
    gb = (g == "b").astype(float)
    y = 1 + 0.5 * x + 0.8 * gb + rng.normal(0, 1, n)
    y2 = y + 0.3 + rng.normal(0, 0.5, n)
    p = 1 / (1 + np.exp(-(-0.3 + 0.9 * x + 0.6 * gb)))
    ev = np.where(rng.uniform(size=n) < p, "yes", "no").astype(object)
    expo = rng.choice([1.0, 2.0, 3.0], n)
    cnt = rng.poisson(expo * np.exp(0.2 + 0.3 * x)).astype(float)
    df = pd.DataFrame({"x": x.round(3), "g": g, "y": y.round(3), "y2": y2.round(3), "ev": ev, "cnt": cnt,
                       "expo": expo})
    # missingness after the values are fixed (x observed values used for MAR before x gets its own holes)
    p_y = 1 / (1 + np.exp(-(-1.4 + 1.2 * x)))
    df.loc[rng.uniform(size=n) < p_y, "y"] = np.nan
    df.loc[rng.uniform(size=n) < 0.10, "y2"] = np.nan
    df.loc[rng.uniform(size=n) < np.where(g == "b", 0.25, 0.08), "ev"] = None
    df.loc[rng.uniform(size=n) < 0.15, "cnt"] = np.nan
    df.loc[rng.uniform(size=n) < 0.10, "x"] = np.nan
    return df


def write_csv(path: Path, seed: int = 1555, n: int = 80) -> Path:
    df = mi_frame(seed, n)
    path.write_bytes(df.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8"))
    return path


def dataset(tmp: Path, seed: int = 1555, n: int = 80):
    """The frame imported through the production CSV importer, with the declared measures."""
    from statexplore.core.importers import import_file
    from statexplore.core.variables import Measure

    ds = import_file(write_csv(Path(tmp) / f"mi_{seed}_{n}.csv", seed, n))
    for name, m in MEASURES.items():
        ds.set_variable_field(name, "measure", Measure(m))
    return ds
