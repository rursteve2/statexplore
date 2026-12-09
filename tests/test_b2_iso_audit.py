"""Beta.2 workstream ISO: systemic modal / async identity audit (directive §3 "Systemic identity audit").

Each check opens a REAL modal (QMessageBox / QFileDialog / QDialog exec()) on a real page of a real MainWindow and
injects a context change INSIDE it: a real background import released through a barrier around the real ``run_io``
import path (``b2_iso_util.ImportGate``), or a real same-project state change. It then completes the dialog and asserts
that nothing was applied to the project now open (project identity, data epoch / revision, rosters, files on disk),
with positive controls where the route is otherwise untested. Inventory: docs/v1.4.0-beta.2/CONTEXT_AUDIT_INVENTORY.csv.
Synthetic data only."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QPushButton  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Recorder, Script, accept_file_dialog, accept_save_dialog, box_open, click_box, close_window, dialog_open, frame,
    make_window, track_imports, wait_until, write_data,
)
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch)
    infos: list = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: infos.append(a[2])))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: infos.append(a[2])))
    yield w, st, gate, infos
    for p in list(gate.started):
        gate.release(p)
    unexpected = list(w._b2_watchdog.unexpected)
    close_window(w)
    assert not unexpected, f"unexpected prompts (the route asked a question after the change): {unexpected}"


def _res(title="A analysis") -> AnalysisResult:
    return AnalysisResult(kind="t_welch", title=title, engine=EngineInfo("R", "x"), script="", status=Status.OK,
                          inputs={"variables": {"dependent": [{"name": "y"}], "group": [{"name": "g"}]},
                                  "options": {"alternative": "two.sided", "conf": 0.95}},
                          tables=[Table("T", ["a"], [[1]])], n_used=40)


def _open_a(w, st, tmp_path, result=False, n=40):
    a_file = write_data(tmp_path, "A", frame(n=n))
    a = Project(import_file(a_file))
    st.set_project(a)
    if result:
        st.add_result(_res(), {})
    assert w._save_to(tmp_path / "A.sxp") and not st.dirty
    return a, a_file


def _pending_import(w, st, gate, tmp_path, shift=100.0):
    """A background import of B whose completion is held by the barrier (A is clean: it will open without a prompt)."""
    b_file = write_data(tmp_path, "B", frame(shift=shift, seed=99))
    seen = track_imports(w)
    w.import_path(str(b_file))
    gate.wait_started(b_file)
    return b_file, seen


def _switched(seen, a, st):
    return lambda: len(seen) >= 1 and st.project is not a


def _snapshot(st):
    """Everything that identifies the open project's state (no API newer than beta.1)."""
    return st.project, st.context(), st.dirty


# ---- main window ------------------------------------------------------------------------------------------------------

def test_systemic_confirm_discard_answer_void_after_change(win, tmp_path):
    """The unsaved-changes answer is given for one project state; a change inside the question voids it."""
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    st.add_result(_res("unsaved"), {})
    s = Script([(box_open("Unsaved changes"), lambda: (st.add_result(_res("arrived inside the question"), {}),
                                                       click_box(QMessageBox.Discard)()), "change, then Discard")])
    s.start()
    assert w._confirm_discard() is False, "a Discard given before the change was applied to the changed project"
    s.check()
    assert st.project is a and {r.title for r in a.results} >= {"unsaved", "arrived inside the question"}
    # positive control: unchanged state -> the Discard answer is honoured
    s = Script([(box_open("Unsaved changes"), click_box(QMessageBox.Discard), "Discard")]).start()
    assert w._confirm_discard() is True
    s.check()


def test_systemic_save_as_refused_after_switch(win, tmp_path):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    target = tmp_path / "chosen_for_A.sxp"
    choose_name = accept_save_dialog(target)
    s = Script([(dialog_open(QFileDialog), lambda: gate.release(b_file), "release the import in the save dialog"),
                (_switched(seen, a, st), choose_name, "name chosen after the switch")]).start()
    assert w.save_project_as() is False
    s.check()
    assert not target.exists(), "the project opened inside the dialog was saved under the name chosen for A"
    assert any("Not saved" in t for t in infos), infos
    assert st.project is not a and st.project.path is None and st.dirty


# ---- R console import ---------------------------------------------------------------------------------------------------

@pytest.mark.r
def test_systemic_console_import_refused_after_switch(win, tmp_path, qtbot):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    page = w.pages["R Console"]
    page.persistent.setChecked(True)
    page.editor.setPlainText("my_data$x10 <- my_data$x * 10")
    page.run_script()
    qtbot.waitUntil(lambda: not page._busy, timeout=120000)
    assert w._save_to(tmp_path / "A.sxp") and not st.dirty
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    s = Script([(box_open("Import resulting dataset"), lambda: gate.release(b_file), "release inside the question"),
                (_switched(seen, a, st), click_box(QMessageBox.Yes), "Yes after the switch")]).start()
    ok = page.import_dataset()
    s.check()
    b = seen[0]
    assert ok is False and st.project is b and "x10" not in b.dataset.variables
    assert b.dataset.n_rows == 40 and abs(b.dataset.analysis_frame(["y"])["y"].mean()
                                          - frame(shift=100.0, seed=99)["y"].mean()) < 1e-9
    assert any("Nothing was imported" in t for t in infos)
    page.shutdown()


# ---- Discovery candidate actions / table / audit ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def searched(tmp_path_factory):
    """A.sxp with one complete (real R) search of y ~ x, g."""
    from statexplore.discovery import engine
    from statexplore.discovery.space import SearchSettings

    tmp = tmp_path_factory.mktemp("srch")
    a_file = write_data(tmp, "A", frame(n=60))
    a = Project(import_file(a_file))
    run = engine.create_run(a.dataset, SearchSettings(outcome="y", candidates=["x", "g"], family="gaussian", workers=1,
                                                      max_models=None, max_minutes=None, strategy="main"))
    engine.execute(run, a.dataset, workdir=tmp / "w")
    assert run.status == "complete"
    a.searches.append(run)
    a.save(tmp / "A.sxp")
    return tmp / "A.sxp", a_file


def _open_search(w, st, searched, monkeypatch):
    w.open_project(str(searched[0]))
    a = st.project
    page = w.pages["Automated Model Discovery"]
    page.run = a.searches[0]
    page._show_run()
    row = next(r for r in page.run.rows if r["status"] in ("ok", "warning"))
    monkeypatch.setattr(page, "_selected_row", lambda *a_, **k: row)
    return a, page


@pytest.mark.r
@pytest.mark.parametrize("action", ["open_detail_refit_original", "visualize_same_file"])
def test_systemic_discovery_candidate_actions_refused_after_switch(win, tmp_path, searched, monkeypatch, action):
    w, st, gate, infos = win
    rec = Recorder(st)
    a, page = _open_search(w, st, searched, monkeypatch)
    if action == "open_detail_refit_original":
        a.dataset.var("y").label = "changed"            # the project's view differs: the historical-view question
        st.notify_metadata_changed()
        assert w._save_to(tmp_path / "A2.sxp") and not st.dirty
        b_file, seen = _pending_import(w, st, gate, tmp_path)

        def refit_original():
            box = QApplication.activeModalWidget()
            btn = next(b for b in box.buttons() if b.text().startswith("Refit the original"))
            btn.click()
        s = Script([(box_open("The project changed"), lambda: gate.release(b_file), "release inside the question"),
                    (_switched(seen, a, st), refit_original, "Refit the original after the switch")]).start()
        page.open_btn.click()
    else:
        seen = track_imports(w)
        b_file = searched[1]                         # A's own file again: same data, new identity (A -> B -> A)
        w.import_path(str(b_file))
        gate.wait_started(b_file)
        s = Script([(box_open("Visualize Model"), lambda: gate.release(b_file), "release inside the question"),
                    (_switched(seen, a, st), click_box(QMessageBox.Yes), "Yes after the switch")]).start()
        page.viz_btn.click()
    s.check()
    assert rec.jobs == [], "a candidate of A's search was fitted after the project changed"
    assert any("Nothing was done" in t for t in infos), infos
    assert st.project is not a and st.project.results == [] and a.results == []


@pytest.mark.r
def test_systemic_discovery_candidate_positive_control(win, tmp_path, searched, monkeypatch):
    w, st, gate, infos = win
    rec = Recorder(st)
    a, page = _open_search(w, st, searched, monkeypatch)
    page.open_btn.click()                       # current view: no question, one explicit fit requested
    assert len(rec.jobs) == 1


@pytest.mark.r
def test_systemic_result_table_csv_not_written_after_refill(win, tmp_path, searched, monkeypatch):
    w, st, gate, infos = win
    a, page = _open_search(w, st, searched, monkeypatch)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    target = tmp_path / "ranking_of_A.csv"
    choose_name = accept_save_dialog(target)
    s = Script([(dialog_open(QFileDialog), lambda: gate.release(b_file), "release inside the save dialog"),
                (_switched(seen, a, st), choose_name, "name chosen after the switch")]).start()
    out = page.all_table.save_csv()
    s.check()
    assert out is None and not target.exists()
    # positive control: same project, nothing changes -> written with the table's content
    w.open_project(str(searched[0]))
    a2, page = _open_search(w, st, searched, monkeypatch)
    page.all_table.save_csv(str(target))
    assert target.read_text(encoding="utf-8") == page.all_table.csv_text()


@pytest.mark.r
def test_systemic_audit_export_refused_after_switch(win, tmp_path, searched, monkeypatch):
    w, st, gate, infos = win
    a, page = _open_search(w, st, searched, monkeypatch)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    dest = tmp_path / "audit"
    dest.mkdir()
    s = Script([(dialog_open(QFileDialog), lambda: gate.release(b_file), "release inside the folder dialog"),
                (_switched(seen, a, st), accept_file_dialog(dest), "folder chosen after the switch")]).start()
    out = page._export_audit()
    s.check()
    assert out is None and list(dest.iterdir()) == []
    # controlled refusal (beta.1 wrote nothing either here, but only because the newly imported project has no search:
    # it failed with "'NoneType' object has no attribute 'id'" instead of refusing; with a selected search in the new
    # project it would have written that search's audit)
    assert any("Nothing was written" in t for t in infos), infos


# ---- dataset / metadata changes made in a dialog ------------------------------------------------------------------------

def test_systemic_filter_refused_after_switch(win, tmp_path):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    marks = {}

    def fill_ok():
        marks["snap"] = _snapshot(st)
        dlg = QApplication.activeModalWidget()
        dlg.var.setCurrentIndex(dlg.var.findData("x"))
        dlg.op.setCurrentIndex(dlg.op.findData(">"))
        dlg.value.setText("0")
        dlg._accept()
    from statexplore.gui.derive_dialogs import FilterDialog

    s = Script([(dialog_open(FilterDialog), lambda: gate.release(b_file), "release inside the filter dialog"),
                (_switched(seen, a, st), fill_ok, "OK after the switch")]).start()
    page = w.pages["Dataset Explorer"]
    next(b for b in page.findChildren(QPushButton) if b.text() == "Add filter…").click()
    s.check()
    assert _snapshot(st) == marks["snap"], "the open project was marked changed by a filter made for A"
    assert st.project.dataset.filters == [] and a.dataset.filters == []
    assert any("Nothing was changed" in t for t in infos)


def test_systemic_measurement_level_refused_after_switch(win, tmp_path, monkeypatch):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    review = w.pages["Dataset Explorer"].review
    monkeypatch.setattr(review, "current", lambda: "g")
    before_a = a.dataset.var("g").measure_status
    marks = {}
    s = Script([(box_open("Confirm measurement level"), lambda: gate.release(b_file), "release inside the question"),
                (_switched(seen, a, st), lambda: (marks.update(snap=_snapshot(st)), click_box(QMessageBox.Yes)()),
                 "Yes after the switch")]).start()
    review._keep()
    s.check()
    assert _snapshot(st) == marks["snap"]
    assert a.dataset.var("g").measure_status == before_a


def test_systemic_holdout_refused_after_switch(win, tmp_path):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path, result=True)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    marks = {}
    s = Script([(box_open("Holdout"), lambda: gate.release(b_file), "release inside the question"),
                (_switched(seen, a, st), lambda: (marks.update(snap=_snapshot(st)), click_box(QMessageBox.Yes)()),
                 "Yes after the switch")]).start()
    w.pages["Validation & Uncertainty"]._reserve()
    s.check()
    assert _snapshot(st) == marks["snap"]
    assert st.project.dataset.holdout is None and a.dataset.holdout is None


def test_systemic_reshape_refused_after_switch(win, tmp_path):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    marks = {}

    def define_ok():
        marks["snap"] = _snapshot(st)
        dlg = QApplication.activeModalWidget()
        dlg.measures = {"m": ["x", "y"]}            # numbered rows, two occasions
        dlg.time_values.setText("1, 2")
        dlg._ok()
    from statexplore.gui.pages.mixed import ReshapeDialog

    s = Script([(dialog_open(ReshapeDialog), lambda: gate.release(b_file), "release inside the reshape dialog"),
                (_switched(seen, a, st), define_ok, "OK after the switch"),
                # the predecessor asks about B's unsaved state; it is answered Yes when it comes
                (lambda: box_open("Restructure")() or bool(infos), lambda: box_open("Restructure")() and
                 click_box(QMessageBox.Yes)(), "Yes if asked")]).start()
    w.pages["Mixed & Longitudinal Models"]._reshape()
    s.check()
    assert _snapshot(st) == marks["snap"], "the project opened inside the dialog was replaced by a reshape"
    assert any("Nothing was changed" in t for t in infos), infos


# ---- model / treatment dialogs -----------------------------------------------------------------------------------------

def test_systemic_acknowledgement_not_applied_to_other_data(qtbot, tmp_path):
    """The treat-as-continuous acknowledgement is bound to the data shown in its dialog."""
    from statexplore.gui.widgets.treatment_panel import AcknowledgeDialog, TreatmentPanel

    df = frame(n=40)
    df["lvl"] = [1, 2, 3, 4, 5] * 8
    a = import_file(write_data(tmp_path, "A", df))
    df_b = df.copy()
    df_b["lvl"] = [1, 2, 3, 4, 6] * 8                     # same name, other coding
    b = import_file(write_data(tmp_path, "B", df_b))
    for ds in (a, b):
        ds.set_variable_field("lvl", "measure", "ordinal")
    panel = TreatmentPanel()
    qtbot.addWidget(panel)
    panel.set_variables(a, ["lvl"])
    if panel.status("lvl")[0] != "eligible":
        pytest.skip(f"synthetic variable not eligible: {panel.status('lvl')}")

    def switch_then_ok():
        dlg = QApplication.activeModalWidget()
        panel.set_variables(b, ["lvl"])                  # the page reloads for B while the dialog is open
        dlg.accept()
    s = Script([(dialog_open(AcknowledgeDialog), switch_then_ok, "B shown inside the dialog, then OK")]).start()
    got = panel._acknowledge(["lvl"])
    s.check()
    assert got == [] and "lvl" not in panel._acks
    # positive control: same data -> the acknowledgement is recorded
    panel.set_variables(a, ["lvl"])
    s = Script([(dialog_open(AcknowledgeDialog), lambda: QApplication.activeModalWidget().accept(), "OK")]).start()
    assert panel._acknowledge(["lvl"]) == ["lvl"] and "lvl" in panel._acks
    s.check()


def test_o3_codes_window_closed_on_switch(qtbot, tmp_path):
    from statexplore.gui.widgets.treatment_panel import TreatmentPanel

    a = import_file(write_data(tmp_path, "A", frame()))
    b = import_file(write_data(tmp_path, "B", frame(shift=100.0, seed=99)))
    panel = TreatmentPanel()
    qtbot.addWidget(panel)
    panel.set_variables(a, ["g"])
    panel.show_codes("g")
    shown = [d for d in panel.findChildren(QDialog) if d.windowTitle().startswith("Codes and labels")]
    assert shown and shown[-1].isVisible()
    panel.set_variables(a, ["g", "x"])                  # same data: the window stays
    assert shown[-1].isVisible()
    panel.set_variables(b, ["g"])                       # other data: the window of A's codes is closed
    assert not shown[-1].isVisible()


# ---- withdrawn result windows ------------------------------------------------------------------------------------------

def test_systemic_withdrawn_window_export_refused(win, tmp_path):
    w, st, gate, infos = win
    a, _f = _open_a(w, st, tmp_path)
    page = w.pages["Analysis Builder"]
    src = _res()
    st.add_result(src, {})
    assert w._save_to(tmp_path / "A.sxp")
    page._show(src, {})
    page._open_tables()
    dlg = page.tables_dialog
    assert dlg.isVisible()
    from statexplore.gui.widgets.result_actions import ResultActions

    actions = dlg.findChild(ResultActions) or dlg
    b_file, seen = _pending_import(w, st, gate, tmp_path)
    target = tmp_path / "table_of_A.csv"
    choose_name = accept_save_dialog(target)
    s = Script([(dialog_open(QFileDialog), lambda: gate.release(b_file), "release inside the save dialog"),
                (_switched(seen, a, st), choose_name, "name chosen after the switch")]).start()
    actions.export()
    s.check()
    assert not dlg.isVisible() and not target.exists() and not list(tmp_path.glob("*.csv"))
