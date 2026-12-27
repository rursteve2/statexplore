"""Garbage collection on the GUI thread only.

Python runs its cyclic collector on whichever thread happens to create the next object. If a Qt object that Python owns is in
a reference cycle, a collection on a background thread destroys it there, and Qt crashes. So the program switches the
automatic collector off at its start and collects from a small timer on the GUI thread, by Python's own counters and limits.
Objects without cycles are freed at once as always; only the time and the thread of the cyclic collection change."""
from __future__ import annotations

import gc
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

INTERVAL_MS = 200
FULL_SHARE = 0.02           # full collections take at most this share of the time, however large the project is


class GuiCollector(QObject):
    _wanted = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._not_before = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(INTERVAL_MS)
        self.timer.timeout.connect(self.check)
        self._wanted.connect(self.check, Qt.QueuedConnection)
        gc.disable()
        self.timer.start()

    def check(self) -> int | None:
        """Collect the oldest generation that is due, as Python would do. Returns the generation, or None."""
        gc.disable()                             # a library may have switched it on again
        count, limit = gc.get_count(), gc.get_threshold()
        if not limit[0]:
            return None
        now = time.monotonic()
        due = [g for g in (0, 1, 2) if count[g] > limit[g] and (g < 2 or now >= self._not_before)]
        if not due:
            return None
        gc.collect(due[-1])
        if due[-1] == 2:
            end = time.monotonic()
            self._not_before = end + (end - now) / FULL_SHARE
        return due[-1]

    def stop(self) -> None:
        self.timer.stop()
        gc.enable()


_ACTIVE: GuiCollector | None = None


def install(parent: QObject | None = None) -> GuiCollector:
    """At the start of the program, on the GUI thread."""
    global _ACTIVE
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("the collector belongs to the GUI thread")
    if _ACTIVE is None:
        _ACTIVE = GuiCollector(parent)
    return _ACTIVE


def uninstall() -> None:
    global _ACTIVE
    if _ACTIVE is not None:
        _ACTIVE.stop()
        _ACTIVE.deleteLater()
        _ACTIVE = None


def after_task() -> None:
    """A background task has ended: look at once whether a collection is due (on the GUI thread, after its completion)."""
    if _ACTIVE is not None:
        _ACTIVE._wanted.emit()
