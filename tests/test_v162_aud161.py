"""v1.6.2 permanent regression cases for AUD161-001 (a blank Excel date counted as a second visit), the five wide-to-long
coding probes and G5-04 (decimal spacing in the inspector).

AUD161-001: `_finite_times` converted a typed date column with pd.to_numeric before protecting missingness, so NaT became
the finite int64 sentinel -2**63 and the date storage ticks were read as the requested units; the occasion index ranked
the missing date first. Expected values come from the audit handoff (StatExplore_161_Independent_Audit.zip,
results/check.py, gui.py, dates311.log, gui.log, probes311.log) and from `_oracle` (tests/test_v161_aud160.py), a
brute-force pure-Python count over plain row tuples; dates are turned into day numbers here with datetime.date arithmetic
(no pandas).
"""
from __future__ import annotations

import datetime as dt
import random

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.structure_checks import inspect
from statexplore.core.derive import DeriveRefused, FilterSpec
from statexplore.core.structure import (LongToWideSpec, ReshapeSpec, TimeCoding, equally_spaced, long_to_wide,
                                        restore_long, wide_to_long)
from tests.test_v161_aud160 import _ds, _oracle, _snapshot

RID = "d03.reshape.invalid_spec"
DAYS = TimeCoding("datetime", units="days", origin="2020-01-01")
NUM = TimeCoding("numeric", units="days")
OCC = TimeCoding("occasion_index")


def _workbook(path, rows) -> str:
    """A genuine Excel workbook: real date cells (number format yyyy-mm-dd) and truly empty cells."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["pid", "t", "y"])
    for i, (pid, t, y) in enumerate(rows, start=2):
        ws.cell(i, 1, pid)
        if t is not None:
            ws.cell(i, 2, t).number_format = "yyyy-mm-dd"
        ws.cell(i, 3, y)
    wb.save(path)
    return str(path)


def _refused(call) -> tuple[str, str]:
    with pytest.raises(DeriveRefused) as e:
        call()
    return e.value.rid, str(e.value)


# ---- AUD161-001: the audit's two-row workbook ------------------------------------------------------------------------

def test_AUD161_001_blank_excel_date_is_no_second_visit(tmp_path):
    from statexplore.core.importers import import_xlsx

    ds = import_xlsx(_workbook(tmp_path / "case.xlsx", [(1, dt.datetime(2020, 1, 1), 5), (1, None, 6)]))
    assert pd.api.types.is_datetime64_any_dtype(ds.raw["t"].dtype)     # the importer keeps a typed date column
    before = _snapshot(ds)
    # v1.6.1: numeric -> 1 eligible person, gap ~9.225e18; occasion index -> ranks [2, 1]
    for coding, word in ((NUM, "numeric"), (OCC, "occasion-index")):
        rid, msg = _refused(lambda c=coding: inspect(ds, ["pid"], "t", ["y"], coding=c))
        assert rid == RID and "calendar dates" in msg and "Date / time coding" in msg and word in msg
        rid, _ = _refused(lambda c=coding: c.encode(ds.raw["t"]))
        assert rid == RID
    # the valid date/time control (unchanged): one missing time, one visit, nobody eligible, no gap
    r = inspect(ds, ["pid"], "t", ["y"], coding=DAYS)
    assert (r.n_rows, r.n_persons, r.missing_time_rows) == (2, 1, 1)
    assert r.distinct_visits == {"y": 1} and r.eligible_distinct == {"y": 0} and r.gap_range is None
    assert r.repeated_eligible == 1                                     # the separate two-row metric stays 1
    assert DAYS.encode(ds.raw["t"]).tolist()[0] == 0.0 and np.isnan(DAYS.encode(ds.raw["t"]).tolist()[1])
    # long -> wide keeps its missing-time refusal
    rid, msg = _refused(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=DAYS)))
    assert rid == RID and "without a time value" in msg
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD161_001_two_real_dates_positive_control(tmp_path):
    from statexplore.core.importers import import_xlsx

    ds = import_xlsx(_workbook(tmp_path / "pos.xlsx", [(1, dt.datetime(2020, 1, 1), 5), (1, dt.datetime(2020, 1, 3), 6)]))
    r = inspect(ds, ["pid"], "t", ["y"], coding=DAYS)
    assert r.distinct_visits == {"y": 2} and r.eligible_distinct == {"y": 1} and r.gap_range == (2.0, 2.0)
    assert r.missing_time_rows == 0
    w = long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=DAYS), confirmed=True)
    assert len(w.raw) == 1 and [c for c in w.raw.columns if c.startswith("y")] == \
        ["y_2020-01-01T00:00:00", "y_2020-01-03T00:00:00"]
    back = restore_long(w)
    assert back["y"].tolist() == [5, 6]


# ---- missing, complete, filtered and all-missing dates vs the brute-force oracle ------------------------------------

def test_AUD161_001_dates_randomized_grid_matches_bruteforce_oracle():
    rng = random.Random(1620)
    origin = dt.date(2020, 1, 1)
    for _case in range(150):
        n = rng.randint(1, 14)
        rows = [(rng.choice(["p1", "p2", "p3", None]), None,
                 rng.choice([dt.date(2020, 1, 1), dt.date(2020, 1, 2), dt.date(2020, 1, 4), dt.date(2020, 1, 8), None]),
                 rng.choice([1.0, 2.0, None]), rng.choice([1.0, 7.0, None])) for _ in range(n)]
        unit = rng.choice(["ns", "us", "ms", "s"])
        t = pd.Series(pd.to_datetime([None if r[2] is None else r[2].isoformat() for r in rows])).dt.as_unit(unit)
        ds = _ds({"pid": [r[0] for r in rows], "t": t, "y": [np.nan if r[3] is None else r[3] for r in rows],
                  "z": [np.nan if r[4] is None else r[4] for r in rows]})
        before = _snapshot(ds)
        r = inspect(ds, ["pid"], "t", ["y", "z"], coding=DAYS)
        o = _oracle([(p, s, None if d is None else float((d - origin).days), y, z) for p, s, d, y, z in rows], False)
        got = {"n_persons": r.n_persons, "incomplete": r.incomplete_key_rows, "missing_time": r.missing_time_rows,
               "gap_range": r.gap_range, "irregular": r.persons_irregular_gaps, "row_metric": r.repeated_eligible,
               "absent": r.absent_cells, "dup_cells": len(r.duplicate_cells), "singletons": len(r.singletons),
               **{f"{m}_{v}": d[v] for v in ("y", "z") for m, d in
                  (("distinct", r.distinct_visits), ("eligible", r.eligible_distinct),
                   ("missing", r.missing_visits), ("conflicts", r.conflicting_cells))}}
        assert got == o, (rows, unit)
        pd.testing.assert_frame_equal(_snapshot(ds), before)
        if t.notna().any() or not len(t):
            with pytest.raises(DeriveRefused):
                inspect(ds, ["pid"], "t", ["y"], coding=NUM)


def test_AUD161_001_filtered_and_all_missing_dates():
    t = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-01", None, "2020-01-05"])
    ds = _ds({"pid": [1, 1, 2, 2, 3], "t": t, "y": [1, 2, 3, 4, 5], "keep": [1, 1, 1, 1, 0]})
    before = _snapshot(ds)
    ds.add_filter(FilterSpec("keep", "==", 1))
    r = inspect(ds, ["pid"], "t", ["y"], coding=DAYS)
    assert (r.n_rows, r.n_rows_filtered_out, r.n_persons, r.missing_time_rows) == (4, 1, 2, 1)
    assert r.eligible_distinct == {"y": 1} and r.gap_range == (1.0, 1.0)
    allmiss = _ds({"pid": [1, 1, 2], "t": pd.Series(pd.to_datetime([None, None, None])), "y": [1, 2, 3]})
    assert pd.api.types.is_datetime64_any_dtype(allmiss.raw["t"].dtype)
    a = inspect(allmiss, ["pid"], "t", ["y"], coding=DAYS)
    assert a.missing_time_rows == 3 and a.eligible_distinct == {"y": 0} and a.gap_range is None
    assert "no person is eligible" in "\n".join(a.lines())
    assert _refused(lambda: inspect(allmiss, ["pid"], "t", ["y"], coding=NUM))[0] == RID
    pd.testing.assert_frame_equal(ds.analysis_frame(list(ds.variables), filtered=False), before)


# ---- resolutions, time zones, durations and object columns (direct series where Excel cannot hold the type) --------

@pytest.mark.parametrize("unit", ["s", "ms", "us", "ns"])
def test_AUD161_001_every_resolution(unit):
    col = pd.Series(pd.to_datetime(["2020-01-01 00:00", None, "2020-01-03 12:00"]).as_unit(unit), name="t")
    before = col.copy(deep=True)
    out = TimeCoding("datetime", units="hours", origin="2020-01-01").encode(col)
    assert out.iloc[0] == 0.0 and np.isnan(out.iloc[1]) and out.iloc[2] == 60.0
    for c in (NUM, OCC):
        assert _refused(lambda c=c: c.encode(col))[0] == RID
    pd.testing.assert_series_equal(col, before)


def test_AUD161_001_timezone_aware_dates():
    col = pd.Series(pd.to_datetime(["2020-03-07 12:00", None, "2020-03-09 12:00"]).tz_localize("America/New_York"),
                    name="t")
    rid, msg = _refused(lambda: DAYS.encode(col))           # naive origin: never assumed to be in the column's zone
    assert rid == RID and "time-zone aware" in msg
    aware = TimeCoding("datetime", units="hours", origin="2020-03-07T12:00-05:00").encode(col)
    assert aware.iloc[0] == 0.0 and np.isnan(aware.iloc[1]) and aware.iloc[2] == 47.0   # DST: 47 elapsed hours
    utc = pd.Series(pd.to_datetime(["2020-01-01", "2020-01-02"]).tz_localize("UTC"), name="t")
    assert TimeCoding("datetime", units="days", origin="2020-01-01T00:00+00:00").encode(utc).tolist() == [0.0, 1.0]
    naive = pd.Series(pd.to_datetime(["2020-01-01"]), name="t")
    assert _refused(lambda: TimeCoding("datetime", units="days", origin="2020-01-01T00:00+00:00").encode(naive))[0] == RID
    for c in (NUM, OCC):
        assert _refused(lambda c=c: c.encode(col))[0] == RID


def test_AUD161_001_durations_and_numbers_are_not_dates():
    td = pd.Series(pd.to_timedelta(["1 day", None, "3 days"]), name="t")
    for c in (NUM, OCC, DAYS):
        rid, msg = _refused(lambda c=c: c.encode(td))
        assert rid == RID and "durations" in msg
    rid, msg = _refused(lambda: DAYS.encode(pd.Series([0.0, 1.0, np.nan], name="t")))
    assert rid == RID and "numeric coding" in msg               # v1.6.1 read numbers as nanoseconds since 1970
    obj = pd.Series([dt.date(2020, 1, 1), None, dt.date(2020, 1, 2)], dtype=object, name="t")
    for c in (NUM, OCC):
        assert "calendar dates" in _refused(lambda c=c: c.encode(obj))[1]
    assert DAYS.encode(obj).tolist()[::2] == [0.0, 1.0]
    per = pd.Series(pd.period_range("2020-01-01", periods=2, freq="D"), name="t")
    assert _refused(lambda: NUM.encode(per))[0] == RID and DAYS.encode(per).tolist() == [0.0, 1.0]
    tstr = pd.Series(["2020-01-01", None, "2020-01-03"], name="t")  # text dates keep the explicit date/time route
    assert DAYS.encode(tstr).tolist()[::2] == [0.0, 2.0]


def test_AUD161_001_numeric_ordered_and_missing_times_unchanged():
    col = pd.Series([0.0, np.nan, 2.0, 7.0], name="t")
    assert NUM.encode(col).tolist()[::2] == [0.0, 2.0] and NUM.encode(col).iloc[3] == 7.0
    assert np.isnan(NUM.encode(col).iloc[1])
    assert OCC.encode(pd.Series([0.0, np.nan, 2.0], name="t")).tolist()[::2] == [1.0, 2.0]
    assert TimeCoding("ordered_visit", levels=["pre", "post"]).encode(pd.Series(["post", None, "pre"])).tolist()[::2] \
        == [2.0, 1.0]
    nullable = pd.Series(pd.array([1, None, 3], dtype="Int64"), name="t")
    assert NUM.encode(nullable).tolist()[::2] == [1.0, 3.0] and np.isnan(NUM.encode(nullable).iloc[1])


# ---- wide-to-long: a declared coding is binding ------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["numeric", "occasion_index"])
@pytest.mark.parametrize("tv", [["0", "bad", "1"], ["0", "Inf"]])
def test_W2L_declared_coding_invalid_values_refused(kind, tv):
    wide = _ds({"pid": [1], **{f"y{i}": [float(i)] for i in range(len(tv))}})
    before = _snapshot(wide)
    spec = ReshapeSpec("pid", {"y": [f"y{i}" for i in range(len(tv))]}, tv,
                       time_coding=TimeCoding(kind, units="days").to_dict())
    assert _refused(lambda: wide_to_long(wide, spec))[0] == RID          # v1.6.1: accepted (provenance only)
    pd.testing.assert_frame_equal(_snapshot(wide), before)


def test_W2L_irregular_occasion_index_refused_numeric_and_labels_kept():
    wide = _ds({"pid": [1], "y0": [0.0], "y1": [1.0], "y2": [2.0]})
    cols = {"y": ["y0", "y1", "y2"]}
    rid, _ = _refused(lambda: wide_to_long(wide, ReshapeSpec("pid", cols, [0, 2, 7], time_coding=OCC.to_dict())))
    assert rid == "d03.time.equidistant_substitution"
    num = wide_to_long(wide, ReshapeSpec("pid", cols, [0, 2, 7], time_coding=NUM.to_dict()))
    assert num.raw["time"].tolist() == [0.0, 2.0, 7.0] and num.provenance[-1]["time_coding"] == NUM.to_dict()
    assert wide_to_long(wide, ReshapeSpec("pid", cols, [0, 1, 2], time_coding=OCC)).raw["time"].tolist() == [0, 1, 2]
    lab = wide_to_long(wide, ReshapeSpec("pid", cols, ["pre", "mid", "post"]))          # uncoded labels (GUI default)
    assert dict(zip(lab.raw["time"], lab.raw["y"])) == {"pre": 0.0, "mid": 1.0, "post": 2.0}
    assert lab.provenance[-1]["time_coding"] is None
    vis = TimeCoding("ordered_visit", levels=["pre", "mid", "post"], continuous=False)
    assert len(wide_to_long(wide, ReshapeSpec("pid", cols, ["pre", "mid", "post"], time_coding=vis.to_dict())).raw) == 3
    assert _refused(lambda: wide_to_long(wide, ReshapeSpec("pid", cols, ["pre", "x", "post"],
                                                           time_coding=vis.to_dict())))[0] == RID
    assert _refused(lambda: wide_to_long(wide, ReshapeSpec("pid", cols, [0, 1, 2],
                                                           time_coding={"kind": "numeric", "bogus": 1})))[0] == RID


# ---- G5-04: the inspector uses the occasion-index spacing tolerance -----------------------------------------------

def test_G5_04_decimal_spacing_regular_and_irregular_control():
    reg = _ds({"pid": [1] * 4, "t": [0, 0.1, 0.2, 0.3], "y": [1, 2, 3, 4]})
    r = inspect(reg, ["pid"], "t", ["y"], coding=NUM)
    assert r.persons_irregular_gaps == 0                                # v1.6.1: 1
    assert r.gap_range == (0.09999999999999998, 0.1)                    # raw gaps are still reported
    assert OCC.encode(reg.raw["t"]).tolist() == [1.0, 2.0, 3.0, 4.0]
    irr = _ds({"pid": [1] * 4, "t": [0, 0.1, 0.2, 0.4], "y": [1, 2, 3, 4]})
    assert inspect(irr, ["pid"], "t", ["y"], coding=NUM).persons_irregular_gaps == 1
    assert _refused(lambda: OCC.encode(irr.raw["t"]))[0] == "d03.time.equidistant_substitution"
    assert equally_spaced([]) and equally_spaced([1.0]) and not equally_spaced([1.0, 1.0 + 1e-9])


# ---- GUI: the inspector dialog with the audit workbook (the refusal is shown in the report pane, no dialog) ---------

def test_AUD161_001_gui_inspector_refuses_numeric_and_keeps_date_control(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core.importers import import_xlsx
    from statexplore.gui.longitudinal_dialogs import LongitudinalInspectorDialog

    def no_dialog(*a, **k):
        raise AssertionError("the inspector must report in its pane, not open a dialog")

    for name in ("question", "warning", "critical", "information"):
        monkeypatch.setattr(QMessageBox, name, no_dialog)
    ds = import_xlsx(_workbook(tmp_path / "case.xlsx", [(1, dt.datetime(2020, 1, 1), 5), (1, None, 6)]))
    dlg = LongitudinalInspectorDialog(ds)
    qtbot.addWidget(dlg)
    dlg.person.setCurrentIndex(dlg.person.findData("pid"))
    dlg.time.setCurrentIndex(dlg.time.findData("t"))
    for i in range(dlg.values.count()):
        if dlg.values.item(i).data(Qt.UserRole) == "y":
            dlg.values.item(i).setCheckState(Qt.Checked)
    assert dlg.kind.currentData() == "numeric" and dlg.units.text() == "days"
    dlg.run_inspect()
    text = dlg.report.toPlainText()
    assert text.startswith("Refused:") and "Date / time coding" in text and "[d03.reshape.invalid_spec]" in text
    assert "9.22" not in text and "eligible): y 1" not in text
    dlg.kind.setCurrentIndex(dlg.kind.findData("datetime"))
    dlg.origin.setText("2020-01-01")
    dlg.run_inspect()
    text = dlg.report.toPlainText()
    assert "Rows with a missing time value (excluded from the visit checks below): 1" in text
    assert "repeated-measures eligible): y 0 -- no person is eligible" in text
    assert "Row count, not visits: persons with >= 2 rows holding an observed value: 1" in text
    assert "gaps between distinct times" not in text
    dlg.run_wide()
    assert dlg.report.toPlainText().startswith("Refused:") and dlg.result_dataset is None
