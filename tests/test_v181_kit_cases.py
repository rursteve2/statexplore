"""v1.8.1 KIT: case X181 of SX-ACC-1.8.1-1 (the corrections of the independent review of v1.8.0) runs from source in-process, as `--acceptance`
does. Every declared check must be recorded once and pass. While the case is the stub of the kit port, the test skips: this skip is not
declared, so a freeze with an unwritten case is refused."""
from __future__ import annotations

import os

import pytest
from tests.v180_rlib import need_meta_r

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.mark.r
def test_KIT181_X181_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_v181 as K

    if hasattr(K, "_todo"):
        pytest.skip("case X181 is still the stub of the kit port (cases_v181._todo)")
    need_meta_r()
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X181"
    K.case_x181(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(K.CHECK_IDS["X181"]) and ctx.measures == []
    assert not {r["check_id"]: (r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"}
