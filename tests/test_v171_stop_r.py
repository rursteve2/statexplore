"""v1.7.1 workstream stop (V171-03, R170E-P3-5) with the real R engine: Stop during an active fit (ordinary, bootstrap,
invariance) and between two R requests, then a successful run equal to an uncancelled reference.

Oracle: the same analysis run without a Stop in the same session (bit-identical parameter estimates: same engine, same
data, deterministic optimiser); the lavaan numbers themselves are verified elsewhere. The phase is reached by an event
raised when the request carrying the model fit has been written to R, never by a sleep. No R process of the session
survives a Stop or the close.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from tests import v170_res_common as C  # noqa: E402

pytestmark = pytest.mark.r
SEM = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nB ~ A\n"
T = 120


@pytest.fixture
def page(qtbot):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    C.need_r()
    before = set(C.r_descendants())
    st = AppState()
    st.set_project(Project(import_file(C.INPUTS / "continuous.csv")))
    p = SemPage(st)
    assert p.ctl.edit_syntax(SEM)
    yield p
    st.dirty = False
    p.close()
    st.cleanup()
    assert _gone(before), "an R process outlived the session"


def _gone(before: set) -> bool:
    end = time.monotonic() + 20
    while set(C.r_descendants()) - before:
        if time.monotonic() > end:
            return False
        time.sleep(0.2)
    return True


@pytest.fixture
def in_flight(monkeypatch):
    """Set once a request whose script contains "lavaan" was written to R and is being awaited."""
    from statexplore.rbridge.worker import RWorker

    ev, on = threading.Event(), {"fit": False}
    request, wait = RWorker.request, RWorker._await

    def req(self, cmd, args=None, timeout=120.0):
        on["fit"] = "lavaan" in ((args or {}).get("script") or "")
        return request(self, cmd, args, timeout)

    def awaiting(self, req_id, timeout):
        if on["fit"] and req_id != "ready":
            ev.set()
        return wait(self, req_id, timeout)
    monkeypatch.setattr(RWorker, "request", req)
    monkeypatch.setattr(RWorker, "_await", awaiting)
    return ev


def _settle(qtbot, page):
    qtbot.waitUntil(lambda: page.state._busy == 0, timeout=T * 1000)


def _fit(qtbot, page):
    assert page.fit()
    _settle(qtbot, page)
    r = page.results.result
    assert r.values["sem"]["state"] == "fitted" and page.ctl.status().current, page.status.text()
    return r


def _numbers(r):
    return [(p["lhs"], p["op"], p["rhs"], p["est"], p["se"]) for p in r.values["sem"]["parameters"]]


def _check_stopped(page, prev, n):
    c = page.ctl
    assert "Cancelled by the user" in page.status.text() and "still current" in page.status.text()
    assert len(c.project.results) == n and c.slot.fitted.result_id == prev.id and c.status().current
    assert page.results.result is prev


def test_R_stop_during_an_active_fit_then_refit_equals_the_reference(page, qtbot, in_flight):
    ref = _fit(qtbot, page)
    in_flight.clear()
    pid = page.state._worker._proc.pid
    # the bootstrap refits lavaan 20,000 times: the request is certainly still running when Stop is pressed
    before = page.ctl.model
    assert page.ctl.apply_options("test", bootstrap=20000, seed=7)
    assert page.fit() and in_flight.wait(T)
    page.btn["cancel"].click()
    t0 = time.monotonic()
    _settle(qtbot, page)
    assert time.monotonic() - t0 < 15, "Stop waited for the fit"
    assert "Cancelled by the user" in page.status.text() and len(page.ctl.project.results) == 1
    assert pid not in [p for p, _n in C.descendants()], "the stopped R process is still alive"
    assert page.ctl.apply(before, "test")
    again = _fit(qtbot, page)
    assert again.id != ref.id and _numbers(again) == _numbers(ref)


def test_R_stop_of_an_ordinary_fit_in_flight(page, qtbot, monkeypatch, in_flight):
    """Stop as soon as R has the fit request. A small fit may already have been answered: it is discarded either way."""
    ref = _fit(qtbot, page)
    in_flight.clear()
    assert page.fit() and in_flight.wait(T)
    page.btn["cancel"].click()
    _settle(qtbot, page)
    _check_stopped(page, ref, 1)
    assert _numbers(_fit(qtbot, page)) == _numbers(ref)


def test_R_stop_while_the_data_is_exported_sends_nothing_more_to_r(page, qtbot, monkeypatch, in_flight):
    from statexplore.analysis import session as SS

    ref = _fit(qtbot, page)
    page.state._session.invalidate()                       # the next fit exports the data again
    reached, go, export = threading.Event(), threading.Event(), SS.export_data

    def held(ds, path):
        reached.set()
        assert go.wait(T)
        return export(ds, path)
    monkeypatch.setattr(SS, "export_data", held)
    page.state._session._data_signature = None
    in_flight.clear()
    assert page.fit() and reached.wait(T)
    page.btn["cancel"].click()
    go.set()
    _settle(qtbot, page)
    _check_stopped(page, ref, 1)
    assert not in_flight.is_set() and not page.state._worker.alive, "R was started again for a cancelled fit"
    monkeypatch.setattr(SS, "export_data", export)
    assert _numbers(_fit(qtbot, page)) == _numbers(ref)


def test_R_stop_while_r_starts(page, qtbot):
    """The Stop arrives while the Rscript process is starting: it ends, the next fit starts a new one."""
    from statexplore.rbridge.worker import RWorker

    starting, wait = threading.Event(), RWorker._await

    def awaiting(self, req_id, timeout):
        if req_id == "ready":
            starting.set()
        return wait(self, req_id, timeout)
    mp = pytest.MonkeyPatch()
    mp.setattr(RWorker, "_await", awaiting)
    try:
        assert page.fit() and starting.wait(T)
        page.btn["cancel"].click()
        _settle(qtbot, page)
    finally:
        mp.undo()
    assert "Cancelled by the user" in page.status.text() and not page.ctl.project.results
    assert page.state._worker is None or not page.state._worker.alive
    _fit(qtbot, page)


def test_R_stop_during_invariance_then_rerun_equals_the_reference(qtbot, in_flight):
    from statexplore.analysis.sem import SemOptions, parse
    from statexplore.analysis.sem.invariance import InvarianceSpec
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    C.need_r()
    before = set(C.r_descendants())
    st = AppState()
    st.set_project(Project(import_file(C.INPUTS / "continuous.csv")))
    p = SemPage(st)
    try:
        assert p.ctl.apply(parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n", SemOptions(group="group")), "test"), \
            p.ctl.last_refusal
        got, failed = [], []
        p.ctl.analysis_finished.connect(lambda _k, r: got.append(r))
        p.ctl.analysis_failed.connect(lambda _k, m: failed.append(m))
        spec = InvarianceSpec(family="measurement", steps=("configural", "metric", "scalar"))
        assert p.ctl.run_invariance(spec)
        _settle(qtbot, p)
        assert len(got) == 1, failed
        in_flight.clear()
        assert p.ctl.run_invariance(spec) and in_flight.wait(T)
        p.btn["cancel"].click()
        _settle(qtbot, p)
        assert len(got) == 1 and len(failed) == 1 and failed[0].startswith("Cancelled by the user")
        assert len(p.ctl.project.results) == 1 and "Cancelled" in p.invariance.out.text()
        assert p.ctl.run_invariance(spec)
        _settle(qtbot, p)
        assert len(got) == 2
        assert [(t.name, t.rows) for t in got[1].tables] == [(t.name, t.rows) for t in got[0].tables]
    finally:
        st.dirty = False
        p.close()
        st.cleanup()
    assert _gone(before)
