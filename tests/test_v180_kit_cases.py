"""v1.8.0 KIT: case X180 of SX-ACC-1.8.0-1 (meta-analysis) runs from source in-process, as `--acceptance` does. Every declared check
must be recorded once and pass; red controls put a defect into the engine or the data check and show which checks fail."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from tests.v180_rlib import need_meta_r

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]


def _run(tmp_path, only=None) -> dict:
    from statexplore.acceptance import Ctx, cases_v180 as K

    need_meta_r()
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X180"
    with pytest.MonkeyPatch.context() as mp:
        if only:
            mp.setattr(K, "STEPS", [s for s in K.STEPS if s[0] in only])
        K.case_x180(ctx)
        assert [r["check_id"] for r in ctx.rows] == [s[0] for s in K.STEPS] and ctx.measures == []
    return {r["check_id"]: r for r in ctx.rows}


def test_KIT180_embedded_data_equal_the_fixtures():
    p = subprocess.run([sys.executable, "-B", str(ROOT / "tools/make_v180_kit_data.py"), "--check"], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stdout + p.stderr
    from statexplore.acceptance import x180_data as D

    assert D.load("restraints.csv") == (ROOT / "tests/fixtures/v180/inputs/restraints.csv").read_bytes()
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(D.SHA256, "Z01.csv", "0" * 64)
        with pytest.raises(ValueError, match="pinned"):
            D.load("Z01.csv")


@pytest.mark.r
def test_KIT180_X180_case_passes_on_this_tree(tmp_path):
    rows = _run(tmp_path)
    assert not {k: (r["expected"], r["actual"], r["evidence"][:300]) for k, r in rows.items() if r["status"] != "PASS"}


@pytest.mark.r
def test_KIT180_red_a_wrong_method_is_found(tmp_path, monkeypatch):
    """The engine silently uses DerSimonian-Laird where REML was asked for."""
    from statexplore.analysis.meta import engine as E

    call = "m <- do.call(metafor::rma.uni, a)"
    assert E.R_FUNCTIONS.count(call) == 1
    monkeypatch.setattr(E, "R_FUNCTIONS", E.R_FUNCTIONS.replace(call, 'if (a$method == "REML") a$method <- "DL"; ' + call))
    rows = _run(tmp_path, {"X180.pool.random", "X180.effects.direct"})
    assert {k: r["status"] for k, r in rows.items()} == {"X180.pool.random": "FAIL", "X180.effects.direct": "PASS"}


def test_KIT180_red_a_missed_refusal_is_found(tmp_path, monkeypatch):
    """A blocked study that is no longer blocked starts R: the check names the case."""
    from statexplore.analysis.meta import check as CK

    real = CK.run

    def run(ds, syn, *a, **k):
        c = real(ds, syn, *a, **k)
        c.issues[:] = [i for i in c.issues if i.rid != "meta.dep.control"]
        return c
    monkeypatch.setattr(CK, "run", run)
    r = _run(tmp_path, {"X180.edge.refused"})["X180.edge.refused"]
    assert r["status"] == "FAIL" and "Z11" in r["actual"] and "Z12" not in r["actual"]


@pytest.mark.r
def test_KIT180_P180_page_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_v180_gui as K

    need_meta_r()
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "P180"
    K.case_p180(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(K.CHECK_IDS["P180"]) and ctx.measures == []
    assert not {r["check_id"]: (r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"}


@pytest.mark.r
def test_KIT180_P180_red_an_old_result_shown_as_current_is_found(tmp_path, monkeypatch):
    """The page calls every result current: exactly the checks of the out-of-date state fail (the export has a guard of its own)."""
    from statexplore.acceptance import Ctx, cases_b2, cases_v180_gui as K
    from statexplore.analysis.meta.state import Status
    from statexplore.gui.meta.controller import MetaController

    need_meta_r()
    monkeypatch.setattr(MetaController, "status", lambda self, r: Status("current"))
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "P180"
    cases_b2._with_window(ctx, "red", K.PAGE_CHECKS, lambda g, check: K._page(ctx, g, check))
    assert {r["check_id"] for r in ctx.rows if r["status"] != "PASS"} == {"P180.state.out_of_date"}
