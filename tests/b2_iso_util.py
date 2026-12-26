"""Beta.2 ISO test harness (not a test module): deterministic injection of a REAL background import completion inside a
REAL modal event loop.

- ``ImportGate`` wraps ``statexplore.gui.main_window.import_file`` (the function the real ``MainWindow.import_path`` runs
  on the real ``AppState.run_io`` thread pool) with a per-file barrier: the worker thread blocks until the test releases
  that file, so the completion (the queued ``done`` signal -> ``MainWindow._imported``) arrives exactly when the test
  decides - e.g. while a dialog's nested ``exec()`` loop is running.
- ``Script`` runs scripted steps from a QTimer that keeps firing inside every nested modal loop: each step waits for its
  condition, then performs its action from a fresh single-shot (so an action may itself open another modal dialog).
  A deadline rejects every open modal dialog, so a broken route fails the test instead of hanging it.
Synthetic data only."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox


def frame(shift: float = 0.0, seed: int = 7, n: int = 40) -> pd.DataFrame:
    """Same schema for A and B; B differs only in its values (`shift` / `seed`)."""
    rng = np.random.default_rng(seed)
    g = np.where(np.arange(n) % 2 == 0, "a", "b")
    x = rng.normal(size=n).round(4)
    y = (10 + 2 * x + (g == "b") * 1.5 + rng.normal(size=n)).round(4) + shift
    eta = -0.3 + 1.2 * x + (g == "b") * 0.8 - 1.0 * x * (g == "b")
    resp = np.where(rng.uniform(size=n) < 1 / (1 + np.exp(-eta)), "Yes", "No")
    return pd.DataFrame({"g": g, "x": x, "y": y, "resp": resp})


def write_data(tmp_path: Path, folder: str, df: pd.DataFrame, kind: str = "xlsx") -> Path:
    """Every project file has the SAME name in its own folder: same name, different identity."""
    d = Path(tmp_path) / folder
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"data.{kind}"
    if kind == "xlsx":
        df.to_excel(p, index=False)
    else:
        p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    return p


class ImportGate:
    """Per-file barrier around the real import function used by ``MainWindow.import_path``."""

    def __init__(self, monkeypatch, fail: set[str] | None = None):
        import statexplore.gui.main_window as mw

        self._real = mw.import_file
        self._events: dict[str, threading.Event] = {}
        self.started: list[str] = []
        self.finished: list[str] = []
        self.fail = set(fail or ())
        self._lock = threading.Lock()

        def gated(path, **kw):
            key = str(Path(path))
            with self._lock:
                ev = self._events.setdefault(key, threading.Event())
                self.started.append(key)
            if not ev.wait(60):
                raise RuntimeError(f"test gate for {key} was never released")
            if key in self.fail:
                raise ValueError(f"synthetic import failure of {Path(key).name}")
            out = self._real(path, **kw)
            with self._lock:
                self.finished.append(key)
            return out

        monkeypatch.setattr(mw, "import_file", gated)

    def release(self, path) -> None:
        with self._lock:
            self._events.setdefault(str(Path(path)), threading.Event()).set()

    def wait_started(self, path, timeout: float = 20) -> None:
        end = time.monotonic() + timeout
        while str(Path(path)) not in self.started:
            QApplication.processEvents()
            if time.monotonic() > end:
                raise AssertionError(f"import of {path} never started")
            time.sleep(0.005)


def track_imports(w) -> list:
    """Record every completion delivered to ``MainWindow._imported`` (the lambda looks the method up at call time)."""
    seen: list = []
    real = w._imported

    def wrapped(project, *a, **k):
        seen.append(project)
        return real(project, *a, **k)

    w._imported = wrapped
    return seen


def modal(kind: type | None = None):
    m = QApplication.activeModalWidget()
    if m is not None and (kind is None or isinstance(m, kind)):
        return m
    return None


def click_box(button) -> Callable[[], None]:
    """Action: press `button` (a QMessageBox.StandardButton) of the open message box."""
    def act():
        box = modal(QMessageBox)
        assert box is not None, "no message box open"
        box.button(button).click()
    return act


def box_open(text_part: str = "") -> Callable[[], bool]:
    def cond():
        box = modal(QMessageBox)
        return box is not None and text_part in (box.windowTitle() + " " + box.text())
    return cond


def dialog_open(kind: type = QDialog) -> Callable[[], bool]:
    return lambda: modal(kind) is not None


def accept_file_dialog(path) -> Callable[[], None]:
    def act():
        dlg = modal(QFileDialog)
        assert dlg is not None, "no file dialog open"
        dlg.setDirectory(str(path))          # directory mode: the shown directory is the chosen folder
        dlg.selectFile("")
        dlg.accept()
    return act


def accept_save_dialog(path) -> Callable[[], None]:
    """Action: type the file name into the open Save dialog and accept it (selectFile alone does not set the name of a
    widget-based save dialog)."""
    def act():
        from PySide6.QtWidgets import QLineEdit

        dlg = modal(QFileDialog)
        assert dlg is not None, "no file dialog open"
        dlg.setDirectory(str(Path(path).parent))
        edit = dlg.findChild(QLineEdit, "fileNameEdit") or dlg.findChild(QLineEdit)
        edit.setText(Path(path).name)
        dlg.accept()
    return act


class Script:
    """Scripted steps (condition, action, label) executed inside whatever modal loop is running."""

    def __init__(self, steps: list[tuple[Callable[[], bool], Callable[[], Any], str]], timeout: float | None = None):
        import os

        if timeout is None:     # the red runs on the predecessor shorten it (steps that never come)
            timeout = float(os.environ.get("B2ISO_STEP_TIMEOUT", "45"))
        self.steps = list(steps)
        self.log: list[str] = []
        self.errors: list[str] = []
        self.timeout = timeout
        self.timer = QTimer()
        self.timer.setInterval(10)
        self.timer.timeout.connect(self._tick)
        self._busy = False

    def start(self) -> "Script":
        self.deadline = time.monotonic() + self.timeout
        self.timer.start()
        return self

    def _abort(self, why: str) -> None:
        self.errors.append(why)
        self.timer.stop()
        for _ in range(10):
            m = QApplication.activeModalWidget()
            if m is None:
                break
            if isinstance(m, QDialog):
                m.reject()
            else:
                m.close()
            QApplication.processEvents()

    def _tick(self) -> None:
        if self._busy:
            return
        if not self.steps:
            self.timer.stop()
            return
        cond, act, label = self.steps[0]
        if time.monotonic() > self.deadline:
            self._abort(f"timeout waiting for step: {label}")
            return
        try:
            ok = cond()
        except Exception as e:  # noqa: BLE001
            self._abort(f"{label}: condition raised {e!r}")
            return
        if not ok:
            return
        self.steps.pop(0)
        self._busy = True

        def run():
            self._busy = False
            self.log.append(label)
            try:
                act()
            except Exception as e:  # noqa: BLE001
                self._abort(f"{label}: action raised {e!r}")
        QTimer.singleShot(0, run)

    def check(self) -> None:
        end = time.monotonic() + 3          # steps whose condition becomes true when the dialog route has returned
        while self.steps and not self.errors and time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.005)
        self.timer.stop()
        assert not self.errors, self.errors
        assert not self.steps, f"steps not reached: {[s[2] for s in self.steps]}; done: {self.log}"


def wait_until(cond: Callable[[], bool], timeout: float = 30) -> None:
    end = time.monotonic() + timeout
    while not cond():
        QApplication.processEvents()
        if time.monotonic() > end:
            raise AssertionError("condition not reached")
        time.sleep(0.005)


class Watchdog:
    """Rejects a modal dialog that no scripted step handles within `limit` seconds (it records its title), so a route
    that asks an unexpected question fails the test instead of hanging it (e.g. the predecessor in a red run)."""

    def __init__(self, limit: float | None = None):
        import os

        self.limit = limit if limit is not None else float(os.environ.get("B2ISO_STEP_TIMEOUT", "45")) + 5
        self.unexpected: list[str] = []
        self._seen: tuple[int, float] | None = None
        self.timer = QTimer()
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _tick(self) -> None:
        m = QApplication.activeModalWidget()
        if m is None:
            self._seen = None
            return
        if self._seen is None or self._seen[0] != id(m):
            self._seen = (id(m), time.monotonic())
            return
        if time.monotonic() - self._seen[1] > self.limit:
            self.unexpected.append(m.windowTitle() + ": " + (m.text() if isinstance(m, QMessageBox) else ""))
            self._seen = None
            m.reject() if isinstance(m, QDialog) else m.close()


def make_window(monkeypatch, tmp_path):
    """A real MainWindow with its real pages and real AppState (run_io = real thread pool). The R warm-up is switched
    off (no R needed for routing; R-backed checks use the r_session fixture explicitly)."""
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(Path(tmp_path) / "settings"))
    monkeypatch.setattr(MainWindow, "_warm_up_r", lambda self: None)
    monkeypatch.setattr(MainWindow, "_announce_recovery", lambda self: None)
    st = AppState()
    w = MainWindow(st)
    w._b2_watchdog = Watchdog()
    return w, st


class Recorder:
    """``run_r`` stand-in that RECORDS every worker submission (the request is never silently executed)."""

    def __init__(self, st):
        self.jobs: list = []
        st.run_r = self.run_r

    def run_r(self, fn, done, err, **_kw) -> None:      # v1.7.1 successor: run_r has keyword options
        self.jobs.append((fn, done, err))


def close_window(w) -> None:
    w._b2_watchdog.timer.stop()
    w.state.dirty = False
    w.close()
    w.state.wait_idle(5000)
