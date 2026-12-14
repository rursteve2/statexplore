"""v1.5.1 mcar workstream: category identity of numeric-looking text levels across the MI workspace (SX150-AUD-005).

A text (string-stored) category "01" is not the category "1" (nor "1.0", "1e0" or " 1"); numeric codes still compare
as numbers (1 == 1.0). Oracles (never the app's output): counts and proportions computed directly in the test from its
own Python lists (closed form); the native R round trip (tests/fixtures/v151/SX150-AUD-005/roundtrip_check.R, an
independent R checker reading the ORIGINAL data as text) for the data sent to mice and handed back to R.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import engine
from statexplore.mi.missingness import MissingSpec, freeze_view, group_comparisons
from statexplore.mi.plan import assess, recommend

FX = Path(__file__).parent / "fixtures" / "v151" / "SX150-AUD-005"


def _ds(raw: pd.DataFrame, text: tuple[str, ...] = (), nominal: tuple[str, ...] = ()) -> Dataset:
    metas = [VariableMeta(c, make_alias(i), Storage.STRING if c in text else Storage.NUMERIC,
                          Measure.NOMINAL if (c in text or c in nominal) else Measure.CONTINUOUS)
             for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path="synthetic.csv", format="csv"))


def _expected_props(x_missing: list[bool], cat: list, level) -> tuple[float, float]:
    gm = [c for m, c in zip(x_missing, cat) if m and c is not None]
    go = [c for m, c in zip(x_missing, cat) if not m and c is not None]
    return sum(c == level for c in gm) / len(gm), sum(c == level for c in go) / len(go)


# ---------------------------------------------------------------------------------------- summaries / metadata

@pytest.mark.parametrize("other", ["1", "1.0", "1e0", " 1", "001"])
def test_SX150_AUD_005_group_comparison_proportions_keep_numeric_looking_text_levels_distinct(other):
    x = [None, None, 1.0, 2.0, 3.0, None]
    cat = ["01", other, "01", other, other, "01"]
    raw = pd.DataFrame({"x": [np.nan if v is None else v for v in x], "category": cat})
    view = freeze_view(_ds(raw, ("category",)), list(raw))
    assert set(view.var("category").levels) == {"01", other}
    cmp = group_comparisons(view, indicators=["x"], compared=["category"])
    miss = [v is None for v in x]
    for lev in ("01", other):
        row = cmp[cmp.level == lev].iloc[0]
        p1, p0 = _expected_props(miss, cat, lev)                   # 2/3 vs 1/3 and 1/3 vs 2/3
        assert (row.estimate_missing_group, row.estimate_observed_group) == pytest.approx((p1, p0), abs=1e-15)
        assert row.difference == pytest.approx(p1 - p0, abs=1e-15)


def test_SX150_AUD_005_declaring_01_missing_keeps_level_1_in_metadata():
    raw = pd.DataFrame({"x": [np.nan, np.nan, 1., 2., 3., np.nan], "category": ["01", "1", "01", "1", "1", "01"]})
    v2 = freeze_view(_ds(raw, ("category",)), list(raw), MissingSpec.make(declared={"category": ["01"]}))
    assert v2.var("category").levels == ("1",)                   # v1.5.0: () although "1" is observed three times
    assert v2.var("category").level_labels == ("1",)
    assert v2.values["category"].tolist() == [None, "1", None, "1", "1", None]


def test_SX150_AUD_005_numeric_codes_still_compare_as_numbers_positive_control():
    raw = pd.DataFrame({"x": [np.nan, 1., 2., 3., np.nan, 4.], "g": [1.0, 2.0, 1.0, 2.0, 9.0, 1.0]})
    view = freeze_view(_ds(raw, nominal=("g",)), list(raw), MissingSpec.make(declared={"g": [9]}))   # int 9 vs 9.0
    assert view.var("g").levels == (1.0, 2.0)
    cmp = group_comparisons(view, indicators=["x"], compared=["g"])
    # x observed in rows 1, 2, 3, 5 (g = 2, 1, 2, 1): level 1 is 2 of 4; row 4 (g = 9) is declared missing
    assert cmp[cmp.level == "1"].iloc[0].estimate_observed_group == pytest.approx(2 / 4, abs=1e-15)


def test_SX150_AUD_005_same_level_is_the_storage_typed_identity():
    from statexplore.mi.missingness import level_key, same_level   # new in v1.5.1 (imported here: red run works)

    assert same_level(1.0, 1) and same_level(np.float64(2.0), 2) and not same_level("1", 1.0)
    assert not same_level("01", "1") and same_level("01", "01") and not same_level(None, "01")
    assert not same_level(float("nan"), float("nan")) and not same_level(pd.NA, "01")
    assert level_key("01") != level_key("1") and level_key(1) == level_key(1.0)


# ---------------------------------------------------------------------------------------- plan warnings

CAT = ["01"] * 3 + ["1"] * 20 + ["1.0"] * 10 + [None] * 7      # observed "01" x3, "1" x20, "1.0" x10, 7 missing
XS = [round(0.1 * i - 2.0, 3) for i in range(len(CAT))]


def _plan_data():
    return pd.DataFrame({"x": XS, "cat": CAT})          # default text dtype of the installed pandas


def test_SX150_AUD_005_plan_sparse_level_warning_counts_each_text_level():
    raw = _plan_data()
    view = freeze_view(_ds(raw, ("cat",)), ["x", "cat"])
    rec = recommend(view, ["cat"], auxiliaries=["x"], seed=5, maxit=2)
    sparse = [f for f in assess(rec.plan, view) if f.capability_id == "mi.plan.sparse_category"]
    exp = {lev: sum(1 for c in CAT if c == lev) for lev in ("01", "1", "1.0")}
    assert exp == {"01": 3, "1": 20, "1.0": 10}
    assert [f.detail for f in sparse] == [f"level '01': {exp['01']} observed"]    # v1.5.0: no warning (33 counted)


def test_SX150_AUD_005_plan_separation_warning_by_text_predictor_level():
    # binary target t; predictor p has text levels "01" / "1": every "01" row has t = 0 (quasi-separation)
    p = ["01"] * 6 + ["1"] * 14
    t = [0.0] * 6 + [0.0, 1.0] * 7
    t[-1] = np.nan
    t[-3] = np.nan
    raw = pd.DataFrame({"t": t, "p": p})
    view = freeze_view(_ds(raw, ("p",), nominal=("t",)), ["t", "p"])
    rec = recommend(view, ["t"], auxiliaries=["p"], seed=5, maxit=2)
    sep = [f.detail for f in assess(rec.plan, view) if f.capability_id == "mi.plan.separation"]
    assert "p level '01': one target category only" in sep        # v1.5.0: hidden ("1" rows were counted too)
    assert not any("level '1'" in s for s in sep)


def test_SX150_AUD_005_data_files_encode_text_levels_distinctly():
    raw = _plan_data()
    view = freeze_view(_ds(raw, ("cat",)), ["x", "cat"])
    rec = recommend(view, ["cat"], auxiliaries=["x"], seed=5, maxit=2)
    data, _where = engine.data_files(rec.plan, view)
    rows = data.decode("ascii").splitlines()[1:]
    lev = list(view.var("cat").levels)
    got = [r.split(",")[1] for r in rows]
    want = ["" if c is None else str(lev.index(c) + 1) for c in CAT]
    assert got == want and sorted(set(got) - {""}) == ["1", "2", "3"]


def test_SX150_AUD_005_gui_declared_codes_and_rules_keep_text_codes_as_typed():
    from statexplore.gui.pages.missing_data import parse_codes, parse_rules

    raw = pd.DataFrame({"y": [1.0, 999.0, 2.0], "grade": ["01", "1", "02"]})
    ds = _ds(raw, ("grade",))
    assert parse_codes("grade = 01, 1.0; y = 999", ds) == {"grade": ["01", "1.0"], "y": [999.0]}
    assert parse_codes("grade = 01") == {"grade": [1.0]}           # no dataset: historical behaviour kept
    rule = parse_rules("y: grade == 01", ds)[0]
    assert rule.value == "01"
    view = freeze_view(ds, ["y", "grade"], MissingSpec.make(declared=parse_codes("grade = 01", ds)))
    assert view.var("grade").levels == ("02", "1") and view.state("grade").tolist() == [2, 0, 0]


# ---------------------------------------------------------------------------------------- native R round trip

def test_SX150_AUD_005_native_mice_round_trip_keeps_01_and_1_distinct(tmp_path):
    raw = _plan_data()
    ds = _ds(raw, ("cat",))
    view = freeze_view(ds, ["x", "cat"])
    rec = recommend(view, ["cat"], auxiliaries=["x"], seed=151005, maxit=3)
    plan = rec.plan.with_m(2, recommended=rec.plan.m)
    assert [t.method for t in plan.targets] == ["polyreg"]
    s = engine.run(plan, view, tmp_path / "work", ds=ds)
    assert s.is_complete and s.eligible_for_pooling
    obs = [c is not None for c in CAT]
    for i in range(1, s.m + 1):
        done = s.completed(i)["cat"].tolist()
        assert [d for d, o in zip(done, obs) if o] == [c for c in CAT if c is not None]
        assert set(d for d, o in zip(done, obs) if not o) <= {"01", "1", "1.0"}
    # hand the completed data to R exactly as the app does, then check it with the independent R checker
    csv = tmp_path / "long.csv"
    code, long = s.r_list_script(csv.as_posix(), ds=ds)
    long.to_csv(csv, index=False, lineterminator="\n")
    orig = tmp_path / "original.csv"
    orig.write_bytes(("x,cat\n" + "".join(f"{x!r},{'' if c is None else c}\n" for x, c in zip(XS, CAT)))
                     .encode("utf-8"))
    out = tmp_path / "rt.json"
    alias = view.var("cat").alias
    script = (code + "\n" + (FX / "roundtrip_check.R").read_text(encoding="utf-8") + "\n"
              + f"sx_check({json.dumps(orig.as_posix())}, {json.dumps(alias)}, \"cat\", {json.dumps(out.as_posix())})\n")
    f = tmp_path / "s.R"
    f.write_text(script, encoding="utf-8")
    from statexplore.rbridge.locate import find_rscript, r_library

    lib = str(r_library()).replace(chr(92), "/")
    r = subprocess.run([str(find_rscript()), "--vanilla", "-e", f".libPaths({json.dumps(lib)}); source({json.dumps(f.as_posix())})"],
                       capture_output=True, text=True, timeout=180, env=dict(os.environ, R_LIBS=str(r_library())))
    assert r.returncode == 0, r.stderr
    got = json.loads(out.read_text(encoding="utf-8"))
    assert len(got) == 2
    for i, g in enumerate(got, start=1):
        assert g["is_factor"] and g["levels"] == ["01", "1", "1.0"] and g["original_distinct"] == ["01", "1", "1.0"]
        assert g["observed_identical"] and g["imputed_in_levels"] and g["n_imputed"] == 7
        done = s.completed(i)["cat"].tolist()
        assert g["table"] == {lev: sum(1 for d in done if d == lev) for lev in ("01", "1", "1.0")
                              if any(d == lev for d in done)}
