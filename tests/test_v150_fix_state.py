"""v1.5.0 fix workstream item 4 (docs/v1.5.0/WS_FIX_NOTES.md): root cause of the order failure
tests/test_a7_acceptance.py -> tests/test_a7_studio.py (also on v1.4.0). A background task (the main window's R warm-up)
that completed after `AppState.cleanup()` (MainWindow.closeEvent) delivered its completion into the deleted window:
`busy_changed` lambdas and the warm-up callback touched deleted widgets during the NEXT test. A closed state now drops
late completions and never starts R again (a warm-up racing the close no longer leaves an unowned R process)."""
from __future__ import annotations

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QPushButton, QWidget  # noqa: E402

from statexplore.gui.state import AppState  # noqa: E402


# ---- item 4: late completions after cleanup() --------------------------------------------------------------------------
def _owner(st: AppState) -> tuple[QWidget, QPushButton]:
    """A page-like owner: a button whose enabled state follows `busy_changed` through a lambda (as every page does)."""
    w = QWidget()
    b = QPushButton("Run", w)
    st.busy_changed.connect(lambda busy: b.setEnabled(not busy))
    return w, b


def _delete(w: QWidget) -> None:
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_FIX04_completion_queued_before_cleanup_is_not_delivered_to_the_deleted_owner(qtbot):
    st = AppState()
    w, _b = _owner(st)
    got: list = []
    st.run_io(lambda: 42, got.append, got.append)
    st.wait_idle(10000)            # finished in the pool; its completion is queued but not delivered (closeEvent does this)
    st.cleanup()                   # the owner closes the session (MainWindow.closeEvent)
    _delete(w)
    with qtbot.captureExceptions() as exc:
        qtbot.wait(300)            # the next test's event loop: the queued completion arrives here
    assert [str(e[1]) for e in exc] == [] and got == []


def test_FIX04_task_still_running_at_cleanup_is_dropped_when_it_completes(qtbot):
    st = AppState()
    w, _b = _owner(st)
    got: list = []
    st.run_io(lambda: (time.sleep(0.4), 1)[1], got.append, got.append)
    st.cleanup()
    _delete(w)
    with qtbot.captureExceptions() as exc:
        qtbot.wait(1200)
    assert [str(e[1]) for e in exc] == [] and got == []


def test_FIX04_open_state_still_delivers_completions_and_busy_signals(qtbot):
    st = AppState()
    _w, b = _owner(st)
    got: list = []
    st.run_io(lambda: 7, got.append, got.append)
    assert not b.isEnabled()
    qtbot.waitUntil(lambda: got == [7], timeout=10000)
    assert b.isEnabled()
    st.cleanup()


def test_FIX04_closed_state_never_starts_r_again(monkeypatch):
    import statexplore.gui.state as S

    started: list = []

    class FakeWorker:
        ready_info = {"r_version": "fake"}

        def __init__(self, rscript):
            self.stopped = False

        def start(self):
            started.append(self)
            if hook:
                hook[0]()

        def stop(self):
            self.stopped = True

    monkeypatch.setattr(S, "RWorker", FakeWorker)
    monkeypatch.setattr(S, "find_rscript", lambda *a, **k: "Rscript")
    hook: list = []
    st = AppState()
    st.cleanup()
    with pytest.raises(RuntimeError, match="closed"):
        st.r_session()
    assert started == []
    st2 = AppState()                       # closed while R was starting (the warm-up race): the new R is stopped
    hook.append(st2.cleanup)
    with pytest.raises(RuntimeError, match="closed"):
        st2.r_session()
    assert len(started) == 1 and started[0].stopped and st2._worker is None
