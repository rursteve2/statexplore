"""PF121 independent oracle (numpy only; never imports statexplore). Run: python -I oracle_pf121.py [dir]

Reads the generated data (data_i0*.csv), the native replay inputs (native_i0*/where.csv) and the native draws
(expected_native.json) and writes expected_oracle.json:
- I01: the predictor-tail risk metrics recomputed with plain numpy (normal equations on the observed rows; share of
  missing rows whose fitted value is beyond the observed fitted range / outside its 5 %-95 % quantiles - the rule of
  tests/test_v160_mi_pmm.py::_numpy_oracle) and the predeclared flag (beyond >= 0.05 or outer >= 0.30 with >= 5
  evaluable rows); per imputation: n imputed, imputed values outside the observed range of y (norm may leave it);
- I03: per imputation: level-2 broadcast consistency (one w value per clinic after completion), observed w / y / b
  cells unchanged, the imputed rows equal the where.csv cells;
- I02: per imputation: imputed item codes within 1..5, the scale score recomputed (sum, i3 reversed: 6 - x) for every
  respondent, observed scores unchanged; pooled mean of the score by Rubin's rules with the Barnard-Rubin df
  (complete-data df n - 1), written out here.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def read(path: Path) -> dict[str, np.ndarray]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return {h: np.array([float(r[j]) if r[j] != "" else np.nan for r in rows[1:]]) for j, h in enumerate(rows[0])}


def where(path: Path) -> dict[str, np.ndarray]:
    return {k: v.astype(bool) for k, v in read(path).items()}


def hexs(v: list[str]) -> np.ndarray:
    return np.array([float.fromhex(x) for x in v])


def i01(d: Path, nat: dict) -> dict:
    df = read(d / "data_i01.csv")
    obs = ~np.isnan(df["y"])
    X = np.column_stack([np.ones(len(obs)), df["x"], df["z"]])
    beta = np.linalg.solve(X[obs].T @ X[obs], X[obs].T @ df["y"][obs])
    eo, em = X[obs] @ beta, X[~obs] @ beta
    q05, q95 = np.quantile(eo, [0.05, 0.95])
    beyond = float(np.mean((em < eo.min()) | (em > eo.max())))
    outer = float(np.mean((em < q05) | (em > q95)))
    lo, hi = df["y"][obs].min(), df["y"][obs].max()
    imps = []
    for imp in nat["imputations"]:
        y = hexs(imp["y"])
        rows = np.array(imp["rows"]) - 1
        imps.append({"n_imputed": int(len(y)), "rows_equal_missing_cells": bool(np.array_equal(np.sort(rows),
                                                                                             np.flatnonzero(~obs))),
                     "outside_observed_range": int(np.sum((y < lo) | (y > hi))), "mean_imputed": float(np.mean(y))})
    return {"n": int(len(obs)), "n_missing": int((~obs).sum()), "tail_beyond_range": beyond, "tail_outer_5_95": outer,
            "flagged": bool((~obs).sum() >= 5 and (beyond >= 0.05 or outer >= 0.30)), "imputations": imps}


def i03(d: Path, nat: dict) -> dict:
    df = read(d / "data_i03.csv")
    wh = where(d / "native_i03" / "where.csv")          # v004 = y, v005 = b, v003 = w (visit order)
    imps = []
    for imp in nat["imputations"]:
        w, y, b = df["w"].copy(), df["y"].copy(), df["b"].copy()
        wr, yr, br = (np.array(imp[k]) - 1 for k in ("w_rows", "y_rows", "b_rows"))
        w[wr], y[yr], b[br] = hexs(imp["w"]), hexs(imp["y"]), np.array(imp["b"], float) - 1
        per = {c: np.unique(w[df["clinic"] == c]) for c in np.unique(df["clinic"])}
        imps.append({
            "rows_equal_where": bool(np.array_equal(np.sort(wr), np.flatnonzero(wh["v003"])) and
                                     np.array_equal(np.sort(yr), np.flatnonzero(wh["v004"])) and
                                     np.array_equal(np.sort(br), np.flatnonzero(wh["v005"]))),
            "level2_one_value_per_clinic": bool(all(len(v) == 1 for v in per.values())),
            "complete": bool(not (np.isnan(w).any() or np.isnan(y).any() or np.isnan(b).any())),
            "b_in_0_1": bool(set(np.unique(b)) <= {0.0, 1.0}),
            "n_imputed": {"w": int(len(wr)), "y": int(len(yr)), "b": int(len(br))},
            "clinics_imputed_w": int(len({float(df["clinic"][r]) for r in wr}))})
    return {"n": int(len(df["y"])), "clinics": int(len(np.unique(df["clinic"]))), "imputations": imps}


def i02(d: Path, nat: dict) -> dict:
    df = read(d / "data_i02.csv")
    n = len(df["age"])
    obs_total = ~np.isnan(df["total"])
    q, u, imps = [], [], []
    for imp in nat["imputations"]:
        it = {k: df[k].copy() for k in ("i1", "i2", "i3", "i4")}
        ok_codes = True
        for k in ("i1", "i2", "i4"):
            r = np.array(imp[f"{k}_rows"]) - 1
            v = np.array(imp[k], float)
            ok_codes &= bool(set(np.unique(v)) <= {1.0, 2.0, 3.0, 4.0, 5.0})
            it[k][r] = v
        total = it["i1"] + it["i2"] + (6 - it["i3"]) + it["i4"]
        q.append(float(total.mean()))
        u.append(float(total.var(ddof=1) / n))
        imps.append({"codes_within_1_5": ok_codes, "complete": bool(not np.isnan(total).any()),
                     "observed_scores_unchanged": bool(np.array_equal(total[obs_total], df["total"][obs_total])),
                     "score_mean": q[-1], "score_var_of_mean": u[-1]})
    q_, u_ = np.array(q), np.array(u)
    m = len(q_)
    b, ubar = float(q_.var(ddof=1)), float(u_.mean())
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t
    dfc = n - 1
    nu = 1 / (1 / ((m - 1) / lam ** 2) + 1 / ((dfc + 1) / (dfc + 3) * dfc * (1 - lam)))
    return {"n": int(n), "imputations": imps,
            "pooled_mean": {"qbar": float(q_.mean()), "ubar": ubar, "b": b, "t": t, "lambda": lam, "df": nu,
                            "se": math.sqrt(t), "dfcom": dfc}}


def main(d: Path) -> None:
    nat = json.loads((d / "expected_native.json").read_text(encoding="utf-8"))
    out = {"oracle": "oracle_pf121.py (numpy)", "i01": i01(d, nat["i01"]), "i03": i03(d, nat["i03"]),
           "i02": i02(d, nat["i02"])}
    (d / "expected_oracle.json").write_bytes((json.dumps(out, indent=1, sort_keys=True) + "\n").encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
