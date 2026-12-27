"""Reusable layout inspection (v1.8.0 44C, MA-039): what does not fit, overlaps or leaves the window.

`layout_findings(root)` looks at the widgets as they are laid out now. Run as a script it opens the main window with a
project on a simulated screen and writes the findings of every page (and every tab) as JSON; QT_SCALE_FACTOR is set by the
caller, one process for each scale:

    python tests/v180_layout.py <project.sxp> <out.json> [<picture folder>]

Simulated scaling only: the real Windows setting, its text size option and real fonts stay with the attended checklist.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractScrollArea, QAbstractSpinBox, QApplication, QComboBox, QGraphicsView, QLabel, QLineEdit,
    QScrollArea, QSplitter, QSplitterHandle, QStackedWidget, QTabBar, QWidget,
)

try:
    from v180_a11y import Finding, internal, plain, views, where
except ImportError:                     # as a script
    sys.path.insert(0, str(Path(__file__).parent))
    from v180_a11y import Finding, internal, plain, views, where

PLOT_MIN = (240, 160)                   # logical px below which a plot cannot be read
VIEW_MIN = (80, 60)                     # logical px below which a list, table or text shows about one line
TOL = 2                                 # logical px


def _in_scroll(w: QWidget, root: QWidget) -> QAbstractScrollArea | None:
    p = w.parentWidget()
    while p is not None and p is not root.parentWidget():
        if isinstance(p, QAbstractScrollArea):
            return p
        p = p.parentWidget()
    return None


def _label_clip(w: QLabel) -> str:
    if not w.text() or w.pixmap() is not None and not w.pixmap().isNull():
        return ""
    if w.wordWrap():
        need = w.heightForWidth(w.width())
        if need > w.height() + TOL:
            return f"the wrapped text needs {need} px in height, has {w.height()}"
        return ""
    need = w.sizeHint()
    if need.width() > w.width() + TOL:
        return f"the text needs {need.width()} px, has {w.width()}"
    if need.height() > w.height() + TOL:
        return f"the text needs {need.height()} px in height, has {w.height()}"
    return ""


def _all_rows_shown(w: QWidget) -> bool:
    """A short table is fine when every row is visible without scrolling."""
    m = w.model() if hasattr(w, "model") else None
    if m is None or not m.rowCount() or w.verticalScrollBar().maximum() > 0:
        return False
    return w.visualRect(m.index(m.rowCount() - 1, 0)).bottom() <= w.viewport().height()


def layout_findings(root: QWidget) -> list[Finding]:
    out: list[Finding] = []

    def add(rule: str, w: QWidget, detail: str) -> None:
        out.append(Finding(rule, where(w, root), detail))
    shown = [w for w in root.findChildren(QWidget) if w.isVisible() and not w.isWindow()]
    if root.minimumSizeHint().width() > root.width() + TOL or root.minimumSizeHint().height() > root.height() + TOL:
        add("PAGE", root, f"needs {root.minimumSizeHint().toTuple()}, has {root.size().toTuple()}")
    for w in shown:
        if internal(w) or isinstance(w, QSplitterHandle):
            continue
        p = w.parentWidget()
        if min(w.width(), w.height()) <= 0:
            if isinstance(w, (QAbstractButton, QLabel, QLineEdit, QComboBox)) \
                    and not (isinstance(w, QLabel) and not w.text()) and _pane_open(w, root):
                add("CLIP", w, "has no size")
            continue
        # text that does not fit its control
        if isinstance(w, QLabel):
            msg = _label_clip(w)
            if msg:
                add("CLIP", w, msg)
        elif isinstance(w, QAbstractButton) and w.text():
            need = w.minimumSizeHint()
            if need.width() > w.width() + TOL or need.height() > w.height() + TOL:
                add("CLIP", w, f"needs {need.toTuple()}, has {w.size().toTuple()}")
        elif isinstance(w, QComboBox):
            text = w.currentText()
            if w.height() + TOL < w.minimumSizeHint().height():
                add("CLIP", w, f"needs {w.minimumSizeHint().height()} px in height, has {w.height()}")
            if QFontMetrics(w.font()).horizontalAdvance(text) > w.width() - 24 and text not in (w.toolTip() or ""):
                add("CLIP", w, f"cut entry {text[:50]!r} without a tool tip")
        elif isinstance(w, QAbstractSpinBox):
            if w.width() + TOL < w.minimumSizeHint().width() or w.height() + TOL < w.minimumSizeHint().height():
                add("CLIP", w, f"needs {w.minimumSizeHint().toTuple()}, has {w.size().toTuple()}")
        elif isinstance(w, QLineEdit):
            if w.height() + TOL < w.minimumSizeHint().height() or w.width() < 40:
                add("CLIP", w, f"too small: {w.size().toTuple()}")
        elif isinstance(w, QTabBar):
            wide = sum(w.tabRect(i).width() for i in range(w.count()) if w.isTabVisible(i))
            if wide > w.width() + TOL and not w.usesScrollButtons():
                add("CLIP", w, f"tabs need {wide} px, have {w.width()}, and cannot scroll")
        # a control outside its container (a scroll area's content may be larger: it scrolls)
        if p is not None and w is not root and not isinstance(p, (QSplitter, QStackedWidget, QAbstractScrollArea)) \
                and not isinstance(p.parentWidget(), QAbstractScrollArea) and not internal(p):
            r = w.geometry()
            if (r.right() > p.width() + TOL or r.bottom() > p.height() + TOL or r.left() < -TOL or r.top() < -TOL) \
                    and _pane_open(p, root):
                add("OUTSIDE", w, f"{r.getRect()} in a container of {p.size().toTuple()}")
        if isinstance(w, QScrollArea) and w.widget() is not None and _pane_open(w, root):
            c, v = w.widget(), w.viewport()
            if c.width() > v.width() + TOL and w.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff:
                add("NOSCROLL", w, f"content {c.width()} px wide in {v.width()}, horizontal scrolling is off")
            if c.height() > v.height() + TOL and w.verticalScrollBarPolicy() == Qt.ScrollBarAlwaysOff:
                add("NOSCROLL", w, f"content {c.height()} px high in {v.height()}, vertical scrolling is off")
        if isinstance(w, QAbstractScrollArea) and not isinstance(w, (QScrollArea, QGraphicsView)) and w.isEnabled() \
                and _pane_open(w, root) and (w.width() < VIEW_MIN[0] or (w.height() < VIEW_MIN[1] and not _all_rows_shown(w))):
            add("CLIP", w, f"a list, table or text of only {w.size().toTuple()}")
        # a plot that is too small to read
        if (isinstance(w, QGraphicsView) or type(w).__name__ in PLOTS) and _pane_open(w, root):
            if w.width() < PLOT_MIN[0] or w.height() < PLOT_MIN[1]:
                add("PLOT", w, f"plot of only {w.size().toTuple()}")
    out += overlap_findings(root, shown)
    return out


PLOTS = {"PlotCanvas", "PayloadCanvas", "SimPlot", "PowerCurve", "PowerCurveMC", "PathDiagram", "PlotView", "ZoomView",
         "ImageView"}


def _pane_open(w: QWidget, root: QWidget) -> bool:
    """False inside a splitter pane that is closed on purpose (width or height 0)."""
    p = w
    while p is not None and p is not root:
        if isinstance(p.parentWidget(), QSplitter) and min(p.width(), p.height()) <= 0:
            return False
        p = p.parentWidget()
    return True


def overlap_findings(root: QWidget, shown: list[QWidget]) -> list[Finding]:
    out, by_parent = [], {}
    for w in shown:
        p = w.parentWidget()
        if p is None or p.layout() is None or p.layout().indexOf(w) < 0 and not _in_sublayout(p.layout(), w):
            continue
        by_parent.setdefault(p, []).append(w)
    for sib in by_parent.values():
        for i, a in enumerate(sib):
            for b in sib[i + 1:]:
                r: QRect = a.geometry().intersected(b.geometry())
                if r.width() > TOL and r.height() > TOL:
                    out.append(Finding("OVERLAP", where(a, root), f"overlaps {where(b, root)} by {r.size().toTuple()}"))
    return out


def _in_sublayout(lay, w: QWidget) -> bool:
    for i in range(lay.count()):
        sub = lay.itemAt(i).layout()
        if sub is not None and (sub.indexOf(w) >= 0 or _in_sublayout(sub, w)):
            return True
    return False


# ---- the matrix run ---------------------------------------------------------------------------------------------------

def screen_config(path: Path, width: int, height: int) -> str:
    """A QT_QPA_PLATFORM value for an offscreen screen of the given physical size."""
    path.write_text(json.dumps({"synchronousWindowSystemEvents": False, "screens": [
        {"name": "sim", "x": 0, "y": 0, "width": width, "height": height, "logicalDpi": 96, "logicalBaseDpi": 96,
         "dpr": 1}]}), encoding="utf-8")
    return f"offscreen:configfile={path.name}"           # relative: ':' of a drive letter would end the option


TASKBAR, TITLE = 48, 31                 # logical px Windows itself takes from a maximized window


def show_result(w) -> None:
    """The stored linear regression of the project in the Analysis Builder."""
    ab = w.pages["Analysis Builder"]
    ab.select_analysis("lm")
    for k in range(ab.history.count()):
        if "Linear regression" in ab.history.itemText(k):
            ab.history.setCurrentIndex(k)
            ab._show_history(k)
            break


def dialogs(w):
    """(name, function that makes it) of the dialogs that open without a computation, for the project of the test."""
    from statexplore.gui import derive_dialogs as D, longitudinal_dialogs as LD, model_editor as ME
    from statexplore.gui.pages.eda import CodeDialog
    from statexplore.gui.pages.measurement_review import CategoryOrderDialog
    from statexplore.gui.pages.mixed import ReshapeDialog
    from statexplore.gui.pages.r_console import PackageManagerDialog
    from statexplore.gui.widgets.compare_view import CompareDialog
    from statexplore.gui.widgets.plot_view import PlotsDialog
    from statexplore.gui.widgets.report_view import ReportDialog
    from statexplore.gui.widgets.result_actions import ResultTablesDialog
    from statexplore.gui.widgets.treatment_panel import AcknowledgeDialog

    ds, lm = w.state.dataset, w.state.project.results[0]
    return [("derive", lambda: D.DeriveDialog(ds, w)), ("filter", lambda: D.FilterDialog(ds, w)),
            ("lineage", lambda: D.LineageDialog(ds, w)), ("structure", lambda: LD.LongitudinalInspectorDialog(ds, w)),
            ("model", lambda: ME.ModelDialog(ds, None, w)), ("reshape", lambda: ReshapeDialog(w.state, w)),
            ("packages", lambda: PackageManagerDialog(w.state, w)), ("compare", lambda: CompareDialog(lm, w)),
            ("tables", lambda: ResultTablesDialog(lm, w)), ("plots", lambda: PlotsDialog(lm, w)),
            ("report", lambda: ReportDialog(lm, w)), ("code", lambda: CodeDialog(lm, w)),
            ("acknowledge", lambda: AcknowledgeDialog(ds, "mood", w)),
            ("categories", lambda: CategoryOrderDialog(ds, "mood", w))]


def main(project: str, out: str, shots: str = "") -> None:
    from PySide6.QtGui import QFont

    app = QApplication([])
    app.setFont(QFont("Segoe UI", 9))   # the Windows application font; the offscreen platform has another default
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    scr = app.primaryScreen().geometry()
    w.resize(scr.width(), scr.height() - TASKBAR - TITLE)
    w.show()
    app.processEvents()
    info = {"dpr": app.devicePixelRatio(), "screen": scr.size().toTuple(), "pages": {}}

    def sweep(state: str) -> None:
        for i, name in enumerate(SECTIONS):
            w.sidebar.setCurrentRow(i)
            for _ in range(4):
                app.processEvents()
            page = w.stack.currentWidget()
            for tab in views(page):
                info["pages"][f"{state} | {name}{tab}"] = [
                    str(f) for f in layout_findings(page) + layout_findings(w.view_corner)]
                if shots:
                    fn = "".join(ch if ch.isalnum() else "_" for ch in f"{state}_{i:02}_{name}{tab}")[:90]
                    w.grab().save(str(Path(shots) / f"{fn}.png"))
        info["window " + state] = {"size": w.size().toTuple(), "min": w.minimumSizeHint().toTuple(),
                                   "frame": [str(f) for f in layout_findings(w) if f.rule in ("OUTSIDE", "PAGE")]}
        if w.width() > scr.width() or w.height() > scr.height() - TASKBAR - TITLE:
            info["window " + state]["frame"].append(f"the window grew to {w.size().toTuple()}")
    sweep("empty")
    w.open_project(project)
    app.processEvents()
    show_result(w)
    sweep("project")
    free = app.primaryScreen().availableGeometry()
    info["dialogs"] = {}
    for name, make in dialogs(w):
        d = make()
        d.show()
        app.processEvents()
        app.processEvents()
        found = [str(f) for _tab in views(d) for f in layout_findings(d)]
        g = d.geometry()
        if g.width() > free.width() or g.height() + TITLE > free.height() or not free.contains(g):
            found.append(f"OUTSIDE   dialog {g.getRect()} on a screen of {free.size().toTuple()}")
        info["dialogs"][name] = found
        if shots:
            d.grab().save(str(Path(shots) / f"dialog_{name}.png"))
        d.close()
        d.deleteLater()
    Path(out).write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
