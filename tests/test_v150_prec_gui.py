"""A11 display precision through the real GUI and the presentation-only invariants.

- the Settings control (real keyboard input) changes the policy, saves it as a preference and re-renders open result
  views and result tables in place; a view that a page replaced is never resurrected;
- View > Exact values and the context menus show / copy the exact stored values;
- rounding never changes sort order, decisions in report text, stored results, canonical digests, typed records,
  exact exports (CSV, XLSX, Copy tables) or the stored interpretation."""
from __future__ import annotations

import json
import os
import re
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.core import numfmt as nf  # noqa: E402
from statexplore.core.numfmt import Policy  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Table  # noqa: E402

POLICIES = [Policy(), Policy(mode="significant", sig=2), Policy(mode="fixed", decimals=1),
            Policy(mode="significant", sig=12, max_sig=12)]


@pytest.fixture(autouse=True)
def _restore():
    old = nf.get_policy()
    yield
    nf.set_policy(old)
    nf.set_exact_view(False)


def _result():
    return AnalysisResult(
        kind="lm", title="Linear regression (A11)", engine=EngineInfo("R", "R 4.x"), script="x <- 1",
        inputs={"options": {"conf": 0.95}}, n_used=40, id="a11gui", created_at="2026-12-11T00:00:00",
        tables=[Table("Coefficients", ["term", "estimate", "se", "t", "p", "ci_low", "ci_high"],
                      [["(Intercept)", 0.1234567890123, 0.05, 2.469, 0.0181234, 0.02219, 0.22472],
                       ["x", 1.23451, 0.00001, 123451.0, 1e-320, 1.23449, 1.2346],
                       ["z", -0.000123456, 1.2e-05, -10.288, 0.049996, -0.0001472, -0.0000997]]),
                Table("Model fit", ["R2", "adj_R2", "F", "df1", "df2", "p", "n"],
                      [[0.99996, 0.9999, 5000.5, 2, 37.4823, 1e-200, 40]])])


def _settings(tmp_path):
    from PySide6.QtCore import QSettings

    return QSettings(str(tmp_path / "prefs.ini"), QSettings.IniFormat)


def _row(view, first: str) -> list[str]:
    """The displayed coefficient row whose first cell is `first` (cell text as rendered)."""
    return next(r for r in _cells(view) if r and r[0] == first and len(r) == 7)


def _cells(view):
    from PySide6.QtGui import QTextCursor

    doc, out, seen, block = view.document(), [], set(), view.document().begin()
    while block.isValid():
        tab = QTextCursor(block).currentTable()
        if tab is not None and tab.firstPosition() not in seen:
            seen.add(tab.firstPosition())
            for r in range(tab.rows()):
                row = []
                for c in range(tab.columns()):
                    cell = tab.cellAt(r, c)
                    cur = cell.firstCursorPosition()
                    cur.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
                    row.append(cur.selectedText().strip())
                out.append(row)
        block = block.next()
    return out


@pytest.fixture
def window(qtbot, tmp_path):
    from conftest import close_main_window

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    st = AppState()
    st.settings = _settings(tmp_path)
    w = MainWindow(st)
    qtbot.addWidget(w)
    yield w
    close_main_window(w, qtbot)


def _choose_mode(qtbot, combo, key: str) -> None:
    """Real keyboard input on the combo box (Home, then Down until the mode is current)."""
    from PySide6.QtCore import Qt

    combo.setFocus()
    qtbot.keyClick(combo, Qt.Key_Home)
    for _ in range(combo.count()):
        if combo.currentData() == key:
            return
        qtbot.keyClick(combo, Qt.Key_Down)
    assert combo.currentData() == key


def test_A11_gui_settings_change_rerenders_views_saves_preference_keeps_sort(window, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTextBrowser

    from statexplore.gui import preferences
    from statexplore.gui.result_view import render
    from statexplore.gui.widgets.result_actions import ResultTablesDialog

    res = _result()
    before = json.dumps(res.to_dict(), sort_keys=True)
    view = QTextBrowser()
    qtbot.addWidget(view)
    render(view, res, {})
    assert _row(view, "(Intercept)")[1] == "0.1235"                  # default adaptive
    dlg = ResultTablesDialog(res, window)
    qtbot.addWidget(dlg)
    dlg.view.sortByColumn(1, Qt.AscendingOrder)
    order0 = [dlg.proxy.index(r, 0).data(Qt.DisplayRole) for r in range(dlg.proxy.rowCount())]
    assert dlg.proxy.index(order0.index("(Intercept)"), 1).data(Qt.DisplayRole) == "0.1235"

    ctl = window.pages["Settings"].precision
    _choose_mode(qtbot, ctl.mode, "significant")
    ctl.sig.setFocus()
    ctl.sig.selectAll()
    qtbot.keyClicks(ctl.sig, "2")
    qtbot.keyClick(ctl.sig, Qt.Key_Enter)
    assert nf.get_policy().mode == "significant" and nf.get_policy().sig == 2
    assert _row(view, "(Intercept)")[1] == "0.12"                    # the open view re-rendered in place
    order1 = [dlg.proxy.index(r, 0).data(Qt.DisplayRole) for r in range(dlg.proxy.rowCount())]
    assert order1 == order0                                # sort unchanged by the new display text
    assert dlg.proxy.index(order1.index("(Intercept)"), 1).data(Qt.DisplayRole) == "0.12"
    saved = preferences.load_display_policy(window.state.settings)
    assert (saved.mode, saved.sig) == ("significant", 2)
    assert json.dumps(res.to_dict(), sort_keys=True) == before

    _choose_mode(qtbot, ctl.mode, "fixed")
    assert ctl.decimals.isEnabled() and not ctl.sig.isEnabled()
    assert _row(view, "(Intercept)")[1] == "0.123"                   # fixed, 3 decimals (the default decimals)


def test_A11_gui_exact_view_action_and_copy_exact_values(window, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QTextBrowser

    from statexplore.analysis.interpret import tables_tsv
    from statexplore.gui.result_view import render
    from statexplore.gui.widgets import precision
    from statexplore.gui.widgets.result_actions import ResultTablesDialog

    res = _result()
    view = QTextBrowser()
    qtbot.addWidget(view)
    render(view, res, {})
    dlg = ResultTablesDialog(res, window)
    qtbot.addWidget(dlg)
    window.act_exact.trigger()                              # View > Exact values
    assert nf.exact_view() is True
    assert _row(view, "(Intercept)")[1] == "0.1234567890123"
    assert _row(view, "x")[4] == "1e-320"
    assert dlg.proxy.index(0, 1).data(Qt.DisplayRole) == "0.1234567890123"
    # context menu of the result table: Copy exact values of the selected cells
    dlg.view.selectionModel().select(dlg.proxy.index(0, 1), dlg.view.selectionModel().SelectionFlag.Select)
    menu = precision.ExactViewMenus.menu_for(dlg.view)
    act = next(a for a in menu.actions() if a.text() == precision.COPY_EXACT)
    window.act_exact.trigger()                              # back to the display precision: the copy stays exact
    assert dlg.proxy.index(0, 1).data(Qt.DisplayRole) == "0.1235"
    act.trigger()
    assert QApplication.clipboard().text() == "0.1234567890123"
    shown = next(a for a in precision.ExactViewMenus.menu_for(dlg.view).actions() if a.text() == "Copy")
    shown.trigger()
    assert QApplication.clipboard().text() == "0.1235"
    # context menu of the result view: Copy tables with exact values (= the Copy tables TSV, repr)
    menu = precision.ExactViewMenus.menu_for(view)
    next(a for a in menu.actions() if a.text() == precision.COPY_TABLES_EXACT).trigger()
    assert QApplication.clipboard().text() == tables_tsv(res)
    tog = next(a for a in menu.actions() if a.text() == precision.EXACT_TEXT)
    tog.trigger()
    assert nf.exact_view() is True and window.act_exact.isChecked()
    tog.setChecked(False)
    assert not window.act_exact.isChecked()


def test_A11_replaced_view_is_not_resurrected_on_policy_change(qtbot):
    from PySide6.QtWidgets import QTextBrowser

    from statexplore.gui.result_view import render, rendered_result

    view = QTextBrowser()
    qtbot.addWidget(view)
    render(view, _result(), {})
    assert rendered_result(view) is not None
    view.setHtml("<p>another project's page</p>")
    nf.set_policy(Policy(mode="significant", sig=2))
    nf.set_exact_view(True)
    assert view.toPlainText() == "another project's page"
    assert rendered_result(view) is None


def test_A11_damaged_or_invalid_preference_gives_default(tmp_path):
    from statexplore.gui import preferences

    s = _settings(tmp_path)
    for raw in ("{not json", json.dumps({"schema": "other", "mode": "fixed"}),
                json.dumps({"schema": preferences.DISPLAY_SCHEMA, "mode": "pretty"}),
                json.dumps({"schema": preferences.DISPLAY_SCHEMA, "sig": 40}),
                json.dumps({"schema": preferences.DISPLAY_SCHEMA, "sig": "4"}),
                json.dumps({"schema": preferences.DISPLAY_SCHEMA, "unknown": 1})):
        s.setValue(preferences.DISPLAY_KEY, raw)
        assert preferences.load_display_policy(s) == Policy()
    preferences.save_display_policy(s, Policy(mode="fixed", decimals=5, apply_to_exports=True))
    assert preferences.load_display_policy(s) == Policy(mode="fixed", decimals=5, apply_to_exports=True)
    with pytest.raises(ValueError):
        preferences.save_display_policy(s, Policy(mode="pretty"))
    assert preferences.apply_display_policy(s) == nf.get_policy() == Policy(mode="fixed", decimals=5,
                                                                            apply_to_exports=True)


def test_A11_rounding_never_changes_sort_order_of_migrated_tables(qtbot):
    import random

    import pandas as pd
    from PySide6.QtCore import Qt

    from statexplore.gui.models import ResultFrameModel

    r = random.Random(11)
    vals = [1.0 + r.choice([-1, 1]) * 10.0 ** r.uniform(-12, -1) for _ in range(300)] + [None, float("nan"), 1e-320]
    ps = [10.0 ** r.uniform(-320, 0) for _ in range(len(vals))]
    frame = pd.DataFrame({"estimate": vals, "p": ps})
    m = ResultFrameModel(p_columns=("p",))
    m.set_frame(frame)
    orders = []
    for pol in POLICIES:
        nf.set_policy(pol)
        for col in (0, 1):
            for order in (Qt.AscendingOrder, Qt.DescendingOrder):
                m.sort(col, order)
                orders.append((pol, col, order, [m.source_row(i) for i in range(m.rowCount())]))
                texts = [m.index(i, col).data(Qt.DisplayRole) for i in range(m.rowCount())]
                assert all(t != "0" for t in texts)
    for pol, col, order, rows in orders:
        ref = next(o for p2, c2, d2, o in orders if (c2, d2) == (col, order))
        assert rows == ref
    # and the order is the order of the unrounded values (missing last)
    m.sort(0, Qt.AscendingOrder)
    got = [vals[m.source_row(i)] for i in range(m.rowCount())]
    finite = [v for v in got if v is not None and v == v]
    assert finite == sorted(finite)


def _shape(text: str) -> str:
    """Report text with every number replaced: what remains are the words, including every decision."""
    return re.sub(r"[-−]?\d+(,\d{3})*(\.\d+)?(e[+-]?\d+)?", "#", text)


def test_A11_rounding_never_changes_decisions_in_report_text():
    from statexplore.analysis import reporting as rep

    res = _result()
    shapes = set()
    for pol in POLICIES:
        nf.set_policy(pol)
        shapes.add(tuple(_shape(rep.render(res, lvl, st).text()) for lvl in rep.LEVELS for st in rep.STYLES))
    assert len(shapes) == 1


def test_A11_stored_records_digests_and_exact_exports_unchanged(qtbot, tmp_path):
    import openpyxl
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis.interpret import brief, tables_tsv
    from statexplore.core.identity import digest
    from statexplore.core.importers import import_file
    from statexplore.export import exporters
    from statexplore.gui.result_view import build_html

    res = _result()
    d = tmp_path / "d.csv"
    d.write_bytes(b"y,x\n0.1234567890123,1e-320\n2.5,3\n")
    ds = import_file(d)
    out = []
    for i, pol in enumerate(POLICIES):
        nf.set_policy(pol)
        for ev in (False, True):
            nf.set_exact_view(ev)
            build_html(QTextDocument(), res, {})              # rendering never touches the result
            tag = f"{i}{int(ev)}"
            exporters.write_xlsx([res], tmp_path / f"t{tag}.xlsx")
            exporters.export_data_csv(ds, tmp_path / f"d{tag}.csv")
            wb = openpyxl.load_workbook(tmp_path / f"t{tag}.xlsx")
            cells = [[c.value for c in row] for ws in wb.worksheets for row in ws.iter_rows()]
            fresh = replace(res, values={})                   # an interpretation is built and STORED at fit time
            out.append((json.dumps(res.to_dict(), sort_keys=True), digest([res.to_dict()]), tables_tsv(res),
                        (tmp_path / f"d{tag}.csv").read_bytes(), json.dumps(cells, default=str), brief(fresh)))
    assert len(set(out)) == 1
    xl = json.loads(out[0][4])
    assert 0.1234567890123 in [v for row in xl for v in row]   # full precision in the Excel export
    assert out[0][3].splitlines()[1].startswith(b"0.1234567890123")


def test_A11_typed_record_unchanged_by_display_policy():
    from statexplore.core.typed_result import TypedResultError, typeable, typed_record

    res = _result()
    assert typeable(res.kind)
    recs = set()
    for pol in POLICIES:
        nf.set_policy(pol)
        nf.set_exact_view(pol.mode == "fixed")
        try:
            recs.add(json.dumps(typed_record(res, "derived"), sort_keys=True, default=str))
        except TypedResultError as e:      # the derivation may refuse a synthetic result; it must refuse identically
            recs.add("refused: " + str(e))
    assert len(recs) == 1
