"""v1.6.3 time-handling audit (owner decision 11; docs/v1.6.3/time_audit/Time_Audit_Matrix_v1.6.3.csv rows TIME-01..14).

Corrective scope only: every test is named after its matrix row. Each row has positive, negative (typed refusal),
boundary and repeated-run controls; repeats pause between runs (and TIME-05 also runs in fresh interpreters under
different TZ settings) so a clock- or date-dependent result fails. Expected values come from hand calculations and
plain-Python oracles (datetime.date / datetime arithmetic, counted dictionaries), never from the code under test.
Source rows, missingness, visit identity and provenance are asserted, and the input dataset is checked unchanged.

Routes: importers (real openpyxl workbooks, pyreadstat-written SAV, CSV bytes), core.structure (TimeCoding kinds,
wide_to_long, long_to_wide, restore_long), analysis.structure_checks.inspect, analysis.longitudinal_preflight, the
longitudinal inspector / reshape dialogs and the mixed page (offscreen Qt), project save / reopen / autosave recovery,
data export, and a longitudinal fit whose portable bundle and an independent R oracle run in a FRESH Rscript.
"""
from __future__ import annotations

import datetime as dt
import gc
import json
import os
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis.structure_checks import inspect  # noqa: E402
from statexplore.core.derive import DeriveRefused, FilterSpec  # noqa: E402
from statexplore.core.structure import (LongToWideSpec, ReshapeSpec, TimeCoding, equally_spaced,  # noqa: E402
                                        long_to_wide, restore_long, wide_to_long)
from tests.test_v161_aud160 import _ds, _snapshot  # noqa: E402

RID = "d03.reshape.invalid_spec"
D0 = dt.date(2020, 1, 1)
DAYS = TimeCoding("datetime", units="days", origin="2020-01-01")
SECS = TimeCoding("datetime", units="seconds", origin="2020-01-01")
NUM = TimeCoding("numeric", units="days")


def _refused(call) -> tuple[str, str]:
    with pytest.raises(DeriveRefused) as e:
        call()
    return e.value.rid, str(e.value)


def _repeat(call, n: int = 2, pause: float = 1.1):
    """`call` n times with a pause longer than one second between runs (a seconds-resolution clock moves)."""
    out = []
    for i in range(n):
        if i:
            time.sleep(pause)
        out.append(call())
    return out


def _days(*dates) -> list[float]:
    """Plain-Python oracle: days since 2020-01-01 (None -> nan)."""
    return [np.nan if d is None else (d - D0).days if isinstance(d, dt.date) and not isinstance(d, dt.datetime)
            else (d - dt.datetime(2020, 1, 1)).total_seconds() / 86400 for d in dates]


def _same(a: list[float], b: list[float]) -> bool:
    return len(a) == len(b) and all((np.isnan(x) and np.isnan(y)) or x == y for x, y in zip(a, b))


def _workbook(path: Path, rows) -> Path:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["pid", "t", "y"])
    for r in rows:
        ws.append(list(r))
    wb.save(path)
    return path


def _xlsx(tmp_path, name, rows):
    from statexplore.core.importers import import_xlsx

    return import_xlsx(_workbook(tmp_path / name, rows))


def _csv(tmp_path, name, data: bytes):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    p.write_bytes(data)
    return import_file(p)


def _summary(r) -> dict:
    return {"rows": r.n_rows, "persons": r.n_persons, "missing_time": r.missing_time_rows, "dups": len(r.duplicate_cells),
            "distinct": r.distinct_visits, "eligible": r.eligible_distinct, "conflicts": r.conflicting_cells,
            "gap": r.gap_range, "irregular": r.persons_irregular_gaps, "absent": r.absent_cells,
            "incomplete_key": r.incomplete_key_rows, "filtered_out": r.n_rows_filtered_out, "empty": r.empty_levels}


# ==== TIME-01 Excel ==================================================================================================

def test_TIME_01_excel_real_dates_blank_two_dates_and_duplicates(tmp_path):
    ds = _xlsx(tmp_path, "real.xlsx", [(1, dt.date(2020, 1, 1), 5), (1, dt.date(2020, 1, 4), 6), (1, None, 7),
                                       (2, dt.date(2020, 1, 2), 8), (3, dt.date(2020, 1, 1), 1),
                                       (3, dt.date(2020, 1, 1), 2)])
    before = _snapshot(ds)
    assert str(ds.raw["t"].dtype).startswith("datetime64")          # real date cells arrive as dates, blank as NaT
    enc = _repeat(lambda: DAYS.encode(ds.raw["t"]).tolist())
    oracle = _days(dt.date(2020, 1, 1), dt.date(2020, 1, 4), None, dt.date(2020, 1, 2), D0, D0)
    assert all(_same(e, oracle) for e in enc)
    reps = _repeat(lambda: _summary(inspect(ds, ["pid"], "t", ["y"], coding=DAYS)))
    # hand count: p1 two distinct dates (3 days apart) + one blank; p2 one date; p3 the same date twice (counted once);
    # schedule = the 3 distinct dates (days 0, 1, 3): absent cells p1 1 + p2 2 + p3 2 = 5
    assert reps[0] == reps[1] == {
        "rows": 6, "persons": 3, "missing_time": 1, "dups": 1, "distinct": {"y": 4}, "eligible": {"y": 1},
        "conflicts": {"y": 1}, "gap": (3.0, 3.0), "irregular": 0, "absent": 5, "incomplete_key": 0, "filtered_out": 0,
        "empty": []}
    secs = inspect(ds, ["pid"], "t", ["y"], coding=SECS)
    assert secs.gap_range == (3 * 86400.0, 3 * 86400.0) and secs.eligible_distinct == {"y": 1}
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_TIME_01_excel_text_now_twice_today_and_time_only_refused_repeatably(tmp_path):
    cases = {"now.xlsx": [(1, "now", 5), (1, "now", 6)], "today.xlsx": [(1, "today", 5), (1, "2020-01-02", 6)],
             "timeonly.xlsx": [(1, dt.time(14, 30), 5), (1, dt.date(2020, 1, 2), 6)],
             "mixed.xlsx": [(1, dt.date(2020, 1, 1), 5), (1, "now", 6)]}
    for name, rows in cases.items():
        ds = _xlsx(tmp_path, name, rows)
        before = _snapshot(ds)
        for coding in (DAYS, SECS):
            outs = _repeat(lambda c=coding: _refused(lambda: inspect(ds, ["pid"], "t", ["y"], coding=c)), pause=0.6)
            assert outs[0] == outs[1] and outs[0][0] == RID, (name, outs)
            assert _refused(lambda c=coding: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=c)))[0] \
                == RID
        if name == "now.xlsx":
            assert "(2 row(s))" in outs[0][1]          # the two identical cells are one refused value, not two visits
        pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_TIME_01_excel_relative_origin_and_numeric_coding_of_dates_refused(tmp_path):
    ds = _xlsx(tmp_path, "o.xlsx", [(1, dt.date(2020, 1, 1), 5), (1, dt.date(2020, 1, 3), 6)])
    for origin in ("now", "today", "2020-01", "", None):
        rid, msg = _refused(lambda o=origin: inspect(ds, ["pid"], "t", ["y"],
                                                     coding=TimeCoding("datetime", units="days", origin=o)))
        assert rid == RID and "origin" in msg
    for coding in (NUM, TimeCoding("occasion_index")):    # real dates are never read as storage ticks
        rid, msg = _refused(lambda c=coding: inspect(ds, ["pid"], "t", ["y"], coding=c))
        assert rid == RID and "calendar dates" in msg


# ==== TIME-02 CSV ====================================================================================================

def test_TIME_02_csv_iso_dates_blank_and_quoted_numbers(tmp_path):
    ds = _csv(tmp_path, "iso.csv", b'pid,t,y,q\n1,2020-01-01,1,"7"\n1,2020-01-08,2,"14"\n2,,3,"0"\n'
                                   b'2,2020-01-15,4," 21 "\n')
    before = _snapshot(ds)
    assert ds.raw["t"].tolist()[:2] == ["2020-01-01", "2020-01-08"] and pd.isna(ds.raw["t"][2])   # text kept as text
    assert ds.var("t").storage.value == "string" and ds.var("q").storage.value == "numeric"
    a, b = _repeat(lambda: DAYS.encode(ds.raw["t"]).tolist())
    assert _same(a, b) and _same(a, _days(D0, dt.date(2020, 1, 8), None, dt.date(2020, 1, 15)))
    assert NUM.encode(ds.raw["q"]).tolist() == [7.0, 14.0, 0.0, 21.0]       # quoted / padded numbers keep their value
    r = inspect(ds, ["pid"], "t", ["y"], coding=DAYS)
    assert r.missing_time_rows == 1 and r.distinct_visits == {"y": 3} and r.eligible_distinct == {"y": 1}
    assert any("missing time value" in ln and ln.endswith(": 1") for ln in r.lines())        # disclosed
    q = inspect(ds, ["pid"], "q", ["y"], coding=NUM)
    assert q.gap_range == (7.0, 21.0) and q.persons_irregular_gaps == 0
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_TIME_02_csv_ambiguous_locale_and_invalid_text_refused_source_text_kept(tmp_path):
    for data, word in ((b"pid,t,y\n1,01/02/2020,1\n1,02/01/2020,2\n", "'01/02/2020'"),
                       (b"pid,t,y\n1,2020-1-2,1\n1,2020-01-03,2\n", "'2020-1-2'"),
                       (b"pid,t,y\n1,2020-01-01,1\n1,2020-01-0x,2\n", "'2020-01-0x'"),
                       (b"pid,t,y\n1,2020-01-01,1\n1,1/2/20,2\n", "'1/2/20'")):
        ds = _csv(tmp_path, "amb.csv", data)
        before = _snapshot(ds)
        outs = _repeat(lambda d=ds: _refused(lambda: inspect(d, ["pid"], "t", ["y"], coding=DAYS)), pause=0.3)
        assert outs[0] == outs[1] and outs[0][0] == RID and word in outs[0][1], outs
        assert _refused(lambda d=ds: inspect(d, ["pid"], "t", ["y"], coding=NUM))[0] == RID   # no guessed number
        pd.testing.assert_frame_equal(_snapshot(ds), before)        # the source text is never rewritten


# ==== TIME-03 SAV ====================================================================================================

def _sav(tmp_path):
    pyreadstat = pytest.importorskip("pyreadstat")
    from statexplore.core.importers import import_sav

    df = pd.DataFrame({"pid": [1.0, 1.0, 2.0, 2.0],
                       "d": [dt.date(2020, 1, 1), dt.date(2020, 1, 8), dt.date(2020, 1, 1), None],
                       "dtm": [dt.datetime(2020, 1, 1, 6), dt.datetime(2020, 1, 1, 18), None, dt.datetime(2020, 1, 2, 6)],
                       "off": [0.0, 7.0, 0.0, -9.0], "visit": [1.0, 2.0, 1.0, 2.0], "y": [1.0, 2.0, 3.0, 4.0]})
    p = tmp_path / "t.sav"
    pyreadstat.write_sav(df, str(p), variable_format={"d": "DATE11", "dtm": "DATETIME20"},
                         missing_ranges={"off": [-9]},
                         variable_value_labels={"visit": {1: "baseline", 2: "follow-up"}, "off": {-9: "refused"}})
    meta = pyreadstat.read_sav(str(p), metadataonly=True, user_missing=True)[1]
    return import_sav(p), meta


def test_TIME_03_sav_date_formats_user_missing_offsets_and_labels(tmp_path):
    ds, meta = _sav(tmp_path)
    before = _snapshot(ds)
    assert meta.original_variable_types["d"].startswith("DATE") and meta.missing_ranges["off"][0]["lo"] == -9
    # imported types vs source metadata: DATETIME -> datetime storage; DATE -> fixed ISO text (exact calendar day)
    assert ds.var("dtm").storage.value == "datetime" and ds.var("d").storage.value == "string"
    assert ds.raw["d"].tolist()[:3] == ["2020-01-01", "2020-01-08", "2020-01-01"] and pd.isna(ds.raw["d"][3])
    assert _same(DAYS.encode(ds.raw["d"]).tolist(), _days(D0, dt.date(2020, 1, 8), D0, None))
    hours = TimeCoding("datetime", units="hours", origin="2020-01-01")
    assert _same(hours.encode(ds.raw["dtm"]).tolist(), [6.0, 18.0, np.nan, 30.0])
    # user-missing code: kept in the stored values, missing in the analysis (never a time of -9 days)
    assert ds.var("off").missing_values == [-9.0] and ds.raw["off"].tolist() == [0.0, 7.0, 0.0, -9.0]
    r = inspect(ds, ["pid"], "off", ["y"], coding=NUM)
    assert r.missing_time_rows == 1 and r.gap_range == (7.0, 7.0) and r.eligible_distinct == {"y": 1}
    assert _same(NUM.encode(ds.analysis_column("off")).tolist(), [0.0, 7.0, 0.0, np.nan])   # no unit change
    # value labels: the codes are the visits (declared order), labels never reorder them
    assert ds.var("visit").value_labels == {1.0: "baseline", 2.0: "follow-up"}
    ov = TimeCoding("ordered_visit", levels=[1, 2], continuous=False)
    assert ov.encode(ds.raw["visit"]).tolist() == [1.0, 2.0, 1.0, 2.0]
    assert _refused(lambda: DAYS.encode(ds.raw["off"]))[0] == RID           # numeric offsets are not dates
    pd.testing.assert_frame_equal(_snapshot(ds), before)


# ==== TIME-04 numeric and occasion index =============================================================================

def test_TIME_04_numeric_offsets_infinities_irregular_and_decimal_steps():
    ds = _ds({"pid": [1, 1, 1, 2, 2, 2], "t": [0.0, 7.0, 30.0, 0.0, 7.0, np.nan], "y": [1.0, 2, 3, 4, 5, 6]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.gap_range == (7.0, 23.0) and r.persons_irregular_gaps == 1 and r.missing_time_rows == 1
    assert NUM.encode(ds.raw["t"]).tolist()[:5] == [0.0, 7.0, 30.0, 0.0, 7.0]          # valid gaps preserved
    assert _refused(lambda: inspect(ds, ["pid"], "t", ["y"], coding=TimeCoding("occasion_index")))[0] \
        == "d03.time.equidistant_substitution"
    for bad in ([0.0, np.inf], [0.0, -np.inf], ["0", "inf"], [0, "x"]):
        col = pd.Series(bad, dtype=object if any(isinstance(b, str) for b in bad) else float)
        for coding in (NUM, TimeCoding("occasion_index")):
            assert _refused(lambda c=coding, s=col: c.encode(s))[0] == RID
    steps = pd.Series([0.0, 0.1, 0.2, 0.30000000000000004, np.nan])          # decimal steps: one shared tolerance
    assert _same(TimeCoding("occasion_index").encode(steps).tolist(), [1.0, 2.0, 3.0, 4.0, np.nan])
    d2 = _ds({"pid": [1] * 4, "t": [0.0, 0.1, 0.2, 0.30000000000000004], "y": [1.0, 2, 3, 4]})
    assert inspect(d2, ["pid"], "t", ["y"], coding=NUM).persons_irregular_gaps == 0
    # boundary: a real difference (1e-9) is beyond the representation tolerance and stays irregular
    assert equally_spaced([0.1, 0.1 + 1e-12 * 0.5]) and not equally_spaced([0.1, 0.1 + 1e-9])
    assert _refused(lambda: TimeCoding("occasion_index").encode(pd.Series([0.0, 0.1, 0.2 + 1e-9])))[0] \
        == "d03.time.equidistant_substitution"
    a, b = _repeat(lambda: TimeCoding("occasion_index").encode(steps).tolist(), pause=0.2)
    assert _same(a, b)


# ==== TIME-05 date and time ==========================================================================================

_CLOCK_PROBE = r"""
import json, sys
import pandas as pd
from statexplore.core.derive import DeriveRefused
from statexplore.core.structure import TimeCoding
out = {}
cases = {"fixed": (["2020-01-01", "2020-01-03 12:00", None], "2020-01-01"),
         "now": (["now", "now"], "2020-01-01"), "today": (["today"], "2020-01-01"),
         "timeonly": (["14:30"], "2020-01-01"), "partial": (["2020-01"], "2020-01-01"),
         "origin_now": (["2020-01-01"], "now"), "origin_today": (["2020-01-01"], "today")}
for k, (vals, origin) in cases.items():
    try:
        out[k] = TimeCoding("datetime", units="seconds", origin=origin).encode(
            pd.Series(vals, dtype=object)).fillna(-1).tolist()
    except DeriveRefused as e:
        out[k] = "refused:" + e.rid
print(json.dumps(out))
"""


def test_TIME_05_now_today_time_only_partial_refused_across_clocks_and_timezones(tmp_path):
    import statexplore

    src = str(Path(statexplore.__file__).resolve().parents[1])
    script = tmp_path / "clock.py"
    script.write_text(_CLOCK_PROBE, encoding="utf-8")
    runs = []
    for tz in ("UTC0", "EST5EDT", "JST-9"):            # fresh interpreters, different local clocks, > 1 s apart
        env = dict(os.environ, TZ=tz, PYTHONPATH=src)
        r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, env=env, timeout=300, cwd=str(tmp_path))
        assert r.returncode == 0, r.stderr[-2000:]
        runs.append(json.loads(r.stdout.strip().splitlines()[-1]))
        time.sleep(1.1)
    assert runs[0] == runs[1] == runs[2], runs
    assert runs[0]["fixed"] == [0.0, 2.5 * 86400, -1]
    for k in ("now", "today", "timeonly", "partial", "origin_now", "origin_today"):
        assert runs[0][k] == "refused:" + RID, (k, runs[0][k])


def test_TIME_05_malformed_all_missing_and_fixed_origin_repeats():
    for vals in (["2020-02-30"], ["2020-13-01"], ["abc"], ["2020-01-01T25:00"], ["20200101"], ["2020/01/01"]):
        assert _refused(lambda v=vals: DAYS.encode(pd.Series(v, dtype=object)))[0] == RID
    ds = _ds({"pid": [1, 1, 2], "t": pd.Series([None, None, None], dtype=object), "y": [1.0, 2.0, 3.0]})
    r = inspect(ds, ["pid"], "t", ["y"], coding=DAYS)                # all missing: no visit, no eligibility
    assert r.missing_time_rows == 3 and r.distinct_visits == {"y": 0} and r.eligible_distinct == {"y": 0}
    assert _refused(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=DAYS)))[0] == RID
    col = pd.Series(["2019-12-31T18:00", "2020-01-01", "2020-03-01T06:00:00.25"], dtype=object)
    exp = [(dt.datetime(2019, 12, 31, 18) - dt.datetime(2020, 1, 1)).total_seconds(), 0.0,
           (dt.datetime(2020, 3, 1, 6) - dt.datetime(2020, 1, 1)).total_seconds() + 0.25]
    assert all(e == exp for e in _repeat(lambda: SECS.encode(col).tolist()))


# ==== TIME-06 timezone and DST =======================================================================================

def test_TIME_06_aware_naive_offsets_fall_overlap_and_spring_gap():
    hours_utc = TimeCoding("datetime", units="hours", origin="2020-10-25T00:00+00:00")
    # explicit offsets honoured: the two 01:30 wall times of the London fall-back night are one hour apart
    s = pd.Series(["2020-10-25T01:30+01:00", "2020-10-25T01:30+00:00"], dtype=object)
    assert hours_utc.encode(s).tolist() == [0.5, 1.5]
    overlap = pd.Series(pd.to_datetime(["2020-10-25 01:30", "2020-10-25 01:30"])
                        .tz_localize("Europe/London", ambiguous=np.array([True, False])))
    assert hours_utc.encode(overlap).tolist() == [0.5, 1.5]
    gap = pd.Series(pd.to_datetime(["2020-03-29 00:30", "2020-03-29 02:30"]).tz_localize("Europe/London"))
    assert TimeCoding("datetime", units="hours", origin="2020-03-29T00:00Z").encode(gap).tolist() == [0.5, 1.5]
    # naive wall times: no zone is assumed (plain civil-time difference, never shifted by a guessed DST rule)
    naive = TimeCoding("datetime", units="hours", origin="2020-03-29")
    assert naive.encode(pd.Series(["2020-03-29 00:30", "2020-03-29 02:30"])).tolist() == [0.5, 2.5]
    # aware / naive combinations never mixed silently
    for col, origin in ((overlap, "2020-10-25"), (pd.Series(["2020-10-25 01:30"]), "2020-10-25T00:00Z"),
                        (pd.Series(["2020-10-25T01:30+01:00", "2020-10-25 02:30"], dtype=object), "2020-10-25T00:00Z"),
                        (pd.Series(["2020-10-25T01:30+01:00", "2020-10-25 02:30"], dtype=object), "2020-10-25")):
        rid, msg = _refused(lambda c=col, o=origin: TimeCoding("datetime", units="hours", origin=o).encode(c))
        assert rid == RID and ("time zone" in msg or "time-zone" in msg), msg
    a, b = _repeat(lambda: hours_utc.encode(overlap).tolist(), pause=0.2)
    assert a == b


# ==== TIME-07 ordered and categorical ================================================================================

def test_TIME_07_declared_order_unknown_levels_missing_category_unused_visits():
    col = pd.Series(pd.Categorical(["post", "pre", None, "pre"], categories=["mid", "post", "pre"]))
    ds = _ds({"pid": [1, 1, 2, 2], "v": col, "y": [1.0, 2.0, 3.0, np.nan]})
    tc = TimeCoding("ordered_visit", levels=["pre", "mid", "post"], continuous=False)
    assert _same(tc.encode(ds.raw["v"]).tolist(), [3.0, 1.0, np.nan, 1.0])    # declared order, not alphabetical
    r = inspect(ds, ["pid"], "v", ["y"], coding=tc)
    assert r.empty_levels == ["mid"] and r.missing_time_rows == 1 and r.missing_visits == {"y": 1}
    assert r.distinct_visits == {"y": 2} and r.eligible_distinct == {"y": 1}
    assert r.absent_cells == 3         # hand count: p1 has no 'mid' row; p2 has neither 'mid' nor 'post' (1 + 2)
    unknown = pd.Series(pd.Categorical(["pre", "late", None], categories=["pre", "late", "post"]))
    rid, msg = _refused(lambda: tc.encode(unknown))
    assert rid == RID and "not among the declared visits" in msg and "late" in msg
    assert _refused(lambda: TimeCoding("ordered_visit", levels=["pre", "pre"]).validate())[0] == RID
    ok = _ds({"pid": [1, 1, 2], "v": pd.Series(["post", "pre", "pre"], dtype="string"), "y": [1.0, 2.0, 3.0]})
    w = long_to_wide(ok, LongToWideSpec(["pid"], "v", ["y"], time_coding=tc), confirmed=True)
    assert list(w.raw.columns) == ["pid", "y_pre", "y_mid", "y_post"]        # unused declared visit kept as a column
    assert _same(w.raw["y_mid"].tolist(), [np.nan, np.nan]) and sorted(map(tuple, w.provenance[-1]["absent"])) == \
        sorted([(1.0, "mid"), (2.0, "mid"), (2.0, "post")])
    back = restore_long(w)
    assert sorted(zip(back["pid"], back["v"], back["y"])) == [(1.0, "post", 1.0), (1.0, "pre", 2.0), (2.0, "pre", 3.0)]


# ==== TIME-08 identity and duplicates ================================================================================

def test_TIME_08_nested_reused_incomplete_keys_filters_and_conflicts():
    ds = _ds({"site": ["a", "a", "a", "b", "b", "b", None, "a"],
              "pid": [1, 1, 1, 1, 1, 2, 3, None],
              "t": [0.0, 1.0, 1.0, 0.0, 2.0, 0.0, 0.0, 1.0],
              "y": [1.0, 2.0, 9.0, 4.0, 5.0, 6.0, 7.0, 8.0],
              "keep": [1, 1, 1, 1, 1, 1, 1, 0]})
    before = _snapshot(ds)
    und = inspect(ds, ["pid"], "t", ["y"], group="site")
    assert und.key_kind == "reused_undeclared" and und.local_ids_reused == 1
    assert _refused(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=NUM, group="site")))[0] \
        == "d03.keys.ambiguous_nesting"
    r = inspect(ds, ["pid"], "t", ["y"], group="site", nested=True, coding=NUM)
    # hand count over complete (site, pid) keys: (a,1) t 0,1,1 [conflict 2 vs 9]; (b,1) t 0,2; (b,2) t 0
    assert r.key_kind == "nested_reused" and r.n_persons == 3 and r.incomplete_key_rows == 2
    assert r.incomplete_key_by_column == {"site": 1, "pid": 1}
    assert r.duplicate_cells == [(("a", 1.0), 1.0, 2)] and r.conflicting_cells == {"y": 1}
    assert r.distinct_visits == {"y": 5} and r.eligible_distinct == {"y": 2}
    ds.add_filter(FilterSpec("keep", "==", 1))
    f = inspect(ds, ["pid"], "t", ["y"], group="site", nested=True, coding=NUM)
    assert f.n_rows_filtered_out == 1 and f.incomplete_key_rows == 1 and f.eligible_distinct == {"y": 2}
    pd.testing.assert_frame_equal(_snapshot(ds), before)


# ==== TIME-09 wide to long ===========================================================================================

def _wide():
    return _ds({"pid": [1, 2], "m0": [1.0, 3.0], "m1": [2.0, np.nan], "sex": ["f", "m"]})


def test_TIME_09_numeric_or_mixed_schedule_under_date_coding_refused_before_write():
    ds = _wide()
    before = _snapshot(ds)
    for tv in ([0, 1], [0.0, 7.0], [dt.datetime(2020, 1, 1), 1], ["2020-01-01", 1], ["now", "today"],
               ["2020-01-01", "2020-01"], [True, False], [dt.timedelta(0), dt.timedelta(1)]):
        rid, _ = _refused(lambda v=tv: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, v,
                                                                   time_coding=DAYS.to_dict())))
        assert rid == RID, tv
    assert _refused(lambda: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [dt.date(2020, 1, 1), 1])))[0] \
        == RID                                                       # uncoded mixture: typed, never a TypeError
    pd.testing.assert_frame_equal(_snapshot(ds), before)


def test_TIME_09_valid_iso_and_numeric_schedules_replay_identically_uncoded_labels_kept():
    ds = _wide()
    spec = ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["2020-01-01", "2020-01-08"], time_coding=DAYS.to_dict())
    a, b = _repeat(lambda: wide_to_long(ds, spec))
    pd.testing.assert_frame_equal(a.raw, b.raw)
    rows = sorted(zip(a.raw["pid"], a.raw["time"], a.raw["y"].fillna(-1), a.raw["sex"]))
    assert rows == [(1, "2020-01-01", 1.0, "f"), (1, "2020-01-08", 2.0, "f"), (2, "2020-01-01", 3.0, "m"),
                    (2, "2020-01-08", -1.0, "m")]                      # missing value keeps its row
    replay = TimeCoding(**a.provenance[-1]["time_coding"])
    assert sorted(replay.encode(a.raw["time"]).tolist()) == [0.0, 0.0, 7.0, 7.0]
    assert a.provenance[-1]["n_source_rows"] == 2 and a.provenance[-1]["time_values"] == ["2020-01-01", "2020-01-08"]
    num = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [0, 7], time_coding=NUM.to_dict()))
    assert num.raw["time"].tolist() == [0.0, 7.0, 0.0, 7.0] and num.var("time").storage.value == "numeric"
    lab = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["pre", "post"]))
    assert lab.var("time").storage.value == "string" and sorted(set(lab.raw["time"])) == ["post", "pre"]
    absent = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [0, 7], time_coding=NUM.to_dict(),
                                          absent=[[2, 7]]))
    assert len(absent.raw) == 3 and absent.provenance[-1]["absent"] == [[2, 7]]


def test_TIME_09_numpy_number_schedule_stays_numeric():
    """Defect TIME-D2 (part): declared numpy integers are numbers; they became text labels ("0", "7")."""
    ds = _wide()
    for tc in (None, NUM.to_dict()):
        r = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [np.int64(0), np.int64(7)], time_coding=tc))
        assert r.var("time").storage.value == "numeric" and r.raw["time"].tolist() == [0.0, 7.0, 0.0, 7.0]


# ==== TIME-10 long to wide ===========================================================================================

def test_TIME_10_missing_times_ties_absent_cells_aggregation_and_round_trip():
    miss = _ds({"pid": [1, 1], "t": [0.0, np.nan], "y": [1.0, 2.0]})
    rid, msg = _refused(lambda: long_to_wide(miss, LongToWideSpec(["pid"], "t", ["y"], time_coding=NUM)))
    assert rid == RID and "without a time value" in msg
    ties = _ds({"pid": [1, 1, 1, 2], "t": [0.0, 7.0, 7.0, 0.0], "y": [1.0, 2.0, 4.0, np.nan]})
    before = _snapshot(ties)
    assert _refused(lambda: long_to_wide(ties, LongToWideSpec(["pid"], "t", ["y"], time_coding=NUM)))[0] \
        == "d03.reshape.duplicate_cell"
    agg = long_to_wide(ties, LongToWideSpec(["pid"], "t", ["y"], time_coding=NUM, aggregate="mean"), confirmed=True)
    assert agg.provenance[-1]["aggregated_cells"] == 1 and agg.raw["y_7"].tolist()[0] == 3.0
    ok = _ds({"pid": [1, 1, 2], "t": [0.0, 7.0, 0.0], "y": [1.0, np.nan, 5.0]})
    w = long_to_wide(ok, LongToWideSpec(["pid"], "t", ["y"], time_coding=NUM), confirmed=True)
    # p1 day 7: row present, value missing (missing visit); p2 day 7: no row (structurally absent)
    assert w.provenance[-1]["absent"] == [[2.0, "7"]] and _same(w.raw["y_7"].tolist(), [np.nan, np.nan])
    back = restore_long(w)
    assert len(back) == 3 and _same(back["y"].tolist(), [1.0, np.nan, 5.0]) and back["t"].tolist() == ["0", "7", "0"]
    pd.testing.assert_frame_equal(_snapshot(ties), before)


@pytest.mark.parametrize("times, coding", [
    (["2020-01-01", "2020-01-08", "2020-01-01T00:00", "2020-01-08"], DAYS),
    (["1", "2", "01", "2"], NUM)])
def test_TIME_10_two_labels_of_one_time_refused_not_relabelled(times, coding):
    """Defect TIME-D1: two different time texts with the same encoded time made a phantom all-absent visit column and
    restore_long rewrote person 2's source label; a typed refusal now names both labels."""
    ds = _ds({"pid": [1, 1, 2, 2], "t": pd.Series(times, dtype="string"), "y": [1.0, 2.0, 3.0, 4.0]})
    before = _snapshot(ds)
    rid, msg = _refused(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=coding)))
    assert rid == RID and repr(times[0]) in msg and repr(times[2]) in msg
    pd.testing.assert_frame_equal(_snapshot(ds), before)


# ==== TIME-11 eligibility and model setup ============================================================================

def _panel():
    # p1: 0 observed visits (y missing both); p2: one visit; p3: two visits; p4: three rows, two distinct times
    return _ds({"pid": [1, 1, 2, 3, 3, 4, 4, 4], "t": [0.0, 1.0, 0.0, 0.0, 2.0, 0.0, 1.0, 1.0],
                "y": [np.nan, np.nan, 5.0, 1.0, 2.0, 3.0, 4.0, 4.0]})


def test_TIME_11_zero_one_two_visits_reconcile_with_hand_counts():
    from statexplore.analysis.longitudinal_preflight import preflight
    from statexplore.analysis.mixed import MixedSpec

    ds = _panel()
    r = inspect(ds, ["pid"], "t", ["y"], coding=NUM)
    assert r.eligible_distinct == {"y": 2} and r.distinct_visits == {"y": 5} and r.repeated_eligible == 2
    assert r.duplicate_cells == [((4.0,), 1.0, 2)] and r.conflicting_cells == {"y": 0}
    p = preflight(ds, "y", "pid", "t", [], MixedSpec("y", "pid", "t", residual="ar1"))
    # outcome rows per person: p1 0, p2 1, p3 2, p4 3 (row counts, the preflight's definition)
    assert (p.n_no_obs, p.n_one_obs, p.n_multi_obs) == (1, 1, 2) and p.duplicates == 1 and p.n_complete == 6
    assert any(n.startswith("Unequal spacing") for n in p.notes)       # gaps 2 (p3) and 1 (p4)
    dates = _ds({"pid": [1, 1, 2, 2], "t": pd.to_datetime(["2020-01-01", "2020-01-03"] * 2), "y": [1.0, 2, 3, 4]})
    pd2 = preflight(dates, "y", "pid", "t", [], MixedSpec("y", "pid", "t", residual="ar1"))
    assert any("not assessed" in n for n in pd2.notes) and not any("Unequal" in n for n in pd2.notes)
    a, b = _repeat(lambda: _summary(inspect(ds, ["pid"], "t", ["y"], coding=NUM)), pause=0.2)
    assert a == b


def test_TIME_11_gui_scope_mixed_page_and_reshape_dialog_supply_no_date_coding(qtbot, monkeypatch):
    from statexplore.analysis.mixed import MixedSpec
    from statexplore.core.project import Project
    from statexplore.gui.pages.mixed import MixedPage, ReshapeDialog
    from statexplore.gui.state import AppState

    assert "time_coding" not in MixedSpec.__dataclass_fields__            # the model spec carries no time coding
    ds = _ds({"pid": [1, 1, 2, 2], "when": pd.to_datetime(["2020-01-01", "2020-01-02"] * 2), "t": [0.0, 1.0] * 2,
              "y": [1.0, 2.0, 3.0, 4.0]})
    st = AppState()
    page = MixedPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    assert "when" not in [page.time.itemData(i) for i in range(page.time.count())]
    wide = _ds({"pid": [1.0, 2.0], "m0": [1.0, 3.0], "m1": [2.0, 4.0]})
    st2 = AppState()
    st2.set_project(Project(wide))
    for text, storage, vals in (("0, 7", "numeric", [0.0, 7.0]), ("2020-01-01, 2020-01-08", "string",
                                                                   ["2020-01-01", "2020-01-08"])):
        dlg = ReshapeDialog(st2)
        qtbot.addWidget(dlg)
        dlg.idv.setCurrentIndex(dlg.idv.findData("pid"))
        dlg.time_values.setText(text)
        dlg.measures = {"y": ["m0", "m1"]}
        dlg._ok()
        out = dlg.result_dataset
        assert out.provenance[-1]["time_coding"] is None and out.var("time").storage.value == storage
        assert sorted(set(out.raw["time"].tolist())) == vals


@pytest.mark.r
def test_TIME_11_TIME_12_fit_sample_and_fresh_rscript_bundle_and_oracle(r_session, tmp_path):
    """Long data from wide_to_long (numeric days, irregular 0/7/30, one missing outcome) -> lme4 random-intercept fit;
    the actual sample equals the hand count; the portable bundle reproduces identity and results in a fresh Rscript;
    an independent fresh-R oracle reads the exported rows and refits (rows, design, coding, results compared)."""
    from statexplore.analysis import mixed
    from statexplore.core.schema import Status
    from statexplore.export.exporters import fit_expectations, write_portable
    from tests.b2_stat_util import rjson, rpath, rscript

    rng = np.random.default_rng(163)
    n = 14
    w = {"pid": np.arange(1.0, n + 1)}
    u = rng.normal(0, 1.5, n)                                   # person effects
    for j, day in enumerate((0, 7, 30)):
        w[f"y{j}"] = np.round(10 + 0.1 * day + u + rng.normal(0, 1, n), 4)
    w["y2"][3] = np.nan
    long = wide_to_long(_ds(w), ReshapeSpec("pid", {"y": ["y0", "y1", "y2"]}, [0, 7, 30], time_name="day",
                                            time_coding=NUM.to_dict()))
    for v in ("y", "day"):
        long.set_variable_field(v, "measure", "continuous")
    spec = mixed.MixedSpec("y", "pid", "day", predictors=[], time_type="continuous", interactions="none")
    res, _ = mixed.run(r_session, long, spec)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = fit_expectations(res)
    assert exp["n"] == 3 * n - 1                                      # hand count: 42 rows, one missing outcome
    files = write_portable(res.script, tmp_path / "bundle", long, provenance=res.values.get("provenance"),
                           identity=res.values.get("identity"), engine=res.engine, expected=exp,
                           packages=sorted(res.engine.packages), include_data=True)
    folder = files[0].parent
    out = rscript((folder / "analysis.R").read_text(encoding="utf-8"), folder, name="analysis.R")
    assert "Model identity reproduced" in out.stdout and "Results reproduced" in out.stdout
    data = folder / "analysis_data.csv"
    y, day, pid = (long.var(v).alias for v in ("y", "day", "pid"))
    o = rjson(f"""
d <- read.csv("{rpath(data)}", colClasses = "character", na.strings = "")
x <- data.frame(y = as.numeric(d${y}), day = as.numeric(d${day}), pid = factor(d${pid}))
cc <- x[complete.cases(x), ]
m <- lme4::lmer(y ~ day + (1 | pid), data = cc, REML = TRUE)
out <- list(rows = nrow(d), na_y = sum(is.na(x$y)), days = sort(unique(x$day)), n = nrow(cc),
            ll = as.numeric(logLik(m)), fe = unname(lme4::fixef(m)))
""", tmp_path)
    assert o["rows"] == 3 * n and o["na_y"] == 1 and o["days"] == [0, 7, 30] and o["n"] == exp["n"]
    assert abs(o["ll"] - exp["logLik"]) <= 1e-6 * max(1, abs(exp["logLik"]))
    fx = next(t for t in res.tables if t.name == "Fixed effects")
    est = [r[fx.columns.index("estimate")] for r in fx.rows]
    assert np.allclose(est, o["fe"], rtol=1e-6, atol=1e-8)
    # oracle rows: plain-Python count of the source wide table (no app code)
    assert sorted(pd.read_csv(data)[day].unique().tolist()) == [0, 7, 30]


def test_TIME_12_exported_datetime_text_keeps_offsets_and_no_clock_in_generated_r():
    from statexplore.analysis import mixed
    from statexplore.analysis.session import csv_frame

    aware = pd.Series(pd.to_datetime(["2020-10-25 01:30", "2020-10-25 01:30"])
                      .tz_localize("Europe/London", ambiguous=np.array([True, False])))
    ds = _ds({"pid": [1.0, 1.0], "when": aware, "y": [1.0, 2.0]})
    f = csv_frame(ds)
    assert f[ds.var("when").alias].tolist() == ["2020-10-25T01:30:00+01:00", "2020-10-25T01:30:00+00:00"]
    long = _ds({"pid": np.repeat(np.arange(1.0, 13), 2), "t": [0.0, 7.0] * 12, "y": np.arange(24.0)})
    script = mixed.build(long, mixed.MixedSpec("y", "pid", "t", interactions="none"), [])
    for clock in ("Sys.time(", "Sys.Date(", "as.POSIX", "as.Date(", "strptime("):
        assert clock not in script


# ==== TIME-13 persistence and exports ================================================================================

def test_TIME_13_save_reopen_autosave_reexport_identical(tmp_path):
    from statexplore.analysis.session import csv_frame
    from statexplore.core import persistence
    from statexplore.core.project import Project

    long = wide_to_long(_wide(), ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["2020-01-01", "2020-01-08"],
                                             time_coding=DAYS.to_dict()))
    w = long_to_wide(long, LongToWideSpec(["pid"], "time", ["y"], time_coding=DAYS), confirmed=True)
    dates = _ds({"pid": [1.0, 1.0], "t": pd.to_datetime(["2020-01-01 06:00", None]), "y": [1.0, 2.0]})
    for name, ds in (("long", long), ("wide", w), ("dates", dates)):
        p = tmp_path / f"{name}.sxp"
        Project(ds).save(p)
        time.sleep(1.1)
        back = Project.open(p).dataset
        pd.testing.assert_frame_equal(back.raw, ds.raw)
        assert back.provenance == ds.provenance and [v.to_dict() for v in back.variables.values()] == \
            [v.to_dict() for v in ds.variables.values()]
        pd.testing.assert_frame_equal(csv_frame(back), csv_frame(ds))          # re-export identical, later date
        rec = persistence.autosave(Project(ds), p, f"time13-{name}")
        got = next(e for e in persistence.recoverable() if Path(e["file"]) == rec)
        again = Project.open(got["file"]).dataset
        pd.testing.assert_frame_equal(again.raw, ds.raw)
        assert again.provenance == ds.provenance
        persistence.clear_autosave(p, f"time13-{name}")
    back = Project.open(tmp_path / "wide.sxp").dataset
    pd.testing.assert_frame_equal(restore_long(back), restore_long(w))           # visit identity after reopen
    assert DAYS.encode(restore_long(back)["time"]).tolist() == [0.0, 7.0, 0.0, 7.0]
    prov = back.provenance[-1]
    assert prov["time_coding"]["origin"] == "2020-01-01" and prov["absent"] == []    # missing value != absent cell
    assert back.provenance[0]["op"] == "wide_to_long" and back.provenance[0]["time_values"] == ["2020-01-01",
                                                                                                 "2020-01-08"]


@pytest.mark.parametrize("tv", [[pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-08")],
                                [dt.date(2020, 1, 1), dt.date(2020, 1, 8)], [np.int64(0), np.int64(7)]])
def test_TIME_13_reshaped_schedule_of_date_or_numpy_values_saves_and_reopens(tmp_path, tv):
    """Defect TIME-D2: a wide_to_long result whose declared time values are date objects or numpy numbers could not be
    saved (raw TypeError: not JSON serializable)."""
    from statexplore.core.project import Project

    coding = (NUM if isinstance(tv[0], np.integer) else DAYS).to_dict()
    long = wide_to_long(_wide(), ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv, time_coding=coding))
    enc = TimeCoding(**coding).encode(long.raw["time"]).tolist()
    p = tmp_path / "r.sxp"
    Project(long).save(p)
    back = Project.open(p).dataset
    pd.testing.assert_frame_equal(back.raw, long.raw)
    assert TimeCoding(**back.provenance[-1]["time_coding"]).encode(back.raw["time"]).tolist() == enc
    assert sorted(set(enc)) == [0.0, 7.0]
    assert TimeCoding(**coding).encode(pd.Series(back.provenance[-1]["time_values"], dtype=object)).tolist() \
        == [0.0, 7.0]


# ==== TIME-14 reliability ============================================================================================

def test_TIME_14_large_repeated_inspections_memory_immutability_and_recovery():
    n_p, k = 40_000, 5                                    # 200,000 rows
    rng = np.random.default_rng(14)
    pid = np.repeat(np.arange(n_p, dtype=float), k)
    day = np.tile(np.array([0.0, 7.0, 14.0, 28.0, 56.0]), n_p)
    y = rng.normal(size=n_p * k)
    y[::7] = np.nan
    iso = pd.Series((pd.Timestamp("2020-01-01") + pd.to_timedelta(day, unit="D")).strftime("%Y-%m-%d"), dtype=object)
    ds = _ds({"pid": pid, "t": day, "d": iso, "y": y})
    before = _snapshot(ds)
    obs = ~np.isnan(y)                                    # plain-NumPy oracle of eligibility
    per = np.bincount(pid.astype(int)[obs], minlength=n_p)
    exp_elig, exp_distinct = int((per >= 2).sum()), int(obs.sum())
    results, peaks = [], []
    for coding, col in ((NUM, "t"), (DAYS, "d"), (NUM, "t")):
        gc.collect()
        tracemalloc.start()
        r = inspect(ds, ["pid"], col, ["y"], coding=coding)
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
        results.append((r.eligible_distinct["y"], r.distinct_visits["y"], r.gap_range, r.persons_irregular_gaps))
        # failure recovery: a refused declaration in between leaves no state behind
        assert _refused(lambda: inspect(ds, ["pid"], "d", ["y"], coding=TimeCoding("datetime", units="days",
                                                                                     origin="now")))[0] == RID
    assert results[0] == results[1] == results[2] == (exp_elig, exp_distinct, (7.0, 28.0), n_p)
    assert max(peaks) < 1.5e9 and peaks[2] <= 1.5 * peaks[0]       # bounded, no growth across repeats
    pd.testing.assert_frame_equal(_snapshot(ds), before)
    long = wide_to_long(_ds({"pid": np.arange(5000.0), "a": rng.normal(size=5000), "b": rng.normal(size=5000)}),
                        ReshapeSpec("pid", {"y": ["a", "b"]}, ["2020-01-01", "2020-02-01"], time_coding=DAYS.to_dict()))
    assert len(long.raw) == 10_000 and sorted(set(DAYS.encode(long.raw["time"]).tolist())) == [0.0, 31.0]


def test_TIME_14_inspector_dialog_repeated_refusal_then_valid_and_no_cancellation(qtbot, tmp_path):
    from PySide6.QtCore import Qt

    from statexplore.gui.longitudinal_dialogs import LongitudinalInspectorDialog

    ds = _xlsx(tmp_path, "g.xlsx", [(1, "now", 5), (1, "now", 6), (2, "2020-01-01", 1), (2, "2020-01-03", 2)])
    before = _snapshot(ds)
    dlg = LongitudinalInspectorDialog(ds)
    qtbot.addWidget(dlg)
    dlg.time.setCurrentIndex(dlg.time.findData("t"))
    dlg.kind.setCurrentIndex(dlg.kind.findData("datetime"))
    dlg.units.setText("seconds")
    for i in range(dlg.values.count()):
        if dlg.values.item(i).data(Qt.UserRole) == "y":
            dlg.values.item(i).setCheckState(Qt.Checked)
    texts = []
    for origin in ("2020-01-01", "now", "today", "2020-01-01"):
        dlg.origin.setText(origin)
        dlg.run_inspect()
        texts.append(dlg.report.toPlainText())
        time.sleep(0.3)
    assert all(t.startswith("Refused:") for t in texts) and texts[0] == texts[3]
    assert "'now'" in texts[0] and "origin" in texts[1] and "origin" in texts[2]
    assert not any(hasattr(dlg, a) for a in ("cancel", "cancel_btn", "stop"))     # synchronous: nothing to cancel
    pd.testing.assert_frame_equal(_snapshot(ds), before)
    ok = _xlsx(tmp_path, "ok.xlsx", [(1, "2020-01-01", 5), (1, "2020-01-03", 6), (2, "2020-01-01", 1)])
    dlg2 = LongitudinalInspectorDialog(ok)
    qtbot.addWidget(dlg2)
    dlg2.time.setCurrentIndex(dlg2.time.findData("t"))
    dlg2.kind.setCurrentIndex(dlg2.kind.findData("datetime"))
    dlg2.units.setText("days")
    for i in range(dlg2.values.count()):
        if dlg2.values.item(i).data(Qt.UserRole) == "y":
            dlg2.values.item(i).setCheckState(Qt.Checked)
    reports = []
    for origin in ("now", "2020-01-01", "today", "2020-01-01"):        # recovery after refusals: same valid report
        dlg2.origin.setText(origin)
        dlg2.run_inspect()
        reports.append(dlg2.report.toPlainText())
        time.sleep(0.3)
    assert reports[0].startswith("Refused:") and reports[2].startswith("Refused:") and reports[1] == reports[3]
    assert "repeated-measures eligible): y 1" in reports[1] and "gaps between distinct times 2 to 2" in reports[1]
