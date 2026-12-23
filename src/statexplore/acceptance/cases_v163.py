"""Acceptance case of SX-ACC-1.6.3-1 (v1.6.3 corrective release): X163, executed inside the application that runs the
kit (the frozen executable for a kit run). It replays the v1.6.3 corrections of the independent review of v1.6.2
(AUD162-001: relative / clock-dependent dates and origins under the Date / time coding; AUD162-002: wide -> long with a
declared date coding accepted numeric and mixed schedules; INT-162-10: the AR(1) advisory note computed from date
storage ticks) on synthetic data built here, including genuine Excel workbooks written with openpyxl and read by the
application's importer. No R is needed. Expected values are independent of the code under test: the review's stated
expectations (StatExplore_v1.6.2_Audit_and_Correction_Package.zip: labels.py, fixed.py, clock.py, extra.py and their
logs), the AUD161-001 audit counts pinned by cases_v162 and plain datetime.date arithmetic. Every clock-sensitive call is
made more than once with a pause between, so a result that depends on the wall clock fails.

  X163.date.relative_text_refused   workbook with TEXT cells "now", "now", "today" under Date / time coding (days and
                                    seconds, origin 2020-01-01): the inspector, the encoder and long -> wide refuse with
                                    d03.reshape.invalid_spec (never an instant, a gap or an eligible person); three
                                    repeated runs give the identical refusal; the data are unchanged.
  X163.date.origin_fixed            origins "now", "today", " Today ", "2020-01", "2020" are refused (validate and
                                    encode); the fixed origins 2020-01-01 and 2019-12-31T12:00 give the same day
                                    numbers on two calls ([0, 2] and [0.5, 2.5]).
  X163.date.fixed_duplicate_control workbook with the fixed text date 2020-01-01 twice for one person: one duplicate
                                    (person, time) cell, one distinct visit, zero eligible, no gap; identical on two runs.
  X163.date.excel_blank_control     the AUD161-001 workbook (real date cell + empty cell) under Date / time coding: one
                                    missing time, zero eligible, no gap (the v1.6.2 correction kept).
  X163.reshape.numeric_schedule_refused
                                    wide -> long with a declared Date / time coding and the schedules [0, 1], [1, 2],
                                    [0, 86400000000000] and [datetime, 1]: every one refused d03.reshape.invalid_spec
                                    (no dataset returned), the wide data unchanged.
  X163.reshape.iso_replay           ISO text, date objects and timestamps as the declared schedule: the result records
                                    the coding and replays identically under it on two runs; uncoded labels and
                                    numeric offsets keep their v1.6.2 results.
  X163.preflight.ar1_date_note      AR(1) / CAR(1) preflight on a date time column: no spacing note in storage ticks
                                    (v1.6.2: 8.64e+10 / 1.728e+11), a "not assessed" note instead; the numeric
                                    control keeps its unequal-spacing note (1, 2).
"""
from __future__ import annotations

import datetime as dt
import re
import time

from .cases_a7 import _guarded
from .cases_v161 import _refusal, _same, _snap

X163_CHECKS = [
    ("X163.date.relative_text_refused", "AUD162-001 Excel text 'now' x2 + 'today' under Date / time coding: typed "
                                        "refusal d03.reshape.invalid_spec, repeated runs identical, data unchanged"),
    ("X163.date.origin_fixed", "AUD162-001 origins now / today / partial refused; a fixed origin gives the same times "
                               "on two calls"),
    ("X163.date.fixed_duplicate_control", "fixed text date 2020-01-01 twice: one duplicate cell, zero eligible, no gap"),
    ("X163.date.excel_blank_control", "AUD161-001 blank Excel date under Date / time coding: one missing time, zero "
                                      "eligible, no gap"),
    ("X163.reshape.numeric_schedule_refused", "AUD162-002 wide -> long with Date / time coding: [0,1], [1,2], "
                                              "[0,86400000000000], [datetime,1] refused typed, no result, data "
                                              "unchanged"),
    ("X163.reshape.iso_replay", "ISO schedule replays identically under the recorded coding; uncoded labels and "
                                "numeric offsets unchanged"),
    ("X163.preflight.ar1_date_note", "INT-162-10: no storage-tick spacing in the AR(1) note for a date time column; "
                                     "numeric control unchanged"),
]
CHECK_IDS = {"X163": [c for c, _ in X163_CHECKS]}
_NAME = dict(X163_CHECKS)

RID = "d03.reshape.invalid_spec"
ORIGIN = "2020-01-01"
# the review's inputs (labels.py / clock.py / extra.py): relative text cells, clock / partial origins, numeric schedules
RELATIVE_ROWS = [(1, "now", 5), (1, "now", 6), (1, "today", 7)]
FIXED_ROWS = [(1, "2020-01-01", 5), (1, "2020-01-01", 6)]
BAD_ORIGINS = ["now", "today", " Today ", "2020-01", "2020"]
FIXED_ORIGINS = {"2020-01-01": [0.0, 2.0], "2019-12-31T12:00": [0.5, 2.5]}     # dates 2020-01-01 / 2020-01-03
NUMERIC_SCHEDULES = {"[0,1]": [0, 1], "[1,2]": [1, 2], "[0,86400000000000]": [0, 86400000000000],
                     "[datetime,1]": [dt.datetime(2020, 1, 1), 1]}
V162_EVIDENCE = ("v1.6.2: 'now' cells became two different instants (a gap, an eligible person); origin 'now' / "
                 "'today' resolved against the wall clock; [0,1] under Date / time coding read as nanoseconds since "
                 "1970; the AR(1) note reported gaps in storage ticks (review labels.py / clock.py / extra.py)")


def case_x163(ctx) -> None:
    """The v1.6.3 corrections (see the module text)."""
    steps = [lambda check: _relative(ctx, check), _origins, lambda check: _fixed_dup(ctx, check),
             lambda check: _excel_blank(ctx, check), _numeric_schedule, _iso_replay, _ar1]
    for (cid, _n), fn in zip(X163_CHECKS, steps):
        _guarded(ctx, [(cid, _NAME[cid])], fn)


# ==== helpers ===========================================================================================================
def _ds(data: dict):
    import pandas as pd

    from ..core.dataset import Dataset, SourceInfo
    from ..core.importers import _infer_meta

    f = pd.DataFrame(data)
    return Dataset(f, [_infer_meta(i, c, f[c]) for i, c in enumerate(f)], SourceInfo("kit_x163.csv", "csv"))


def _text_workbook(path, rows):
    """A genuine Excel workbook with literal TEXT cells in t (the review's labels.py / fixed.py layout)."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["pid", "t", "y"])
    for pid, t, y in rows:
        ws.append([pid, t, y])
    wb.save(path)
    return path


def _coding(units="days", origin=ORIGIN):
    from ..core.structure import TimeCoding

    return TimeCoding("datetime", units=units, origin=origin)


def _twice(call):
    a = call()
    time.sleep(0.05)
    return a, call()


def _wide():
    return _ds({"pid": [1, 2], "m0": [1.0, 3.0], "m1": [2.0, 4.0]})


# ==== checks ============================================================================================================
def _relative(ctx, check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.importers import import_xlsx
    from ..core.structure import LongToWideSpec, long_to_wide

    ds = import_xlsx(_text_workbook(ctx.dir("aud162") / "relative.xlsx", RELATIVE_ROWS))
    before = _snap(ds)
    want, got = {}, {}
    for units in ("days", "seconds"):
        c = _coding(units)
        runs = []
        for _ in range(3):
            runs.append(_refusal(lambda c=c: inspect(ds, ["pid"], "t", ["y"], coding=c)))
            time.sleep(0.05)
        rid, msg = runs[0]
        want[units] = (RID, True, True, True, RID, RID)
        got[units] = (rid, "'now'" in msg and "fixed, complete" in msg, "(2 row(s))" in msg,
                      runs[1:] == runs[:1] * 2, _refusal(lambda c=c: c.encode(ds.raw["t"]))[0],
                      _refusal(lambda c=c: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=c)))[0])
    want["unchanged"], got["unchanged"] = True, _same(ds, before)
    check("X163.date.relative_text_refused", _NAME["X163.date.relative_text_refused"], want, got,
          evidence=f"imported t dtype {ds.raw['t'].dtype}; {V162_EVIDENCE}")


def _origins(check) -> None:
    import pandas as pd

    col = pd.Series(pd.to_datetime(["2020-01-01", "2020-01-03"]), name="t")
    want, got = {}, {}
    for o in BAD_ORIGINS:
        tc = _coding(origin=o)
        rid, msg = _refusal(tc.validate)
        want[o] = (RID, True, RID)
        got[o] = (rid, "origin" in msg, _refusal(lambda tc=tc: tc.encode(col))[0])
    for o, expect in FIXED_ORIGINS.items():
        a, b = _twice(lambda o=o: _coding(origin=o).encode(col).tolist())
        want[o], got[o] = (expect, expect), (a, b)
    check("X163.date.origin_fixed", _NAME["X163.date.origin_fixed"], want, got)


def _fixed_dup(ctx, check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.importers import import_xlsx

    ds = import_xlsx(_text_workbook(ctx.dir("aud162") / "fixed.xlsx", FIXED_ROWS))
    secs = _coding("seconds")
    r1, r2 = _twice(lambda: inspect(ds, ["pid"], "t", ["y"], coding=secs))
    got = [(len(r.duplicate_cells), r.distinct_visits, r.eligible_distinct, r.gap_range, r.missing_time_rows)
           for r in (r1, r2)]
    check("X163.date.fixed_duplicate_control", _NAME["X163.date.fixed_duplicate_control"],
          ([(1, {"y": 1}, {"y": 0}, None, 0)] * 2, True, [0.0, 0.0]),
          (got, r1.lines() == r2.lines(), secs.encode(ds.raw["t"]).tolist()))


def _excel_blank(ctx, check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.importers import import_xlsx
    from .cases_v162 import AUDIT_DATE_CONTROL, AUDIT_ROWS, _control, _workbook

    ds = import_xlsx(_workbook(ctx.dir("aud161") / "case.xlsx", AUDIT_ROWS))
    before = _snap(ds)
    r1, r2 = _twice(lambda: inspect(ds, ["pid"], "t", ["y"], coding=_coding()))
    check("X163.date.excel_blank_control", _NAME["X163.date.excel_blank_control"],
          (AUDIT_DATE_CONTROL, AUDIT_DATE_CONTROL, True), (_control(r1), _control(r2), _same(ds, before)))


def _numeric_schedule(check) -> None:
    from ..core.structure import ReshapeSpec, wide_to_long

    want, got = {}, {}
    for label, tv in NUMERIC_SCHEDULES.items():
        ds = _wide()
        before, n_vars = _snap(ds), list(ds.variables)
        out = _refusal(lambda tv=tv, ds=ds: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv,
                                                                          time_coding=_coding().to_dict())))
        want[label] = (RID, True, True)
        got[label] = (out[0], _same(ds, before), list(ds.variables) == n_vars)
    check("X163.reshape.numeric_schedule_refused", _NAME["X163.reshape.numeric_schedule_refused"], want, got,
          evidence=V162_EVIDENCE)


def _iso_replay(check) -> None:
    import pandas as pd

    from ..core.structure import ReshapeSpec, TimeCoding, wide_to_long

    days = _coding()
    want, got = {}, {}
    for label, tv, expect in (("iso_text", ["2020-01-01", "2020-01-02"], [0.0, 1.0]),
                              ("date_objects", [dt.date(2020, 1, 1), dt.date(2020, 1, 8)], [0.0, 7.0]),
                              ("timestamps", [pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-01 12:00")], [0.0, 0.5])):
        ds = _wide()
        before = _snap(ds)
        r1, r2 = _twice(lambda tv=tv, ds=ds: wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, tv,
                                                                           time_coding=days.to_dict())))
        rec = r1.provenance[-1]["time_coding"]
        replay = TimeCoding(**rec).encode(r1.raw["time"]).tolist() if isinstance(rec, dict) else None
        want[label] = (days.to_dict(), sorted(expect * 2), [1.0, 2.0, 3.0, 4.0], True, True)
        got[label] = (rec, None if replay is None else sorted(replay), r1.raw["y"].tolist(),
                      bool(r1.raw.equals(r2.raw)), _same(ds, before))
    ds = _wide()
    num = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, [0, 7],
                                       time_coding=TimeCoding("numeric", units="days").to_dict()))
    lab = wide_to_long(ds, ReshapeSpec("pid", {"y": ["m0", "m1"]}, ["pre", "post"]))
    want["numeric_offsets"] = ([0.0, 7.0, 0.0, 7.0], "float64")
    got["numeric_offsets"] = (num.raw["time"].tolist(), str(num.raw["time"].dtype))
    want["uncoded_labels"] = ([(1, "post", 2.0), (1, "pre", 1.0), (2, "post", 4.0), (2, "pre", 3.0)], None, "string")
    got["uncoded_labels"] = (sorted(zip(lab.raw["pid"], lab.raw["time"], lab.raw["y"])),
                             lab.provenance[-1]["time_coding"], str(lab.raw["time"].dtype))
    check("X163.reshape.iso_replay", _NAME["X163.reshape.iso_replay"], want, got)


def _ar1(check) -> None:
    import numpy as np
    import pandas as pd

    from ..analysis.longitudinal_preflight import preflight
    from ..analysis.mixed import MixedSpec

    dates = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-04"] * 4)
    ds = _ds({"pid": np.repeat([1, 2, 3, 4], 3), "t": dates, "y": np.arange(12.0)})
    want, got = {}, {}
    for residual in ("ar1", "car1"):
        rep = preflight(ds, "y", "pid", "t", [], MixedSpec("y", "pid", "t", residual=residual))
        text = " ".join(rep.notes + rep.warnings)
        want[residual] = (False, False, True)
        got[residual] = (bool(re.search(r"8\.64e\+\d+|86400000", text)), "Unequal spacing" in text,
                         "Spacing of the time variable not assessed" in text)
    ds2 = _ds({"pid": np.repeat([1, 2, 3, 4], 3), "t": [0.0, 1.0, 3.0] * 4, "y": np.arange(12.0)})
    rep = preflight(ds2, "y", "pid", "t", [], MixedSpec("y", "pid", "t", residual="ar1"))
    want["numeric_control"] = True
    got["numeric_control"] = any(n.startswith("Unequal spacing: within-participant gaps between observed occasions "
                                              "take 2 different values (1, 2)") for n in rep.notes)
    check("X163.preflight.ar1_date_note", _NAME["X163.preflight.ar1_date_note"], want, got,
          evidence="v1.6.2 dc386fb on this data (INT-162-10): 'Unequal spacing: ... take 2 different values (8.64e+10, "
                   "1.728e+11)' for dates one / two days apart (docs/v1.6.3/WS_KIT_NOTES.md)")


CASES = [("X163", case_x163)]
