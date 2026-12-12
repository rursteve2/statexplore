"""v1.5.0 M11 (imputation side), route MI-R21: delta-adjusted MNAR imputation (V15-PF10a).

Oracles: native mice references (ref_mnar.R, mnar_reference.json) and independent algebra with common random numbers:
continuous shift = delta exactly (one rounding), zero delta bit-identical to norm / logreg, binary monotone subsets.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Role, Storage, VariableMeta, make_alias
from statexplore.mi import engine
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import CellState, freeze_view
from statexplore.mi.mnar import DeltaScenario, mar_reference_plan, mnar_plan, run_scenarios
from statexplore.mi.plan import TargetSpec, recommend

FIX = Path(__file__).parent / "fixtures" / "v150"
REF = json.loads((FIX / "V15-PF10a" / "mnar_reference.json").read_text(encoding="utf-8"))


def _ds(df: pd.DataFrame, measures: dict[str, Measure] | None = None, roles: dict[str, Role] | None = None):
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, (measures or {}).get(c, Measure.CONTINUOUS),
                          role=(roles or {}).get(c, Role.NONE)) for i, c in enumerate(df.columns)]
    return Dataset(df, metas, SourceInfo(path="t.csv", format="csv"))


def cont():
    df = pd.read_csv(FIX / "V15-PF13" / "pf13_mc.csv")
    ds = _ds(df)
    view = freeze_view(ds, ["x", "y"])
    base = recommend(view, ["y"], auxiliaries=["x"], seed=1010, maxit=3).plan
    return view, base.with_m(2, recommended=base.m)


def binary():
    df = pd.read_csv(FIX / "V15-PF04" / "pf04_categorical.csv")[["x", "b"]]
    ds = _ds(df, {"b": Measure.BINARY})
    view = freeze_view(ds, ["x", "b"])
    base = recommend(view, ["b"], auxiliaries=["x"], seed=2020, maxit=3).plan
    return view, base.with_m(2, recommended=base.m)


def _hex(a):
    return [float(x).hex() for x in a]


def _rh(xs):
    return [float.fromhex(x).hex() for x in xs]


def test_M11_continuous_delta_native_replay_exact_shift_and_zero_equals_norm(tmp_path):
    view, base = cont()
    deltas = {"d0": 0.0, "dm05": -0.5, "dp125": 1.25}
    sets = dict(zip(deltas, run_scenarios(base, view, [DeltaScenario.of({"y": d}, k) for k, d in deltas.items()],
                                          tmp_path)))
    mar = engine.run(mar_reference_plan(base, view, DeltaScenario.of({"y": 0.0})), view, tmp_path / "mar")
    for k in range(2):
        ref = REF["continuous"][k]
        assert _hex(mar.imputed[k]["y"]) == _rh(ref["norm"]["values"])
        for name, s in sets.items():
            assert _hex(s.imputed[k]["y"]) == _rh(ref[name]["values"]), (k, name)
            assert s.manifest["variables"][1]["method"] == "mnar.norm"
        assert _hex(sets["d0"].imputed[k]["y"]) == _hex(mar.imputed[k]["y"])          # zero delta == norm (bitwise)
        base0 = sets["d0"].imputed[k]["y"]
        for name, d in deltas.items():
            diff = sets[name].imputed[k]["y"] - base0
            assert np.all(np.abs(diff - d) <= 1e-12 * np.maximum(1, np.abs(sets[name].imputed[k]["y"])))
    obs = view.state("y") == CellState.OBSERVED
    for s in sets.values():
        assert s.is_complete
        for i in (1, 2):
            assert np.array_equal(s.completed(i)["y"].to_numpy()[obs], view.values["y"].to_numpy()[obs])
    hashes = {s.manifest["scenario_hash"] for s in sets.values()}
    assert len(hashes) == 3 and "" not in hashes and mar.manifest["scenario_hash"] == ""
    assert len({s.manifest["plan"]["plan_id"] for s in sets.values()}) == 3
    assert {tuple(s.manifest["streams"]) for s in sets.values()} == {(1, 2)}          # common random numbers


def test_M11_binary_log_odds_delta_native_replay_monotone_and_zero_equals_logreg(tmp_path):
    view, base = binary()
    deltas = {"d0": 0.0, "dp1": 1.0, "dm2": -2.0}
    sets = dict(zip(deltas, run_scenarios(base, view, [DeltaScenario.of({"b": d}, k) for k, d in deltas.items()],
                                          tmp_path)))
    mar = engine.run(mar_reference_plan(base, view, DeltaScenario.of({"b": 0.0})), view, tmp_path / "mar")
    for k in range(2):
        ref = REF["binary"][k]
        assert (mar.imputed[k]["b"] + 1).tolist() == ref["logreg"]["values"]
        for name, s in sets.items():
            assert (s.imputed[k]["b"] + 1).tolist() == ref[name]["values"], (k, name)
        assert np.array_equal(sets["d0"].imputed[k]["b"], mar.imputed[k]["b"])
        lo, mid, hi = (sets[n].imputed[k]["b"] == 1 for n in ("dm2", "d0", "dp1"))
        assert np.all(lo <= mid) and np.all(mid <= hi)                                  # monotone in delta
    assert "log-odds" in sets["dp1"].manifest["plan_rationale"][-1][1]


def test_M11_extreme_and_sign_reversed_deltas(tmp_path):
    view, base = cont()
    s0, sp, sn = run_scenarios(base, view, [DeltaScenario.of({"y": 0.0}), DeltaScenario.of({"y": 1e6}),
                                            DeltaScenario.of({"y": -1e6})], tmp_path)
    up = sp.imputed[0]["y"] - s0.imputed[0]["y"]
    down = sn.imputed[0]["y"] - s0.imputed[0]["y"]
    assert np.all(np.abs(up - 1e6) <= 1e-12 * 1e6 * 2) and np.all(np.abs(up + down) <= 1e-12 * 1e6 * 4)
    vb, bb = binary()
    (allone,) = run_scenarios(bb, vb, [DeltaScenario.of({"b": 50.0})], tmp_path / "b")
    assert np.all(allone.imputed[0]["b"] == 1)


@pytest.mark.parametrize("delta", [float("nan"), float("inf"), "1", True])
def test_M11_invalid_delta_refused(delta):
    view, base = cont()
    with pytest.raises(MIRefusal) as e:
        mnar_plan(base, view, DeltaScenario((("y", delta),)))
    assert e.value.capability_id == "mi.mnar.delta_invalid"


def test_M11_unsupported_types_multilevel_bounds_and_unknown_target_refused():
    df = pd.read_csv(FIX / "V15-PF04" / "pf04_categorical.csv")
    ds = _ds(df, {"grp": Measure.NOMINAL, "b": Measure.BINARY, "c": Measure.NOMINAL, "o": Measure.ORDINAL})
    view = freeze_view(ds, ["x", "grp", "b", "c", "o", "z"])
    base = recommend(view, ["b", "c", "o", "z"], auxiliaries=["x", "grp"]).plan
    for t in ("c", "o"):
        with pytest.raises(MIRefusal) as e:
            mnar_plan(base, view, DeltaScenario.of({t: 1.0}))
        assert e.value.capability_id == "mi.mnar.unsupported_type"
    with pytest.raises(MIRefusal) as e:
        mnar_plan(base, view, DeltaScenario.of({"x": 1.0}))
    assert e.value.capability_id == "mi.mnar.no_target"
    lo = float(np.nanmin(view.values["z"]))
    bounded = base.with_changes(targets=tuple(TargetSpec(t.name, t.method, t.predictors, t.donors, lo, None)
                                              if t.name == "z" else t for t in base.targets))
    with pytest.raises(MIRefusal) as e:
        mnar_plan(bounded, view, DeltaScenario.of({"z": 1.0}))
    assert e.value.capability_id == "mi.mnar.constraint"
    ds2 = _ds(df.assign(site=np.arange(len(df)) % 6), {"grp": Measure.NOMINAL, "b": Measure.BINARY},
              {"site": Role.CLUSTER})
    v2 = freeze_view(ds2, ["x", "grp", "b", "z"])
    b2 = recommend(v2, ["b", "z"], auxiliaries=["x", "grp"]).plan
    with pytest.raises(MIRefusal) as e:
        mnar_plan(b2, v2, DeltaScenario.of({"z": 1.0}))
    assert e.value.capability_id == "mi.mnar.multilevel"


def test_M11_delta_on_a_target_without_missing_cells_changes_nothing(tmp_path):
    df = pd.read_csv(FIX / "V15-PF13" / "pf13_mc.csv")
    df["w"] = df["x"] ** 2
    view = freeze_view(_ds(df), ["x", "y", "w"])
    base = recommend(view, ["y", "w"], auxiliaries=["x"], seed=5, maxit=2).plan.with_m(2)
    plan = mnar_plan(base, view, DeltaScenario.of({"w": 3.0}))
    s = engine.run(plan, view, tmp_path)
    assert s.manifest["masks"]["w"]["imputed_cells"] == 0
    assert np.array_equal(s.completed(1)["w"].to_numpy(), df["w"].to_numpy())
