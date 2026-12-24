"""v1.6.3 KIT: case X163 of SX-ACC-1.6.3-1 runs FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and the
case function the frozen application runs; offscreen Qt here - the kit run of record is the frozen candidate on the real
display). Every declared check must be recorded exactly once and PASS on this tree; red controls put a v1.6.2 defect back
and show that exactly the checks that cover it fail. The whole case on the released v1.6.2 source (dc386fb):
evidence E:\\sx_v163_work\\ev\\kit\\x163_red_dc386fb.txt (docs/v1.6.3/WS_KIT_NOTES.md).
"""
from __future__ import annotations

import dataclasses
import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

RED_CLOCK = {"X163.date.relative_text_refused", "X163.date.origin_fixed"}


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X163"
    return ctx


def _failed(tmp_path) -> set:
    from statexplore.acceptance import cases_v163 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    K.case_x163(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X163"])      # every check, once
    return {r["check_id"] for r in ctx.rows if r["status"] != "PASS"}


def test_KIT163_X163_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import cases_v163 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    dict(K.CASES)["X163"](ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X163"])      # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["X163"]}, \
        [(r["check_id"], r["expected"], r["actual"]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["X163"], ctx.rows, ctx.measures, ["X163"], ["X163"]) == [] and ctx.measures == []


def test_KIT163_red_relative_and_partial_text_parsed(tmp_path, monkeypatch):
    """AUD162-001 put back: any text is handed to pandas (which resolves "now" / "today" against the wall clock and
    completes partial dates), for time values and origins alike."""
    from statexplore.core import structure

    # v1.7.0 successor edit (v1.6.4 AUD163-001 reads the named group "offset" of the match): the put-back pattern still
    # accepts any text and carries an empty "offset" group, so the mutation is the same AUD162-001 fault, not a crash
    monkeypatch.setattr(structure, "_FIXED_DATETIME", re.compile(r".*(?P<offset>)", re.S))
    failed = _failed(tmp_path)
    assert failed == RED_CLOCK, failed


def test_KIT163_red_wide_to_long_date_coding_recorded_only(tmp_path, monkeypatch):
    """AUD162-002 put back: the declared Date / time coding is recorded on the result but the schedule is neither
    validated under it nor read back (numbers become the stored times)."""
    from statexplore.core import structure

    real = structure.wide_to_long

    def v162_like(ds, spec):
        out = real(ds, dataclasses.replace(spec, time_coding=None))
        out.provenance[-1]["time_coding"] = spec.time_coding
        return out
    monkeypatch.setattr(structure, "wide_to_long", v162_like)
    failed = _failed(tmp_path)
    assert failed == {"X163.reshape.numeric_schedule_refused"}, failed


def test_KIT163_red_ar1_note_from_storage_ticks(tmp_path, monkeypatch):
    """INT-162-10 put back: the AR(1) preflight does not recognise a date column and reads its storage ticks."""
    from statexplore.core import structure

    monkeypatch.setattr(structure, "_temporal_type", lambda col: None)
    failed = _failed(tmp_path)
    assert failed == {"X163.preflight.ar1_date_note"}, failed


def test_KIT163_case_ids_are_the_runner_ids():
    """The runner workstream hard-codes the seven X163 ids; the case module and the contract carry exactly them."""
    from statexplore.acceptance import cases_v163, contract

    ids = ["X163.date.relative_text_refused", "X163.date.origin_fixed", "X163.date.fixed_duplicate_control",
           "X163.date.excel_blank_control", "X163.reshape.numeric_schedule_refused", "X163.reshape.iso_replay",
           "X163.preflight.ar1_date_note"]
    assert cases_v163.CHECK_IDS["X163"] == contract.INVENTORY["X163"] == ids
