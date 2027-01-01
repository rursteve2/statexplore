"""v1.9.0 (SX19-I07): a result of the new analyses is out of date when the data it used change; it stays readable and is not exported."""
from __future__ import annotations

import pytest

from statexplore.core import data_used as U
from statexplore.core.derive import DerivedSpec, FilterSpec
from statexplore.core.project import Project
from statexplore.export import exporters
from statexplore.export.bundle import ExportError
from tests.test_v190_counts_accuracy_integration import result


def blocked(p, r, out, words):
    with pytest.raises(ExportError, match="out of date"):
        exporters.export(p, [r.id], out, {"xlsx"})
    assert words in U.problem(r, p.dataset) and not out.exists()


@pytest.mark.r
def test_I07_filter_mapping_and_values(r_session, tmp_path, qtbot):
    ds, r, art, _ = result(r_session, tmp_path / "d", "roc_one")
    p = Project(ds)
    p.add_result(r, art)
    assert r.values[U.KEY]["names"] and U.problem(r, ds) == ""
    p.save(tmp_path / "a.sxproj")
    q = Project.open(tmp_path / "a.sxproj")
    assert U.problem(q.results[0], q.dataset) == ""                         # the same after saving and opening

    ds.add_derived(DerivedSpec("unrelated", "square", ["long_score"]))
    assert U.problem(r, ds) == ""                                          # a new variable changes nothing for this result
    assert exporters.export(p, [r.id], tmp_path / "ok", {"xlsx"})

    ds.add_filter(FilterSpec("short_score", ">", 1))
    blocked(p, r, tmp_path / "x1", "other rows")
    assert r.tables and p.typed_record(r)[0] is not None                    # still readable
    ds.remove_filter(0)
    assert U.problem(r, ds) == ""                                          # restored: current again

    levels = ds.levels("rating")
    ds.set_variable_field("rating", "category_order", levels[::-1])
    blocked(p, r, tmp_path / "x2", "coding, labels")
    ds.set_variable_field("rating", "category_order", levels)
    assert U.problem(r, ds) == ""
    ds.set_variable_field("short_score", "measure", "ordinal")
    blocked(p, r, tmp_path / "x3", "coding, labels")


@pytest.mark.r
def test_I07_changed_values(r_session, tmp_path):
    import pandas as pd

    from tests import test_v190_accuracy as A

    d = pd.read_csv(A.FX / "roc200.csv")
    (tmp_path / "b").mkdir()
    r = A.run(r_session, A.load(tmp_path, "roc200"), "dx_roc", score="scoreA")
    col = d["scoreA"].copy()
    col.iloc[1] = col.iloc[1] + 1
    assert "values" in U.problem(r, A.load(tmp_path / "b", "roc200", scoreA=col))
    assert U.problem(r, A.load(tmp_path / "b", "roc200", scoreB=0)) == ""         # a column that this result did not use


def test_I07_every_new_analysis_records_what_it_used():
    from statexplore.analysis.builders import BY_KEY

    new = {k: s for k, s in BY_KEY.items() if k.startswith(("surv_", "cnt_", "dx_"))}
    assert len(new) == 11 and all(s.track_data for s in new.values()) and not any(s.track_data for k, s in BY_KEY.items() if k not in new)


@pytest.mark.r
def test_I07_pages_say_why(r_session, qtbot, tmp_path):
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    ds, r, art, _ = result(r_session, tmp_path / "d", "roc_one")
    w = MainWindow(AppState())
    qtbot.addWidget(w)
    try:
        w.state.set_project(Project(ds))
        w.state.project.add_result(r, art)
        ab, st = w.pages["Analysis Builder"], w.pages["Visualization Studio"] if "Visualization Studio" in w.pages else None
        ab._show(r, art)
        assert "out of date" not in ab.status_note.text()
        ds.add_filter(FilterSpec("short_score", ">", 1))
        w.state.metadata_changed.emit()
        assert "out of date" in ab.status_note.text() and "Area under the curve" in ab.output.toPlainText()
        from statexplore.gui.pages.reports import _data_mark

        assert "PREVIOUS result" in _data_mark(w.state.project, r)
        ds.remove_filter(0)
        w.state.metadata_changed.emit()
        assert "out of date" not in ab.status_note.text() and _data_mark(w.state.project, r) == ""
    finally:
        w.state.dirty = False
        w.close()


@pytest.mark.r
def test_I07_reference_category_and_damaged_record(r_session, tmp_path):
    from tests import test_v190_accuracy as A

    r = A.run(r_session, A.load(tmp_path, "roc200"), "dx_roc", score="scoreA")
    ds = A.load(tmp_path, "roc200")
    n = next(x for x in r.values[U.KEY]["names"] if ds.var(x).is_categorical)
    first, last = ds.levels(n)[0], ds.levels(n)[-1]
    ds.set_variable_field(n, "reference_level", last)
    assert "reference category" in U.problem(r, ds)
    ds.set_variable_field(n, "reference_level", None)
    assert U.problem(r, ds) == "" and first != last
    for bad in (5, [["x"]], None):
        r.values[U.KEY]["names"] = bad
        assert "damaged" in U.problem(r, ds)


@pytest.mark.r
def test_I07_change_while_R_calculates(r_session, tmp_path, monkeypatch):
    """The record describes the data R read, not the data at the end of the run."""
    from tests import test_v190_accuracy as A

    ds, real = A.load(tmp_path, "roc200"), type(r_session.worker).run
    n = len(ds.raw)

    def slow(self, script, **k):
        out = real(self, script, **k)
        if k.get("isolate"):
            ds.add_filter(FilterSpec("scoreA", ">", float(ds.raw["scoreA"].median())))
        return out
    monkeypatch.setattr(type(r_session.worker), "run", slow)
    r = A.run(r_session, ds, "dx_roc", score="scoreA")
    monkeypatch.undo()
    assert ds.n_rows_filtered < n and "other rows" in U.problem(r, ds)
    assert r.values["sample_flow"]["analysed_rows"] == r.n_used > ds.n_rows_filtered      # the flow of the rows R used
    ds.remove_filter(0)
    assert U.problem(r, ds) == ""


@pytest.mark.r
def test_I07_windows_of_the_page_refuse(r_session, qtbot, tmp_path):
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    ds, r, art, _ = result(r_session, tmp_path / "d", "roc_one")
    w = MainWindow(AppState())
    qtbot.addWidget(w)
    try:
        w.state.set_project(Project(ds))
        w.state.project.add_result(r, art)
        ab = w.pages["Analysis Builder"]
        ab._show(r, art)
        ab._open_tables(), ab._open_report()
        assert not ab.plots_btn.isEnabled()                                 # the new analyses have no plots window
        out = {k: tmp_path / k for k in ("t.csv", "r.txt")}

        def all_of_them():
            ab.tables_dialog.export(str(out["t.csv"])), ab.report_dialog.export(str(out["r.txt"]))
            return [k for k, p in out.items() if p.exists()]
        ds.add_filter(FilterSpec("short_score", ">", 1))
        w.state.metadata_changed.emit()
        QApplication.clipboard().setText("before")
        assert all_of_them() == []
        ab._copy_tables(), ab.tables_dialog.copy(), ab.report_dialog.copy(whole=True)
        from statexplore.gui.widgets import precision as PR

        def menus():
            return [a.isEnabled() for m in (PR.ExactViewMenus.menu_for(ab.output), PR.ExactViewMenus.menu_for(ab.tables_dialog.view))
                    for a in m.actions() if a.text() in (PR.COPY_TABLES_EXACT, PR.COPY_EXACT)]
        assert menus() == [False, False]
        assert QApplication.clipboard().text() == "before" and "out of date" in ab.status_note.text()
        assert all("out of date" in d.status.text() for d in (ab.tables_dialog, ab.report_dialog))
        ds.remove_filter(0)
        w.state.metadata_changed.emit()
        assert all_of_them() == list(out) and menus() == [True, True]
    finally:
        w.state.dirty = False
        w.close()
