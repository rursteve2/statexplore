"""v1.5.0 KIT: the new cases of SX-ACC-1.5.0-1 run FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and
the case functions the frozen application runs). Every declared check of the case must be recorded exactly once and
PASS on this tree; red controls show that a changed pin or a defect put back fails exactly its own check.

N1 offscreen (BLOCKED, never a PASS) is tested in tests/test_v150_kit.py; its real-display run is the qualification
operator's (Run_Acceptance.cmd <exe> -RealDisplay / -NativeDialogs).
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")


def _run(tmp_path, case: str):
    from statexplore.acceptance import Ctx, contract
    from statexplore.acceptance import cases_v150 as K

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = case
    dict(K.CASES)[case](ctx)
    return ctx, contract


def _all_pass(ctx, contract, case: str) -> None:
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY[case])       # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY[case]}, \
        [(r["check_id"], r["status"], r["expected"], r["actual"], r["evidence"]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify([case], ctx.rows, ctx.measures, [case], [case]) == []


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_KIT150_C15_carry_case_passes_on_this_tree(tmp_path):
    ctx, contract = _run(tmp_path, "C15")
    _all_pass(ctx, contract, "C15")


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_KIT150_P15_precision_case_passes_on_this_tree(tmp_path):
    ctx, contract = _run(tmp_path, "P15")
    _all_pass(ctx, contract, "P15")


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_KIT150_R15_rcode_case_passes_on_this_tree(tmp_path):
    ctx, contract = _run(tmp_path, "R15")
    _all_pass(ctx, contract, "R15")


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_KIT150_T15_teaching_case_passes_on_this_tree(tmp_path):
    ctx, contract = _run(tmp_path, "T15")
    _all_pass(ctx, contract, "T15")


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_KIT150_M15_mi_pool_case_passes_on_this_tree(tmp_path):
    ctx, contract = _run(tmp_path, "M15")
    _all_pass(ctx, contract, "M15")


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_KIT150_G15_mi_workspace_case_passes_on_this_tree(tmp_path):
    ctx, contract = _run(tmp_path, "G15")
    _all_pass(ctx, contract, "G15")


# ---- red controls: a changed pin / a defect put back fails exactly its own check ---------------------------------------------
def test_KIT150_red_teaching_pins_fail_their_checks(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx, contract
    from statexplore.acceptance import cases_v150 as K

    monkeypatch.setattr(contract, "TEACHING_LIBRARY_MANIFEST", "0" * 64)
    monkeypatch.setattr(contract, "SIM_REPLAY_SHA256", "0" * 64)
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "T15"
    K._guarded(ctx, K.T15_PURE, lambda check: K._t15_pure(ctx, check))
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {"T15.library_loads": "FAIL",
                                                             "T15.coverage_complete": "PASS",
                                                             "T15.sim_seed_replay": "FAIL"}


def test_KIT150_red_uncovered_route_fails_coverage(tmp_path, monkeypatch):
    from statexplore import teaching_library as TL
    from statexplore.acceptance import Ctx
    from statexplore.acceptance import cases_v150 as K

    real = TL.uncovered_routes
    monkeypatch.setattr(TL, "uncovered_routes", lambda lib=None: real(lib, ("t_welch", "route.that.has.no.lesson")))
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "T15"
    K._guarded(ctx, K.T15_PURE, lambda check: K._t15_pure(ctx, check))
    assert {r["check_id"]: r["status"] for r in ctx.rows}["T15.coverage_complete"] == "FAIL"


def test_KIT150_red_pooling_defect_fails_pf06_only(tmp_path, monkeypatch):
    """A pooling defect put back (the pre-3.20.0 lambda floor of 1e-4 in the Barnard-Rubin df) fails M15.pool.pf06_rubin
    against the pinned reference; the other pure M15 checks still pass."""
    from statexplore.acceptance import Ctx
    from statexplore.acceptance import cases_v150 as K
    from statexplore.mi import pooling as P

    real = P.pool_scalar

    def floored(Q, U, dfcom, **kw):
        r = real(Q, U, dfcom, **kw)
        if r.status == "ok" and r.lambda_ is not None and r.lambda_ < 1e-4 and r.df is not None:
            r.df = (r.m - 1) / max(r.lambda_, 1e-4) ** 2          # the floored df (V15-PF06 case S08)
        return r
    monkeypatch.setattr(P, "pool_scalar", floored)
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "M15"
    K._guarded(ctx, [x for x in K.M15_PURE if x[0] != "M15.fixtures"], lambda check: K._m15_pure(ctx, check))
    st = {r["check_id"]: r["status"] for r in ctx.rows}
    assert st.pop("M15.pool.pf06_rubin") == "FAIL"
    assert set(st.values()) == {"PASS"}, st


def test_KIT150_red_precision_p_zero_fails_pinned_examples(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx
    from statexplore.acceptance import cases_v150 as K
    from statexplore.core import numfmt as nf

    real = nf.fmt_p
    monkeypatch.setattr(nf, "fmt_p", lambda p, **kw: "0" if p == 0.0 else real(p, **kw))
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "P15"
    K._guarded(ctx, K.P15_PURE, lambda check: K._p15_pinned(ctx, check))
    assert [r["status"] for r in ctx.rows] == ["FAIL"]
