"""Acceptance case of SX-ACC-1.6.1-1 (v1.6.1 corrective release): X161, executed inside the application that runs the
kit (the frozen executable for a kit run). It replays the v1.6.1 corrections of the independent post-release audit of
v1.6.0 (AUD160-001 / -002 longitudinal inspector, AUD160-003 time coding; owner decisions OWN-161-03 / -04) and of the
fix review R1 (R1-F1 text / pd.NA ordered visits, R1-F2 occasion ranks over included rows, R1-F3 ambiguous key) on
synthetic data built here. No R is needed. Every expected value is independent of the code under test: the audit's
stated expectations (pinned below, from the v1.6.1 correction handoff README) and `_oracle`, a brute-force count over
plain Python row tuples that shares no code with the pandas implementation.

  X161.inspect.aud001_example       the audit example (AUD160-001): 3 persons (not 4), 1 person with >= 2 distinct
                                    observed visits (not 4), gap range 1-1 (not 0-1); incomplete-key and missing-time
                                    rows reported; the conflicting duplicate counted once and reported (OWN-161-04);
                                    the row-count metric kept and labelled "Row count, not visits"; data unchanged.
  X161.inspect.aud002_nested_declared  the audit example (AUD160-002): a declared nesting defines the key site + pid
                                    (key kind nested_declared) without observed reuse; one incomplete composite key;
                                    1 eligible (not 2); undeclared: v1.6.0 meaning kept; reuse + nesting: the inspector
                                    and long -> wide use the same key.
  X161.inspect.duplicates_conflict  identical duplicates count once without conflict; a duplicate with one missing value
                                    is a tie, not a conflict; conflicting duplicates alone never make a person eligible.
  X161.inspect.missing_and_outcomes per-outcome missing visits / distinct visits / eligibility (multiple outcomes);
                                    missing visits counted over complete-key rows with a valid time; irregular schedule
                                    gaps over distinct times; "no person is eligible"; filtered rows reported, not counted.
  X161.inspect.oracle_grid          300 random small datasets (with / without declared nesting): every count field =
                                    the brute-force oracle; data unchanged.
  X161.inspect.ambiguous_key        undeclared local-id reuse: conflict and eligibility lines suppressed with the
                                    reason (R1-F3), d03.keys.ambiguous_nesting note kept.
  X161.time.nonfinite_refused       +/-infinity in numeric and occasion-index coding: typed refusal
                                    d03.reshape.invalid_spec naming the column (AUD160-003); the input is unchanged.
  X161.time.nonnumeric_refused      a non-numeric, non-missing value: refused (v1.6.0 made it a missing occasion).
  X161.time.downstream_refused      inspector, long -> wide (numeric / occasion index) and wide -> long declared times
                                    (inf, NaN): refused with d03.reshape.invalid_spec; valid declared times reshape.
  X161.time.valid_controls          valid codings unchanged (missing kept, single time, irregular numeric accepted,
                                    the occasion-index equidistance refusal id unchanged); occasion ranks use the
                                    included rows only while every row is validated (R1-F2).
  X161.visit.text_ordered           an imported text visit column (pandas "string" dtype) and pd.NA: ordered-visit
                                    coding encodes 1..k and keeps a blank visit missing; inspector and long -> wide work
                                    (v1.6.0: TypeError "unhashable type: 'list'", R1-F1, pre-existing P2).
  X161.gui.inspector                the real route Mixed & Longitudinal Models > Inspect / long -> wide in a real window:
                                    the dialog reports the audit counts and refuses an infinite time on the page.
"""
from __future__ import annotations

import math
import random

from .cases_a7 import _guarded

X161_CHECKS = [
    ("X161.inspect.aud001_example", "AUD160-001 audit example: 3 persons, 1 eligible, gap 1-1; incomplete / missing-time "
                                    "rows and the conflicting duplicate reported; row-count metric relabelled; data "
                                    "unchanged"),
    ("X161.inspect.aud002_nested_declared", "AUD160-002 audit example: declared nesting -> key site + pid "
                                            "(nested_declared), 1 incomplete composite key, 1 eligible; same key as "
                                            "long -> wide"),
    ("X161.inspect.duplicates_conflict", "identical duplicate once / no conflict; one-missing duplicate = tie; "
                                         "conflicting duplicates alone not eligible (OWN-161-04)"),
    ("X161.inspect.missing_and_outcomes", "per-outcome missing / distinct visits and eligibility; distinct-time gaps; "
                                          "no eligible subjects; filtered rows reported, not counted"),
    ("X161.inspect.oracle_grid", "300 random datasets (nested / not): every count = brute-force oracle; data unchanged"),
    ("X161.inspect.ambiguous_key", "undeclared reuse: conflict / eligibility lines suppressed with the reason (R1-F3)"),
    ("X161.time.nonfinite_refused", "+/-inf times (numeric, occasion index): d03.reshape.invalid_spec naming the "
                                    "column; input unchanged"),
    ("X161.time.nonnumeric_refused", "non-numeric non-missing times: d03.reshape.invalid_spec (never a missing "
                                     "occasion)"),
    ("X161.time.downstream_refused", "inspector / long -> wide / wide -> long declared times refuse inf and NaN; "
                                     "valid times reshape; data unchanged"),
    ("X161.time.valid_controls", "valid codings unchanged; equidistance refusal id unchanged; occasion ranks over "
                                 "included rows, all rows validated (R1-F2)"),
    ("X161.visit.text_ordered", "imported text visits / pd.NA: ordered-visit coding 1..k, blank visit missing; "
                                "inspector and long -> wide work (R1-F1)"),
    ("X161.gui.inspector", "Mixed & Longitudinal Models > Inspect: audit counts on the page; infinite time refused on "
                           "the page"),
]
CHECK_IDS = {"X161": [c for c, _ in X161_CHECKS]}
_NAME = dict(X161_CHECKS)

# The audit's stated expectations (v1.6.1 correction handoff README, "Confirmed inspector findings"), and what v1.6.0
# reported (reproduction.txt) - kept as evidence text only.
AUDIT_001 = {"n_persons": 3, "eligible_distinct": {"y": 1}, "gap_range": (1.0, 1.0)}      # v1.6.0: 4, 4, (0, 1)
AUDIT_002 = {"key": ["site", "pid"], "incomplete_key_rows": 1, "eligible_distinct": {"y": 1}}   # v1.6.0: ['pid'], 0, 2
RID = "d03.reshape.invalid_spec"


def case_x161(ctx) -> None:
    """The v1.6.1 corrections (see the module text)."""
    steps = [_aud001, _aud002, _duplicates, _missing_outcomes, _grid, _ambiguous, _nonfinite, _nonnumeric,
             _downstream, _valid, lambda check: _text_visits(ctx, check)]
    for (cid, _n), fn in zip(X161_CHECKS[:-1], steps):
        _guarded(ctx, [(cid, _NAME[cid])], fn)
    _gui(ctx)


# ==== helpers ===========================================================================================================
def _ds(data: dict):
    import pandas as pd

    from ..core.dataset import Dataset, SourceInfo
    from ..core.importers import _infer_meta

    f = pd.DataFrame(data)
    return Dataset(f, [_infer_meta(i, c, f[c]) for i, c in enumerate(f)], SourceInfo("kit_x161.csv", "csv"))


def _snap(ds):
    return ds.analysis_frame(list(ds.variables), filtered=False).copy(deep=True)


def _same(ds, before) -> bool:
    return bool(_snap(ds).equals(before))


def _num():
    from ..core.structure import TimeCoding

    return TimeCoding("numeric", units="days")


def _refusal(call) -> tuple:
    """(rid, message) of the DeriveRefused raised by call(); ("NOT REFUSED", result) otherwise; other exceptions
    propagate as ("ERROR", text)."""
    from ..core.derive import DeriveRefused

    try:
        out = call()
    except DeriveRefused as e:
        return e.rid, str(e)
    except Exception as e:      # noqa: BLE001 - an untyped error is a failure of the check, shown as such
        return "ERROR", f"{type(e).__name__}: {e}"
    return "NOT REFUSED", repr(out)[:200]


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def _oracle(rows: list[tuple], nested: bool) -> dict:
    """Brute force over (pid, site, t, y, z) tuples; plain Python, no pandas, no application code."""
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
    cells_all = {(key(r), r[2]) for r in timed}
    for i, v in ((3, "y"), (4, "z")):
        cells = {(key(r), r[2]) for r in timed if not _missing(r[i])}
        out[f"distinct_{v}"] = len(cells)
        out[f"eligible_{v}"] = sum(1 for p in persons if sum(1 for c in cells if c[0] == p) >= 2)
        out[f"missing_{v}"] = sum(1 for r in timed if _missing(r[i]))
        conflicts, cpersons = 0, set()
        for c in cells_all:
            vals = {r[i] for r in timed if (key(r), r[2]) == c and not _missing(r[i])}
            if len(vals) > 1:
                conflicts += 1
                cpersons.add(c[0])
        out[f"conflicts_{v}"] = conflicts
        out[f"conflict_persons_{v}"] = len(cpersons)
    dup = [c for c in cells_all if sum(1 for r in timed if (key(r), r[2]) == c) > 1]
    out["dup_cells"] = len(dup)
    norm = lambda x: None if _missing(x) else x       # noqa: E731
    out["ties"] = sum(1 for c in dup if len({(norm(r[3]), norm(r[4])) for r in timed if (key(r), r[2]) == c}) > 1)
    out["singletons"] = sum(1 for p in persons if sum(1 for r in keyed if key(r) == p) == 1)
    out["row_metric"] = sum(1 for p in persons if sum(1 for r in keyed if key(r) == p and not _missing(r[3])) >= 2)
    sched = sorted({r[2] for r in timed})
    out["absent"] = sum(1 for p in persons for t in sched if (p, t) not in cells_all)
    return out


def _got(r) -> dict:
    return {"n_persons": r.n_persons, "incomplete": r.incomplete_key_rows, "missing_time": r.missing_time_rows,
            "gap_range": r.gap_range, "irregular": r.persons_irregular_gaps, "row_metric": r.repeated_eligible,
            "absent": r.absent_cells, "dup_cells": len(r.duplicate_cells), "singletons": len(r.singletons),
            "ties": r.ties,
            **{f"{m}_{v}": d.get(v) for v in ("y", "z") for m, d in
               (("distinct", r.distinct_visits), ("eligible", r.eligible_distinct), ("missing", r.missing_visits),
                ("conflicts", r.conflicting_cells), ("conflict_persons", r.conflicting_persons))}}


def _rows_y(data: dict) -> list[tuple]:
    n = len(data["pid"])
    f = lambda c: [None if _missing(v) else v for v in data.get(c, [None] * n)]      # noqa: E731
    return list(zip(f("pid"), f("site"), [None if _missing(v) else float(v) for v in data.get("t", data.get("visit"))],
                    [None if _missing(v) else float(v) for v in data["y"]], f("z")))


# ==== AUD160-001 / -002 =================================================================================================
AUD001_DATA = {"pid": [1, 1, 2, 2, 3, 3, None, None], "visit": [0, 0, 0, 1, 0, None, 0, 1], "y": list(range(1, 9))}


def _aud001(check) -> None:
    from ..analysis.structure_checks import inspect

    ds = _ds(AUD001_DATA)
    before = _snap(ds)
    r = inspect(ds, ["pid"], "visit", ["y"], coding=_num())
    o = _oracle(_rows_y(AUD001_DATA), False)
    text = "\n".join(r.lines())
    want = {**AUDIT_001, "oracle": {k: v for k, v in o.items() if not k.endswith("_z")},
            "by_column": {"pid": 2}, "labels": [True] * 5, "unchanged": True}
    got = {"n_persons": r.n_persons, "eligible_distinct": r.eligible_distinct, "gap_range": r.gap_range,
           "oracle": {k: v for k, v in _got(r).items() if not k.endswith("_z")},
           "by_column": r.incomplete_key_by_column,
           "labels": ["incomplete person key" in text, "missing time value" in text, "conflicting" in text,
                      "Row count, not visits" in text, "repeated-measures eligible): y 1" in text],
           "unchanged": _same(ds, before)}
    check("X161.inspect.aud001_example", _NAME["X161.inspect.aud001_example"], want, got,
          evidence="v1.6.0 reported 4 persons, eligible 4, gap (0, 1) (audit reproduction.txt)")


def _aud002(check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.structure import LongToWideSpec, long_to_wide

    data = {"pid": [1, 1, 2, 2], "site": ["A", None, "B", "B"], "visit": [0, 1, 0, 1], "y": [1, 2, 3, 4]}
    ds = _ds(data)
    before = _snap(ds)
    r = inspect(ds, ["pid"], "visit", ["y"], group="site", nested=True, coding=_num())
    u = inspect(ds, ["pid"], "visit", ["y"], group="site", nested=False, coding=_num())
    reuse = _ds({"pid": [1, 1, 1, 1], "site": ["A", "A", "B", "B"], "visit": [0, 1, 0, 1], "y": [1, 2, 3, 4]})
    rr = inspect(reuse, ["pid"], "visit", ["y"], group="site", nested=True, coding=_num())
    wide = long_to_wide(reuse, LongToWideSpec(["pid"], "visit", ["y"], time_coding=_num(), group="site", nested=True))
    o = _oracle(_rows_y(data), True)
    want = {**AUDIT_002, "key_kind": "nested_declared", "by_column": {"site": 1, "pid": 0},
            "n_persons": o["n_persons"], "singletons": [("A", 1)],
            "undeclared": (["pid"], "globally_unique", {"y": 2}),
            "reuse": ("nested_reused", 2, {"y": 2}, True, 2), "unchanged": True}
    got = {"key": r.key, "incomplete_key_rows": r.incomplete_key_rows, "eligible_distinct": r.eligible_distinct,
           "key_kind": r.key_kind, "by_column": r.incomplete_key_by_column, "n_persons": r.n_persons,
           "singletons": [tuple(s) for s in r.singletons],
           "undeclared": (u.key, u.key_kind, u.eligible_distinct),
           "reuse": (rr.key_kind, rr.n_persons, rr.eligible_distinct,
                     wide.provenance[-1]["person_key"] == rr.key, len(wide.raw)),
           "unchanged": _same(ds, before)}
    check("X161.inspect.aud002_nested_declared", _NAME["X161.inspect.aud002_nested_declared"], want, got,
          evidence="v1.6.0 used key ['pid'] and reported eligible 2 (audit reproduction.txt)")


def _duplicates(check) -> None:
    from ..analysis.structure_checks import inspect

    cases = {"identical": {"pid": [1, 1, 1], "t": [0, 0, 1], "y": [5, 5, 6]},
             "one_missing": {"pid": [1, 1, 1], "t": [0, 0, 1], "y": [5, None, 6]},
             "conflict_only": {"pid": [1, 1, 2, 2], "t": [0, 0, 0, 1], "y": [1, 9, 2, 3]}}
    want, got = {}, {}
    for name, data in cases.items():
        r = inspect(_ds(data), ["pid"], "t", ["y"], coding=_num())
        o = _oracle(_rows_y(data), False)
        want[name] = (o["dup_cells"], o["ties"], o["conflicts_y"], o["conflict_persons_y"], o["eligible_y"],
                      o["distinct_y"], o["row_metric"])
        got[name] = (len(r.duplicate_cells), r.ties, r.conflicting_cells.get("y"), r.conflicting_persons.get("y"),
                     r.eligible_distinct.get("y"), r.distinct_visits.get("y"), r.repeated_eligible)
    # independent closed-form statement of the owner rule (OWN-161-04): identical (1 dup, no tie, no conflict, 1
    # eligible); one-missing (a tie, no conflict); conflict-only (1 conflict in 1 person; only pid 2 eligible)
    rule = {"identical": (1, 0, 0, 0, 1, 2, 1), "one_missing": (1, 1, 0, 0, 1, 2, 1),
            "conflict_only": (1, 1, 1, 1, 1, 3, 2)}
    check("X161.inspect.duplicates_conflict", _NAME["X161.inspect.duplicates_conflict"], (rule, rule), (want, got),
          evidence="(dup cells, ties, conflicts, conflicting persons, eligible, distinct visits, row metric)")


def _missing_outcomes(check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.derive import FilterSpec

    multi = {"pid": [1, 1, 1, 2, 2], "t": [0, 1, 2, 0, 1], "y": [1, None, 3, 4, 5], "z": [1, None, None, None, 2]}
    r = inspect(_ds(multi), ["pid"], "t", ["y", "z"], coding=_num())
    o = _oracle(_rows_y(multi), False)
    irr = {"pid": [1, 1, 1, 1, 2, 2], "t": [0, 1, 1, 3, 0, 2], "y": [1, 2, 2, 3, 4, 5]}
    ri = inspect(_ds(irr), ["pid"], "t", ["y"], coding=_num())
    oi = _oracle(_rows_y(irr), False)
    none = {"pid": [1, 2, 3, None], "t": [0, 0, None, 1], "y": [1, 2, 3, 4]}
    rn = inspect(_ds(none), ["pid"], "t", ["y"], coding=_num())
    on = _oracle(_rows_y(none), False)
    excl = {"pid": [1, 1, None, None], "t": [0, 1, 0, None], "y": [1, None, None, None]}   # missing_visits meaning
    rx = inspect(_ds(excl), ["pid"], "t", ["y"], coding=_num())
    ox = _oracle(_rows_y(excl), False)
    filt = _ds({"pid": [1, 1, 2, 2, 3], "t": [0, 1, 0, 1, 0], "y": [1, 2, 3, 4, 5], "keep": [1, 1, 1, 0, 1]})
    before = _snap(filt)
    filt.add_filter(FilterSpec("keep", "==", 1))
    rf = inspect(filt, ["pid"], "t", ["y"], coding=_num())
    want = {"multi": ({"y": o["missing_y"], "z": o["missing_z"]}, {"y": o["distinct_y"], "z": o["distinct_z"]},
                      {"y": o["eligible_y"], "z": o["eligible_z"]}, True),
            "irregular": (oi["gap_range"], oi["irregular"], oi["absent"]),
            "none": (on["n_persons"], {"y": 0}, None, True),
            "missing_meaning": ({"y": ox["missing_y"]}, ox["incomplete"], ox["missing_time"]),
            "filtered": (4, 1, {"y": 1}, True, True)}
    got = {"multi": (r.missing_visits, r.distinct_visits, r.eligible_distinct, "y 2, z 0" in "\n".join(r.lines())),
           "irregular": (ri.gap_range, ri.persons_irregular_gaps, ri.absent_cells),
           "none": (rn.n_persons, rn.eligible_distinct, rn.gap_range, "no person is eligible" in "\n".join(rn.lines())),
           "missing_meaning": (rx.missing_visits, rx.incomplete_key_rows, rx.missing_time_rows),
           "filtered": (rf.n_rows, rf.n_rows_filtered_out, rf.eligible_distinct,
                        "1 more excluded by the active filter" in "\n".join(rf.lines()), _same(filt, before))}
    check("X161.inspect.missing_and_outcomes", _NAME["X161.inspect.missing_and_outcomes"], want, got,
          evidence="missing visits are counted over complete-key rows with a valid time (v1.6.1 meaning)")


def _grid(check) -> None:
    import numpy as np

    from ..analysis.structure_checks import inspect

    mism, n, unchanged = [], 0, True
    for nested in (False, True):
        rng = random.Random(16101 + nested)
        for _case in range(150):
            k = rng.randint(1, 14)
            rows = [(rng.choice(["p1", "p2", "p3", "p4", None]), rng.choice(["A", "B", None]),
                     rng.choice([0.0, 1.0, 2.0, 4.0, None]), rng.choice([1.0, 2.0, 3.0, None]),
                     rng.choice([1.0, 7.0, None])) for _ in range(k)]
            ds = _ds({"pid": [r[0] for r in rows], "site": [r[1] for r in rows],
                      "t": [np.nan if r[2] is None else r[2] for r in rows],
                      "y": [np.nan if r[3] is None else r[3] for r in rows],
                      "z": [np.nan if r[4] is None else r[4] for r in rows]})
            before = _snap(ds)
            r = inspect(ds, ["pid"], "t", ["y", "z"], group="site", nested=nested, coding=_num())
            n += 1
            g, o = _got(r), _oracle(rows, nested)
            if g != o:
                mism.append((nested, rows, {x: (g[x], o[x]) for x in o if g.get(x) != o[x]}))
            unchanged = unchanged and _same(ds, before)
    check("X161.inspect.oracle_grid", _NAME["X161.inspect.oracle_grid"], (0, True, 300), (len(mism), unchanged, n),
          evidence=f"{n} datasets compared (seeds 16101 / 16102); first mismatch: {mism[0] if mism else 'none'}")


def _ambiguous(check) -> None:
    from ..analysis.structure_checks import inspect

    r = inspect(_ds({"pid": [1, 1, 1, 1], "site": ["A", "A", "B", "B"], "t": [0, 1, 0, 1], "y": [1, 2, 3, 4]}),
                ["pid"], "t", ["y"], group="site", coding=_num())
    text = "\n".join(r.lines())
    check("X161.inspect.ambiguous_key", _NAME["X161.inspect.ambiguous_key"],
          ("reused_undeclared", True, False, False, True),
          (r.key_kind, "not reported while the person key is ambiguous" in text, "repeated-measures eligible" in text,
           "conflicting observed" in text, "d03.keys.ambiguous_nesting" in text))


# ==== AUD160-003 ========================================================================================================
def _nonfinite(check) -> None:
    import pandas as pd

    from ..core.structure import TimeCoding

    want, got = [], []
    for kind in ("numeric", "occasion_index"):
        for bad in ([0.0, float("inf")], [float("-inf"), 0.0, 1.0], ["0", "inf", "1"]):
            col = pd.Series(bad, dtype=object, name="t")
            rid, msg = _refusal(lambda: TimeCoding(kind, units="days").encode(col))
            want.append((kind, str(bad), RID, True, True, True))
            got.append((kind, str(bad), rid, "non-finite" in msg, "t:" in msg, col.tolist() == bad))
    check("X161.time.nonfinite_refused", _NAME["X161.time.nonfinite_refused"], want, got,
          evidence="v1.6.0: [0, inf] numeric -> [0.0, inf]; occasion index -> [1.0, 2.0] (audit reproduce_extra.log)")


def _nonnumeric(check) -> None:
    import pandas as pd

    from ..core.structure import TimeCoding

    want, got = [], []
    for kind in ("numeric", "occasion_index"):
        for bad in (["0", "bad", "1"], [0.0, 1.0, "x"]):
            col = pd.Series(bad, dtype=object, name="t")
            rid, msg = _refusal(lambda: TimeCoding(kind, units="days").encode(col))
            want.append((kind, str(bad), RID, True, True))
            got.append((kind, str(bad), rid, "1 value(s)" in msg, col.tolist() == bad))
    check("X161.time.nonnumeric_refused", _NAME["X161.time.nonnumeric_refused"], want, got,
          evidence="v1.6.0: ['0', 'bad', '1'] occasion index -> [1.0, nan, 2.0] (audit reproduce_extra.log)")


def _downstream(check) -> None:
    from ..analysis.structure_checks import inspect
    from ..core.structure import LongToWideSpec, ReshapeSpec, TimeCoding, long_to_wide, wide_to_long

    ds = _ds({"pid": [1, 1, 2, 2], "t": [0.0, float("inf"), 0.0, 1.0], "y": [1, 2, 3, 4]})
    before = _snap(ds)
    calls = {"inspect_numeric": lambda: inspect(ds, ["pid"], "t", ["y"], coding=_num()),
             "inspect_occasion": lambda: inspect(ds, ["pid"], "t", ["y"], coding=TimeCoding("occasion_index")),
             "wide_numeric": lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"], time_coding=_num())),
             "wide_occasion": lambda: long_to_wide(ds, LongToWideSpec(["pid"], "t", ["y"],
                                                                      time_coding=TimeCoding("occasion_index")))}
    wide = _ds({"id": [1, 2], "y_1": [1.0, 2.0], "y_2": [3.0, 4.0]})
    wbefore = _snap(wide)
    for name, tv in (("long_declared_inf", [1.0, float("inf")]), ("long_declared_nan", [float("nan"), 2.0])):
        calls[name] = lambda tv=tv: wide_to_long(wide, ReshapeSpec("id", {"y": ["y_1", "y_2"]}, tv))
    got = {n: _refusal(c)[0] for n, c in calls.items()}
    ok = wide_to_long(wide, ReshapeSpec("id", {"y": ["y_1", "y_2"]}, [1, 2]))
    want = {n: RID for n in calls}
    check("X161.time.downstream_refused", _NAME["X161.time.downstream_refused"], (want, 4, True, True),
          (got, len(ok.raw), _same(ds, before), _same(wide, wbefore)))


def _valid(check) -> None:
    import numpy as np
    import pandas as pd

    from ..analysis.structure_checks import inspect
    from ..core.structure import TimeCoding

    def enc(kind, values):
        out = TimeCoding(kind, units="days").encode(pd.Series(values))
        return [None if (isinstance(v, float) and math.isnan(v)) else v for v in out.tolist()]

    def rank(values):       # independent occasion index: rank among the distinct observed times, missing stays missing
        xs = [None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v) for v in values]
        order = {t: i + 1.0 for i, t in enumerate(sorted({x for x in xs if x is not None}))}
        return [None if x is None else order[x] for x in xs]

    even = [0.0, 2.0, np.nan, 4.0, 2.0]
    got = {"numeric_even": enc("numeric", even), "occasion_even": enc("occasion_index", even),
           "numeric_text": enc("numeric", ["1", "2", None]), "occasion_text": enc("occasion_index", ["1", "2", None]),
           "numeric_single": enc("numeric", [5.0, 5.0, np.nan]), "occasion_single": enc("occasion_index", [5.0, 5.0, np.nan]),
           "numeric_irregular": enc("numeric", [0.0, 1.0, 3.0]),
           "occasion_irregular": _refusal(lambda: TimeCoding("occasion_index", units="days").encode(
               pd.Series([0.0, 1.0, 3.0])))[0]}
    want = {"numeric_even": [0.0, 2.0, None, 4.0, 2.0], "occasion_even": rank(even),
            "numeric_text": [1.0, 2.0, None], "occasion_text": rank(["1", "2", None]),
            "numeric_single": [5.0, 5.0, None], "occasion_single": rank([5.0, 5.0, None]),
            "numeric_irregular": [0.0, 1.0, 3.0], "occasion_irregular": "d03.time.equidistant_substitution"}
    # R1-F2: an incomplete-key row's time does not shift the ranks of the included rows, but is still validated
    r = inspect(_ds({"pid": [1, 1, None], "t": [0.0, 2.0, 1.0], "y": [1, 2, 3]}), ["pid"], "t", ["y"],
                coding=TimeCoding("occasion_index"))
    bad = _refusal(lambda: inspect(_ds({"pid": [1, 1, None], "t": [0.0, 2.0, float("inf")], "y": [1, 2, 3]}),
                                   ["pid"], "t", ["y"], coding=TimeCoding("occasion_index")))
    want["r1_f2"] = ((1.0, 1.0), 1, RID, True)
    got["r1_f2"] = (r.gap_range, r.incomplete_key_rows, bad[0], "non-finite" in bad[1])
    check("X161.time.valid_controls", _NAME["X161.time.valid_controls"], want, got)


# ==== R1-F1: text visits ================================================================================================
def _text_visits(ctx, check) -> None:
    import pandas as pd

    from ..analysis.structure_checks import inspect
    from ..core.importers import import_file
    from ..core.structure import LongToWideSpec, TimeCoding, long_to_wide

    d = ctx.dir("visits")
    p, p2 = d / "visits.csv", d / "visits2.csv"
    p.write_bytes(b"pid,visit,y\n1,a,1\n1,b,2\n2,a,3\n2,,4\n")
    p2.write_bytes(b"pid,visit,y\n1,a,1\n1,b,2\n2,a,3\n")
    ds = import_file(p)
    tc = TimeCoding("ordered_visit", levels=["a", "b"], continuous=False)
    enc = tc.encode(ds.analysis_column("visit")).tolist()
    r = inspect(ds, ["pid"], "visit", ["y"], coding=tc)
    refused = _refusal(lambda: long_to_wide(ds, LongToWideSpec(["pid"], "visit", ["y"], time_coding=tc)))[0]
    wide = long_to_wide(import_file(p2), LongToWideSpec(["pid"], "visit", ["y"], time_coding=tc))
    na = TimeCoding("ordered_visit", levels=["a", "b"]).encode(pd.Series(["a", pd.NA, "b"], dtype="string")).tolist()
    norm = lambda xs: [None if isinstance(v, float) and math.isnan(v) else v for v in xs]    # noqa: E731
    check("X161.visit.text_ordered", _NAME["X161.visit.text_ordered"],
          ([1.0, 2.0, 1.0, None], 1, {"y": 1}, RID, 2, [1.0, None, 2.0]),
          (norm(enc), r.missing_time_rows, r.eligible_distinct, refused, len(wide.raw), norm(na)),
          evidence=f"visit column dtype {ds.analysis_column('visit').dtype}; v1.6.0: TypeError unhashable type: 'list'")


# ==== GUI ===============================================================================================================
def _gui(ctx) -> None:
    from .cases_b2 import _with_window

    _with_window(ctx, "x161", [("X161.gui.inspector", _NAME["X161.gui.inspector"])], _gui_body)


def _gui_body(win, check) -> None:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication

    from ..core.project import Project
    from ..gui.longitudinal_dialogs import LongitudinalInspectorDialog

    def drive(data: dict) -> str:
        win.st.set_project(Project(_ds(data)))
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
            dlg.time.setCurrentIndex(dlg.time.findData("visit"))
            dlg.kind.setCurrentIndex(dlg.kind.findData("numeric"))
            dlg.units.setText("days")
            for i in range(dlg.values.count()):
                if dlg.values.item(i).data(Qt.UserRole) == "y":
                    dlg.values.item(i).setCheckState(Qt.Checked)
            dlg.inspect_btn.click()
            seen["text"] = dlg.report.toPlainText()
            dlg.reject()
        QTimer.singleShot(150, step)
        page._inspector()           # the page's "Inspect / long -> wide..." slot (modal exec, driven by step)
        win.pump(0.2)
        return seen.get("text", "dialog not shown")

    text = drive(AUD001_DATA)
    inf = drive({"pid": [1, 1], "visit": [0.0, float("inf")], "y": [1, 2]})
    want = (True, True, True, True, True)
    got = ("3 persons" in text, "incomplete person key" in text, "repeated-measures eligible): y 1" in text,
           inf.startswith("Refused:"), "non-finite" in inf)
    check("X161.gui.inspector", _NAME["X161.gui.inspector"], want, got,
          evidence=f"report: {text[:300]!r}; refusal: {inf[:200]!r}")


CASES = [("X161", case_x161)]
