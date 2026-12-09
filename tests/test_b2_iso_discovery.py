"""Beta.2 workstream ISO: BETA1-AUD-02 - Discovery "Large search" confirmation and "New search from this one".

Real MainWindow, real Discovery page, real ``QMessageBox.question`` exec() loops; the project-replacing background import
is released INSIDE the question by a per-file barrier around the real ``run_io`` import path (``b2_iso_util``).
``engine.execute`` (the search worker) is recorded, so "no search fitted in B" is asserted on the worker invocations, the
project search rosters, the old run's content and the dirty state. Synthetic data only."""
from __future__ import annotations

import copy
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Script, box_open, click_box, close_window, frame, make_window, track_imports, write_data,
)
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

FORM = {"outcome": "y", "family": "gaussian", "candidates": ["x", "g"], "strategy": "main"}


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch)
    yield w, st, gate
    for p in list(gate.started):
        gate.release(p)
    close_window(w)


@pytest.fixture
def executed(monkeypatch):
    """Record every search the page launches (the worker never fits here)."""
    from statexplore.discovery import engine

    calls: list = []

    def fake_execute(run, ds, **kw):
        calls.append((run, ds))
        return run
    monkeypatch.setattr(engine, "execute", fake_execute)
    return calls


def _fp(run) -> str:
    return json.dumps([run.id, run.status, run.parent_id, run.rows, run.total, run.identity_schema], sort_keys=True,
                      default=str)


def _open_a(w, st, tmp_path, monkeypatch, large=True, partial=False):
    from statexplore.discovery import engine
    from statexplore.discovery import space

    a_file = write_data(tmp_path, "A", frame())
    a = Project(import_file(a_file))
    parent = None
    if partial:        # a partial search recorded under an older identity schema: only "New search from this one"
        s = space.SearchSettings(outcome="y", candidates=["x", "g"], family="gaussian", workers=1, max_models=None,
                                 max_minutes=None, strategy="main")
        parent = engine.create_run(a.dataset, s)
        parent.status = "partial"
        parent.identity_schema = parent.identity_schema - 1
        a.searches.append(parent)
    st.set_project(a)
    assert w._save_to(tmp_path / "A.sxp") and not st.dirty
    page = w.pages["Automated Model Discovery"]
    page.restore_form(dict(FORM))
    if large:          # the real estimate, with its reported size raised to the "Large search" threshold (1,000,000)
        real = page._estimate

        def big():
            info = real()
            if info is not None:
                info["total"] = max(info["total"], 1_000_000)
            return info
        monkeypatch.setattr(page, "_estimate", big)
    if partial:
        page.run = parent
        page._show_run()
        assert page.restart_btn.isEnabled()
    else:
        assert page._estimate() is not None
    return a, a_file, page, parent


def _import_inside(w, st, gate, tmp_path, b_file, title, answer, a):
    seen = track_imports(w)
    w.import_path(str(b_file))
    gate.wait_started(b_file)
    marks: dict = {}

    def answer_after_switch():
        marks.update(project=st.project, rev=getattr(st, "revision", None), dirty=st.dirty)
        click_box(answer)()
    return Script([
        (box_open(title), lambda: gate.release(b_file), f"release the import inside '{title}'"),
        (lambda: len(seen) == 1 and st.project is not a, answer_after_switch, "answer after the switch"),
    ]).start(), marks


@pytest.mark.parametrize("variant", ["same_schema_different_values", "A_B_A_reimport_same_file"])
@pytest.mark.parametrize("answer", ["yes", "no"])
def test_beta1_aud_02_large_search_confirmation_after_project_replacement(win, tmp_path, monkeypatch, executed,
                                                                          variant, answer):
    w, st, gate = win
    a, a_file, page, _p = _open_a(w, st, tmp_path, monkeypatch)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99)) if variant.startswith("same") else a_file
    s, marks = _import_inside(w, st, gate, tmp_path, b_file, "Large search",
                              QMessageBox.Yes if answer == "yes" else QMessageBox.No, a)
    page.start_btn.click()
    s.check()
    b = st.project
    assert b is marks["project"] and b is not a
    assert executed == [], "a search requested in A was launched in B"
    assert b.searches == [] and a.searches == []
    assert getattr(st, "revision", None) == marks["rev"] and st.dirty == marks["dirty"]
    assert page.run is None or page.run in b.searches
    if answer == "yes":
        assert "Not started" in page.progress_label.text()


def test_beta1_aud_02_large_search_positive_controls(win, tmp_path, monkeypatch, executed):
    """Yes without a switch launches exactly one search on A's data and records it in A; No adds nothing; a same-
    project data change inside the question makes the request stale."""
    w, st, gate = win
    a, _f, page, _p = _open_a(w, st, tmp_path, monkeypatch)
    s = Script([(box_open("Large search"), click_box(QMessageBox.No), "no")]).start()
    page.start_btn.click()
    s.check()
    assert executed == [] and a.searches == [] and not st.dirty
    s = Script([(box_open("Large search"), click_box(QMessageBox.Yes), "yes")]).start()
    page.start_btn.click()
    s.check()
    from b2_iso_util import wait_until

    wait_until(lambda: len(executed) == 1 and not page.cancel_btn.isEnabled())
    run, ds = executed[0]
    assert ds is a.dataset and a.searches == [run] and page.run is run and st.dirty
    assert run.settings.outcome == "y" and sorted(run.settings.candidates) == ["g", "x"]

    def change_data():
        st.project.dataset.var("y").label = "relabelled"
        st.notify_metadata_changed()
        click_box(QMessageBox.Yes)()
    s = Script([(box_open("Large search"), change_data, "data change inside the question, then yes")]).start()
    page.start_btn.click()
    s.check()
    assert len(executed) == 1 and a.searches == [run]
    assert "Not started" in page.progress_label.text()


@pytest.mark.parametrize("answer", ["yes", "no"])
def test_beta1_aud_02_new_search_from_this_one_after_project_replacement(win, tmp_path, monkeypatch, executed, answer):
    w, st, gate = win
    a, _f, page, parent = _open_a(w, st, tmp_path, monkeypatch, large=False, partial=True)
    before = _fp(parent)
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    s, marks = _import_inside(w, st, gate, tmp_path, b_file, "New search from this one",
                              QMessageBox.Yes if answer == "yes" else QMessageBox.No, a)
    page.restart_btn.click()
    s.check()
    b = st.project
    assert b is marks["project"] and b is not a
    assert executed == [], "A's search lineage was launched in B"
    assert b.searches == [] and a.searches == [parent] and _fp(parent) == before
    assert getattr(st, "revision", None) == marks["rev"] and st.dirty == marks["dirty"]


def test_beta1_aud_02_new_search_from_this_one_positive_control_and_repeated_switches(win, tmp_path, monkeypatch,
                                                                                    executed):
    """Positive control: in the same project the restart is recorded in A with A as parent, the old run unchanged, and
    launched once on A's data. Repeated switches inside the question (A -> B -> A again by re-import) are refused."""
    w, st, gate = win
    a, a_file, page, parent = _open_a(w, st, tmp_path, monkeypatch, large=False, partial=True)
    before = _fp(parent)
    s = Script([(box_open("New search from this one"), click_box(QMessageBox.Yes), "yes")]).start()
    page.restart_btn.click()
    s.check()
    from b2_iso_util import wait_until

    wait_until(lambda: len(executed) == 1 and not page.cancel_btn.isEnabled())
    new, ds = executed[0]
    assert ds is a.dataset and a.searches == [parent, new] and new.parent_id == parent.id and new.id != parent.id
    assert _fp(parent) == before
    # repeated switches: B then A's own file again (same name, same values, new identity), both inside one question
    page.run = parent
    page._show_run()
    st.dirty = False
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    gate_files = [b_file, a_file]

    def second_import():
        st.dirty = False
        w.import_path(str(a_file))
        gate.release(a_file)

    w.import_path(str(b_file))
    gate.wait_started(b_file)
    s = Script([
        (box_open("New search from this one"), lambda: gate.release(b_file), "release B"),
        (lambda: len(seen) == 1, second_import, "start and release A again"),
        (lambda: len(seen) == 2, click_box(QMessageBox.Yes), "yes after A -> B -> A"),
    ]).start()
    page.restart_btn.click()
    s.check()
    assert len(executed) == 1 and st.project is not a and st.project.searches == []
    assert a.searches == [parent, new] and _fp(parent) == before
    assert gate_files
