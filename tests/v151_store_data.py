"""Synthetic data for the v1.5.1 store workstream (SX150-AUD-020..023). Seeded; no real data.

`frame(seed, n, row_id=True)` columns (user names that collide with StatExplore's internal / export metadata names):
  row_id   a legitimate continuous user variable (participant number with a decimal site code), complete
  .imp     continuous auxiliary score, complete
  .id      two groups "a" / "b" (text category), ~10 % MCAR missing
  größe    continuous predictor (Unicode name), ~10 % MCAR missing
  stufe    numeric category codes 1 / 2 / 3 (nominal), ~10 % MCAR missing
  y        continuous outcome 2 + 0.6 größe + 0.7 [.id = b] + 0.2 .imp + N(0, 1), ~25 % missing, MAR on .imp
Values are rounded to 3 decimals (exact decimal text in the CSV); missing cells are empty. `row_id=False` drops the
`row_id` column (the layout a v1.5.0 imputation set could store).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

MEASURES = {".id": "nominal", "stufe": "nominal"}


def frame(seed: int = 15120, n: int = 60, row_id: bool = True) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rid = 1000 + rng.permutation(n) + rng.choice([0.1, 0.2, 0.3], n)
    imp = rng.normal(50, 10, n)
    grp = rng.choice(["a", "b"], n)
    x = rng.normal(0, 1, n)
    y = 2 + 0.6 * x + 0.7 * (grp == "b") + 0.2 * (imp - 50) / 10 + rng.normal(0, 1, n)
    stufe = rng.choice([1.0, 2.0, 3.0], n)
    df = pd.DataFrame({"row_id": rid.round(3), ".imp": imp.round(3), ".id": grp.astype(object), "größe": x.round(3),
                       "stufe": stufe, "y": y.round(3)})
    p_y = 1 / (1 + np.exp(-(-1.2 + 0.08 * (imp - 50))))
    df.loc[rng.uniform(size=n) < p_y, "y"] = np.nan
    df.loc[rng.uniform(size=n) < 0.10, "größe"] = np.nan
    df.loc[rng.uniform(size=n) < 0.10, ".id"] = None
    df.loc[rng.uniform(size=n) < 0.10, "stufe"] = np.nan
    if not row_id:
        df = df.drop(columns="row_id")
    return df


def write_csv(path: Path, seed: int = 15120, n: int = 60, row_id: bool = True) -> Path:
    df = frame(seed, n, row_id)
    path.write_bytes(df.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8"))
    return path


def dataset(path: Path, seed: int = 15120, n: int = 60, row_id: bool = True):
    """The frame imported through the production CSV importer, with the declared measures."""
    from statexplore.core.importers import import_file
    from statexplore.core.variables import Measure

    ds = import_file(write_csv(Path(path), seed, n, row_id))
    for name, m in MEASURES.items():
        ds.set_variable_field(name, "measure", Measure(m))
    return ds
