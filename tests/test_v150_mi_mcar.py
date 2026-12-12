"""v1.5.0 M03: Little's MCAR test (V15-PF02).

Oracles (tests/fixtures/v150/V15-PF02/expected.json, ref_pf02.R): native norm::em.norm (criterion 1e-12) + Little d2
written in R; naniar::mcar_test (recorded, default criterion); fixed-parameter d2 with the known generator mu / Sigma.
Tolerances predeclared in mi_predeclared_defaults.json (mcar_little).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi.mcar import little_mcar, little_statistic
from statexplore.mi.missingness import MissingSpec, StructuralRule, freeze_view

PF02 = Path(__file__).parent / "fixtures" / "v150" / "V15-PF02"
EXP = json.loads((PF02 / "expected.json").read_text(encoding="utf-8"))
TOL = json.loads((PF02.parent / "mi_predeclared_defaults.json").read_text(encoding="utf-8"))["mcar_little"]


def _ds(name: str, nominal: tuple[str, ...] = ()) -> Dataset:
    raw = pd.read_csv(PF02 / f"{name}.csv")
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.NOMINAL if c in nominal else Measure.CONTINUOUS)
             for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path=f"{name}.csv", format="csv"))


@pytest.mark.parametrize("case", ["pf02_mar", "pf02_mcar"])
def test_M03_little_matches_native_norm_em_reference(case):
    ds = _ds(case)
    r = little_mcar(freeze_view(ds, ["x1", "x2", "x3"]))
    e = EXP[case]["tight"]
    t = TOL["tolerance_vs_tight_native"]
    assert r.status == "ok", r.reason
    assert r.df == e["df"] and r.n_patterns == e["n_patterns"] and r.n_used == e["n_used"]
    assert r.n_all_missing_excluded == e["n_all_missing"] == 0
    assert abs(r.statistic - e["statistic"]) <= t["statistic_abs"] + t["statistic_rel"] * abs(e["statistic"])
    assert abs(r.p_value - e["p_value"]) <= t["p_rel"] * e["p_value"]
    assert abs(r.log_p - e["log_p"]) <= t["p_rel"]                       # log scale: relative of p == absolute here
    assert np.max(np.abs(np.array(r.mu) - np.array(e["mu"]))) <= t["mu_sigma_abs"]
    assert np.max(np.abs(np.array(r.sigma) - np.array(e["sigma"]))) <= t["mu_sigma_abs"]
    assert [(p["pattern"], p["rows"]) for p in r.patterns] == [(p["pattern"], p["rows"]) for p in e["patterns"]]
    assert r.em_converged and r.em_iterations > 1
    # naniar (default EM criterion 1e-4) is recorded only: same df and patterns, statistic within its looser criterion
    nan = EXP[case]["naniar"]
    assert nan["df"] == r.df and abs(nan["statistic"] - r.statistic) < 1e-3 * r.statistic
    assert "does NOT prove MCAR" in r.caveat


@pytest.mark.parametrize("case", ["pf02_mar", "pf02_mcar"])
def test_M03_fixed_parameter_statistic_matches_independent_formula(case):
    raw = pd.read_csv(PF02 / f"{case}.csv").to_numpy(dtype=float)
    kp = json.loads((PF02 / "pf02_known_params.json").read_text())
    got = little_statistic(raw, np.array(kp["mu"]), np.array(kp["sigma"]))
    e = EXP[case]["known_params"]
    t = TOL["tolerance_fixed_parameters"]
    assert got["sum_pj"] == e["df"]
    assert abs(got["statistic"] - e["statistic"]) <= t["statistic_abs"] + t["statistic_rel"] * e["statistic"]


def test_M03_mcar_null_not_significant_mar_significant_but_no_mechanism_claim():
    mar = little_mcar(freeze_view(_ds("pf02_mar"), ["x1", "x2", "x3"]))
    mcar = little_mcar(freeze_view(_ds("pf02_mcar"), ["x1", "x2", "x3"]))
    assert mar.p_value < 0.01 < 0.05 < mcar.p_value
    d = mcar.to_dict()
    assert d["log10_p"] == pytest.approx(math.log10(mcar.p_value), rel=1e-12)
    for claim in ("data are mcar", "proves mcar", "is mcar"):
        assert claim not in json.dumps({k: v for k, v in d.items() if k != "caveat"}).lower()


@pytest.mark.parametrize("case,cols,nominal,cid", [
    ("pf02_singular", ["x1", "x2", "x3"], (), "mi.mcar.singular_covariance"),
    ("pf02_categorical", ["x1", "x2", "region"], ("region",), "mi.mcar.categorical_variable"),
    ("pf02_complete", ["x1", "x2", "x3"], (), "mi.mcar.complete_data"),
    ("pf02_allmissing", ["x1", "x2", "x3"], (), "mi.mcar.all_missing_variable"),
    ("pf02_toofew", ["x1", "x2", "x3"], (), "mi.mcar.too_few_observations"),
])
def test_M03_adverse_inputs_refused_with_capability_id_where_native_returns_numbers(case, cols, nominal, cid):
    r = little_mcar(freeze_view(_ds(case, nominal), cols))
    assert r.status == "refused" and r.capability_id == cid
    assert r.statistic is None and r.p_value is None and r.df is None and r.reason
    assert EXP["adverse_native_behaviour"][case]["ok"] is True          # naniar returned a number (documented)


def test_M03_too_few_variables_structural_and_invalid_refused():
    ds = _ds("pf02_mar")
    assert little_mcar(freeze_view(ds, ["x1", "x2"]), ["x1"]).capability_id == "mi.mcar.too_few_variables"
    spec = MissingSpec.make(rules=[StructuralRule("x2", "x1", ">", 2.0)])
    assert little_mcar(freeze_view(ds, ["x1", "x2", "x3"], spec)).capability_id == "mi.mcar.structural_cells"
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    raw.loc[0, "x1"] = np.inf
    ds2 = Dataset(raw, [ds.var(c) for c in raw.columns], ds.source)
    assert little_mcar(freeze_view(ds2, ["x1", "x2", "x3"])).capability_id == "mi.mcar.invalid_cells"


def test_M03_all_missing_rows_excluded_and_counted():
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    extra = pd.DataFrame({"x1": [np.nan, np.nan], "x2": [np.nan, np.nan], "x3": [np.nan, np.nan]})
    raw2 = pd.concat([raw, extra], ignore_index=True)
    ds = _ds("pf02_mar")
    ds2 = Dataset(raw2, [ds.var(c) for c in raw2.columns], ds.source)
    base = little_mcar(freeze_view(ds, ["x1", "x2", "x3"]))
    r = little_mcar(freeze_view(ds2, ["x1", "x2", "x3"]))
    assert r.n_all_missing_excluded == 2 and r.n_used == 200 and r.n_rows == 202
    assert r.statistic == pytest.approx(base.statistic, rel=1e-12)       # all-missing rows carry no information
