"""v1.6.3 permanent regression cases for AUD162-001 (clock-dependent dates and origins under the Date / time coding),
AUD162-002 (wide-to-long declared date coding accepted numeric / mixed schedules) and INT-162-10 (AR(1) advisory note
computed from date storage ticks).

AUD162-001: `TimeCoding.validate` / `_encode_datetime` handed text and origins to pandas, which resolves "now" / "today"
against the wall clock (and time-only text against today's date), so identical cells could become different instants and
the same input gave different times on every call. Expected values come from the review package
(StatExplore_v1.6.2_Audit_and_Correction_Package.zip, out/labels.py, fixed.py, clock.py, extra.py and their logs) and
from plain datetime.date arithmetic. Every case is run twice with a pause between, so a clock-dependent result fails.
"""
from __future__ import annotations

import datetime as dt
import time

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.structure_checks import inspect
from statexplore.core.derive import DeriveRefused
from statexplore.core.structure import (LongToWideSpec, ReshapeSpec, TimeCoding, long_to_wide, restore_long,
                                        wide_to_long)
from tests.test_v161_aud160 import _ds, _snapshot

RID = "d03.reshape.invalid_spec"
DAYS = TimeCoding("datetime", units="days", origin="2020-01-01")
SECS = TimeCoding("datetime", units="seconds", origin="2020-01-01")


def _refused(call) -> tuple[str, str]:
    with pytest.raises(DeriveRefused) as e:
        call()
    return e.value.rid, str(e.value)


def _text_workbook(path, rows) -> str:
    """A genuine Excel workbook with literal TEXT cells in t (the review's labels.py / fixed.py layout)."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["pid", "t", "y"])
    for pid, t, y in rows:
        ws.append([pid, t, y])
    wb.save(path)
    return str(path)


def _twice(call):
    a = call()
    time.sleep(0.05)
    return a, call()


# ---- AUD162-001: relative dates, origins and time-only text --------------------------------------------------------

def test_AUD162_001_now_text_twice_is_refused_not_two_visits(tmp_path):
    from statexplore.core.importers import import_xlsx

    ds = import_xlsx(_text_workbook(tmp_path / "now.xlsx", [(1, "now", 5), (1, "now", 6)]))
    before = _snapshot(ds)
    for coding in (DAYS, SECS):
        for _ in range(3):        # the review's repeat runs: never an instant, a gap or an eligible person
            rid, msg = _refused(lambda c=coding: inspect(ds, ["pid"], "t", ["y"], coding=c))
            assert rid == RID and "'now'" in msg and "fixed, complete" in msg and "(2 row(s))" in msg
            rid, _ = _refused(lambda c=coding: c.encode(ds.raw["t"]))
            assert rid == RID
        rid, _ = _refused(lambda c=coding: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=c)))
        assert rid == RID
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD162_001_fixed_date_text_duplicate_counts_once(tmp_path):
    from statexplore.core.importers import import_xlsx

    ds = import_xlsx(_text_workbook(tmp_path / "fixed.xlsx", [(1, "2020-01-01", 5), (1, "2020-01-01", 6)]))
    r1, r2 = _twice(lambda: inspect(ds, ["pid"], "t", ["y"], coding=SECS))
    for r in (r1, r2):
        assert r.distinct_visits == {"y": 1} and r.eligible_distinct == {"y": 0} and r.gap_range is None
        assert r.repeated_eligible == 1           # the separate row-count metric (two rows) is unchanged
    assert r1.lines() == r2.lines()
    a, b = _twice(lambda: SECS.encode(ds.raw["t"]).tolist())
    assert a == b == [0.0, 0.0]


def test_AUD162_001_two_distinct_dates_and_text_dates_positive_control(tmp_path):
    from statexplore.core.importers import import_xlsx

    ds = import_xlsx(_text_workbook(tmp_path / "two.xlsx", [(1, "2020-01-01", 5), (1, "2020-01-03", 6)]))
    r = inspect(ds, ["pid"], "t", ["y"], coding=DAYS)
    assert r.distinct_visits == {"y": 2} and r.eligible_distinct == {"y": 1} and r.gap_range == (2.0, 2.0)
    assert _twice(lambda: SECS.encode(ds.raw["t"]).tolist()) == ([0.0, 172800.0], [0.0, 172800.0])


@pytest.mark.parametrize("origin", ["now", "today", "Now", " today ", "yesterday", "tomorrow", "2020-01", "2020",
                                    "12:00", "01/02/2020", "Jan 1 2020", "NaT", "", None, "2020-02-30"])
def test_AUD162_001_clock_dependent_partial_or_invalid_origin_refused(origin):
    tc = TimeCoding("datetime", units="days", origin=origin)
    rid, msg = _refused(tc.validate)
    assert rid == RID and "origin" in msg
    rid, _ = _refused(lambda: tc.encode(pd.Series(pd.to_datetime(["2020-01-01", None]))))
    assert rid == RID


@pytest.mark.parametrize("origin, expect", [
    ("2020-01-01", [0.0, 2.0]), ("2020-01-01 00:00", [0.0, 2.0]), ("2020-01-01T00:00:00", [0.0, 2.0]),
    ("2019-12-31T12:00", [0.5, 2.5]), ("2020-01-01T00:00:00.000000001", [-1e-9 / 86400, 2.0 - 1e-9 / 86400])])
def test_AUD162_001_fixed_origins_are_deterministic(origin, expect):
    col = pd.Series(pd.to_datetime(["2020-01-01", "2020-01-03"]))
    a, b = _twice(lambda: TimeCoding("datetime", units="days", origin=origin).encode(col).tolist())
    assert a == b and a == pytest.approx(expect, abs=1e-15)


@pytest.mark.parametrize("values, word", [
    (["now", "now"], "'now'"), (["today"], "'today'"), (["12:00"], "'12:00'"), (["2020-01"], "'2020-01'"),
    (["2020"], "'2020'"), (["01/02/2020"], "'01/02/2020'"), (["2020-02-30"], "valid calendar date"),
    (["2020-01-01", "now"], "'now'"), ([dt.time(12, 0)], "time of day"), ([dt.timedelta(days=1)], "duration"),
    ([True, False], "true / false"), ([0, 1], "a number"), ([dt.datetime(2020, 1, 1), 1], "a number"),
    (["2020-01-01T00:00Z", "2020-01-02"], "same form"), ([""], "fixed, complete")])
def test_AUD162_001_002_invalid_values_refused_before_parsing(values, word):
    for col in (pd.Series(values, dtype=object, name="t"),):
        rid, msg = _refused(lambda c=col: DAYS.encode(c))
        assert rid == RID and word in msg, msg


def test_AUD162_001_valid_forms_missing_masks_and_categorical():
    s = pd.Series(["2020-01-01", None, "2020-01-02 12:00", pd.NA, "2020-01-03T00:00:00.5"], dtype=object, name="t")
    out = DAYS.encode(s)
    assert out.isna().tolist() == [False, True, False, True, False]
    assert out[[0, 2, 4]].tolist() == [0.0, 1.5, 2.0 + 0.5 / 86400]
    st = DAYS.encode(pd.Series(["2020-01-01", pd.NA, "2020-03-01"], dtype="string"))
    assert st.isna().tolist() == [False, True, False] and st.dropna().tolist() == [0.0, 60.0]
    cat = DAYS.encode(pd.Series(pd.Categorical(["2020-01-08", None, "2020-01-01"])))
    assert cat.isna().tolist() == [False, True, False] and cat.dropna().tolist() == [7.0, 0.0]
    objs = DAYS.encode(pd.Series([dt.date(2020, 1, 2), pd.Timestamp("2020-01-03 06:00"), None], dtype=object))
    assert objs.tolist()[:2] == [1.0, 2.25] and np.isnan(objs.tolist()[2])
    allmiss = DAYS.encode(pd.Series([None, pd.NA], dtype=object))
    assert allmiss.isna().all()


def test_AUD162_001_declared_offsets_honoured_and_naive_aware_never_mixed():
    hours = TimeCoding("datetime", units="hours", origin="2020-03-07T12:00-05:00")
    s = pd.Series(["2020-03-07T12:00-05:00", "2020-03-09T12:00-04:00", None], dtype=object)
    out = hours.encode(s).tolist()       # US spring-forward weekend given with explicit offsets: 47 elapsed hours
    assert out[:2] == [0.0, 47.0] and np.isnan(out[2])
    rid, msg = _refused(lambda: DAYS.encode(pd.Series(["2020-01-01T00:00+00:00"], dtype=object)))
    assert rid == RID and "origin" in msg
    rid, _ = _refused(lambda: hours.encode(pd.Series(["2020-03-07 12:00"], dtype=object)))
    assert rid == RID


# ---- AUD162-002: wide-to-long declared date coding -----------------------------------------------------------------

def _wide():
    return _ds({"pid": [1, 2], "m0": [1.0, 3.0], "m1": [2.0, 4.0]})


@pytest.mark.parametrize("tv", [[0, 1], [1, 2], [0, 86400000000000], [dt.datetime(2020, 1, 1), 1],
                                [1.5, "2020-01-02"], [True, False], ["now", "today"], ["2020-01", "2020-02"]])
def test_AUD162_002_numeric_or_mixed_schedule_under_date_coding_refused(tv):
    ds = _wide()
    before = _snapshot(ds)
    rid, _ = _refused(lambda: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv,
                                                           time_coding=DAYS.to_dict())))
    assert rid == RID
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD162_002_mixed_date_and_number_uncoded_is_typed_refusal():
    ds = _wide()
    rid, msg = _refused(lambda: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [dt.datetime(2020, 1, 1), 1])))
    assert rid == RID and "mix types" in msg


@pytest.mark.parametrize("tv, expect", [(["2020-01-01", "2020-01-02"], [0.0, 1.0]),
                                        ([dt.date(2020, 1, 1), dt.date(2020, 1, 8)], [0.0, 7.0]),
                                        ([pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-01 12:00")], [0.0, 0.5])])
def test_AUD162_002_valid_iso_schedule_replays_identically(tv, expect):
    ds = _wide()
    before = _snapshot(ds)
    r1, r2 = _twice(lambda: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv, time_coding=DAYS.to_dict())))
    for r in (r1, r2):
        got = DAYS.encode(r.raw["time"]).tolist()
        assert got == expect * 2 or sorted(got) == sorted(expect * 2)
        assert r.raw["y"].tolist() == [1.0, 2.0, 3.0, 4.0]
        assert r.provenance[-1]["time_coding"] == DAYS.to_dict()
        coding = TimeCoding(**r.provenance[-1]["time_coding"])       # the recorded coding replays on the result
        assert coding.encode(r.raw["time"]).tolist() == got
    pd.testing.assert_frame_equal(r1.raw, r2.raw)
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_AUD162_002_numeric_offsets_and_uncoded_labels_unchanged():
    ds = _wide()
    num = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [0, 7],
                                       time_coding=TimeCoding("numeric", units="days").to_dict()))
    assert num.raw["time"].tolist() == [0.0, 7.0, 0.0, 7.0] and str(num.raw["time"].dtype) == "float64"
    lab = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["pre", "post"]))
    pairs = sorted(zip(lab.raw["pid"], lab.raw["time"], lab.raw["y"]))       # v1.6.2 row order kept (sorted labels)
    assert pairs == [(1, "post", 2.0), (1, "pre", 1.0), (2, "post", 4.0), (2, "pre", 3.0)]
    assert lab.provenance[-1]["time_coding"] is None and str(lab.raw["time"].dtype) == "string"
    plain = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [1, 2]))
    assert plain.raw["time"].tolist() == [1.0, 2.0, 1.0, 2.0]


def test_AUD162_002_round_trip_long_wide_long_with_dates(tmp_path):
    ds = _wide()
    long = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["2020-01-01", "2020-01-05"],
                                        time_coding=DAYS.to_dict()))
    w = long_to_wide(long, LongToWideSpec(["pid"], "time", ["y"], time_coding=DAYS), confirmed=True)
    back = restore_long(w)
    assert back["y"].tolist() == [1.0, 2.0, 3.0, 4.0]
    assert DAYS.encode(back["time"]).tolist() == DAYS.encode(long.raw["time"]).tolist()


# ---- INT-162-10: AR(1) advisory note on a date time column ---------------------------------------------------------

def test_INT_162_10_ar1_note_never_reports_storage_ticks():
    from statexplore.analysis.longitudinal_preflight import preflight
    from statexplore.analysis.mixed import MixedSpec

    dates = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-04"] * 4)
    ds = _ds({"pid": np.repeat([1, 2, 3, 4], 3), "t": dates, "y": np.arange(12.0)})
    for spec in (MixedSpec("y", "pid", "t", residual="ar1"), MixedSpec("y", "pid", "t", residual="car1")):
        rep = preflight(ds, "y", "pid", "t", [], spec)
        text = " ".join(rep.notes + rep.warnings)
        assert "86400000000000" not in text and "8.64e+13" not in text and "Unequal spacing" not in text
        assert "Spacing of the time variable not assessed" in text
    # numeric control: the note is unchanged for numbers in declared units
    ds2 = _ds({"pid": np.repeat([1, 2, 3, 4], 3), "t": [0.0, 1.0, 3.0] * 4, "y": np.arange(12.0)})
    rep = preflight(ds2, "y", "pid", "t", [], MixedSpec("y", "pid", "t", residual="ar1"))
    assert any(n.startswith("Unequal spacing: within-participant gaps between observed occasions take 2 different "
                            "values (1, 2)") for n in rep.notes)


def test_INT_162_10_gui_time_selectors_exclude_date_columns(qtbot):
    from statexplore.core.project import Project
    from statexplore.gui.pages.mixed import MixedPage
    from statexplore.gui.state import AppState

    ds = _ds({"pid": [1, 1, 2, 2], "when": pd.to_datetime(["2020-01-01", "2020-01-02"] * 2), "t": [0.0, 1.0] * 2,
              "y": [1.0, 2.0, 3.0, 4.0]})
    st = AppState()
    page = MixedPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    items = [page.time.itemData(i) for i in range(page.time.count())]
    assert "t" in items and "when" not in items          # the AR(1) note never sees a date column from the GUI


# ---- independent review REV1 (P3-2 and P4 corrections) -----------------------------------------------------------

@pytest.mark.parametrize("tv, coding", [(["2020-01-01", "2020-01-01T00:00"], DAYS.to_dict()),
                                        (["2020-01-01", "2020-01-01 00:00:00"], DAYS.to_dict()),
                                        ([1, 1.0], TimeCoding("numeric", units="days").to_dict()),
                                        ([1, 1.0], None), ([0, 7, 7.0], None)])
def test_REV1_P3_2_two_occasions_at_one_time_refused(tv, coding):
    f = {"pid": [1, 2]} | {f"m{i}": [float(i), float(i + 10)] for i in range(len(tv))}
    ds = _ds(f)
    before = _snapshot(ds)
    rid, msg = _refused(lambda: wide_to_long(ds, ReshapeSpec("pid", {"y": [f"m{i}" for i in range(len(tv))]}, tv,
                                                             time_coding=coding)))
    assert rid == RID and "same" in msg
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_REV1_P3_2_uncoded_distinct_text_labels_still_accepted():
    r = wide_to_long(_wide(), ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["1", "01"]))     # distinct labels, no coding
    assert sorted(set(r.raw["time"])) == ["01", "1"]


def test_REV1_P4_iso_check_is_ascii_only():
    rid, _ = _refused(lambda: DAYS.encode(pd.Series(["\u0662\u0660\u0662\u0660-\u0660\u0661-\u0660\u0662"], dtype=object)))
    assert rid == RID


def test_REV1_P4_provenance_spells_dates_as_the_stored_column():
    tv = [pd.Timestamp("2020-01-01 06:00:00.123456"), pd.Timestamp("2020-01-08 06:00:00.123456")]
    wide = _ds({"pid": [1, 2], "m0": [1.0, 3.0], "m1": [2.0, np.nan]})
    r = wide_to_long(wide, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv, time_coding=DAYS.to_dict(),
                                          absent=[[2, tv[1]]]))
    rec = r.provenance[-1]["time_values"]
    stored = set(r.raw["time"])
    assert set(rec) >= stored and all(isinstance(x, str) for x in rec)
    assert r.provenance[-1]["absent"][0][1] == rec[1]
    assert DAYS.encode(pd.Series(rec, dtype=object)).tolist() == DAYS.encode(pd.Series(tv, dtype=object)).tolist()


# ---- final audit (P3 / P4 corrections) ------------------------------------------------------------------------------

@pytest.mark.parametrize("tv", [[1, "1", 2], [True, 1, 2], ["2", 2, 3]])
def test_FINAL_P3_uncoded_values_stored_alike_are_one_occasion(tv):
    ds = _ds({"pid": [1, 2], "m0": [1.0, 2.0], "m1": [3.0, 4.0], "m2": [5.0, 6.0]})
    before = _snapshot(ds)
    rid, msg = _refused(lambda: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1", "m2"]}, tv)))
    assert rid == RID and "same" in msg
    pd.testing.assert_frame_equal(_snapshot(ds), before)


@pytest.mark.parametrize("coding", [None, DAYS.to_dict()])
@pytest.mark.parametrize("helper", ["_declared", "_order"])
def test_FINAL_P3_variable_named_like_a_helper_column_is_kept(helper, coding):
    tv = ["2020-01-01", "2020-01-08"] if coding else [0, 7]
    ds = _ds({"pid": [1, 2], "m0": [1.0, 2.0], "m1": [3.0, 4.0], helper: [10.0, 20.0]})
    r = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv, time_coding=coding))
    assert helper in r.raw.columns
    assert r.raw[helper].tolist() == [10.0, 10.0, 20.0, 20.0]
    assert r.raw["y"].tolist() == [1.0, 3.0, 2.0, 4.0]


@pytest.mark.parametrize("values, origin", [(["0001-01-01"], "2020-01-01 00:00:00.000000001"),
                                            (["2020-01-01 00:00:00.000000001"], "0001-01-01")])
@pytest.mark.parametrize("as_datetime64", [False, True])
def test_FINAL_P4_out_of_range_difference_is_a_typed_refusal(values, origin, as_datetime64):
    col = pd.Series(values, dtype=object)
    if as_datetime64:
        try:
            col = pd.Series(pd.to_datetime(values, format="ISO8601"))
        except (pd.errors.OutOfBoundsDatetime, ValueError):
            pytest.skip("this pandas cannot hold the value as datetime64")
    rid, _ = _refused(lambda: TimeCoding("datetime", units="days", origin=origin).encode(col))
    assert rid == RID
