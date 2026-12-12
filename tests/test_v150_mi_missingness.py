"""v1.5.0 M01 / M02: typed per-cell missingness of a frozen view and the Overview diagnostics (V15-PF01, PF042 reuse).

Oracle: tests/fixtures/v150/V15-PF01/expected.json, written by the hand-written base-R script ref_pf01.R (independent of
this code), and the accepted PF042 n_missing values.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.derive import FilterSpec
from statexplore.core.variables import Measure, Role, Storage, VariableMeta, make_alias
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import (
    CellState, MissingSpec, StructuralRule, comissingness, freeze_view, group_comparisons, heatmap_payload, overview,
    patterns, row_summary, variable_summary)

FIX = Path(__file__).parent / "fixtures" / "v150"
PF01 = FIX / "V15-PF01"
EXP = json.loads((PF01 / "expected.json").read_text(encoding="utf-8"))
VARS = ["age", "score", "weight_kg", "preg", "mood"]


def _meta(name: str, i: int, measure: Measure, role: Role = Role.NONE) -> VariableMeta:
    return VariableMeta(name=name, alias=make_alias(i), storage=Storage.NUMERIC, measure=measure, role=role)


def pf01_dataset() -> Dataset:
    raw = pd.read_csv(PF01 / "pf01_states.csv")          # float parse: "inf" / "-inf" are nonfinite numbers
    measures = {"row_id": (Measure.CONTINUOUS, Role.NONE), "pid": (Measure.NOMINAL, Role.ID),
                "wave": (Measure.ORDINAL, Role.TIME), "site": (Measure.NOMINAL, Role.CLUSTER),
                "sex": (Measure.BINARY, Role.NONE), "age": (Measure.CONTINUOUS, Role.NONE),
                "score": (Measure.CONTINUOUS, Role.NONE), "weight_kg": (Measure.CONTINUOUS, Role.NONE),
                "preg": (Measure.CONTINUOUS, Role.NONE), "mood": (Measure.ORDINAL, Role.NONE)}
    metas = [_meta(c, i, *measures[c]) for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path="pf01_states.csv", format="csv"))


SPEC = MissingSpec.make(declared={"score": [999]}, structural_codes={"mood": [-8]},
                        rules=[StructuralRule("preg", "sex", "==", 1)])


@pytest.mark.parametrize("view_name", ["all", "filtered"])
def test_M01_pf01_cell_states_and_denominators_match_native_reference(view_name):
    ds = pf01_dataset()
    if view_name == "filtered":
        ds.add_filter(FilterSpec("site", "!=", 4))
    v = freeze_view(ds, VARS, SPEC)
    exp = EXP[view_name]
    assert v.n_rows == exp["rows"]
    assert v.flow["rows_excluded"] == exp["rows_removed_by_filter"]        # each removed row counted once
    assert [int(x) for x in v.row_ids + 1] == exp["row_ids"]               # raw index 0.. -> row_id 1..
    got = variable_summary(v).set_index("variable")
    for name in VARS:
        e = exp["per_variable"][name]
        g = got.loc[name]
        for k in ("n", "observed", "blank", "declared", "invalid", "structural", "eligible", "missing_eligible",
                  "observed_not_applicable"):
            assert int(g[k]) == e[k], (view_name, name, k)
        assert g["pct_missing_of_eligible"] == pytest.approx(100 * e["missing_eligible"] / e["eligible"], rel=1e-15)
        assert g["pct_missing_of_all"] == pytest.approx(100 * e["missing_eligible"] / e["n"], rel=1e-15)
    rs = row_summary(v)
    assert {str(k): c for k, c in rs["per_row_missing_distribution"].items()} == exp["per_row_missing_counts"]
    assert rs["rows_complete"] == exp["rows_complete"]
    pt = patterns(v)
    assert dict(zip(pt["pattern"], pt["rows"])) == {p["pattern"]: p["rows"] for p in exp["patterns"]}
    assert list(pt["pattern"]) == [p["pattern"] for p in exp["patterns"]]   # deterministic order (rows desc, text)
    assert comissingness(v).to_numpy().tolist() == exp["comissing"]
    mem = v.membership
    assert mem["pid"]["units"] == exp["participants"]
    assert mem["pid"]["units_with_two_rows"] == exp["participants_with_two_waves"]
    assert mem["pid"]["pairs_broken_by_variable"]["score"] == exp["pairs_broken_by_score_missing"]
    assert mem["site"]["units"] == exp["clusters"]
    assert mem["pid"]["duplicate_unit_time_rows"] == 0


def test_M01_pf042_masks_and_counts_reuse_accepted_values():
    raw = pd.read_csv(PF01 / "SX009_Missingness.csv")
    metas = [_meta(c, i, Measure.BINARY if c == "group" else Measure.CONTINUOUS) for i, c in enumerate(raw.columns)]
    ds = Dataset(raw, metas, SourceInfo(path="SX009_Missingness.csv", format="csv"))
    v = freeze_view(ds, ["y_mcar", "y_mar", "y_mnar"])
    accepted = {"mcar": 67, "mar": 87, "mnar": 164}                     # PF042 expected.csv (accepted v0.16.0)
    for m in ("mcar", "mar", "mnar"):
        mask = v.missing_mask(f"y_{m}")
        assert int(mask.sum()) == accepted[m] == EXP["pf042"][m]["n_missing"]
        assert (np.flatnonzero(mask) + 1).tolist() == EXP["pf042"][m]["mask_rows"]
        assert (v.state(f"y_{m}")[mask] == CellState.BLANK).all()


def test_M01_sentinel_999_is_missing_only_when_declared():
    ds = pf01_dataset()
    plain = freeze_view(ds, ["score"])
    declared = freeze_view(ds, ["score"], MissingSpec.make(declared={"score": [999]}))
    assert int((plain.state("score") == CellState.DECLARED).sum()) == 0
    assert (plain.values["score"] == 999).sum() == 3                    # undeclared: an observed value
    assert int((declared.state("score") == CellState.DECLARED).sum()) == 3
    assert declared.values["score"].isna().sum() == 8
    assert plain.view_hash != declared.view_hash


def test_M01_dataset_user_missing_codes_are_declared_state():
    ds = pf01_dataset()
    ds.var("score").missing_values = [999.0]
    v = freeze_view(ds, ["score"])
    assert int((v.state("score") == CellState.DECLARED).sum()) == 3


def test_M01_structural_levels_excluded_and_observed_values_unchanged():
    ds = pf01_dataset()
    v = freeze_view(ds, VARS, SPEC)
    assert -8 not in [float(x) for x in v.var("mood").levels]
    raw = ds.raw
    for name in VARS:
        obs = v.state(name) == CellState.OBSERVED
        assert np.array_equal(v.values[name].to_numpy()[obs], raw[name].to_numpy()[obs])   # bit-identical
        assert v.values[name].isna().to_numpy()[~obs].all()
    with pytest.raises((ValueError, TypeError)):
        v.values.iloc[0, 0] = 123.0                                     # observed overwrite: frozen buffers
    with pytest.raises(ValueError):
        v.states[0, 0] = 1


def test_M01_zero_denominator_and_all_missing_are_explicit():
    ds = pf01_dataset()
    rule_all = MissingSpec.make(rules=[StructuralRule("preg", "sex", "in", (0, 1))])
    blank = Dataset(ds.raw.assign(preg=np.nan), [ds.var(c) for c in ds.raw.columns], ds.source)
    v = freeze_view(blank, ["preg"], rule_all)
    row = variable_summary(v).iloc[0]
    assert row["eligible"] == 0 and row["pct_missing_of_eligible"] is None     # no division by zero, no 0 %
    raw = ds.raw.assign(age=np.nan)
    ds2 = Dataset(raw, [ds.var(c) for c in ds.raw.columns], ds.source)
    v2 = freeze_view(ds2, ["age", "score"])
    assert variable_summary(v2).set_index("variable").loc["age", "blank"] == 40
    assert row_summary(v2)["rows_complete"] == 0


def test_M01_duplicate_row_identity_and_unknown_variable_refused():
    ds = pf01_dataset()
    with pytest.raises(MIRefusal) as e:
        freeze_view(ds, ["nope"])
    assert e.value.capability_id == "mi.view.unknown_variable"
    with pytest.raises(MIRefusal) as e:
        freeze_view(ds, ["age", "age"])
    assert e.value.capability_id == "mi.view.duplicate_variable"
    dup = ds.raw.copy()
    dup.index = [0] * 2 + list(range(2, 40))
    ds2 = Dataset(dup, [ds.var(c) for c in ds.raw.columns], ds.source)
    with pytest.raises(MIRefusal) as e:
        freeze_view(ds2, ["age"])
    assert e.value.capability_id == "mi.view.duplicate_row_id"


def test_M01_duplicate_participant_time_rows_reported():
    ds = pf01_dataset()
    raw = ds.raw.copy()
    raw.loc[1, "wave"] = 1                                              # pid 1 has wave 1 twice
    ds2 = Dataset(raw, [ds.var(c) for c in ds.raw.columns], ds.source)
    v = freeze_view(ds2, ["age"])
    assert v.membership["pid"]["duplicate_unit_time_rows"] == 2


def test_M01_view_is_bound_to_exact_data_and_refuses_when_stale():
    ds = pf01_dataset()
    v = freeze_view(ds, VARS, SPEC)
    v.verify_current(ds)
    ds.add_filter(FilterSpec("site", "!=", 4))
    with pytest.raises(MIRefusal) as e:
        v.verify_current(ds)
    assert e.value.capability_id == "mi.view.stale"
    again = freeze_view(pf01_dataset(), VARS, SPEC)
    assert again.view_hash == v.view_hash                               # deterministic identity


def test_M02_overview_never_claims_a_mechanism_and_is_serializable():
    ds = pf01_dataset()
    ov = overview(freeze_view(ds, VARS, SPEC))
    d = ov.to_dict()
    json.dumps(d)
    assert "cannot establish" in d["caveat"] and "MCAR" in d["caveat"]
    text = json.dumps({k: x for k, x in d.items() if k != "caveat"}).lower()
    for claim in ("data are mcar", "data are mar", "is mnar", "mechanism is"):
        assert claim not in text


def test_M02_group_comparisons_welch_matches_scipy_and_holm_family():
    from scipy import stats

    ds = pf01_dataset()
    v = freeze_view(ds, VARS, SPEC)
    gc = group_comparisons(v, indicators=["score"], compared=["age"])
    row = gc.iloc[0]
    mx = v.missing_mask("score")
    oy = v.state("age") == CellState.OBSERVED
    ox = v.state("score") == CellState.OBSERVED
    a = v.values["age"].to_numpy()[mx & oy]
    b = v.values["age"].to_numpy()[ox & oy]
    ref = stats.ttest_ind(a, b, equal_var=False)
    assert row["difference"] == pytest.approx(a.mean() - b.mean(), rel=1e-13)
    assert row["p"] == pytest.approx(ref.pvalue, rel=1e-10)
    ci = ref.confidence_interval(0.95)
    assert (row["ci_low"], row["ci_high"]) == (pytest.approx(ci.low, rel=1e-10), pytest.approx(ci.high, rel=1e-10))
    full = group_comparisons(v)
    k = full.attrs["n_comparisons"]
    assert k == int(full["p"].notna().sum()) and (full["n_comparisons"] == k).all()
    ps = full["p"].dropna().to_numpy()
    order = np.argsort(ps, kind="stable")
    holm = np.maximum.accumulate(np.minimum(1, (len(ps) - np.arange(len(ps))) * ps[order]))
    back = np.empty_like(holm)
    back[order] = holm
    assert np.allclose(full["p_holm"].dropna().to_numpy(), back, rtol=0, atol=1e-15)
    assert "not a test of the missingness mechanism" in full.attrs["caveat"]


def test_M02_heatmap_payload_deterministic_capped_and_labelled():
    from statexplore.viz.payload import check

    ds = pf01_dataset()
    v = freeze_view(ds, VARS, SPEC)
    p = heatmap_payload(v)
    assert check(p) == []
    n_nonobs = int((v.states != CellState.OBSERVED).sum())
    assert p.layers[0].n() == n_nonobs and p.layers[0].n_full == n_nonobs
    capped = heatmap_payload(v, cap=10)
    assert capped.spec["rows_shown"] == 10 and capped.notes[0].startswith("Display sample: 10 of 40 rows")
    assert capped.payload_id == heatmap_payload(v, cap=10).payload_id
    assert capped.payload_id != p.payload_id
