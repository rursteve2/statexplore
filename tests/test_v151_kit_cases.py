"""v1.5.1 KIT: case X151 of SX-ACC-1.5.1-1 runs FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and the
case function the frozen application runs). Every declared check must be recorded exactly once and PASS on this tree;
red controls put a v1.5.0 defect back and show that exactly its own check fails (the whole case is red on the released
241076d source: evidence in docs/v1.5.1/KIT_X151_ORACLE.md).
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X151"
    return ctx


def _statuses(ctx) -> dict[str, str]:
    return {r["check_id"]: r["status"] for r in ctx.rows}


def test_KIT151_X151_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import contract
    from statexplore.acceptance import cases_v151 as K

    ctx = _ctx(tmp_path)
    dict(K.CASES)["X151"](ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X151"])        # every check, once
    assert _statuses(ctx) == {k: "PASS" for k in contract.INVENTORY["X151"]}, \
        [(r["check_id"], r["expected"], r["actual"], r["evidence"]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["X151"], ctx.rows, ctx.measures, ["X151"], ["X151"]) == [] and ctx.measures == []


def _only_failed(ctx, cid: str) -> None:
    st = _statuses(ctx)
    assert st.pop(cid) == "FAIL"
    assert set(st.values()) == {"PASS"}, st


def test_KIT151_red_two_sided_p_for_one_sided_request_fails_one_sided_only(tmp_path, monkeypatch):
    """SX150-AUD-007 put back: the pooling ignores the selected alternative (always two-sided)."""
    from statexplore.acceptance import cases_v151 as K
    from statexplore.mi import pooling as P

    real = P.pool_scalar
    monkeypatch.setattr(P, "pool_scalar", lambda *a, **k: real(*a, **{**k, "alternative": "two.sided"}))
    ctx = _ctx(tmp_path)
    K.case_x151(ctx)
    _only_failed(ctx, "X151.route.one_sided")


def test_KIT151_red_damaged_set_advertised_fails_damaged_status_only(tmp_path, monkeypatch):
    """SX150-AUD-022 put back: replay status taken from the stored status column without verifying the archive."""
    from statexplore.acceptance import cases_v151 as K
    from statexplore.mi import store

    monkeypatch.setattr(store.ProjectSets, "replay_status",
                        lambda self, sid: {"available": True, "verified": True, "status": self.entries[sid].status})
    ctx = _ctx(tmp_path)
    K.case_x151(ctx)
    _only_failed(ctx, "X151.store.damaged_status")


def test_KIT151_red_equals_inequality_fails_p_phrase_only(tmp_path, monkeypatch):
    """SX150-AUD-018 put back: the p phrase prefixes '= ' to a bound text."""
    from statexplore.acceptance import cases_v151 as K
    from statexplore.core import numfmt

    real = numfmt.p_phrase
    monkeypatch.setattr(numfmt, "p_phrase", lambda p, **k: real(p, **k).replace("p < ", "p = < "))
    ctx = _ctx(tmp_path)
    K.case_x151(ctx)
    _only_failed(ctx, "X151.p_phrase")


def test_KIT151_red_first_arm_only_recruitment_fails_design_only(tmp_path, monkeypatch):
    """SX150-AUD-015 / SX151-TEACH-A01 put back: whole-number counts rounded with a binary-float ceiling."""
    import math

    from statexplore.acceptance import cases_v151 as K
    from statexplore.design import power

    real = power.report

    def report(spec, n=None):
        rep = real(spec, n)
        pn = rep.get("power_at_n")
        if pn and spec.attrition:
            pn["counts"]["recruited"] = sum(math.ceil(a / (1 - spec.attrition)) + 1 for a in [n])
        return rep
    monkeypatch.setattr(power, "report", report)
    ctx = _ctx(tmp_path)
    K.case_x151(ctx)
    _only_failed(ctx, "X151.design.edu_recruitment")
