"""EXT-A7-03 (pre-beta, workstream ISO): cross-project isolation of transient output, worker completions and actions on
every analysis / comparison / discovery / validation / reporting / visualization page other than the Teaching Studio.

Every check switches projects through the real ``AppState.set_project`` (real ``project_changed``): A -> B with the
same schema and the outcome shifted by +100 (same file name, different folder = same name, different identity), an
empty project (None) and a replacement by the same object. Worker timing is controlled by a deferred ``run_r`` that
queues the job: a job requested in project A is completed after the switch (a delayed previous-project completion).
Synthetic data only; R is used for one real fit per corrected page class, everything else stubs the completion."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo  # noqa: E402
from statexplore.gui.isolation import STALE_NOTE  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402

SHIFT = 100.0


def _frame(shift: float = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    n_id, n_t = 12, 3
    pid = np.repeat(np.arange(1, n_id + 1), n_t)
    t = np.tile(np.arange(n_t), n_id)
    x = rng.normal(size=pid.size).round(4)
    g = np.where(pid % 2 == 0, "a", "b")
    w = (1 + rng.uniform(size=pid.size)).round(3)
    y = (10 + 2 * x + 0.5 * t + rng.normal(size=pid.size)).round(4) + shift
    return pd.DataFrame({"pid": pid, "t": t, "g": g, "x": x, "w": w, "y": y})


def _project(tmp_path, folder: str, shift: float = 0.0) -> Project:
    d = tmp_path / folder
    d.mkdir(exist_ok=True)
    p = d / "data.csv"                       # the same file name in every folder: same name, different identity
    _frame(shift).to_csv(p, index=False)
    return Project(import_file(p))


class Deferred:
    """``run_r`` that queues jobs: the test decides when (and in which project) each completion arrives."""

    def __init__(self, st: AppState, session=None):
        self.jobs: list = []
        self.session = session
        st.run_r = self.run_r

    def run_r(self, fn, done, err, **_kw) -> None:      # v1.7.1 successor: run_r has keyword options
        self.jobs.append((fn, done, err))

    def compute(self, i: int = -1):
        return self.jobs[i][0](self.session)

    def complete(self, out, i: int = -1) -> None:
        self.jobs.pop(i)[1](out)

    def fail(self, msg: str, i: int = -1) -> None:
        self.jobs.pop(i)[2](msg)

    def run_all(self) -> None:
        while self.jobs:
            fn, done, err = self.jobs.pop(0)
            done(fn(self.session))


@pytest.fixture(autouse=True)
def _boxes(monkeypatch):
    seen: list = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, k=kind, **kw: seen.append((k, a[1:3]))))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    return seen


@pytest.fixture
def code_opened(monkeypatch):
    """Every CodeDialog that would open (all pages use the one class from pages.eda)."""
    from statexplore.gui.pages import eda

    opened: list = []
    monkeypatch.setattr(eda.CodeDialog, "exec", lambda self: opened.append(self) or 0)
    return opened


def _button(page, text: str) -> QPushButton:
    return next(b for b in page.findChildren(QPushButton) if b.text() == text)


def _fake(title: str = "only-in-A title") -> AnalysisResult:
    return AnalysisResult(kind="iso_fake", title=title, engine=EngineInfo("R", "R"), script="x <- 1\n", inputs={})


def _switch(st: AppState, kind: str, tmp_path) -> Project | None:
    if kind == "other":
        st.set_project(_project(tmp_path, "b", SHIFT))
    elif kind == "none":
        st.set_project(None)
    else:                                    # replacement by the same object
        st.set_project(st.project)
    return st.project


# ---- page set-ups: each submits ONE request through the page's real button / signal ---------------------------------

def _cmp_setup(page, st):
    from statexplore.analysis.models import ModelSpec

    if not st.project.models:
        st.add_model(ModelSpec("y", [("x",)], "gaussian", label="m1"))
        st.add_model(ModelSpec("y", [("x",), ("g",)], "gaussian", label="m2"))
    page.compare_btn.click()


def _eda_setup(page, st):
    page.selector.set_selected(["y"])
    page.desc_btn.click()


def _mixed_setup(page, st):
    from statexplore.analysis.mixed import MixedSpec

    st.show_in_mixed.emit(MixedSpec(outcome="y", id="pid", time="t", predictors=["x"]))


def _screen_setup(page, st):
    page.outcome.setCurrentIndex(page.outcome.findData("y"))
    page.pred_sel.set_selected(["x", "g"])
    assert page._preview()
    page.confirm.setChecked(True)
    page.run_btn.click()


def _survey_setup(page, st):
    from statexplore.analysis import survey as S

    page.weight.setCurrentIndex(page.weight.findData("w"))
    page.kind.setCurrentIndex(page.kind.findData("mean"))
    page.var_sel.set_selected(["y"])
    assert S.KINDS["mean"]
    page.run_btn.click()


def _valid_setup(page, st):
    from statexplore.analysis.models import ModelSpec

    if not st.project.models:
        st.add_model(ModelSpec("y", [("x",)], "gaussian", label="m1"))
    page.model.setCurrentIndex(0)
    page.scheme.setCurrentIndex(page.scheme.findData("kfold"))
    _button(page, "Cross-validate").click()


def _pages():
    from statexplore.gui.pages.comparison import ComparisonPage
    from statexplore.gui.pages.eda import EdaPage
    from statexplore.gui.pages.mixed import MixedPage
    from statexplore.gui.pages.screening import ScreeningPage
    from statexplore.gui.pages.survey import SurveyPage
    from statexplore.gui.pages.validation import ValidationPage

    tup = lambda: (_fake(), {})  # noqa: E731
    return {
        # name: (class, set-up, fake completion, "output shown + its action available", note text, actions)
        "comparison": (ComparisonPage, _cmp_setup, tup, lambda p: p.current is not None and p.code_btn.isEnabled(),
                       lambda p: p.output.toPlainText(), lambda p: [p.code_btn]),
        "eda": (EdaPage, _eda_setup, _fake, lambda p: p.last_result is not None and p.code_btn.isEnabled(),
                lambda p: p.messages.text(), lambda p: [p.code_btn]),
        "mixed": (MixedPage, _mixed_setup, tup, lambda p: p.current is not None and p.code_btn.isEnabled(),
                  lambda p: p.output.toPlainText(), lambda p: [p.code_btn, p.copy_btn]),
        "screening": (ScreeningPage, _screen_setup, tup, lambda p: p.current is not None and p.code_btn.isEnabled(),
                      lambda p: p.output.toPlainText(), lambda p: [p.code_btn, p.send_btn]),
        "survey": (SurveyPage, _survey_setup, tup, lambda p: p.current is not None and p.code_btn.isEnabled(),
                   lambda p: p.output.toPlainText(), lambda p: [p.code_btn, p.studio_btn, p.copy_btn]),
        "validation": (ValidationPage, _valid_setup, tup, lambda p: p.current is not None and p.code_btn.isEnabled(),
                       lambda p: p.output.toPlainText(), lambda p: [p.code_btn, p.studio_btn]),
    }


@pytest.mark.parametrize("kind", ["other", "none", "same_object"])
@pytest.mark.parametrize("name", ["comparison", "eda", "mixed", "screening", "survey", "validation"])
def test_ext_a7_03_result_pages_withdraw_output_and_drop_late_completions(qtbot, tmp_path, name, kind, code_opened):
    cls, setup, fake, shown, note, actions = _pages()[name]
    st = AppState()
    d = Deferred(st)
    page = cls(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    st.set_project(a)
    clip = QApplication.clipboard()
    clip.setText("untouched")
    # positive control: a completion in the SAME project is shown, recorded and its actions are available
    setup(page, st)
    assert len(d.jobs) == 1, name
    n_a = len(a.results)
    d.complete(fake())
    assert shown(page) and len(a.results) == n_a + 1
    # a second request of A is still running when the project changes
    setup(page, st)
    assert len(d.jobs) == 1
    new = _switch(st, kind, tmp_path)
    n_new = len(new.results) if new is not None else 0
    assert not shown(page), "the previous project's output is withdrawn on the switch"
    assert "only-in-A title" not in note(page)
    d.complete(fake())                                   # the delayed completion of project A arrives
    assert not shown(page), "a late completion of the previous project is never shown"
    assert STALE_NOTE in note(page)
    assert (len(new.results) if new is not None else 0) == n_new, "...nor added to the open project"
    assert len(a.results) == n_a + 1 or (kind == "same_object" and len(a.results) == n_a + 1)
    # actions are guarded independently of their button state
    for b in actions(page):
        b.setEnabled(True)
        b.click()
    assert code_opened == [] and clip.text() == "untouched"
    # a late FAILURE of the previous project is not shown either (no dialog, stale note only)
    if new is not None:
        setup(page, st)
        _switch(st, "same_object", tmp_path)
        d.fail("R error of the closed project")
        assert "R error of the closed project" not in note(page)


def test_ext_a7_03_same_project_data_change_keeps_a_recorded_result(qtbot, tmp_path):
    """Positive control: a metadata change of the SAME project does not drop a completion (it is recorded with its own
    data provenance; code / bundles resolve the exact data it analysed)."""
    from statexplore.gui.pages.comparison import ComparisonPage

    st = AppState()
    d = Deferred(st)
    page = ComparisonPage(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    st.set_project(a)
    _cmp_setup(page, st)
    a.dataset.set_variable_field("x", "display_name", "x renamed")
    st.notify_metadata_changed()
    d.complete((_fake("kept"), {}))
    assert page.current is a.results[-1] and page.code_btn.isEnabled()


# ---- real fits: one per corrected page class ---------------------------------------------------------------------------

def _mean_of(result, var="y"):
    """The mean reported for `var` in a describe / survey-mean table (first numeric 'mean' cell of its row)."""
    for t in result.tables:
        cols = [str(c).lower() for c in t.columns]
        mcol = next((i for i, c in enumerate(cols) if c in ("mean", "estimate")), None)
        if mcol is None:
            continue
        for i, row in enumerate(t.rows):
            label = " ".join(str(v) for v in ([t.row_names[i]] if t.row_names else []) + list(row[:2]))
            if var in label.split() or label.strip().startswith(var):
                return float(row[mcol])
    raise AssertionError(f"no mean of {var} in {[t.name for t in result.tables]}")


@pytest.mark.r
@pytest.mark.parametrize("name", ["comparison", "eda", "mixed", "screening", "survey", "validation"])
def test_ext_a7_03_real_fit_delayed_after_switch_then_explicit_b(qtbot, tmp_path, r_session, name, code_opened):
    cls, setup, _fake_out, shown, note, actions = _pages()[name]
    st = AppState()
    d = Deferred(st, r_session)
    page = cls(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    st.set_project(a)
    setup(page, st)
    assert len(d.jobs) == 1
    out_a = d.compute()                     # the real fit of A (computed on A's data) ...
    b = _switch(st, "other", tmp_path)
    d.complete(out_a)                       # ... arrives after the switch
    assert not shown(page) and b.results == [] and a.results == []
    assert STALE_NOTE in note(page)
    # explicit request in B: shown, recorded in B, computed on B's data
    setup(page, st)
    d.run_all()
    assert shown(page) and len(b.results) >= 1 and a.results == []
    res_a = out_a[0] if isinstance(out_a, tuple) else out_a
    res_b = b.results[-1]
    assert res_b.id != res_a.id
    if name in ("eda", "survey"):          # exact dataset check: the B outcome is the A outcome + 100
        assert _mean_of(res_b) == pytest.approx(_mean_of(res_a) + SHIFT, abs=1e-6)
        assert _mean_of(res_b) == pytest.approx(
            float(np.average(_frame(SHIFT)["y"], weights=_frame()["w"])) if name == "survey"
            else float(_frame(SHIFT)["y"].mean()), abs=1e-6)
    for b_ in actions(page)[:1]:           # the B result's own code view opens
        b_.click()
    assert len(code_opened) == 1 and code_opened[0].result is res_b


# ---- Discovery: full analysis / Visualize / candidate code / search completion / validation panel ----------------------

def _search(tmp_path, ds):
    from statexplore.discovery import engine as E
    from statexplore.discovery.space import SearchSettings

    s = SearchSettings(outcome="y", candidates=["x", "g"], family="gaussian", workers=1, max_models=None,
                       max_minutes=None, strategy="main")
    run = E.create_run(ds, s)
    E.execute(run, ds, workdir=tmp_path / "w")
    return run


@pytest.mark.r
def test_ext_a7_03_discovery_late_full_analysis_code_and_search(qtbot, tmp_path, r_session, monkeypatch, code_opened):
    from statexplore.gui.pages.discovery import DiscoveryPage

    st = AppState()
    d = Deferred(st, r_session)
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    run = _search(tmp_path, a.dataset)
    a.searches.append(run)
    st.set_project(a)
    assert page.run is run
    row = next(r for r in run.rows if r["status"] in ("ok", "warning"))
    monkeypatch.setattr(page, "_selected_row", lambda: row)
    studio: list = []
    st.show_in_studio.connect(studio.append)
    # Visualize Model (new explicit fit), Open full analysis and candidate code requested in A, completed after a switch
    page.viz_btn.click()
    page.open_btn.click()
    page.code_btn.click()
    assert len(d.jobs) == 3
    outs = [d.compute(i) for i in range(3)]
    b = _switch(st, "other", tmp_path)
    for out in outs:
        d.complete(out, 0)
    assert b.results == [] and a.results == [] and studio == [] and code_opened == []
    assert page._detail_dialogs == []
    assert STALE_NOTE in page.progress_label.text()
    # positive control: back in A (a new identity of A), the full analysis completes: shown and recorded in A ...
    st.set_project(a)
    page.open_btn.click()
    d.run_all()
    assert len(a.results) == 1 and page._detail_dialogs and page._detail_dialogs[-1].isVisible()
    dlg_a = page._detail_dialogs[-1]
    # ... and its window is closed when the project changes
    _switch(st, "none", tmp_path)
    assert not dlg_a.isVisible()
    # a search of A that ends after the switch: not shown, B not marked changed, controls released
    ios: list = []
    st.run_io = lambda fn, done, err: ios.append((done, err))
    st.set_project(a)
    page._launch(run)
    assert not page.start_btn.isEnabled()
    _switch(st, "other", tmp_path)
    assert "still finishing" in page.progress_label.text()
    st.dirty = False
    ios[0][0](run)
    assert not st.dirty and page.start_btn.isEnabled() and page.run is None and STALE_NOTE in page.progress_label.text()


def test_ext_a7_03_screening_handover_note_is_withdrawn(qtbot, tmp_path):
    from statexplore.gui.pages.discovery import DiscoveryPage

    st = AppState()
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    page.receive_screening({"outcome": "y", "candidates": ["x"], "provenance": {"family_name": "fam A"}})
    assert page.screening_provenance and "fam A" in page.screening_note.text()
    st.set_project(_project(tmp_path, "b", SHIFT))
    assert page.screening_provenance is None and page.screening_note.text() == ""


def test_ext_a7_03_validation_panel_late_run_not_shown_or_recorded(qtbot, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from statexplore.gui.widgets import validation_panel as VP

    st = AppState()
    d = Deferred(st)
    st.r_session = lambda: None
    a_run = SimpleNamespace(validation_runs=[], rows=[], settings=None)
    current = {"run": a_run}
    monkeypatch.setattr(VP.V, "ValidationRunner", lambda *a, **k: SimpleNamespace(execute=lambda **kw: {}))
    panel = VP.ValidationPanel(st, lambda: current["run"], lambda: st.dataset)
    qtbot.addWidget(panel)
    monkeypatch.setattr(panel, "config", lambda: None)
    monkeypatch.setattr(panel, "refresh", lambda *a: None)
    st.set_project(_project(tmp_path, "a"))
    panel.start(run=a_run)
    assert len(d.jobs) == 1
    st.set_project(_project(tmp_path, "b", SHIFT))
    current["run"] = None
    shown = {"status": "complete", "target_label": "t", "pipeline_label": "p", "config": {"modes": []}}
    d.complete(shown)
    assert a_run.validation_runs == [] and panel.current is None and not st.dirty
    assert STALE_NOTE in panel.status.text() and not panel._running
    # export is refused for a record that is not one of the selected search's validations (independent of state)
    panel.current = shown
    folders: list = []
    monkeypatch.setattr(VP.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: folders.append(1) or ""))
    panel.export()
    assert folders == []


# ---- R console: output is project-bound ----------------------------------------------------------------------------------

@pytest.mark.r
def test_ext_a7_03_r_console_output_cleared_and_late_run_discarded(qtbot, tmp_path):
    import threading

    from statexplore.gui.pages.r_console import RConsolePage

    st = AppState()
    page = RConsolePage(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    st.set_project(a)
    # positive control: a real script run on A is shown and recorded in A
    page.editor.setPlainText("cat(sprintf('MEAN_Y=%.4f', mean(my_data$y)))")
    page.run_script()
    qtbot.waitUntil(lambda: not page._busy, timeout=120000)
    assert f"MEAN_Y={_frame()['y'].mean():.4f}" in page.output.toPlainText()
    assert a.results[-1].kind == "r_console"
    real = page.last
    n_a = len(a.results)
    # a switch clears the project-bound output and plots; the user's code stays in the editor
    b = _switch(st, "other", tmp_path)
    assert "MEAN_Y" not in page.output.toPlainText() and page.last is None
    assert "MEAN_Y" in page.editor.toPlainText()
    # a run of B is still finishing when the project changes again: its output is discarded and not recorded
    gate = threading.Event()

    class Slow:
        def run(self, code):
            gate.wait(30)
            return real

        def close(self):
            pass

        def cancel(self):
            pass

    page.console = Slow()
    page.run_script()
    _switch(st, "same_object", tmp_path)
    gate.set()
    qtbot.waitUntil(lambda: not page._busy, timeout=30000)
    assert "MEAN_Y" not in page.output.toPlainText() and STALE_NOTE in page.output.toPlainText()
    assert b.results == [] and len(a.results) == n_a and page.last is None


# ---- Visualization Studio: the plot-data table / code / audit go with the withdrawn drawing --------------------------------

@pytest.mark.r
def test_ext_a7_03_studio_side_tabs_withdrawn_and_no_stale_copy(qtbot, tmp_path, monkeypatch):
    from statexplore.gui.pages.studio import StudioPage

    st = AppState()
    a = _project(tmp_path, "a")
    st.set_project(a)
    page = StudioPage(st)
    qtbot.addWidget(page)
    monkeypatch.setattr(page, "confirm_copy", lambda layers: True)
    page.mode.setCurrentIndex(page.mode.findData("raw"))
    page.ptype.setCurrentIndex(page.ptype.findData("means"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
    page.generate()
    qtbot.waitUntil(lambda: bool(page.last), timeout=120000)
    assert page.table.model().rowCount() > 0 and page.code.toPlainText() and page.audit.toPlainText()
    clip = QApplication.clipboard()
    page.table.selectAll()
    page.copy_rows()                                     # positive control: rows of the drawing on screen are copied
    copied_a = clip.text()
    assert copied_a.count("\n") > 1
    saved_before = list((a.settings.get("viz") or {}).get("saved", []))
    clip.setText("untouched")
    _switch(st, "other", tmp_path)
    assert page.table.model().rowCount() == 0
    assert page.code.toPlainText() == "" and page.audit.toPlainText() == "" and page.teach.toPlainText() == ""
    page.table.selectAll()
    page.copy_rows()
    assert clip.text() == "untouched"
    assert (a.settings.get("viz") or {}).get("saved", []) == saved_before      # saved / favourite lists untouched


# ---- Reports and Dataset Explorer --------------------------------------------------------------------------------------

def test_ext_a7_03_reports_log_cleared_and_no_export_after_mid_dialog_switch(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    from statexplore.gui.pages import reports as R

    st = AppState()
    page = R.ReportsPage(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    st.set_project(a)
    page.log.setPlainText(str(tmp_path / "export_of_A" / "results.xlsx"))
    st.set_project(_project(tmp_path, "b", SHIFT))
    assert page.log.toPlainText() == ""
    # the project changes while the folder dialog is open (e.g. a background import finished): nothing is exported
    exported: list = []
    monkeypatch.setattr(R, "export", lambda *a, **k: exported.append(a) or [])
    out = tmp_path / "out"
    out.mkdir()

    def folder(*_a, **_k):
        st.set_project(a)
        return str(out)

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(folder))
    page.history.setChecked(True)
    page._export()
    assert exported == []
    # positive control: an export without a switch is written
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(out)))
    page._export()
    assert len(exported) == 1 and exported[0][0] is a


def test_ext_a7_03_dataset_explorer_empty_project_shows_nothing_of_a(qtbot, tmp_path):
    from statexplore.gui.pages.dataset_explorer import DatasetExplorerPage

    st = AppState()
    page = DatasetExplorerPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    page.var_list.setCurrentRow(5)                       # y
    assert page.f_name.text().startswith("y") and page.missing_view.toPlainText()
    st.set_project(None)
    assert page.f_name.text() == "" and page.missing_view.toPlainText() == "" and page.log_view.toPlainText() == ""
    assert page.derived_list.count() == 0 and page.f_ref.count() == 0


def test_ext_a7_03_analysis_builder_closes_result_windows_and_hides_closed_title(qtbot, tmp_path):
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage

    st = AppState()
    d = Deferred(st)
    page = AnalysisBuilderPage(st)
    qtbot.addWidget(page)
    a = _project(tmp_path, "a")
    st.set_project(a)
    res = _fake("Secret A analysis title")
    res.tables = []
    st.add_result(res, {})
    page._show(res, {})
    page._open_report()
    dlg = page.report_dialog
    assert dlg.isVisible()
    st.set_project(_project(tmp_path, "b", SHIFT))
    assert not dlg.isVisible() and page.report_dialog is None
    # a late result of A: not added, and its title (variable names) is not shown in B
    page._pending = token = object()
    page._reload()
    page._done((res, {}), token, a)
    assert "Secret A" not in page.status_note.text()
    assert d.jobs == []


def test_ext_a7_03_late_import_does_not_silently_replace_another_project(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    try:
        st = w.state
        ios: list = []
        st.run_io = lambda fn, done, err: ios.append((fn, done))
        xlsx = tmp_path / "imp.xlsx"
        _frame().to_excel(xlsx, index=False)
        # positive control: an import that completes with nothing else opened meanwhile is opened
        w.import_path(str(xlsx))
        fn, done = ios.pop()
        done(fn())
        imported = st.project
        assert imported is not None and imported.dataset.n_rows == len(_frame())
        st.dirty = False
        # an import still running when another project (with unsaved changes) is opened
        w.import_path(str(xlsx))
        fn, done = ios.pop()
        b = _project(tmp_path, "b", SHIFT)
        st.set_project(b)
        st.dirty = True
        asked: list = []
        monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: asked.append(a[1]) or QMessageBox.Cancel))
        done(fn())
        assert asked and st.project is b                  # asked again; cancelled: B stays open
        monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Discard))
        w.import_path(str(xlsx))
        fn, done = ios.pop()
        st.set_project(b)                                  # replacement while running; the user discards B
        st.dirty = True
        done(fn())
        assert st.project is not b and st.project.dataset.n_rows == len(_frame())
    finally:
        w.state.dirty = False
        w.close()
