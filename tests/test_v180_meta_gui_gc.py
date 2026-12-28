"""v1.8.0: cyclic garbage collection runs on the GUI thread only (gui.gui_gc). Reason: a collection on a background thread
destroyed Qt objects there and the program crashed (27 December 2026)."""
from __future__ import annotations

import gc
import os
import threading
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from statexplore.analysis.meta.model import Synthesis  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.gui import gui_gc  # noqa: E402
from tests.v180_rlib import need_meta_r  # noqa: E402

INPUTS = Path(__file__).resolve().parent / "fixtures" / "v180" / "inputs"
BIN = {"study": "study", "event_t": "event_T", "total_t": "total_T", "event_c": "event_C", "total_c": "total_C"}


@pytest.fixture
def collector(qtbot):
    c = gui_gc.install()
    yield c
    gui_gc.uninstall()
    assert gc.isenabled()


@pytest.fixture
def threads():
    """Counter of (is the GUI thread, generation) of every collection."""
    seen: Counter = Counter()

    def note(phase, info):
        if phase == "stop":
            seen[threading.current_thread() is threading.main_thread(), info["generation"]] += 1

    gc.callbacks.append(note)
    yield seen
    gc.callbacks.remove(note)


def cycles(n):
    for _ in range(n):
        a = []
        a.append(a)


def test_a_background_task_never_collects_and_the_gui_thread_does(collector, threads, qtbot):
    from statexplore.gui.state import AppState

    st, out = AppState(), []
    st.run_io(lambda: cycles(200_000), lambda _r: out.append("done"), out.append)
    qtbot.waitUntil(lambda: out == ["done"], timeout=20000)
    qtbot.waitUntil(lambda: gc.get_count()[0] <= gc.get_threshold()[0], timeout=5000)
    assert threads and all(main for main, _g in threads), threads
    st.cleanup()


def test_every_generation_is_collected_in_its_turn(collector, threads):
    old = gc.get_threshold()
    collector.timer.stop()
    gc.collect()
    threads.clear()
    try:
        gc.set_threshold(100, 3, 3)
        for _ in range(60):
            cycles(300)
            collector.check()
        assert threads[True, 0] > threads[True, 1] > threads[True, 2] >= 1
        assert None in [collector.check() for _ in range(5)]               # then nothing is due
    finally:
        gc.set_threshold(*old)


def test_full_collections_keep_their_share_of_the_time(collector, monkeypatch):
    collector.timer.stop()
    monkeypatch.setattr(gui_gc.gc, "get_count", lambda: (10 ** 6, 99, 99))
    clock = [0.0]
    monkeypatch.setattr(gui_gc.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(gui_gc.gc, "collect", lambda g: clock.__setitem__(0, clock[0] + (0.1 if g == 2 else 0)))
    assert collector.check() == 2                                          # took 0.1 s
    assert collector.check() == 1
    clock[0] += 4.9
    assert collector.check() == 1
    clock[0] += 0.2
    assert collector.check() == 2


def test_the_program_installs_it_before_the_first_window():
    import inspect

    from statexplore import __main__ as M

    s = inspect.getsource(M.main)
    assert s.index("gui_gc.install(app)") < s.index("MainWindow()")


def test_the_acceptance_case_and_the_page_tests_run_with_it(monkeypatch, qapp):
    from statexplore.acceptance import cases_b2, cases_v180_gui as P

    seen = []
    monkeypatch.setattr(cases_b2, "_with_window", lambda ctx, name, checks, run: run(None, None))
    monkeypatch.setattr(P, "_page", lambda ctx, g, check: seen.append(("page", gc.isenabled(), gui_gc._ACTIVE is not None)))
    monkeypatch.setattr(P, "_stop", lambda ctx, g, check: seen.append(("stop", gc.isenabled(), gui_gc._ACTIVE is not None)))
    P.case_p180(None)
    assert seen == [("page", False, True), ("stop", False, True)] and gc.isenabled() and gui_gc._ACTIVE is None
    for name in ("test_v180_meta_gui", "test_v180_meta_gui_export", "test_v180_disp_a11y", "test_v180_disp_layout"):
        assert "import collector_guard" in (Path(__file__).parent / f"{name}.py").read_text(encoding="utf-8"), name


def test_a_drawing_thread_finds_the_collector_off(collector, qtbot):
    """The collection that ended the suite of record: a drawing thread that finds Python's collector on may run it."""
    from statexplore.gui.state import AppState

    st, seen = AppState(), []
    st.run_io(lambda: gc.isenabled(), seen.append, seen.append)
    qtbot.waitUntil(lambda: bool(seen), timeout=20000)
    assert seen == [False]
    st.cleanup()


def test_fit_and_plots_collect_on_the_gui_thread_and_memory_stays(collector, threads, qtbot):
    need_meta_r()
    from statexplore.gui.meta.page import MetaPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(import_file(INPUTS / "restraints.csv")))
    p = MetaPage(st)
    qtbot.addWidget(p)
    p.resize(1230, 740)
    p.show()
    old = gc.get_threshold()
    gc.set_threshold(200, 5, 5)                                            # many collections in a short test
    try:
        assert p.ctl.set(Synthesis(columns=BIN, direction_confirmed=True))
        assert p.ctl.run()
        qtbot.waitUntil(lambda: p.ctl.running is None, timeout=90000)
        tab = p.results.plots["forest"]
        p.results.tabs.setCurrentWidget(tab)
        size = []
        for i in range(60):
            qtbot.waitUntil(lambda: not tab.waiting and not tab.again.isActive(), timeout=20000)
            if i in (19, 59):
                gc.collect()
                size.append(len(gc.get_objects()))
            tab._again()
        assert all(main for main, _g in threads) and threads[True, 2] >= 1, threads
        assert size[1] < size[0] * 1.02, size                              # 40 more plots leave nothing behind
    finally:
        gc.set_threshold(*old)
        st.wait_idle()
        st.dirty = False
        st.cleanup()
        p.close()
