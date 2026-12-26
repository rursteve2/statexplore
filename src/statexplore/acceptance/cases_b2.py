"""Acceptance case B2 (SX-ACC-1.4.0b2-1): the Beta.2 consolidated corrections (directive 45C.2 FINAL Rev1) after
v1.4.0-beta.1, positive and negative, executed inside the application that runs the kit (the frozen executable for a
kit run), on SYNTHETIC data the case generates deterministically (bytes pinned in `contract.GENERATED_FIXTURES`, check
B2.fixtures).

Race defects are replayed DETERMINISTICALLY (no timing race, no owner action): a per-file barrier around the import
function that the real `MainWindow.import_path` runs on the real `AppState.run_io` thread pool holds a background import;
scripted steps run from a QTimer that keeps firing inside the REAL modal `exec()` loop of the dialog under test
(QMessageBox.question, QFileDialog, CompareDialog, CsvOptionsDialog): inside the dialog the step releases the import,
waits until the queued completion has really replaced the project, and only then answers the dialog. A watchdog
rejects any dialog no step expects, so a route that asks something else fails its check instead of hanging. Worker
submissions (`AppState.run_r`) and search launches (`discovery.engine.execute`) are recorded, never silently executed;
where a real fit is the positive control the recorded request is executed explicitly on a real R session. Final
notices (QMessageBox.information / warning) are recorded instead of shown.

  BETA1-AUD-01  Analysis Builder "Compare approaches": import released inside the CompareDialog (B = other values; A's
                own file again = same values, new identity), Fit and compare after the switch: nothing submitted,
                nothing added to A or B, dirty / revision unchanged, "was not started"; a same-project data change
                inside the dialog refused; positive control without a switch = one real R comparison recorded in A; a
                comparison submitted in A and completing after the switch is not recorded.
  BETA1-AUD-02  Discovery "Large search" (a real 32-candidate space above the 1,000,000 threshold) and "New search from
                this one": Yes / No after a switch inside the question launch nothing, add nothing, the parent run is
                unchanged; positive controls launch once on A's data with A as parent.
  BETA1-AUD-03  Validation export: positive exports (consent Yes / No: exact record, search and data identity, data only
                with consent, no partial folder); a switch inside the folder dialog or the consent question writes
                nothing ("Nothing was exported"); a same-project record completing inside the dialog is not a retarget.
  BETA1-AUD-04  Background import with edits made after its authorization: an explicit renewed prompt (Cancel keeps A
                with the edits, Save writes them to A.sxp and then opens), a clean import opens without a prompt, and
                with two imports in flight only the newest opens in both completion orders.
  BETA1-AUD-06  Teaching Studio model editor: an explicit event 'No' (and a multinomial reference) of A is not carried
                into B (same / different categories) even when the editor was invalid at the switch; the fit in B models
                B's default event (generated code, recorded model, interaction = independent ML fit); positive control:
                explicit 'No' in A gives minus the 'Yes' coefficient.
  Systemic      R Console "Import resulting dataset" and Discovery candidate actions ("Refit the original" after the
                historical-view question, "Visualize Model") after a switch inside the question: nothing imported /
                fitted; positive controls import / submit once.
  BETA1-AUD-05  Multinomial bootstrap coefficient estimands: explicit UNAVAILABLE status (before the run, in the
                record, results, export manifest, status file) never zero / empty; the fresh-R replay reports it NOT
                APPLICABLE with no identity check over zero records and every supported check PASS; an altered status
                file fails its named check; a binary logistic contrast still has real per-coefficient rows.
  B2-STAT-D01   Fisher "Monte Carlo" option on a 2 x 2 table: labelled exact (R never simulates 2 x 2), p = exact
                enumeration; an r x c control is labelled Monte Carlo and agrees with the exact p within simulation
                error.
  B2-STAT-D02   Mediation bootstrap with failed draws: counted, valid-draw denominator, SD / percentile CI from matched
                draws (indices from a fresh R, own least squares), status warning and note; positive control with no
                failed draw.
  B2-STAT-D04   Survey FPC: a categorical-coded population-count column, a continuous one and sampling fractions run
                and equal an own Taylor-variance FPC calculation and a fresh-R survey reference; an FPC varying within
                a stratum, mixing fractions and counts, zero or text is refused before R with
                `survey.design.fpc_invalid`; a categorical-coded numeric weight equals the own weighted calculation.
  B2-HIST-D01   Stale temporary-file cleanup through a real Project.save: a folder and a read-only file with the temp
                name do not stop the cleaning; fresh, young and other-named files are kept.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .cases_a7 import _close, _err, _guarded, _imp, _sha, _wait
from .cases_b1 import _Counting, _dec, _q

SEED = 20261210
SHIFT_UNITS = 1_000_000          # +100 in ten-thousandths: the outcome of B is shifted by exactly 100 in the written text
CAP = "amd.validation.estimand.multinomial_coefficients"
CHECK_IDS = ["B2.fixtures",
             "B2.aud01.switch_refused", "B2.aud01.same_project_change_refused", "B2.aud01.positive_real_fit",
             "B2.aud01.delayed_dropped",
             "B2.aud02.large_switch_refused", "B2.aud02.restart_switch_refused", "B2.aud02.positive",
             "B2.aud03.positive_export", "B2.aud03.switch_refused", "B2.aud03.no_retarget",
             "B2.aud04.clean_import_opens", "B2.aud04.edit_cancel_keeps", "B2.aud04.edit_save_then_opens",
             "B2.aud04.newest_wins",
             "B2.aud06.explicit_kept", "B2.aud06.coding_cleared", "B2.aud06.fitted_event_b",
             "B2.sys.console_import", "B2.sys.discovery_candidate",
             "B2.aud05.record_status", "B2.aud05.manifest_status", "B2.aud05.replay_status",
             "B2.aud05.status_tamper_fails", "B2.aud05.binary_contrast",
             "B2.stat.d01_label", "B2.stat.d02_failed_draws", "B2.stat.d04_fpc_runs", "B2.stat.d04_fpc_refused",
             "B2.stat.d04_coded_weight",
             "B2.hist.d01_stale_cleanup"]
MEASURE_IDS: list[str] = []


# ---- deterministic synthetic data (random.Random with a string seed: stable across Python versions) -----------------------
def _iso(shift: int, coding: dict[str, str] | None = None):
    def gen(r: random.Random) -> list[str]:
        """80 rows: g (a / b), x, y = 10 + 2x + 1.5 [g = b] + e (+ shift), binary resp (logit with an x:g interaction),
        3-category k. B = another stream with y + 100; C = B with resp coded hi / lo (same name, other categories)."""
        out = ["g,x,y,resp,k"]
        for i in range(80):
            g = "ab"[i % 2]
            x = _q(r.gauss(0, 1))
            xv, gb = x / 1e4, 1.0 if g == "b" else 0.0
            y = _q(10 + 2 * xv + 1.5 * gb + r.gauss(0, 1)) + shift
            eta = -0.3 + 1.2 * xv + 0.8 * gb - 1.0 * xv * gb
            resp = "Yes" if r.random() < 1 / (1 + math.exp(-eta)) else "No"
            out.append(f"{g},{_dec(x)},{_dec(y)},{(coding or {}).get(resp, resp)},k{1 + i % 3}")
        return out
    return gen


def _wide(shift: int):
    def gen(r: random.Random) -> list[str]:
        """60 rows, y and 32 continuous candidates: with the default limit of 6 predictors per model the main-effects
        space has 1,149,016 candidate models (> the 1,000,000 'Large search' threshold)."""
        out = ["y," + ",".join(f"x{j:02d}" for j in range(1, WIDE + 1))]
        for _ in range(60):
            xs = [_q(r.gauss(0, 1)) for _ in range(WIDE)]
            y = _q(1 + 0.5 * xs[0] / 1e4 + r.gauss(0, 1)) + shift
            out.append(_dec(y) + "," + ",".join(_dec(v) for v in xs))
        return out
    return gen


def _val(r: random.Random) -> list[str]:
    """300 rows: 3 unordered classes y (1, 2, 3) on x and g, a binary yb on the same predictors, noise z."""
    out = ["y,yb,x,g,z"]
    for _ in range(300):
        x, g, z = _q(r.gauss(0, 1)), r.randrange(2), _q(r.gauss(0, 1))
        xv = x / 1e4
        p = [1.0, math.exp(0.3 + 0.9 * xv), math.exp(-0.2 + 0.8 * g)]
        u, acc, y = r.random() * sum(p), 0.0, 3
        for k, pk in enumerate(p):
            acc += pk
            if u < acc:
                y = k + 1
                break
        yb = int(r.random() < 1 / (1 + math.exp(-(0.2 + 0.9 * xv + 0.5 * g))))
        out.append(f"{y},{yb},{_dec(x)},{g},{_dec(z)}")
    return out


WIDE = 32
MED_ONES = (2, 9, 15)


def _med(r: random.Random) -> list[str]:
    """20 rows: xb binary with exactly 3 ones (a resample without a one makes X constant: a failed draw), xc
    continuous, m and y."""
    out = ["xb,xc,m,y"]
    for i in range(20):
        xb = 1 if i in MED_ONES else 0
        xc = _q(r.gauss(0, 1))
        m = _q(0.6 * xc / 1e4 + 0.8 * xb + r.gauss(0, 1))
        y = _q(0.5 * m / 1e4 + 0.2 * xc / 1e4 + r.gauss(0, 1))
        out.append(f"{xb},{_dec(xc)},{_dec(m)},{_dec(y)}")
    return out


FISHER2 = [[2, 1], [0, 3]]
FISHER3 = [[3, 1, 0], [1, 3, 1], [0, 2, 4]]


def _table(tab: list[list[int]]):
    def gen(r: random.Random) -> list[str]:
        out = ["r,c"]
        for i, row in enumerate(tab):
            for j, n in enumerate(row):
                out += [f"r{i + 1},c{j + 1}"] * n
        return out
    return gen


def _survey(r: random.Random) -> list[str]:
    """3 strata x 4 sampled PSUs x 8 rows: weights, y, population counts N20 = 20 PSUs per stratum (constant: imports
    as a categorical-coded column), sampling fractions Nfrac = 0.2, and invalid declarations (varying within a stratum,
    fractions mixed with counts, zero); w3 = a numeric weight with two values."""
    out = ["stratum,psu,weight,y,N20,Nfrac,Nvary,Nmix,Nzero,w3"]
    for h in range(1, 4):
        for j in range(4):
            psu = (h - 1) * 4 + j + 1
            ue = r.gauss(0, 0.6)
            for k in range(8):
                w = _q(1.5 + h + r.random())
                y = _q(5 + 0.5 * h + ue + r.gauss(0, 1))
                out.append(f"{h},{psu},{_dec(w)},{_dec(y)},20,0.2,{20 if psu % 2 == 0 else 30},"
                           f"{'0.2' if h == 1 else '20'},{0 if h == 1 else 20},{'1.0' if (psu * 8 + k) % 3 == 0 else '2.5'}")
    return out


GENERATORS: dict[str, Callable[[random.Random], list[str]]] = {
    "b2_iso_a.csv": _iso(0), "b2_iso_b.csv": _iso(SHIFT_UNITS), "b2_iso_c.csv": _iso(SHIFT_UNITS, {"Yes": "hi", "No": "lo"}),
    "b2_wide_a.csv": _wide(0), "b2_wide_b.csv": _wide(SHIFT_UNITS), "b2_val.csv": _val, "b2_med.csv": _med,
    "b2_fisher2.csv": _table(FISHER2), "b2_fisher3.csv": _table(FISHER3), "b2_survey.csv": _survey}
_STREAM = {"b2_iso_c.csv": "b2_iso_b.csv"}         # C = B with the binary outcome's categories renamed


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in GENERATORS.items():
        p = folder / name
        p.write_bytes(("\n".join(fn(random.Random(f"{SEED}:{_STREAM.get(name, name)}"))) + "\n").encode("ascii"))
        out[name] = p
    return out


def fixtures(ctx) -> dict[str, Path]:
    from . import contract

    files = write_fixtures(ctx.dir("data"))
    ctx.check("B2.fixtures", "generated synthetic fixtures equal the pinned SHA-256",
              {n: contract.GENERATED_FIXTURES.get(n) for n in GENERATORS}, {n: _sha(p) for n, p in files.items()})
    return files


def _rows(path: Path) -> list[dict[str, str]]:
    lines = Path(path).read_text(encoding="ascii").splitlines()
    head = lines[0].split(",")
    return [dict(zip(head, ln.split(","))) for ln in lines[1:]]


def _mean(path: Path, col: str) -> float:
    v = [float(r[col]) for r in _rows(path)]
    return math.fsum(v) / len(v)


ISO_MEASURES = {"g": "nominal", "x": "continuous", "y": "continuous", "resp": "nominal", "k": "nominal"}


def case_b2(ctx) -> None:
    """The Beta.2 corrections (see the module text)."""
    from ..analysis.session import RSession

    files = fixtures(ctx)
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))
        _gui(ctx, files, ses)
        _aud05(ctx, ses, files)
        _stat(ctx, ses, files)
        _hist(ctx, files)
    finally:
        w.stop()


# ==== deterministic GUI harness ==============================================================================================
def _timeout() -> float:
    try:
        return float(os.environ.get("SX_B2_STEP_TIMEOUT", "45"))
    except ValueError:
        return 45.0


class _Gate:
    """Per-request barrier around the import function the real `MainWindow.import_path` runs on the real `run_io` thread
    pool: each started import blocks its worker thread until the case releases that file (a release opens the barriers
    of the imports of that file started so far; a later import of the same file waits again). Restored by `restore`."""

    def __init__(self):
        from ..gui import main_window as MW

        self._mod, self._real = MW, MW.import_file
        self._pending: dict[str, list[threading.Event]] = {}
        self.started: list[str] = []
        self.finished: list[str] = []
        self._lock = threading.Lock()

        def gated(path, **kw):
            key = str(Path(path))
            ev = threading.Event()
            with self._lock:
                self._pending.setdefault(key, []).append(ev)
                self.started.append(key)
            if not ev.wait(180):
                raise RuntimeError(f"the acceptance barrier for {Path(key).name} was never released")
            out = self._real(path, **kw)
            with self._lock:
                self.finished.append(key)
            return out
        MW.import_file = gated

    def release(self, path) -> None:
        with self._lock:
            for ev in self._pending.pop(str(Path(path)), []):
                ev.set()

    def wait_started(self, app, path, timeout: float = 30) -> None:
        key = str(Path(path))
        _wait(app, lambda: bool(self._pending.get(key)), timeout, f"the import of {Path(path).name} to start")

    def restore(self) -> None:
        with self._lock:
            evs = [e for v in self._pending.values() for e in v]
            self._pending.clear()
        for e in evs:
            e.set()
        self._mod.import_file = self._real


class _Script:
    """Scripted steps (condition, action, label), each run from a QTimer that keeps firing inside whatever modal loop is
    running; a deadline rejects every open dialog so a broken route fails instead of hanging."""

    def __init__(self, steps, timeout: float | None = None):
        from PySide6.QtCore import QTimer

        self.steps = list(steps)
        self.log: list[str] = []
        self.errors: list[str] = []
        self.timeout = _timeout() if timeout is None else timeout
        self.timer = QTimer()
        self.timer.setInterval(10)
        self.timer.timeout.connect(self._tick)
        self._busy = False

    def start(self) -> "_Script":
        self.deadline = time.monotonic() + self.timeout
        self.timer.start()
        return self

    def _abort(self, why: str) -> None:
        from PySide6.QtWidgets import QApplication, QDialog

        self.errors.append(why)
        self.timer.stop()
        for _ in range(10):
            m = QApplication.activeModalWidget()
            if m is None:
                break
            _dismiss(m)
            QApplication.processEvents()
            if QApplication.activeModalWidget() is m:     # a native dialog closes asynchronously (its own Cancel)
                break

    def _tick(self) -> None:
        from PySide6.QtCore import QTimer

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

    def done(self) -> list[str]:
        """Wait briefly for steps that become possible once the route returned; the errors and unreached steps."""
        from PySide6.QtWidgets import QApplication

        end = time.monotonic() + 3
        while self.steps and not self.errors and time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.005)
        self.timer.stop()
        from . import native_dialogs as ND

        native = [f"native dialog {r['events'][-1].get('step') if r['events'] else 'driver'}: "
                  f"{next((e.get('error') for e in r['events'] if e.get('error')), 'not completed')}"
                  for r in ND.settle() if not r["ok"]]          # A10: every external interaction must have succeeded
        return self.errors + native + ([f"steps not reached: {[s[2] for s in self.steps]} (done: {self.log})"]
                                       if self.steps else [])

    def require(self) -> None:
        bad = self.done()
        if bad:
            raise RuntimeError("; ".join(bad))


def _modal(kind=None):
    from PySide6.QtWidgets import QApplication

    m = QApplication.activeModalWidget()
    return m if m is not None and (kind is None or isinstance(m, kind)) else None


def _box_open(text: str = ""):
    from PySide6.QtWidgets import QMessageBox

    def cond():
        b = _modal(QMessageBox)
        return b is not None and text in (b.windowTitle() + " " + b.text())
    return cond


def _click(button):
    from PySide6.QtWidgets import QMessageBox

    def act():
        b = _modal(QMessageBox)
        if b is None:
            raise RuntimeError("no message box open")
        b.button(button).click()
    return act


def _dialog_open(kind):
    return lambda: _modal(kind) is not None


def _accept_folder(path):
    def act():
        from PySide6.QtWidgets import QFileDialog

        from . import native_dialogs as ND

        dlg = _modal(QFileDialog)
        if dlg is None:
            raise RuntimeError("no file dialog open")
        Path(path).mkdir(parents=True, exist_ok=True)      # a missing folder would leave the dialog elsewhere
        # v1.5 (A10, F140-QUAL-04): a NATIVE dialog (real Windows display) is driven from a separate UI Automation
        # process, never accepted from inside its own modal loop (COMDLG32 0xC0000005); Qt's widget dialog
        # (offscreen) is accepted in-process exactly as before. The route is recorded (native_dialogs.ROUTES).
        ND.accept(dlg, kind="folder", folder=Path(path))
    return act


def _dismiss(m) -> None:
    """Reject the modal dialog `m`: a native file dialog through its own Cancel button from outside the process."""
    from PySide6.QtWidgets import QDialog, QFileDialog

    from . import native_dialogs as ND

    if isinstance(m, QFileDialog) and ND.native_active(m):
        ND.cancel(m)
    elif isinstance(m, QDialog):
        m.reject()
    else:
        m.close()


class _Watch:
    """Rejects (and records) a modal dialog that no scripted step handles within `limit` seconds."""

    def __init__(self, limit: float):
        from PySide6.QtCore import QTimer

        self.limit, self.unexpected, self._seen = limit, [], None
        self.timer = QTimer()
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _tick(self) -> None:
        from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

        m = QApplication.activeModalWidget()
        if m is None:
            self._seen = None
            return
        if self._seen is None or self._seen[0] != id(m):
            self._seen = (id(m), time.monotonic())
            return
        if time.monotonic() - self._seen[1] > self.limit:
            self.unexpected.append(m.windowTitle() + ": " + (m.text()[:200] if isinstance(m, QMessageBox) else ""))
            self._seen = None
            _dismiss(m)


class _Win:
    """One real MainWindow (real pages, real AppState, real run_io thread pool) with an isolated profile. The R warm-up
    is off (worker requests are recorded and, where a real fit is the control, executed on the case's own R session);
    final notices are recorded; questions, file dialogs and dialogs stay real."""

    def __init__(self, ctx, name: str):
        from ..core import profile

        if not os.environ.get("QT_QPA_PLATFORM"):
            from PySide6.QtWidgets import QApplication

            if QApplication.instance() is None:
                os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QMessageBox

        from ..gui.main_window import MainWindow
        from ..gui.state import AppState

        self.app = QApplication.instance() or QApplication([])
        self.old_profile = os.environ.get(profile.PROFILE_ENV)
        profile.set_profile_dir(ctx.dir(f"profile_{name}"))
        self.notes: list[tuple[str, str]] = []
        self._saved = {k: QMessageBox.__dict__.get(k) for k in ("information", "warning")}
        def note(kind):
            def f(*a, **kw):
                self.notes.append((kind, str(a[2]) if len(a) > 2 else str(kw.get("text", ""))))
                return QMessageBox.Ok
            return staticmethod(f)
        for k in self._saved:
            setattr(QMessageBox, k, note(k))
        warm = MainWindow.__dict__.get("_warm_up_r")
        MainWindow._warm_up_r = lambda self_: None          # bound into the start-up timer now; restored at once
        try:
            self.w = MainWindow(AppState())
        finally:
            MainWindow._warm_up_r = warm
        self.w.resize(1536, 864)
        self.w.show()
        QTest.qWaitForWindowExposed(self.w, 5000)
        self.st = self.w.state
        self.errors: list[str] = []                     # exceptions raised in slots (Qt hands them to sys.excepthook)
        self._hook = sys.excepthook
        sys.excepthook = lambda t, v, tb: self.errors.append(f"{t.__name__}: {v}")
        self.watch = _Watch(_timeout() + 5)
        self.gate = _Gate()
        self.seen: list = []
        real = self.w._imported

        def tracked(project, *a, **k):
            self.seen.append(project)
            return real(project, *a, **k)
        self.w._imported = tracked
        self.jobs: list = []
        self.pump(0.4)

    # ---- helpers
    def pump(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def record_r(self) -> list:
        """AppState.run_r replaced by a recorder: every worker submission is recorded, never executed silently."""
        self.jobs = []
        self.st.run_r = lambda fn, done, err, **_kw: self.jobs.append((fn, done, err))
        return self.jobs

    def page(self, name: str):
        from ..gui.main_window import SECTIONS

        self.w.sidebar.setCurrentRow(SECTIONS.index(name))
        self.app.processEvents()
        return self.w.pages[name]

    def rev(self):
        return getattr(self.st, "revision", None)

    def start_import(self, path: Path) -> None:
        """The real File > Import route for a CSV: the options dialog (real exec(), accepted with its defaults), then the
        background import - held at the barrier."""
        from ..gui.main_window import CsvOptionsDialog

        s = _Script([(_dialog_open(CsvOptionsDialog), lambda: _modal(CsvOptionsDialog).accept(), "CSV options OK")])
        s.start()
        self.w.import_path(str(path))
        s.require()
        self.gate.wait_started(self.app, path)

    def switch(self, path: Path) -> None:
        """A complete, unheld switch by background import (the project is clean: no prompt)."""
        n = len(self.seen)
        self.st.dirty = False
        self.start_import(path)
        self.gate.release(path)
        _wait(self.app, lambda: len(self.seen) > n, 60, "the import to complete")
        self.pump()

    def switched(self, old):
        n = len(self.seen)
        return lambda: len(self.seen) > n and self.st.project is not old

    def close(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        from ..core import profile

        try:
            self.watch.timer.stop()
            self.gate.restore()
            try:
                del self.st.run_r
            except AttributeError:
                pass
            self.st.dirty = False
            try:
                self.w.pages["R Console"].shutdown()
            except Exception:       # noqa: BLE001 - cleanup only
                pass
            try:
                self.w.pages["Visualization Studio"].cleanup()
            except Exception:       # noqa: BLE001
                pass
            self.w.close()
            self.st.wait_idle(10000)
            self.st.shutdown_r()
            self.w.deleteLater()
            self.app.processEvents()
        finally:
            sys.excepthook = self._hook
            for k, v in self._saved.items():
                if v is not None:
                    setattr(QMessageBox, k, v)
                else:
                    try:
                        delattr(QMessageBox, k)
                    except AttributeError:
                        pass
            if self.old_profile is None:
                os.environ.pop(profile.PROFILE_ENV, None)
            else:
                os.environ[profile.PROFILE_ENV] = self.old_profile


class _WindowChecks:
    """BETA2-AUD-07: the checks of one window are held until the window has closed, then recorded: PASS / FAIL as
    checked when the window saw no unexpected dialog and no unhandled application error, otherwise every one of them is
    a FAIL that names those problems (same check ids, each recorded once). Everything else is the case's own ctx."""

    def __init__(self, ctx):
        self._ctx, self.pending = ctx, []

    def __getattr__(self, k):
        return getattr(self._ctx, k)

    def check(self, check_id, name, expected, actual, *, ok=None, **kw) -> bool:
        import numpy as np

        if ok is None:
            ok = expected == actual
        ok = isinstance(ok, (bool, np.bool_)) and bool(ok)      # as Ctx.check: only a real True passes
        self.pending.append((check_id, name, expected, actual, ok, kw))
        return ok

    def flush(self, problems: list[str]) -> None:
        for check_id, name, expected, actual, ok, kw in self.pending:
            if problems:
                actual = {"checked": actual, "checked status": "PASS" if ok else "FAIL",
                          "but this window had": problems}
            self._ctx.check(check_id, name, expected, actual, ok=ok and not problems, **kw)
        self.pending = []


def _with_window(ctx, name: str, declared: list[tuple[str, str]], fn) -> None:
    """Run fn(win, check) on a fresh window; every declared check that was not recorded fails with the reason. BETA2-
    AUD-07: a dialog nobody expected (rejected by the watch) or an exception raised in the application's slots fails
    every check of the window, not only the log."""
    holder: dict[str, Any] = {}
    held = _WindowChecks(ctx)

    def body(check):
        holder["w"] = _Win(ctx, name)
        fn(holder["w"], check)
    problems: list[str] = []
    try:
        _guarded(held, declared, body)
    finally:
        try:
            if "w" in holder:
                try:
                    holder["w"].close()
                finally:
                    unexpected, errors = list(holder["w"].watch.unexpected), list(holder["w"].errors)
                    if unexpected:
                        ctx.log(f"{name}: dialogs nobody expected were rejected: {unexpected}")
                        problems.append(f"dialogs nobody expected (rejected): {unexpected}")
                    if errors:
                        ctx.log(f"{name}: unhandled errors in the application's slots: {errors}")
                        problems.append(f"unhandled errors in the application's slots: {errors}")
        finally:
            held.flush(problems)


def _fit(ses, key, roles, opts=None, d=None):
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis

    res, _ = run_analysis(ses, d, BY_KEY[key], roles, opts or {})
    if res.status.value not in ("ok", "warning"):
        raise RuntimeError(f"{key} fit failed: {res.messages}")
    return res


def _gui(ctx, files, ses) -> None:
    _with_window(ctx, "aud01", AUD01, lambda g, check: _aud01(ctx, g, files, ses, check))
    _with_window(ctx, "aud02", AUD02, lambda g, check: _aud02(ctx, g, files, check))
    sxp = {}
    _with_window(ctx, "aud03", AUD03, lambda g, check: _aud03(ctx, g, files, ses, check, sxp))
    _with_window(ctx, "aud04", AUD04, lambda g, check: _aud04(ctx, g, files, check))
    _with_window(ctx, "aud06", AUD06, lambda g, check: _aud06(ctx, g, files, ses, check))
    _with_window(ctx, "console", SYS_CONSOLE, lambda g, check: _console(ctx, g, files, check))
    _with_window(ctx, "candidate", SYS_CANDIDATE, lambda g, check: _candidate(ctx, g, files, check, sxp))


# ---- BETA1-AUD-01 -------------------------------------------------------------------------------------------------------
AUD01 = [("B2.aud01.switch_refused", "AUD-01: import completing inside the Compare dialog: nothing fitted in B"),
         ("B2.aud01.same_project_change_refused", "AUD-01: same-project data change inside the dialog refused"),
         ("B2.aud01.positive_real_fit", "AUD-01 positive control: one real comparison recorded in A"),
         ("B2.aud01.delayed_dropped", "AUD-01: a comparison completing after the switch is not recorded")]


def _aud01(ctx, g, files, ses, check) -> None:
    from ..core.project import Project
    from ..gui.widgets.compare_view import CompareDialog

    page = g.page("Analysis Builder")
    jobs = g.record_r()

    def open_a():
        jobs.clear()                                 # each scenario starts with an empty recorder
        a = Project(_imp(files["b2_iso_a.csv"], ISO_MEASURES))
        g.st.set_project(a)
        src = _fit(ses, "t_welch", {"dependent": ["y"], "group": ["g"]}, d=a.dataset)
        g.st.add_result(src, {})
        if not g.w._save_to(ctx.dir("aud01") / "A.sxp"):
            raise RuntimeError("A could not be saved")
        page._show(src, {})
        g.pump()
        if not page.compare_btn.isEnabled() or g.st.dirty:
            raise RuntimeError("precondition: A clean with a comparable result shown")
        return a, src

    def accept():
        m = _modal(CompareDialog)
        if m is None:
            raise RuntimeError("the Compare dialog is not open")
        m.run_btn.click()

    got = {}
    for label, b_file in (("B: same schema, other values", files["b2_iso_b.csv"]),
                          ("A's own file again: same values, new identity", files["b2_iso_a.csv"])):
        a, src = open_a()
        g.start_import(b_file)
        marks: dict = {}

        def after(a=a):
            marks.update(project=g.st.project, rev=g.rev(), dirty=g.st.dirty)
            accept()
        s = _Script([(_dialog_open(CompareDialog), lambda f=b_file: g.gate.release(f), "release inside the dialog"),
                     (g.switched(a), after, "Fit and compare after the switch")]).start()
        page.compare_btn.click()                # real modal exec()
        errs = s.done()
        b = g.st.project
        got[label] = {"script": errs, "switched": b is marks.get("project") and b is not a,
                      "B rows / mean y": (b.dataset.n_rows, round(float(b.dataset.analysis_frame(["y"])["y"].mean()), 6)),
                      "submitted": len(jobs), "B results": len(b.results), "A results = [source]": a.results == [src],
                      "revision / dirty unchanged": (g.rev(), g.st.dirty) == (marks.get("rev"), marks.get("dirty")),
                      "note": "was not started" in page.status_note.text()}
        jobs.clear()
    want = {lab: {"script": [], "switched": True, "B rows / mean y": (80, round(_mean(f, "y"), 6)), "submitted": 0,
                  "B results": 0, "A results = [source]": True, "revision / dirty unchanged": True, "note": True}
            for lab, f in (("B: same schema, other values", files["b2_iso_b.csv"]),
                           ("A's own file again: same values, new identity", files["b2_iso_a.csv"]))}
    check("B2.aud01.switch_refused", "BETA1-AUD-01: a background import (real run_io thread, held by the barrier) released "
          "INSIDE the real Compare approaches dialog; 'Fit and compare' clicked after the project is B: no worker "
          "submission, nothing added to B or A, revision / dirty unchanged, 'was not started' (B = other values; and A's "
          "own file again = same values, new identity)", want, got)

    a, src = open_a()

    def change():
        g.st.project.dataset.var("y").label = "relabelled in the dialog"
        g.st.notify_metadata_changed()
    s = _Script([(_dialog_open(CompareDialog), change, "same-project metadata change"),
                 (lambda: g.st.project.dataset.var("y").label == "relabelled in the dialog", accept, "accept")]).start()
    page.compare_btn.click()
    errs = s.done()
    check("B2.aud01.same_project_change_refused", "BETA1-AUD-01: a same-project data / metadata change inside the dialog "
          "makes the request stale: nothing submitted or added, 'was not started'", ([], 0, True, True),
          (errs, len(jobs), a.results == [src], "was not started" in page.status_note.text()))

    a, src = open_a()
    s = _Script([(_dialog_open(CompareDialog), accept, "accept without a switch")]).start()
    page.compare_btn.click()
    errs = s.done()
    n_sub = len(jobs)
    fn, done, _err_ = jobs.pop() if jobs else (None, None, None)
    out = fn(ses) if fn else []
    if done:
        done(out)
    g.pump()
    cmp_ = a.results[-1] if a.results else None
    fitted = [r for r, _ in out[:-1]] if out else []
    check("B2.aud01.positive_real_fit", "BETA1-AUD-01 positive control (no switch): the comparison is submitted ONCE, run "
          "on A's data in real R and recorded in A (source first, every approach + the comparison, n = 80)",
          ([], 1, True, True, "approach_comparison", True, True),
          (errs, n_sub, bool(out), a.results[:1] == [src] and len(a.results) == 1 + len(out),
           getattr(cmp_, "kind", None), bool(fitted) and all(r.n_used == 80 for r in fitted
                                                              if r.status.value in ("ok", "warning")), g.st.dirty),
          kind="app+R", evidence=f"approaches {[r.kind for r in fitted]}")

    a, src = open_a()
    s = _Script([(_dialog_open(CompareDialog), accept, "accept")]).start()
    page.compare_btn.click()
    errs = s.done()
    held = jobs.pop() if jobs else None
    late_out = held[0](ses) if held else []           # the real A computation ...
    g.switch(files["b2_iso_b.csv"])
    b = g.st.project
    n_a = len(a.results)
    if held:
        held[1](late_out)                             # ... delivered after the switch
    g.pump()
    check("B2.aud01.delayed_dropped", "BETA1-AUD-01: a comparison submitted in A and completing (real R output) after a "
          "background import replaced A is neither recorded in B nor added to A", ([], True, True, 0, n_a),
          (errs, held is not None, b is not a, len(b.results), len(a.results)), kind="app+R")


# ---- BETA1-AUD-02 -------------------------------------------------------------------------------------------------------
AUD02 = [("B2.aud02.large_switch_refused", "AUD-02: Large search answered after a switch launches nothing"),
         ("B2.aud02.restart_switch_refused", "AUD-02: New search from this one after a switch launches nothing"),
         ("B2.aud02.positive", "AUD-02 positive controls: Large search / restart in the same project")]


def _aud02(ctx, g, files, check) -> None:
    from PySide6.QtWidgets import QMessageBox

    from ..core.project import Project
    from ..discovery import engine
    from ..discovery.space import SearchSettings

    cand = [f"x{j:02d}" for j in range(1, WIDE + 1)]
    meas = {"y": "continuous", **{c: "continuous" for c in cand}}
    executed: list = []
    real_execute = engine.execute

    def recorded(run, ds, **kw):
        executed.append((run, ds))
        return run
    engine.execute = recorded
    try:
        page = g.page("Automated Model Discovery")

        def open_a(partial=False):
            a = Project(_imp(files["b2_wide_a.csv"], meas))
            parent = None
            if partial:      # a partial search under an older identity schema: only "New search from this one"
                parent = engine.create_run(a.dataset, SearchSettings(outcome="y", candidates=["x01", "x02"],
                                                                     family="gaussian", workers=1, max_models=None,
                                                                     max_minutes=None, strategy="main"))
                parent.status = "partial"
                parent.identity_schema = parent.identity_schema - 1
                a.searches.append(parent)
            g.st.set_project(a)
            if not g.w._save_to(ctx.dir("aud02") / "A.sxp"):
                raise RuntimeError("A could not be saved")
            page.restore_form({"outcome": "y", "family": "gaussian", "candidates": list(cand), "strategy": "main"})
            if partial:
                page.run = parent
                page._show_run()
                if not page.restart_btn.isEnabled():
                    raise RuntimeError("precondition: 'New search from this one' enabled")
            g.pump()
            return a, parent

        def settled():
            """A launch runs on a thread: wait until the page is idle so a launch is counted in its own scenario."""
            g.pump(0.2)
            _wait(g.app, lambda: not page.cancel_btn.isEnabled(), 60, "the page to be idle")
            g.pump(0.1)

        def fp(run):
            return json.dumps([run.id, run.status, run.parent_id, run.rows, run.total, run.identity_schema],
                              sort_keys=True, default=str)

        a, _ = open_a()
        info = page._estimate()
        total = (info or {}).get("total", 0)
        if total < 1_000_000:
            raise RuntimeError(f"precondition: the real estimate {total} is below the Large search threshold")
        got = {}
        for label, f, ans in (("B other values, Yes", files["b2_wide_b.csv"], QMessageBox.Yes),
                              ("A's own file again, Yes", files["b2_wide_a.csv"], QMessageBox.Yes),
                              ("B other values, No", files["b2_wide_b.csv"], QMessageBox.No)):
            a, _ = open_a()
            executed.clear()
            g.start_import(f)
            marks: dict = {}

            def answer(ans=ans):
                marks.update(project=g.st.project, rev=g.rev(), dirty=g.st.dirty)
                _click(ans)()
            s = _Script([(_box_open("Large search"), lambda f=f: g.gate.release(f), "release inside 'Large search'"),
                         (g.switched(a), answer, "answer after the switch")]).start()
            page.start_btn.click()
            errs = s.done()
            settled()
            b = g.st.project
            got[label] = {"script": errs, "switched": b is marks.get("project") and b is not a, "launched": len(executed),
                          "searches A / B": (len(a.searches), len(b.searches)),
                          "revision / dirty unchanged": (g.rev(), g.st.dirty) == (marks.get("rev"), marks.get("dirty")),
                          "not started": ans == QMessageBox.No or "Not started" in page.progress_label.text()}
            executed.clear()
        check("B2.aud02.large_switch_refused", "BETA1-AUD-02: the real 'Large search' question (a real 32-candidate space "
              f"of {total:,} models) with a background import released inside it; Yes / No after the project was "
              "replaced: no search launched, none added to A or B, revision / dirty unchanged, 'Not started'",
              {k: {"script": [], "switched": True, "launched": 0, "searches A / B": (0, 0),
                   "revision / dirty unchanged": True, "not started": True} for k in got}, got,
              evidence=f"estimate {total}")

        a, parent = open_a(partial=True)
        executed.clear()
        before = fp(parent)
        g.start_import(files["b2_wide_b.csv"])
        marks = {}

        def yes_after():
            marks.update(project=g.st.project, rev=g.rev(), dirty=g.st.dirty)
            _click(QMessageBox.Yes)()
        s = _Script([(_box_open("New search from this one"), lambda: g.gate.release(files["b2_wide_b.csv"]),
                      "release inside the question"), (g.switched(a), yes_after, "Yes after the switch")]).start()
        page.restart_btn.click()
        errs = s.done()
        settled()
        b = g.st.project
        check("B2.aud02.restart_switch_refused", "BETA1-AUD-02: 'New search from this one' answered Yes after a background "
              "import replaced A inside the question: nothing launched, B has no search, A keeps exactly its parent run "
              "(unchanged fingerprint), revision / dirty unchanged",
              ([], True, 0, 0, 1, True, True),
              (errs, b is marks.get("project") and b is not a, len(executed), len(b.searches), len(a.searches),
               fp(parent) == before, (g.rev(), g.st.dirty) == (marks.get("rev"), marks.get("dirty"))))

        # positive controls: the same routes without a switch
        a, _ = open_a()
        executed.clear()
        s = _Script([(_box_open("Large search"), _click(QMessageBox.No), "No")]).start()
        page.start_btn.click()
        e1 = s.done()
        settled()
        no_branch = (len(executed), len(a.searches))
        s = _Script([(_box_open("Large search"), _click(QMessageBox.Yes), "Yes")]).start()
        page.start_btn.click()
        e2 = s.done()
        _wait(g.app, lambda: len(executed) == 1 and not page.cancel_btn.isEnabled(), 30, "the recorded launch")
        run, ds = executed[0]
        large = (ds is a.dataset, a.searches == [run], g.st.dirty, run.settings.outcome,
                 sorted(run.settings.candidates) == cand)
        a, parent = open_a(partial=True)
        executed.clear()
        before = fp(parent)
        s = _Script([(_box_open("New search from this one"), _click(QMessageBox.Yes), "Yes")]).start()
        page.restart_btn.click()
        e3 = s.done()
        _wait(g.app, lambda: len(executed) == 1 and not page.cancel_btn.isEnabled(), 30, "the recorded launch")
        new, ds = executed[0]
        restart = (ds is a.dataset, a.searches == [parent, new], new.parent_id == parent.id, new.id != parent.id,
                   fp(parent) == before)
        check("B2.aud02.positive", "BETA1-AUD-02 positive controls in the same project: Large search No adds nothing; Yes "
              "launches exactly one search on A's data, recorded in A; New search from this one launches once with A's "
              "run as parent, the parent unchanged",
              ([[], [], []], (0, 0), (True, True, True, "y", True), (True, True, True, True, True)),
              ([e1, e2, e3], no_branch, large, restart))
    finally:
        engine.execute = real_execute


# ---- BETA1-AUD-03 -------------------------------------------------------------------------------------------------------
AUD03 = [("B2.aud03.positive_export", "AUD-03 positive control: exports of the chosen record"),
         ("B2.aud03.switch_refused", "AUD-03: a switch inside the export dialogs exports nothing"),
         ("B2.aud03.no_retarget", "AUD-03: a same-project record completing inside the dialog is not a retarget")]


def _searched_project(ctx, files, ses) -> tuple[Path, str, dict]:
    """A.sxp: one complete real search of y ~ x, g with one complete fixed-model holdout validation (real R), and a
    second record of the same search (not stored) for the same-project completion."""
    from ..core.project import Project
    from ..discovery import engine
    from ..discovery import validate as V
    from ..discovery.space import SearchSettings

    a = Project(_imp(files["b2_iso_a.csv"], ISO_MEASURES))
    run = engine.create_run(a.dataset, SearchSettings(outcome="y", candidates=["x", "g"], family="gaussian", workers=1,
                                                      max_models=None, max_minutes=None, strategy="main"))
    engine.execute(run, a.dataset, workdir=ctx.dir("aud03_search"))
    if run.status != "complete":
        raise RuntimeError(f"search {run.status}")
    best = next(r for r in run.rows if r.get("status") in ("ok", "warning"))
    v = []
    for seed in (5, 6):
        cfg = V.ValidationConfig(target="rows", modes=["holdout"], seed=seed, max_fits=100_000, pipeline="fixed",
                                 candidate=int(best["idx"]))
        v.append(V.ValidationRunner(ses, a.dataset, run, cfg).execute())
    if [x["status"] for x in v] != ["complete", "complete"]:
        raise RuntimeError(f"validations {[x['status'] for x in v]}")
    run.validation_runs.append(v[0])
    a.searches.append(run)
    sxp = ctx.dir("aud03") / "A.sxp"
    a.save(sxp)
    return sxp, v[0]["validation_id"], v[1]


def _tree(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in Path(folder).rglob("*"))


def _aud03(ctx, g, files, ses, check, keep: dict) -> None:
    import copy

    from PySide6.QtWidgets import QFileDialog, QMessageBox

    sxp, v1_id, v2 = _searched_project(ctx, files, ses)
    keep["sxp"] = sxp

    def open_a():
        g.w.open_project(str(sxp))
        a = g.st.project
        page = g.page("Automated Model Discovery")
        run = a.searches[0]
        page.run = run
        page._show_run()
        panel = page.validation_panel
        if panel.current is not run.validation_runs[0] or g.st.dirty:
            raise RuntimeError("precondition: the stored validation record is shown, the project is clean")
        return a, panel, run

    def manifest(folder: Path):
        subs = [p for p in folder.iterdir() if p.is_dir()]
        if len(subs) != 1:
            return None, _tree(folder)
        return json.loads((subs[0] / "validation_manifest.json").read_text(encoding="utf-8")), _tree(folder)

    consent = _box_open("Include the data?")
    got = {}
    for include in (True, False):
        a, panel, run = open_a()
        dest = ctx.dir("aud03") / f"dest_{'yes' if include else 'no'}"
        dest.mkdir(parents=True, exist_ok=True)
        s = _Script([(_dialog_open(QFileDialog), _accept_folder(dest), "destination"),
                     (consent, _click(QMessageBox.Yes if include else QMessageBox.No), "consent")]).start()
        panel.export_btn.click()
        errs = s.done()
        man, tree = manifest(dest)
        got["data included" if include else "no data"] = {
            "script": errs, "record": (man or {}).get("validation_id") == v1_id,
            "search": (man or {}).get("search_id") == run.id,
            "data sha256": (man or {}).get("data_sha256") == run.validation_runs[0]["data_sha256"],
            "data_included": ((man or {}).get("reproduction") or {}).get("data_included"),
            "no partial folder": not any(".incomplete" in t for t in tree), "dirty": g.st.dirty}
    check("B2.aud03.positive_export", "BETA1-AUD-03 positive control: Validation Export through the real folder dialog and "
          "the real consent question writes exactly the chosen record (manifest validation / search / data identity), "
          "with the data only after Yes, no partial folder, project not marked changed",
          {k: {"script": [], "record": True, "search": True, "data sha256": True, "data_included": inc,
               "no partial folder": True, "dirty": False} for k, inc in (("data included", True), ("no data", False))},
          got, kind="app+R")

    got = {}
    for where, f in (("switch inside the folder dialog (B other values)", files["b2_iso_b.csv"]),
                     ("switch inside the consent question (A's own file again)", files["b2_iso_a.csv"])):
        a, panel, run = open_a()
        g.start_import(f)
        dest = ctx.dir("aud03") / f"dest_switch_{len(got)}"
        dest.mkdir(parents=True, exist_ok=True)
        n_notes = len(g.notes)
        marks: dict = {}

        def note():
            marks.update(project=g.st.project, rev=g.rev(), dirty=g.st.dirty)
        if "folder" in where:
            steps = [(_dialog_open(QFileDialog), lambda f=f: g.gate.release(f), "release inside the folder dialog"),
                     (g.switched(a), lambda dest=dest: (note(), _accept_folder(dest)()), "folder after the switch"),
                     (lambda: consent() or len(g.notes) > n_notes,       # the predecessor still asked: answered Yes
                      lambda: consent() and _click(QMessageBox.Yes)(), "consent Yes if asked")]
        else:
            steps = [(_dialog_open(QFileDialog), _accept_folder(dest), "destination"),
                     (consent, lambda f=f: g.gate.release(f), "release inside the consent question"),
                     (g.switched(a), lambda: (note(), _click(QMessageBox.Yes)()), "Yes after the switch")]
        s = _Script(steps).start()
        n_err = len(g.errors)
        try:
            panel.export_btn.click()
        except Exception as e:  # noqa: BLE001 - an unhandled error is a failure of this check
            g.errors.append(f"{type(e).__name__}: {e}")
        errs = s.done()
        raised = "; ".join(g.errors[n_err:])
        got[where] = {"script": errs, "raised": raised, "switched": g.st.project is marks.get("project")
                      and g.st.project is not a, "written": _tree(dest),
                      "revision / dirty unchanged": (g.rev(), g.st.dirty) == (marks.get("rev"), marks.get("dirty")),
                      "refusal shown": any("Nothing was exported" in t for _, t in g.notes[n_notes:])}
    check("B2.aud03.switch_refused", "BETA1-AUD-03: a background import released inside the folder dialog or inside the "
          "include-data question; answered after the project changed: nothing written (destination empty), no "
          "error, 'Nothing was exported', revision / dirty unchanged",
          {k: {"script": [], "raised": "", "switched": True, "written": [], "revision / dirty unchanged": True,
               "refusal shown": True} for k in got}, got)

    a, panel, run = open_a()
    chosen = panel.current
    dest = ctx.dir("aud03") / "dest_record"
    dest.mkdir(parents=True, exist_ok=True)

    def complete_other():
        panel._running = True
        panel._done(run, copy.deepcopy(v2))       # the queued completion of a same-project validation
    s = _Script([(_dialog_open(QFileDialog), complete_other, "another record of the same search completes"),
                 (lambda: panel.current is not chosen, _accept_folder(dest), "destination"),
                 (consent, _click(QMessageBox.No), "consent No")]).start()
    panel.export_btn.click()
    errs = s.done()
    man, tree = manifest(dest)
    check("B2.aud03.no_retarget", "BETA1-AUD-03: a validation of the same search completing inside the folder dialog "
          "becomes the shown record, but the export writes exactly the record chosen when Export was clicked",
          ([], 2, v2["validation_id"], v1_id), (errs, len(run.validation_runs), (panel.current or {}).get("validation_id"),
                                                (man or {}).get("validation_id")), kind="app+R",
          evidence=json.dumps(tree[:10]))


# ---- BETA1-AUD-04 -------------------------------------------------------------------------------------------------------
AUD04 = [("B2.aud04.clean_import_opens", "AUD-04 positive control: a clean import opens without a prompt"),
         ("B2.aud04.edit_cancel_keeps", "AUD-04: edits during the import, renewed prompt, Cancel keeps A"),
         ("B2.aud04.edit_save_then_opens", "AUD-04: edits during the import, renewed prompt, Save then open"),
         ("B2.aud04.newest_wins", "AUD-04: two imports in flight: only the newest opens")]


def _aud04(ctx, g, files, check) -> None:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from ..analysis.models import ModelSpec
    from ..core.project import Project
    from ..core.schema import AnalysisResult, EngineInfo, Status, Table

    def open_a():
        a = Project(_imp(files["b2_iso_a.csv"], ISO_MEASURES))
        g.st.set_project(a)
        f = ctx.dir("aud04") / "A.sxp"
        if not g.w._save_to(f) or g.st.dirty:
            raise RuntimeError("A could not be saved clean")
        return a, f

    def edit(kind):
        if kind == "result":
            g.st.add_result(AnalysisResult(kind="t_welch", title="kept analysis", engine=EngineInfo("R", "x"), script="",
                                           status=Status.OK, inputs={}, tables=[Table("T", ["a"], [[1]])]), {})
        elif kind == "model":
            g.st.add_model(ModelSpec("y", [("x",)], "gaussian", label="kept model"))
        else:
            g.st.project.dataset.var("y").label = "edited label"
            g.st.notify_metadata_changed()

    def has(p, kind):
        if kind == "result":
            return any(r.title == "kept analysis" for r in p.results)
        if kind == "model":
            return any(m.label == "kept model" for m in p.models)
        return p.dataset.var("y").label == "edited label"

    def complete(f, script=None):
        n = len(g.seen)
        g.gate.release(f)
        if script is not None:
            script.start()
        _wait(g.app, lambda: len(g.seen) > n, 60, "the import completion")
        QApplication.processEvents()
        return script.done() if script is not None else []

    b_mean = round(_mean(files["b2_iso_b.csv"], "y"), 6)
    a_mean = round(_mean(files["b2_iso_a.csv"], "y"), 6)
    ymean = lambda p: round(float(p.dataset.analysis_frame(["y"])["y"].mean()), 6)   # noqa: E731

    a, _f = open_a()
    asked: list = []
    g.start_import(files["b2_iso_b.csv"])
    s = _Script([(_box_open(), lambda: (asked.append(_modal().windowTitle()), _modal().reject()), "no prompt expected")],
                timeout=1.5)
    complete(files["b2_iso_b.csv"], s)
    check("B2.aud04.clean_import_opens", "BETA1-AUD-04 positive control: A unchanged since the import was requested: the "
          "finished import opens B without a prompt (B's 80 rows, mean y of B's file)", ([], True, 80, b_mean),
          (asked, g.st.project is not a, g.st.project.dataset.n_rows, ymean(g.st.project)))

    got = {}
    for kinds in (("result", "metadata"), ("model",)):
        a, f = open_a()
        g.start_import(files["b2_iso_b.csv"])
        for k in kinds:
            edit(k)                                    # the user keeps working while the import runs
        dirty = g.st.dirty
        errs = complete(files["b2_iso_b.csv"], _Script([(_box_open("Import finished"), _click(QMessageBox.Cancel),
                                                         "renewed prompt: Cancel")]))
        saved = Project.open(f)
        got["+".join(kinds)] = {"script": errs, "dirty after edit": dirty, "A kept": g.st.project is a,
                                "edits kept": all(has(a, k) for k in kinds), "still unsaved": g.st.dirty,
                                "A.sxp without the edits": not any(has(saved, k) for k in kinds)}
    check("B2.aud04.edit_cancel_keeps", "BETA1-AUD-04: edits made while the import runs (a result + metadata; a model) "
          "are not covered by the authorization: the completion asks again ('Import finished' Save / Discard / "
          "Cancel); Cancel keeps A with its edits, still unsaved, and B is not opened",
          {k: {"script": [], "dirty after edit": True, "A kept": True, "edits kept": True, "still unsaved": True,
               "A.sxp without the edits": True} for k in got}, got)

    a, f = open_a()
    g.start_import(files["b2_iso_b.csv"])
    edit("result")
    errs = complete(files["b2_iso_b.csv"], _Script([(_box_open("Import finished"), _click(QMessageBox.Save),
                                                     "renewed prompt: Save")]))
    saved = Project.open(f)
    check("B2.aud04.edit_save_then_opens", "BETA1-AUD-04: Save at the renewed prompt writes the edit to A.sxp (reopened "
          "from disk) and then opens B", ([], True, True, b_mean),
          (errs, has(saved, "result"), g.st.project is not a, ymean(g.st.project)))

    got = {}
    for order in ("newer finishes first", "older finishes first"):
        a, _f = open_a()
        older, newer = files["b2_iso_b.csv"], files["b2_iso_a.csv"]
        g.start_import(older)
        g.start_import(newer)                           # A unchanged: no prompt for the second request either
        n = len(g.seen)
        first, second = (newer, older) if order.startswith("newer") else (older, newer)
        g.gate.release(first)
        _wait(g.app, lambda: len(g.seen) >= n + 1, 60, "the first completion")
        g.gate.release(second)
        _wait(g.app, lambda: len(g.seen) >= n + 2, 60, "the second completion")
        g.pump(0.2)
        got[order] = (g.st.project is not a, ymean(g.st.project))
    check("B2.aud04.newest_wins", "BETA1-AUD-04: two background imports in flight (older = B, newer = A's file): in both "
          "completion orders the project open at the end is the NEWEST request (mean y of A's file), never a stale "
          "older import", {k: (True, a_mean) for k in got}, got, evidence=json.dumps({"mean_a": a_mean, "mean_b": b_mean}))


# ---- BETA1-AUD-06 -------------------------------------------------------------------------------------------------------
AUD06 = [("B2.aud06.explicit_kept", "AUD-06 positive control: explicit event 'No' fitted in A"),
         ("B2.aud06.coding_cleared", "AUD-06: event / reference coding not carried into another project"),
         ("B2.aud06.fitted_event_b", "AUD-06: the fit in B models B's default event")]
TERMS = [("x",), ("g",), ("x", "g")]


def _logit(path: Path, event: str) -> list[float]:
    """Independent ML fit (Newton-Raphson, NumPy) of [resp == event] ~ x + g + x:g, g reference 'a'."""
    import numpy as np

    rows = _rows(path)
    y = np.array([1.0 if r["resp"] == event else 0.0 for r in rows])
    x = np.array([float(r["x"]) for r in rows])
    gb = np.array([1.0 if r["g"] == "b" else 0.0 for r in rows])
    X = np.column_stack([np.ones_like(x), x, gb, x * gb])
    b = np.zeros(4)
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ b))
        step = np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]), X.T @ (y - p))
        b += step
        if np.max(np.abs(step)) < 1e-12:
            break
    return [float(v) for v in b]


def _aud06(ctx, g, files, ses, check) -> None:
    from PySide6.QtCore import Qt

    from ..analysis.models import ModelSpec
    from ..core.project import Project

    jobs = g.record_r()
    page = g.page("Teaching Studio")

    def draw():
        page.draw_btn.click()
        g.pump()
        if len(jobs) != 1:
            raise RuntimeError(f"Draw submitted {len(jobs)} requests")
        fn, done, _e = jobs.pop()
        out = fn(ses)
        done(out)
        g.pump()
        return out[0]

    def inter(res) -> float | None:
        t = next((t for t in res.tables if t.name == "Interaction coefficient(s)"), None)
        return float(t.rows[0][t.columns.index("estimate")]) if t is not None and len(t.rows) == 1 else None

    def choose(ed, outcome):
        ed.outcome.setCurrentIndex(ed.outcome.findData(outcome))
        for i in range(ed.vars.count()):
            it = ed.vars.item(i)
            if it.data(Qt.UserRole) in ("x", "g"):
                it.setCheckState(Qt.Checked)
        for i in range(ed.inters.count()):
            ed.inters.item(i).setCheckState(Qt.Checked)

    def open_a():
        a = Project(_imp(files["b2_iso_a.csv"], ISO_MEASURES))
        g.st.set_project(a)
        page.show_model(ModelSpec("resp", list(TERMS), "binomial", event="No", label="A model"))
        g.pump()
        if page.editor.model().event != "No":
            raise RuntimeError("precondition: explicit event 'No' in the editor")
        return a

    yes_a, no_a = _logit(files["b2_iso_a.csv"], "Yes"), _logit(files["b2_iso_a.csv"], "No")
    a = open_a()
    ses.worker.run("if (exists('sx_lv', envir = globalenv())) rm('sx_lv', envir = globalenv()); sx_result <- TRUE")
    res = draw()
    est = inter(res)
    check("B2.aud06.explicit_kept", "BETA1-AUD-06 positive control: an explicit, valid event 'No' in A is fitted (real "
          "Teaching Studio Draw, real R): recorded event 'No', generated code codes == \"No\", interaction = independent "
          "ML fit for 'No' = minus the 'Yes' fit (rel 1e-5)",
          (True, "No", True, True, True), (res.status.value in ("ok", "warning"), res.inputs["model"].get("event"),
                                           '== "No"' in res.script, est is not None and _close([est], [no_a[3]], 1e-5, 1e-7),
                                           abs(no_a[3] + yes_a[3]) < 1e-8),
          tol="rel 1e-5", kind="app+R", evidence=json.dumps({"app": est, "oracle_no": no_a[3], "oracle_yes": yes_a[3]}))

    got = {}
    for label, f in (("B: same categories", files["b2_iso_b.csv"]), ("C: same name, other categories",
                                                                      files["b2_iso_c.csv"])):
        a = open_a()
        page.editor.outcome.setCurrentIndex(0)                 # invalid editor model before the switch (audit case)
        invalid = _err(page.editor.model).startswith("ValueError")
        g.switch(f)
        choose(page.editor, "resp")
        m = page.editor.model()
        got[label] = {"editor invalid before switch": invalid, "switched": g.st.project is not a,
                      "event": m.event, "reference": m.reference, "origin": (m.source, m.selected_from)}
    # the multinomial reference of the editor (the editor's reference-category coding)
    a = open_a()
    ed = page.editor
    ed.set_model(ModelSpec("k", [("x",)], "multinomial", reference="k2"))
    before = getattr(ed, "_coding", None)
    g.switch(files["b2_iso_b.csv"])
    got["reference k2 of A"] = {"before": before, "after switch": getattr(ed, "_coding", "missing")}
    want = {k: {"editor invalid before switch": True, "switched": True, "event": None, "reference": None,
                "origin": ("manual", None)} for k in got if k != "reference k2 of A"}
    want["reference k2 of A"] = {"before": ("k", None, "k2"), "after switch": None}
    check("B2.aud06.coding_cleared", "BETA1-AUD-06: explicit event 'No' in A, editor made invalid ('- choose -'), a real "
          "background import replaces A (B same categories; C same outcome name, other categories); choosing the "
          "outcome again gives the DEFAULT coding (no carried event / reference / origin); a multinomial reference "
          "of A is cleared on the switch", want, got)

    a = open_a()
    page.editor.outcome.setCurrentIndex(0)
    g.switch(files["b2_iso_b.csv"])
    choose(page.editor, "resp")
    res = draw()
    cats = sorted({r["resp"] for r in _rows(files["b2_iso_b.csv"])})
    oracle = _logit(files["b2_iso_b.csv"], cats[1])
    stale = _logit(files["b2_iso_b.csv"], "No")
    est = inter(res)
    check("B2.aud06.fitted_event_b", "BETA1-AUD-06: the Teaching Studio fit in B (same categories) after the switch "
          "models B's DEFAULT event (second category, 'Yes'): recorded event null, code uses sx_lv[2] and no '== \"No\"', "
          "the interaction equals an independent ML fit for 'Yes' (rel 1e-5; the carried 'No' would give the opposite "
          "sign); recorded in B only",
          (True, None, True, True, True, 0),
          (res.status.value in ("ok", "warning"), res.inputs["model"].get("event"),
           "sx_lv[2]" in res.script and '== "No"' not in res.script, est is not None and _close([est], [oracle[3]], 1e-5,
                                                                                                1e-7),
           res in g.st.project.results, len(a.results)), tol="rel 1e-5", kind="app+R",
          evidence=json.dumps({"app": est, "oracle": oracle[3], "stale_no": stale[3], "event_category": cats[1]}))


# ---- systemic audit: R Console import, Discovery candidate actions ---------------------------------------------------------
SYS_CONSOLE = [("B2.sys.console_import", "systemic audit: R Console import after a switch refused; positive control")]
SYS_CANDIDATE = [("B2.sys.discovery_candidate", "systemic audit: Discovery candidate actions after a switch refused")]


def _console(ctx, g, files, check) -> None:
    from PySide6.QtWidgets import QMessageBox

    from ..core.project import Project

    page = g.page("R Console")

    def prepare():
        a = Project(_imp(files["b2_iso_a.csv"], ISO_MEASURES))
        g.st.set_project(a)
        g.pump()
        page.persistent.setChecked(True)
        page.editor.setPlainText("my_data$x10 <- my_data$x * 10")
        page.run_script()
        _wait(g.app, lambda: not page._busy, 180, "the console script")
        if not g.w._save_to(ctx.dir("console") / "A.sxp"):
            raise RuntimeError("A could not be saved")
        return a

    a = prepare()
    g.start_import(files["b2_iso_b.csv"])
    n = len(g.notes)
    s = _Script([(_box_open("Import resulting dataset"), lambda: g.gate.release(files["b2_iso_b.csv"]),
                  "release inside the question"), (g.switched(a), _click(QMessageBox.Yes), "Yes after the switch")]).start()
    ok = page.import_dataset()
    errs = s.done()
    b = g.st.project
    refused = {"script": errs, "imported": ok, "project is B": b is not a and b is (g.seen[-1] if g.seen else None),
               "x10 in B": "x10" in b.dataset.variables,
               "B unchanged": (b.dataset.n_rows, round(float(b.dataset.analysis_frame(["y"])["y"].mean()), 6)),
               "refusal shown": any("Nothing was imported" in t for _, t in g.notes[n:])}
    a = prepare()
    s = _Script([(_box_open("Import resulting dataset"), _click(QMessageBox.Yes), "Yes")]).start()
    ok = page.import_dataset()
    errs = s.done()
    positive = {"script": errs, "imported": ok, "x10 in the project": "x10" in g.st.project.dataset.variables}
    check("B2.sys.console_import", "systemic audit (HIGH, r_console.import_dataset): a background import released inside "
          "the real 'Import resulting dataset' question, Yes after the switch: nothing imported into B (B's own 80 rows "
          "and values), 'Nothing was imported'; positive control without a switch: the console's my_data$x10 is "
          "imported", ({"script": [], "imported": False, "project is B": True, "x10 in B": False,
                       "B unchanged": (80, round(_mean(files["b2_iso_b.csv"], "y"), 6)), "refusal shown": True},
                      {"script": [], "imported": True, "x10 in the project": True}), (refused, positive), kind="app+R")


def _candidate(ctx, g, files, check, keep: dict) -> None:
    from PySide6.QtWidgets import QMessageBox

    sxp = keep.get("sxp")
    if sxp is None:
        raise RuntimeError("the searched project of the AUD-03 step is not available")
    jobs = g.record_r()

    def open_search():
        g.w.open_project(str(sxp))
        a = g.st.project
        page = g.page("Automated Model Discovery")
        page.run = a.searches[0]
        page._show_run()
        row = next(r for r in page.run.rows if r["status"] in ("ok", "warning"))
        page._selected_row = lambda *a_, **k: row             # the candidate row the user selected
        return a, page

    got = {}
    # "Open full analysis" -> the historical-view question ("The project changed since this search") -> Refit the original
    a, page = open_search()
    a.dataset.var("y").label = "changed"
    g.st.notify_metadata_changed()
    if not g.w._save_to(ctx.dir("candidate") / "A2.sxp"):
        raise RuntimeError("A could not be saved")
    g.start_import(files["b2_iso_b.csv"])
    n = len(g.notes)

    def refit_original():
        box = _modal(QMessageBox)
        btn = next(b for b in box.buttons() if b.text().startswith("Refit the original"))
        btn.click()
    s = _Script([(_box_open("The project changed"), lambda: g.gate.release(files["b2_iso_b.csv"]),
                  "release inside the historical-view question"),
                 (g.switched(a), refit_original, "Refit the original after the switch")]).start()
    page.open_btn.click()
    errs = s.done()
    got["Open full analysis / Refit the original"] = {
        "script": errs, "submitted": len(jobs), "B results": len(g.st.project.results), "A results": len(a.results),
        "refusal shown": any("Nothing was done" in t for _, t in g.notes[n:])}
    jobs.clear()
    # "Visualize Model" -> "Create one now?" with A's own file imported again (same values, new identity)
    a, page = open_search()
    g.start_import(files["b2_iso_a.csv"])
    n = len(g.notes)
    s = _Script([(_box_open("Visualize Model"), lambda: g.gate.release(files["b2_iso_a.csv"]), "release inside"),
                 (g.switched(a), _click(QMessageBox.Yes), "Yes after the switch")]).start()
    page.viz_btn.click()
    errs = s.done()
    got["Visualize Model (A's own file again)"] = {
        "script": errs, "submitted": len(jobs), "B results": len(g.st.project.results), "A results": len(a.results),
        "refusal shown": any("Nothing was done" in t for _, t in g.notes[n:])}
    jobs.clear()
    a, page = open_search()
    page.open_btn.click()                       # current view: no question, one explicit fit requested
    g.pump()
    positive = len(jobs)
    want = {k: {"script": [], "submitted": 0, "B results": 0, "A results": 0, "refusal shown": True} for k in got}
    check("B2.sys.discovery_candidate", "systemic audit (HIGH, discovery._historical_view / candidate actions): a "
          "background import released inside the historical-view question ('Refit the original') or the Visualize "
          "Model question; answered after the switch: no candidate of A's search is fitted, added or shown in the new "
          "project ('Nothing was done'); positive control: Open full analysis on the current view submits one fit",
          (want, 1), (got, positive))


# ==== BETA1-AUD-05 =========================================================================================================
AUD05 = [("B2.aud05.record_status", "AUD-05: multinomial record states UNAVAILABLE, never zero"),
         ("B2.aud05.manifest_status", "AUD-05: export manifest / status file / no per-coefficient files"),
         ("B2.aud05.replay_status", "AUD-05: fresh-R replay reports NOT APPLICABLE, supported checks PASS"),
         ("B2.aud05.status_tamper_fails", "AUD-05: an altered status file fails its named check"),
         ("B2.aud05.binary_contrast", "AUD-05 contrast: binary logistic per-coefficient rows")]


def _aud05(ctx, ses, files) -> None:
    _guarded(ctx, AUD05, lambda check: _aud05_steps(ctx, ses, files, check))


def _replay_bundle(ctx, bundle: Path, label: str, tamper=None):
    import csv

    dst = ctx.dir("aud05_replay") / label
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(bundle, dst)
    (dst / "validation_check_results.csv").unlink(missing_ok=True)
    if tamper is not None:
        tamper(dst)
    r = subprocess.run([str(ctx.rscript), "--vanilla", "validation_reproduce.R"], cwd=dst, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=1800, env=ctx.r_env(),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    (ctx.work / "logs").mkdir(parents=True, exist_ok=True)
    (ctx.work / "logs" / f"B2_aud05_{label}.txt").write_text(
        f"exit {r.returncode}\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}", encoding="utf-8")
    f = dst / "validation_check_results.csv"
    rows = []
    if f.is_file():
        with open(f, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    return r, {x.get("check", ""): x.get("status", "") for x in rows}


def _aud05_steps(ctx, ses, files, check) -> None:   # noqa: C901 - one linear scenario
    import csv

    from ..discovery import validate as V
    from ..discovery.engine import create_run, execute
    from ..discovery.space import SearchSettings, view

    ds = _imp(files["b2_val.csv"], {"y": "nominal", "yb": "nominal", "g": "nominal", "x": "continuous",
                                    "z": "continuous"})

    def search(**kw):
        base = dict(candidates=["x", "g", "z"], workers=1, max_models=None, max_minutes=None, strategy="main")
        base.update(kw)
        run = create_run(ds, SearchSettings(**base))
        execute(run, ds, workdir=ctx.dir(f"aud05_{kw['outcome']}"))
        return run

    run = search(outcome="y", family="multinomial", reference=ds.levels("y")[-1])
    brun = search(outcome="yb", family="binomial", event=1.0)
    B = 5
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "bootstrap"], pipeline="pipeline", rule="p", B=B, seed=11,
                             holdout_fraction=0.25)
    feas = V.feasibility(ds, run, cfg)
    v = V.ValidationRunner(ses, ds, run, cfg).execute()
    vb = V.ValidationRunner(ses, ds, brun, cfg).execute()
    fitted = [b for b in v.get("bootstrap", []) if b.get("status") == "fitted"]
    tabs = {name: (cols, rows, notes) for name, cols, rows, notes in V.tables(v)}
    shown = "\n".join(str(n) for _, _, n in tabs.values()) + V.summary_text(v)
    nan_cells = [name for name, (cols, rows, _n) in tabs.items() if name.startswith("Bootstrap")
                 for row in rows for x in row if isinstance(x, float) and math.isnan(x)]
    est = tabs.get("Bootstrap coefficient estimands")
    got = {"status": v.get("status"), "fitted draws": len(fitted),
           "disclosed before the run (feasibility warning)": any(f"[{CAP}]" in w for w in feas.get("warnings", [])),
           "no zero n_coef": bool(fitted) and not any(b.get("n_coef") == 0 for b in fitted),
           "per-draw status": sorted({str(b.get("coef_status")) for b in fitted}),
           "stability status": sorted({str(r.get("estimate_status")) for r in v.get("stability", [])}),
           "record declaration": (v.get("coefficient_estimands") or {}).get("status"),
           "status table": est[1] if est else None, "no per-coefficient table": "Bootstrap estimands" not in tabs,
           "no NaN cells in Bootstrap tables": nan_cells == [], "summary states UNAVAILABLE": f"UNAVAILABLE [{CAP}]" in shown}
    check("B2.aud05.record_status", "BETA1-AUD-05: a real multinomial validation with 5 bootstrap draws: the unavailable "
          "category-specific coefficient summaries are disclosed before the run and stated in the record, per draw and "
          "per candidate (never n_coef 0, never an empty per-coefficient table or NaN sign / percentile cells)",
          {"status": "complete", "fitted draws": B, "disclosed before the run (feasibility warning)": True,
           "no zero n_coef": True, "per-draw status": ["unavailable"], "stability status": ["unavailable"],
           "record declaration": "unavailable", "status table": [["UNAVAILABLE", CAP, "recorded status", B, B]],
           "no per-coefficient table": True, "no NaN cells in Bootstrap tables": True, "summary states UNAVAILABLE": True},
          got, kind="app+R")

    folder = ctx.dir("aud05_export")
    out = V.export(v, str(folder), ds=view(ds, run.settings), include_data=True)
    bundle = Path(out[-1]).parent
    names = {p.name for p in bundle.iterdir()}
    man = json.loads((bundle / "validation_manifest.json").read_text(encoding="utf-8"))
    ce = man.get("coefficient_estimands") or {}
    ef = {e.get("file"): e for e in man.get("evidence_files", [])}
    status_rows = []
    if (bundle / "bootstrap_estimand_status.csv").is_file():
        with open(bundle / "bootstrap_estimand_status.csv", newline="", encoding="utf-8") as fh:
            status_rows = list(csv.DictReader(fh))
    check("B2.aud05.manifest_status", "BETA1-AUD-05: the export states the unavailability (manifest "
          "coefficient_estimands, required bootstrap_estimand_status.csv with 0 coefficient records), lists no "
          "per-coefficient file as applicable and writes none",
          (("unavailable", CAP, "recorded"), False, False, True,
           [{"estimand": "bootstrap coefficient estimands", "status": "unavailable", "capability": CAP,
             "fitted_draws": str(B), "draws_with_coefficients": "0", "coefficient_records": "0"}]),
          ((ce.get("status"), ce.get("capability"), ce.get("origin")),
           "bootstrap_estimands.csv" in names or "bootstrap_coefficients.csv" in names,
           bool((ef.get("bootstrap_estimands.csv") or {}).get("applicable", True)),
           bool((ef.get("bootstrap_estimand_status.csv") or {}).get("required")), status_rows), kind="app+R")

    r, by = _replay_bundle(ctx, bundle, "multinomial")
    supported = ["bootstrap draws: selected_key", "bootstrap draws: coef_status",
                 "stability (recomputed from the reproduced draws and the declared pool): freq_of_attempted",
                 "class probabilities: probability",
                 "performance (recomputed in R from the reproduced class probabilities): log_loss",
                 "performance (recomputed in R from the reproduced class probabilities): Brier_multiclass",
                 "class performance (recomputed in R from the reproduced class probabilities): recall"]
    check("B2.aud05.replay_status", "BETA1-AUD-05: the exported bundle replayed in a fresh Rscript: exit 0, no FAIL; the "
          "unavailable estimand is reported NOT APPLICABLE (never a coefficient-identity PASS over zero records), the "
          "app's declaration equals the status recomputed from the replayed draws, and the supported metrics, class "
          "probabilities, draws and stability are really replayed (PASS)",
          (0, [], "NOT APPLICABLE", "PASS", False, {c: "PASS" for c in supported}, True),
          (r.returncode, [k for k, s in by.items() if s == "FAIL"],
           by.get(f"bootstrap coefficient estimands: UNAVAILABLE [{CAP}]"),
           by.get("bootstrap coefficient-estimand status: the app's declaration equals the replayed status"),
           any(k.startswith("bootstrap coefficients: identity") for k in by), {c: by.get(c) for c in supported},
           f"UNAVAILABLE [{CAP}]" in r.stdout), kind="script-R", evidence=f"{len(by)} checks")

    def tamper(d: Path):
        f = d / "bootstrap_estimand_status.csv"
        if not f.is_file():                 # no status file to alter (the predecessor wrote none): replay unaltered
            return
        lines = f.read_text(encoding="utf-8").splitlines()
        f.write_text("\n".join([lines[0]] + [ln.replace("unavailable", "supported").replace(CAP, "") for ln in lines[1:]])
                     + "\n", encoding="utf-8")
    rt, byt = _replay_bundle(ctx, bundle, "tampered_status", tamper)
    named = "bootstrap coefficient-estimand status (recomputed from the replayed draws): status"
    check("B2.aud05.status_tamper_fails", "BETA1-AUD-05 negative control: the status file of the same bundle altered to "
          "'supported' (row count kept) fails the replay at the named status check (exit nonzero or FAIL row)",
          (True, "FAIL"), (rt.returncode != 0 or "FAIL" in byt.values(), byt.get(named)), kind="script-R",
          evidence=json.dumps({k: s for k, s in byt.items() if s == "FAIL"})[:400])

    import statistics

    bf = [b for b in vb.get("bootstrap", []) if b.get("status") == "fitted"]
    ests = vb.get("estimands") or []
    recomputed = []
    for e in ests:
        vals = [c["estimate"] for c in vb.get("coefs", []) if c.get("selected_index") == e.get("candidate_index")
                and c.get("coefficient") == e.get("coefficient")]
        recomputed.append(bool(vals) and e.get("draws_with_estimate") == len(vals)
                          and _close([e.get("estimate_median")], [statistics.median(vals)], 1e-12, 1e-15)
                          and all(math.isfinite(float(e.get(k))) for k in ("estimate_p2.5", "estimate_p97.5")))
    check("B2.aud05.binary_contrast", "BETA1-AUD-05 contrast: a binary logistic validation of the same rows still yields "
          "real per-coefficient rows (status supported, every fitted draw 'estimated' with n_coef >= 1, medians = "
          "recomputation from the stored per-draw coefficients, finite percentiles, 'Bootstrap estimands' shown)",
          ("complete", "supported", True, True, True, True),
          (vb.get("status"), (vb.get("coefficient_estimands") or {}).get("status", "supported (no declaration)"),
           bool(bf) and all(b.get("coef_status", "estimated") == "estimated" and (b.get("n_coef") or 0) >= 1 for b in bf),
           bool(ests) and all(recomputed), "Bootstrap estimands" in [n for n, *_ in V.tables(vb)],
           f"[{CAP}]" not in V.summary_text(vb)), kind="app+R", evidence=f"{len(ests)} estimands")


# ==== statistics: B2-STAT-D01 / D02 / D04 ==================================================================================
STAT = [("B2.stat.d01_label", "B2-STAT-D01: 2 x 2 Monte Carlo option labelled exact"),
        ("B2.stat.d02_failed_draws", "B2-STAT-D02: failed mediation draws counted and disclosed"),
        ("B2.stat.d04_fpc_runs", "B2-STAT-D04: FPC designs run and match the references"),
        ("B2.stat.d04_fpc_refused", "B2-STAT-D04: invalid FPC refused before R"),
        ("B2.stat.d04_coded_weight", "B2-STAT-D04: categorical-coded numeric weight")]


def _stat(ctx, ses, files) -> None:
    _guarded(ctx, STAT[:1], lambda check: _d01(ctx, ses, files, check))
    _guarded(ctx, STAT[1:2], lambda check: _d02(ctx, ses, files, check))
    _guarded(ctx, STAT[2:], lambda check: _d04(ctx, ses, files, check))


def _fisher_exact_p(tab: list[list[int]]) -> float:
    """Exact two-sided Fisher p of an r x c table by full enumeration of the tables with its margins (R's rule: sum of
    the probabilities <= the observed one x (1 + 1e-7))."""
    from math import factorial, prod

    rs, cs = [sum(r) for r in tab], [sum(c) for c in zip(*tab)]
    n = sum(rs)
    const = prod(factorial(x) for x in rs) * prod(factorial(x) for x in cs) / factorial(n)

    def prob(t):
        return const / prod(factorial(x) for row in t for x in row)

    tables: list = []

    def fill(i, colrem, acc):
        if i == len(rs) - 1:
            tables.append(acc + [list(colrem)])
            return

        def row(j, left, cur):
            if j == len(cs) - 1:
                if left <= colrem[j]:
                    yield cur + [left]
                return
            for v in range(0, min(left, colrem[j]) + 1):
                yield from row(j + 1, left - v, cur + [v])
        for r_ in row(0, rs[i], []):
            fill(i + 1, [c - v for c, v in zip(colrem, r_)], acc + [r_])
    fill(0, list(cs), [])
    p0 = prob(tab)
    return min(1.0, sum(p for p in map(prob, tables) if p <= p0 * (1 + 1e-7)))


def _d01(ctx, ses, files, check) -> None:
    got = {}
    for name, tab, test in (("2x2", FISHER2, "fisher_mc"), ("3x3", FISHER3, "fisher_mc"), ("3x3 exact", FISHER3, "fisher")):
        f = files["b2_fisher2.csv" if name == "2x2" else "b2_fisher3.csv"]
        ds = _imp(f, {"r": "nominal", "c": "nominal"})
        opts = {"test": test, **({"seed": 7} if test == "fisher_mc" else {})}
        res = _fit(ses, "assoc_table", {"row": ["r"], "col": ["c"]}, opts, d=ds)
        t = next(t for t in res.tables if t.name == "Test of independence")
        row = next(dict(zip(t.columns, r)) for r in t.rows if str(dict(zip(t.columns, r))["test"]).startswith("Fisher"))
        got[name] = (str(row["test"]), float(row["p"]))
    p2, p3 = _fisher_exact_p(FISHER2), _fisher_exact_p(FISHER3)
    se = math.sqrt(p3 * (1 - p3) / 100_000)
    ok = {"2x2 labelled exact": got["2x2"][0].startswith("Fisher's exact test (exact p") and "Monte Carlo p" not in got["2x2"][0],
          "2x2 p = exact enumeration": _close([got["2x2"][1]], [p2], 1e-10, 1e-14),
          "3x3 labelled Monte Carlo (100,000 tables, seed)": "Monte Carlo p" in got["3x3"][0] and "100,000" in got["3x3"][0],
          "3x3 exact p = enumeration": _close([got["3x3 exact"][1]], [p3], 1e-8, 1e-12),
          "3x3 Monte Carlo p within 5 SE (+1/B) of the exact p": abs(got["3x3"][1] - p3) <= 5 * se + 1e-5}
    check("B2.stat.d01_label", "B2-STAT-D01: the Fisher Monte Carlo option on a 2 x 2 table (R never simulates 2 x 2) is "
          "labelled exact and its p equals exact enumeration; an r x c control with the same option is labelled Monte "
          "Carlo (100,000 tables, seed) and agrees with the exact enumeration within simulation error, and the exact "
          "option equals enumeration", {k: True for k in ok}, ok, kind="app+R",
          evidence=json.dumps({"app": got, "exact_2x2": p2, "exact_3x3": p3}))


def _d02(ctx, ses, files, check) -> None:
    import numpy as np

    rows = _rows(files["b2_med.csv"])
    n, B, seed = len(rows), 300, 5
    r = ctx.oracle(f"set.seed({seed}); idx <- replicate({B}, sample.int({n}, replace = TRUE))\n"
                   "write.csv(idx, 'b2_med_idx.csv', row.names = FALSE)\n", "b2_med_idx")
    if r.returncode != 0:
        raise RuntimeError("fresh R index oracle failed: " + r.stderr[-500:])
    lines = (ctx.dir("oracle") / "b2_med_idx.csv").read_text(encoding="utf-8").splitlines()[1:]
    idx = np.array([[int(v) for v in ln.split(",")] for ln in lines]) - 1          # n x B

    def reference(xcol):
        X = np.array([float(x[xcol]) for x in rows])
        M = np.array([float(x["m"]) for x in rows])
        Y = np.array([float(x["y"]) for x in rows])
        ab = []
        for b in range(idx.shape[1]):
            i = idx[:, b]
            Xa = np.c_[np.ones(n), X[i]]
            if np.linalg.matrix_rank(Xa) < 2:          # X constant in the resample: lm gives NA -> a failed draw
                ab.append(np.nan)
                continue
            a_ = np.linalg.lstsq(Xa, M[i], rcond=None)[0][1]
            b_ = np.linalg.lstsq(np.c_[np.ones(n), X[i], M[i]], Y[i], rcond=None)[0][2]
            ab.append(a_ * b_)
        ab = np.array(ab)
        ok = ab[np.isfinite(ab)]
        q = np.quantile(ok, [0.025, 0.975])
        return {"lo": float(q[0]), "hi": float(q[1]), "sd": float(ok.std(ddof=1)), "valid": int(len(ok)),
                "failed": int(np.isnan(ab).sum())}

    got, want = {}, {}
    ds = _imp(files["b2_med.csv"], {"xb": "continuous", "xc": "continuous", "m": "continuous", "y": "continuous"})
    for xcol in ("xb", "xc"):
        ref = reference(xcol)
        res = _fit(ses, "mediation", {"x": [xcol], "mediator": ["m"], "dependent": ["y"]}, {"boot": B, "seed": seed},
                   d=ds)
        s = next(dict(zip(t.columns, t.rows[0])) for t in res.tables if t.name == "Summary")
        pt = next(t for t in res.tables if t.name == "Mediation paths")
        ind = next(d for d in (dict(zip(pt.columns, rw)) for rw in pt.rows) if str(d.get("path")).startswith("a*b"))
        failed_msg = any(f"{ref['failed']} of {B} bootstrap resamples failed" in m for m in res.messages)
        got[xcol] = {"failed": s.get("boot_failed"), "valid": s.get("boot_valid"),
                     "SD / CI = matched draws": _close([ind.get("se"), ind.get("ci_low"), ind.get("ci_high")],
                                                       [ref["sd"], ref["lo"], ref["hi"]], 1e-6, 1e-12),
                     "status": res.status.value,
                     "disclosed": (failed_msg and f"{ref['valid']} valid of {B} resamples" in (pt.notes or ""))
                     if ref["failed"] else not failed_msg}
        want[xcol] = {"failed": float(ref["failed"]), "valid": float(ref["valid"]), "SD / CI = matched draws": True,
                      "status": "warning" if ref["failed"] else "ok", "disclosed": True}
        if xcol == "xb" and ref["failed"] == 0:
            raise RuntimeError("the fixture must produce failed draws")
    check("B2.stat.d02_failed_draws", "B2-STAT-D02: mediation bootstrap (B = 300, seed 5) with a binary X with 3 ones in "
          "20 rows: resamples without a one fail (X constant); they are counted (boot_failed / boot_valid = matched "
          "draws: indices from a fresh R with the app's protocol, own least squares, rank check), SD and percentile CI "
          "use the valid draws (rel 1e-6), status warning with 'k of B ... failed' and 'N valid of B'; positive "
          "control with continuous X: no failed draw, status ok", want, got, tol="rel 1e-6", kind="oracle-R")


def _taylor_mean(rows: list[dict[str, str]], y: str, w: str, fpc: str | None) -> tuple[float, float]:
    """Weighted mean and its Taylor-linearised stratified with-replacement PSU variance with the first-stage FPC factor
    (1 - n_h / N_h) for population counts (fractions f_h used directly), n_h / (n_h - 1) scaling."""
    W = [float(r[w]) for r in rows]
    Y = [float(r[y]) for r in rows]
    sw = math.fsum(W)
    mu = math.fsum(a * b for a, b in zip(W, Y)) / sw
    U = [a * (b - mu) / sw for a, b in zip(W, Y)]
    var = 0.0
    for h in sorted({r["stratum"] for r in rows}):
        tot: dict[str, float] = {}
        fv = None
        for r_, u in zip(rows, U):
            if r_["stratum"] == h:
                tot[r_["psu"]] = tot.get(r_["psu"], 0.0) + u
                fv = float(r_[fpc]) if fpc else None
        nh = len(tot)
        f = 0.0 if fv is None else (nh / fv if fv > 1 else fv)
        mean_t = math.fsum(tot.values()) / nh
        var += (1 - f) * nh / (nh - 1) * math.fsum((t - mean_t) ** 2 for t in tot.values())
    return mu, math.sqrt(var)


def _d04(ctx, ses, files, check) -> None:
    from ..analysis import survey as S

    path = files["b2_survey.csv"]
    rows = _rows(path)

    def load(coded: dict[str, str]):
        return _imp(path, {"stratum": "nominal", "psu": "nominal", "weight": "continuous", "y": "continuous", **coded})

    rp = path.as_posix()
    o = ctx.oracle("library(survey)\n"
                   f"d <- read.csv('{rp}')\n"
                   "f <- function(fpc, w = 'weight') {\n"
                   "  des <- if (is.null(fpc)) svydesign(ids = ~psu, strata = ~stratum, weights = as.formula(paste0('~', w)),"
                   " nest = TRUE, data = d) else svydesign(ids = ~psu, strata = ~stratum, weights = ~weight,"
                   " fpc = as.formula(paste0('~', fpc)), nest = TRUE, data = d)\n"
                   "  m <- svymean(~y, des); c(coef(m), SE(m), degf(des)) }\n"
                   "r <- rbind(f('N20'), f('Nfrac'), f(NULL, 'w3'), f(NULL))\n"
                   "cat(sprintf('%.17g', t(r)), sep = '\\n')\n", "b2_survey_ref")
    if o.returncode != 0:
        raise RuntimeError("fresh R survey reference failed: " + o.stderr[-500:])
    vals = [float(x) for x in o.stdout.split()]
    ref = {k: vals[3 * i: 3 * i + 3] for i, k in enumerate(("N20", "Nfrac", "w3", "none"))}

    got, want = {}, {}
    for label, col, measure in (("population count, categorical-coded (the D04 case)", "N20", "nominal"),
                                ("population count, continuous", "N20", "continuous"),
                                ("sampling fraction, continuous", "Nfrac", "continuous")):
        ds = load({col: measure})
        res, _ = S.run(ses, ds, S.SurveyDesign(weight="weight", psu="psu", strata="stratum", fpc=col), "mean", ["y"],
                       None)
        m = next((dict(zip(t.columns, t.rows[0])) for t in res.tables if t.name == "Weighted means"), {})
        info = next((dict(zip(t.columns, t.rows[0])) for t in res.tables if t.name == "Survey design"), {})
        own = _taylor_mean(rows, "y", "weight", col)
        got[label] = {"status": res.status.value, "categorical-coded": ds.var(col).is_categorical,
                      "mean, SE = own Taylor FPC": _close([m.get("mean"), m.get("se")], list(own), 2e-6, 2e-9),
                      "mean, SE = fresh R survey": _close([m.get("mean"), m.get("se")], ref[col][:2], 2e-6, 2e-9),
                      "design df": info.get("design_df")}
        want[label] = {"status": "ok", "categorical-coded": measure == "nominal", "mean, SE = own Taylor FPC": True,
                       "mean, SE = fresh R survey": True, "design df": ref[col][2]}
    nofpc = _taylor_mean(rows, "y", "weight", None)
    got["control: FPC changes the SE"] = nofpc[1] > _taylor_mean(rows, "y", "weight", "N20")[1] and \
        _close([nofpc[1]], [ref["none"][1]], 2e-6, 2e-9)
    want["control: FPC changes the SE"] = True
    check("B2.stat.d04_fpc_runs", "B2-STAT-D04 / G19: a stratified PSU design with a finite population correction runs "
          "when the FPC column is categorical-coded (beta.1: 'missing value where TRUE/FALSE needed'), continuous, or a "
          "sampling fraction; mean and SE equal an own Taylor-variance FPC calculation and a fresh-R survey reference "
          "(atol 2e-9 / rtol 2e-6, the PF019 class), design df = PSUs - strata", want, got, tol="rel 2e-6 / abs 2e-9",
          kind="oracle-R", evidence=json.dumps(ref))

    got = {}
    for col, msg in (("Nvary", "varies within"), ("Nmix", "mixes sampling fractions"), ("Nzero", "<= 0")):
        ds = load({col: "continuous"})
        prox = _Counting(ses)
        try:
            S.run(prox, ds, S.SurveyDesign(weight="weight", psu="psu", strata="stratum", fpc=col), "mean", ["y"], None)
            got[col] = "accepted"
        except Exception as e:  # noqa: BLE001 - the type, text and capability are the evidence
            got[col] = (type(e).__name__, msg in str(e), getattr(e, "capability", ""), len(prox.calls))
    check("B2.stat.d04_fpc_refused", "B2-STAT-D04: an FPC that varies within a stratum, mixes sampling fractions and "
          "population counts, or is zero is refused before R (no worker request) with the stable capability "
          "survey.design.fpc_invalid", {c: ("SurveyInputError", True, "survey.design.fpc_invalid", 0) for c in got},
          got)

    ds = load({"w3": "nominal"})
    res, _ = S.run(ses, ds, S.SurveyDesign(weight="w3", psu="psu", strata="stratum"), "mean", ["y"], None)
    m = next((dict(zip(t.columns, t.rows[0])) for t in res.tables if t.name == "Weighted means"), {})
    own = _taylor_mean(rows, "y", "w3", None)
    check("B2.stat.d04_coded_weight", "B2-STAT-D04: a numeric weight with two values imported as categorical-coded is "
          "used as its numbers (status ok; mean and SE = own weighted Taylor calculation and fresh-R survey)",
          ("ok", True, True, True), (res.status.value, ds.var("w3").is_categorical,
                                     _close([m.get("mean"), m.get("se")], list(own), 2e-6, 2e-9),
                                     _close([m.get("mean"), m.get("se")], ref["w3"][:2], 2e-6, 2e-9)),
          tol="rel 2e-6 / abs 2e-9", kind="oracle-R")


# ==== B2-HIST-D01 ==========================================================================================================
HIST = [("B2.hist.d01_stale_cleanup", "B2-HIST-D01: stale temp cleanup continues past undeletable entries")]


def _hist(ctx, files) -> None:
    _guarded(ctx, HIST, lambda check: _hist_steps(ctx, files, check))


def _hist_steps(ctx, files, check) -> None:
    from ..core.project import Project

    base = ctx.dir("hist")
    proj, other = base / "proj", base / "other"
    for d in (proj, other):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)

    def age(p: Path, hours: float) -> None:
        t = time.time() - hours * 3600
        os.utime(p, (t, t))
    blocker = proj / "tmp000.sxp.tmp"           # a FOLDER with the temp name (listed first): unlink() raises
    blocker.mkdir()
    (blocker / "inside.txt").write_bytes(b"x")
    age(blocker, 30)
    locked = proj / "tmp111.sxp.tmp"            # a read-only stale temp: unlink() raises on Windows
    locked.write_bytes(b"partial")
    age(locked, 30)
    os.chmod(locked, stat.S_IREAD)
    stale = [proj / f"tmp{i}zz.sxp.tmp" for i in range(2, 6)]
    keep = {"fresh (in-progress save)": (proj / "tmpfresh.sxp.tmp", 0), "23.5 h old": (proj / "tmpyoung.sxp.tmp", 23.5),
            "not our prefix": (proj / "mytmp.sxp.tmp", 30), "other suffix": (proj / "tmpq.sxp.tmp.keep", 30),
            "user data": (proj / "data.tmp", 30), "a project name": (proj / "tmpq.sxp", 30),
            "other folder": (other / "tmpold.sxp.tmp", 30)}
    for s in stale:
        s.write_bytes(b"partial sqlite bytes")
        age(s, 30)
    for p, h in keep.values():
        p.write_bytes(b"partial sqlite bytes")
        age(p, h)
    p = Project(_imp(files["b2_iso_a.csv"], ISO_MEASURES))
    raised = _err(lambda: p.save(proj / "p.sxp", backups=2))
    try:
        got = {"save": raised or "ok", "saved file": (proj / "p.sxp").is_file(),
               "stale removed": [s.name for s in stale if s.exists()],
               "kept": {k: v[0].exists() for k, v in keep.items()},
               "folder / read-only left alone": (blocker.is_dir() and (blocker / "inside.txt").exists(), locked.exists())}
    finally:
        try:
            os.chmod(locked, stat.S_IREAD | stat.S_IWRITE)
        except OSError:
            pass
    check("B2.hist.d01_stale_cleanup", "B2-HIST-D01 (AUD4B-12(b)): through a real Project.save, every stale 'tmp*.sxp.tmp' "
          "temp older than 24 h is removed although a FOLDER with that name and a READ-ONLY stale temp cannot be "
          "(beta.1 stopped at the first such entry); both are left alone without an error, and fresh, 23.5 h old, "
          "other-named and other-folder files are kept",
          {"save": "ok", "saved file": True, "stale removed": [], "kept": {k: True for k in keep},
           "folder / read-only left alone": (True, True)}, got)
