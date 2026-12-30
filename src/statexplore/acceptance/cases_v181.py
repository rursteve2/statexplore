"""Acceptance case of SX-ACC-1.8.1-1 (v1.8.1 corrective release): X181, the corrections of the independent review of v1.8.0, executed inside
the application that runs the kit. STUB: the ids and the order of the checks are fixed by the contract (contract.INVENTORY and
tools/fq181/f181_rules.X181_IDS); every step is still to be written and is recorded as FAIL until then (remove `_todo` with the last one).

  X181.arms.refused           a study arm used in more than one row is refused by id, whichever side it is on (A180-01)
  X181.arms.allowed           independent arms are accepted and give the reference result
  X181.decimals.csv           the decimals written in a CSV file decide the rounding of published limits (A180-02)
  X181.decimals.excel         the same for the cells of an Excel workbook
  X181.stored.flagged         a result stored by v1.8.0 that the corrected rules refuse is flagged when it is opened
  X181.limits.grid            published limits on a grid of roundings
  X181.export.private         an export holds nothing private
  X181.save.interrupted       an interrupted save leaves the older project file as it was
"""
from __future__ import annotations

from .cases_a7 import _guarded


def _todo(ctx, check) -> None:
    raise NotImplementedError("this check of X181 is not written yet")


STEPS = [
    ("X181.arms.refused", "a study arm used in more than one row is refused, whichever side it is on", _todo),
    ("X181.arms.allowed", "independent study arms are accepted", _todo),
    ("X181.decimals.csv", "decimals written in a CSV file are kept for the published limits", _todo),
    ("X181.decimals.excel", "decimals shown by an Excel cell are kept for the published limits", _todo),
    ("X181.stored.flagged", "a stored result that the corrected rules refuse is flagged", _todo),
    ("X181.limits.grid", "published limits on a grid of roundings", _todo),
    ("X181.export.private", "an export holds nothing private", _todo),
    ("X181.save.interrupted", "an interrupted save leaves the older file as it was", _todo),
]
CHECK_IDS = {"X181": [c for c, _n, _f in STEPS]}


def case_x181(ctx) -> None:
    for cid, name, fn in STEPS:
        _guarded(ctx, [(cid, name)], lambda check, fn=fn: fn(ctx, check))


CASES = [("X181", case_x181)]
