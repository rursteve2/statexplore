"""W1.09 B-09: Analysis Builder favourites / recents / drafts (preferences, separate from statistical identity),
consistent result actions with disabled reasons, sortable table copy / export of stored values, keyboard access, and
no stale late updates / repeated signals / cancel. No R is run: the R submission is replaced by a recorder, so the
tests exercise exactly the page's own callbacks."""
from __future__ import annotations

import csv
import io
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _dataset(tmp_path, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    p.write_bytes(b"y,z,g\n1.5,2,a\n2.25,3,b\n3.0,1,a\n4.75,5,b\n2.5,2,a\n3.25,4,b\n")
    return import_file(p)


def _settings(tmp_path):
    from PySide6.QtCore import QSettings

    return QSettings(str(tmp_path / "prefs.ini"), QSettings.IniFormat)   # never the user's registry (lessons)


@pytest.fixture
def page(qtbot, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    state = AppState()
    state.settings = _settings(tmp_path)
    state.calls = []
    state.run_r = lambda fn, ok, err: state.calls.append((fn, ok, err))    # recorder: no R
    pg = AnalysisBuilderPage(state)
    qtbot.addWidget(pg)
    state.set_project(Project(_dataset(tmp_path)))
    yield pg
    from PySide6.QtCore import Qt                    # v1.7.1: a simulated Ctrl+Shift+N leaves the application's keyboard
    from PySide6.QtTest import QTest                 # state at Shift; a later test's selectRow() then selects nothing

    QTest.keyRelease(pg, Qt.Key_Shift, Qt.NoModifier)


def _activate(pg, qtbot):
    """Shortcuts need an active window (offscreen Qt included)."""
    pg.show()
    pg.activateWindow()
    qtbot.waitExposed(pg)
    qtbot.waitUntil(lambda: pg.isActiveWindow(), timeout=3000)
    pg.tree.setFocus()


def _fill_welch(pg):
    from PySide6.QtCore import Qt

    items = [pg.tree.topLevelItem(i).child(j) for i in range(pg.tree.topLevelItemCount())
             for j in range(pg.tree.topLevelItem(i).childCount())]
    pg.tree.setCurrentItem(next(it for it in items if it.data(0, Qt.UserRole) == "t_welch"))  # also on the old page
    pg.slot_widgets["dependent"].combo.setCurrentIndex(pg.slot_widgets["dependent"].combo.findData("y"))
    pg.slot_widgets["group"].combo.setCurrentIndex(pg.slot_widgets["group"].combo.findData("g"))


def _result(kind="t_welch", title="Welch t-test", status=Status.OK, tables=None):
    return AnalysisResult(kind=kind, title=title, engine=EngineInfo("R", "R 4.x"), script="x <- 1", inputs={},
                          status=status, tables=tables if tables is not None else
                          [Table("T", ["term", "estimate", "p"], [["a", 0.1234567890123, 1e-12], ["b", None, 0.5],
                                                                   ["c", -2.0, 0.04]])])


# ---- favourites / recents -------------------------------------------------------------------------------------------
def test_favourites_and_recents_are_preferences_not_results(page, qtbot, tmp_path):
    from PySide6.QtCore import Qt

    from statexplore.core.identity import content_id, view_id
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage

    ds = page.state.dataset
    ids = (content_id(ds), view_id(ds))
    page.select_analysis("mann_whitney")
    _activate(page, qtbot)
    qtbot.keyClick(page.tree, Qt.Key_D, Qt.ControlModifier)            # Ctrl+D: favourite
    assert page.prefs.favourites() == ["mann_whitney"] and page.fav_btn.text() == "★"
    assert page._item("mann_whitney").text(0).startswith("★")
    _fill_welch(page)
    page._run()
    assert page.prefs.recents() == ["t_welch"]
    # a preference with a key this version does not know is kept on disk, not offered
    from statexplore.gui.preferences import _load_list, _store_list
    _store_list(page.state.settings, "builder/favourites", ["future_method", "mann_whitney"])
    # persisted: a new page over the same settings shows them in the quick list
    other = AnalysisBuilderPage(page.state)
    qtbot.addWidget(other)
    entries = [other.quick.itemData(i) for i in range(other.quick.count())]
    assert entries == [None, "mann_whitney", "t_welch"]
    assert _load_list(page.state.settings, "builder/favourites") == ["future_method", "mann_whitney"]
    other.quick.activated.emit(2)
    assert other.spec.key == "t_welch"
    # never part of the statistical record
    assert page.state.project.results == [] and "builder" not in str(page.state.project.settings)
    assert (content_id(ds), view_id(ds)) == ids


def test_damaged_preference_is_ignored(tmp_path):
    from statexplore.gui.preferences import BuilderPreferences

    s = _settings(tmp_path)
    s.setValue("builder/favourites", "{not json")
    p = BuilderPreferences(s, {"t_welch"})
    assert p.favourites() == []
    assert p.toggle_favourite("t_welch") and p.favourites() == ["t_welch"]


def test_recents_are_most_recent_first_and_bounded(tmp_path):
    from statexplore.gui.preferences import MAX_RECENTS, BuilderPreferences

    p = BuilderPreferences(_settings(tmp_path))
    for i in range(MAX_RECENTS + 3):
        p.add_recent(f"k{i}")
    p.add_recent("k5")
    r = p.recents()
    assert r[0] == "k5" and len(r) == MAX_RECENTS and r.count("k5") == 1


# ---- drafts ----------------------------------------------------------------------------------------------------------
def test_draft_roundtrip_through_a_saved_project(page, tmp_path, qtbot):
    from statexplore.core.identity import content_id, view_id
    from statexplore.core.project import Project

    _fill_welch(page)
    page.option_widgets["conf"].setValue(0.9)
    page.option_widgets["alternative"].setCurrentIndex(page.option_widgets["alternative"].findData("less"))
    assert not page.load_draft_btn.isEnabled() and "no saved draft" in page.load_draft_btn.toolTip()
    ids = (content_id(page.state.dataset), view_id(page.state.dataset))
    page._save_draft()
    assert page.load_draft_btn.isEnabled() and page.state.dirty
    assert (content_id(page.state.dataset), view_id(page.state.dataset)) == ids and page.state.project.results == []
    path = tmp_path / "p.sxp"
    page.state.project.save(path)
    page.state.set_project(Project.open(path))
    page.select_analysis("t_welch")
    for slot in ("dependent", "group"):
        page.slot_widgets[slot].combo.setCurrentIndex(0)
    page.option_widgets["conf"].setValue(0.95)
    assert page._values()[0] == {"dependent": [], "group": []}
    assert page._load_draft() == []
    vars_, opts = page._values()
    assert vars_ == {"dependent": ["y"], "group": ["g"]}
    assert opts["conf"] == pytest.approx(0.9) and opts["alternative"] == "less"
    assert not page.state.calls                    # loading a draft never runs anything


def test_draft_with_a_variable_that_no_longer_fits_names_it(page):
    from statexplore.gui.preferences import make_draft, save_draft

    save_draft(page.state.project, make_draft("t_welch", {"dependent": ["gone"], "group": ["g"]},
                                              {"conf": 0.95, "alternative": "nonsense"}))
    page.select_analysis("t_welch")
    skipped = page._load_draft()
    assert "dependent: gone" in skipped and "option alternative = nonsense" in skipped
    assert page._values()[0] == {"dependent": [], "group": ["g"]}
    assert "not restored" in page.draft_note.text()


# ---- result actions ---------------------------------------------------------------------------------------------------
def test_disabled_actions_state_their_reason(page):
    for key in ("code", "copy", "tables"):
        btn = page.actions.buttons[key]
        assert not btn.isEnabled() and btn.toolTip().startswith("Unavailable: no result yet")
    assert "no result yet" in page.actions.reasons.text()
    page._show(_result(status=Status.FAILED, tables=[]), {})
    assert page.code_btn.isEnabled()
    assert not page.copy_btn.isEnabled() and "no tables (status FAILED)" in page.copy_btn.toolTip()
    page._show(_result(), {})
    assert all(b.isEnabled() for k, b in page.actions.buttons.items() if k != "plots")
    assert not page.plots_btn.isEnabled() and page.actions.reasons.text().startswith("Plots: this result has no plot data")
    from statexplore.gui.widgets.result_actions import ResultActions

    ra = ResultActions()
    ra.add("x", "X", "help", lambda: None)
    with pytest.raises(ValueError):
        ra.set_state("x", False)                   # a disabled action without a reason is a programming error


def test_tables_dialog_sorts_copies_and_exports_stored_values(page, qtbot, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.widgets.result_actions import ResultTablesDialog

    dlg = ResultTablesDialog(_result(), page)
    qtbot.addWidget(dlg)
    dlg.view.sortByColumn(1, Qt.AscendingOrder)
    col = [dlg.proxy.index(r, 1).data(Qt.UserRole) for r in range(dlg.proxy.rowCount())]
    assert col == [-2.0, 0.1234567890123, None]                  # numeric order, missing last
    dlg.view.sortByColumn(1, Qt.DescendingOrder)
    assert [dlg.proxy.index(r, 1).data(Qt.UserRole) for r in range(3)] == [0.1234567890123, -2.0, None]
    dlg.copy()
    lines = QApplication.clipboard().text().splitlines()
    assert lines[0] == "term\testimate\tp" and lines[1] == "a\t0.1234567890123\t1e-12" and lines[3] == "b\t\t0.5"
    out = tmp_path / "t.csv"
    dlg.export(str(out))
    rows = list(csv.reader(io.StringIO(out.read_text(encoding="utf-8"))))
    assert rows == [["term", "estimate", "p"], ["a", "0.1234567890123", "1e-12"], ["b", "", "0.5"],
                    ["c", "-2.0", "0.04"]]                         # stored order and full precision


def test_history_can_be_sorted(page):
    p = page.state.project
    for title, st in (("B test", Status.OK), ("A test", Status.FAILED), ("C test", Status.WARNING)):
        p.add_result(_result(title=title, status=st, tables=[]))
    page._refresh_history()
    titles = lambda: [page.history.itemText(i).split(" — ")[1].split(" [")[0] for i in range(page.history.count())]  # noqa: E731
    assert titles() == ["C test", "A test", "B test"]
    page.history_order.setCurrentIndex(page.history_order.findData("analysis"))
    assert titles() == ["A test", "B test", "C test"]
    page.history_order.setCurrentIndex(page.history_order.findData("status"))
    assert titles() == ["A test", "C test", "B test"]


# ---- stale updates, repeated signals, cancel -------------------------------------------------------------------------
def test_late_result_of_a_closed_project_is_not_recorded_in_the_new_one(page, tmp_path):
    """Red on the pre-B-09 page: the late callback added the old project's result to whichever project was open."""
    from statexplore.core.project import Project

    _fill_welch(page)
    page.run_btn.click()
    assert len(page.state.calls) == 1
    _fn, ok, _err = page.state.calls[0]
    new = Project(_dataset(tmp_path, "other.csv"))
    page.state.set_project(new)
    ok((_result(), {}))
    assert new.results == [] and page.current is None
    assert page.output.toPlainText() == ""


def test_repeated_run_requests_start_one_fit(page):
    """Red on the pre-B-09 page: a second Run request while the first was pending submitted a second R task."""
    _fill_welch(page)
    page._run()
    page._run()
    assert len(page.state.calls) == 1
    _fn, ok, _err = page.state.calls[0]
    ok((_result(), {}))
    assert len(page.state.project.results) == 1
    page._run()                                   # after completion a new run is accepted again
    assert len(page.state.calls) == 2


def test_cancel_is_reported_without_a_modal_and_releases_the_page(page, qtbot, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox

    cancelled = []
    monkeypatch.setattr(page.state, "cancel_r", lambda *_task: cancelled.append(1))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: pytest.fail("modal dialog on a user cancel"))
    _fill_welch(page)
    _activate(page, qtbot)
    page._run()
    assert page.cancel_btn.isEnabled()
    qtbot.keyClick(page.tree, Qt.Key_Escape)
    assert cancelled == [1]
    _fn, _ok, err = page.state.calls[0]
    err("Cancelled by the user: the R computation was stopped and no result was recorded. R restarts on next use.")
    assert not page.cancel_btn.isEnabled() and page._pending is None and "Cancelled" in page.output.toPlainText()
    assert page.state.project.results == []


# ---- keyboard ---------------------------------------------------------------------------------------------------------
def test_keyboard_navigation_and_help(page, qtbot):
    from PySide6.QtCore import Qt

    from statexplore.gui.pages.analysis_builder import KEYS

    _activate(page, qtbot)
    qtbot.keyClick(page.tree, Qt.Key_K, Qt.ControlModifier)
    assert page.analysis_search.hasFocus()
    qtbot.keyClicks(page.analysis_search, "mann whitney")
    qtbot.keyClick(page.analysis_search, Qt.Key_Return)
    assert page.spec.key == "mann_whitney" and page.tree.hasFocus()
    page.analysis_search.setText("rank")
    page.analysis_search.setFocus()
    qtbot.keyClick(page.analysis_search, Qt.Key_Down)
    assert page.tree.hasFocus()
    qtbot.keyClick(page.tree, Qt.Key_F1)
    text = page.keys_box.text()
    assert all(k in text for k, _a, _t in KEYS)
    page.keys_box.close()
    before = page.split.sizes()[0]
    qtbot.keyClick(page.tree, Qt.Key_N, Qt.ControlModifier | Qt.ShiftModifier)
    assert page.split.sizes()[0] == 0 and page.nav_btn.text() == "Show analysis list"
    page._toggle_navigation()
    assert page.split.sizes()[0] > 0 and before > 0
    assert set(page._shortcuts) == {a for _k, a, _t in KEYS}


def test_report_action_opens_offline_text_without_r(page):
    assert not page.report_btn.isEnabled() and "no result yet" in page.report_btn.toolTip()
    page._show(_result(), {})
    assert page.report_btn.isEnabled()
    page._open_report()
    dlg = page.report_dialog
    assert dlg.report is not None and "Results" in dlg.report.sections
    assert page.state.calls == []                     # opening and re-rendering never submits R work
    dlg.level.setCurrentIndex(dlg.level.findData("advanced"))
    assert page.state.calls == []


def test_plots_action_reason_for_results_without_plot_data(page):
    page._show(_result(), {})
    assert not page.plots_btn.isEnabled() and "not refitted" in page.plots_btn.toolTip()
    r = _result(kind="ancova")
    page._show(r, {})
    assert not page.plots_btn.isEnabled() and "no standard plots are defined" in page.plots_btn.toolTip()
    r = _result()
    r.n_used = 4
    r.values["plot_data"] = {"schema": "sx-plot-data/1", "status": "ok", "kind": "two_groups", "n": 4, "conf": 0.95,
                             "groups": ["a", "b"], "group_mean": [1.0, 2.0], "group_lo": [0.5, 1.5],
                             "group_hi": [1.5, 2.5], "raw_group": ["a", "a", "b", "b"], "raw_y": [1.0, 1.0, 2.0, 2.0],
                             "estimate": -1.0, "est_lo": -2.0, "est_hi": 0.0, "alternative": "two.sided"}
    page._show(r, {})
    assert page.plots_btn.isEnabled()
    page._open_plots()
    assert page.plots_dialog.choice.count() == 2 and page.state.calls == []
