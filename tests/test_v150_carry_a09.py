"""v1.5.0 carry-forward A09 (F140-QUAL-01): the Visualization Studio answers every requested drawing.

The v1.4 kit run of 5c08d39 timed out once in case A7 waiting for a saved plot to be redrawn after the project was
reopened (no diagnostic state was recorded; not reproduced in about 75 A7 executions, in 12 scheduling-fuzzed and 10
CPU-loaded v1.5 harness runs, nor by replaying the failed run's own saved project). Root cause NOT established (see
docs/v1.5.0/WS_CARRY_NOTES.md). What the investigation did establish: a requested drawing could be lost SILENTLY - the
renderer-version reply or the render reply of the newest request arriving after a project / data change was dropped by
design (stale), and the status went blank or stayed "Drawing…" forever; an exception in a reply handler left
"Drawing…" on screen. Those are fixed: every requested drawing now ends drawn, refused / failed with its reason, or
withdrawn with the reason (press Generate), and the page keeps a redraw log that the kit records on a timeout.
The deterministic negative controls below inject the change between the request and its reply.
"""
from __future__ import annotations

import os
import random
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


def _csv(tmp_path: Path) -> Path:
    r = random.Random("a09")
    p = tmp_path / "a09.csv"
    p.write_bytes(("x,y,g\n" + "".join(f"{r.gauss(0, 1):.4f},{r.gauss(0, 1):.4f},{r.choice('abc')}\n"
                                         for _ in range(60))).encode("ascii"))
    return p


def _page(qtbot, tmp_path, available=None):
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.pages.studio import StudioPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(import_file(_csv(tmp_path))))
    page = StudioPage(st)
    page.available = available
    qtbot.addWidget(page)
    page.resize(1300, 900)
    page.show()
    qtbot.waitExposed(page)
    page.mode.setCurrentIndex(page.mode.findData("raw"))
    page.ptype.setCurrentIndex(page.ptype.findData("bar"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
    return st, page


def _settle(qtbot, st) -> None:
    """Every R task of the page's state has finished and its (queued) reply has been delivered."""
    from PySide6.QtWidgets import QApplication

    st.wait_idle(120000)
    for _ in range(20):
        QApplication.processEvents()
        qtbot.wait(20)


@pytest.mark.r
def test_A09_versions_reply_after_a_data_change_is_answered_visibly(qtbot, tmp_path):
    """Negative control (deterministic): Generate on a fresh page asks R for the renderer versions; a metadata change
    arrives before the reply. The stale reply is not drawn (by design) and the status SAYS so with the reason (v1.4:
    the status went blank - the drawing was lost silently)."""
    from statexplore.gui.pages.studio import VERSIONS_STATUS

    st, page = _page(qtbot, tmp_path)
    try:
        page.gen_btn.click()
        assert page.status.text() == VERSIONS_STATUS
        st.notify_metadata_changed()          # before any queued reply can be delivered
        _settle(qtbot, st)
        txt = page.status.text()
        assert not page.last and txt != VERSIONS_STATUS
        assert "was not made" in txt and "the data or its metadata changed" in txt and "Generate" in txt, txt
        assert [e["stage"] for e in page.redraw_log][-2:] == ["invalidated", "dropped"] or \
            "dropped" in [e["stage"] for e in page.redraw_log], list(page.redraw_log)
        # positive control: Generate now draws
        page.gen_btn.click()
        qtbot.waitUntil(lambda: bool(page.last), timeout=120000)
        assert page.status.text().startswith("Drawn.")
    finally:
        st.cleanup()


@pytest.mark.r
def test_A09_render_reply_after_a_data_change_is_answered_visibly(qtbot, tmp_path):
    """Negative control: the render request is in flight when the data change; its reply is stale. v1.4 left
    'Drawing…' on screen for ever (no previous plot to withdraw); now the status says why nothing was drawn."""
    st, page = _page(qtbot, tmp_path, available={"ggplot2": True, "flexplot": False})
    try:
        page.gen_btn.click()
        assert page.status.text() == "Drawing…"
        st.notify_metadata_changed()
        _settle(qtbot, st)
        txt = page.status.text()
        assert not page.last and txt != "Drawing…" and "was not made" in txt, txt
        # a newer request is NOT reported as dropped: two Generates, only the second draws, no withdrawal text
        page.gen_btn.click()
        page.gen_btn.click()
        _settle(qtbot, st)
        assert page.status.text().startswith("Drawn."), page.status.text()
    finally:
        st.cleanup()


@pytest.mark.r
def test_A09_an_error_in_the_render_reply_is_shown_not_left_drawing(qtbot, tmp_path, monkeypatch):
    """An exception while the finished drawing is checked / shown (here: the layer verification raises) ends the request
    with a visible 'Not drawn' reason; Export / Save stay disabled (v1.4: the exception escaped the reply handler and
    'Drawing…' stayed)."""
    from statexplore.gui.pages import studio as SP

    st, page = _page(qtbot, tmp_path, available={"ggplot2": True, "flexplot": False})
    errors = []
    monkeypatch.setattr(SP.R, "verify_layers", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("injected A09")))
    import sys

    old_hook = sys.excepthook
    sys.excepthook = lambda *a: errors.append(a[1])     # what escapes a Qt slot (v1.4)
    try:
        page.gen_btn.click()
        _settle(qtbot, st)
    finally:
        sys.excepthook = old_hook
        st.cleanup()
    assert errors == [], errors
    assert page.status.text().startswith("Not drawn:") and "injected A09" in page.status.text(), page.status.text()
    assert not page.last and not page.export_btn.isEnabled() and not page.save_btn.isEnabled()


@pytest.mark.r
def test_A09_repeated_reopen_draw_save_and_cleanup(qtbot, tmp_path):
    """Positive control loop (bounded, 5 cycles): a saved project is reopened in a NEW main window, its saved plot is
    opened with the keyboard and redrawn with the identical payload id (the A7 route, within the kit's unchanged
    300 s threshold - here well under 60 s each), the project is saved again, the window closed: its R worker has
    stopped and its preview folder is gone."""
    import time

    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.state import AppState

    path = tmp_path / "a09.sxp"
    w = MainWindow(AppState())
    try:
        w.state.set_project(Project(import_file(_csv(tmp_path))))
        assert w._save_to(path)
        w.sidebar.setCurrentRow(SECTIONS.index("Visualization Studio"))
        page = w.pages["Visualization Studio"]
        page.mode.setCurrentIndex(page.mode.findData("raw"))
        page.ptype.setCurrentIndex(page.ptype.findData("bar"))
        page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
        page.generate()
        qtbot.waitUntil(lambda: bool(page.last), timeout=120000)
        assert page.save_plot("a09 bars") and w._save_to(path)
        pid = page.last["payload"].payload_id
    finally:
        w.state.dirty = False
        w.close()
        w.state.cleanup()
    secs = []
    for _cycle in range(5):
        w2 = MainWindow(AppState())
        w2.show()
        qtbot.waitExposed(w2)
        try:
            assert w2.open_project(str(path))
            w2.sidebar.setCurrentRow(SECTIONS.index("Visualization Studio"))
            p2 = w2.pages["Visualization Studio"]
            p2.saved_filter.setCurrentIndex(p2.saved_filter.findData("saved"))
            p2.saved.setCurrentRow(0)
            p2.saved.setFocus(Qt.OtherFocusReason)
            t0 = time.monotonic()
            QTest.keyClick(p2.saved, Qt.Key_Return)
            qtbot.waitUntil(lambda: bool(p2.last) and p2.last["payload"].payload_id == pid, timeout=60000)
            secs.append(time.monotonic() - t0)
            assert [e["stage"] for e in p2.redraw_log if e["stage"] in ("dropped", "failed")] == []
            assert w2._save_to(path) and not w2.state.dirty
            workdir, worker = p2._workdir, w2.state._worker
        finally:
            w2.state.dirty = False
            w2.close()
            w2.state.cleanup()
            p2.cleanup()
        assert not workdir.exists()
        assert worker is None or worker._proc is None or worker._proc.poll() is not None
    assert len(secs) == 5 and max(secs) < 60, secs
