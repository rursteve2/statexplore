"""v1.7.0 kit S170.E03 (full kit run): an Rscript started by an EARLIER case was still alive. Cause: AppState.r_session
was not serialised, so the R thread and the GUI thread (validation panel 'Run') could both start a worker; the one not
kept was never stopped. Red on da12531a, green after. Also: E03 and the kit end are baseline-relative."""
from __future__ import annotations

import threading
import time

import pytest

pytest.importorskip("pytestqt")


class FakeWorker:
    made: list["FakeWorker"] = []

    def __init__(self, *_a, **_k):
        self.alive = False
        self.ready_info = {"r_version": "fake"}
        FakeWorker.made.append(self)

    def start(self):
        time.sleep(0.3)                      # R start-up takes time: the window in which a second caller arrives
        self.alive = True

    def stop(self):
        self.alive = False


def test_FX2_r_session_starts_one_worker_for_concurrent_callers(qtbot, monkeypatch):
    from statexplore.gui import state as ST

    FakeWorker.made = []
    monkeypatch.setattr(ST, "RWorker", FakeWorker)
    monkeypatch.setattr(ST, "find_rscript", lambda *_a: "Rscript")
    st = ST.AppState()
    try:
        got = []
        ths = [threading.Thread(target=lambda: got.append(st.r_session())) for _ in range(3)]
        for t in ths:
            t.start()
        for t in ths:
            t.join(10)
        assert len(FakeWorker.made) == 1, f"{len(FakeWorker.made)} workers started for one session"
        assert len({id(s) for s in got}) == 1
        st.shutdown_r()
        assert not any(w.alive for w in FakeWorker.made), "a worker outlived shutdown_r (orphan R process)"
    finally:
        st.dirty = False
        st.cleanup()


def test_FX2_kit_end_orphans_is_baseline_relative(monkeypatch):
    import statexplore.acceptance as A

    procs = [{(1, "Rscript.exe")}, {(1, "Rscript.exe"), (2, "Rscript.exe")}]
    monkeypatch.setattr(A, "r_processes", lambda: procs[0])
    assert A.kit_end_orphans({(1, "Rscript.exe")}, wait_s=0) == []          # a process that predates the run
    monkeypatch.setattr(A, "r_processes", lambda: procs[1])
    assert A.kit_end_orphans({(1, "Rscript.exe")}, wait_s=0) == [(2, "Rscript.exe")]


def test_FX2_e03_orphan_check_is_baseline_relative():
    import inspect

    from statexplore.acceptance import cases_v170 as C

    src = inspect.getsource(C)
    i = src.rindex('"S170.E03.stress_cancel_no_orphans"')
    body = src[src.rindex("def ", 0, i):i]
    assert "before = set(_r_descendants())" in body and "x not in before" in body
