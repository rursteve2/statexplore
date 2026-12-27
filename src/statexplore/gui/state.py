"""Application state shared by all pages, plus background task execution."""
from __future__ import annotations

import logging
import tempfile
import threading
import traceback
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from ..analysis.session import RSession
from ..core.project import Project
from ..core.schema import AnalysisResult
from ..rbridge.locate import find_rscript
from ..rbridge.worker import REngineError
from ..rbridge.worker import RWorker as _BaseWorker
from . import gui_gc

log = logging.getLogger(__name__)
_on_thread = threading.local()          # .task: the background task the current thread runs (see RWorker below)

CANCELLED = "Cancelled by the user: "   # every message of a cancelled run starts with this (pages test for it)


class RStoppedError(REngineError):
    """The task that asked for this R work was cancelled, or its worker was replaced: no R work is started for it."""


class RWorker(_BaseWorker):
    """The application's worker. A cancelled task gets nothing more out of R (R170E-P3-5): killing the process stops
    only the request in flight, and the next request of the same task would restart R and run on. A worker that was
    shut down (``retired``) never starts again: nobody would own, or stop, the new process."""
    retired = False
    on_started: Callable[[str], None] | None = None

    def _check(self) -> None:
        task = getattr(_on_thread, "task", None)
        if self.retired or (task is not None and task.cancelled):
            raise RStoppedError("the R work was stopped")

    def start(self) -> None:
        self._check()
        super().start()
        try:
            self._check()               # a Stop while the process was being created had nothing to kill yet
        except RStoppedError:
            self.kill()
            raise
        if self.on_started is not None:
            self.on_started(self.ready_info.get("r_version", ""))

    def request(self, *args: Any, **kw: Any) -> Any:
        self._check()
        try:
            return super().request(*args, **kw)
        finally:
            self._check()               # whatever the killed process raised (or still answered), the task was stopped


class _TaskSignals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Task(QRunnable):
    """One background job and its own cancellation token (R170E-P3-5). ``cancel_event`` belongs to this task alone, so
    a Stop never reaches a task submitted later. ``phase`` (queued, running, finished) changes only under ``lock``,
    which `AppState.cancel_r` holds while it kills R: the kill cannot hit the task that runs next."""

    def __init__(self, fn: Callable[[], Any], *, cancel: threading.Event | None = None,
                 keep_on_cancel: bool = False, lock: Any = None):
        super().__init__()
        self.fn = fn
        self.signals = _TaskSignals()
        self.cancel_event = cancel or threading.Event()
        self.keep_on_cancel = keep_on_cancel      # what the job returns is delivered even after a cancel (see run_r)
        self.phase = "queued"
        self.cancelled_in = ""          # the phase the cancellation found
        self._lock = lock or threading.RLock()

    @property
    def cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def request_cancel(self) -> None:
        with self._lock:
            self.cancelled_in = self.cancelled_in or self.phase
            self.cancel_event.set()

    def _enter(self, phase: str) -> None:
        with self._lock:
            self.phase = phase

    def run(self) -> None:
        from ..rbridge.worker import RTimeoutError

        self._enter("running")
        _on_thread.task = self
        try:
            if self.cancelled:
                raise RStoppedError("cancelled before it started")
            out = self.fn()
        except RTimeoutError as e:  # a timeout is never a completed analysis (P1-MODEL)
            signal, value = self.signals.failed, \
                f"Timed out: the analysis did not complete and no result was recorded. {e}"
        except Exception as e:  # surfaced to the user via `failed`
            log.debug("Background task failed:\n%s", traceback.format_exc())
            signal, value = self.signals.failed, str(e) or e.__class__.__name__
        else:
            signal, value = self.signals.done, out
        finally:
            _on_thread.task = None
            self._enter("finished")
        signal.emit(value)

    def cancel_message(self, error: str = "") -> str:
        """What the cancellation did; ``error`` is the message of a job that failed."""
        if self.cancelled_in == "queued":
            return CANCELLED + "the analysis had not started and no result was recorded."
        if self.cancelled_in == "finished":
            return CANCELLED + (f"the R computation had already failed and no result was recorded. {error}" if error
                                else "the R computation had just finished; its result was discarded and not recorded.")
        return CANCELLED + "the R computation was stopped and no result was recorded. R restarts on next use."


@dataclass(frozen=True)
class ProjectContext:
    """EXT-A7-03: the identity of the open project and of its data at one moment.

    ``project_epoch`` changes on every project switch, new project, open or replacement (even when the new project has
    the same name or the same object); ``data_epoch`` also changes on every data / metadata change of the open project.
    Pages capture a context when they start work or show output, and drop a worker completion, output or action whose
    context is no longer current. A ``project_key`` of ``id(project)`` is used only together with the epochs."""
    project_epoch: int
    data_epoch: int
    project_key: int

    def same_project(self, other: "ProjectContext") -> bool:
        return self.project_epoch == other.project_epoch and self.project_key == other.project_key


class AppState(QObject):
    project_changed = Signal()
    metadata_changed = Signal()
    result_added = Signal(object)        # AnalysisResult
    busy_changed = Signal(bool)
    r_busy_changed = Signal(bool)       # an R computation (not file I/O) is running: the Stop R button
    r_cancellable_changed = Signal(bool)   # an R task can still be cancelled (False once Stop took effect on all)
    r_status_changed = Signal(str)
    models_changed = Signal()
    show_in_teaching = Signal(object)    # ModelSpec
    show_in_mixed = Signal(object)       # MixedSpec (a longitudinal discovery candidate, refitted)
    show_in_studio = Signal(object)      # AnalysisResult with stored plot data (Visualization Studio, no refit)
    send_to_discovery = Signal(object)   # Alpha.4 C-04: screening candidate list + provenance (dict; nothing fitted)
    # C-07 Guided Assistant: (section name, {"page", "key", "estimator"}) -> show that page with the analysis preselected
    # (never fitted); an empty key just opens the page
    open_preconfigured = Signal(str, object)
    # v1.5 Teaching Studio 2.0: gui.teach_link.LessonRequest ("Learn about this" from a result surface / the assistant)
    show_lesson = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        from .settings import app_settings

        self.settings = app_settings()
        self.project: Project | None = None
        self._dirty = False             # the project's data, analyses, results or settings changed
        self._plot_meta_dirty = False   # owner decision 8: ONLY the Studio's plot list (recent / favourite / saved)
        self._project_epoch = 0         # EXT-A7-03: bumped on every project switch / new / open / replacement
        self._data_epoch = 0            # EXT-A7-03: also bumped on every data / metadata change
        self._revision = 0              # beta.2 AUD-04: bumped on EVERY change of the open project's state (see revision)
        self._worker: RWorker | None = None
        self._session: RSession | None = None
        # v1.7.0 (kit S170.E03): the R thread and the GUI thread (e.g. the validation panel) can both ask for the
        # session; without a lock both started a worker and the one not kept was never stopped (an orphan Rscript)
        self._r_lock = threading.RLock()
        self._workdir = Path(tempfile.mkdtemp(prefix="statexplore_"))
        # R is single-threaded per worker: serialise all R work on one thread.
        self._r_pool = QThreadPool()
        self._r_pool.setMaxThreadCount(1)
        self._io_pool = QThreadPool()
        self._io_pool.setMaxThreadCount(2)
        self._tasks: set[_Task] = set()
        self._busy = 0
        self._r_busy = 0
        self._r_tasks: list[_Task] = []     # submitted R tasks whose completion was not handled yet (GUI thread only)
        self._r_cancellable = False
        self._phase_lock = threading.RLock()
        self._starting: RWorker | None = None      # a worker whose start-up is not finished (Stop can end it)
        # cleanup() closes the session: a background task that completes afterwards (still running, or finished but
        # its queued completion not yet delivered) must not call back into the closed owner's widgets or start R again
        self._closed = False

    # ---- project ----------------------------------------------------
    @property
    def dirty(self) -> bool:
        """Unsaved changes of any kind (analytical or plot metadata)."""
        return self._dirty or self._plot_meta_dirty

    @dirty.setter
    def dirty(self, value: bool) -> None:
        self._dirty = bool(value)
        if value:                       # every change of the project's content marks it dirty (AUD-04 revision)
            self._revision += 1
        else:                           # saved / discarded / a new project: nothing is pending
            self._plot_meta_dirty = False

    def mark_plot_metadata_changed(self) -> None:
        """Owner decision 8: the Studio's per-project recent / favourite / saved-plot list changed. It is kept with the
        project like any change, but the unsaved-changes prompt says that nothing else changed."""
        self._plot_meta_dirty = True
        self._revision += 1

    @property
    def revision(self) -> int:
        """Beta.2 AUD-04: a counter of the COMPLETE project state. It changes on every project switch / new / open /
        replacement and on every change of the open project's data, metadata, analyses, results, models, searches,
        validation records, settings or Studio plot list (each of them marks the project dirty), but not on a save.
        An authorization given for one revision (e.g. "discard the unsaved changes and import") does not cover a
        later one."""
        return self._revision

    @property
    def plot_metadata_only(self) -> bool:
        """True when the only unsaved change is the Studio's plot list (no data, fit, sample or result changed)."""
        return self._plot_meta_dirty and not self._dirty

    @property
    def dataset(self):
        return self.project.dataset if self.project else None

    def context(self) -> ProjectContext:
        """EXT-A7-03: the current project / data identity (see ``ProjectContext``)."""
        return ProjectContext(self._project_epoch, self._data_epoch, id(self.project) if self.project else 0)

    def is_current(self, ctx: ProjectContext | None, data: bool = True) -> bool:
        """True when ``ctx`` still describes the open project (and, with ``data``, its unchanged data / metadata)."""
        if ctx is None or self.project is None:
            return False
        now = self.context()
        return now == ctx if data else now.same_project(ctx)

    def set_project(self, project: Project | None) -> None:
        self._project_epoch += 1        # before the signal: every handler already sees the new identity
        self._data_epoch += 1
        self._revision += 1
        self.project = project
        self.dirty = False
        if self._session:
            self._session.invalidate()
        self.project_changed.emit()

    def notify_metadata_changed(self) -> None:
        self._data_epoch += 1
        self.dirty = True
        self.metadata_changed.emit()

    def add_model(self, model) -> None:
        if self.project is None:
            return
        self.project.models.append(model)
        self.dirty = True
        self.models_changed.emit()

    def remove_model(self, model_id: str) -> None:
        if self.project is None:
            return
        self.project.models = [m for m in self.project.models if m.id != model_id]
        self.dirty = True
        self.models_changed.emit()

    def add_result(self, result: AnalysisResult, artifacts: dict[str, bytes]) -> None:
        if self.project is None:
            return
        self.project.add_result(result, artifacts)
        self.dirty = True
        self.result_added.emit(result)

    # ---- R ----------------------------------------------------------
    def rscript_setting(self) -> str:
        return str(self.settings.value("r/rscript", "") or "")

    def set_rscript_setting(self, path: str) -> None:
        self.settings.setValue("r/rscript", path)
        self.shutdown_r()

    def r_session(self) -> RSession:
        """Create the worker lazily (called on the R thread)."""
        if self._closed:
            raise RuntimeError("the session was closed: R is not started again")
        with self._r_lock:                  # exactly one worker per session, whichever thread asks first
            if self._session is None:
                worker = RWorker(find_rscript(self.rscript_setting() or None))
                self._starting = worker
                try:
                    worker.start()
                finally:
                    self._starting = None
                if self._closed:            # closed while R was starting: never leave an unowned R process behind
                    worker.stop()
                    raise RuntimeError("the session was closed: R is not started again")
                self._worker = worker
                self._session = RSession(worker, self._workdir)
                self.r_status_changed.emit("R ready: " + worker.ready_info.get("r_version", ""))
                worker.on_started = lambda v: self.r_status_changed.emit("R ready: " + v)      # restarts after a Stop
            return self._session

    def cleanup(self) -> None:
        """Close the session: stop R and delete this session's temporary work folder (exported data, plot files).
        Completions of background tasks arriving after this are dropped (no callbacks, no busy signals)."""
        import shutil

        self._closed = True
        for t in self._r_tasks:         # a job still running (e.g. preparing data) does not restart R afterwards
            t.request_cancel()
        self.shutdown_r()
        shutil.rmtree(self._workdir, ignore_errors=True)

    @property
    def _cancel_requested(self) -> bool:
        """A cancelled R task is still winding down."""
        return any(t.cancelled for t in self._r_tasks)

    def cancel_r(self, task: _Task | None = None) -> None:
        """Cancel ``task``, or every R task submitted so far (the Stop button). A cancelled task never delivers a
        result, whichever phase the Stop finds it in: queued, starting R, preparing data, waiting for R, or finished
        with its completion not handled yet; it reports a cancellation instead. (A ``keep_on_cancel`` task, see
        `run_r`, delivers what it returned.) R is killed only when a cancelled task is the one running; the session
        reloads its data in the restarted worker (generation check)."""
        if task is not None and task not in self._r_tasks:
            return                      # already accepted or reported: nothing is left to cancel
        targets = [t for t in (self._r_tasks if task is None else [task]) if not t.cancelled]
        with self._phase_lock:
            for t in targets:
                t.request_cancel()
            worker = self._worker or self._starting
            kill = worker is not None and (any(t.phase == "running" for t in targets) or
                                           bool(self._r_busy and not self._r_tasks))
            if kill:
                worker.kill()
        if kill:
            self.r_status_changed.emit("R stopped by the user (restarts automatically when needed)")
        self._update_cancellable()

    def can_cancel(self, task: _Task) -> bool:
        """``task`` was not accepted or reported yet, and not cancelled."""
        return task in self._r_tasks and not task.cancelled

    def _update_cancellable(self) -> None:
        now = any(not t.cancelled for t in self._r_tasks)
        if now != self._r_cancellable:
            self._r_cancellable = now
            self.r_cancellable_changed.emit(now)

    def shutdown_r(self) -> None:
        with self._r_lock:
            worker, self._worker, self._session = self._worker, None, None
        if worker:
            worker.retired = True       # a task still holding it cannot restart it (an R process nobody owns)
            worker.stop()
        self.r_status_changed.emit("R stopped (restarts automatically when needed)")

    # ---- background work --------------------------------------------
    def _submit(self, pool: QThreadPool, fn: Callable[[], Any],
                on_done: Callable[[Any], None], on_error: Callable[[str], None], r: bool = False,
                cancel: threading.Event | None = None, keep_on_cancel: bool = False) -> _Task:
        task = _Task(fn, cancel=cancel, keep_on_cancel=keep_on_cancel, lock=self._phase_lock)
        self._tasks.add(task)
        if r:
            self._r_tasks.append(task)
        self._set_busy(+1)
        if r:
            self._set_r_busy(+1)
            self._update_cancellable()

        def finish() -> None:
            gui_gc.after_task()
            self._tasks.discard(task)
            if r:
                self._r_tasks.remove(task)      # accepted or reported: from here on a Stop no longer applies to it
                self._update_cancellable()
            self._set_busy(-1)
            if r:
                self._set_r_busy(-1)

        def failed(msg: str) -> None:
            if self._closed:            # late completion after cleanup(): the owner and its widgets are gone
                self._tasks.discard(task)
                return
            cancelled = r and task.cancelled
            finish()
            on_error(task.cancel_message(msg) if cancelled else msg)

        def done(out: Any) -> None:
            if self._closed:            # late completion after cleanup(): the owner and its widgets are gone
                self._tasks.discard(task)
                return
            cancelled = r and task.cancelled and not keep_on_cancel
            finish()
            if cancelled:               # cancelled before the result was accepted: never recorded or shown
                on_error(task.cancel_message())
            else:
                on_done(out)

        task.signals.done.connect(done)
        task.signals.failed.connect(failed)
        task.setAutoDelete(False)
        pool.start(task)
        return task

    def run_r(self, fn: Callable[[RSession], Any], on_done: Callable[[Any], None],
              on_error: Callable[[str], None], *, cancel: threading.Event | None = None,
              keep_on_cancel: bool = False) -> _Task:
        """Run ``fn(session)`` on the R thread. Returns the task (for `cancel_r`). ``cancel``: an event to use as the
        task's cancellation token, for a job that watches it itself. By default a cancelled task delivers
        nothing. ``keep_on_cancel``: what the job returns is delivered even then. For two kinds of job only: one that
        returns the part it completed, marked as cancelled (validation folds / draws), and one whose finished work
        already exists outside the project (an export folder on disk) - discarding it would misreport the disk. An
        interrupted job of either kind still fails, and one cancelled while it was queued never starts."""
        return self._submit(self._r_pool, lambda: fn(self.r_session()), on_done, on_error, r=True, cancel=cancel,
                            keep_on_cancel=keep_on_cancel)

    def run_io(self, fn: Callable[[], Any], on_done: Callable[[Any], None],
               on_error: Callable[[str], None]) -> None:
        self._submit(self._io_pool, fn, on_done, on_error)

    def _set_r_busy(self, delta: int) -> None:
        was = self._r_busy > 0
        self._r_busy += delta
        if (self._r_busy > 0) != was:
            self.r_busy_changed.emit(self._r_busy > 0)

    def _set_busy(self, delta: int) -> None:
        was = self._busy > 0
        self._busy += delta
        if (self._busy > 0) != was:
            self.busy_changed.emit(self._busy > 0)

    def wait_idle(self, msecs: int = 30000) -> None:
        self._r_pool.waitForDone(msecs)
        self._io_pool.waitForDone(msecs)
