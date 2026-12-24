"""Internal v1.6.4 permanent regression cases for AUD163-001 (invalid UTC offset fields accepted as shifted valid times)
and AUD163-002 (distinct fall-back instants in object storage merged by the Date / time cache).

AUD163-001: `_FIXED_DATETIME` accepted any two digits for the offset minutes and pandas normalised them into the hour
(+01:60 -> +02:00, +00:99 -> +01:39, -0060 -> -01:00), for observations and origins alike; the review workbook
(05:30Z and 08:30+01:60, origin 05:30Z) counted a second visit 3,600 s later. Expected: the signed offset fields are
validated BEFORE parsing (hours 00-23, minutes 00-59, both signs, +HH:MM and +HHMM), a typed d03.reshape.invalid_spec
refusal naming the offset, no dataset written, the source unchanged; Z, fractional seconds, minute 59 and the hour
boundaries stay valid, and the +02:00 control still gives 3,600 s.

AUD163-002: `TimeCoding._encode_datetime` cached by (type(v), v); Python equality ignores `fold` for two datetimes that
share one tzinfo, so America/New_York 2025-11-02 01:30 fold 0 (05:30 UTC) and fold 1 (06:30 UTC) took the first value
seen ([0, 0] or [3600, 3600] by row order). Expected: two distinct visits in both orders, one eligible person, a 3,600 s
gap; genuine duplicates, the same instant written differently, filters, tz-aware pandas storage and explicit offset text
keep their meaning; a naive wall time is never given a zone.

Expected values come from the review package (in/hist163/out offsets.py, excel.py, boundaries.py and logs) and from
plain-Python oracles (datetime / timezone arithmetic), never from the code under test.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import os
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis.structure_checks import inspect  # noqa: E402
from statexplore.core.derive import DeriveRefused, FilterSpec  # noqa: E402
from statexplore.core.structure import (LongToWideSpec, ReshapeSpec, TimeCoding, long_to_wide, restore_long,  # noqa: E402
                                        wide_to_long)
from tests.test_v161_aud160 import _ds, _snapshot  # noqa: E402

RID = "d03.reshape.invalid_spec"
UTC = dt.timezone.utc
NY = ZoneInfo("America/New_York")
ORIGIN = "2025-11-02T05:30:00Z"
SECS = TimeCoding("datetime", units="seconds", origin=ORIGIN)
F0 = dt.datetime(2025, 11, 2, 1, 30, tzinfo=NY, fold=0)          # 05:30 UTC (EDT, -04:00)
F1 = dt.datetime(2025, 11, 2, 1, 30, tzinfo=NY, fold=1)          # 06:30 UTC (EST, -05:00)
O_UTC = dt.datetime(2025, 11, 2, 5, 30, tzinfo=UTC)


def _refused(call) -> tuple[str, str]:
    with pytest.raises(DeriveRefused) as e:
        call()
    return e.value.rid, str(e.value)


def _oracle_offset(sign: str, hh: int, mm: int) -> dt.timezone:
    d = dt.timedelta(hours=hh, minutes=mm)
    return dt.timezone(-d if sign == "-" else d)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _workbook(path: Path, rows) -> Path:
    """A genuine Excel workbook with literal TEXT cells in t (the review's excel.py layout)."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["pid", "t", "y"])
    for r in rows:
        ws.append(list(r))
    wb.save(path)
    return path


def _dialog(qtbot, ds, origin: str, units: str = "seconds"):
    from PySide6.QtCore import Qt

    from statexplore.gui.longitudinal_dialogs import LongitudinalInspectorDialog

    dlg = LongitudinalInspectorDialog(ds)
    qtbot.addWidget(dlg)
    dlg.time.setCurrentIndex(dlg.time.findData("t"))
    dlg.kind.setCurrentIndex(dlg.kind.findData("datetime"))
    dlg.units.setText(units)
    dlg.origin.setText(origin)
    for i in range(dlg.values.count()):
        if dlg.values.item(i).data(Qt.UserRole) == "y":
            dlg.values.item(i).setCheckState(Qt.Checked)
    return dlg


# ==== AUD163-001: offset fields validated before parsing ===============================================================

BASE = "2025-11-02T08:30:00"
INVALID = ["+01:60", "-01:60", "+0160", "-0160", "+00:99", "-00:99", "+0099", "-0099", "+00:60", "-0060",
           "+24:00", "-24:00", "+2400", "-2400", "+99:00", "+9900", "+24:60"]
VALID = [("+", 1, 59, ":"), ("-", 1, 59, ":"), ("+", 1, 59, ""), ("-", 1, 59, ""), ("+", 0, 0, ":"), ("-", 0, 0, ""),
         ("+", 23, 59, ":"), ("-", 23, 59, ":"), ("+", 23, 59, ""), ("-", 23, 59, ""), ("+", 14, 0, ":"),
         ("-", 12, 0, ":"), ("+", 5, 45, ""), ("-", 3, 30, ":"), ("+", 2, 0, ":")]


@pytest.mark.parametrize("suffix", INVALID)
def test_AUD163_001_invalid_offset_refused_for_observation_and_origin(suffix):
    field = "minutes must be 00-59" if int(suffix[-2:]) > 59 else "hours must be 00-23"
    rid, msg = _refused(lambda: SECS.encode(pd.Series([BASE + suffix], name="t")))
    assert rid == RID and repr(suffix) in msg and field in msg and "t: " in msg and "(1 row(s))" in msg, msg
    origin = TimeCoding("datetime", units="seconds", origin=BASE + suffix)
    for call in (origin.validate, lambda: origin.encode(pd.Series([ORIGIN]))):
        rid, msg = _refused(call)
        assert rid == RID and "origin" in msg and repr(suffix) in msg and field in msg, msg


@pytest.mark.parametrize("sign,hh,mm,colon", VALID)
def test_AUD163_001_valid_offsets_minute_59_hour_boundaries_exact(sign, hh, mm, colon):
    suffix = f"{sign}{hh:02d}{colon}{mm:02d}"
    instant = dt.datetime(2025, 11, 2, 8, 30, tzinfo=_oracle_offset(sign, hh, mm))
    exp = (instant - O_UTC).total_seconds()
    assert SECS.encode(pd.Series([BASE + suffix])).tolist() == [exp]
    as_origin = TimeCoding("datetime", units="seconds", origin=BASE + suffix)
    assert as_origin.encode(pd.Series([ORIGIN])).tolist() == [-exp]


def test_AUD163_001_z_fractional_seconds_and_offset_changes_kept():
    col = pd.Series(["2025-11-02T05:30:00Z", "2025-11-02T05:30:00.25Z", "2025-11-02T07:30:00.000001+02:00",
                     "2025-11-02T01:30:00-0400", "2025-11-02T01:30:00-05:00", "2025-11-02 05:30Z",
                     "2025-11-02T08:30:00.123456789+01:59"])
    got = SECS.encode(col).tolist()
    assert got[:6] == [0.0, 0.25, 1e-06, 0.0, 3600.0, 0.0]
    assert got[6] == pytest.approx(3660.0 + 0.123456789, abs=1e-9)            # +01:59 -> 06:31:00.123456789Z
    frac_origin = TimeCoding("datetime", units="seconds", origin="2025-11-02T05:30:00.5+00:00")
    assert frac_origin.encode(pd.Series(["2025-11-02T05:30:01Z"])).tolist() == [0.5]


def test_AUD163_001_review_workbook_xlsx_inspector_refused_no_writes_control_3600(qtbot, tmp_path, monkeypatch):
    """The review's excel.py workbook, imported with import_xlsx and inspected through the GUI dialog and the API."""
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core.importers import import_xlsx

    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a) or QMessageBox.No)

    for suffix, rid_expected in (("+01:60", True), ("+00:99", True), ("+0160", True), ("-0060", True),
                                 ("+02:00", False)):
        path = _workbook(tmp_path / f"case{abs(hash(suffix))}.xlsx",
                         [(1, "2025-11-02T05:30:00Z", 5), (1, "2025-11-02T08:30:00" + suffix, 6)])
        sha = _sha(path)
        ds = import_xlsx(path)
        before = _snapshot(ds)
        assert ds.raw["t"].tolist() == ["2025-11-02T05:30:00Z", "2025-11-02T08:30:00" + suffix]   # text kept
        dlg = _dialog(qtbot, ds, ORIGIN)
        dlg.run_inspect()
        text = dlg.report.toPlainText()
        dlg.run_wide()                                  # refused before the confirmation question: nothing created
        if rid_expected:
            assert text.startswith("Refused:") and repr(suffix) in text and RID in text, text
            assert dlg.report.toPlainText().startswith("Refused:") and getattr(dlg, "result_dataset", None) is None
            assert not asked                                         # refused before any confirmation question
            assert _refused(lambda: inspect(ds, ["pid"], "t", ["y"], coding=SECS))[0] == RID
        else:
            assert "repeated-measures eligible): y 1" in text and "gaps between distinct times 3600 to 3600" in text
            assert len(asked) == 1 and getattr(dlg, "result_dataset", None) is None       # preview offered, declined
            r = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
            assert r.gap_range == (3600.0, 3600.0) and r.eligible_distinct == {"y": 1} and not r.duplicate_cells
        pd.testing.assert_frame_equal(_snapshot(ds), before)
        assert _sha(path) == sha                                                   # source file untouched


def test_AUD163_001_csv_both_signs_compact_and_colon_refused_source_unchanged(tmp_path):
    from statexplore.core.importers import import_file

    p = tmp_path / "offsets.csv"
    p.write_bytes(b"pid,t,y\n1,2025-11-02T05:30:00Z,5\n1,2025-11-02T08:30:00-0160,6\n2,2025-11-02T05:30:00Z,1\n"
                  b"2,2025-11-02T07:30:00+02:00,2\n")
    sha = _sha(p)
    ds = import_file(p)
    before = _snapshot(ds)
    rid, msg = _refused(lambda: inspect(ds, ["pid"], "t", ["y"], coding=SECS))
    assert rid == RID and "'-0160'" in msg and "minutes must be 00-59" in msg
    assert _refused(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS)))[0] == RID
    ok = tmp_path / "ok.csv"
    ok.write_bytes(b"pid,t,y\n1,2025-11-02T05:30:00Z,5\n1,2025-11-02T08:30:00+0200,6\n")
    r = inspect(import_file(ok), ["pid"], "t", ["y"], coding=SECS)
    assert r.gap_range == (3600.0, 3600.0) and r.eligible_distinct == {"y": 1}
    pd.testing.assert_frame_equal(_snapshot(ds), before)
    assert _sha(p) == sha and ds.raw["t"].tolist()[1] == "2025-11-02T08:30:00-0160"


def test_AUD163_001_long_to_wide_refused_and_valid_control_round_trip():
    bad = _ds({"pid": [1.0, 1.0], "t": ["2025-11-02T05:30:00Z", "2025-11-02T08:30:00+01:60"], "y": [5.0, 6.0]})
    before = _snapshot(bad)
    rid, msg = _refused(lambda: long_to_wide(bad, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS)))
    assert rid == RID and "'+01:60'" in msg
    bad_origin = TimeCoding("datetime", units="seconds", origin="2025-11-02T05:30:00+00:99")
    ok = _ds({"pid": [1.0, 1.0], "t": ["2025-11-02T05:30:00Z", "2025-11-02T08:30:00+02:00"], "y": [5.0, 6.0]})
    assert _refused(lambda: long_to_wide(ok, LongToWideSpec(["pid"], "t", ["y"], time_coding=bad_origin)))[0] == RID
    pd.testing.assert_frame_equal(_snapshot(bad), before)
    w = long_to_wide(ok, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS))
    prov = w.provenance[-1]
    assert [o for o, _ in prov["times"]] == [0.0, 3600.0]
    labels = [lab for _, lab in prov["times"]]
    assert SECS.encode(pd.Series(labels)).tolist() == [0.0, 3600.0]                # replay of the recorded labels
    back = restore_long(w)
    assert back["t"].tolist() == ok.raw["t"].tolist() and back["y"].tolist() == [5.0, 6.0]


def test_AUD163_001_wide_to_long_declared_schedule_and_origin_refused_before_write():
    wide = _ds({"pid": [1.0, 2.0], "m0": [1.0, 3.0], "m1": [2.0, 4.0]})
    before = _snapshot(wide)
    for tv, coding in ((["2025-11-02T05:30:00Z", "2025-11-02T08:30:00+01:60"], SECS),
                       (["2025-11-02T05:30:00Z", "2025-11-02T08:30:00-0099"], SECS),
                       (["2025-11-02T05:30:00Z", "2025-11-02T08:30:00+02:00"],
                        TimeCoding("datetime", units="seconds", origin="2025-11-02T05:30:00+0160"))):
        rid, msg = _refused(lambda v=tv, c=coding: wide_to_long(wide, ReshapeSpec("pid", {"y": ["m0", "m1"]}, v,
                                                                                 time_coding=c.to_dict())))
        assert rid == RID and "invalid UTC offset" in msg, msg
    pd.testing.assert_frame_equal(_snapshot(wide), before)
    long = wide_to_long(wide, ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["2025-11-02T05:30:00Z",
                                                                      "2025-11-02T08:30:00+02:00"],
                                          time_coding=SECS.to_dict()))
    assert SECS.encode(long.raw["time"]).tolist() == [0.0, 3600.0, 0.0, 3600.0]


def test_AUD163_001_persistence_reopen_and_replay(tmp_path):
    """Save / reopen keeps the invalid source text exactly and the reopened data is still refused; a valid +02:00
    reshape replays identically after reopen; a provenance label with an invalid offset (as an earlier build could have
    recorded it) is refused on replay, never re-read as a shifted time."""
    from statexplore.core.project import Project

    bad = _ds({"pid": [1.0, 1.0], "t": ["2025-11-02T05:30:00Z", "2025-11-02T08:30:00+01:60"], "y": [5.0, 6.0]})
    p = tmp_path / "bad.sxp"
    Project(bad).save(p)
    back = Project.open(p).dataset
    pd.testing.assert_frame_equal(back.raw, bad.raw)
    assert _refused(lambda: inspect(back, ["pid"], "t", ["y"], coding=SECS))[0] == RID
    ok = _ds({"pid": [1.0, 1.0], "t": ["2025-11-02T05:30:00Z", "2025-11-02T08:30:00+02:00"], "y": [5.0, 6.0]})
    w = long_to_wide(ok, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS), confirmed=True)
    q = tmp_path / "wide.sxp"
    Project(w).save(q)
    wb = Project.open(q).dataset
    prov = wb.provenance[-1]
    coding = TimeCoding(**prov["time_coding"])
    assert coding.encode(pd.Series([lab for _, lab in prov["times"]])).tolist() == [o for o, _ in prov["times"]] \
        == [0.0, 3600.0]
    pd.testing.assert_frame_equal(restore_long(wb), restore_long(w))
    old = [lab.replace("+02:00", "+01:60") for _, lab in prov["times"]]
    assert _refused(lambda: coding.encode(pd.Series(old)))[0] == RID


# ==== AUD163-002: fall-back folds in object storage ====================================================================

def _fold_ds(times, pids=None, y=None, **extra):
    n = len(times)
    data = {"pid": pids or [1.0] * n, "t": pd.Series(times, dtype=object), "y": y or [float(i + 5) for i in range(n)]}
    data.update(extra)
    return _ds(data)


def test_AUD163_002_plain_python_oracle():
    assert F0 == F1 and hash(F0) == hash(F1)                 # why (type, value) merged them
    assert F0.astimezone(UTC) == O_UTC and (F1.astimezone(UTC) - F0.astimezone(UTC)).total_seconds() == 3600.0


@pytest.mark.parametrize("order", ["fold0_first", "fold1_first"])
def test_AUD163_002_both_orders_two_visits_one_eligible_3600(order):
    times = [F0, F1] if order == "fold0_first" else [F1, F0]
    exp = [0.0, 3600.0] if order == "fold0_first" else [3600.0, 0.0]
    ds = _fold_ds(times)
    before = _snapshot(ds)
    assert ds.raw["t"].dtype == object
    assert SECS.encode(ds.raw["t"]).tolist() == exp
    r = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
    assert r.distinct_visits == {"y": 2} and r.eligible_distinct == {"y": 1} and r.gap_range == (3600.0, 3600.0)
    assert r.duplicate_cells == [] and r.persons_irregular_gaps == 0
    pd.testing.assert_frame_equal(_snapshot(ds), before)


@pytest.mark.parametrize("dup", [0, 1])
def test_AUD163_002_genuine_duplicate_of_each_fold_counted_once(dup):
    f = (F0, F1)[dup]
    ds = _fold_ds([F0, F1, f], y=[5.0, 6.0, 7.0])
    enc = SECS.encode(ds.raw["t"]).tolist()
    assert enc == [0.0, 3600.0, 3600.0 * dup]
    r = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
    assert r.duplicate_cells == [((1.0,), 3600.0 * dup, 2)] and r.conflicting_cells == {"y": 1}
    assert r.distinct_visits == {"y": 2} and r.eligible_distinct == {"y": 1} and r.gap_range == (3600.0, 3600.0)
    assert _refused(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS)))[0] \
        == "d03.reshape.duplicate_cell"


def test_AUD163_002_multiple_people_and_filter_excluding_one_fold():
    ds = _fold_ds([F1, F0, F0, F1, F0], pids=[1.0, 1.0, 2.0, 2.0, 3.0], y=[1.0, 2.0, 3.0, 4.0, 5.0],
                  keep=[1.0, 1.0, 1.0, 0.0, 1.0])
    before = _snapshot(ds)
    r = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
    assert r.n_persons == 3 and r.eligible_distinct == {"y": 2} and r.distinct_visits == {"y": 5}
    assert r.gap_range == (3600.0, 3600.0) and r.duplicate_cells == []
    ds.add_filter(FilterSpec("keep", "==", 1.0))                # excludes person 2's fold-1 row
    f = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
    assert f.n_rows_filtered_out == 1 and f.eligible_distinct == {"y": 1} and f.distinct_visits == {"y": 4}
    assert sorted(f.singletons) == [(2.0,), (3.0,)]
    w = long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS))
    assert [o for o, _ in w.provenance[-1]["times"]] == [0.0, 3600.0] and len(w.provenance[-1]["absent"]) == 2
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD163_002_same_instant_expressed_differently_is_one_time():
    fixed_est = dt.datetime(2025, 11, 2, 1, 30, tzinfo=dt.timezone(dt.timedelta(hours=-5)))
    utc = dt.datetime(2025, 11, 2, 6, 30, tzinfo=UTC)
    ts = pd.Timestamp("2025-11-02 01:30").tz_localize(NY, ambiguous=False)       # pandas: False = standard time (EST)
    ds = _fold_ds([F0, F1, fixed_est, utc, ts], y=[1.0, 2.0, 2.0, 2.0, 2.0])
    assert SECS.encode(ds.raw["t"]).tolist() == [0.0, 3600.0, 3600.0, 3600.0, 3600.0]
    r = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
    assert r.duplicate_cells == [((1.0,), 3600.0, 4)] and r.conflicting_cells == {"y": 0}
    assert r.distinct_visits == {"y": 2} and r.eligible_distinct == {"y": 1}
    micro = _fold_ds([F1, F1.replace(microsecond=1)])
    m = SECS.encode(micro.raw["t"]).tolist()
    assert m[0] == 3600.0 and m[1] == pytest.approx(3600.000001, abs=1e-9) and m[1] > m[0]


def test_AUD163_002_controls_tz_aware_pandas_and_explicit_offset_text():
    native = pd.Series([F0, F1])
    assert str(native.dtype).startswith("datetime64") and native.dt.tz is not None
    assert SECS.encode(native).tolist() == [0.0, 3600.0]
    for text in (["2025-11-02T01:30:00-04:00", "2025-11-02T01:30:00-05:00"], [F0.isoformat(), F1.isoformat()]):
        assert SECS.encode(pd.Series(text)).tolist() == [0.0, 3600.0]
        assert SECS.encode(pd.Series(text[::-1])).tolist() == [3600.0, 0.0]
    r = inspect(_fold_ds([F0.isoformat(), F1.isoformat()]), ["pid"], "t", ["y"], coding=SECS)
    assert r.eligible_distinct == {"y": 1} and r.gap_range == (3600.0, 3600.0)


def test_AUD163_002_naive_civil_time_never_given_a_zone():
    n0, n1 = dt.datetime(2025, 11, 2, 1, 30, fold=0), dt.datetime(2025, 11, 2, 1, 30, fold=1)
    naive = _fold_ds([n0, n1])
    civil = TimeCoding("datetime", units="seconds", origin="2025-11-02T01:30:00")
    assert civil.encode(naive.raw["t"]).tolist() == [0.0, 0.0]             # one civil time: no DST rule assumed
    r = inspect(naive, ["pid"], "t", ["y"], coding=civil)
    assert r.duplicate_cells == [((1.0,), 0.0, 2)] and r.eligible_distinct == {"y": 0}
    rid, msg = _refused(lambda: SECS.encode(naive.raw["t"]))               # aware origin, naive values
    assert rid == RID and "without a time zone" in msg
    rid, msg = _refused(lambda: SECS.encode(pd.Series([F0, n1], dtype=object)))
    assert rid == RID and "never assumed" in msg


def test_AUD163_002_nonexistent_wall_time_keeps_v163_behaviour_R164_02():
    # Review R164-02: the spring-gap refusal was outside the brief and inconsistent across storage types (native
    # tz-aware storage, pd.Timestamp objects and save / reopen all accepted the same value). Reverted: an aware wall time
    # skipped by a spring-forward change keeps the v1.6.3 (45b4b87) result, Python's own instant (utcoffset by fold).
    # Refusing it is owner question OWN-164-02. This test documents the current behaviour.
    gap = dt.datetime(2025, 3, 9, 2, 30, tzinfo=NY)                       # skipped by the spring-forward change
    coding = TimeCoding("datetime", units="seconds", origin="2025-03-09T07:00:00Z")
    for fold in (0, 1):
        g = gap.replace(fold=fold)
        oracle = (g.astimezone(UTC) - dt.datetime(2025, 3, 9, 7, 0, tzinfo=UTC)).total_seconds()
        assert oracle == (1800.0, -1800.0)[fold]                          # 07:30Z (EST offset) / 06:30Z (EDT offset)
        assert coding.encode(pd.Series([g], dtype=object)).tolist() == [oracle]
    ok = pd.Series([dt.datetime(2025, 3, 9, 1, 30, tzinfo=NY), dt.datetime(2025, 3, 9, 3, 30, tzinfo=NY)],
                   dtype=object)
    assert coding.encode(ok).tolist() == [-1800.0, 1800.0]                 # 06:30Z (EST) and 07:30Z (EDT)
    # wall arithmetic across the gap (accepted by 45b4b87): 01:30 + 1 h is the gap wall time 02:30 -> 07:30Z
    step = dt.datetime(2025, 3, 9, 1, 30, tzinfo=NY) + dt.timedelta(hours=1)
    assert coding.encode(pd.Series([dt.datetime(2025, 3, 9, 1, 30, tzinfo=NY), step], dtype=object)).tolist() \
        == [-1800.0, 1800.0]
    # R164-09: a gap wall time as the origin is accepted as in v1.6.3 (no generic "not a fixed date" refusal)
    og = TimeCoding("datetime", units="seconds", origin=gap)
    assert og.encode(pd.Series(["2025-03-09T07:30:00Z"])).tolist() == [0.0]


class _NoDst(dt.tzinfo):
    """A fixed-offset tzinfo whose dst() returns None (allowed by the datetime protocol)."""
    def __init__(self, hours):
        self._o = dt.timedelta(hours=hours)

    def utcoffset(self, d):
        return self._o

    def dst(self, d):
        return None

    def tzname(self, d):
        return "NODST"


def test_AUD163_002_tzinfo_dst_none_encodes_as_v163_R164_03():
    # Review R164-03: the zone round trip raised a raw ValueError (fromutc: non-None dst() result required); 45b4b87
    # encoded [0, 3600]. Plain-Python oracle: utcoffset only.
    a = dt.datetime(2025, 11, 2, 1, 30, tzinfo=_NoDst(-4))
    b = dt.datetime(2025, 11, 2, 1, 30, tzinfo=_NoDst(-5))
    assert (a.astimezone(UTC) - O_UTC).total_seconds() == 0.0 and (b.astimezone(UTC) - O_UTC).total_seconds() == 3600.0
    assert SECS.encode(pd.Series([a, b], dtype=object)).tolist() == [0.0, 3600.0]


def test_AUD163_002_fixed_timestamp_nat_is_a_missing_date_R164_08():
    from statexplore.core.structure import _fixed_timestamp
    assert _fixed_timestamp(pd.NaT) == "a missing date (NaT)"            # 45b4b87 text; was a raw ValueError
    assert SECS.encode(pd.Series([F0, pd.NaT, None, F1], dtype=object)).tolist()[::3] == [0.0, 3600.0]


def test_AUD163_002_aware_range_ends_keep_v163_values():
    # review round 1 (probe "aware year 1 underflow / 9999 overflow"): ce425e22 refused these as out of range because
    # astimezone(UTC) overflows; 45b4b87 encoded them. Oracle: naive wall-clock difference minus the UTC offset.
    base = dt.datetime(2025, 11, 2, 5, 30)
    for v in (dt.datetime(1, 1, 1, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=5))),
              dt.datetime(9999, 12, 31, 23, 0, tzinfo=dt.timezone(dt.timedelta(hours=-5)))):
        oracle = (v.replace(tzinfo=None) - base).total_seconds() - v.utcoffset().total_seconds()
        assert SECS.encode(pd.Series([v], dtype=object)).tolist() == [oracle]

@pytest.mark.parametrize("order", [0, 1])
def test_AUD163_002_long_to_wide_two_columns_and_round_trip(order):
    times = [F0, F1] if order == 0 else [F1, F0]
    ds = _fold_ds(times + [F0], pids=[1.0, 1.0, 2.0], y=[5.0, 6.0, 7.0])
    w = long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=SECS))
    prov = w.provenance[-1]
    assert [o for o, _ in prov["times"]] == [0.0, 3600.0]
    assert [lab for _, lab in prov["times"]] == [str(F0), str(F1)] and str(F0) != str(F1)
    labs = [lab for _, lab in prov["times"]]
    assert w.raw[f"y_{labs[0]}"].tolist() == [5.0 if order == 0 else 6.0, 7.0]
    assert w.raw[f"y_{labs[1]}"].tolist()[0] == (6.0 if order == 0 else 5.0)
    assert SECS.encode(pd.Series(labs)).tolist() == [0.0, 3600.0]          # recorded labels replay to the same times
    back = restore_long(w)
    assert len(back) == 3 and SECS.encode(back["t"]).tolist() == sorted(SECS.encode(ds.raw["t"]).tolist()[:2]) + [0.0]


def test_AUD163_002_wide_to_long_declared_folds_and_persistence(tmp_path):
    from statexplore.core.project import Project

    wide = _ds({"pid": [1.0, 2.0], "m0": [1.0, 3.0], "m1": [2.0, 4.0]})
    for tv, exp in (([F0, F1], [0.0, 3600.0]), ([F1, F0], [3600.0, 0.0])):
        long = wide_to_long(wide, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv, time_coding=SECS.to_dict()))
        enc = SECS.encode(long.raw["time"]).tolist()
        assert sorted(enc) == [0.0, 0.0, 3600.0, 3600.0]
        assert SECS.encode(pd.Series(long.provenance[-1]["time_values"], dtype=object)).tolist() == exp
        p = tmp_path / f"w{exp[0]:.0f}.sxp"
        Project(long).save(p)
        back = Project.open(p).dataset
        pd.testing.assert_frame_equal(back.raw, long.raw)
        assert SECS.encode(back.raw["time"]).tolist() == enc
    ds = _fold_ds([F1, F0])
    enc = SECS.encode(ds.raw["t"]).tolist()
    p = tmp_path / "objects.sxp"
    Project(ds).save(p)
    back = Project.open(p).dataset
    assert SECS.encode(back.raw["t"]).tolist() == enc == [3600.0, 0.0]       # identical before save and after reopen
    rb = inspect(back, ["pid"], "t", ["y"], coding=SECS)
    assert rb.eligible_distinct == {"y": 1} and rb.gap_range == (3600.0, 3600.0)


def test_AUD163_002_route_exposure_production_routes_supply_no_object_aware_datetimes(tmp_path):
    """Route documentation (passes on both builds): Excel date cells arrive as naive datetime64 storage, CSV and text
    cells as strings, SPSS DATETIME as naive datetime64 and a reopened project as typed datetime64 storage; only a
    Dataset built through the Python API can hold object-dtype aware datetimes."""
    from openpyxl import Workbook

    from statexplore.core.importers import import_file, import_xlsx
    from statexplore.core.project import Project

    wb = Workbook()
    ws = wb.active
    ws.append(["pid", "t", "u", "y"])
    ws.append([1, dt.datetime(2025, 11, 2, 1, 30), "2025-11-02T01:30:00-04:00", 5])
    ws.append([1, dt.datetime(2025, 11, 2, 1, 30, fold=1), "2025-11-02T01:30:00-05:00", 6])
    wb.save(tmp_path / "w.xlsx")
    x = import_xlsx(tmp_path / "w.xlsx")
    assert str(x.raw["t"].dtype).startswith("datetime64") and getattr(x.raw["t"].dt, "tz", None) is None
    assert not pd.api.types.is_object_dtype(x.raw["u"].dtype) and x.raw["u"].tolist()[1].endswith("-05:00")
    (tmp_path / "c.csv").write_bytes(b"pid,t,y\n1,2025-11-02T01:30:00-04:00,5\n1,2025-11-02T01:30:00-05:00,6\n")
    c = import_file(tmp_path / "c.csv")
    assert not pd.api.types.is_object_dtype(c.raw["t"].dtype)
    assert SECS.encode(c.raw["t"]).tolist() == [0.0, 3600.0]
    obj = _fold_ds([F0, F1])
    Project(obj).save(tmp_path / "o.sxp")
    back = Project.open(tmp_path / "o.sxp").dataset
    assert str(back.raw["t"].dtype).startswith("datetime64") and back.raw["t"].dt.tz is not None
    pyreadstat = pytest.importorskip("pyreadstat")
    df = pd.DataFrame({"pid": [1.0, 1.0], "t": pd.to_datetime(["2025-11-02 01:30", "2025-11-02 02:30"]),
                       "y": [5.0, 6.0]})
    pyreadstat.write_sav(df, str(tmp_path / "s.sav"))
    s = import_file(tmp_path / "s.sav")
    assert str(s.raw["t"].dtype).startswith("datetime64") and getattr(s.raw["t"].dt, "tz", None) is None
