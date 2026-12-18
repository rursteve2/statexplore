"""v1.6.1 KIT: case X161 of SX-ACC-1.6.1-1 runs FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and the
case function the frozen application runs; offscreen Qt here - the kit run of record is the frozen candidate on the real
display). Every declared check must be recorded exactly once and PASS on this tree; red controls put a v1.6.0 defect back
and show that exactly the checks that cover it fail. The whole case is red (12 / 12 FAIL) on the released v1.6.0 source:
evidence E:\\sx_v161_work\\freeze\\redgreen\\x161_red_v160src.txt (docs/v1.6.1/WS_FREEZE_NOTES.md).
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X161"
    return ctx


def _status(ctx) -> dict:
    return {r["check_id"]: r["status"] for r in ctx.rows}


def test_KIT161_X161_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import cases_v161 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    dict(K.CASES)["X161"](ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X161"])      # every check, once
    assert _status(ctx) == {k: "PASS" for k in contract.INVENTORY["X161"]}, \
        [(r["check_id"], r["expected"], r["actual"]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["X161"], ctx.rows, ctx.measures, ["X161"], ["X161"]) == [] and ctx.measures == []


def test_KIT161_red_finite_time_check_removed(tmp_path, monkeypatch):
    """AUD160-003 put back: time values coerced to numbers without refusing non-numeric / non-finite values."""
    import pandas as pd

    from statexplore.acceptance import cases_v161 as K
    from statexplore.core import structure

    monkeypatch.setattr(structure, "_finite_times", lambda col, msg: pd.to_numeric(col, errors="coerce").astype(float))
    ctx = _ctx(tmp_path)
    K.case_x161(ctx)
    failed = {k for k, v in _status(ctx).items() if v != "PASS"}
    assert failed == {"X161.time.nonfinite_refused", "X161.time.nonnumeric_refused", "X161.time.downstream_refused",
                      "X161.time.valid_controls", "X161.gui.inspector"}, failed


def test_KIT161_red_row_metric_label_dropped(tmp_path, monkeypatch):
    """AUD160-001 labelling put back: the row-count metric is shown without the 'Row count, not visits' label."""
    from statexplore.acceptance import cases_v161 as K
    from statexplore.analysis import structure_checks as S

    real = S.InspectionReport.lines
    monkeypatch.setattr(S.InspectionReport, "lines",
                        lambda self: [x.replace("Row count, not visits: ", "") for x in real(self)])
    ctx = _ctx(tmp_path)
    K.case_x161(ctx)
    failed = {k for k, v in _status(ctx).items() if v != "PASS"}
    assert failed == {"X161.inspect.aud001_example"}, failed


@pytest.mark.parametrize("field", ["eligible_distinct", "n_persons"])
def test_KIT161_red_row_based_counts_fail_the_audit_and_oracle_checks(tmp_path, monkeypatch, field):
    """AUD160-001 put back in one field: persons / eligibility counted from rows instead of identifiable distinct visits."""
    from statexplore.acceptance import cases_v161 as K
    from statexplore.analysis import structure_checks as S

    real = S.inspect

    def wrong(ds, person, time, values, **kw):
        r = real(ds, person, time, values, **kw)
        f = ds.analysis_frame(list(dict.fromkeys(list(person) + [time] + list(values))), filtered=True)
        if field == "n_persons":
            r.n_persons = int(f[list(person)].drop_duplicates().shape[0])            # a missing key counted as a person
        else:
            r.eligible_distinct = {v: int((f.dropna(subset=[v]).groupby(list(person), dropna=False).size() >= 2).sum())
                                   for v in values}                              # row-based eligibility
        return r
    monkeypatch.setattr(S, "inspect", wrong)
    ctx = _ctx(tmp_path)
    K.case_x161(ctx)
    failed = {k for k, v in _status(ctx).items() if v != "PASS"}
    assert {"X161.inspect.aud001_example", "X161.inspect.oracle_grid"} <= failed, failed
    assert "X161.time.nonfinite_refused" not in failed
