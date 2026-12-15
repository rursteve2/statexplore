"""v1.6.0 D03: long <-> wide reshape with provenance, explicit time coding, longitudinal inspector.

Oracle: PF106 `oracle_pf106.py` (pure Python, committed with expected files before this code ran)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from statexplore.analysis.structure_checks import connected_components, inspect
from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.derive import DeriveRefused
from statexplore.core.importers import _infer_meta
from statexplore.core.project import Project
from statexplore.core.structure import LongToWideSpec, ReshapeSpec, TimeCoding, long_to_wide, restore_long, wide_to_long

PF = Path(__file__).resolve().parent / "fixtures" / "v160" / "PF106_longitudinal"
VISITS = TimeCoding("ordered_visit", levels=[1, 2, 3, 4, 5], continuous=False)


def _ds(name: str) -> Dataset:
    df = pd.read_csv(PF / name, dtype={"site": str, "pid": str, "date": str, "rater": str, "target": str})
    return Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo(name, "csv"))


def _cell(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), 6)


def _expected_wide():
    return pd.read_csv(PF / "expected_wide.csv", dtype={"pid": str})


def test_D03_long_to_wide_matches_oracle_and_records_absent():
    wide = long_to_wide(_ds("long.csv"), LongToWideSpec(["pid"], "visit", ["y"], time_coding=VISITS), confirmed=True)
    exp = _expected_wide()
    got = wide.analysis_frame(list(wide.variables), filtered=False)
    assert list(got.columns) == list(exp.columns)
    assert got["pid"].tolist() == exp["pid"].tolist()
    for c in exp.columns[1:]:
        assert [_cell(v) for v in got[c]] == [_cell(v) for v in exp[c]], c
    prov = wide.provenance[-1]
    assert prov["absent"] == [[p, str(v)] for p, v in json.loads((PF / "expected_absent.json").read_text())]
    assert prov["confirmed_by_user"] and prov["aggregate"] is None and prov["time_coding"]["kind"] == "ordered_visit"


def test_D03_roundtrip_long_wide_long_is_identity():
    long = _ds("long.csv")
    wide = long_to_wide(long, LongToWideSpec(["pid"], "visit", ["y", "x"], time_coding=VISITS))
    back = restore_long(wide)
    src = pd.read_csv(PF / "long.csv", dtype={"pid": str})
    a = sorted((r.pid, str(int(r.visit)), _cell(r.y), _cell(r.x)) for r in src.itertuples())
    b = sorted((r.pid, r.visit, _cell(r.y), _cell(r.x)) for r in back.itertuples())
    assert a == b                                      # keys, times, values; missing kept, absent not recreated


def test_D03_roundtrip_wide_long_wide_with_declared_absent(tmp_path):
    exp = _expected_wide()
    wd = Dataset(exp, [_infer_meta(i, c, exp[c]) for i, c in enumerate(exp.columns)], SourceInfo("w.csv", "csv"))
    absent = json.loads((PF / "expected_absent.json").read_text())
    long = wide_to_long(wd, ReshapeSpec("pid", {"y": [f"y_{v}" for v in range(1, 6)]}, [1, 2, 3, 4, 5],
                                        time_name="visit", absent=absent))
    src = pd.read_csv(PF / "long.csv", dtype={"pid": str})
    assert len(long.raw) == len(src)
    assert sorted((r.pid, int(r.visit), _cell(r.y)) for r in long.raw.itertuples()) == \
        sorted((r.pid, int(r.visit), _cell(r.y)) for r in src.itertuples())
    again = long_to_wide(long, LongToWideSpec(["pid"], "visit", ["y"], time_coding=VISITS))
    got = again.analysis_frame(list(again.variables), filtered=False)
    for c in exp.columns[1:]:
        assert [_cell(v) for v in got[c]] == [_cell(v) for v in exp[c]], c
    assert long.provenance[-1]["op"] == "wide_to_long" and len(long.provenance[-1]["absent"]) == len(absent)
    p = tmp_path / "long.sxp"
    Project(again).save(p)
    assert Project.open(p).dataset.provenance == again.provenance


def test_D03_duplicate_cells_refused_unless_explicit_aggregation():
    ds = _ds("long_dups.csv")
    with pytest.raises(DeriveRefused) as e:
        long_to_wide(ds, LongToWideSpec(["pid"], "visit", ["y"], time_coding=VISITS))
    assert e.value.rid == "d03.reshape.duplicate_cell" and "3 cell(s)" in e.value.detail
    wide = long_to_wide(ds, LongToWideSpec(["pid"], "visit", ["y"], time_coding=VISITS, aggregate="mean"))
    src = pd.read_csv(PF / "long_dups.csv", dtype={"pid": str})
    sub = src[(src.pid == "S01-1") & (src.visit == 4)]["y"]
    got = wide.analysis_frame(["pid", "y_4"], filtered=False).set_index("pid").loc["S01-1", "y_4"]
    assert abs(got - sub.mean()) <= 1e-10 * max(1, abs(sub.mean()))
    assert wide.provenance[-1]["aggregate"] == "mean" and wide.provenance[-1]["aggregated_cells"] == 3


def test_D03_refusals_row_order_nesting_equidistant():
    ds = _ds("long.csv")
    with pytest.raises(DeriveRefused) as e:
        long_to_wide(ds, LongToWideSpec(["pid"], "", ["y"]))
    assert e.value.rid == "d03.time.row_order_inferred"
    with pytest.raises(DeriveRefused) as e:
        wide_to_long(ds, ReshapeSpec("pid", {"y": ["y", "x"]}, []))
    assert e.value.rid == "d03.time.row_order_inferred"
    with pytest.raises(DeriveRefused) as e:
        long_to_wide(ds, LongToWideSpec(["local_id"], "visit", ["y"], time_coding=VISITS, group="site"))
    assert e.value.rid == "d03.keys.ambiguous_nesting"
    nested = long_to_wide(ds, LongToWideSpec(["local_id"], "visit", ["y"], time_coding=VISITS, group="site",
                                             nested=True))
    assert len(nested.raw) == 300 and list(nested.raw.columns[:2]) == ["site", "local_id"]
    with pytest.raises(DeriveRefused) as e:
        TimeCoding("occasion_index").encode(ds.analysis_column("day"))
    assert e.value.rid == "d03.time.equidistant_substitution"
    assert TimeCoding("occasion_index").encode(ds.analysis_column("visit")).tolist() == \
        ds.analysis_column("visit").tolist()                       # visits 1..5 are equally spaced
    for bad in (TimeCoding("numeric"), TimeCoding("datetime", units="months", origin="2025-01-01"),
                TimeCoding("datetime", units="days", origin="not a date"), TimeCoding("ordered_visit", levels=[1, 1])):
        with pytest.raises(DeriveRefused):
            bad.validate()


def test_D03_time_coding_datetime_units_origin():
    ds = _ds("long.csv")
    t = TimeCoding("datetime", units="days", origin="2025-01-01").encode(ds.analysis_column("date"))
    assert t.tolist() == ds.analysis_column("day").astype(float).tolist()
    w = TimeCoding("datetime", units="weeks", origin="2025-01-01").encode(ds.analysis_column("date"))
    assert all(abs(a * 7 - b) < 1e-9 for a, b in zip(w, t))


def test_D03_inspector_matches_oracle():
    exp = json.loads((PF / "expected_inspect.json").read_text())
    ds = _ds("long.csv")
    rep = inspect(ds, ["pid"], "day", ["y"], coding=TimeCoding("numeric", units="days"))
    assert rep.n_rows == exp["n_rows"] and rep.n_persons == exp["n_persons_global"]
    assert [k[0] for k in rep.singletons] == exp["singletons"]
    assert rep.persons_irregular_gaps == exp["persons_irregular_gaps"] and rep.missing_visits["y"] == exp["missing_visits"]
    assert inspect(ds, ["pid"], "visit", ["y"], coding=VISITS).absent_cells == exp["absent_cells"]
    loc = inspect(ds, ["local_id"], "visit", ["y"], group="site", coding=VISITS)
    assert loc.key_kind == "reused_undeclared" and loc.local_ids_reused == exp["local_ids_reused_across_sites"]
    assert loc.n_local_ids == exp["n_local_ids"] and any("ambiguous_nesting" in n for n in loc.notes)
    nest = inspect(ds, ["local_id"], "visit", ["y"], group="site", nested=True, coding=VISITS)
    assert nest.key_kind == "nested_reused" and nest.n_persons == exp["n_persons_global"]
    dups = inspect(_ds("long_dups.csv"), ["pid"], "visit", ["y"], coding=VISITS)
    assert sorted([k[0], int(t), n] for k, t, n in dups.duplicate_cells) == exp["duplicate_cells_long_dups"]
    assert dups.ties == 3 and rep.lines()


def test_D03_crossed_components_union_find():
    exp = json.loads((PF / "expected_inspect.json").read_text())
    comps = connected_components(_ds("crossed.csv"), "rater", "target")
    assert sorted(len(c) for c in comps) == exp["crossed_component_sizes"]
