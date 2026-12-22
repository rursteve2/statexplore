"""Acceptance case of SX-ACC-1.6.2-1 (v1.6.2 corrective release): X162, executed inside the application that runs the
kit (the frozen executable for a kit run). It replays the v1.6.2 corrections of the independent review of v1.6.1
(AUD161-001: a blank Excel date counted as a second visit under numeric coding; the five wide-to-long coding probes;
G5-04 decimal spacing) on synthetic data built here, including a genuine Excel workbook written with openpyxl and read
by the application's importer. No R is needed. Expected values are independent of the code under test: the audit's
stated expectations (pinned below, from StatExplore_161_Independent_Audit.zip: developer handoff, check.py / gui.py,
dates311.log, gui.log, probes311.log) and `cases_v161._oracle`, the brute-force count over plain Python row tuples (dates
turned into day numbers with datetime.date arithmetic).

  X162.date.excel_blank_refused     the audit's two-row workbook (real date cell + empty cell): numeric and occasion-
                                    index coding refused with d03.reshape.invalid_spec and a pointer to Date / time
                                    coding (v1.6.1: one eligible person, gap ~9.225e18); the date/time control (days,
                                    origin 2020-01-01): 1 missing time, 1 visit, 0 eligible, no gap, row metric 1;
                                    long -> wide still refuses the missing time; data unchanged.
  X162.date.positive_control        two real dates Jan 1 / Jan 3: 2 visits, 1 eligible person, gap 2 days; long -> wide
                                    gives one row with two date columns.
  X162.date.oracle_grid             200 random small date datasets (missing dates, four storage resolutions) plus a
                                    filtered and an all-missing case: every count field = the brute-force oracle; no
                                    raw exception; data unchanged.
  X162.date.type_safety             s / ms / us / ns resolutions, time-zone aware dates (aware origin required, DST
                                    hours exact), durations, numbers under date/time coding, object date columns and
                                    periods: typed refusals or correct values; inputs unchanged.
  X162.reshape.declared_coding      wide -> long with a declared coding is validated: ['0','bad','1'] and ['0','Inf']
                                    (numeric, occasion index) -> d03.reshape.invalid_spec; [0,2,7] occasion index ->
                                    d03.time.equidistant_substitution; [0,2,7] numeric and uncoded labels accepted.
  X162.inspect.decimal_spacing      G5-04: [0,0.1,0.2,0.3] regular (raw gaps reported), [0,0.1,0.2,0.4] irregular.
  X162.gui.inspector_dates          the real route Mixed & Longitudinal Models > Inspect / long -> wide in a real
                                    window on the imported workbook: numeric coding refused on the page (no dialog),
                                    the date/time control reports the audit counts.
"""
from __future__ import annotations

import datetime as dt
import random

from .cases_a7 import _guarded
from .cases_v161 import _oracle, _refusal, _same, _snap

X162_CHECKS = [
    ("X162.date.excel_blank_refused", "AUD161-001 two-row workbook: numeric / occasion-index coding of dates refused "
                                      "(d03.reshape.invalid_spec, points to Date / time); date/time control 1 missing "
                                      "time, 0 eligible, no gap; data unchanged"),
    ("X162.date.positive_control", "two real dates Jan 1 / Jan 3: 2 visits, 1 eligible, gap 2 days; long -> wide works"),
    ("X162.date.oracle_grid", "200 random date datasets + filtered + all-missing: every count = brute-force oracle"),
    ("X162.date.type_safety", "resolutions, time zones, durations, numbers, object dates, periods: typed refusals or "
                              "correct values; inputs unchanged"),
    ("X162.reshape.declared_coding", "wide -> long declared coding binding: 5 audit probes refused with the required ids; "
                                     "[0,2,7] numeric and uncoded labels accepted"),
    ("X162.inspect.decimal_spacing", "G5-04: [0,0.1,0.2,0.3] regular, [0,0.1,0.2,0.4] irregular; raw gaps reported"),
    ("X162.gui.inspector_dates", "Mixed & Longitudinal Models > Inspect on the imported workbook: numeric refused on "
                                 "the page, date/time control counts"),
]
CHECK_IDS = {"X162": [c for c, _ in X162_CHECKS]}
_NAME = dict(X162_CHECKS)

# The audit's stated expectations (developer handoff AUD161-001 and gui.log, date/time control) and what v1.6.1 reported
# under numeric coding (gui.log) - the latter kept as evidence text only.
AUDIT_DATE_CONTROL = {"missing_time_rows": 1, "distinct_visits": {"y": 1}, "eligible_distinct": {"y": 0},
                      "gap_range": None, "repeated_eligible": 1}
V161_NUMERIC = "1 eligible person, gaps between distinct times 9.22495e+18 to 9.22495e+18"
RID = "d03.reshape.invalid_spec"
EQUI = "d03.time.equidistant_substitution"
ORIGIN = "2020-01-01"


def case_x162(ctx) -> None:
    """The v1.6.2 corrections (see the module text)."""
    steps = [lambda check: _excel_blank(ctx, check), lambda check: _positive(ctx, check), _grid, _types, _reshape,
             _decimal]
    for (cid, _n), fn in zip(X162_CHECKS[:-1], steps):
        _guarded(ctx, [(cid, _NAME[cid])], fn)
    _gui(ctx)


# ==== helpers ===========================================================================================================
def _ds(data: dict):
    import pandas as pd

    from ..core.dataset import Dataset, SourceInfo
    from ..core.importers import _infer_meta

    f = pd.DataFrame(data)
    return Dataset(f, [_infer_meta(i, c, f[c]) for i, c in enumerate(f)], SourceInfo("kit_x162.csv", "csv"))


def _workbook(path, rows):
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
    return path


AUDIT_ROWS = [(1, dt.datetime(2020, 1, 1), 5), (1, None, 6)]
POSITIVE_ROWS = [(1, dt.datetime(2020, 1, 1), 5), (1, dt.datetime(2020, 1, 3), 6)]


def _codings():
    from ..core.structure import TimeCoding

    return (TimeCoding("numeric", units="days"), TimeCoding("occasion_index"),
            TimeCoding("datetime", units="days", origin=ORIGIN))


def _control(r) -> dict:
    return {"missing_time_rows": r.missing_time_rows, "distinct_visits": r.distinct_visits,
            "eligible_distinct": r.eligible_distinct, "gap_range": r.gap_range, "repeated_eligible": r.repeated_eligible}


# ==== checks ============================================================================================================
def _excel_blank(ctx, check) -> None:
    import pandas as pd

    from ..analysis.structure_checks import inspect
    from ..core.importers import import_xlsx
    from ..core.structure import LongToWideSpec, long_to_wide

    num, occ, days = _codings()
    ds = import_xlsx(_workbook(ctx.dir("aud161") / "case.xlsx", AUDIT_ROWS))
    before = _snap(ds)
    refusals = []
    for c in (num, occ):
        rid, msg = _refusal(lambda c=c: inspect(ds, ["pid"], "t", ["y"], coding=c))
        refusals.append((rid, "Date / time coding" in msg and "calendar dates" in msg))
    r = inspect(ds, ["pid"], "t", ["y"], coding=days)
    wide = _refusal(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=days)))
    check("X162.date.excel_blank_refused", _NAME["X162.date.excel_blank_refused"],
          (True, [(RID, True), (RID, True)], AUDIT_DATE_CONTROL, RID, True, True),
          (pd.api.types.is_datetime64_any_dtype(ds.raw["t"].dtype), refusals, _control(r), wide[0],
           "without a time value" in wide[1], _same(ds, before)),
          evidence=f"imported t dtype {ds.raw['t'].dtype}; v1.6.1 numeric coding: {V161_NUMERIC} (audit gui.log)")


def _positive(ctx, check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.importers import import_xlsx
    from ..core.structure import LongToWideSpec, long_to_wide

    _num, _occ, days = _codings()
    ds = import_xlsx(_workbook(ctx.dir("aud161") / "positive.xlsx", POSITIVE_ROWS))
    r = inspect(ds, ["pid"], "t", ["y"], coding=days)
    w = long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=days), confirmed=True)
    check("X162.date.positive_control", _NAME["X162.date.positive_control"],
          ({"y": 2}, {"y": 1}, (2.0, 2.0), 0, 1, 2),
          (r.distinct_visits, r.eligible_distinct, r.gap_range, r.missing_time_rows, len(w.raw),
           sum(1 for c in w.raw.columns if str(c).startswith("y_2020-01-0"))))


def _grid(check) -> None:
    import numpy as np
    import pandas as pd

    from ..analysis.structure_checks import inspect
    from ..core.derive import FilterSpec

    _num, _occ, days = _codings()
    origin = dt.date(2020, 1, 1)
    rng = random.Random(16201)
    bad = []
    for case in range(200):
        n = rng.randint(1, 14)
        rows = [(rng.choice(["p1", "p2", "p3", None]), None,
                 rng.choice([dt.date(2020, 1, 1), dt.date(2020, 1, 2), dt.date(2020, 1, 4), dt.date(2020, 1, 8), None]),
                 rng.choice([1.0, 2.0, None]), rng.choice([1.0, 7.0, None])) for _ in range(n)]
        unit = ("ns", "us", "ms", "s")[case % 4]
        t = pd.Series(pd.to_datetime([None if r[2] is None else r[2].isoformat() for r in rows])).dt.as_unit(unit)
        ds = _ds({"pid": [r[0] for r in rows], "t": t, "y": [np.nan if r[3] is None else r[3] for r in rows],
                  "z": [np.nan if r[4] is None else r[4] for r in rows]})
        before = _snap(ds)
        r = inspect(ds, ["pid"], "t", ["y", "z"], coding=days)
        o = _oracle([(p, s, None if d is None else float((d - origin).days), y, z) for p, s, d, y, z in rows], False)
        got = {"n_persons": r.n_persons, "incomplete": r.incomplete_key_rows, "missing_time": r.missing_time_rows,
               "gap_range": r.gap_range, "irregular": r.persons_irregular_gaps, "row_metric": r.repeated_eligible,
               "absent": r.absent_cells, "dup_cells": len(r.duplicate_cells), "singletons": len(r.singletons),
               **{f"{m}_{v}": d[v] for v in ("y", "z") for m, d in
                  (("distinct", r.distinct_visits), ("eligible", r.eligible_distinct),
                   ("missing", r.missing_visits), ("conflicts", r.conflicting_cells))}}
        got = {k: v for k, v in got.items() if k in o}
        if got != {k: o[k] for k in got} or not _same(ds, before):
            bad.append((case, unit, rows))
    f = _ds({"pid": [1, 1, 2, 2, 3], "t": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-01", None, "2020-01-05"]),
             "y": [1, 2, 3, 4, 5], "keep": [1, 1, 1, 1, 0]})
    f.add_filter(FilterSpec("keep", "==", 1))
    rf = inspect(f, ["pid"], "t", ["y"], coding=days)
    allmiss = _ds({"pid": [1, 1, 2], "t": pd.Series(pd.to_datetime([None, None, None])), "y": [1, 2, 3]})
    ra = inspect(allmiss, ["pid"], "t", ["y"], coding=days)
    check("X162.date.oracle_grid", _NAME["X162.date.oracle_grid"],
          ([], (4, 1, 2, 1, {"y": 1}, (1.0, 1.0)), (3, {"y": 0}, None)),
          (bad[:3], (rf.n_rows, rf.n_rows_filtered_out, rf.n_persons, rf.missing_time_rows, rf.eligible_distinct,
                     rf.gap_range), (ra.missing_time_rows, ra.eligible_distinct, ra.gap_range)),
          evidence="seed 16201; oracle = cases_v161._oracle over day numbers")


def _types(check) -> None:
    import math

    import pandas as pd

    from ..core.structure import TimeCoding

    num, occ, days = _codings()
    hours = TimeCoding("datetime", units="hours", origin=ORIGIN)
    want, got = [], []

    def norm(xs):
        return [None if isinstance(v, float) and math.isnan(v) else v for v in xs]

    for unit in ("s", "ms", "us", "ns"):
        col = pd.Series(pd.to_datetime(["2020-01-01 00:00", None, "2020-01-03 12:00"]).as_unit(unit), name="t")
        before = col.copy(deep=True)
        want.append((unit, [0.0, None, 60.0], RID, RID, True))
        got.append((unit, norm(hours.encode(col).tolist()), _refusal(lambda: num.encode(col))[0],
                    _refusal(lambda: occ.encode(col))[0], bool(col.equals(before))))
    aware = pd.Series(pd.to_datetime(["2020-03-07 12:00", None, "2020-03-09 12:00"]).tz_localize("America/New_York"),
                      name="t")
    want.append(("tz", RID, [0.0, None, 47.0], RID, RID))
    got.append(("tz", _refusal(lambda: days.encode(aware))[0],
                norm(TimeCoding("datetime", units="hours", origin="2020-03-07T12:00-05:00").encode(aware).tolist()),
                _refusal(lambda: num.encode(aware))[0], _refusal(lambda: occ.encode(aware))[0]))
    td = pd.Series(pd.to_timedelta(["1 day", None, "3 days"]), name="t")
    want.append(("duration", [RID, RID, RID]))
    got.append(("duration", [_refusal(lambda c=c: c.encode(td))[0] for c in (num, occ, days)]))
    want.append(("number_as_date", RID))
    got.append(("number_as_date", _refusal(lambda: days.encode(pd.Series([0.0, 1.0], name="t")))[0]))
    obj = pd.Series([dt.date(2020, 1, 1), None, dt.date(2020, 1, 2)], dtype=object, name="t")
    want.append(("object_dates", RID, RID, [0.0, None, 1.0]))
    got.append(("object_dates", _refusal(lambda: num.encode(obj))[0], _refusal(lambda: occ.encode(obj))[0],
                norm(days.encode(obj).tolist())))
    per = pd.Series(pd.period_range("2020-01-01", periods=2, freq="D"), name="t")
    want.append(("period", RID, [0.0, 1.0]))
    got.append(("period", _refusal(lambda: num.encode(per))[0], days.encode(per).tolist()))
    want.append(("numeric_unchanged", [0.0, None, 2.0, 7.0], [1.0, None, 2.0]))
    got.append(("numeric_unchanged", norm(num.encode(pd.Series([0.0, float("nan"), 2.0, 7.0])).tolist()),
                norm(occ.encode(pd.Series([0.0, float("nan"), 2.0])).tolist())))
    check("X162.date.type_safety", _NAME["X162.date.type_safety"], want, got)


def _reshape(check) -> None:
    from ..core.structure import ReshapeSpec, TimeCoding, wide_to_long

    want, got = {}, {}
    for kind in ("numeric", "occasion_index"):
        for label, tv in (("bad", ["0", "bad", "1"]), ("text_inf", ["0", "Inf"])):
            wide = _ds({"pid": [1], **{f"y{i}": [float(i)] for i in range(len(tv))}})
            before = _snap(wide)
            spec = ReshapeSpec("pid", {"y": [f"y{i}" for i in range(len(tv))]}, tv,
                               time_coding=TimeCoding(kind, units="days").to_dict())
            want[f"{kind}/{label}"] = (RID, True)
            got[f"{kind}/{label}"] = (_refusal(lambda s=spec, w=wide: wide_to_long(w, s))[0], _same(wide, before))
    wide = _ds({"pid": [1], "y0": [0.0], "y1": [1.0], "y2": [2.0]})
    cols = {"y": ["y0", "y1", "y2"]}
    want["occasion_index/irregular"] = EQUI
    got["occasion_index/irregular"] = _refusal(lambda: wide_to_long(wide, ReshapeSpec(
        "pid", cols, [0, 2, 7], time_coding=TimeCoding("occasion_index").to_dict())))[0]
    num = wide_to_long(wide, ReshapeSpec("pid", cols, [0, 2, 7],
                                         time_coding=TimeCoding("numeric", units="days").to_dict()))
    lab = wide_to_long(wide, ReshapeSpec("pid", cols, ["pre", "mid", "post"]))
    want["numeric/irregular_valid"] = [0.0, 2.0, 7.0]
    got["numeric/irregular_valid"] = num.raw["time"].tolist()
    want["uncoded_labels"] = ({"pre": 0.0, "mid": 1.0, "post": 2.0}, None)
    got["uncoded_labels"] = (dict(zip(lab.raw["time"], lab.raw["y"])), lab.provenance[-1]["time_coding"])
    check("X162.reshape.declared_coding", _NAME["X162.reshape.declared_coding"], want, got,
          evidence="v1.6.1: the five coded probes were accepted (audit probes311.log, coding recorded as provenance only)")


def _decimal(check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.structure import TimeCoding

    num = TimeCoding("numeric", units="days")
    reg = inspect(_ds({"pid": [1] * 4, "t": [0, 0.1, 0.2, 0.3], "y": [1, 2, 3, 4]}), ["pid"], "t", ["y"], coding=num)
    irr = inspect(_ds({"pid": [1] * 4, "t": [0, 0.1, 0.2, 0.4], "y": [1, 2, 3, 4]}), ["pid"], "t", ["y"], coding=num)
    check("X162.inspect.decimal_spacing", _NAME["X162.inspect.decimal_spacing"],
          (0, (0.09999999999999998, 0.1), 1), (reg.persons_irregular_gaps, reg.gap_range, irr.persons_irregular_gaps),
          evidence="v1.6.1: [0,0.1,0.2,0.3] flagged irregular (audit probes311.log case 'decimal')")


# ==== GUI ===============================================================================================================
def _gui(ctx) -> None:
    from .cases_b2 import _with_window

    _with_window(ctx, "x162", [("X162.gui.inspector_dates", _NAME["X162.gui.inspector_dates"])],
                 lambda win, check: _gui_body(ctx, win, check))


def _gui_body(ctx, win, check) -> None:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication

    from ..core.importers import import_xlsx
    from ..core.project import Project
    from ..gui.longitudinal_dialogs import LongitudinalInspectorDialog

    win.st.set_project(Project(import_xlsx(_workbook(ctx.dir("aud161_gui") / "case.xlsx", AUDIT_ROWS))))
    win.pump(0.3)
    page = win.page("Mixed & Longitudinal Models")
    seen: dict = {}

    def step():
        dlg = QApplication.activeModalWidget()
        if not isinstance(dlg, LongitudinalInspectorDialog):
            seen["tries"] = seen.get("tries", 0) + 1
            if seen["tries"] < 100:
                QTimer.singleShot(100, step)
            return
        dlg.person.setCurrentIndex(dlg.person.findData("pid"))
        dlg.time.setCurrentIndex(dlg.time.findData("t"))
        dlg.kind.setCurrentIndex(dlg.kind.findData("numeric"))
        dlg.units.setText("days")
        for i in range(dlg.values.count()):
            if dlg.values.item(i).data(Qt.UserRole) == "y":
                dlg.values.item(i).setCheckState(Qt.Checked)
        dlg.inspect_btn.click()
        seen["numeric"] = dlg.report.toPlainText()
        dlg.kind.setCurrentIndex(dlg.kind.findData("datetime"))
        dlg.origin.setText(ORIGIN)
        dlg.inspect_btn.click()
        seen["datetime"] = dlg.report.toPlainText()
        dlg.reject()
    QTimer.singleShot(150, step)
    page._inspector()           # the page's "Inspect / long -> wide..." slot (modal exec, driven by step)
    win.pump(0.2)
    n, d = seen.get("numeric", "dialog not shown"), seen.get("datetime", "dialog not shown")
    want = (True, True, False, True, True, True)
    got = (n.startswith("Refused:"), "Date / time coding" in n, "eligible): y 1" in n,
           "Rows with a missing time value (excluded from the visit checks below): 1" in d,
           "repeated-measures eligible): y 0 -- no person is eligible" in d, "gaps between distinct times" not in d)
    check("X162.gui.inspector_dates", _NAME["X162.gui.inspector_dates"], want, got,
          evidence=f"numeric: {n[:240]!r}; date/time: {d[:300]!r}")


CASES = [("X162", case_x162)]
