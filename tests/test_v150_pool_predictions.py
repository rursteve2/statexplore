"""V15-PF11 (M10, MI-R17): pooled predictions at explicit grids on the link scale with the within-imputation variance
x0'U_i x0, inverse-link bounds, the exposure offset, and refusals (data-dependent / stale / invalid grids, routes
without a prediction contract); the naive averaged prediction and interval are proven different."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np
import pytest

from statexplore.mi import routes as R
from tests.test_v150_pool_routes_core import _completed, _dataset

FX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF11"
PF07 = Path(__file__).parent / "fixtures" / "v150" / "V15-PF07"
GRID = json.loads((FX / "grid.json").read_text(encoding="utf-8"))
EXP: dict[str, dict[str, float]] = {}
for _r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8")):
    EXP.setdefault(_r["config"], {})[_r["key"]] = float(_r["value"])
E07: dict[str, dict[str, float]] = {}
for _r in csv.DictReader((PF07 / "expected.csv").open(encoding="utf-8")):
    E07.setdefault(_r["config"], {})[_r["key"]] = float(_r["expected"])

SPECS = {
    "P1": R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x1", "x2", "grp", "arm3"]},
                           prediction_grid=GRID["P1"]["rows"]),
    "P2": R.MIAnalysisSpec("logistic", {"dependent": ["ybin"], "predictors": ["x1", "grp"]},
                           prediction_grid=GRID["P2"]["rows"]),
    "P3": R.MIAnalysisSpec("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "grp"],
                                           "exposure": ["time"]}, prediction_grid=GRID["P3"]["rows"]),
}
PF07_OF = {"P1": ("C05", ["(Intercept)", "x1", "x2", "grpB", "arm3Low", "arm3High"]),
           "P2": ("C07", ["(Intercept)", "x1", "grpB"]), "P3": ("C08", ["(Intercept)", "x1", "grpB"])}


@pytest.fixture(scope="module")
def results(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pf11")
    ds = _dataset(tmp)
    comp = _completed(ds)
    return ds, {c: R.run(r_worker, ds, s, comp, workdir=tmp / c) for c, s in SPECS.items()}


def _x0(cfg, row):
    x = [1.0, row["x1"]]
    if cfg == "P1":
        x += [row["x2"], float(row["grp"] == 2), float(row["arm3"] == 2), float(row["arm3"] == 3)]
    else:
        x += [float(row["grp"] == 2)]
    return np.array(x)


@pytest.mark.parametrize("cfg", list(SPECS))
def test_MI_R17_pooled_predictions_match_native_and_algebra(results, cfg):
    _ds, out = results
    rec = out[cfg]
    assert rec["status"] in ("ok", "warning"), rec.get("message")
    e = EXP[cfg]
    c07, names = PF07_OF[cfg]
    for r, p in enumerate(rec["predictions"], start=1):
        se = e[f"row{r}.se"]
        assert abs(p["link_estimate"] - e[f"row{r}.link"]) <= 1e-9 * se
        assert abs(p["ci_low"] + p["offset"] - e[f"row{r}.link_low"]) <= 1e-9 * se
        assert abs(p["ci_high"] + p["offset"] - e[f"row{r}.link_high"]) <= 1e-9 * se
        for k in ("se", "df", "fmi"):
            got = math.inf if p[k] == "Inf" else p[k]
            assert got == pytest.approx(e[f"row{r}.{k}"], rel=1e-9)
        for k, kk in (("estimate", "response"), ("ci_low", "response_low"), ("ci_high", "response_high")):
            assert p["response"][k] == pytest.approx(e[f"row{r}.{kk}"], rel=1e-9)
        # second oracle: x0'b_i and x0'U_i x0 from the PF07-pinned per-imputation fits
        x0 = _x0(cfg, GRID[cfg]["rows"][r - 1])
        for i in range(1, 6):
            b = np.array([E07[c07][f"imp{i}.{n}.est"] for n in names])
            V = np.array([[E07[c07][f"imp{i}.cov[{a},{c}]"] for c in names] for a in names])
            assert p["estimates"][i - 1] + (p["offset"] if cfg == "P3" else 0) == pytest.approx(
                float(x0 @ b) + (math.log(GRID[cfg]["rows"][r - 1]["time"]) if cfg == "P3" else 0), rel=1e-9, abs=1e-12)
            assert p["variances"][i - 1] == pytest.approx(float(x0 @ V @ x0), rel=1e-8)
        # never the naive average of per-imputation predictions / interval ends
        if cfg != "P1":
            assert abs(p["response"]["estimate"] - e[f"row{r}.naive_mean_response"]) > 1e-6
            assert abs(p["response"]["ci_low"] - e[f"row{r}.naive_mean_low"]) > 1e-6
        assert "never an average" in p["response"]["method"]


def test_MI_R17_offset_enters_once_with_the_grid_exposure(results):
    _ds, out = results
    for p, row in zip(out["P3"]["predictions"], GRID["P3"]["rows"]):
        assert p["offset"] == pytest.approx(math.log(row["time"]), rel=1e-15)
        assert p["link_estimate"] == pytest.approx(p["qbar"] + math.log(row["time"]), rel=1e-15)


@pytest.mark.parametrize("grid,why", [
    ([{"x1": 0.0}], "gives no value for grp"),
    ([{"x1": 0.0, "grp": 7}], "not a category"),
    ([{"x1": float("nan"), "grp": 1}], "finite number"),
    ([{"x1": "mean", "grp": 1}], "finite number"),
])
def test_MI_R17_invalid_or_data_dependent_grids_refused(tmp_path, grid, why):
    ds = _dataset(tmp_path)
    spec = R.MIAnalysisSpec("logistic", {"dependent": ["ybin"], "predictors": ["x1", "grp"]}, prediction_grid=grid)
    rec = R.run(None, ds, spec, _completed(ds))
    assert (rec["status"], rec["reason"]) == ("refused", "prediction_grid") and why in rec["message"]


def test_MI_R17_exposure_and_route_without_prediction_contract_refused(tmp_path):
    ds = _dataset(tmp_path)
    spec = R.MIAnalysisSpec("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "grp"],
                                            "exposure": ["time"]}, prediction_grid=[{"x1": 0.0, "grp": 1, "time": 0.0}])
    assert "exposure must be > 0" in R.run(None, ds, spec, _completed(ds))["message"]
    spec = R.MIAnalysisSpec("t_independent", {"dependent": ["y"], "group": ["grp"]}, prediction_grid=[{"grp": 1}])
    rec = R.run(None, ds, spec, _completed(ds))
    assert (rec["status"], rec["reason"], rec["capability_id"]) == ("refused", "prediction_route",
                                                                    "mi.plot.pooled_prediction_band")
