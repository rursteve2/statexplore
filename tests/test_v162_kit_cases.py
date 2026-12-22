"""v1.6.2 KIT: case X162 of SX-ACC-1.6.2-1 runs FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and the
case function the frozen application runs; offscreen Qt here - the kit run of record is the frozen candidate on the real
display). Every declared check must be recorded exactly once and PASS on this tree; red controls put a v1.6.1 defect back
and show that exactly the checks that cover it fail. The whole case on the released v1.6.1 source:
evidence E:\\sx_v162_work\\ev\\redgreen\\x162_red_v161src.txt (docs/v1.6.2/WS_KIT_NOTES.md).
"""
from __future__ import annotations

import dataclasses
import os

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X162"
    return ctx


def _failed(tmp_path) -> set:
    from statexplore.acceptance import cases_v162 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    K.case_x162(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X162"])      # every check, once
    return {r["check_id"] for r in ctx.rows if r["status"] != "PASS"}


def test_KIT162_X162_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import cases_v162 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    dict(K.CASES)["X162"](ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X162"])      # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["X162"]}, \
        [(r["check_id"], r["expected"], r["actual"]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["X162"], ctx.rows, ctx.measures, ["X162"], ["X162"]) == [] and ctx.measures == []


def test_KIT162_red_temporal_refusal_removed(tmp_path, monkeypatch):
    """AUD161-001 put back: dates / durations are no longer refused before the numeric conversion."""
    from statexplore.core import structure

    monkeypatch.setattr(structure, "_refuse_temporal", lambda col, coding: None)
    failed = _failed(tmp_path)
    assert failed == RED_TEMPORAL, failed


def test_KIT162_red_wide_to_long_coding_not_validated(tmp_path, monkeypatch):
    """The v1.6.1 wide -> long: the declared coding is not validated (the values are reshaped as uncoded labels)."""
    from statexplore.core import structure

    real = structure.wide_to_long
    monkeypatch.setattr(structure, "wide_to_long",
                        lambda ds, spec: real(ds, dataclasses.replace(spec, time_coding=None)))
    failed = _failed(tmp_path)
    assert failed == {"X162.reshape.declared_coding"}, failed


def test_KIT162_red_inspector_spacing_exact_equality(tmp_path, monkeypatch):
    """G5-04 put back: gaps compared for exact equality (0.1 vs 0.09999999999999998 counts as irregular)."""
    from statexplore.core import structure

    monkeypatch.setattr(structure, "equally_spaced", lambda gaps: len(set(np.asarray(gaps, dtype=float).tolist())) <= 1)
    failed = _failed(tmp_path)
    assert failed == {"X162.inspect.decimal_spacing"}, failed


RED_TEMPORAL = {"X162.date.excel_blank_refused", "X162.date.type_safety", "X162.gui.inspector_dates"}
