"""v1.8.0 44D keyboard and accessibility (MA-040), old pages: the audit of tests/v180_a11y.py on every page, proof that the
audit finds seeded defects, and the single corrections. Narrator and the real Windows style are checked by a person
(docs/v1.8.0/DISPLAY_CHECKLIST_v1.8.0.md)."""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402

import v180_a11y as A  # noqa: E402
import v180_layout as L  # noqa: E402
from tests.v180_gc import collector_guard  # noqa: E402, F401

FX = Path(__file__).parent / "fixtures"
GUI = Path(__file__).parents[1] / "src" / "statexplore" / "gui"


@pytest.fixture(scope="module")
def window(qapp, tmp_path_factory):
    """One main window with the four stored results of the v1.0 project (no R needed)."""
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    w.resize(1536, 785)
    w.show()
    qapp.processEvents()
    p = tmp_path_factory.mktemp("a11y") / "p.sxp"
    shutil.copy(FX / "v1_0_project.sxp", p)
    w.open_project(str(p))
    L.show_result(w)
    yield w
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _sections() -> list[str]:
    from statexplore.gui.main_window import SECTIONS

    return list(SECTIONS)


def _open(window, qapp, name: str):
    window.sidebar.setCurrentRow(_sections().index(name))
    qapp.processEvents()
    qapp.processEvents()
    return window.stack.currentWidget()


@pytest.mark.parametrize("name", _sections())
def test_ma040_page(window, qapp, name):
    A.assert_accessible(_open(window, qapp, name))


def test_ma040_a_page_on_its_own_can_be_audited(qtbot):
    """How the tests of a new page use the helper without a main window."""
    from statexplore.gui.pages.reliability import ReliabilityPage
    from statexplore.gui.state import AppState

    page = ReliabilityPage(AppState())
    qtbot.addWidget(page)
    page.resize(1200, 700)
    A.assert_accessible(A.prepare(page))
    page.state.shutdown_r()


def test_ma040_window_frame(window, qapp):
    _open(window, qapp, "Dashboard")
    A.assert_accessible(window, tabs=False)


@pytest.mark.parametrize("k", range(14))
def test_ma040_dialog(window, qapp, k):
    name, make = L.dialogs(window)[k]
    d = make()
    d.show()
    qapp.processEvents()
    try:
        A.assert_accessible(d)
    finally:
        d.close()
        d.deleteLater()


# ---- the audit finds what it is meant to find ---------------------------------------------------------------------------

def _seed(qtbot, build, keep_defaults: bool = False):
    """A window made by `build`, without the program's own defaults unless asked for."""
    from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

    app = QApplication.instance()
    menus = getattr(app, "_sx_exact_menus", None)
    if menus is not None and not keep_defaults:
        app.removeEventFilter(menus)
    try:
        w = QWidget()
        qtbot.addWidget(w)
        w.resize(400, 300)
        build(w, QVBoxLayout(w))
        w.show()
        qtbot.wait(20)
        return {f.rule for f in A.audit(w)}
    finally:
        if menus is not None and not keep_defaults:
            app.installEventFilter(menus)


def test_ma040_audit_reports_seeded_defects(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import (
        QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
        QTextBrowser, QWidget,
    )

    def table(rows=3, name="t"):
        t = QTableWidget(rows, 2)
        t.setAccessibleName(name)
        t.setHorizontalHeaderLabels(["a", "b"])
        return t

    def no_name(w, lay):
        lay.addWidget(QComboBox())

    def same_name(w, lay):
        for _ in range(2):
            e = QLineEdit()
            e.setAccessibleName("Limit")
            lay.addWidget(e)

    def loose_label(w, lay):
        row = QHBoxLayout()
        row.addWidget(QLabel("Confidence level"))
        c = QComboBox()
        c.setAccessibleName("Model")
        row.addWidget(c)
        lay.addLayout(row)

    def no_focus(w, lay):
        b = QPushButton("Run")
        b.setFocusPolicy(Qt.NoFocus)
        lay.addWidget(b)

    def trap_table(w, lay):
        lay.addWidget(table())
        lay.addWidget(QPushButton("Next"))

    def trap_text(w, lay):
        e = QPlainTextEdit()
        e.setAccessibleName("Notes")
        lay.addWidget(e)
        lay.addWidget(QPushButton("Next"))

    def wrong_order(w, lay):
        a, b, c = QPushButton("1"), QPushButton("2"), QPushButton("3")
        for x in (a, b, c):
            lay.addWidget(x)
        QWidget.setTabOrder(a, c)
        QWidget.setTabOrder(c, b)

    def no_ring(w, lay):
        b = QPushButton("Run")
        b.setStyleSheet("QPushButton { border: none; background: #dddddd; outline: none; }")
        lay.addWidget(b)

    def hidden_headers(w, lay):
        t = table()
        t.horizontalHeader().hide()
        lay.addWidget(t)

    def mouse_text(w, lay):
        v = QTextBrowser()
        v.setAccessibleName("Result")
        v.setHtml("<table><tr><th>b</th></tr><tr><td>1</td></tr></table>")
        lay.addWidget(v)

    def color_only(w, lay):
        t = table()
        it = QTableWidgetItem("ok")
        it.setBackground(QColor("#b0e0b0"))
        t.setItem(0, 0, it)
        lay.addWidget(t)

    def pale(w, lay):
        lay.addWidget(QLabel("<span style='color:#999999'>warning</span>"))

    for build, rule in ((no_name, "NAME"), (same_name, "NAME"), (loose_label, "LABEL"), (no_focus, "FOCUS"),
                        (trap_table, "TRAP"), (trap_text, "TRAP"), (wrong_order, "ORDER"), (no_ring, "RING"),
                        (hidden_headers, "TABLE"), (mouse_text, "TABLE"), (color_only, "COLOR"), (pale, "CONTRAST")):
        assert rule in _seed(qtbot, build), build.__name__


def test_ma040_contrast_formula_known_values():
    from PySide6.QtGui import QColor

    assert A.contrast(QColor("black"), QColor("white")) == pytest.approx(21.0)
    assert A.contrast(QColor("#767676"), QColor("white")) == pytest.approx(4.54, abs=0.005)      # the WCAG example pair
    assert A.contrast(QColor("#777777"), QColor("white")) < 4.5


# ---- single corrections ------------------------------------------------------------------------------------------------------

def test_ma040_defaults_apply_to_widgets_created_later(window, qtbot):
    """Forms are rebuilt and dialogs are made while the program runs: the defaults come with the first show."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPlainTextEdit, QSpinBox, QTableWidget, \
        QTextBrowser, QWidget

    w = QWidget()
    qtbot.addWidget(w)
    form = QFormLayout(w)
    row = QHBoxLayout()
    row.addWidget(QLabel("A & B:"))
    n = QSpinBox()
    row.addWidget(n)
    form.addRow(row)
    first, second = QSpinBox(), QSpinBox()
    pair = QHBoxLayout()
    pair.addWidget(first)
    pair.addWidget(second)
    form.addRow("Range", pair)
    box = QGroupBox("Predictors")
    from statexplore.gui.widgets.variable_selector import VariableSelector

    sel = VariableSelector()
    QHBoxLayout(box).addWidget(sel)
    form.addRow(box)
    t, view, text = QTableWidget(2, 2), QTextBrowser(), QPlainTextEdit()
    for x in (t, view, text):
        form.addRow(x)
    w.show()
    qtbot.waitExposed(w)
    assert n.accessibleName() == "A & B"
    assert first.accessibleName() == "Range"
    assert (sel.search.accessibleName(), sel.list.accessibleName()) == ("Predictors: search", "Predictors: variables")
    assert not t.tabKeyNavigation() and text.tabChangesFocus()
    assert view.textInteractionFlags() & Qt.TextSelectableByKeyboard and view.accessibleName() == "Results"


def test_ma040_result_text_can_be_copied_with_the_keyboard(window, qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    page = _open(window, qapp, "Analysis Builder")
    out = page.output
    assert "Linear regression" in out.toPlainText()
    out.setFocus(Qt.TabFocusReason)
    QTest.keyClick(out, Qt.Key_Home, Qt.ControlModifier)
    QTest.keyClick(out, Qt.Key_A, Qt.ControlModifier)
    assert out.textCursor().selectedText().strip()


def test_ma040_tab_order_follows_a_rebuilt_form(window, qapp):
    """The Analysis Builder makes new variable slots for every analysis; Qt appends them at the end of the Tab order."""
    page = _open(window, qapp, "Analysis Builder")
    from statexplore.analysis.builders import BY_KEY

    for key in [*list(BY_KEY)[:6], "lm"]:
        page.select_analysis(key)
        qapp.processEvents()
        assert not [f for f in A.keyboard_findings(page)], key


def test_ma040_ma039_every_analysis_form(window, qapp):
    """The form of every analysis of the Analysis Builder: names, tables and layout."""
    from statexplore.analysis.builders import BY_KEY

    page, bad = _open(window, qapp, "Analysis Builder"), []
    for key in BY_KEY:
        page.select_analysis(key)
        qapp.processEvents()
        qapp.processEvents()
        bad += [f"{key}: {f}" for f in A.name_findings(page) + A.table_findings(page) + L.layout_findings(page)]
    page.select_analysis("lm")
    assert len(BY_KEY) > 40 and not bad, "\n".join(bad)


def test_ma040_data_grid_status_is_not_color_alone(window, qapp):
    from PySide6.QtCore import Qt

    from statexplore.gui.models import DataPreviewModel

    ds = window.state.dataset
    m = DataPreviewModel(ds)
    name = next(iter(ds.variables))
    col = list(ds.variables).index(name)
    m._keep = [False] + [True] * (ds.n_rows - 1)
    out, normal = m.index(0, col), m.index(1, col)
    assert m.data(out, Qt.FontRole).italic() and "excluded" in m.data(out, Qt.AccessibleDescriptionRole)
    assert A.contrast(m.data(out, Qt.ForegroundRole), A.QColor("white")) >= 4.5
    assert all(m.data(normal, r) is None for r in (Qt.FontRole, Qt.ForegroundRole, Qt.AccessibleDescriptionRole))


def test_ma040_text_colors_in_the_source_have_enough_contrast():
    """Every fixed text color of the pages on the page background of Windows (#f0f0f0), also for messages that no test
    can bring up. `result_view.py` is shown on white only and shares its text with stored reports."""
    from PySide6.QtGui import QColor

    dark_background = {"#dfe9f5", "#7d8ea3"}          # the navigation list (its own test below)
    bad = []
    for path in GUI.rglob("*.py"):
        base = QColor("white" if path.name == "result_view.py" else "#f0f0f0")
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            found = re.findall(r"(?<![-\w])color:\s*(#[0-9a-fA-F]{3,6})\b", line)
            if re.match(r"\s*col(o(u)?r)?\s*=", line):
                found += re.findall(r"#[0-9a-fA-F]{6}\b", line)
            for c in found:
                if c not in dark_background and A.contrast(QColor(c), base) < 4.5:
                    bad.append(f"{path.name}:{no} {c} {A.contrast(QColor(c), base):.2f}:1")
    assert not bad, bad
    assert A.contrast(QColor("#dfe9f5"), QColor("#12263f")) >= 4.5
    assert A.contrast(QColor("white"), QColor("#2b5d8c")) >= 4.5


def test_ma040_light_colors_are_requested_at_the_start():
    """All colors are chosen for a light page; the start asks Qt for the light scheme (the offscreen platform has no
    schemes, so the effect itself is on the attended checklist)."""
    text = (GUI.parent / "__main__.py").read_text(encoding="utf-8")
    assert "setColorScheme(Qt.ColorScheme.Light)" in text
