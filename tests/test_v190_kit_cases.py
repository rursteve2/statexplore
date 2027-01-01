"""v1.9.0 KIT: case X190 of SX-ACC-1.9.0-1 runs from source in-process, as `--acceptance` does. Every declared check is recorded once and passes."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.mark.r
def test_KIT190_X190_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_v190 as K

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X190"
    K.case_x190(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(K.CHECK_IDS["X190"]) and ctx.measures == []
    assert not {r["check_id"]: (r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"}
