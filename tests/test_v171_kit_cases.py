"""v1.7.1 KIT: case X171 of SX-ACC-1.7.1-1 runs FROM SOURCE in-process (the `--acceptance` seam; offscreen Qt, no window). Every
declared check must be recorded exactly once and PASS on this tree. Red controls put the two v1.7.0 defects back and show that
exactly the checks that cover them fail. (Before the corrections were merged the first test was red on the v1.7.0 code itself:
docs/v1.7.1/WS_REC_NOTES.md.)"""
from __future__ import annotations

import os
import re

import pytest
from tests.v170_rlib import need_sem_r

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytestmark = pytest.mark.r

ABSENT = {"X171.coverage.item_absent_in_group", "X171.recovery.fit_after_refusal"}


def _run(tmp_path, windows=True) -> tuple:
    """The case; `windows=False` leaves the window part (Stop, diagram) out (red controls of the data part)."""
    from statexplore.acceptance import Ctx, contract
    from statexplore.acceptance import cases_v171 as K

    need_sem_r()
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X171"
    want = [c for c in contract.INVENTORY["X171"] if windows or not c.startswith(("X171.stop.", "X171.diagram."))]
    with pytest.MonkeyPatch.context() as mp:
        if not windows:
            mp.setattr(K, "windows", lambda *_a: None)
        K.case_x171(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(want)                              # every check, once
    return ctx, {r["check_id"]: r["status"] for r in ctx.rows}


def _failed(tmp_path, windows=False) -> set:
    return {k for k, v in _run(tmp_path, windows)[1].items() if v != "PASS"}


def test_KIT171_X171_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import contract

    ctx, st = _run(tmp_path)
    assert st == {k: "PASS" for k in contract.INVENTORY["X171"]}, \
        [(r["check_id"], r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["X171"], ctx.rows, ctx.measures, ["X171"], ["X171"]) == [] and ctx.measures == []


def _drop_issues(monkeypatch, gone) -> None:
    from statexplore.analysis.sem import preflight as PF

    real = PF.run

    def run(b, ds):
        p = real(b, ds)
        p.issues[:] = [i for i in p.issues if not gone(i, p)]
        return p
    monkeypatch.setattr(PF, "run", run)


def _absent_item(i, p) -> bool:
    """the problem names a1 AND one group and is neither of the two that v1.7.0 already reported"""
    text = f"{i.detail} {i.facts}"
    return bool(re.search(r"\ba1\b", text) and re.search(r"\b(North|South)\b", text)) and \
        i.rid not in ("sem.data.zero_variance", "sem.data.not_positive_definite")


def test_KIT171_red_absent_item_not_reported(tmp_path, monkeypatch):
    """AUD170-001 put back: the problem of the absent item is dropped from the preflight."""
    _drop_issues(monkeypatch, _absent_item)
    assert _failed(tmp_path) == ABSENT


def test_KIT171_red_genuine_singularity_silenced(tmp_path, monkeypatch):
    """An over-correction of AUD170-002: every singularity problem dropped."""
    _drop_issues(monkeypatch, lambda i, p: i.rid == "sem.data.not_positive_definite")
    assert _failed(tmp_path) == {"X171.magnitude.genuine_singularity"}


def test_KIT171_red_units_called_singular(tmp_path, monkeypatch):
    """AUD170-002 put back: a tiny finite scale is called not positive definite."""
    from statexplore.analysis.sem import preflight as PF

    real = PF.run

    def run(b, ds):
        p = real(b, ds)
        if float(ds.raw["a1"].abs().max()) < 1e-100:
            p.issues.append(PF.Issue("sem.data.not_positive_definite", "warn", "smallest eigenvalue 0", {}))
        return p
    monkeypatch.setattr(PF, "run", run)
    assert _failed(tmp_path) == {"X171.magnitude.large_small"}


def test_KIT171_red_message_that_lists_every_group(tmp_path, monkeypatch):
    """Review F4: a general text with all items and both groups does not name the absent item's group."""
    from statexplore.analysis.sem import preflight as PF

    real = PF.run

    def run(b, ds):
        p = real(b, ds)
        for i in p.issues:
            if _absent_item(i, p):
                i.detail += " (items a1, a2, a3; groups North, South)"
        return p
    monkeypatch.setattr(PF, "run", run)
    assert _failed(tmp_path) == ABSENT


def _windows(tmp_path) -> dict:
    """The window part only."""
    from statexplore.acceptance import Ctx
    from statexplore.acceptance import cases_v171 as K

    need_sem_r()
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X171"
    S = K._State(ctx)
    K._inputs(S, lambda *a, **k: None)
    K.windows(ctx, S)
    return {r["check_id"]: r["status"] for r in ctx.rows}


STOP_RED = {f"X171.stop.{p}" for p in ("starting_r", "queued", "preparing_data", "active_fit", "finished_not_shown", "invariance")}      # each phase


def test_KIT171_red_stop_ignored_outside_an_active_request_and_clipped_export(tmp_path, monkeypatch):
    """R170E-P3-5 put back: Stop only kills a request that is running in R and no longer marks the task; and an export whose
    page is cut on the right."""
    from statexplore.gui.state import AppState
    from statexplore.viz import sem_diagram as D

    def only_kill(self, task=None):
        if self._worker is not None:
            self._worker.kill()
    monkeypatch.setattr(AppState, "cancel_r", only_kill)
    real = D.render_result

    def cut(r, project, fmt, **kw):
        data = real(r, project, fmt, **kw)
        return data if fmt != "svg" else re.sub(rb'viewBox="0 0 ([\d.]+) ', lambda m: b'viewBox="0 0 %d ' % (float(m.group(1)) * 0.8), data)
    monkeypatch.setattr(D, "render_result", cut)
    st = _windows(tmp_path)
    assert st["X171.diagram.exports"] == "FAIL" and st["X171.diagram.six_factor_view"] == "PASS"
    assert {k for k, v in st.items() if k.startswith("X171.stop.") and v == "FAIL"} == STOP_RED, st
