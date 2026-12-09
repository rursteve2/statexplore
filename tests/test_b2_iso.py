"""Beta.2 workstream ISO: BETA1-AUD-01 (Analysis Builder "Compare approaches" across a background import completing inside
the modal dialog) and the systemic modal / async identity audit paths of the Analysis Builder.

Every check uses the REAL ``MainWindow`` with its real pages, the real ``MainWindow.import_path`` -> ``AppState.run_io``
thread pool -> queued ``_imported`` completion, and a REAL ``QDialog.exec()`` loop. The completion is released by a
per-file barrier (``b2_iso_util.ImportGate``) from a QTimer step running inside the modal loop: deterministic, no timing
race. Worker submissions (``run_r``) are recorded, so "no fit submitted" is asserted directly. Synthetic data only."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Recorder, Script, close_window, dialog_open, frame, make_window, track_imports, wait_until, write_data,
)
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _welch(title: str = "Welch A") -> AnalysisResult:
    return AnalysisResult(kind="t_welch", title=title, engine=EngineInfo("R", "x"), script="", status=Status.OK,
                          inputs={"variables": {"dependent": [{"name": "y"}], "group": [{"name": "g"}]},
                                  "options": {"alternative": "two.sided", "conf": 0.95}},
                          tables=[Table("T", ["a"], [[1]])], n_used=40)


def _open_a(w, st, tmp_path, df=None):
    """Project A, saved and clean, with one comparable result shown in the Analysis Builder."""
    a_file = write_data(tmp_path, "A", frame() if df is None else df)
    a = Project(import_file(a_file))
    st.set_project(a)
    src = _welch()
    st.add_result(src, {})
    assert w._save_to(tmp_path / "A.sxp")
    page = w.pages["Analysis Builder"]
    page._show(src, {})
    assert page.compare_btn.isEnabled() and not st.dirty
    return a, a_file, src, page


def _compare_dialog():
    from statexplore.gui.widgets.compare_view import CompareDialog

    return dialog_open(CompareDialog)


def _fit_and_compare():
    m = QApplication.activeModalWidget()
    assert m is not None and m.windowTitle().startswith("Compare approaches")
    m.run_btn.click()


def _cancel_dialog():
    QApplication.activeModalWidget().reject()


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch)
    yield w, st, gate
    for p in list(gate.started):
        gate.release(p)
    close_window(w)


# B = same schema, different values (+100, other seed); B2 = A's own file imported again (A -> B -> A: same values,
# new identity); C = same name in another folder with the same values as A
@pytest.mark.parametrize("variant", ["same_schema_different_values", "reimport_same_file_new_identity",
                                     "same_name_same_values_other_folder"])
def test_beta1_aud_01_import_completing_inside_compare_dialog_never_fits_on_new_project(win, tmp_path, variant):
    w, st, gate = win
    rec = Recorder(st)
    a, a_file, src, page = _open_a(w, st, tmp_path)
    if variant == "same_schema_different_values":
        b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    elif variant == "reimport_same_file_new_identity":
        b_file = a_file
    else:
        b_file = write_data(tmp_path, "C", frame())
    seen = track_imports(w)
    w.import_path(str(b_file))                  # A is saved and unchanged: no prompt; the import runs in the background
    gate.wait_started(b_file)
    marks: dict = {}

    def after_switch():
        marks["project"], marks["rev"], marks["dirty"] = st.project, getattr(st, "revision", None), st.dirty
        _fit_and_compare()

    s = Script([
        (_compare_dialog(), lambda: gate.release(b_file), "release the import inside the Compare dialog"),
        (lambda: len(seen) == 1 and st.project is not a, after_switch, "click Fit and compare after the switch"),
    ]).start()
    page.compare_btn.click()                    # real modal exec(); returns when the scripted click accepted it
    s.check()
    b = st.project
    assert b is marks["project"] and b is not a and b.dataset.n_rows == 40
    assert rec.jobs == [], "a fit was submitted for the request made in project A"
    assert b.results == [] and a.results == [src]
    assert getattr(st, "revision", None) == marks["rev"] and st.dirty == marks["dirty"]
    assert "was not started" in page.status_note.text()
    assert page._pending is None


def test_beta1_aud_01_same_project_data_change_inside_dialog_is_refused(win, tmp_path):
    w, st, gate = win
    rec = Recorder(st)
    a, _f, src, page = _open_a(w, st, tmp_path)

    def change_data():          # a metadata change of the SAME project while the dialog is open (real signal route)
        st.project.dataset.var("y").label = "relabelled"
        st.notify_metadata_changed()

    s = Script([
        (_compare_dialog(), change_data, "same-project data change"),
        (lambda: st.project.dataset.var("y").label == "relabelled", _fit_and_compare, "accept"),
    ]).start()
    page.compare_btn.click()
    s.check()
    assert rec.jobs == [] and a.results == [src]
    assert "was not started" in page.status_note.text()


def test_beta1_aud_01_cancel_after_switch_and_plain_cancel_do_nothing(win, tmp_path):
    w, st, gate = win
    rec = Recorder(st)
    a, _f, src, page = _open_a(w, st, tmp_path)
    s = Script([(_compare_dialog(), _cancel_dialog, "plain cancel")]).start()
    page.compare_btn.click()
    s.check()
    assert rec.jobs == [] and a.results == [src] and not st.dirty
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    w.import_path(str(b_file))
    gate.wait_started(b_file)
    s = Script([
        (_compare_dialog(), lambda: gate.release(b_file), "release import"),
        (lambda: len(seen) == 1, _cancel_dialog, "cancel after the switch"),
    ]).start()
    page.compare_btn.click()
    s.check()
    assert rec.jobs == [] and st.project.results == [] and a.results == [src]


def test_beta1_aud_01_ordinary_comparison_positive_control_real_fit(win, tmp_path, r_session):
    """Positive control: without any switch the comparison is planned on A's data, submitted ONCE and recorded in A
    (real R fit of every approach)."""
    w, st, gate = win
    rec = Recorder(st)
    a, _f, src, page = _open_a(w, st, tmp_path)
    s = Script([(_compare_dialog(), _fit_and_compare, "accept")]).start()
    page.compare_btn.click()
    s.check()
    assert len(rec.jobs) == 1
    fn, done, _err = rec.jobs.pop()
    out = fn(r_session)
    done(out)
    assert a.results[0] is src and len(a.results) == 1 + len(out)
    cmp = a.results[-1]
    assert cmp.kind == "approach_comparison" and st.dirty
    fitted = [r for r, _ in out[:-1]]
    assert fitted and all(r.n_used == 40 for r in fitted if r.status in (Status.OK, Status.WARNING))


@pytest.mark.parametrize("route", ["A_to_B", "A_to_B_to_A"])
def test_beta1_aud_01_delayed_completion_after_switches_is_not_recorded(win, tmp_path, route):
    """A comparison submitted in A whose fit completes after the import(s) replaced A is neither shown nor added (also
    when A's own file was imported again: same data, new identity)."""
    w, st, gate = win
    rec = Recorder(st)
    a, a_file, src, page = _open_a(w, st, tmp_path)
    s = Script([(_compare_dialog(), _fit_and_compare, "accept")]).start()
    page.compare_btn.click()
    s.check()
    assert len(rec.jobs) == 1
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    for f in ([b_file] if route == "A_to_B" else [b_file, a_file]):
        st.dirty = False                       # the user saved / the import is clean: nothing to ask
        w.import_path(str(f))
        gate.release(f)
        wait_until(lambda n=len(seen): len(seen) == n + 1 if False else st.project is not None and len(seen) >= 1)
        wait_until(lambda f=f: str(f) in gate.finished)
        wait_until(lambda k=len(gate.finished): len(seen) >= k)
    now = st.project
    assert now is not a and now.results == []
    _fn, done, _err = rec.jobs.pop()
    done([(_welch("late fit"), {}), (_welch("late comparison"), {})])
    assert now.results == [] and a.results == [src]
    assert "late" not in page.output.toPlainText()
