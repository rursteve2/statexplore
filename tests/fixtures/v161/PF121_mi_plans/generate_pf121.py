"""PF121 generator (questionnaire / multilevel MI plans, I01-I03): synthetic data + the native replay inputs.

The three data generators are copied VERBATIM (numpy PCG64, seeds 121001 / 121101 / 121201) from the v1.6.0 source
tests that pinned them: tests/test_v160_mi_pmm.py::_frame("tail") (I01, PF121 part A), tests/test_v160_mi_multilevel.py
::frame (I03, part B) and tests/test_v160_mi_items.py::_data (I02, part C). No statexplore import.

Writes, next to this script (LF line endings):
- data_i01.csv, data_i03.csv, data_i02.csv: the generated data (decimal text, empty = missing), human readable;
- native_i01/, native_i03/, native_i02/: `data.csv` + `where.csv`, the input encoding of the native mice replay
  (variables in the declared order, column names v001.. = the variable's position in the generated data; numeric
  cells as exact binary hex `float.hex()`, categorical cells as 1-based positions of the declared levels, missing
  cells empty; where.csv: one 0/1 column per imputed variable in the declared visit order).
Run: python -I generate_pf121.py [out dir]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


# ---- I01 (tests/test_v160_mi_pmm.py::_frame, verbatim) ----------------------------------------------------------------
def _frame(kind: str, seed: int = 121001, n: int = 300) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    z = rng.integers(0, 2, n).astype(float)
    y = 1 + 0.8 * x + 0.5 * z + rng.normal(size=n)
    if kind == "tail":
        miss = (x > np.quantile(x, 0.75)) & (rng.uniform(size=n) < 0.8)
    else:
        miss = rng.uniform(size=n) < 0.25
    y[miss] = np.nan
    return pd.DataFrame({"x": x.round(6), "z": z, "y": y.round(6)})


# ---- I03 (tests/test_v160_mi_multilevel.py::frame, verbatim) ----------------------------------------------------------
def frame(seed: int = 121101, J: int = 30, n_j: int = 10) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    clinic = np.repeat(np.arange(1, J + 1), n_j)
    u = rng.normal(0, 0.7, J)[clinic - 1]
    w = rng.normal(0, 1, J)[clinic - 1]                       # level-2 covariate (constant within clinic)
    x = rng.normal(size=J * n_j)
    y = 1 + 0.5 * x + 0.4 * w + u + rng.normal(size=J * n_j)
    b = (rng.uniform(size=J * n_j) < 1 / (1 + np.exp(-(-0.2 + 0.8 * x + u)))).astype(float)
    df = pd.DataFrame({"clinic": clinic.astype(float), "x": x.round(6), "w": w.round(6), "y": y.round(6), "b": b,
                       "grade": rng.integers(1, 4, J * n_j).astype(float)})
    df.loc[rng.uniform(size=len(df)) < 1 / (1 + np.exp(-(-1.5 + 0.8 * df.x))), "y"] = np.nan
    df.loc[rng.uniform(size=len(df)) < 0.15, "b"] = np.nan
    gone = rng.choice(np.arange(1, J + 1), 6, replace=False)  # whole clinics without the level-2 value
    df.loc[df.clinic.isin(gone), "w"] = np.nan
    df.loc[rng.uniform(size=len(df)) < 0.1, "grade"] = np.nan
    return df


# ---- I02 (tests/test_v160_mi_items.py::_data, verbatim) ---------------------------------------------------------------
ITEMS = ["i1", "i2", "i3", "i4"]


def _data(seed=121201, n=150):
    rng = np.random.default_rng(seed)
    f = rng.normal(size=n)
    cols = {}
    for j, it in enumerate(ITEMS):
        lat = (0.8 if it != "i3" else -0.8) * f + rng.normal(size=n)
        cols[it] = np.digitize(lat, [-1.2, -0.4, 0.4, 1.2]).astype(float) + 1
    df = pd.DataFrame(cols)
    df["age"] = (40 + 10 * f + rng.normal(0, 5, n)).round(2)
    for it in ("i1", "i2", "i4"):
        df.loc[rng.uniform(size=n) < 1 / (1 + np.exp(-(-2.0 + 0.04 * (df.age - 40)))), it] = np.nan
    full = df[ITEMS].notna().all(axis=1)
    rev = df[ITEMS].copy()
    rev["i3"] = 6 - rev["i3"]
    df["total"] = np.where(full, rev.sum(axis=1), np.nan)
    return df


# ---- declared designs (README): variables, categorical levels, imputed variables in visit order ----------------------
DESIGNS = {
    "i01": {"frame": lambda: _frame("tail"), "variables": ["x", "z", "y"], "levels": {"z": [0.0, 1.0]},
            "visit": ["y"]},
    "i03": {"frame": frame, "variables": ["clinic", "x", "w", "y", "b"], "levels": {"b": [0.0, 1.0]},
            "visit": ["y", "b", "w"]},
    "i02": {"frame": _data, "variables": ["i1", "i2", "i3", "i4", "age"],
            "levels": {it: [1.0, 2.0, 3.0, 4.0, 5.0] for it in ITEMS}, "visit": ["i1", "i2", "i4"]},
}


def _text(v: float) -> str:
    return "" if np.isnan(v) else repr(float(v))


def native_files(df: pd.DataFrame, d: dict) -> tuple[bytes, bytes]:
    alias = {c: f"v{i + 1:03d}" for i, c in enumerate(df.columns)}
    cols = []
    for n in d["variables"]:
        vals = df[n].to_numpy(dtype=float)
        if n in d["levels"]:
            pos = {lv: i + 1 for i, lv in enumerate(d["levels"][n])}
            cols.append(["" if np.isnan(x) else str(pos[float(x)]) for x in vals])
        else:
            cols.append(["" if np.isnan(x) else float(x).hex() for x in vals])
    lines = [",".join(alias[n] for n in d["variables"])] + [",".join(c[i] for c in cols) for i in range(len(df))]
    wl = [",".join(alias[n] for n in d["visit"])] + \
         [",".join("1" if np.isnan(df[n].iat[i]) else "0" for n in d["visit"]) for i in range(len(df))]
    return ("\n".join(lines) + "\n").encode("ascii"), ("\n".join(wl) + "\n").encode("ascii")


def main(out: Path) -> None:
    for key, d in DESIGNS.items():
        df = d["frame"]()
        rows = [",".join(df.columns)] + [",".join(_text(v) for v in r) for r in df.to_numpy(dtype=float)]
        (out / f"data_{key}.csv").write_bytes(("\n".join(rows) + "\n").encode("ascii"))
        nd = out / f"native_{key}"
        nd.mkdir(exist_ok=True)
        data, where = native_files(df, d)
        (nd / "data.csv").write_bytes(data)
        (nd / "where.csv").write_bytes(where)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
