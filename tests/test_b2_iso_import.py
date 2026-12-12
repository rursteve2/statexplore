"""Beta.2 workstream ISO: BETA1-AUD-04 - a background import must not replace the open project with changes made after
the import was authorized.

Real MainWindow; the real ``import_path`` -> real ``AppState.run_io`` thread -> queued ``_imported`` completion, held by a
per-file barrier (``b2_iso_util.ImportGate``) so the completion arrives exactly after the scripted edits. Every prompt is
a real ``QMessageBox.question`` exec() answered by a scripted click. Project contents are checked in memory AND on disk
(the saved .sxp reopened). Synthetic data only."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Script, box_open, click_box, close_window, dialog_open, frame, make_window, track_imports, wait_until,
    write_data,
)
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch, fail={str(tmp_path / "BAD" / "data.xlsx")})
    warnings: list = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: warnings.append(a[1:3])))
    yield w, st, gate, warnings
    for p in list(gate.started):
        gate.release(p)
    unexpected = list(w._b2_watchdog.unexpected)
    close_window(w)
    assert not unexpected, f"unexpected prompts: {unexpected}"


def _res(title="kept analysis") -> AnalysisResult:
    return AnalysisResult(kind="t_welch", title=title, engine=EngineInfo("R", "x"), script="", status=Status.OK,
                          inputs={}, tables=[Table("T", ["a"], [[1]])])


def _a(w, st, tmp_path, dirty=False):
    a_file = write_data(tmp_path, "A", frame())
    a = Project(import_file(a_file))
    st.set_project(a)
    assert w._save_to(tmp_path / "A.sxp")
    if dirty:
        st.add_result(_res("unsaved before the import"), {})
    return a, a_file


def _edit(st, kind: str) -> None:
    """One change of the open project's complete state, through the application's own state API."""
    p = st.project
    if kind == "result":
        st.add_result(_res(), {})
    elif kind == "metadata":
        p.dataset.var("y").label = "edited label"
        st.notify_metadata_changed()
    elif kind == "search":
        from statexplore.discovery import engine
        from statexplore.discovery.space import SearchSettings

        p.searches.append(engine.create_run(p.dataset, SearchSettings(outcome="y", candidates=["x"], family="gaussian",
                                                                      strategy="main")))
        st.dirty = True
    elif kind == "plot_list":
        p.settings.setdefault("viz", {})["recent"] = [{"title": "kept plot"}]
        st.mark_plot_metadata_changed()
    elif kind == "model":
        from statexplore.analysis.models import ModelSpec

        st.add_model(ModelSpec("y", [("x",)], "gaussian", label="kept model"))
    else:
        raise AssertionError(kind)


def _has_edit(p: Project, kind: str) -> bool:
    if kind == "result":
        return any(r.title == "kept analysis" for r in p.results)
    if kind == "metadata":
        return p.dataset.var("y").label == "edited label"
    if kind == "search":
        return len(p.searches) == 1
    if kind == "plot_list":
        return (p.settings.get("viz") or {}).get("recent") == [{"title": "kept plot"}]
    if kind == "model":
        return any(m.label == "kept model" for m in p.models)
    raise AssertionError(kind)


def _start(w, gate, f, seen=None):
    w.import_path(str(f))
    gate.wait_started(f)


def _complete(w, st, gate, f, seen, script=None):
    n = len(seen)
    gate.release(f)
    if script is not None:
        script.start()
    wait_until(lambda: len(seen) > n)
    QApplication.processEvents()
    if script is not None:
        script.check()


EDITS = ["result", "metadata", "search", "plot_list", "model"]


def test_beta1_aud_04_ordinary_import_clean_start_opens_without_a_prompt(win, tmp_path):
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    asked: list = []
    _start(w, gate, b_file)
    s = Script([(box_open(), lambda: asked.append(1), "no prompt expected")], timeout=1)
    gate.release(b_file)
    wait_until(lambda: len(seen) == 1)
    QApplication.processEvents()
    assert not asked and st.project is not a and st.project.dataset.n_rows == 40 and st.dirty
    assert not s.errors


@pytest.mark.parametrize("kind", EDITS)
@pytest.mark.parametrize("answer", ["cancel", "discard", "save"])
def test_beta1_aud_04_edits_during_import_are_never_silently_discarded(win, tmp_path, kind, answer):
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    _start(w, gate, b_file)
    _edit(st, kind)                               # the user keeps working while the import runs
    assert st.dirty and st.project is a
    btn = {"cancel": QMessageBox.Cancel, "discard": QMessageBox.Discard, "save": QMessageBox.Save}[answer]
    s = Script([(box_open("Import finished"), click_box(btn), f"answer {answer}")])
    _complete(w, st, gate, b_file, seen, s)
    saved = Project.open(tmp_path / "A.sxp")
    if answer == "cancel":
        assert st.project is a and _has_edit(a, kind) and st.dirty       # kept, with its contents, still unsaved
        assert not _has_edit(saved, kind)
    elif answer == "discard":
        assert st.project is not a and st.project.dataset.n_rows == 40 and not _has_edit(saved, kind)
    else:
        assert st.project is not a and _has_edit(saved, kind)            # saved first, then replaced


@pytest.mark.parametrize("answer", ["discard_once", "edits_after_discard"])
def test_beta1_aud_04_dirty_start_authorization_covers_only_the_state_it_was_given_for(win, tmp_path, monkeypatch,
                                                                                    answer):
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path, dirty=True)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    s0 = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "discard at import start")]).start()
    _start(w, gate, b_file)
    s0.check()
    if answer == "discard_once":
        asked: list = []
        s = Script([(box_open(), lambda: asked.append(1), "no second prompt")], timeout=1).start()
        gate.release(b_file)
        wait_until(lambda: len(seen) == 1)
        QApplication.processEvents()
        assert not asked and st.project is not a          # the discard answer covers exactly the state it was given for
        s.timer.stop()
    else:
        _edit(st, "result")
        s = Script([(box_open("Import finished"), click_box(QMessageBox.Cancel), "asked again: cancel")])
        _complete(w, st, gate, b_file, seen, s)
        assert st.project is a and _has_edit(a, "result") and st.dirty


@pytest.mark.parametrize("after_save", ["nothing", "edit"])
def test_beta1_aud_04_save_in_between(win, tmp_path, after_save):
    """Edits during the import that are then SAVED lose nothing: the import opens. Edits after that save are asked
    about again."""
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    _start(w, gate, b_file)
    _edit(st, "result")
    assert w.save_project() and not st.dirty
    assert _has_edit(Project.open(tmp_path / "A.sxp"), "result")
    if after_save == "nothing":
        gate.release(b_file)
        wait_until(lambda: len(seen) == 1)
        QApplication.processEvents()
        assert st.project is not a
    else:
        _edit(st, "model")
        s = Script([(box_open("Import finished"), click_box(QMessageBox.Cancel), "asked: cancel")])
        _complete(w, st, gate, b_file, seen, s)
        assert st.project is a and _has_edit(a, "model") and _has_edit(a, "result") and st.dirty
        assert not _has_edit(Project.open(tmp_path / "A.sxp"), "model")


def test_beta1_aud_04_import_failure_leaves_the_project_unchanged(win, tmp_path):
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    bad = write_data(tmp_path, "BAD", frame())
    seen = track_imports(w)
    _start(w, gate, bad)
    _edit(st, "result")
    gate.release(bad)
    wait_until(lambda: bool(warnings))
    assert st.project is a and _has_edit(a, "result") and st.dirty and seen == []
    assert "synthetic import failure" in str(warnings[-1])


@pytest.mark.parametrize("order", ["newer_finishes_first", "older_finishes_first"])
def test_beta1_aud_04_multiple_in_flight_imports_only_the_newest_opens(win, tmp_path, order):
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    x_file = write_data(tmp_path, "X", frame(shift=100.0, seed=99))
    y_file = write_data(tmp_path, "Y", frame(shift=200.0, seed=98))
    seen = track_imports(w)
    _start(w, gate, x_file)
    _start(w, gate, y_file)                       # A still unchanged: no prompt for the second request either
    first, second = (y_file, x_file) if order == "newer_finishes_first" else (x_file, y_file)
    gate.release(first)
    wait_until(lambda: len(seen) == 1)
    gate.release(second)
    wait_until(lambda: len(seen) == 2)
    QApplication.processEvents()
    y_mean = frame(shift=200.0, seed=98)["y"].mean()
    got = st.project.dataset.analysis_frame(["y"])["y"].mean()
    assert st.project is not a and abs(got - y_mean) < 1e-9, "a stale, older import overwrote the newer selection"


def test_beta1_aud_04_a_b_a_and_project_opened_during_import(win, tmp_path):
    """A -> (open B.sxp while importing A's file again) -> the import finishes: the project the user opened meanwhile is
    replaced only after an explicit Yes; No keeps it unchanged."""
    w, st, gate, warnings = win
    a, a_file = _a(w, st, tmp_path)
    b = Project(import_file(write_data(tmp_path, "B", frame(shift=100.0, seed=99))))
    b.save(tmp_path / "B.sxp")
    seen = track_imports(w)
    _start(w, gate, a_file)
    w.open_project(str(tmp_path / "B.sxp"))
    b_open = st.project
    assert not st.dirty
    s = Script([(box_open("Import finished"), click_box(QMessageBox.No), "No: keep B")])
    _complete(w, st, gate, a_file, seen, s)
    assert st.project is b_open and not st.dirty
    _start(w, gate, a_file)
    w.open_project(str(tmp_path / "B.sxp"))
    s = Script([(box_open("Import finished"), click_box(QMessageBox.Yes), "Yes: replace")])
    _complete(w, st, gate, a_file, seen, s)
    assert st.project is not b_open and st.project.dataset.n_rows == 40


def test_beta1_aud_04_change_during_options_stage_and_during_the_renewed_question(win, tmp_path):
    """The authorization is taken BEFORE the CSV options dialog: a change made while the options dialog is open (a
    queued completion adding a result) is asked about at commit; a further change inside that question is asked again."""
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    csv = write_data(tmp_path, "C", frame(shift=100.0, seed=99), kind="csv")
    seen = track_imports(w)
    s = Script([(dialog_open(QDialog), lambda: (_edit(st, "result"), QApplication.activeModalWidget().accept()),
                 "a result arrives while the options dialog is open; OK")]).start()
    w.import_path(str(csv))
    s.check()
    gate.wait_started(csv)
    s = Script([
        (box_open("Import finished"), lambda: (_edit(st, "model"), click_box(QMessageBox.Discard)()),
         "another change inside the question, then Discard"),
        (box_open("Import finished"), click_box(QMessageBox.Cancel), "asked again: Cancel"),
    ])
    _complete(w, st, gate, csv, seen, s)
    assert st.project is a and _has_edit(a, "result") and _has_edit(a, "model") and st.dirty


def test_beta1_aud_04_close_during_import_never_opens_it(win, tmp_path):
    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    _start(w, gate, b_file)
    pending = set(st._tasks)
    assert pending, "the import must still be running when the window closes"
    w.close()
    gate.release(b_file)
    # v1.5.0 (V150-TEST-01, gui/state.py): after close -> AppState.cleanup() a late completion is dropped by the state
    # itself, so it is never delivered to the closed window (before v1.5.0 it was delivered and refused there); either
    # way the closed import never opens: wait until the import task has finished, then check nothing reached the window
    wait_until(lambda: not (pending & st._tasks))
    QApplication.processEvents()
    assert seen == [] and st.project is a


def test_beta1_aud_04_discard_keeps_the_recovery_copy_until_the_project_is_replaced(win, tmp_path):
    """A Discard answer at import start removes A's autosave recovery copy only when the import really replaces A; when
    A is kept (Cancel at the renewed question) its recovery copy is still there."""
    from statexplore.core import persistence

    w, st, gate, warnings = win
    a, _f = _a(w, st, tmp_path, dirty=True)
    copy = persistence.autosave(a, a.path, w._session)
    assert copy.exists()
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    s0 = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "discard at import start")]).start()
    _start(w, gate, b_file)
    s0.check()
    assert copy.exists(), "the recovery copy was deleted before anything replaced the project"
    _edit(st, "result")
    s = Script([(box_open("Import finished"), click_box(QMessageBox.Cancel), "keep A")])
    _complete(w, st, gate, b_file, seen, s)
    assert st.project is a and copy.exists()
    # positive control: Discard again, nothing changes meanwhile -> replaced, and only now the copy is removed
    s0 = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "discard")]).start()
    _start(w, gate, b_file)
    s0.check()
    assert copy.exists()
    gate_seen = len(seen)
    gate.release(b_file)
    wait_until(lambda: len(seen) > gate_seen)
    QApplication.processEvents()
    assert st.project is not a and not copy.exists()
