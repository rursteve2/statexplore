"""v1.7.1 workstream stop (V171-03, R170E-P3-5): Stop is honoured in every phase of an R task.

Phases: queued, session start (R starting), data preparation, request in flight, parsing after R answered, finished
with its completion not delivered yet, delivered. Contract: a run cancelled before its result is accepted never
records, binds or displays a result, the previous result stays, the message says what happened, Stop is disabled as
soon as nothing can be cancelled, and the next run succeeds. Oracle: that contract; no numbers.

No R: the process layer of rbridge.worker.RWorker is replaced (start / request / kill / stop), everything above it is
the application's own code. Every phase is reached with events, never with sleeps. tests/test_v171_stop_r.py repeats
the active-fit case with the real R engine.
"""
from __future__ import annotations

import threading
from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from statexplore.analysis.sem import parse  # noqa: E402
from statexplore.analysis.sem.binding import data_identity  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status  # noqa: E402
from statexplore.rbridge import worker as RW  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
SEM = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nB ~ A\n"
T = 20                               # seconds: a bound on a broken run, never a delay of a passing one
BEFORE_ACCEPTANCE = ["queued", "starting", "preparing", "in_flight", "parsing", "undelivered"]


class FakeR:
    """The process layer. `hold_start` / `hold_request` keep R starting / computing until released or killed."""

    def __init__(self, mp):
        self.live: set = set()
        self.starts = self.kills = 0
        self.sent: list = []
        self.hold_start = self.hold_request = False
        self.starting, self.in_flight = threading.Event(), threading.Event()
        self.freed = threading.Event()                     # the held process was killed or released
        fake = self

        class Proc:
            pid, stdin = 0, None

            def __init__(self):
                self.dead = threading.Event()

            def poll(self):
                return 1 if self.dead.is_set() else None

        def end(w):
            p, w._proc = w._proc, None
            if p is not None and p in fake.live:
                fake.live.discard(p)
                p.dead.set()
                fake.freed.set()

        def start(w):
            p = w._proc = Proc()
            fake.starts += 1
            fake.live.add(p)
            if fake.hold_start:
                fake.starting.set()
                fake.freed.wait(T)
            if p.dead.is_set():
                raise RW.REngineError("R worker exited unexpectedly.")
            w.ready_info = {"r_version": "fake"}
            w.generation += 1

        def request(w, cmd, args=None, timeout=120.0):
            if not w.alive:
                w.start()
            p = w._proc
            fake.sent.append(cmd)
            if fake.hold_request:
                fake.in_flight.set()
                fake.freed.wait(T)
            if p.dead.is_set():
                raise RW.REngineError("R worker exited unexpectedly.")
            return RW.RResponse(result=42)

        def kill(w):
            fake.kills += 1
            end(w)

        mp.setattr(RW.RWorker, "start", start)
        mp.setattr(RW.RWorker, "request", request)
        mp.setattr(RW.RWorker, "kill", kill)
        mp.setattr(RW.RWorker, "stop", end)
        mp.setattr("statexplore.gui.state.find_rscript", lambda *_a: Path(__file__))


@pytest.fixture
def fake(monkeypatch):
    return FakeR(monkeypatch)


@pytest.fixture
def state(qtbot, fake):
    from statexplore.gui.state import AppState

    st = AppState()
    yield st
    st.dirty = False
    st.cleanup()
    assert fake.live == set(), "an R process outlived the session"


class Job:
    """An R job (data preparation, one R request, parsing) that is held in the phase under test."""

    def __init__(self, phase, value="value"):
        self.phase, self.value = phase, value
        self.reached, self.go = threading.Event(), threading.Event()

    def at(self, phase):
        if phase == self.phase:
            self.reached.set()
            assert self.go.wait(T)

    def __call__(self, session, *_a, **_k):
        self.at("preparing")
        session.worker.request("run", {"script": "fit"})
        self.at("parsing")
        return self.value


def stop_in(phase, st, fake, submit, stop=None):
    """Submit `Job(phase)` through `submit(job)`, reach the phase, press Stop, let the job go on."""
    stop = stop or st.cancel_r
    job = Job(phase)
    blocker = Job("preparing") if phase == "queued" else None
    if blocker:
        st.run_r(blocker, lambda _o: None, lambda _m: None)
        assert blocker.reached.wait(T)
    fake.hold_start, fake.hold_request = phase == "starting", phase == "in_flight"
    submit(job)
    if phase == "starting":
        assert fake.starting.wait(T)
    elif phase == "in_flight":
        assert fake.in_flight.wait(T)
    elif phase in ("preparing", "parsing"):
        assert job.reached.wait(T)
    elif phase == "undelivered":
        assert st._r_pool.waitForDone(T * 1000)            # finished; its queued completion was not processed
    try:
        stop()
    finally:                                               # never leave a held thread behind a failing check
        job.go.set()
        fake.freed.set()                                   # if Stop did not reach R, the process answers normally
        if blocker:
            blocker.go.set()
    return job


def settle(qtbot, st, fake):
    qtbot.waitUntil(lambda: st._busy == 0, timeout=T * 1000)
    fake.hold_start = fake.hold_request = False


@pytest.mark.parametrize("phase", BEFORE_ACCEPTANCE)
def test_STOP_before_acceptance_discards_the_result_and_the_next_run_succeeds(qtbot, state, fake, phase):
    done, errors = [], []
    if phase != "starting":
        state.r_session()
    starts = fake.starts
    stop_in(phase, state, fake, lambda j: state.run_r(j, done.append, errors.append))
    settle(qtbot, state, fake)
    assert done == [] and len(errors) == 1, f"a run stopped while {phase} delivered {done}"
    msg = errors[0]
    assert msg.startswith("Cancelled by the user")
    assert "no result was recorded" in msg or "discarded and not recorded" in msg
    assert ("had not started" in msg) == (phase == "queued")
    assert ("had just finished" in msg) == (phase == "undelivered")
    if phase == "preparing":
        assert fake.starts == starts, "a cancelled run started R again"
        assert "run" not in fake.sent, "a cancelled run still sent its request to R"
    state.run_r(Job(None, "next"), done.append, errors.append)
    settle(qtbot, state, fake)
    assert done == ["next"] and len(errors) == 1, "the next run inherited the cancellation"
    assert len(fake.live) == 1 and not state._cancel_requested


def test_STOP_after_delivery_changes_nothing(qtbot, state, fake):
    done, errors = [], []
    state.run_r(Job(None), done.append, errors.append)
    settle(qtbot, state, fake)
    assert done == ["value"]
    state.cancel_r()
    assert fake.kills == 0 and done == ["value"] and errors == []
    state.run_r(Job(None, "next"), done.append, errors.append)
    settle(qtbot, state, fake)
    assert done == ["value", "next"] and errors == []


def test_STOP_reaches_no_run_submitted_after_it(qtbot, state, fake):
    """The cancelled run is still winding down (Python work) when the next one is submitted."""
    state.r_session()
    done, errors = [], []
    a = Job("preparing", "a")
    state.run_r(a, done.append, errors.append)
    assert a.reached.wait(T)
    state.cancel_r()
    state.run_r(Job(None, "b"), done.append, errors.append)
    a.go.set()
    settle(qtbot, state, fake)
    assert done == ["b"] and len(errors) == 1 and errors[0].startswith("Cancelled")


def test_STOP_of_one_task_leaves_the_running_one_alone(qtbot, state, fake):
    """A page's own Cancel names its task: another page's running analysis is neither killed nor discarded."""
    state.r_session()
    done, errors = [], []
    a = Job("preparing", "a")
    state.run_r(a, done.append, errors.append)
    assert a.reached.wait(T)
    try:
        b = state.run_r(Job(None, "b"), done.append, errors.append)
        state.cancel_r(b)
    finally:
        a.go.set()
    settle(qtbot, state, fake)
    assert done == ["a"] and len(errors) == 1 and "had not started" in errors[0] and fake.kills == 0


def test_STOP_twice_and_the_button_state(qtbot, state, fake):
    seen = []
    state.r_cancellable_changed.connect(seen.append)
    done, errors = [], []
    a = Job("preparing")
    state.r_session()
    state.run_r(a, done.append, errors.append)
    assert a.reached.wait(T) and seen == [True]
    state.cancel_r()
    disabled, kills = list(seen), fake.kills
    state.cancel_r()
    a.go.set()
    assert disabled == [True, False], "Stop must be disabled as soon as it took effect"
    assert fake.kills == kills
    settle(qtbot, state, fake)
    assert done == [] and len(errors) == 1 and seen == [True, False]
    state.run_r(Job(None), done.append, errors.append)
    settle(qtbot, state, fake)
    assert done == ["value"] and seen == [True, False, True, False]


def test_STOP_keeps_the_true_message_of_a_run_that_had_already_failed(qtbot, state, fake):
    done, errors = [], []

    def bad(_s):
        raise ValueError("singular information matrix")

    state.run_r(bad, done.append, errors.append)
    assert state._r_pool.waitForDone(T * 1000)
    state.cancel_r()
    settle(qtbot, state, fake)
    assert done == [] and "already failed" in errors[0] and "singular information matrix" in errors[0]


@pytest.mark.parametrize("stop_first", [True, False])
def test_CLOSE_while_a_run_prepares_never_restarts_r(qtbot, fake, stop_first):
    """Close (with or without Stop) while the job is between R requests: it must not start an unowned process."""
    from statexplore.gui.state import AppState

    st = AppState()
    st.r_session()
    a, got = Job("preparing"), []
    st.run_r(a, got.append, got.append)
    assert a.reached.wait(T)
    if stop_first:
        st.cancel_r()
    st.cleanup()
    starts = fake.starts
    a.go.set()
    assert st._r_pool.waitForDone(T * 1000)
    qtbot.wait(10)
    assert fake.starts == starts and fake.live == set() and got == []


def test_REPLACED_worker_is_never_restarted_by_the_job_that_held_it(qtbot, state, fake):
    """Changing the R path (Settings) shuts the worker down; a job still holding it must not bring it back."""
    state.r_session()
    a, got = Job("preparing"), []
    state.run_r(a, got.append, got.append)
    assert a.reached.wait(T)
    state.shutdown_r()
    a.go.set()
    settle(qtbot, state, fake)
    live = len(fake.live)
    for p in list(fake.live):                              # (red run: do not carry the orphan into the teardown)
        fake.live.discard(p)
    assert live == 0 and len(got) == 1 and got[0] != "value"


# ---- the CFA / SEM page ------------------------------------------------------------------------------------------------

@pytest.fixture
def page(qtbot, state):
    from statexplore.gui.sem.page import SemPage

    state.set_project(Project(import_file(INPUTS / "continuous.csv")))
    p = SemPage(state)
    assert p.ctl.edit_syntax(SEM)
    yield p
    p.close()


def standin(ds, model, kind="sem"):
    r = AnalysisResult(kind=kind, title="stand-in", engine=EngineInfo("R", "stand-in"), script="",
                       inputs={"analysis": "sem"}, status=Status.OK)
    r.values["sem"] = {"schema": "sx-sem-result/1", "state": "fitted", "model": model.to_dict(),
                       "model_hash": model.model_hash(), "data_identity": data_identity(ds),
                       "options": model.options.to_dict(), "sample": {"analysis_n": len(ds.raw)},
                       "blocks": {"parameters": [{"lhs": "A", "op": "=~", "rhs": "a1", "est": 1.0}]}}
    return r, {}


def fit_with(monkeypatch, job):
    from statexplore.gui.sem import controller as C

    def fit(session, ds, model, **_k):
        job(session)
        return standin(ds, model)
    monkeypatch.setattr(C.E, "fit", fit)


def good_fit(qtbot, page, monkeypatch, fake):
    fit_with(monkeypatch, Job(None))
    assert page.fit()
    settle(qtbot, page.state, fake)
    r = page.results.result
    assert page.ctl.slot.fitted.result_id == r.id and page.ctl.status().current
    return r


@pytest.mark.parametrize("phase", BEFORE_ACCEPTANCE)
def test_SEM_stopped_fit_keeps_the_previous_result_current(qtbot, page, monkeypatch, fake, phase):
    st, c = page.state, page.ctl
    prev = None
    if phase != "starting":
        prev = good_fit(qtbot, page, monkeypatch, fake)
    stored = list(c.project.results)
    after = {}

    def submit(job):
        fit_with(monkeypatch, job)
        assert page.fit() and page.btn["cancel"].isEnabled()

    def stop():
        page.btn["cancel"].click()
        after["enabled"], after["status"] = page.btn["cancel"].isEnabled(), page.status.text()

    stop_in(phase, st, fake, submit, stop)
    settle(qtbot, st, fake)
    assert c.project.results == stored, "a cancelled fit was recorded"
    assert page.results.result is prev and page.current is prev
    assert "Cancelled by the user" in page.status.text()
    assert not after["enabled"], "Cancel stays enabled after it took effect"
    assert "Stopping" in after["status"]
    if prev is not None:
        assert c.status().current and c.slot.fitted.result_id == prev.id
        assert "still current" in page.status.text()
        assert page.results.banner.text().startswith("Current result")
    assert page.btn["fit"].isEnabled() and not page.btn["cancel"].isEnabled()
    r = good_fit(qtbot, page, monkeypatch, fake)
    assert r is not prev and len(c.project.results) == len(stored) + 1


def test_SEM_stop_then_project_switch(qtbot, page, monkeypatch, fake):
    st = page.state
    st.r_session()
    old = st.project
    job = Job("preparing")
    fit_with(monkeypatch, job)
    assert page.fit() and job.reached.wait(T)
    page.btn["cancel"].click()
    new = Project(import_file(INPUTS / "continuous.csv"))
    st.set_project(new)
    job.go.set()
    settle(qtbot, st, fake)
    assert not old.results and not new.results and not page.ctl.fitting and "cancelled" in page.status.text().lower()
    assert page.ctl.edit_syntax(SEM)
    r = good_fit(qtbot, page, monkeypatch, fake)
    assert new.results == [r]


@pytest.mark.parametrize("phase", BEFORE_ACCEPTANCE)
@pytest.mark.parametrize("kind", ["invariance", "nested"])
def test_SEM_background_analyses_have_the_same_guarantee(qtbot, page, fake, kind, phase):
    st, c = page.state, page.ctl
    failed, finished, after = [], [], {}
    c.analysis_failed.connect(lambda k, m: failed.append((k, m)))
    c.analysis_finished.connect(lambda k, r: finished.append((k, r)))
    if phase != "starting":
        st.r_session()

    def run(job):
        def fn(session):
            job(session)
            return AnalysisResult(kind=f"sem_{kind}", title="x", engine=EngineInfo("R", ""), script="", inputs={}), {}
        assert c._background(kind, fn)

    def stop():
        after["before"] = page.btn["cancel"].isEnabled()
        page.btn["cancel"].click()
        c.cancel()                                         # (twice is safe)
        after["after"] = page.btn["cancel"].isEnabled()

    stop_in(phase, st, fake, run, stop)
    settle(qtbot, st, fake)
    assert finished == [] and c.project.results == [] and len(failed) == 1
    assert failed[0][0] == kind and failed[0][1].startswith("Cancelled by the user")
    assert after == {"before": True, "after": False}
    run(Job(None))
    settle(qtbot, st, fake)
    assert [k for k, _r in finished] == [kind] and len(c.project.results) == 1


def test_SEM_stopped_invariance_keeps_the_previous_table_visible(qtbot, page, fake):
    """The panel shows the cancellation AND the previous sequence, not the cancellation instead of it."""
    c, inv = page.ctl, page.invariance
    c.state.r_session()
    prev, _ = standin(c.dataset, parse(SEM), "sem_invariance")
    inv.result, inv._html = prev, "<p>previous sequence</p>"
    job = Job("preparing")
    assert c._background("invariance", job) and job.reached.wait(T)
    c.cancel()
    job.go.set()
    settle(qtbot, c.state, fake)
    assert "Cancelled by the user" in inv.out.text() and "previous sequence" in inv.out.text()


# ---- the two callers whose returned work survives a cancel (keep_on_cancel) --------------------------------------------

@pytest.mark.parametrize("route", ["panel", "stop_r"])
def test_VALIDATION_cancel_keeps_the_completed_parts_as_a_cancelled_record(qtbot, state, fake, monkeypatch, route):
    """validation_methods.md (v1.3.3): a cancelled validation keeps its completed folds / draws and is recorded as
    CANCELLED, never as complete - for the panel's Cancel and for the main window's Stop R."""
    from statexplore.gui.widgets import validation_panel as VP
    from tests.test_v136 import _ChunkSession, _runner

    s, reached, go = _ChunkSession(cost=1), threading.Event(), threading.Event()
    runner = _runner(s, modes=("holdout", "cv"))
    call = runner._call

    def held(*a, **k):
        out = call(*a, **k)                                # the first part is committed, then the cancel arrives
        reached.set()
        assert go.wait(T)
        return out
    monkeypatch.setattr(runner, "_call", held)
    ds, run = runner.ds, runner.run
    state.set_project(Project(ds))
    panel = VP.ValidationPanel(state, lambda: run, lambda: ds)
    qtbot.addWidget(panel)
    monkeypatch.setattr(VP.V, "ValidationRunner", lambda *_a, **_k: runner)
    monkeypatch.setattr(panel, "config", lambda: runner.cfg)
    before = len(run.validation_runs)
    panel.start(run=run)
    assert reached.wait(T)
    (panel.cancel if route == "panel" else state.cancel_r)()
    go.set()
    settle(qtbot, state, fake)
    assert len(run.validation_runs) == before + 1, "the completed parts were lost"
    v = run.validation_runs[-1]
    assert v["status"] == "cancelled" and v["execution"]["committed_parts"] == 1 < v["execution"]["planned_parts"]
    assert not panel._running and not panel.cancel_btn.isEnabled()


@pytest.mark.parametrize("phase", ["queued", "in_flight", "undelivered"])
def test_EXPORT_stop_reports_what_is_on_the_disk(qtbot, state, fake, monkeypatch, tmp_path, phase):
    """Studio plot export: completed before Stop took effect = reported as exported (the folder is there);
    interrupted = reported as not completed, and the destination is empty."""
    from PySide6.QtWidgets import QMessageBox
    from types import SimpleNamespace

    from statexplore.gui.pages.studio import StudioPage
    from statexplore.viz import payload as P
    from statexplore.viz import render as R
    from statexplore.viz import style as S
    from statexplore.viz import export as X

    ds = import_file(INPUTS / "continuous.csv")
    state.set_project(Project(ds))
    page = StudioPage(state)
    qtbot.addWidget(page)
    settle(qtbot, state, fake)
    page.last = {"payload": P.raw_payload(ds, P.RawSpec("means", x="group", y="a1")), "style": S.effective(),
                 "choices": [SimpleNamespace(engine="ggplot2", reason="")], "snapshot": {}}
    monkeypatch.setattr(page, "snapshot_problem", lambda: "")
    monkeypatch.setattr(QMessageBox, "information", lambda *_a, **_k: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *_a, **_k: pytest.fail("a modal error for a user cancel"))

    def render(worker, p, s, engine, folder, *, fmt, dpi, name):       # R draws a file; the export code is the real one
        folder.mkdir(parents=True)
        worker.request("run", {"script": "draw"})
        (folder / f"{name}.{fmt}").write_bytes(b"figure")
        return {"file": folder / f"{name}.{fmt}", "drawn": {}, "versions": {}, "warnings": []}
    monkeypatch.setattr(R, "render", render)
    monkeypatch.setattr(R, "verify_layers", lambda *_a: [])
    monkeypatch.setattr(X, "check_file", lambda *_a: [])
    dest = tmp_path / "dest"
    dest.mkdir()
    state.r_session()
    stop_in(phase, state, fake, lambda _job: page.start_export(dest, "png"))
    settle(qtbot, state, fake)
    left = list(dest.iterdir())
    if phase == "undelivered":
        assert len(left) == 1 and (left[0] / "manifest.json").is_file()
        assert page.status.text() == f"Exported to {left[0]}" and page.last_export["folder"] == left[0]
    else:
        assert left == [] and "Cancelled by the user" in page.status.text()
        assert "Exported to" not in page.status.text()
    assert page.start_export(dest, "png")
    settle(qtbot, state, fake)
    assert len(list(dest.iterdir())) == len(left) + 1 and page.status.text().startswith("Exported to")


def _held_validation(monkeypatch, qtbot, state):
    """(panel, run, session, reached, go): a validation whose first part is committed, then held."""
    from statexplore.gui.widgets import validation_panel as VP
    from tests.test_v136 import _ChunkSession, _runner

    s, reached, go = _ChunkSession(cost=1), threading.Event(), threading.Event()
    runner = _runner(s, modes=("holdout", "cv"))
    call = runner._call

    def held(*a, **k):
        out = call(*a, **k)
        reached.set()
        assert go.wait(T)
        return out
    monkeypatch.setattr(runner, "_call", held)
    state.set_project(Project(runner.ds))
    panel = VP.ValidationPanel(state, lambda: runner.run, lambda: runner.ds)
    qtbot.addWidget(panel)
    monkeypatch.setattr(VP.V, "ValidationRunner", lambda *_a, **_k: runner)
    monkeypatch.setattr(panel, "config", lambda: runner.cfg)
    return panel, runner.run, s, reached, go


def test_VALIDATION_own_cancel_leaves_a_queued_run_of_another_page_alone(qtbot, state, fake, monkeypatch):
    panel, run, _s, reached, go = _held_validation(monkeypatch, qtbot, state)
    panel.start(run=run)
    assert reached.wait(T)
    done, errors = [], []
    state.run_r(Job(None, "other"), done.append, errors.append)
    panel.cancel()
    go.set()
    settle(qtbot, state, fake)
    assert done == ["other"] and errors == [] and run.validation_runs[-1]["status"] == "cancelled"


def test_VALIDATION_cancel_without_an_own_run_does_nothing(qtbot, state, fake, monkeypatch):
    """Review R2-2: with nothing of its own to cancel, the panel touches no other page's run."""
    panel, _run, _s, _reached, _go = _held_validation(monkeypatch, qtbot, state)
    other, done = Job("preparing", "other"), []
    state.run_r(other, done.append, lambda m: done.append(m))
    assert other.reached.wait(T)
    text = panel.status.text()
    panel.cancel()
    other.go.set()
    settle(qtbot, state, fake)
    assert done == ["other"] and fake.kills == 0 and panel.status.text() == text


def test_VALIDATION_cancelled_while_queued_never_starts(qtbot, state, fake, monkeypatch):
    panel, run, s, reached, _go = _held_validation(monkeypatch, qtbot, state)
    other, done = Job("preparing", "other"), []
    state.run_r(other, done.append, lambda m: done.append(m))
    assert other.reached.wait(T)
    before = len(run.validation_runs)
    panel.start(run=run)
    panel.cancel()
    other.go.set()
    settle(qtbot, state, fake)
    assert s.titles == [] and not reached.is_set() and len(run.validation_runs) == before and done == ["other"]
    assert "CANCELLED" in panel.status.text() and "had not started" in panel.status.text()
    assert not panel._running and not panel.cancel_btn.isEnabled()


def test_BUILDER_own_cancel_leaves_a_queued_run_of_another_page_alone(qtbot, state, fake, monkeypatch):
    from statexplore.gui.pages import analysis_builder as AB

    state.set_project(Project(import_file(INPUTS / "continuous.csv")))
    page = AB.AnalysisBuilderPage(state)
    qtbot.addWidget(page)
    page.select_analysis("t_welch")
    for slot, name in (("dependent", "a1"), ("group", "group")):
        box = page.slot_widgets[slot].combo
        box.setCurrentIndex(box.findData(name))
    mine = Job("preparing")
    monkeypatch.setattr(AB, "run_analysis", lambda s, *_a, **_k: mine(s))
    page._run()
    assert mine.reached.wait(T)
    done, errors = [], []
    state.run_r(Job(None, "other"), done.append, errors.append)
    page._cancel()
    mine.go.set()
    settle(qtbot, state, fake)
    assert done == ["other"] and errors == [] and page.current is None
    assert "Cancelled by the user" in page.output.toPlainText()


@pytest.mark.parametrize("route", ["queued", "in_flight", "undelivered"])
def test_TEACHING_stopped_flexplot_check_concludes_nothing(qtbot, state, fake, monkeypatch, route):
    """Review F2: a check that was stopped does not say whether flexplot is installed."""
    from PySide6.QtWidgets import QMessageBox

    from statexplore.gui.pages.teaching import TeachingPage

    boxes = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **_k: boxes.append(a))
    state.set_project(Project(import_file(INPUTS / "continuous.csv")))
    page = TeachingPage(state)
    qtbot.addWidget(page)
    state.r_session()
    flex = page.backend.findData("flexplot")
    stop_in(route, state, fake, lambda _j: page.backend.setCurrentIndex(flex))
    settle(qtbot, state, fake)
    assert page.flexplot_available is None and page.backend.model().item(flex).isEnabled() and boxes == []
    assert page.backend.currentData() != "flexplot" and "was not checked" in page.output.toPlainText()
    assert "Cancelled by the user" in page.output.toPlainText()
    page.backend.setCurrentIndex(flex)                     # chosen again: checked again (the stand-in R answers yes)
    settle(qtbot, state, fake)
    assert page.flexplot_available and page.backend.currentData() == "flexplot"


# Same bytes as the evaluator's qa/ata_adapter worker (tests/test_ata_pilot.py), which is changed there first. It
# replaces run_r only around a Teaching Studio drawing, a call without options.
STAND_IN_EXCEPTIONS = {"ata_gui.py"}


def test_STAND_INS_in_the_source_accept_the_run_r_signature():
    """Review F1: the acceptance kit replaces AppState.run_r; every stand-in takes run_r's keyword options."""
    import ast
    import inspect

    from statexplore.gui.state import AppState

    options = [p for p in inspect.signature(AppState.run_r).parameters.values() if p.kind is p.KEYWORD_ONLY]
    assert options
    src, seen, bad = ROOT / "src" / "statexplore", 0, []
    for path in sorted(src.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if ".run_r =" not in text:
            continue
        tree = ast.parse(text)
        defs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Assign) and any(isinstance(t, ast.Attribute) and t.attr == "run_r"
                                                         for t in node.targets)):
                continue
            fn = node.value if isinstance(node.value, ast.Lambda) else defs[node.value.id]
            seen += 1
            if fn.args.kwarg is None and path.name not in STAND_IN_EXCEPTIONS:
                bad.append(f"{path.name}:{node.lineno}")
    assert seen >= 9 and bad == [], bad


def test_MAIN_WINDOW_stop_button_follows_what_can_be_cancelled(qtbot, fake):
    from statexplore.gui.main_window import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    st = w.state
    settle(qtbot, st, fake)
    assert not w.stop_r_btn.isEnabled()
    st.r_session()
    job, got = Job("preparing"), []
    st.run_r(job, got.append, got.append)
    assert job.reached.wait(T) and w.stop_r_btn.isEnabled()
    w.stop_r_btn.click()
    enabled, text = w.stop_r_btn.isEnabled(), w.statusBar().currentMessage()
    job.go.set()
    settle(qtbot, st, fake)
    assert not enabled and "Stopping" in text
    assert got[0].startswith("Cancelled") and not w.stop_r_btn.isEnabled()
    assert "Stopping" not in w.statusBar().currentMessage()
    st.dirty = False
    w.close()
    assert fake.live == set()
