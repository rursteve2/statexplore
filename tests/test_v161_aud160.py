"""v1.6.1 permanent regression cases for AUD160-001 / -002 (longitudinal inspector) and AUD160-003 (time coding).

AUD160-001: incomplete person keys were counted as persons; duplicate and missing times inflated eligibility and gaps.
AUD160-002: a declared nesting was ignored unless local ids were observed to be reused.
AUD160-003: TimeCoding.encode accepted +/-inf and turned non-numeric occasion-index values into missing.

Expected values come from the audit handoff (StatExplore_v1.6.1_Consolidated_Correction_Handoff, reproduce*.py) and from
`_oracle`, a brute-force pure-Python count over plain row tuples that shares no code with the pandas implementation.
"""
from __future__ import annotations

import math
import random
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.structure_checks import inspect
from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.derive import DeriveRefused, FilterSpec
from statexplore.core.importers import _infer_meta
from statexplore.core.structure import LongToWideSpec, ReshapeSpec, TimeCoding, long_to_wide, wide_to_long

NUM = TimeCoding("numeric", units="days")


def _ds(data: dict, index=None) -> Dataset:
    f = pd.DataFrame(data, index=index)
    return Dataset(f, [_infer_meta(i, c, f[c]) for i, c in enumerate(f)], SourceInfo("synthetic.csv", "csv"))


def _snapshot(ds: Dataset) -> pd.DataFrame:
    return ds.analysis_frame(list(ds.variables), filtered=False).copy(deep=True)


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


# ---- AUD160-001 / -002: the audit's own reproductions ------------------------------------------------------------------

def test_AUD160_001_audit_example_persons_eligibility_gaps():
    ds = _ds({"pid": [1, 1, 2, 2, 3, 3, None, None], "visit": [0, 0, 0, 1, 0, None, 0, 1], "y": range(1, 9)})
    before = _snapshot(ds)
    r = inspect(ds, ["pid"], "visit", ["y"], coding=NUM)
    assert r.n_rows == 8 and r.n_persons == 3                       # v1.6.0: 4 (the missing key counted as a person)
    assert r.incomplete_key_rows == 2 and r.incomplete_key_by_column == {"pid": 2}
    assert r.missing_time_rows == 1
    assert r.eligible_distinct == {"y": 1}                          # v1.6.0 reported 4 (row-based)
    assert r.gap_range == (1.0, 1.0)                                # v1.6.0: (0, 1) from the duplicate time
    assert r.distinct_visits == {"y": 4}                            # (1,0) (2,0) (2,1) (3,0)
    assert len(r.duplicate_cells) == 1 and r.ties == 1
    assert r.conflicting_cells == {"y": 1} and r.conflicting_persons == {"y": 1}   # OWN-161-04: counted once, flagged
    assert r.repeated_eligible == 3                                 # the row-count metric, kept and relabelled
    text = "\n".join(r.lines())
    assert "incomplete person key" in text and "missing time value" in text and "conflicting" in text
    assert "Row count, not visits" in text and "repeated-measures eligible): y 1" in text
    pd.testing.assert_frame_equal(_snapshot(ds), before)            # reported, never repaired


def test_AUD160_002_declared_nesting_defines_key_without_observed_reuse():
    ds = _ds({"pid": [1, 1, 2, 2], "site": ["A", None, "B", "B"], "visit": [0, 1, 0, 1], "y": [1, 2, 3, 4]})
    before = _snapshot(ds)
    r = inspect(ds, ["pid"], "visit", ["y"], group="site", nested=True, coding=NUM)
    assert r.key == ["site", "pid"] and r.key_kind == "nested_declared"   # v1.6.0: key pid only
    assert r.incomplete_key_rows == 1 and r.incomplete_key_by_column == {"site": 1, "pid": 0}
    assert r.n_persons == 2 and r.eligible_distinct == {"y": 1}          # v1.6.0: eligible 2
    assert r.singletons == [("A", 1)]
    # the same data without a declared nesting keeps the v1.6.0 meaning (pid is the key; no reuse observed)
    u = inspect(ds, ["pid"], "visit", ["y"], group="site", nested=False, coding=NUM)
    assert u.key == ["pid"] and u.key_kind == "globally_unique" and u.eligible_distinct == {"y": 2}
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD160_002_nesting_with_reuse_and_long_to_wide_use_the_same_key():
    ds = _ds({"pid": [1, 1, 1, 1], "site": ["A", "A", "B", "B"], "visit": [0, 1, 0, 1], "y": [1, 2, 3, 4]})
    r = inspect(ds, ["pid"], "visit", ["y"], group="site", nested=True, coding=NUM)
    assert r.key_kind == "nested_reused" and r.n_persons == 2 and r.eligible_distinct == {"y": 2}
    wide = long_to_wide(ds, LongToWideSpec(["pid"], "visit", ["y"], time_coding=NUM, group="site", nested=True))
    assert wide.provenance[-1]["person_key"] == r.key and len(wide.raw) == r.n_persons


# ---- AUD160-001: required regression cases -----------------------------------------------------------------------------

def test_AUD160_001_identical_duplicates_count_once_without_conflict():
    ds = _ds({"pid": [1, 1, 1], "t": [0, 0, 1], "y": [5, 5, 6]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert len(r.duplicate_cells) == 1 and r.ties == 0 and r.conflicting_cells == {"y": 0}
    assert r.eligible_distinct == {"y": 1} and r.distinct_visits == {"y": 2} and r.gap_range == (1.0, 1.0)


def test_AUD160_001_duplicate_with_one_missing_value_is_a_tie_not_a_conflict():
    ds = _ds({"pid": [1, 1, 1], "t": [0, 0, 1], "y": [5, None, 6]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.ties == 1 and r.conflicting_cells == {"y": 0} and r.eligible_distinct == {"y": 1}


def test_AUD160_001_conflicting_duplicates_alone_do_not_make_a_person_eligible():
    ds = _ds({"pid": [1, 1, 2, 2], "t": [0, 0, 0, 1], "y": [1, 9, 2, 3]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.conflicting_cells == {"y": 1} and r.conflicting_persons == {"y": 1}
    assert r.eligible_distinct == {"y": 1} and r.repeated_eligible == 2


def test_AUD160_001_missing_outcome_and_multiple_outcomes():
    ds = _ds({"pid": [1, 1, 1, 2, 2], "t": [0, 1, 2, 0, 1], "y": [1, None, 3, 4, 5], "z": [1, None, None, None, 2]})
    r = inspect(ds, ["pid"], "t", ["y", "z"], coding=NUM)
    assert r.missing_visits == {"y": 1, "z": 3}
    assert r.distinct_visits == {"y": 4, "z": 2} and r.eligible_distinct == {"y": 2, "z": 0}
    assert "y 2, z 0" in "\n".join(r.lines())


def test_AUD160_001_irregular_schedule_uses_distinct_times():
    ds = _ds({"pid": [1, 1, 1, 1, 2, 2], "t": [0, 1, 1, 3, 0, 2], "y": [1, 2, 2, 3, 4, 5]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.gap_range == (1.0, 2.0) and r.persons_irregular_gaps == 1   # pid 1: gaps 1, 2 (no 0 from the duplicate)
    assert r.absent_cells == 3                                           # schedule {0,1,2,3}: pid1 misses 2, pid2 1 and 3


def test_AUD160_001_no_eligible_subjects():
    ds = _ds({"pid": [1, 2, 3, None], "t": [0, 0, None, 1], "y": [1, 2, 3, 4]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.n_persons == 3 and r.eligible_distinct == {"y": 0} and r.gap_range is None
    assert "no person is eligible" in "\n".join(r.lines())


def test_AUD160_001_filtered_rows_are_reported_and_not_counted():
    ds = _ds({"pid": [1, 1, 2, 2, 3], "t": [0, 1, 0, 1, 0], "y": [1, 2, 3, 4, 5], "keep": [1, 1, 1, 0, 1]})
    before = _snapshot(ds)
    ds.add_filter(FilterSpec("keep", "==", 1))
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.n_rows == 4 and r.n_rows_filtered_out == 1 and r.eligible_distinct == {"y": 1}
    assert "1 more excluded by the active filter" in "\n".join(r.lines())
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD160_001_missing_group_without_nesting_still_identifies_the_person():
    ds = _ds({"pid": [1, 1], "site": [None, "A"], "t": [0, 1], "y": [1, 2]})
    r = inspect(ds, ["pid"], "t", ["y"], group="site", coding=NUM)
    assert r.incomplete_key_rows == 0 and r.n_persons == 1 and r.eligible_distinct == {"y": 1}
    n = inspect(ds, ["pid"], "t", ["y"], group="site", nested=True, coding=NUM)
    assert n.incomplete_key_rows == 1 and n.n_persons == 1 and n.eligible_distinct == {"y": 0}


def present_all(timed, key):
    return {(key(r), r[2]) for r in timed}


def _oracle(rows: list[tuple], nested: bool) -> dict:
    """Brute force over (pid, site, t, y, z) tuples; no pandas."""
    key = (lambda r: (r[1], r[0])) if nested else (lambda r: (r[0],))
    keyed = [r for r in rows if not any(_missing(x) for x in key(r))]
    timed = [r for r in keyed if not _missing(r[2])]
    persons = {key(r) for r in keyed}
    out = {"n_persons": len(persons), "incomplete": len(rows) - len(keyed), "missing_time": len(keyed) - len(timed)}
    gmin = gmax = None
    irregular = 0
    for p in persons:
        ts = sorted({r[2] for r in timed if key(r) == p})
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        if gaps:
            gmin = min(gaps) if gmin is None else min(gmin, min(gaps))
            gmax = max(gaps) if gmax is None else max(gmax, max(gaps))
        irregular += len(set(gaps)) > 1
    out["gap_range"] = None if gmin is None else (float(gmin), float(gmax))
    out["irregular"] = irregular
    for i, v in ((3, "y"), (4, "z")):
        cells = {(key(r), r[2]) for r in timed if not _missing(r[i])}
        out[f"distinct_{v}"] = len(cells)
        out[f"eligible_{v}"] = sum(1 for p in persons if sum(1 for c in cells if c[0] == p) >= 2)
        out[f"missing_{v}"] = sum(1 for r in timed if _missing(r[i]))
        conflicts = 0
        for c in {(key(r), r[2]) for r in timed}:
            vals = {r[i] for r in timed if (key(r), r[2]) == c and not _missing(r[i])}
            conflicts += len(vals) > 1
        out[f"conflicts_{v}"] = conflicts
    out["dup_cells"] = sum(1 for c in present_all(timed, key) if sum(1 for r in timed if (key(r), r[2]) == c) > 1)
    out["singletons"] = sum(1 for p in persons if sum(1 for r in keyed if key(r) == p) == 1)
    out["row_metric"] = sum(1 for p in persons if sum(1 for r in keyed if key(r) == p and not _missing(r[3])) >= 2)
    sched = sorted({r[2] for r in timed})
    present = {(key(r), r[2]) for r in timed}
    out["absent"] = sum(1 for p in persons for t in sched if (p, t) not in present)
    return out


@pytest.mark.parametrize("nested", [False, True])
def test_AUD160_001_002_randomized_grid_matches_bruteforce_oracle(nested):
    rng = random.Random(1610 + nested)
    for _case in range(150):
        n = rng.randint(1, 14)
        rows = [(rng.choice(["p1", "p2", "p3", "p4", None]), rng.choice(["A", "B", None]),
                 rng.choice([0.0, 1.0, 2.0, 4.0, None]), rng.choice([1.0, 2.0, 3.0, None]),
                 rng.choice([1.0, 7.0, None])) for _ in range(n)]
        ds = _ds({"pid": [r[0] for r in rows], "site": [r[1] for r in rows],
                  "t": [np.nan if r[2] is None else r[2] for r in rows],
                  "y": [np.nan if r[3] is None else r[3] for r in rows],
                  "z": [np.nan if r[4] is None else r[4] for r in rows]})
        before = _snapshot(ds)
        r = inspect(ds, ["pid"], "t", ["y", "z"], group="site", nested=nested, coding=NUM)
        o = _oracle(rows, nested)
        got = {"n_persons": r.n_persons, "incomplete": r.incomplete_key_rows, "missing_time": r.missing_time_rows,
               "gap_range": r.gap_range, "irregular": r.persons_irregular_gaps, "row_metric": r.repeated_eligible,
               "absent": r.absent_cells, "dup_cells": len(r.duplicate_cells), "singletons": len(r.singletons),
               **{f"{m}_{v}": d[v] for v in ("y", "z") for m, d in
                  (("distinct", r.distinct_visits), ("eligible", r.eligible_distinct),
                   ("missing", r.missing_visits), ("conflicts", r.conflicting_cells))}}
        assert got == o, (rows, nested)
        pd.testing.assert_frame_equal(_snapshot(ds), before)
        # review G5-02 / G5-09: the same rows under a non-unique index label give the same report
        dsi = _ds({c: ds.raw[c].tolist() for c in ("pid", "site", "t", "y", "z")}, index=[i // 2 for i in range(n)])
        ri = inspect(dsi, ["pid"], "t", ["y", "z"], group="site", nested=nested, coding=NUM)
        assert (ri.lines(), ri.ties) == (r.lines(), r.ties), (rows, nested)


# ---- AUD160-003: time coding --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["numeric", "occasion_index"])
@pytest.mark.parametrize("bad", [["0", "bad", "1"], [0.0, float("inf")], [float("-inf"), 0.0, 1.0],
                                 ["0", "inf", "1"], [0.0, 1.0, "x"]])
def test_AUD160_003_invalid_non_missing_times_refused(kind, bad):
    col = pd.Series(bad, dtype=object)
    with pytest.raises(DeriveRefused) as e:
        TimeCoding(kind, units="days").encode(col)
    assert e.value.rid == "d03.reshape.invalid_spec"
    assert col.tolist() == bad                                          # the input is never modified


@pytest.mark.parametrize("kind", ["numeric", "occasion_index"])
def test_AUD160_003_valid_controls_and_missing_kept(kind):
    tc = TimeCoding(kind, units="days")
    even = tc.encode(pd.Series([0.0, 2.0, np.nan, 4.0, 2.0]))
    assert even.tolist()[:2] == ([0.0, 2.0] if kind == "numeric" else [1.0, 2.0]) and math.isnan(even.tolist()[2])
    assert tc.encode(pd.Series(["1", "2", None])).tolist()[:2] == ([1.0, 2.0] if kind == "numeric" else [1.0, 2.0])
    single = tc.encode(pd.Series([5.0, 5.0, np.nan]))                  # one distinct time
    assert single.tolist()[:2] == ([5.0, 5.0] if kind == "numeric" else [1.0, 1.0])
    if kind == "numeric":
        assert tc.encode(pd.Series([0.0, 1.0, 3.0])).tolist() == [0.0, 1.0, 3.0]      # irregular is fine as numeric
    else:
        with pytest.raises(DeriveRefused) as e:                        # existing typed refusal unchanged
            tc.encode(pd.Series([0.0, 1.0, 3.0]))
        assert e.value.rid == "d03.time.equidistant_substitution"


def test_AUD160_003_other_codings_unchanged():
    assert TimeCoding("ordered_visit", levels=["a", "b"]).encode(pd.Series(["b", None, "a"])).tolist()[::2] == [2.0, 1.0]
    d = TimeCoding("datetime", units="days", origin="2025-01-01").encode(pd.Series(["2025-01-03", None]))
    assert d.tolist()[0] == 2.0 and math.isnan(d.tolist()[1])
    with pytest.raises(DeriveRefused):
        TimeCoding("ordered_visit", levels=[1, 2]).encode(pd.Series([1, float("inf")]))


def test_AUD160_003_downstream_inspector_and_reshape_refuse_without_mutation():
    ds = _ds({"pid": [1, 1, 2, 2], "t": [0.0, float("inf"), 0.0, 1.0], "y": [1, 2, 3, 4]})
    before = _snapshot(ds)
    for call in (lambda: inspect(ds, ["pid"], "t", ["y"], coding=NUM),
                 lambda: inspect(ds, ["pid"], "t", ["y"], coding=TimeCoding("occasion_index")),
                 lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=NUM)),
                 lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=TimeCoding("occasion_index")))):
        with pytest.raises(DeriveRefused) as e:
            call()
        assert e.value.rid == "d03.reshape.invalid_spec"
    pd.testing.assert_frame_equal(_snapshot(ds), before)
    wide = _ds({"id": [1, 2], "y_1": [1.0, 2.0], "y_2": [3.0, 4.0]})
    for tv in ([1.0, float("inf")], [float("nan"), 2.0]):
        with pytest.raises(DeriveRefused) as e:
            wide_to_long(wide, ReshapeSpec("id", {"y": ["y_1", "y_2"]}, tv))
        assert e.value.rid == "d03.reshape.invalid_spec"
    ok = wide_to_long(wide, ReshapeSpec("id", {"y": ["y_1", "y_2"]}, [1, 2]))
    assert len(ok.raw) == 4


def test_AUD160_gui_inspector_reports_incomplete_rows_and_refuses_infinite_time(qtbot):
    from PySide6.QtCore import Qt

    from statexplore.gui.longitudinal_dialogs import LongitudinalInspectorDialog

    def run(ds):
        dlg = LongitudinalInspectorDialog(ds)
        qtbot.addWidget(dlg)
        dlg.person.setCurrentIndex(dlg.person.findData("pid"))
        dlg.time.setCurrentIndex(dlg.time.findData("visit"))
        dlg.units.setText("days")
        for i in range(dlg.values.count()):
            if dlg.values.item(i).data(Qt.UserRole) == "y":
                dlg.values.item(i).setCheckState(Qt.Checked)
        dlg.run_inspect()
        return dlg.report.toPlainText()

    text = run(_ds({"pid": [1, 1, 2, 2, 3, 3, None, None], "visit": [0, 0, 0, 1, 0, None, 0, 1], "y": range(1, 9)}))
    assert "3 persons" in text and "incomplete person key" in text and "repeated-measures eligible): y 1" in text
    text = run(_ds({"pid": [1, 1], "visit": [0.0, float("inf")], "y": [1, 2]}))
    assert text.startswith("Refused:") and "non-finite" in text


# ---- v1.6.1 review R1 findings ---------------------------------------------------------------------------------------

def test_R1_F1_imported_text_visits_ordered_coding_and_missing_visit(tmp_path):
    from statexplore.core.importers import import_file

    p = tmp_path / "visits.csv"
    p.write_text("pid,visit,y\n1,a,1\n1,b,2\n2,a,3\n2,,4\n", encoding="utf-8")
    ds = import_file(p)
    tc = TimeCoding("ordered_visit", levels=["a", "b"], continuous=False)
    enc = tc.encode(ds.analysis_column("visit"))
    assert enc.tolist()[:3] == [1.0, 2.0, 1.0] and math.isnan(enc.tolist()[3])
    r = inspect(ds, ["pid"], "visit", ["y"], coding=tc)
    assert r.missing_time_rows == 1 and r.eligible_distinct == {"y": 1}
    with pytest.raises(DeriveRefused) as e:                      # a missing visit has no wide column: typed refusal
        long_to_wide(ds, LongToWideSpec(["pid"], "visit", ["y"], time_coding=tc))
    assert e.value.rid == "d03.reshape.invalid_spec"
    p2 = tmp_path / "visits2.csv"
    p2.write_text("pid,visit,y\n1,a,1\n1,b,2\n2,a,3\n", encoding="utf-8")
    wide = long_to_wide(import_file(p2), LongToWideSpec(["pid"], "visit", ["y"], time_coding=tc))
    assert len(wide.raw) == 2


def test_R1_F1_nullable_dtypes_keep_missing():
    col = pd.Series(["a", pd.NA, "b"], dtype="string")
    out = TimeCoding("ordered_visit", levels=["a", "b"]).encode(col)
    assert out.tolist()[0] == 1.0 and math.isnan(out.tolist()[1]) and out.tolist()[2] == 2.0
    num = TimeCoding("numeric", units="d").encode(pd.Series([1.0, pd.NA, 3.0], dtype="Float64"))
    assert num.tolist()[0] == 1.0 and math.isnan(num.tolist()[1])


def test_R1_F2_occasion_rank_uses_included_rows_but_validates_all():
    ds = _ds({"pid": [1, 1, None], "t": [0.0, 2.0, 1.0], "y": [1, 2, 3]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=TimeCoding("occasion_index"))
    assert r.gap_range == (1.0, 1.0) and r.incomplete_key_rows == 1
    bad = _ds({"pid": [1, 1, None], "t": [0.0, 2.0, float("inf")], "y": [1, 2, 3]})
    with pytest.raises(DeriveRefused) as e:
        inspect(bad, ["pid"], "t", ["y"], coding=TimeCoding("occasion_index"))
    assert "non-finite" in str(e.value) and "t:" in str(e.value)


def test_R1_F3_ambiguous_key_hides_visit_conflicts_and_eligibility():
    ds = _ds({"pid": [1, 1, 1, 1], "site": ["A", "A", "B", "B"], "t": [0, 1, 0, 1], "y": [1, 2, 3, 4]})
    r = inspect(ds, ["pid"], "t", ["y"], group="site", coding=NUM)
    text = "\n".join(r.lines())
    assert r.key_kind == "reused_undeclared" and "not reported while the person key is ambiguous" in text
    assert "repeated-measures eligible" not in text and "conflicting observed" not in text


# ---- fresh-context review G5 (v1.6.1) -----------------------------------------------------------------------------------

def test_G5_02_non_unique_index_identical_duplicates_are_no_tie_or_conflict():
    ds = _ds({"pid": [1, 1, 2, 2], "t": [0.0, 0.0, 0.0, 1.0], "y": [5.0, 5.0, 1.0, 2.0]}, index=[0, 1, 0, 1])
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert len(r.duplicate_cells) == 1 and r.ties == 0 and r.conflicting_cells == {"y": 0}
    assert r.eligible_distinct == {"y": 1}


def test_G5_03_no_value_variable_means_no_tie():
    r = inspect(_ds({"pid": [1, 1], "t": [0.0, 0.0]}), ["pid"], "t", [], coding=NUM)
    assert len(r.duplicate_cells) == 1 and r.ties == 0


@pytest.mark.parametrize("tv", [[1, None], [pd.NA, 2], [pd.NaT, 2], [Decimal("Infinity"), 2], [1, Decimal("NaN")]])
def test_G5_01_declared_time_values_missing_or_non_finite_refused(tv):
    wide = _ds({"id": [1, 2], "y_1": [1.0, 2.0], "y_2": [3.0, 4.0]})
    before = _snapshot(wide)
    with pytest.raises(DeriveRefused) as e:
        wide_to_long(wide, ReshapeSpec("id", {"y": ["y_1", "y_2"]}, tv))
    assert e.value.rid == "d03.reshape.invalid_spec"
    pd.testing.assert_frame_equal(_snapshot(wide), before)
    for ok in ([Decimal("1"), Decimal("2")], ["pre", "post"]):
        assert len(wide_to_long(wide, ReshapeSpec("id", {"y": ["y_1", "y_2"]}, ok)).raw) == 4


@pytest.mark.parametrize("kind", ["numeric", "occasion_index"])
def test_G5_05_integer_beyond_float_range_is_a_typed_refusal(kind):
    with pytest.raises(DeriveRefused) as e:
        TimeCoding(kind, units="d").encode(pd.Series([0, 10 ** 400], dtype=object, name="t"))
    assert e.value.rid == "d03.reshape.invalid_spec"
